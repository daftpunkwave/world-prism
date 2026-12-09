"""巡裔（fauna-b 组）高精度资产共享构件：干砌毛石墙（带碎石芯体）、参数曲面上的瓦叠兽皮、绳网、弯杆与骨、皮囊与皮卷。

核心职责：给石屋、皮帐、畜栏、晾架与石墙提供“原始、天然、贴地”的构件——圆钝野石（凸包、软面）、沿折线/圆弧/椭圆
          逐层错缝干砌的石墙（内含一条连续的碎石芯体，远景 Detail 淡出后墙体仍完整）、立砌压顶与平板压顶、草皮顶、
          参数曲面 surf(u, v) 上的外壳与带毛边的瓦叠兽皮片、贴面绳与骨肋、弯杆、皮囊、皮卷、挂袋骨钉、火塘余烬。
交互契约：所有函数写入同一 frontier_kit.Piece，由 kit_hd.finish_hd 收尾；槽名由调用方传入（stone / hide / bone / hearth）；
          曲面函数 surf(u, v) 返回 Vector，u 沿周向（逆时针增大）、v 自下而上，外法线 = ∂u × ∂v；
          路径 Path 的“外侧”为前进方向右手侧（逆时针闭合环即朝外）。
约束与禁忌：随机数一律由调用方传入固定种子的 random.Random；不用锯材、钉子、金属与玻璃；构件均为闭合体；单文件 < 500 行。
"""

from __future__ import annotations

import bisect
import math
import random

from mathutils import Matrix, Vector

import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

ROCK = (0.52, 0.5, 0.47)
HIDE = (0.55, 0.42, 0.3)
BONE = (0.66, 0.61, 0.52)  # 漂白浮木与骨共用一槽：介于杆色与骨色之间
EMBER = (1.0, 0.55, 0.22)
TURF = (0.47, 0.45, 0.36)
GOLD = math.pi * (3 - math.sqrt(5))


def fauna_piece(key: str, hearth: bool = True, uv_stone: float = 2.0):
    """登记 stone / hide / bone（+ hearth）槽并建 Piece。返回 (piece, stone, hide, bone, hearth|None)。"""
    specs = [("stone", "env.grayharbor.rock", ROCK, uv_stone), ("hide", "trim.fabric.leather", HIDE, 1.4),
             ("bone", "trim.nature.bark", BONE, 1.2)]
    if hearth:
        specs.append(("hearth", "trim.nature.bark", EMBER, 0.8, None, {"role": "hearth"}))
    names = hd.materials(key, *specs)
    p = hd.new_piece(f"bld.{key}", names)
    return (p, *names, None) if not hearth else (p, *names)


# ---------------------------------------------------------------------------
# 野石
# ---------------------------------------------------------------------------

def cobble(p: Piece, center, size, slot: str, rng: random.Random, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0,
           soft: bool = True, count: int = 10, box: float = 0.6, noise: float = 0.1):
    """圆钝野石：球面黄金螺旋点向超椭球推（box<1 更方），凸包；soft=True 时平滑成冰川卵石，False 为劈裂石板。"""
    pts = []
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        r = math.sqrt(max(0.0, 1 - z * z))
        a = GOLD * i + rng.uniform(-0.35, 0.35)
        k = 1 + rng.uniform(-noise, noise)
        c = (math.cos(a) * r, math.sin(a) * r, z)
        pts.append(Vector(tuple(math.copysign(abs(v) ** box, v) * s / 2 * k for v, s in zip(c, size))))
    return ft.hull(p, pts, slot, ft.place(center, yaw, pitch, roll), soft)


def slab(p: Piece, center, size, slot: str, rng: random.Random, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0):
    """劈裂石板/立石：偏方的硬边凸包。"""
    return cobble(p, center, size, slot, rng, yaw, pitch, roll, soft=False, count=12, box=0.32, noise=0.06)


def surface_frame(origin, tangent, n) -> Matrix:
    """局部 x 沿 tangent（投影到切平面）、z 沿法线 n 的坐标系（草皮块、压皮石贴坡放）。"""
    z = Vector(n).normalized()
    x = Vector(tangent) - z * Vector(tangent).dot(z)
    x.normalize()
    y = z.cross(x)
    o = Vector(origin)
    return Matrix(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1)))


def pillow(p: Piece, center, size, slot: str, rng: random.Random, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0,
           soft: bool = True, matrix: Matrix | None = None):
    """干砌用野石：8 个削进的角点 + 4 个鼓出的侧中点（12 点凸包 ≈ 20 面）——面上看是块状、边缘圆钝的野石，
    上下承压面较平便于叠砌；soft=True 时平滑成磨圆的冰碛石。"""
    sx, sy, sz = (s / 2 for s in size)
    pts = [Vector((x * sx * rng.uniform(0.72, 0.95), y * sy * rng.uniform(0.7, 0.95), z * sz * rng.uniform(0.82, 1.0)))
           for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pts.append(Vector((x * sx * rng.uniform(0.97, 1.05) + y * sx * rng.uniform(-0.3, 0.3),
                           y * sy * rng.uniform(0.97, 1.05) + x * sy * rng.uniform(-0.2, 0.2), sz * rng.uniform(-0.35, 0.35))))
    return ft.hull(p, pts, slot, matrix if matrix is not None else ft.place(center, yaw, pitch, roll), soft)


def thin_slab(p: Piece, center, size, slot: str, rng: random.Random, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0):
    """立砌压顶用薄石板：8 角点微扰的硬边六面体（12 面）。"""
    sx, sy, sz = (s / 2 for s in size)
    pts = [Vector((x * sx * rng.uniform(0.8, 1.0), y * sy * rng.uniform(0.85, 1.0), z * sz * rng.uniform(0.75, 1.0) if z > 0 else -sz))
           for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    return ft.hull(p, pts, slot, ft.place(center, yaw, pitch, roll), False)


# ---------------------------------------------------------------------------
# 路径与干砌墙
# ---------------------------------------------------------------------------

class Path:
    """平面折线（可带 z），按弧长取点；closed 时首尾相接。外侧 = 前进方向右手侧。"""

    def __init__(self, pts, closed: bool = False):
        self.pts = [Vector((q[0], q[1], q[2] if len(q) > 2 else 0.0)) for q in pts]
        self.closed = closed
        ends = self.pts[1:] + ([self.pts[0]] if closed else [])
        self.segs = list(zip(self.pts, ends))
        self.cum = [0.0]
        for a, b in self.segs:
            self.cum.append(self.cum[-1] + (b - a).length)
        self.length = self.cum[-1]

    def point(self, s: float) -> Vector:
        s = s % self.length if self.closed else min(max(s, 0.0), self.length)
        i = min(max(bisect.bisect_right(self.cum, s) - 1, 0), len(self.segs) - 1)
        a, b = self.segs[i]
        span = self.cum[i + 1] - self.cum[i]
        return a.lerp(b, (s - self.cum[i]) / span if span > 1e-9 else 0.0)

    def frame(self, s: float, h: float = 0.25):
        """返回 (点, 水平切线, 外侧法线)；切线取前后差分以平滑折点。"""
        if self.closed:
            d = self.point(s + h) - self.point(s - h)
        else:
            d = self.point(min(s + h, self.length)) - self.point(max(s - h, 0.0))
        d.z = 0.0
        d = d.normalized() if d.length > 1e-9 else Vector((1, 0, 0))
        return self.point(s), d, Vector((d.y, -d.x, 0.0))


def arc(center, radius: float, a0: float, a1: float, step: float = 0.3, z: float = 0.0, wobble=None) -> list:
    """圆弧点（逆时针 a0→a1）；wobble(a) 返回半径增量。"""
    n = max(2, round(abs(a1 - a0) * radius / step))
    out = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        r = radius + (wobble(a) if wobble else 0.0)
        out.append((center[0] + math.cos(a) * r, center[1] + math.sin(a) * r, z))
    return out


def _const(v):
    return v if callable(v) else (lambda s: v)


def core_profile(top: float):
    """芯体截面（x=高度比例沿上、y=厚度比例沿外侧）：收分墙身 + 圆钝顶。"""
    return [(0.0, -0.5), (0.0, 0.5), (0.5, 0.5 - (1 - top) * 0.25), (0.9, top * 0.5), (1.0, top * 0.22),
            (1.0, -top * 0.22), (0.9, -top * 0.5), (0.5, -0.5 + (1 - top) * 0.25)]


def drystone(p: Piece, path: Path, slot: str, rng: random.Random, height, thick, base: float = -0.5,
             course_base: float = -0.25, top: float = 0.7, course=(0.24, 0.36), length=(0.5, 0.9), depth=(0.3, 0.42),
             faces=(1, -1), skip=None, inset: float = 0.06, protrude: float = 0.03, seg: float = 0.45, teeth: float = 0.0,
             cap: str | None = "slab", cap_slot: str | None = None, soft_share: float = 0.4):
    """逐层错缝干砌：先扫掠一条连续碎石芯体（base→height，收分到 top 比例），再沿 faces（1 外侧 / −1 内侧）
    贴砌圆钝野石，最后压顶（slab 平板 / upright 立砌 / turf 草皮 / None）。height、thick 可为弧长 s 的函数。
    teeth>0 时开放路径两端逐层交错伸缩（右端偶数层外伸、左端奇数层外伸），同型墙段首尾相接即可咬合。"""
    H, T = _const(height), _const(thick)
    L = path.length
    n = max(2, round(L / seg))
    ss = [L * i / n for i in range(n if path.closed else n + 1)]
    pts = [path.point(s) + Vector((0, 0, base)) for s in ss]
    ft.sweep(p, pts, [((H(s) - base - 0.02) * rng.uniform(0.96, 1.03), max(0.12, T(s) - 2 * inset) * rng.uniform(0.93, 1.05))
                      for s in ss], slot, profile=core_profile(top), soft=True, normal_hint=UP, closed=path.closed)
    for side in faces:
        z, k = course_base, 0
        while True:
            h = rng.uniform(*course) * (1.2 if k == 0 else 1.0)
            if z > max(H(s) for s in ss) - 0.08:
                break
            if path.closed:
                s = rng.uniform(0, 0.5)
                end = s + L
            elif teeth > 0:
                s = -teeth if k % 2 == 1 else teeth
                end = L + (teeth if k % 2 == 0 else -teeth)
            else:
                s, end = 0.0, L
            while s < end - 0.05:
                ln = rng.uniform(*length) * (1.25 if k == 0 else 1.0)
                if s + ln > end - 0.2:
                    ln = end - s
                sc = s + ln / 2
                s_in = min(max(sc, 0.0), L) if not path.closed else sc
                hs = H(s_in)
                room = hs - z - (0.06 if cap else 0.0)
                hh = min(h, room)
                if hh < 0.09 or (skip is not None and skip(s_in, z + hh / 2, side)):
                    s += ln
                    continue
                q, t, out = path.frame(s_in)
                if not path.closed and (sc < 0 or sc > L):
                    q = q + t * (sc - s_in)
                frac = (z + hh / 2 - base) / max(0.2, hs - base)
                tz = T(s_in) * (1 - (1 - top) * frac)
                d = rng.uniform(*depth)
                batter = math.atan2(T(s_in) * (1 - top) / 2, max(0.2, hs - base))
                c = q + out * side * (tz / 2 - d / 2 + protrude * rng.uniform(0.6, 1.6)) + Vector((0, 0, z + hh / 2))
                pillow(p, c, (ln + 0.06, d, hh * rng.uniform(1.04, 1.2)), slot, rng, math.atan2(t.y, t.x) + rng.uniform(-0.07, 0.07),
                       rng.uniform(-0.08, 0.08), -side * batter + rng.uniform(-0.05, 0.05), soft=rng.random() < soft_share)
                s += ln
            z += h * 0.96
            k += 1
    if cap:
        _cap(p, path, cap, cap_slot or slot, rng, H, T, top)
    return path


def _cap(p: Piece, path: Path, kind: str, slot: str, rng: random.Random, H, T, top: float):
    L = path.length
    if kind == "turf":
        n = max(2, round(L / 0.4))
        ss = [L * i / n for i in range(n if path.closed else n + 1)]
        pts = [path.point(s) + Vector((0, 0, H(s) - 0.08)) for s in ss]
        radii = [(0.26 * rng.uniform(0.75, 1.2), T(s) * top * 1.05 + 0.08) for s in ss]
        if not path.closed:
            radii[0] = (0.1, radii[0][1] * 0.7)
            radii[-1] = (0.1, radii[-1][1] * 0.7)
        prof = [(0.0, -0.5), (0.0, 0.5), (0.45, 0.42), (0.85, 0.22), (1.0, 0.0), (0.85, -0.22), (0.45, -0.42)]
        ft.sweep(p, pts, radii, slot, profile=prof, soft=True, normal_hint=UP, closed=path.closed)
        return
    s = rng.uniform(0.0, 0.2)
    while s < L - 0.12:
        upright = kind == "upright"
        ln = rng.uniform(0.15, 0.32) if upright else rng.uniform(0.32, 0.55)
        ln = min(ln, L - s) if not path.closed else ln
        q, t, out = path.frame(s + ln / 2)
        tt = T(s + ln / 2) * top
        if upright:
            hh = rng.uniform(0.22, 0.46)
            if rng.random() < 0.08:
                s += ln
                continue
            thin_slab(p, q + Vector((0, 0, H(s) + hh / 2 - 0.08)), (ln * 0.85, tt + rng.uniform(0.04, 0.16), hh), slot, rng,
                      math.atan2(t.y, t.x) + rng.uniform(-0.12, 0.12), rng.uniform(-0.32, 0.32), rng.uniform(-0.08, 0.08))
        else:
            hh = rng.uniform(0.11, 0.17)
            pillow(p, q + Vector((0, 0, H(s) + hh / 2 - 0.05)), (ln, tt + rng.uniform(0.1, 0.25), hh), slot, rng,
                   math.atan2(t.y, t.x) + rng.uniform(-0.15, 0.15), rng.uniform(-0.05, 0.05), rng.uniform(-0.06, 0.06),
                   soft=rng.random() < 0.4)
        s += ln + (0.0 if upright else 0.02)


# ---------------------------------------------------------------------------
# 参数曲面：外壳、瓦叠兽皮、贴面绳
# ---------------------------------------------------------------------------

def normal(surf, u: float, v: float, eps: float = 1e-3) -> Vector:
    n = (surf(u + eps, v) - surf(u - eps, v)).cross(surf(u, v + eps) - surf(u, v - eps))
    return n.normalized() if n.length > 1e-12 else UP.copy()


def on(surf, u: float, v: float, lift: float = 0.0) -> Vector:
    return surf(u, v) + normal(surf, u, v) * lift


def shell(p: Piece, surf, slot: str, nu: int, nv: int, u0: float, u1: float, v0: float, v1: float, closed_u: bool = False,
          thickness: float = 0.06, lift=0.0, skip=None, soft: bool = True):
    """连续外壳：lift 可为 (u, v) 的函数（草皮起伏、坍垂）。"""
    lf = lift if callable(lift) else (lambda u, v: lift)
    cols = nu if closed_u else nu + 1
    grid = []
    for r in range(nv + 1):
        v = v0 + (v1 - v0) * r / nv
        grid.append([on(surf, u, v, lf(u, v)) for u in (u0 + (u1 - u0) * c / nu for c in range(cols))])
    return ft.panel(p, grid, thickness, slot, soft=soft, skip=skip, closed_u=closed_u)


def hide_rows(p: Piece, surf, slot: str, rng: random.Random, rows, u0: float = 0.0, u1: float = 1.0, closed: bool = True,
              cols: int = 5, prows: int = 3, lift: float = 0.03, drop: float = 0.07, ragged: float = 0.05,
              thickness: float = 0.028, sag: float = 0.025, skip=None):
    """瓦叠兽皮：rows=[(v0, v1, 块数)]，每排沿 u 分块（宽度随机），下沿外翘压住下一排、毛边锯齿；相邻块错开 lift 防重面。"""
    for v0, v1, count in rows:
        widths = [rng.uniform(0.75, 1.25) for _ in range(count)]
        total = sum(widths)
        acc = u0 + (rng.uniform(0, (u1 - u0) / count * 0.6) if closed else 0.0)
        for j, w in enumerate(widths):
            a, b = acc, acc + (u1 - u0) * w / total
            acc = b
            if skip is not None and skip((a + b) / 2, (v0 + v1) / 2):
                continue
            pad = (b - a) * (0.07 if (closed or 0 < j < count - 1) else 0.0)
            odd = 0.016 * (j % 2)
            tilt = rng.uniform(-0.03, 0.03)
            grid = []
            for r in range(prows):
                t = r / (prows - 1)
                row = []
                for c in range(cols):
                    sc = c / (cols - 1)
                    u = a - pad + (b - a + 2 * pad) * sc
                    v = v0 + (v1 - v0) * t + tilt * (sc - 0.5) * (1 - t)
                    if r == 0:
                        v -= ragged * (rng.uniform(0.5, 1.0) if c % 2 else rng.uniform(0.0, 0.3))
                    lf = lift + odd + drop * (1 - t) ** 1.5 - sag * math.sin(math.pi * sc) * t
                    row.append(on(surf, u, v, lf))
                grid.append(row)
            ft.panel(p, grid, thickness, slot)


def surface_path(surf, uv, lift: float) -> list:
    return [on(surf, u, v, lift) for u, v in uv]


# ---------------------------------------------------------------------------
# 杆、骨、绳与挂件
# ---------------------------------------------------------------------------

def pole(p: Piece, a, b, slot: str, r0: float = 0.05, r1: float | None = None, bow: float = 0.0, side=None,
         segments: int = 6, steps: int = 4):
    """略弯的杆（弯树苗、浮木、骨）：中段按 side 方向（缺省水平垂直于杆）拱出 bow 米。"""
    a, b = Vector(a), Vector(b)
    d = b - a
    if side is None:
        side = d.cross(UP)
        side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
    side = Vector(side)
    pts = [a.lerp(b, i / steps) + side * bow * math.sin(math.pi * i / steps) for i in range(steps + 1)]
    r1 = r0 * 0.75 if r1 is None else r1
    ft.sweep(p, pts, [r0 + (r1 - r0) * i / steps for i in range(steps + 1)], slot, segments)
    return pts


def curved(p: Piece, ctrl, slot: str, r0: float, r1: float, samples: int = 3, segments: int = 6, flat: float | None = None):
    """沿控制点的锥化弯骨/弯杆（Catmull-Rom）。"""
    return ft.root(p, ctrl, r0, r1, slot, samples, segments, flat=flat)


def antler(p: Piece, base, direction, length: float, slot: str, rng: random.Random, tines: int = 3, up=UP, r0: float = 0.055):
    """鹿角：弯曲主干 + 朝 up 方向的分叉。返回主干路径。"""
    base, d, up = Vector(base), Vector(direction).normalized(), Vector(up).normalized()
    side = d.cross(up).normalized()
    ctrl = [base, base + d * length * 0.35 + up * length * 0.12, base + d * length * 0.7 + up * length * 0.18 + side * length * 0.05,
            base + d * length + up * length * 0.32]
    path = ft.root(p, ctrl, r0, r0 * 0.3, slot, 3, 6)
    for i in range(tines):
        q = path[min(len(path) - 2, 2 + i * (len(path) - 3) // max(1, tines))]
        tip = q + up * length * rng.uniform(0.22, 0.32) + d * length * rng.uniform(0.02, 0.1) + side * rng.uniform(-0.05, 0.05)
        ft.root(p, [q, q.lerp(tip, 0.5) + d * 0.03, tip], r0 * 0.55, r0 * 0.18, slot, 2, 5)
    return path


def rope_path(p: Piece, pts, slot: str, radius: float = 0.02, segments: int = 5):
    ft.sweep(p, [Vector(q) for q in pts], radius, slot, segments)


def bag(p: Piece, top, slot: str, cord_slot: str, rng: random.Random, scale: float = 1.0, cord: float = 0.25):
    """收口皮囊：鼓腹、扎颈、系绳。"""
    top = Vector(top)
    prof = [(0.0, -0.36), (0.15, -0.34), (0.2, -0.24), (0.15, -0.1), (0.06, 0.0), (0.08, 0.05), (0.0, 0.08)]
    phase = rng.uniform(0, 6.28)
    center = top - Vector((0, 0, cord + 0.08 * scale))
    ft.lathe(p, [(r * scale, z * scale) for r, z in prof], slot, 8, center,
             warp=lambda a, i, r, z: (r * (1 - 0.38 * math.sin(a + phase) ** 2 + 0.16 * math.cos(a + phase + 1.2) * (i < 4)),
                                      z - 0.05 * scale * math.cos(a + phase + 1.2) * (i < 3)))
    ft.sweep(p, [top, center + Vector((0, 0, 0.06 * scale))], 0.012, cord_slot, 4)


def bundle(p: Piece, a, b, radius: float, slot: str, cord_slot: str, rng: random.Random, ties: int = 2):
    """卷起的皮卷：略压扁的圆柱 + 几道绑绳。"""
    a, b = Vector(a), Vector(b)
    pts = [a.lerp(b, i / 3) for i in range(4)]
    ft.sweep(p, pts, [(radius * 0.9, radius), (radius, radius * 1.05), (radius, radius), (radius * 0.85, radius * 0.95)], slot, 8,
             normal_hint=UP)
    d = (b - a).normalized()
    for k in range(ties):
        c = a.lerp(b, (k + 1) / (ties + 1))
        ft.sweep(p, [c - d * 0.02, c + d * 0.02], radius * 1.08, cord_slot, 8, soft=False)


def peg_bag(p: Piece, wall_point, outward, slot_bone: str, slot_hide: str, rng: random.Random, scale: float = 1.0):
    """骨钉插进石缝/草皮，挂一只皮囊。"""
    w, o = Vector(wall_point), Vector(outward).normalized()
    tip = w + o * 0.32 + UP * 0.06
    ft.root(p, [w - o * 0.12, w + o * 0.15, tip], 0.03, 0.012, slot_bone, 2, 5)
    bag(p, w + o * 0.26 + UP * 0.03, slot_hide, slot_hide, rng, scale, 0.12 + 0.1 * rng.random())


def embers(p: Piece, center, radius: float, glow: str, stone: str, rng: random.Random, stones: int = 8, z: float = 0.0):
    """火塘：一圈压火石 + 低平的余烬盘（发光槽只给余烬顶面）。"""
    c = Vector((center[0], center[1], 0.0))
    ft.lathe(p, [(0.0, z + 0.02), (radius * 0.98, z + 0.02), (radius * 0.8, z + 0.07), (0.0, z + 0.09)], glow, 10, c)
    for k in range(stones):
        a = 2 * math.pi * k / stones + rng.uniform(-0.12, 0.12)
        cobble(p, c + Vector((math.cos(a) * (radius + 0.1), math.sin(a) * (radius + 0.1), z + 0.07)),
               (0.26, 0.2, 0.17), stone, rng, a + math.pi / 2)


def tie_down(p: Piece, top, ground, rope: str, stone: str, rng: random.Random, sag: float = 0.05, size: float = 0.32):
    """拉绳：从挂点到地面压石，压石半埋。"""
    top, ground = Vector(top), Vector(ground)
    ft.rope(p, top, ground + Vector((0, 0, size * 0.35)), rope, 0.016, sag, 6, 4)
    cobble(p, ground + Vector((0, 0, size * 0.2)), (size, size * 0.8, size * 0.6), stone, rng, rng.uniform(0, 3))


def weight_stone(p: Piece, hang, rope: str, stone: str, rng: random.Random, drop: float = 0.3, size: float = 0.24):
    """挂在绳端的压檐石：绳绕石一圈。"""
    hang = Vector(hang)
    c = hang - Vector((0, 0, drop + size * 0.35))
    ft.sweep(p, [hang, c + Vector((0, 0, size * 0.3))], 0.016, rope, 4)
    cobble(p, c, (size, size * 0.85, size * 0.75), stone, rng, rng.uniform(0, 3))
