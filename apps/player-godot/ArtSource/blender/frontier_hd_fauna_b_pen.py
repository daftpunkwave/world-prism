"""巡裔椭圆畜栏 fauna-pen（驮兽圈，≈18×12 米）：低矮干砌野石墙 + 墙顶编枝篱与绑扎横杆 + 西侧草皮挡风棚 + 南侧杆门。

核心职责：墙沿椭圆（中线半轴 8.4×5.5 米）干砌，西（迎风）高 1.05 米、东低 0.72 米；墙顶立桩、编一道顶沿参差的枝条篱，
          内侧每三根桩绑一根横杆；西端墙里嵌一座扇形挡风棚——前沿三根叉柱托弯梁，弯树苗椽子汇向圈心，椽上铺兽皮衬底与
          起伏的厚草皮，草皮翻过墙头顺外侧一直斜铺到地面（风形的土坡），两端挂兽皮帘，棚下铺干草褥，驮兽在此挤着避风；
          南（−Y）墙开门洞，两根粗浮木门柱、杆门以生皮绳绑扎并用绳圈作轴与闩，左柱顶挂驮兽头骨；圈内有掏空原木水槽、
          压石兽皮盖着的草料垛和舔盐石，其余为空地（门、槽、垛、盐石见 frontier_hd_fauna_b_pen_props）。
交互契约：pen() 返回 kit_hd.finish_hd 的 (bld.fauna-pen, 附件)；槽 stone（野石与草皮）/ hide / bone（浮木、枝条、骨与干草）；
          挂点 socket.door（门外地面）、socket.work.0（水槽）、socket.work.1（草料垛）、socket.beast.0..3（驮兽站位，0–1 在棚下）；
          末尾整体平移使占地包围盒居中。Blender 内 −Y 为正面，盛行风自 −X 吹来。
约束与禁忌：几何 z ≥ −0.5；占地 ≤ 20×14；不用锯材、钉子、金属与玻璃；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import bisect
import math
import random

from mathutils import Matrix, Vector

import frontier_hd_fauna_b_kit as fk
import frontier_hd_fauna_b_pen_props as pp
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

KEY = "fauna-pen"
A, B, T_WALL = 8.4, 5.5, 0.85
GATE, GAP = math.radians(-80), 0.19
SH0, SH1 = math.radians(140), math.radians(220)
FOCUS = Vector((-2.4, 0.0, 0.0))
Z_FRONT, TURF = 2.6, 0.24
TAU = 2 * math.pi


def ell(t: float, r: float = 0.0) -> Vector:
    """墙中线上参数角 t 处的点，沿外法线偏 r 米。"""
    return Vector((A * math.cos(t), B * math.sin(t), 0.0)) + nrm(t) * r


def nrm(t: float) -> Vector:
    return Vector((B * math.cos(t), A * math.sin(t), 0.0)).normalized()


def wall_h(t: float) -> float:
    return 0.72 + 0.33 * max(0.0, -math.cos(t)) ** 1.2


def track(t0: float, t1: float, step: float = 0.3):
    """椭圆弧 t0→t1（逆时针）的 Path 与弧长→参数角映射。"""
    probe = [ell(t0 + (t1 - t0) * i / 200) for i in range(201)]
    length = sum((b - a).length for a, b in zip(probe[:-1], probe[1:]))
    n = max(2, round(length / step))
    ts = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
    path = fk.Path([ell(t) for t in ts])

    def t_of(s: float) -> float:
        i = min(max(bisect.bisect_right(path.cum, s) - 1, 0), n - 1)
        span = path.cum[i + 1] - path.cum[i]
        return ts[i] + (ts[i + 1] - ts[i]) * ((s - path.cum[i]) / span if span > 1e-9 else 0.0)

    return path, t_of


def in_shelter(t: float, pad: float = 0.0) -> bool:
    return SH0 + pad < t % TAU < SH1 - pad


# ---------------------------------------------------------------------------
# 墙、编枝篱、横杆
# ---------------------------------------------------------------------------

def wall(p, stone, rng):
    t0, t1 = GATE + GAP, GATE + TAU - GAP
    path, t_of = track(t0, t1, 0.3)
    chink = random.Random(7409)

    def skip(s, z, side):
        t = t_of(s)
        if (side == 1 and in_shelter(t, 0.04)) or (side == -1 and in_shelter(t, 0.12) and z > 0.2):
            return True
        return z > 0.1 and chink.random() < 0.13

    fk.drystone(p, path, stone, rng, lambda s: wall_h(t_of(s)), T_WALL, base=-0.4, course_base=-0.2, top=0.66, course=(0.24, 0.42),
                length=(0.45, 1.0), depth=(0.3, 0.44), skip=skip, cap=None, soft_share=0.65, seg=0.6)
    # 墙脚大块冰碛石：打断层线，半埋。
    s = rng.uniform(0.5, 1.5)
    k = 0
    while s < path.length - 0.6:
        t = t_of(s)
        side = 1 if k % 2 == 0 else -1
        if not (side == 1 and in_shelter(t, -0.05)):
            size = rng.uniform(0.55, 0.85)
            q = ell(t, side * (T_WALL / 2 + 0.06))
            fk.cobble(p, q + Vector((0, 0, size * 0.16)), (size, size * 0.7, size * 0.55), stone, rng, t + math.pi / 2 + rng.uniform(-0.3, 0.3),
                      rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), soft=rng.random() < 0.6)
        s += rng.uniform(1.6, 3.2)
        k += 1
    for t in (t0 - 0.012, t1 + 0.012):
        h = wall_h(t) + 0.3
        n = nrm(t)
        fk.slab(p, ell(t) + Vector((0, 0, h / 2 - 0.32)), (0.98, 0.34, h + 0.32), stone, rng, math.atan2(n.y, n.x), 0.0,
                rng.uniform(-0.04, 0.04))


def wattle(p, hide, bone, rng, t0: float, t1: float):
    """墙顶编枝篱：逐排里外交错（编织起伏）、顶沿参差的枝条带；立桩里外相间，内侧每三根桩绑一根横杆。"""
    path, t_of = track(t0, t1, 0.275)
    L = path.length
    n = max(2, round(L / 0.275))
    tops = [0.6 + 0.1 * math.sin(c * 0.37 + t0) + 0.05 * math.sin(c * 1.13) +
            (rng.uniform(0.12, 0.3) if rng.random() < 0.3 else rng.uniform(-0.08, 0.05)) for c in range(n + 1)]
    rows = 5
    grid = []
    for r in range(rows):
        row = []
        k = r / (rows - 1)
        for c in range(n + 1):
            s = L * c / n
            t = t_of(s)
            q = ell(t) + nrm(t) * (0.055 * math.sin(math.pi * s / 0.55 + math.pi * r) * (1 - 0.4 * k))
            row.append(q + Vector((0, 0, wall_h(t) - 0.16 + (tops[c] + 0.16) * k)))
        grid.append(row)
    ft.panel(p, grid, 0.08, bone)
    # 枝梢：从篱顶斜伸出的细枝，打破顶沿。
    c = rng.randint(0, 2)
    while c <= n:
        top = grid[-1][c]
        t = t_of(L * c / n)
        tg = nrm(t).cross(UP)
        for _ in range(1 if rng.random() < 0.6 else 2):
            d = (UP * 0.85 + tg * rng.uniform(-0.6, 0.6) + nrm(t) * rng.uniform(-0.35, 0.35)).normalized()
            ft.tube(p, top - Vector((0, 0, 0.22)), top + d * rng.uniform(0.25, 0.5), 0.016, bone, 4, radius_end=0.006)
        c += rng.randint(3, 5)
    m = max(2, round(L / 1.1))
    stakes = []
    for i in range(m + 1):
        t = t_of(L * i / m)
        q = ell(t, 0.075 if i % 2 else -0.075)
        h = wall_h(t)
        top = q + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), h + rng.uniform(0.88, 1.02)))
        ft.tube(p, q + Vector((0, 0, h - 0.32)), top, 0.045, bone, 6, radius_end=0.034)
        stakes.append(t)
    for i in range(0, m, 3):
        ta, tb = stakes[i], stakes[min(i + 3, m)]
        a = ell(ta, -0.15) + Vector((0, 0, wall_h(ta) + 0.8 + rng.uniform(-0.03, 0.03)))
        b = ell(tb, -0.15) + Vector((0, 0, wall_h(tb) + 0.8 + rng.uniform(-0.03, 0.03) + 0.03 * (i // 3 % 2)))
        d = (b - a).normalized()
        fk.pole(p, a - d * 0.2, b + d * 0.2, bone, 0.048, 0.04, bow=0.025)
        for q in (a + d * 0.04, b - d * 0.04):
            ft.lashing(p, q, d, 0.07, hide, 2, 0.03, 0.01, 6)


# ---------------------------------------------------------------------------
# 西侧草皮挡风棚
# ---------------------------------------------------------------------------

def sh_t(u: float) -> float:
    return SH0 + (SH1 - SH0) * u


def front(u: float) -> Vector:
    w = ell(sh_t(u))
    d = FOCUS - w
    d.z = 0.0
    return w + d.normalized() * (2.2 + 0.6 * math.sin(math.pi * min(max(u, 0.0), 1.0)))


def roof(u: float, v: float) -> Vector:
    """棚面：v∈[0,1] 自墙头（低）升到前梁（高），微拱；v∈[−1,0) 翻过墙头沿外侧斜铺到地面以下。"""
    t = sh_t(u)
    w = ell(t)
    zb = wall_h(t) + 0.3
    us = math.sin(math.pi * min(max(u, 0.0), 1.0))
    if v >= 0:
        q = w.lerp(front(u), v)
        z = zb + (Z_FRONT - zb) * v + 0.2 * math.sin(math.pi * v) * us ** 0.5
    else:
        k = -v
        q = w + nrm(t) * (1.3 * (0.5 + 0.5 * us ** 0.6) * k)
        z = zb * (1 - k ** 1.7) - 0.22 * k
    return Vector((q.x, q.y, z))


def lump(u: float, v: float) -> float:
    return 0.04 + 0.045 * math.sin(11 * u + 2.3 * v) + 0.035 * math.sin(23 * u - 5 * v + 1.1)


SKIN, RAFT, BEAM, TURF_V = 0.05, 0.115, 0.265, 0.4  # 皮面厚、椽子/前梁中心在棚面下的深度、草皮上沿


def turf_lift(u: float, v: float) -> float:
    return lump(u, v) + TURF - 0.02


def shelter(p, stone, hide, bone, rng):
    """椽上整张皮面衬底；草皮压住外坡与内坡下半，上半（前沿）瓦叠兽皮、下沿压在草皮边下，皮绳过顶、前沿吊压石。"""
    fk.shell(p, roof, hide, 10, 4, 0.0, 1.0, 0.0, 1.02, thickness=SKIN)
    fk.shell(p, roof, stone, 14, 7, 0.0, 1.0, -1.0, TURF_V, thickness=TURF, lift=turf_lift)
    for v, step in ((-0.72, 0.14), (-0.4, 0.13), (-0.1, 0.14), (0.16, 0.14), (0.37, 0.11)):
        u = rng.uniform(0.0, 0.05)
        while u < 0.96:
            du = step * rng.uniform(0.8, 1.2)
            uc = u + du / 2
            n = fk.normal(roof, uc, v)
            tangent = roof(uc + 0.01, v) - roof(uc - 0.01, v)
            ln = tangent.length / 0.02 * du
            fk.pillow(p, None, (ln + 0.04, rng.uniform(0.4, 0.55), rng.uniform(0.14, 0.22)), stone, rng, soft=rng.random() < 0.7,
                      matrix=fk.surface_frame(fk.on(roof, uc, v + rng.uniform(-0.04, 0.04), turf_lift(uc, v) + 0.02), tangent, n)
                      @ Matrix.Rotation(rng.uniform(-0.25, 0.25), 4, "Z"))
            u += du
    # 草皮外坡两端的切面：逐级收小的叠石收头。
    for u_end, sgn in ((0.0, -1), (1.0, 1)):
        along = roof(u_end + 0.02 * sgn, -0.5) - roof(u_end, -0.5)
        along.z = 0.0
        along.normalize()
        for v, size in ((-0.86, 0.56), (-0.62, 0.52), (-0.38, 0.46), (-0.14, 0.4)):
            q = roof(u_end, v)
            top = q.z + turf_lift(u_end, v)
            fk.cobble(p, Vector((q.x, q.y, max(size * 0.3, top - TURF * 0.55))) + along * 0.12, (0.42, size, size * 0.75), stone, rng,
                      math.atan2(along.y, along.x) + rng.uniform(-0.2, 0.2), rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15),
                      soft=rng.random() < 0.5)
    fk.hide_rows(p, roof, hide, rng, [(0.34, 0.62, 6), (0.56, 0.84, 6), (0.78, 1.04, 5)], 0.0, 1.0, closed=False, lift=0.03,
                 drop=0.06, ragged=0.05)
    grid = []
    for r, (dz, dout) in enumerate(((0.05, 0.0), (-0.2, 0.05), (-0.42, 0.07))):
        row = []
        for c in range(10):
            u = -0.02 + 1.04 * c / 9
            d = front(u) - ell(sh_t(u))
            d.z = 0.0
            row.append(fk.on(roof, u, 1.04, 0.0) + d.normalized() * dout + Vector((0, 0, dz - (rng.uniform(0, 0.12) if r == 2 else 0.0))))
        grid.append(row)
    ft.panel(p, grid, 0.025, hide)
    for u in (0.17, 0.43, 0.66, 0.88):
        pts = [fk.on(roof, u, v, 0.1) for v in (0.36, 0.55, 0.72, 0.88, 1.04)]
        d = pts[-1] - pts[-2]
        d.z = 0.0
        hang = pts[-1] + d.normalized() * 0.1 - Vector((0, 0, 0.06))
        fk.rope_path(p, pts + [hang], hide, 0.02, 4)
        fk.weight_stone(p, hang, hide, stone, rng, 0.38, 0.3)
    # 弯梁、叉柱、椽子。
    beam = [fk.on(roof, u, 0.97, -BEAM) for u in (-0.05, 0.12, 0.3, 0.5, 0.7, 0.88, 1.05)]
    ft.sweep(p, ft.curve(beam, 2), 0.085, bone, 7)
    for u in (0.1, 0.5, 0.9):
        top = fk.on(roof, u, 0.97, -BEAM) - Vector((0, 0, 0.1))
        bd = (fk.on(roof, u + 0.02, 1.0, 0) - fk.on(roof, u - 0.02, 1.0, 0)).normalized()
        side = bd.cross(UP).normalized()
        foot = Vector((top.x + rng.uniform(-0.08, 0.08), top.y + rng.uniform(-0.08, 0.08), -0.38))
        fk.curved(p, [foot, foot.lerp(top, 0.5) + side * 0.04, top], bone, 0.11, 0.085, 3, 7)
        for k in (1, -1):
            ft.tube(p, top - Vector((0, 0, 0.05)), top + side * k * 0.16 + Vector((0, 0, 0.2)), 0.05, bone, 6, radius_end=0.035)
        ft.lashing(p, top - Vector((0, 0, 0.1)), UP, 0.1, hide, 2, 0.03, 0.01, 6)
        for k in range(3):
            a = 2 * math.pi * k / 3 + rng.uniform(-0.3, 0.3)
            fk.cobble(p, foot + Vector((math.cos(a) * 0.22, math.sin(a) * 0.22, 0.45)), (0.3, 0.25, 0.2), stone, rng, a)
    for u in (0.03, 0.18, 0.33, 0.5, 0.67, 0.82, 0.97):
        path = [fk.on(roof, u, v, -RAFT) for v in (-0.1, 0.25, 0.55, 0.85, 1.15)]
        ft.sweep(p, ft.curve(path, 2), [0.065 - 0.025 * i / 8 for i in range(9)], bone, 6)
    # 两端兽皮帘：北端放下，南端半卷。
    for u, rolled in ((0.0, False), (1.0, True)):
        grid = []
        for r in range(4):
            row = []
            t = r / 3
            for c in range(5):
                v = 0.06 + 0.88 * c / 4
                q = fk.on(roof, u, v, -SKIN - 0.02)
                bottom = 0.12 + (0.9 * (c / 4) ** 1.5 if rolled else rng.uniform(0.0, 0.1))
                row.append(Vector((q.x, q.y, q.z + (bottom - q.z) * t)))
            grid.append(row)
        ft.panel(p, grid, 0.03, hide)
        if rolled:
            a = fk.on(roof, u, 0.08, -SKIN)
            b = fk.on(roof, u, 0.92, -SKIN)
            fk.bundle(p, Vector((a.x, a.y, 0.95)), Vector((b.x, b.y, 1.0)), 0.12, hide, hide, rng)
    # 棚下干草褥。
    grid = []
    for r in range(4):
        v = 0.05 + 0.9 * r / 3
        grid.append([ell(sh_t(u), -0.45).lerp(front(u), v) + Vector((0, 0, 0.03 + 0.09 * math.sin(math.pi * (r / 3)) *
                                                                         math.sin(math.pi * u) + rng.uniform(0, 0.03)))
                     for u in (0.04 + 0.92 * c / 6 for c in range(7))])
    ft.panel(p, grid, 0.12, bone)
    for u, v in ((0.3, 0.62), (0.75, 0.78)):
        n = fk.normal(roof, u, v)
        fk.cobble(p, fk.on(roof, u, v, 0.17), (0.4, 0.34, 0.24), stone, rng, math.atan2(n.y, n.x), math.acos(max(-1.0, min(1.0, n.z))))


# ---------------------------------------------------------------------------
# 总装
# ---------------------------------------------------------------------------

def pen():
    p, stone, hide, bone, _ = fk.fauna_piece(KEY, hearth=False)
    rng = random.Random(7401)
    wall(p, stone, rng)
    wattle(p, hide, bone, rng, GATE + GAP + 0.04, SH0 + 0.01)
    wattle(p, hide, bone, rng, SH1 - 0.01, GATE + TAU - GAP - 0.04)
    shelter(p, stone, hide, bone, rng)
    off = 0.3 / 8.33
    door = pp.gate(p, ell(GATE - GAP + off), ell(GATE + GAP - off), nrm(GATE), stone, hide, bone, rng)
    tt = math.radians(-38)
    tv = ell(tt, -1.05)
    tan = Vector((-A * math.sin(tt), B * math.cos(tt), 0.0)).normalized()
    work0 = pp.trough(p, tv, math.atan2(tan.y, tan.x), stone, bone, hide, rng)
    work1 = pp.hay_pile(p, (2.6, 3.4), math.radians(-17), 1.55, 0.9, 1.0, stone, hide, bone, rng)
    pp.salt_lick(p, ell(math.radians(104), -1.25), stone, bone, rng)
    p.socket("socket.door", door)
    p.socket("socket.work.0", work0)
    p.socket("socket.work.1", work1)
    for i, xy in enumerate(((-6.3, 0.95), (-6.1, -1.15), (0.6, 0.3), (3.6, -1.4))):
        p.socket(f"socket.beast.{i}", (xy[0], xy[1], 0.0))
    pts = [v.co for v in p.bm.verts if v.co.z > -0.25]
    lo = Vector((min(q.x for q in pts), min(q.y for q in pts), 0.0))
    hi = Vector((max(q.x for q in pts), max(q.y for q in pts), 0.0))
    p.transform(Matrix.Translation(-(lo + hi) / 2))
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.6)
