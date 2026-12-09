"""巡裔半地下石屋 fauna-stone-hut（风隙营地的冬屋）：下沉地坑 + 干砌石环 + 骨肋草皮兽皮穹顶 + 东南下沉入口。

核心职责：地坑地面在 −0.9 米，地上只露 0.8–1.2 米的干砌野石环（西侧迎风高、东侧背风低），西半圈堆土护坡；
          穹顶为风形不对称（顶点偏东、西坡长缓、东坡陡），根部一圈草皮，上部四排瓦叠毛边兽皮，六根鲸肋状骨弓
          自草皮升起汇向烟孔骨圈，绳网与挂石压皮；烟孔西侧立兽皮风罩（开口朝东）；东南侧下沉入口：石阶下行、
          两侧石墙、三道弯杆拱上覆兽皮的短廊、颌骨门柱与鹿角门楣、拉开的门帘；西侧另砌一道立砌压顶的挡风弧墙；
          户外有牛粪饼垛与浮木、绷皮架、骨钉挂囊和门边坐石（门帘、绷皮架见 frontier_hd_fauna_b_hut_props）。
交互契约：stone_hut() 返回 kit_hd.finish_hd 的 (bld.fauna-stone-hut, 附件)；槽 stone / hide / bone / hearth（发光只给
          内门口光面、烟孔内沿与屋内余烬）；挂点 socket.door（廊口门槛、下沉地面 −0.8）、socket.smoke.0、socket.seat.0、
          socket.work.0；构建末尾整体平移使占地包围盒居中于原点。Blender 内 −Y 为正面，盛行风自 −X 吹来。
约束与禁忌：几何 z ≥ −1.2；占地 ≤ 11×11；不用锯材、钉子、金属与玻璃；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_fauna_b_hut_props as props
import frontier_hd_fauna_b_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

KEY = "fauna-stone-hut"
DOOR = math.radians(-50)
R_OUT, T_WALL = 3.45, 0.85
APEX, HOLE, EAVE = Vector((0.8, -0.15, 3.45)), 0.42, 3.22
FLOOR, PASS_Z = -0.9, -0.8
D = Vector((math.cos(DOOR), math.sin(DOOR), 0.0))
LAT = Vector((-math.sin(DOOR), math.cos(DOOR), 0.0))
BANK0, BANK1 = math.radians(108), math.radians(252)
WB_R = 5.0


def windward(a: float) -> float:
    return max(0.0, -math.cos(a))


def wall_top(a: float) -> float:
    return 1.0 - 0.17 * math.cos(a)


def bank_w(a: float) -> float:
    a %= 2 * math.pi
    if not BANK0 < a < BANK1:
        return 0.0
    return math.sin(math.pi * (a - BANK0) / (BANK1 - BANK0)) ** 0.8 * (0.55 + 0.45 * windward(a))


def bank_top(a: float) -> float:
    return (wall_top(a) - 0.32) * bank_w(a) ** 0.6


def roof(u: float, v: float) -> Vector:
    """风形穹顶：檐口在石环顶，顶环为偏东的烟孔；v=0 檐口、v=1 烟孔沿。西坡近锥面长缓，东坡穹起陡峭。"""
    a = 2 * math.pi * u
    e = Vector((EAVE * math.cos(a), EAVE * math.sin(a), wall_top(a) + 0.06))
    t = Vector((APEX.x + HOLE * math.cos(a), APEX.y + HOLE * math.sin(a), APEX.z))
    phi = v * math.pi / 2
    k = 0.68 + 0.22 * math.cos(a)
    fh = k * (1 - math.cos(phi)) + (1 - k) * v
    fz = k * math.sin(phi) + (1 - k) * v
    q = e.lerp(t, fh)
    q.z = e.z + (t.z - e.z) * fz
    return q


def at(r: float, lat: float = 0.0, z: float = 0.0) -> Vector:
    """入口坐标系：沿门向 r 米、左侧 lat 米、高 z。"""
    return D * r + LAT * lat + Vector((0.0, 0.0, z))


# ---------------------------------------------------------------------------
# 石环、护坡、挡风墙
# ---------------------------------------------------------------------------

def ring_wall(p, stone, rng):
    gap = 0.27
    rc = R_OUT - T_WALL / 2
    a0 = DOOR + gap
    path = fk.Path(fk.arc((0, 0), rc, a0, DOOR + 2 * math.pi - gap, 0.3))
    scale = (2 * math.pi - 2 * gap) / path.length

    def skip(s, z, side):
        return z < bank_top(a0 + s * scale) - 0.12

    fk.drystone(p, path, stone, rng, lambda s: wall_top(a0 + s * scale), T_WALL, base=FLOOR - 0.12, course_base=-0.28,
                top=0.72, faces=(1,), skip=skip, cap="slab", length=(0.5, 0.95))
    for a in (DOOR + gap - 0.02, DOOR - gap + 0.02):
        h = wall_top(a) + 0.2 - (PASS_Z - 0.1)
        fk.slab(p, (math.cos(a) * rc, math.sin(a) * rc, PASS_Z - 0.1 + h / 2), (0.82, 0.3, h), stone, rng, a, 0.0, 0.03)


def earth_bank(p, stone, rng):
    """西半圈护坡土：坡脚埋入地面，坡顶贴在石环中上部（上两层石头仍露出），两端高度与坡宽一起收到零。"""
    def surf(u, v):
        v = min(max(v, 0.0), 1.0)
        a = BANK0 + (BANK1 - BANK0) * u
        w = bank_w(a)
        r = R_OUT + 0.02 + (1 - v) ** 1.1 * 0.85 * w
        z = -0.25 + (bank_top(a) + 0.25) * math.sin(v * math.pi / 2)
        z += (0.06 + 0.07 * w) * (0.7 * math.sin(7.3 * a + 1.3 * v) + 0.3 * math.sin(19 * a + 4 * v)) * math.sin(math.pi * v)
        return Vector((math.cos(a) * r, math.sin(a) * r, z))

    fk.shell(p, surf, stone, 20, 4, 0.0, 1.0, 0.0, 1.0, thickness=0.14, soft=False)
    for k in range(16):
        u = (k + rng.uniform(0.15, 0.85)) / 16
        q = surf(u, rng.uniform(0.15, 0.75))
        size = rng.uniform(0.3, 0.6)
        fk.cobble(p, q + Vector((0, 0, 0.03)), (size, size * rng.uniform(0.6, 0.85), size * rng.uniform(0.4, 0.6)), stone, rng,
                  rng.uniform(0, 3), rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), soft=rng.random() < 0.5)


def windbreak(p, stone, rng):
    """西侧挡风弧墙：两面干砌、中段高两端低、立砌压顶，两端立石收头。"""
    a0, a1 = math.radians(143), math.radians(219)
    path = fk.Path(fk.arc((0, 0), WB_R, a0, a1, 0.3))
    L = path.length
    fk.drystone(p, path, stone, rng, lambda s: 0.55 + 0.75 * math.sin(math.pi * s / L) ** 0.6, 0.8, base=-0.45,
                course_base=-0.22, top=0.62, cap="upright", length=(0.45, 0.85))
    for a, h in ((a0 - 0.035, 1.25), (a1 + 0.035, 1.05)):
        fk.slab(p, (math.cos(a) * WB_R, math.sin(a) * WB_R, h / 2 - 0.3), (0.42, 0.85, h + 0.3), stone, rng, a + math.pi / 2, 0.0,
                rng.uniform(-0.06, 0.06))


# ---------------------------------------------------------------------------
# 穹顶
# ---------------------------------------------------------------------------

def dome(p, stone, hide, bone, glow, rng):
    u_door = DOOR / (2 * math.pi)
    fk.shell(p, roof, hide, 20, 6, u_door - 0.5 / 20, u_door + 1 - 0.5 / 20, 0.0, 1.0, closed_u=True, thickness=0.08,
             skip=lambda r, c: r == 0 and c == 0)
    fk.hide_rows(p, roof, hide, rng, [(0.12, 0.4, 10), (0.36, 0.62, 10), (0.58, 0.82, 8), (0.78, 1.0, 6)])
    turf(p, stone, rng)
    for deg in (28, 92, 158, 214, 262, 352):
        u = deg / 360
        uv = [(u + 0.014 * math.sin(3.0 * v + deg), v) for v in (0.04 + 0.96 * i / 11 for i in range(12))]
        radii = [0.17 if i == 0 else 0.135 - 0.065 * i / 11 for i in range(12)]
        ft.sweep(p, fk.surface_path(roof, uv, 0.15), [(r, r * 0.72) for r in radii], bone, 7)
    ft.sweep(p, [fk.on(roof, i / 16, 1.0, 0.08) for i in range(16)], 0.075, bone, 6, closed=True)
    ft.lathe(p, [(HOLE - 0.02, APEX.z + 0.03), (HOLE - 0.07, APEX.z - 0.3), (HOLE - 0.13, APEX.z - 0.3), (HOLE - 0.08, APEX.z + 0.03)],
             glow, 16, (APEX.x, APEX.y, 0.0), loop=True)
    for deg in (60, 125, 186, 238, 288, 334):
        u = deg / 360
        a = math.radians(deg)
        pts = fk.surface_path(roof, [(u, v) for v in (0.99 - 1.02 * i / 9 for i in range(10))], 0.115)
        out = Vector((math.cos(a), math.sin(a), 0.0))
        hang = pts[-1] + out * 0.16 - Vector((0, 0, 0.05))
        fk.rope_path(p, pts + [hang], hide, 0.022, 4)
        fk.weight_stone(p, hang, hide, stone, rng, 0.2, 0.28)
    for v in (0.47, 0.73):
        ft.sweep(p, [fk.on(roof, i / 30, v, 0.11) for i in range(30)], 0.02, hide, 4, closed=True)
    for u, v in ((0.08, 0.42), (0.33, 0.55), (0.47, 0.36), (0.6, 0.6), (0.71, 0.4)):
        n = fk.normal(roof, u, v)
        fk.cobble(p, fk.on(roof, u, v, 0.2), (0.36, 0.3, 0.22), stone, rng, math.atan2(n.y, n.x), math.acos(max(-1.0, min(1.0, n.z))))
    cowl(p, hide, bone, rng)


def turf_w(a: float) -> float:
    a %= 2 * math.pi
    t0, t1 = math.radians(92), math.radians(268)
    return math.sin(math.pi * (a - t0) / (t1 - t0)) ** 0.7 if t0 < a < t1 else 0.0


def turf(p, stone, rng):
    """迎风（西）半圈的草皮压檐：一条起伏的底垫 + 两层错缝叠放的草皮块，两端收薄；背风侧兽皮直接垂到石环顶。"""
    t0, t1, nu = math.radians(92), math.radians(268), 26
    grid = []
    for r in range(4):
        t = r / 3
        row = []
        for c in range(nu + 1):
            a = t0 + (t1 - t0) * c / nu
            w = turf_w(a)
            row.append(fk.on(roof, a / (2 * math.pi), -0.05 + (0.06 + 0.26 * w) * t, 0.02 + 0.12 * w * math.sin(math.pi * t) ** 0.6))
        grid.append(row)
    ft.panel(p, grid, 0.1, stone)
    for k, (v, need) in enumerate(((0.03, 0.15), (0.15, 0.5), (0.25, 0.85))):
        a = t0 + rng.uniform(0.02, 0.12)
        while a < t1 - 0.1:
            step = rng.uniform(0.55, 0.78) / 3.0
            mid = a + step / 2
            w = turf_w(mid)
            if w > need:
                u = mid / (2 * math.pi)
                n = fk.normal(roof, u, v)
                tangent = Vector((-math.sin(mid), math.cos(mid), 0.0))
                fk.pillow(p, None, (step * 3.0 + 0.04, rng.uniform(0.34, 0.56), rng.uniform(0.13, 0.24)), stone, rng, soft=rng.random() < 0.65,
                          matrix=fk.surface_frame(fk.on(roof, u, v + rng.uniform(-0.02, 0.02), 0.1 + 0.03 * k), tangent, n)
                          @ Matrix.Rotation(rng.uniform(-0.16, 0.16), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.1, 0.1), 4, "X"))
            a += step


def cowl(p, hide, bone, rng):
    """烟孔风罩：兽皮半圈立在西（迎风）侧并向东弯成兜帽，两根骨撑与顶缘弯杆。"""
    c = Vector((APEX.x, APEX.y, APEX.z))
    grid = []
    for r in range(4):
        t = r / 3
        grid.append([c + Vector((math.cos(al) * (HOLE + 0.1 - 0.1 * t) + 0.5 * t ** 1.8, math.sin(al) * (HOLE + 0.1) * (1 - 0.25 * t),
                                 0.02 + 0.5 * math.sin(t * math.pi / 2) - 0.08 * math.cos(al) ** 2 * t))
                     for al in (math.radians(85 + 190 * k / 6) for k in range(7))])
    ft.panel(p, grid, 0.03, hide)
    ft.sweep(p, [q + Vector((0, 0, 0.03)) for q in grid[-1]], 0.03, bone, 5)
    for q in (grid[-1][0], grid[-1][-1]):
        base = Vector((c.x + (q.x - c.x) * 1.05 - 0.2, c.y + (q.y - c.y) * 1.1, c.z - 0.05))
        fk.pole(p, base, q + Vector((0.02, 0, 0.14)), bone, 0.035, 0.025)
        ft.strip(p, q + Vector((0, 0, 0.1)), 0.9, 0.09, hide, rng, (1.0, 0.25))


# ---------------------------------------------------------------------------
# 下沉入口与屋内
# ---------------------------------------------------------------------------

def passage(p, stone, hide, bone, glow, rng):
    m = ft.place(at(3.7, 0, PASS_Z - 0.09), DOOR)
    hd.oblock(p, m, (0, 0, 0), (2.5, 1.5, 0.18), stone, facet=True)
    for side in (1, -1):
        pts = [at(6.05, side * 0.86), at(4.9, side * 0.9), at(3.1, side * 0.92)]
        if side == -1:
            pts.reverse()
        path = fk.Path(pts)
        L = path.length

        def height(s, side=side, L=L):
            r = 3.1 + (L - s if side == 1 else s) * (2.95 / L)
            return 0.52 if r < 4.9 else 0.52 - 0.36 * (r - 4.9) / 1.15

        fk.drystone(p, path, stone, rng, height, 0.62, base=PASS_Z - 0.12, course_base=-0.24, top=0.75, faces=(1,), cap="slab",
                    length=(0.42, 0.72))
    for k in range(4):
        z = PASS_Z + 0.2 * (k + 1)
        r = 5.0 + 0.27 * k
        fk.slab(p, at(r, 0, z - 0.09), (0.38, 1.28, 0.18), stone, rng, DOOR, 0.0, rng.uniform(-0.03, 0.03))
        if k:
            hd.oblock(p, ft.place(at(r, 0, (PASS_Z - 0.05 + z - 0.17) / 2), DOOR), (0, 0, 0), (0.34, 1.2, z - 0.17 - PASS_Z + 0.05),
                      stone, facet=True)
    for r in (3.3, 3.95, 4.62):
        ft.sweep(p, [at(r, math.cos(t) * 0.98, 0.42 + 1.18 * math.sin(t)) for t in (math.pi * i / 8 for i in range(9))], 0.05, bone, 6)
    grid = []
    for i in range(6):
        r = 2.92 + (4.82 - 2.92) * i / 5
        sag = 0.05 * math.sin(math.pi * ((r - 3.3) / 0.66 % 1.0))
        grid.append([at(r + (rng.uniform(-0.06, 0.06) if i == 5 else 0.0), math.cos(t) * 1.04, 0.47 + 1.25 * math.sin(t) - sag)
                     for t in (math.pi * c / 6 for c in range(7))])
    ft.panel(p, grid, 0.04, hide)
    grid = []
    for i in range(4):
        r = 3.7 + (5.0 - 3.7) * i / 3
        grid.append([at(r + (rng.uniform(-0.1, 0.05) if i == 3 else 0.0), math.cos(t) * 1.1, 0.52 + 1.3 * math.sin(t)
                        - (0.08 * i / 3 if 0 < c < 6 else 0.0)) for c, t in enumerate(-0.08 + (math.pi + 0.16) * c / 6 for c in range(7))])
    ft.panel(p, grid, 0.035, hide)
    for r, lat in ((3.5, 1.08), (4.4, -1.1), (4.05, 1.1), (3.3, -1.05)):
        fk.cobble(p, at(r, lat, 0.6), (0.34, 0.28, 0.22), stone, rng, DOOR)
    for r, z in ((3.3, 1.77), (3.95, 1.87)):
        fk.cobble(p, at(r, rng.uniform(-0.15, 0.15), z), (0.55, 0.5, 0.16), stone, rng, DOOR + rng.uniform(-0.3, 0.3))
    fk.rope_path(p, [at(3.95, math.cos(t) * 1.1, 0.5 + 1.3 * math.sin(t)) for t in (math.pi * i / 10 for i in range(11))], hide, 0.018)
    # 屋内：坑底地面、余烬火塘、内门口光面与半掩门帘。
    ft.lathe(p, [(0.0, FLOOR - 0.1), (2.72, FLOOR - 0.1), (2.72, FLOOR), (0.0, FLOOR)], stone, 16)
    fk.embers(p, (0.3, -0.05), 0.42, glow, stone, rng, 8, FLOOR)
    hd.oblock(p, ft.place(at(2.35, 0, (FLOOR + 1.4) / 2), DOOR), (0, 0, 0), (0.04, 1.4, 2.3), glow, facet=True)
    props.inner_flap(p, at, hide, bone, FLOOR)
    p.soot_points.extend([(0.3, -0.05, FLOOR + 0.3), tuple(at(4.85, 0, 1.3)), (APEX.x, APEX.y, APEX.z + 0.1)])


def stone_hut():
    p, stone, hide, bone, glow = fk.fauna_piece(KEY)
    rng = random.Random(7101)
    ring_wall(p, stone, rng)
    earth_bank(p, stone, rng)
    windbreak(p, stone, rng)
    dome(p, stone, hide, bone, glow, rng)
    passage(p, stone, hide, bone, glow, rng)
    props.mouth(p, at, stone, hide, bone, rng, PASS_Z)
    props.fuel_stack(p, (math.cos(math.radians(-115)) * 4.35, math.sin(math.radians(-115)) * 4.35), stone, hide, bone, rng,
                     math.radians(-25))
    work = props.hide_frame(p, (math.cos(math.radians(24)) * 4.55, math.sin(math.radians(24)) * 4.55), math.radians(-18), hide, bone, rng)
    p.socket("socket.work.0", work)
    for deg, z in ((-22, 0.72), (-8, 0.78), (6, 0.74)):
        a = math.radians(deg)
        fk.peg_bag(p, (math.cos(a) * (R_OUT + 0.02), math.sin(a) * (R_OUT + 0.02), z), (math.cos(a), math.sin(a), 0), bone, hide, rng,
                   rng.uniform(0.85, 1.15))
    seat = props.door_seat(p, at(5.55, -1.6), DOOR, stone, hide, rng)
    p.socket("socket.door", at(4.72, 0, PASS_Z))
    p.socket("socket.smoke.0", (APEX.x + 0.1, APEX.y, APEX.z + 0.25))
    p.socket("socket.seat.0", seat)
    lo = Vector((min(v.co.x for v in p.bm.verts if v.co.z > -0.25), min(v.co.y for v in p.bm.verts if v.co.z > -0.25), 0))
    hi = Vector((max(v.co.x for v in p.bm.verts if v.co.z > -0.25), max(v.co.y for v in p.bm.verts if v.co.z > -0.25), 0))
    p.transform(Matrix.Translation(-(lo + hi) / 2))
    return hd.finish_hd(p, ground_z=-0.3, rust_height=1.0)
