"""巡裔 A 组：层理岩体生成器（连续岩层 + 有机轮廓 + 竖向节理 + 洞穴凹槽），岩洞聚居与岩棚共用。

核心职责：按层界逐层求出岩层平面轮廓（前缘线 front(k, x)，后缘由顶面高度 top(x, y) 逐列扫描得到，两端圆收），
          洞穴为前缘上的深凹槽（平面为圆角口袋，各层半宽自下而上收窄成拱口），节理把每层切成若干岩块（缝宽随机、
          裂隙处加宽），每块按截面放样成“底部内凹的层理缝 + 微鼓的崖面 + 圆钝的顶棱”；凹槽后壁的面改用 hearth 槽。
交互契约：strata() 把几何写入 frontier_kit.Piece 并返回 Run 列表；top_at/front_at 查询岩面高度与崖面位置，
          front_scree 沿底层外缘撒倒石；坐标为 Blender（Z 上、−Y 为正面），多边形按逆时针（外法线朝外）构造。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；岩块均为闭合体；只在凹槽后壁写发光槽；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from mathutils import Matrix, Vector

import frontier_kit as ft
from frontier_kit import Piece

# 岩层截面（内收米数, 相对高度）：硬层棱角清楚、层缝浅；软层被风蚀得更圆、层缝更深且整体后缩。
HARD = ((0.13, 0.0), (0.02, 0.08), (-0.05, 0.5), (0.0, 0.9), (0.06, 0.97), (0.12, 1.0))
SOFT = ((0.28, 0.0), (0.1, 0.15), (0.0, 0.5), (0.06, 0.82), (0.18, 0.95), (0.28, 1.0))


@dataclass
class Notch:
    """洞穴凹槽：洞口中心 xc、底部半宽 hw、后壁 y_back、洞底 z0、洞顶 z1；上部 45% 起按椭圆收窄成拱。"""
    xc: float
    hw: float
    y_back: float
    z0: float
    z1: float

    def half(self, z0: float, z1: float) -> float:
        zm = (z0 + z1) / 2
        if zm <= self.z0 or zm >= self.z1:
            return 0.0
        t = (zm - self.z0) / (self.z1 - self.z0)
        return self.hw * math.sqrt(max(0.0, 1.0 - max(0.0, (t - 0.42) / 0.6) ** 2))


@dataclass
class Cleft:
    """裂隙：z0 以上各层在 x 处劈开，缝宽 gap（烟缝、冻裂大缝）；depth > 0 时只自前缘切入 depth 米（后部不通）。"""
    x: float
    gap: float
    z0: float
    depth: float = 0.0


@dataclass
class Run:
    layer: int
    z0: float
    z1: float
    xs: list
    yf: list
    yb: list

    def span(self, x: float):
        if not self.xs[0] <= x <= self.xs[-1]:
            return None
        for i in range(len(self.xs) - 1):
            if self.xs[i] <= x <= self.xs[i + 1]:
                t = (x - self.xs[i]) / max(self.xs[i + 1] - self.xs[i], 1e-6)
                return self.yf[i] + (self.yf[i + 1] - self.yf[i]) * t, self.yb[i] + (self.yb[i + 1] - self.yb[i]) * t
        return self.yf[-1], self.yb[-1]


def _interp(xs, ys, x):
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / max(xs[i + 1] - xs[i], 1e-6)
            return ys[i] + (ys[i + 1] - ys[i]) * t
    return ys[0] if x < xs[0] else ys[-1]


def _offset(poly, d_list):
    """二维多边形（逆时针）逐点沿外法线外扩 d（负值内收）；斜接比例限幅避免尖角飞出。"""
    n = len(poly)
    out = []
    for i in range(n):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
        e1 = Vector((b[0] - a[0], b[1] - a[1]))
        e2 = Vector((c[0] - b[0], c[1] - b[1]))
        n1 = Vector((e1.y, -e1.x)).normalized() if e1.length > 1e-6 else Vector((0, 0))
        n2 = Vector((e2.y, -e2.x)).normalized() if e2.length > 1e-6 else Vector((0, 0))
        m = n1 + n2
        m = m.normalized() if m.length > 1e-6 else n1
        k = 1.0 / max(0.6, m.dot(n1) if n1.length else 1.0)
        out.append((b[0] + m.x * d_list[i] * k, b[1] + m.y * d_list[i] * k))
    return out


def _clean(poly, eps: float = 0.06):
    out = []
    for q in poly:
        if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > eps:
            out.append(q)
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < eps:
        out.pop()
    return out


def _loft(p: Piece, slot: str, glow: str | None, rng: random.Random, poly, z0: float, z1: float, glow_test, bump: float,
          matrix: Matrix, profile=HARD, scale_mul: float = 1.0):
    """按截面 profile 放样一块岩：每环逐点内收（中环带随机鼓凹），底顶封口；glow_test(x, y, nx, ny) 为真的侧面用发光槽。"""
    h = z1 - z0
    scale = min(1.0, h / 1.0) * scale_mul
    rings = []
    jit = [rng.uniform(-bump, bump) for _ in poly]
    for k, (inset, t) in enumerate(profile):
        d = [-(inset * scale + (jit[i] if 0 < k < len(profile) - 1 else 0.0)) for i in range(len(poly))]
        ring2 = _offset(poly, d)
        z = z0 + h * t
        rings.append([p.bm.verts.new(matrix @ Vector((x, y, z))) for x, y in ring2])
    n = len(poly)
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            slot_i = slot
            if glow is not None and glow_test is not None:
                ex, ey = poly[j][0] - poly[i][0], poly[j][1] - poly[i][1]
                ln = math.hypot(ex, ey) or 1.0
                if glow_test((poly[i][0] + poly[j][0]) / 2, (poly[i][1] + poly[j][1]) / 2, ey / ln, -ex / ln):
                    slot_i = glow
            ft._face(p, (rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]), slot_i, False)
    ft._face(p, list(reversed(rings[0])), slot, False)
    ft._face(p, rings[-1], slot, False)


def strata(p: Piece, slot: str, glow: str | None, rng: random.Random, levels, x_range, front, top, y_max: float,
           notches=(), clefts=(), step: float = 0.45, joint=(2.6, 5.0), gap=(0.12, 0.32), bump: float = 0.1,
           erosion: float = 1.2, hard_ratio: float = 0.55) -> list[Run]:
    """逐层生成岩层并切块放样；返回各层连续段（Run）。每层随机定硬/软：软层整体后缩 0.22 米、截面更圆；
    每层两端随机内缩、后缘按低频噪声侵蚀（erosion 米），打破等高线式的均匀台阶。"""
    runs: list[Run] = []
    # 共用竖向节理组：节理面贯穿多层（成柱状岩块，而非砖缝式错缝）；每根柱整体前凸或后缩，崖面形成竖向起伏。
    joints, x = [], x_range[0] + rng.uniform(0.6, 1.0) * joint[1]
    while x < x_range[1] - joint[0] * 0.5:
        joints.append((x, rng.uniform(*gap)))
        x += rng.uniform(*joint)
    shifts = [rng.uniform(-0.38, 0.38) for _ in range(len(joints) + 1)]

    def col_shift(x):
        if any(abs(x - n.xc) < n.hw + 0.9 for n in notches):
            return 0.0
        return shifts[sum(1 for j, _ in joints if j < x)]

    for k in range(len(levels) - 1):
        z0, z1 = levels[k], levels[k + 1]
        zm = (z0 + z1) / 2
        hard = k == 0 or rng.random() < hard_ratio
        recess = 0.0 if hard else 0.22
        lo_x = x_range[0] + (rng.uniform(0.0, 0.35) if k else 0.0)
        hi_x = x_range[1] - (rng.uniform(0.0, 0.35) if k else 0.0)
        ph = rng.uniform(0, 6.28)
        live = [(n, n.half(z0, z1)) for n in notches if n.half(z0, z1) > 0.25]
        xs = [lo_x + step * i for i in range(int((hi_x - lo_x) / step) + 1)] + [hi_x]
        for n, h in live:
            xs += [n.xc + s * h * f for s in (-1, 1) for f in (1.0, 0.985, 0.95, 0.88, 0.75)]
        xs += [j + s * (g / 2 + 0.03) for j, g in joints for s in (-1, 1)]
        xs += [c.x + s * (c.gap / 2 + 0.03) for c in clefts for s in (-1, 1)]
        xs = sorted(x for x in set(round(x, 4) for x in xs) if lo_x <= x <= hi_x)
        cols = []
        for x in xs:
            yf = front(k, x) + col_shift(x)
            if top(x, yf + 0.4) < zm:
                cols.append(None)
                continue
            y = yf
            while y < y_max and top(x, y + 0.25) >= zm:
                y += 0.25
            bite = erosion * max(0.0, 0.7 * math.sin(0.42 * x + ph) + 0.45 * math.sin(1.05 * x + 2 * ph)) if k else 0.0
            yb = min(y, y_max) - bite
            yf += recess
            ny = yf
            for n, h in live:
                if abs(x - n.xc) < h:
                    u = (x - n.xc) / h
                    ny = max(ny, yf + (n.y_back - yf) * (1 - u ** 6) ** 0.5)
            cols.append((x, ny, yb) if yb - ny > 0.7 else None)
        segment = []
        for c in cols + [None]:
            if c is not None:
                segment.append(c)
                continue
            if len(segment) >= 2:
                runs.append(Run(k, z0, z1, [q[0] for q in segment], [q[1] for q in segment], [q[2] for q in segment]))
                _pieces(p, slot, glow, rng, runs[-1], live, [c for c in clefts if c.z0 <= z0 + 0.01], joints, bump,
                        HARD if hard else SOFT)
            segment = []
    return runs


def _slit(pts, xs, ys, j: float, g: float, d: float, sign: float):
    """在按 x 升序的折线上于 x=j 处切入 V 形裂缝：缝口宽 g + 0.3，深 d，sign=+1 自前缘向后、−1 自后缘向前。"""
    w = g / 2 + 0.15
    out, done = [], False
    for q in pts:
        if j - w < q[0] < j + w:
            continue
        if not done and q[0] >= j + w:
            yl, yr = _interp(xs, ys, j - w), _interp(xs, ys, j + w)
            out += [(j - w, yl), (j - 0.03, (yl + yr) / 2 + sign * d), (j + 0.03, (yl + yr) / 2 + sign * d), (j + w, yr)]
            done = True
        out.append(q)
    return out


def _pieces(p: Piece, slot: str, glow, rng: random.Random, run: Run, live, clefts, joints, bump, profile):
    """按节理切块：约三成节理劈穿整层，其余只是自前缘（或后缘）切入数米的 V 形裂缝，避免“切片面包”式通缝。"""
    x0, x1 = run.xs[0], run.xs[-1]
    cuts, slits = [], []
    for j, g in joints:
        if not (x0 + 0.7 < j < x1 - 0.7) or rng.random() > 0.85:
            continue
        if any(abs(j - n.xc) < h + 0.6 for n, h in live) or any(abs(j - c.x) < 1.0 for c in clefts):
            continue
        r = rng.random()
        if r < 0.32:
            cuts.append((j, g))
        else:
            slits.append((j, g, rng.uniform(1.2, 3.6), 1.0 if r < 0.82 else -1.0))
    for c in clefts:
        if x0 + 0.8 < c.x < x1 - 0.8:
            if c.depth > 0:
                slits.append((c.x, c.gap, c.depth, 1.0))
            else:
                cuts.append((c.x, c.gap))
    cuts.sort()
    edges = [(x0, 0.0)] + cuts + [(x1, 0.0)]

    def glow_test(x, y, nx, ny):
        """洞内深处（后壁与后段侧壁）发火光。"""
        return any(abs(x - n.xc) < h * 1.02 and y < n.y_back + 0.4
                   and (y > n.y_back - 0.8 and ny < -0.3 or y > n.y_back - 1.5 and abs(nx) > 0.5) for n, h in live)

    for (xa, ga), (xb, gb) in zip(edges, edges[1:]):
        a, b = xa + ga / 2, xb - gb / 2
        if b - a < 0.5:
            continue
        inner = [x for x in run.xs if a + 0.04 < x < b - 0.04]
        sample = [a] + inner + [b]
        fr = [(x, _interp(run.xs, run.yf, x)) for x in sample]
        bk = [(x, _interp(run.xs, run.yb, x)) for x in sample]
        for j, g, d, sign in slits:
            if a + 0.5 < j < b - 0.5:
                depth = min(d, _interp(run.xs, run.yb, j) - _interp(run.xs, run.yf, j) - 1.0)
                if depth > 0.5:
                    if sign > 0:
                        fr = _slit(fr, run.xs, run.yf, j, g, depth, 1.0)
                    else:
                        bk = _slit(bk, run.xs, run.yb, j, g, depth, -1.0)
        bk.reverse()
        poly = list(fr)
        if xb == x1:
            poly += _cap(fr[-1], bk[0], 1)
        poly += bk
        if xa == x0:
            poly += _cap(bk[-1], fr[0], -1)
        poly = _clean(poly)
        if len(poly) < 3:
            continue
        cx = (a + b) / 2
        cy = sum(q[1] for q in poly) / len(poly)
        topple = rng.random() < 0.18 and not any(abs(cx - n.xc) < h + 1.5 for n, h in live)
        creep = rng.uniform(0.02, 0.05) if topple else rng.uniform(-0.015, 0.02)
        shove = rng.uniform(0.12, 0.3) if topple else rng.uniform(-0.08, 0.1)
        if any(abs(cx - n.xc) < h + 1.0 for n, h in live):
            shove = 0.0
        m = (Matrix.Translation((cx, cy - shove, run.z0)) @ Matrix.Rotation(creep, 4, "X")
             @ Matrix.Rotation(rng.uniform(-0.015, 0.015), 4, "Y") @ Matrix.Translation((-cx, -cy, -run.z0)))
        dz = rng.uniform(-0.03, 0.03)
        top_dz = rng.uniform(-0.14, 0.04) if run.z1 - run.z0 > 0.6 else rng.uniform(-0.05, 0.02)
        _loft(p, slot, glow, rng, poly, run.z0 + dz, run.z1 + dz + top_dz, glow_test, bump, m, profile,
              rng.uniform(0.7, 1.45))


def _cap(front_end, back_end, side: int):
    """外端圆收：自前缘末点经外凸半椭圆到后缘末点（side=+1 东端，−1 西端）。"""
    fx, fy = front_end
    bx, by = back_end
    cy = (fy + by) / 2
    ry = abs(by - fy) / 2
    bulge = min(ry * 0.45, 1.1)
    cx = (fx + bx) / 2
    pts = []
    for i in range(1, 6):
        th = -math.pi / 2 + math.pi * i / 6
        y = cy + ry * math.sin(th) * (1 if side > 0 else -1)
        pts.append((cx + side * bulge * math.cos(th), y))
    return pts


def top_at(runs: list[Run], x: float, y: float, default: float = 0.0) -> float:
    best = None
    for r in runs:
        s = r.span(x)
        if s is not None and s[0] <= y <= s[1] and (best is None or r.z1 > best):
            best = r.z1
    return best if best is not None else default


def front_at(runs: list[Run], x: float, z: float, default: float = 0.0) -> float:
    ys = [r.span(x)[0] for r in runs if r.z0 <= z <= r.z1 and r.span(x) is not None]
    return min(ys) if ys else default


def scree(p: Piece, slot: str, rng: random.Random, runs: list[Run], keep=None, density: float = 1.6, big: float = 0.15,
          limit=(17.8, 9.8), layers=(0,)):
    """沿底层（及给定层）外缘撒倒石：前缘、后缘与两端；keep(x, y) 为假处不撒。"""
    for r in runs:
        if r.layer not in layers:
            continue
        edge = [(x, yf, -1.0) for x, yf in zip(r.xs, r.yf)] + [(x, yb, 1.0) for x, yb in zip(r.xs, r.yb)]
        for x, y, s in edge:
            if rng.random() > density * 0.5 * 0.5:
                continue
            out = rng.uniform(0.1, 1.4) ** 1.6
            qx, qy = x + rng.uniform(-0.25, 0.25), y + s * (0.25 + out)
            if keep is not None and not keep(qx, qy):
                continue
            size = rng.uniform(0.16, 0.5) * (1.0 - 0.35 * min(out, 1.0))
            if rng.random() < big:
                size = rng.uniform(0.65, 1.2)
            if abs(qx) + size > limit[0] or abs(qy) + size > limit[1]:
                continue
            dims = (size * rng.uniform(1.0, 1.5), size * rng.uniform(0.7, 1.1), size * rng.uniform(0.45, 0.8))
            ft.stone(p, (qx, qy, r.z0 + 0.6 + dims[2] * 0.28 if r.layer else dims[2] * 0.28), dims, slot, rng,
                     rng.uniform(0, math.pi), rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), chamfer=0.4, jitter=0.07)
        for xe, side in ((r.xs[0], -1.0), (r.xs[-1], 1.0)):
            for _ in range(3):
                qx = xe + side * rng.uniform(0.3, 1.6)
                qy = rng.uniform(r.yf[0 if side < 0 else -1], r.yb[0 if side < 0 else -1])
                if keep is not None and not keep(qx, qy):
                    continue
                size = rng.uniform(0.2, 0.55)
                if abs(qx) + size > limit[0] or abs(qy) + size > limit[1]:
                    continue
                ft.stone(p, (qx, qy, size * 0.2), (size * 1.3, size, size * 0.6), slot, rng, rng.uniform(0, 3.1),
                         rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), chamfer=0.4, jitter=0.07)
