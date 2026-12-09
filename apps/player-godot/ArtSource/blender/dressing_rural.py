"""城郊农用与路旁装点资产：拱棚温室、农用棚屋（柴棚）、半埋雪中的履带运输车残骸、纪念石堆。

核心职责：温室=九道镀锌拱杆 + 檩条 + 带垂度的薄膜（前侧卷膜通风口、背面撕口与补丁）+ 木板山墙与对开门 + 棚内苗床与暖管（radiator）
          + 门外铁炉（炉门微光）与烟囱、水桶、压膜旧轮胎与沙袋；棚屋=竖向木板墙（门窗洞、木百叶）+ 正弦瓦楞铁皮双坡顶（错位、掀起、缺片）
          + 西侧披棚与两垛劈柴、原木垛、劈柴墩与斧、锯马、木梯、铁皮烟囱；残车=履带底盘、驾驶室（碎窗）、货斗（断栏、塌篷杆、货箱油桶），
          整车侧倾下陷，迎风面与货斗里堆满风积雪；石堆=基石环 + 收分码放的乱石 + 铁轨立柱与横杆、铁名牌、冻硬的布条、旧钢盔与马灯。
交互契约：返回 (对象, extra)。温室 glow 槽 role radiator（暖管与炉门，只在通风口和门洞里看得见）；残车 roof 槽为 env.grayharbor.snow 风积雪。
约束与禁忌：名牌不写可读文字；布条只用一种褪色红；雪丘是风积造型（几何），顶面积雪仍由着色器参数叠加。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import UP, place


def _hoop(n_arc: int = 13):
    pts = [(-3.0, 0.0), (-3.0, 0.45)]
    pts += [(3.0 * math.cos(t), 0.9 + 2.3 * math.sin(t)) for t in (math.pi * (1 - i / (n_arc - 1)) for i in range(n_arc))]
    return pts + [(3.0, 0.45), (3.0, 0.0)]


def greenhouse_tunnel():
    """拱棚温室：16×6 米、拱高 3.2 米；九道镀锌拱杆与三道檩条，薄膜在两拱之间下垂；前侧卷膜通风口露出苗床与暖管微光，
    背面上部一处撕口、正面三块补丁；西端木板山墙带对开门（一扇半开），东端带百叶通风窗；门外铁炉与烟囱、水桶、压膜轮胎与沙袋。"""
    asset = "greenhouse-tunnel"
    names = dk.slots(asset, ("trim.fabric.canvas", (0.8, 0.82, 0.78), 1.5),
                     ("trim.wood.planks", (0.52, 0.47, 0.4), 1.2),
                     ("trim.metal.painted", (0.55, 0.57, 0.57), 1.0, 1.0),
                     ("trim.metal.painted", (1.0, 0.55, 0.25), 1.0, 0.0, {"role": "radiator"}))
    film, wood, metal, glow = names
    p = dk.piece(asset, names)
    rng = random.Random(7101)
    hoop = _hoop()
    normals = []
    for i, (y, z) in enumerate(hoop):
        ya, za = hoop[max(0, i - 1)]
        yb, zb = hoop[min(len(hoop) - 1, i + 1)]
        t = Vector((0, yb - ya, zb - za)).normalized()
        n = Vector((0, t.z, -t.y))
        normals.append(n if Vector((0, y, z - 0.9)).dot(n) >= 0 else -n)
    for k in range(9):
        x = -8.0 + 2.0 * k
        ft.sweep(p, [Vector((x, y, z)) for y, z in hoop], 0.03, metal, 6)
        for y in (-3.0, 3.0):
            ft.tube(p, (x, y, -0.4), (x, y, 0.05), 0.045, metal, 6)
    for i in (5, 8, 11):
        q = Vector((0.0, *hoop[i])) - normals[i] * 0.17
        ft.tube(p, (-8.0, q.y, q.z), (8.0, q.y, q.z), 0.025, metal, 5)
    for y in (-3.04, 3.04):
        dk.plank(p, (0.0, y, 0.14), (16.1, 0.06, 0.26), wood)
    vent = range(1, 15)
    grid = []
    for r in range(17):
        x = -8.0 + r
        sag = 0.0 if r % 2 == 0 else 0.12
        grid.append([Vector((x, y, z)) + n * (0.035 - sag * (1.0 if 2 < i < len(hoop) - 3 else 0.3)) for i, ((y, z), n) in
                     enumerate(zip(hoop, normals))])

    def skip(r, c):
        return (r in vent and c < 2) or (r in (10, 11) and c == 12)

    ft.panel(p, grid, 0.012, film, soft=True, skip=skip)
    ft.sweep(p, [Vector((x, -3.08, 0.98)) for x in (-7.0, -3.0, 1.0, 5.0, 7.0)], 0.09, film, 8)
    for x in (10.3, 10.6, 10.8):
        ft.strip(p, grid[10][13] + Vector((x - 10.5, 0.05, 0.02)), rng.uniform(0.4, 0.8), 0.22, film, rng, (0.3, 1.0), 0.01)
    for r0, c0 in ((3, 8), (12, 10)):
        patch = [[grid[r0 + dr][c0 + dc] + normals[c0 + dc] * 0.02 for dc in (0, 1, 2)] for dr in (0, 1, 2)]
        ft.panel(p, patch, 0.008, film, soft=True)
    # 山墙：西端对开门、东端百叶窗。
    for end, origin, along in ((-1, (-8.05, 3.0, 0.0), (0, -1, 0)), (1, (8.05, -3.0, 0.0), (0, 1, 0))):
        m = dk.basis(origin, along)
        boards = 20
        for b in range(boards):
            x0, x1 = 6.0 * b / boards + 0.006, 6.0 * (b + 1) / boards - 0.006
            ys = [origin[1] + along[1] * x for x in (x0, x1)]
            tops = [0.9 + 2.3 * math.sqrt(max(0.0, 1 - (y / 3.0) ** 2)) for y in ys]
            mid = (x0 + x1) / 2
            if end < 0 and 2.3 < mid < 3.7:
                dk.slab(p, m, x0, x1, 2.15, tops[0], tops[1], 0.04, wood)
            elif end > 0 and 2.2 < mid < 3.8:
                dk.slab(p, m, x0, x1, -0.1, 1.6, 1.6, 0.04, wood)
                dk.slab(p, m, x0, x1, 2.4, tops[0], tops[1], 0.04, wood)
            else:
                dk.slab(p, m, x0, x1, -0.1, tops[0] + rng.uniform(-0.03, 0.03), tops[1], 0.04, wood)
        for x in ((2.25, 3.75) if end < 0 else (2.15, 3.85)):
            dk.slab(p, m, x - 0.07, x + 0.07, -0.1, 2.25, 2.25, 0.08, wood, y0=0.04)
        dk.slab(p, m, 2.18, 3.82, 2.1 if end < 0 else 2.35, 2.24 if end < 0 else 2.47, 2.24 if end < 0 else 2.47, 0.08, wood, y0=0.04)
        if end > 0:
            for i in range(5):
                z = 1.68 + i * 0.14
                dk.slab(p, m, 2.25, 3.75, z, z + 0.1, z + 0.1, 0.05, wood, y0=0.06 - 0.03 * (i % 2))
    hinge = Vector((-8.1, 0.7, 0.05))
    for i, (h, ang) in enumerate(((hinge, math.radians(65)), (Vector((-8.1, -0.7, 0.05)), math.radians(-8)))):
        u = Vector((-math.sin(ang), -math.cos(ang), 0)) if i == 0 else Vector((-math.sin(ang), math.cos(ang), 0))
        c = h + u * 0.34 + UP * 1.03
        dk.block(p, dk.frame3(c, u, UP), (0.68, 2.0, 0.05), wood)
        dk.block(p, dk.frame3(c + u.cross(UP) * 0.03, u, UP), (0.6, 0.12, 0.04), wood)
    # 棚内苗床与暖管。
    for y in (-1.55, 1.55):
        for sy in (-0.6, 0.6):
            dk.plank(p, (0.0, y + sy, 0.25), (14.4, 0.05, 0.5), wood)
        for x in (-7.2, 7.2):
            dk.plank(p, (x, y, 0.25), (0.05, 1.2, 0.5), wood)
        dk.mound(p, (0.0, y, 0.38), 7.1, 0.58, 0.14, wood, rng, 0.0, 0.03, 12)
        ft.tube(p, (-7.6, y - 0.75, 0.18), (7.4, y - 0.75, 0.18), 0.05, glow, 8)
        ft.tube(p, (-7.6, y + 0.75, 0.18), (7.4, y + 0.75, 0.18), 0.05, glow, 8)
    # 门外铁炉与烟囱、水桶、压膜轮胎、沙袋。
    stove = Vector((-9.0, -1.9, 0.0))
    dk.plank(p, stove + Vector((0, 0, 0.5)), (0.8, 0.6, 0.8), metal)
    dk.plank(p, stove + Vector((-0.41, 0, 0.45)), (0.03, 0.34, 0.26), glow)
    for i in range(3):
        dk.plank(p, stove + Vector((-0.43, 0, 0.36 + i * 0.09)), (0.02, 0.36, 0.025), metal, facet=True)
    for dx in (-0.3, 0.3):
        for dy in (-0.22, 0.22):
            ft.tube(p, stove + Vector((dx, dy, 0.0)), stove + Vector((dx, dy, 0.12)), 0.03, metal, 5)
    flue = [stove + Vector((0.1, 0.0, 0.9)), stove + Vector((0.1, 0.0, 1.6)), Vector((-8.4, -1.9, 2.0)), Vector((-8.1, -1.9, 2.0))]
    ft.sweep(p, ft.curve(flue, 3), 0.07, metal, 8)
    ft.tube(p, stove + Vector((0.1, 0.0, 1.5)), stove + Vector((0.1, 0.0, 3.9)), 0.07, metal, 8)
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.04, 0.16), (0.0, 0.17)], metal, 8, stove + Vector((0.1, 0.0, 3.95)), soft=False)
    p.soot_points.append(tuple(stove + Vector((0.1, 0.0, 4.0))))
    for q in ((-8.7, 1.6), (-9.2, 2.1)):
        dk.drum(p, (q[0], q[1], 0.0), metal)
    for x in (-6.0, -2.5, 1.0, 4.5):
        dk.ring(p, (x, 3.25, 0.12), (0, 1, 0.25), 0.33, 0.1, metal, 12, 6)
    dk.sandbag_wall(p, (-7.6, -3.25, 0.0), (7.6, -3.25, 0.0), 1, film, rng, (0.62, 0.32, 0.14), drop=lambda i, r: i % 5 == 3)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.0)
    return obj, {"sockets": sockets, "collision": "box 16.2 × 6.2 × 3.3 m",
                 "notes": "door at the -X gable; rolled-up vent along the +Z side shows the warm heating pipes (role radiator)"}


def farm_shed():
    """农用棚屋（含披棚约 9.5×5 米）：竖向木板墙（门半开、木百叶窗）、正弦瓦楞铁皮双坡顶（错位、一片掀起、一处缺片露出檩条）、
    西侧单坡披棚下两垛劈柴，屋外原木垛、劈柴墩与斧、锯马、靠墙木梯、雨水桶与铁皮烟囱。"""
    asset = "farm-shed"
    names = dk.slots(asset, ("trim.wood.planks", (0.56, 0.5, 0.43), 1.2),
                     ("trim.metal.corrugated", (0.6, 0.58, 0.54), 1.5, 1.0),
                     ("trim.nature.bark", (0.47, 0.41, 0.35), 1.0))
    wood, tin, log, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(7202)
    x0, x1, hy, eave, ridge = -3.5, 1.5, 2.0, 2.3, 3.5

    def top(y):
        return eave + (ridge - eave) * (1 - abs(y) / hy)

    walls = (((x0, -hy), (x1, -hy)), ((x1, -hy), (x1, hy)), ((x1, hy), (x0, hy)), ((x0, hy), (x0, -hy)))
    for w, ((xa, ya), (xb, yb)) in enumerate(walls):
        m = dk.basis((xa, ya, 0.0), (xb - xa, yb - ya, 0.0))
        length = math.hypot(xb - xa, yb - ya)
        x = 0.0
        while x < length - 0.05:
            bw = min(length - x, rng.uniform(0.24, 0.34))
            a, b = x + 0.008, x + bw - 0.008
            x += bw
            wa, wb = [Vector((xa, ya, 0)).lerp(Vector((xb, yb, 0)), t / length) for t in (a, b)]
            ta, tb = (eave, eave) if w in (0, 2) else (top(wa.y), top(wb.y))
            lean = rng.uniform(-0.012, 0.012)
            if w == 0 and 1.7 < (a + b) / 2 < 2.8:
                dk.slab(p, m, a, b, 2.0, ta, tb, 0.03, wood, y0=lean)
            elif w == 0 and 3.6 < (a + b) / 2 < 4.4:
                dk.slab(p, m, a, b, 0.18, 1.0, 1.0, 0.03, wood, y0=lean)
                dk.slab(p, m, a, b, 1.65, ta, tb, 0.03, wood, y0=lean)
            else:
                dk.slab(p, m, a, b, 0.18, ta + rng.uniform(-0.02, 0.0), tb, 0.03, wood, y0=lean)
        for z in (0.5, 1.7):
            if w != 0:
                dk.slab(p, m, 0.1, length - 0.1, z, z + 0.12, z + 0.12, 0.04, wood, y0=-0.03)
    for cx in (x0, x1):
        for cy in (-hy, hy):
            ft.tube(p, (cx, cy, -0.2), (cx, cy, eave + 0.05), 0.09, log, 8)
    for cy in (-hy, hy):
        ft.tube(p, (x0 - 0.1, cy, 0.09), (x1 + 0.1, cy, 0.09), 0.1, log, 8)
    door = Vector((x0 + 1.72, -hy - 0.04, 0.2))
    ang = math.radians(55)
    u = Vector((math.cos(ang), -math.sin(ang), 0))
    for i in range(4):
        dk.block(p, dk.frame3(door + u * (0.13 + i * 0.255) + UP * 0.92, u, UP), (0.24, 1.8, 0.035), wood)
    for z in (0.35, 1.5):
        dk.block(p, dk.frame3(door + u * 0.52 + UP * z + u.cross(UP) * 0.035, u, UP), (0.96, 0.12, 0.03), wood)
    dk.block(p, dk.frame3(door + u * 0.52 + UP * 0.92 + u.cross(UP) * 0.035, u, Vector((0, 0, 1)) + u * 0.75), (0.1, 1.45, 0.03), wood)
    for side in (-1, 1):
        hinge = Vector((x0 + (3.6 if side < 0 else 4.4), -hy - 0.05, 1.0))
        dk.block(p, dk.frame3(hinge + Vector((side * 0.3, -0.25 * 0.6, 0.32)), (side * 0.55, -0.83, 0), UP), (0.42, 0.66, 0.03), wood)
    # 屋面：檩条、瓦楞板（错位、掀起、缺片）、屋脊盖板、山墙封檐板。
    over = 0.35
    for side in (-1, 1):
        for t in (0.15, 0.5, 0.85):
            y = side * hy * t
            ft.tube(p, (x0 - over, y, top(y) - 0.05), (x1 + over, y, top(y) - 0.05), 0.07, log, 7)
        slope = Vector((0, -side * (hy + over), ridge - (eave - over * (ridge - eave) / hy))).normalized()
        start = Vector((0, side * (hy + over), eave - over * (ridge - eave) / hy))
        normal = Vector((1, 0, 0)).cross(slope) * (1 if side < 0 else -1)
        length = (Vector((0, 0, ridge)) - start).length + 0.05
        count = 7
        width = (x1 - x0 + 2 * over) / count
        for i in range(count):
            if side > 0 and i == 4:
                continue
            xc = x0 - over + width * (i + 0.5)
            origin = start + Vector((xc + rng.uniform(-0.03, 0.03), 0, 0)) + normal * 0.06
            m = dk.frame3(origin, (1 if side < 0 else -1, 0, 0), slope)
            if side < 0 and i == 2:
                m = m @ Matrix.Translation((0, length, 0)) @ Matrix.Rotation(math.radians(-8), 4, "X") @ Matrix.Translation((0, -length, 0))
            dk.sheet(p, m @ Matrix.Rotation(rng.uniform(-0.015, 0.015), 4, "Z"), width + 0.1, length, tin, 0.15, 0.03)
    for sy in (-1, 1):
        dk.plank(p, (x0 / 2 + x1 / 2, sy * 0.14, ridge + 0.1), (x1 - x0 + 2 * over, 0.32, 0.02), tin, roll=sy * 0.54)
    for gx in (x0 - over + 0.03, x1 + over - 0.03):
        for sy in (-1, 1):
            a, b = Vector((gx, 0, ridge + 0.02)), Vector((gx, sy * (hy + over), eave - over * (ridge - eave) / hy + 0.02))
            dk.block(p, dk.frame3((a + b) / 2, b - a, (sy, 0, 0)), ((b - a).length, 0.03, 0.2), wood)
    pipe = Vector((0.4, 1.0, top(1.0)))
    ft.tube(p, pipe - UP * 0.3, pipe + UP * 1.2, 0.08, tin, 8)
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.05, 0.14), (0.0, 0.15)], tin, 8, pipe + UP * 1.24, soft=False)
    p.soot_points.append(tuple(pipe + UP * 1.3))
    # 西侧披棚与劈柴垛。
    lx = x0 - 3.0
    for y in (-1.9, 0.0, 1.9):
        ft.tube(p, (lx, y, -0.2), (lx + rng.uniform(-0.04, 0.04), y, 1.82), 0.08, log, 7)
    ft.tube(p, (lx, -2.2, 1.85), (lx, 2.2, 1.85), 0.08, log, 7)
    for i in range(5):
        y = -2.0 + 0.85 * i + 0.4
        a = Vector((lx - 0.3, y, 1.75))
        b = Vector((x0, y, 2.28))
        dk.sheet(p, dk.frame3(a, (0, -1, 0), b - a), 0.9, (b - a).length + 0.05, tin, 0.15, 0.03)
        ft.tube(p, a + Vector((0.2, 0, 0.0)), b, 0.045, log, 6)
    for ox, oy in ((lx + 1.5, -0.9), (lx + 1.5, 0.95)):
        dk.log_stack(p, (ox, oy, 0.0), 0.0, 0.48, 7, 11, 0.105, log, rng)
    # 原木垛、劈柴墩、锯马、木梯、雨水桶。
    for s in (-0.9, 0.9):
        dk.plank(p, (s, -4.0, 0.06), (0.14, 1.6, 0.12), wood)
    for i, (x, z) in enumerate(((-0.35, 0.0), (0.0, 0.0), (0.35, 0.0), (-0.18, 0.3), (0.18, 0.3), (0.0, 0.58))):
        ft.tube(p, (-1.7 + rng.uniform(-0.1, 0.1), -4.3 + x, 0.27 + z), (1.6 + rng.uniform(-0.1, 0.1), -4.3 + x, 0.27 + z), 0.15, log, 8)
    block = Vector((-4.2, -3.2, 0.0))
    ft.lathe(p, [(0.0, 0.0), (0.32, 0.0), (0.3, 0.55), (0.0, 0.55)], log, 10, block, soft=False)
    ft.tube(p, block + Vector((0.05, 0.0, 0.5)), block + Vector((0.45, -0.35, 1.05)), 0.022, wood, 5)
    dk.plank(p, block + Vector((0.08, 0.04, 0.53)), (0.18, 0.04, 0.12), tin, 0.7, 0.4)
    for i in range(3):
        dk.plank(p, block + Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.6, 0.3), 0.05)), (0.42, 0.1, 0.09), log, rng.uniform(0, 3))
    horse = Vector((2.6, -3.2, 0.0))
    ft.tube(p, horse + Vector((-0.6, 0, 0.75)), horse + Vector((0.6, 0, 0.75)), 0.07, log, 7)
    for sx in (-0.45, 0.45):
        for sy in (-1, 1):
            ft.tube(p, horse + Vector((sx, 0, 0.8)), horse + Vector((sx + 0.06, sy * 0.32, 0.0)), 0.04, log, 5)
    dk.ladder(p, (1.2, -2.7, 0.0), (1.1, -2.1, 2.35), (1, 0, 0), wood, 0.44, 0.3, 0.03)
    dk.drum(p, (1.9, 2.45, 0.0), tin, 0.34, 0.9)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.2)
    return obj, {"sockets": sockets, "collision": "box 5 × 4 × 3.5 m for the shed + box 3 × 4.4 × 1.9 m for the lean-to",
                 "notes": "door faces +Z; lean-to with firewood on the -X side; log pile in front"}


def cart_wreck():
    """遗弃的履带运输车：约 6.6×2.9 米；履带底盘、驾驶室（前窗斜置、碎窗、车顶探照灯与排气管）、货斗（断栏、塌篷杆、货箱与油桶）；
    整车侧倾 7°、车头下陷，迎风侧（正面）风积雪埋到履带上沿，车尾与货斗里积满雪，驾驶室顶一道雪檐。"""
    asset = "cart-wreck"
    names = dk.slots(asset, ("trim.metal.painted", (0.55, 0.48, 0.33), 1.5, 1.0),
                     ("env.grayharbor.snow", (0.93, 0.95, 0.98), 4.0),
                     ("trim.metal.rust", (0.52, 0.4, 0.32), 1.0, 1.0))
    paint, snow, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(7303)
    wheels = [(2.75, 0.66, 0.38), (-2.8, 0.58, 0.36)] + [(x, 0.36, 0.34) for x in (1.75, 0.6, -0.55, -1.7)]
    for y in (-1.15, 1.15):
        dk.track_unit(p, wheels, y, 0.56, iron, iron, skip=(lambda s: 0.42 < s < 0.5) if y > 0 else None)
    dk.hexa(p, [(x, y, z) for z, xs in ((0.42, (-3.0, 3.05)), (1.25, (-3.0, 2.55))) for y in (-0.82, 0.82) for x in xs], paint)
    for y in (-1.15, 1.15):
        dk.plank(p, (-0.1, y, 1.3), (6.1, 0.68, 0.05), paint)
        dk.plank(p, (2.95, y, 1.05), (0.4, 0.66, 0.05), paint, pitch=0.6)
    cab = [(x, y, z) for z, xs in ((1.3, (1.2, 3.0)), (2.62, (1.2, 2.45))) for y in (-1.3, 1.3) for x in xs]
    dk.hexa(p, cab, paint)
    dk.plank(p, (1.85, 0.0, 2.7), (1.6, 2.7, 0.12), paint)
    m = dk.frame3((2.73, 0.0, 2.0), (0, 1, 0), (-0.55, 0, 1.32))
    for y in (-0.6, 0.6):
        dk.block(p, m @ Matrix.Translation((y, 0.05, 0.02)), (1.0, 0.8, 0.04), iron)
    for i, x in enumerate((1.55, 2.15)):
        for sy in (-1, 1):
            dk.plank(p, (x, sy * 1.31, 2.15), (0.5, 0.04, 0.55), iron)
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.18, 0.22), (0.0, 0.24)], iron, 10, matrix=dk.axis((2.25, 0.8, 2.85), (1, 0, -0.2)), soft=False)
    ft.tube(p, (2.25, 0.8, 2.76), (2.25, 0.8, 2.9), 0.03, iron, 5)
    ft.tube(p, (1.15, 1.0, 1.3), (1.15, 1.0, 3.2), 0.07, iron, 8)
    ft.sweep(p, ft.curve([Vector((1.15, 1.0, 3.2)), Vector((1.0, 1.0, 3.4)), Vector((0.8, 1.0, 3.42))], 2), 0.07, iron, 8)
    for sy in (-1, 1):
        dk.plank(p, (3.12, sy * 0.95, 0.95), (0.08, 0.22, 0.15), iron)
    ft.tube(p, (3.0, -0.4, 0.75), (3.35, -0.4, 0.75), 0.05, iron, 6)
    dk.ring(p, (3.42, -0.4, 0.75), (0, 1, 0), 0.08, 0.025, iron, 10, 4)
    # 货斗。
    dk.plank(p, (-1.0, 0.0, 1.35), (4.2, 2.6, 0.1), paint)
    for sy in (-1, 1):
        for i, x in enumerate((-2.6, -1.55, -0.5, 0.55)):
            if sy < 0 and i == 2:
                dk.plank(p, (x + 0.1, sy * 1.55, 0.9), (1.0, 0.05, 0.55), paint, 0.1, 0.0, sy * 1.1)
                continue
            dk.plank(p, (x, sy * 1.28, 1.72), (1.02, 0.05, 0.62), paint)
        for x in (-3.08, -2.08, -1.03, 0.02, 1.06):
            ft.tube(p, (x, sy * 1.3, 1.35), (x, sy * 1.3, 2.1), 0.035, iron, 5)
    dk.plank(p, (-3.1, 0.0, 1.72), (0.05, 2.6, 0.62), paint, roll=0.0, pitch=0.35)
    for i, x in enumerate((-2.6, -1.3, 0.0)):
        bend = 0.0 if i != 1 else 0.6
        hoop = [Vector((x, -1.3, 2.1)), Vector((x, -1.15, 2.85 - bend)), Vector((x, 0.0, 3.05 - bend * 1.4)), Vector((x, 1.15, 2.85 - bend * 0.5)),
                Vector((x, 1.3, 2.1))]
        ft.sweep(p, ft.curve(hoop, 3), 0.025, iron, 5)
    dk.plank(p, (0.4, 0.5, 1.75), (0.8, 0.7, 0.7), paint, 0.2)
    dk.plank(p, (0.2, -0.4, 1.65), (0.6, 0.6, 0.5), paint, -0.3, 0.0, 0.05)
    dk.drum(p, (-0.6, 0.6, 1.4), iron)
    dk.drum(p, (-1.2, -0.3, 1.7), iron, direction=(0.2, 1.0, 0.1))
    dk.snowfield(p, -3.05, 1.05, -1.22, 1.22, 0.25, lambda x, y: dk.ridge(x, y, (-3.4, -0.7), (1.4, -0.4), 0.5, 1.4, 1.7, 0.2), snow,
                 z0=1.42, sink=0.04, ripple=0.01)
    dk.snowfield(p, 1.15, 2.5, -1.32, 1.32, 0.2, lambda x, y: dk.ridge(x, y, (1.8, -1.7), (1.8, 1.7), 0.24, 0.65, 0.5), snow,
                 z0=2.77, sink=0.03, ripple=0.0)
    p.transform(Matrix.Translation((0.0, 0.0, -0.32)) @ Matrix.Rotation(math.radians(4), 4, "Y") @ Matrix.Rotation(math.radians(7), 4, "X"))
    # 风积雪：正面（迎风）长丘、车尾、货斗、驾驶室顶雪檐与散落雪丘。
    def drifts(x, y):
        return max(dk.ridge(x, y, (-4.6, -1.62), (2.7, -1.52), 1.0, 3.9, 0.55, bend=0.3),
                   dk.ridge(x, y, (-3.2, 1.75), (2.8, 2.0), 0.7, 0.9, 2.8, bend=0.7),
                   dk.ridge(x, y, (-3.45, 1.9), (-3.3, -2.2), 0.95, 2.6, 0.8))

    dk.snowfield(p, -7.2, 6.0, -6.0, 5.6, 0.3, drifts, snow)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.4)
    return obj, {"sockets": sockets, "collision": "box 6.8 × 3 × 2.8 m (rotated 7° roll); the snow apron is a walkable ramp",
                 "notes": "cab toward +X; windward drift on the +Z side; vehicle sunk ~0.3 m"}


def _flat_stone(p, center, radius: float, thick: float, slot: str, rng: random.Random, yaw: float = 0.0, pitch: float = 0.0,
                roll: float = 0.0):
    """扁平毛石：不规则多边形外轮廓、上下面收边的凸包（干砌石堆用）。"""
    sides = rng.choice((6, 7, 8))
    squash = rng.uniform(0.6, 0.85)
    pts = []
    for i in range(sides):
        a = 2 * math.pi * (i + rng.uniform(-0.25, 0.25)) / sides
        r = radius * rng.uniform(0.72, 1.1)
        x, y = math.cos(a) * r, math.sin(a) * r * squash
        pts += [Vector((x, y, rng.uniform(-0.15, 0.1) * thick)), Vector((x * 0.8, y * 0.8, thick * 0.5)),
                Vector((x * 0.82, y * 0.82, -thick * 0.5))]
    ft.hull(p, pts, slot, place(center, yaw, pitch, roll))


def memorial_cairn():
    """纪念石堆：约 3.3 米；外圈基石、收分码放的乱石堆、铁轨立柱与横杆，柱上与石上嵌挂空白铁名牌，横杆垂下冻硬的褪红布条，
    挂一盏熄灭的马灯；石前一只旧钢盔与一圈小供石。"""
    asset = "memorial-cairn"
    names = dk.slots(asset, ("env.grayharbor.rock", (0.62, 0.62, 0.6), 1.5),
                     ("trim.metal.rust", (0.52, 0.4, 0.32), 0.8, 1.0),
                     ("trim.fabric.canvas", (0.64, 0.24, 0.2), 0.6))
    rock, iron, cloth, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(7404)
    dk.mound(p, (0.0, 0.0, 0.0), 0.8, 0.78, 1.75, rock, rng, 0.0, 0.08, 12)
    for k in range(11):
        a = 2 * math.pi * k / 11 + rng.uniform(-0.1, 0.1)
        _flat_stone(p, (math.cos(a) * 1.5, math.sin(a) * 1.5, 0.08), rng.uniform(0.38, 0.5), rng.uniform(0.18, 0.26), rock, rng, a,
                    rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08))
    for layer in range(9):
        radius = 1.22 * (1 - layer / 9.2)
        z = 0.14 + layer * 0.235
        count = max(1, int(2 * math.pi * radius / 0.5))
        phase = rng.uniform(0, 1)
        for i in range(count):
            a = 2 * math.pi * (i + phase) / count
            c = Vector((math.cos(a) * radius * 0.92 + 0.03 * layer, math.sin(a) * radius * 0.92 - 0.02 * layer, z))
            _flat_stone(p, c, rng.uniform(0.32, 0.43) * (1 - layer * 0.04), rng.uniform(0.15, 0.23), rock, rng, a + rng.uniform(-0.6, 0.6),
                        rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12) - 0.1)
    rail = [(0.05, -0.05), (0.05, 0.05), (0.02, 0.05), (0.02, -0.04), (-0.04, -0.04), (-0.04, 0.04), (-0.07, 0.04), (-0.07, -0.05)]
    dk.member(p, [(0.0, 0.0, 0.2), (0.03, -0.02, 3.3)], iron, [(y, x) for x, y in rail], hint=(1, 0, 0))
    ft.tube(p, (-0.85, -0.05, 2.75), (0.85, 0.02, 2.8), 0.035, iron, 6)
    dk.ring(p, (0.02, -0.02, 2.77), (0, 0, 1), 0.07, 0.015, iron, 8, 4)
    for i, x in enumerate((-0.78, -0.62, -0.47, -0.3, -0.12, 0.16, 0.33, 0.5, 0.66, 0.81)):
        ft.strip(p, (x, -0.03, 2.74), rng.uniform(0.45, 1.2), rng.uniform(0.04, 0.07), cloth, rng, (0.35, -1.0), 0.008, 5)
        dk.ring(p, (x, -0.0, 2.77), (1, 0, 0), 0.045, 0.012, cloth, 6, 3)
    lamp = Vector((0.55, 0.0, 2.3))
    ft.tube(p, lamp + UP * 0.48, lamp + UP * 0.22, 0.008, iron, 4)
    ft.lathe(p, [(0.0, -0.02), (0.08, -0.02), (0.09, 0.05), (0.06, 0.18), (0.08, 0.2), (0.0, 0.24)], iron, 8, lamp, soft=False)
    for i in range(4):
        z = 2.35 - i * 0.24
        dk.plank(p, (0.04, -0.09, z), (0.36, 0.015, 0.17), iron, rng.uniform(-0.06, 0.06), 0.0, rng.uniform(-0.05, 0.05))
    for a, r, z in ((-1.9, 1.05, 0.6), (-1.35, 1.0, 0.75), (-1.0, 0.85, 1.0), (-2.4, 0.95, 0.55)):
        q = Vector((math.cos(a) * r, math.sin(a) * r, z))
        dk.plank(p, q, (0.34, 0.02, 0.2), iron, a + math.pi / 2, 0.0, -0.45)
    helmet = Vector((0.2, -1.75, 0.22))
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.21, 0.02), (0.17, 0.1), (0.1, 0.16), (0.0, 0.18)], iron, 12, matrix=Matrix.Translation(helmet)
             @ Matrix.Rotation(0.25, 4, "X"), soft=True)
    for k in range(9):
        a = -math.pi / 2 + (k - 4) * 0.22
        ft.stone(p, (math.cos(a) * 2.05, math.sin(a) * 2.05, 0.03), (0.16, 0.13, 0.09), rock, rng, a, 0.0, 0.0, 0.3, 0.06)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.8)
    return obj, {"sockets": sockets, "collision": "cylinder r=1.6 h=2.4", "notes": "plates and helmet face +Z; ribbons stream toward +Z"}
