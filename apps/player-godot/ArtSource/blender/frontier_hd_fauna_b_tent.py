"""巡裔迁徙皮帐两款：fauna-hide-tent（家庭帐 ≈6 米，风形不对称弯杆穹帐）与 fauna-hide-tent-b（双人斜脊窝棚 ≈4 米）。

核心职责：家庭帐——蛋形底盘，西（迎风）端长而低地贴向地面、东端陡起，四排瓦叠毛边兽皮，迎风半边压着四根弯杆风肋，
          顶部骨圈烟口与交叉杆梢、小风罩；东南背风侧开门（弯杆门框），门前两根撑杆挑起兽皮遮檐并以拉绳压石；
          四周拉绳压石、迎风侧底边压一排石头；门边斜靠背架与皮卷；屋内余烬与被火光照亮的内壁（发光槽）。
          窝棚——一根斜脊杆西端着地、东端架在交叉的双脚杆上，兽皮沿脊披到两侧地面、底边压石，东口一片皮帘用木棍撑成
          遮檐；门前小火塘（余烬发光）、卷皮坐垫、骨橇与驮包（器物见 frontier_hd_fauna_b_tent_props）。
交互契约：hide_tent() / hide_tent_b() 返回 kit_hd.finish_hd 的 (bld.<key>, 附件)；槽 hide / bone / stone / hearth；
          挂点：socket.door（门口地面）、socket.seat.0（遮檐下坐处）、socket.smoke.0（家庭帐烟口）、socket.fire.0（窝棚火塘）；
          末尾整体平移使占地包围盒居中。盛行风自 −X 吹来。
约束与禁忌：几何 z ≥ −0.4；不用锯材、钉子、金属与玻璃；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_fauna_b_kit as fk
import frontier_hd_fauna_b_tent_props as tp
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

CX, TOP, VENT, H = -0.55, Vector((0.35, 0.0, 2.95)), 0.27, 2.95
DOOR = math.radians(-32)
DOOR_U, DOOR_V = 0.052, 0.6


def base_pt(a: float) -> Vector:
    """蛋形底盘：西端（cos<0）伸长到约 3 米，东端约 2.1 米。"""
    ax = 2.5 - 0.45 * math.cos(a)
    return Vector((CX + ax * math.cos(a), 2.2 * math.sin(a), 0.0))


def tent(u: float, v: float) -> Vector:
    a = 2 * math.pi * u
    e = base_pt(a)
    t = Vector((TOP.x + VENT * math.cos(a), TOP.y + VENT * math.sin(a), TOP.z))
    phi = v * math.pi / 2
    k = 0.6 + 0.32 * math.cos(a - DOOR * 0.5)
    fh = k * (1 - math.cos(phi)) + (1 - k) * v ** 0.8 if v > 0 else k * (1 - math.cos(phi)) + (1 - k) * v
    fz = k * math.sin(phi) + (1 - k) * v ** 1.6 if v > 0 else k * math.sin(phi) + (1 - k) * v
    q = e.lerp(t, fh)
    q.z = e.z + (t.z - e.z) * fz - 0.04
    return q


def _door_dir() -> tuple[Vector, Vector]:
    d = Vector((math.cos(DOOR), math.sin(DOOR), 0.0))
    return d, Vector((-d.y, d.x, 0.0))


def _recenter(p) -> None:
    pts = [v.co for v in p.bm.verts if v.co.z > -0.25]
    lo = Vector((min(q.x for q in pts), min(q.y for q in pts), 0.0))
    hi = Vector((max(q.x for q in pts), max(q.y for q in pts), 0.0))
    p.transform(Matrix.Translation(-(lo + hi) / 2))


def hide_tent():
    """家庭迁徙帐（约 6 米）：风形蛋穹 + 毛边瓦叠兽皮 + 迎风风肋 + 东南门与遮檐。"""
    p, stone, hide, bone, glow = fk.fauna_piece("fauna-hide-tent")
    rng = random.Random(7303)
    ud = DOOR / (2 * math.pi)
    nu = round(1 / (2 * DOOR_U))
    fk.shell(p, tent, hide, nu, 5, ud - 0.5 / nu, ud + 1 - 0.5 / nu, 0.0, 1.0, closed_u=True, thickness=0.06,
             skip=lambda r, c: c == 0 and r < 3)
    side = (ud + DOOR_U, ud + 1 - DOOR_U)
    fk.hide_rows(p, tent, hide, rng, [(0.0, 0.33, 8), (0.28, 0.62, 7)], side[0], side[1], closed=False, ragged=0.06, drop=0.08)
    fk.hide_rows(p, tent, hide, rng, [(0.58, 0.82, 6), (0.78, 1.0, 5)], ragged=0.05)
    # 门框弯杆：沿门洞边缘从地面起拱。
    arch = [fk.on(tent, ud - DOOR_U, v, 0.08) for v in (0.0, 0.2, 0.4, DOOR_V)]
    arch += [fk.on(tent, ud - DOOR_U + 2 * DOOR_U * i / 4, DOOR_V + 0.02 * math.sin(math.pi * i / 4), 0.08) for i in range(1, 4)]
    arch += [fk.on(tent, ud + DOOR_U, v, 0.08) for v in (DOOR_V, 0.4, 0.2, 0.0)]
    ft.sweep(p, ft.curve([q - Vector((0, 0, 0.1)) if i in (0, len(arch) - 1) else q for i, q in enumerate(arch)], 2), 0.05, bone, 6)
    # 顶圈、交叉杆梢、风罩。
    ft.sweep(p, [fk.on(tent, i / 14, 1.0, 0.06) for i in range(14)], 0.06, bone, 6, closed=True)
    for k, deg in enumerate((40, 130, 220, 310)):
        a = math.radians(deg + 15)
        q = fk.on(tent, (deg + 15) / 360, 0.86, 0.1)
        tip = Vector((TOP.x - math.cos(a) * 0.45, TOP.y - math.sin(a) * 0.45, TOP.z + rng.uniform(0.55, 0.8)))
        fk.pole(p, q, tip, bone, 0.05, 0.03)
    grid = []
    for r in range(3):
        t = r / 2
        grid.append([Vector((TOP.x + math.cos(al) * (VENT + 0.08) + 0.3 * t ** 1.6, math.sin(al) * (VENT + 0.08) * (1 - 0.2 * t), TOP.z + 0.03 + 0.42 * t))
                     for al in (math.radians(100 + 160 * c / 4) for c in range(5))])
    ft.panel(p, grid, 0.025, hide)
    ft.strip(p, grid[-1][0] + Vector((0, 0, 0.02)), 0.8, 0.08, hide, rng, (1.0, 0.2))
    ft.strip(p, grid[-1][-1] + Vector((0, 0, 0.02)), 0.7, 0.08, hide, rng, (1.0, -0.2))
    # 迎风风肋：弯树苗压在西半边兽皮外，脚插地。
    for deg in (118, 152, 186, 218, 248):
        u = deg / 360
        path = fk.surface_path(tent, [(u + 0.01 * math.sin(4 * v), v) for v in (0.0, 0.14, 0.3, 0.46, 0.62, 0.78, 0.9)], 0.13)
        path[0] = path[0] - Vector((0, 0, 0.2))
        ft.sweep(p, ft.curve(path, 2), [0.055 - 0.02 * i / 12 for i in range(13)], bone, 6)
    # 拉绳压石与底边压石。
    for deg in (68, 132, 228, 292):
        a = math.radians(deg)
        b = base_pt(a)
        out = (b - Vector((CX, 0, 0))).normalized()
        out.z = 0.0
        fk.tie_down(p, fk.on(tent, deg / 360, 0.5, 0.12), b + out * rng.uniform(0.7, 0.85), hide, stone, rng, 0.04, 0.34)
    a = math.radians(96)
    while a < math.radians(266):
        b = base_pt(a)
        out = Vector((b.x - CX, b.y, 0.0)).normalized()
        size = rng.uniform(0.3, 0.46)
        fk.pillow(p, b + out * 0.12 + Vector((0, 0, size * 0.22)), (size, size * 0.75, size * 0.55), stone, rng, a + math.pi / 2,
                  rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))
        a += size / 2.6 + rng.uniform(0.02, 0.08)
    # 门前遮檐与屋内。
    d, s = _door_dir()
    door_base = base_pt(DOOR)
    lintel = fk.on(tent, ud, DOOR_V, 0.12)
    tops = []
    for k in (1, -1):
        foot = door_base + d * 1.3 + s * k * 1.05
        top = foot + Vector((0, 0, 2.05))
        fk.pole(p, foot - Vector((0, 0, 0.25)), top + Vector((0, 0, 0.18)), bone, 0.05, 0.035)
        fk.tie_down(p, top + Vector((0, 0, 0.1)), foot + d * 0.4 + s * k * 0.55, hide, stone, rng, 0.03, 0.3)
        tops.append(top)
    grid = []
    for r in range(4):
        t = r / 3
        row = []
        for c in range(5):
            w = c / 4
            edge = lintel + s * (1.0 - 2.0 * w) * (0.95 + 0.1 * t)
            far = tops[0].lerp(tops[1], w)
            q = edge.lerp(far + d * 0.12, t) - Vector((0, 0, 0.12 * math.sin(math.pi * t) * (0.6 + 0.4 * math.sin(math.pi * w))))
            row.append(q + (Vector((0, 0, -rng.uniform(0.0, 0.08))) if r == 3 else Vector()))
        grid.append(row)
    ft.panel(p, grid, 0.03, hide)
    floor_c = door_base - d * 1.2
    ft.lathe(p, [(0.0, 0.0), (1.25, 0.0), (1.2, 0.035), (0.0, 0.04)], hide, 12, (floor_c.x, floor_c.y, 0.0))
    fk.embers(p, floor_c - d * 0.25, 0.3, glow, stone, rng, 7, 0.03)
    hd.oblock(p, ft.place(floor_c - d * 1.15 + Vector((0, 0, 0.95)), DOOR), (0, 0, 0), (0.03, 1.5, 1.5), glow, facet=True)
    tp.door_flap_rolled(p, tent, ud, DOOR_U, DOOR_V, hide, rng)
    tp.pack_frame(p, base_pt(math.radians(-78)), math.radians(-78), bone, hide, rng)
    seat = tp.seat_roll(p, door_base + d * 0.9 - s * 0.55, DOOR + math.pi / 2, hide, stone, rng)
    p.soot_points.extend([(TOP.x, TOP.y, TOP.z), tuple(floor_c)])
    p.socket("socket.door", door_base + d * 0.15)
    p.socket("socket.seat.0", seat)
    p.socket("socket.smoke.0", (TOP.x + 0.08, TOP.y, TOP.z + 0.2))
    _recenter(p)
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.8)


# ---------------------------------------------------------------------------
# 双人斜脊窝棚
# ---------------------------------------------------------------------------

RIDGE0, RIDGE1 = Vector((-1.95, 0.0, 0.08)), Vector((1.0, 0.0, 2.28))


def lean(u: float, v: float) -> Vector:
    """u 横跨（0 南地面 → 1 北地面），v 自东口（0）到西端（1）。"""
    v = min(max(v, 0.0), 1.0)
    t = 1 - v
    ridge = RIDGE0.lerp(RIDGE1, t)
    ridge.z = RIDGE0.z + (RIDGE1.z - RIDGE0.z) * t ** 0.85
    half = 0.5 + 0.82 * t ** 0.8
    sgn = 2 * u - 1
    z = ridge.z * (1 - abs(sgn) ** 1.15) - 0.04 * abs(sgn)
    bulge = 0.08 * math.sin(math.pi * u) * t
    return Vector((ridge.x - 0.18 * abs(sgn) * t, sgn * (half + bulge), z))


def hide_tent_b():
    """双人斜脊窝棚（约 4 米）：斜脊杆 + 交叉双脚杆 + 披挂兽皮 + 压石 + 撑起的门帘遮檐 + 门前小火塘。"""
    p, stone, hide, bone, glow = fk.fauna_piece("fauna-hide-tent-b")
    rng = random.Random(7313)
    fk.shell(p, lean, hide, 8, 5, 0.0, 1.0, 0.0, 1.0, thickness=0.05)
    fk.hide_rows(p, lean, hide, rng, [(0.0, 0.42, 3), (0.36, 0.74, 2), (0.68, 1.0, 2)], 0.0, 1.0, closed=False, ragged=0.04,
                 drop=0.07, lift=0.035)
    ft.sweep(p, [RIDGE0 - Vector((0.2, 0, 0.3)), RIDGE0.lerp(RIDGE1, 0.5) + Vector((0, 0, 0.12)), RIDGE1 + Vector((0.42, 0, 0.36))],
             [0.07, 0.065, 0.05], bone, 7)
    for k in (1, -1):
        foot = Vector((RIDGE1.x + 0.25, k * 1.18, -0.2))
        fk.pole(p, foot, RIDGE1 + Vector((-0.1 * k, -k * 0.35, 0.42)) + Vector((0.05, 0, 0.0)), bone, 0.055, 0.04, bow=0.04)
    ft.lashing(p, RIDGE1 + Vector((0.02, 0, 0.1)), Vector((0.6, 0, 0.8)), 0.09, hide, 3, 0.035)
    for k in range(9):
        u = 0.03 if k % 2 == 0 else 0.97
        v = (k // 2 + 0.3 + rng.uniform(0, 0.4)) / 4.6
        q = lean(u, v)
        size = rng.uniform(0.3, 0.44)
        fk.pillow(p, q + Vector((0, (0.12 if u > 0.5 else -0.12), size * 0.25)), (size, size * 0.8, size * 0.55), stone, rng,
                  rng.uniform(0, 3), rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))
    for v in (0.3, 0.62):
        ft.sweep(p, [fk.on(lean, u, v, 0.1) for u in (0.02 + 0.96 * i / 8 for i in range(9))], 0.018, hide, 4)
    tp.prop_flap(p, lean, RIDGE1, hide, bone, stone, rng)
    floor_c = Vector((RIDGE1.x - 0.9, 0.0, 0.0))
    ft.lathe(p, [(0.0, 0.0), (0.85, 0.0), (0.8, 0.035), (0.0, 0.04)], hide, 10, floor_c)
    hd.oblock(p, ft.place(Vector((RIDGE1.x - 1.75, 0.0, 0.55)), 0.0), (0, 0, 0), (0.03, 1.1, 0.7), glow, facet=True)
    fire = Vector((RIDGE1.x + 1.12, -0.4, 0.0))
    fk.embers(p, fire, 0.32, glow, stone, rng, 8, 0.0)
    tp.fire_sticks(p, fire, bone, hide, rng)
    seat = tp.seat_roll(p, fire + Vector((0.15, -0.85, 0.0)), 0.25, hide, stone, rng)
    tp.sled(p, Vector((-0.55, 1.75, 0.0)), 0.12, bone, hide, rng)
    p.soot_points.extend([tuple(fire), tuple(RIDGE1)])
    p.socket("socket.door", (RIDGE1.x + 0.2, 0.0, 0.0))
    p.socket("socket.seat.0", seat)
    p.socket("socket.fire.0", fire)
    _recenter(p)
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.8)
