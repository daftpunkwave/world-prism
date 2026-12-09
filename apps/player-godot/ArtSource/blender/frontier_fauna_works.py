"""巡裔的生产性营地构件：畜栏（风隙营地）与灰角渡口（冰河渡口与畜力集散）。

核心职责：畜栏=歪斜原木桩 + 外挂劈杆横栏与皮绳绑扎 + 半开的斜撑栅门与门楣角饰 + 掏空半木水槽 + 草顶披棚 + 草堆与散草；
          渡口=原木桩基与帽梁 + 纵梁上的横铺木板（缺板、错位）+ 坡道 + 护冰斜木 + 绳渡木筏 + 岸上绞盘（鼓筒、推杆、绕绳）
          + 导缆桩与转向桩 + 渡口信号杆。
交互契约：返回 (对象, extra)。畜栏材质 wall=原木、roof=干草（trim.nature.moss 调成草色）、trim=劈木与皮绳；
          渡口材质 wall=木板、roof=原木、trim=麻绳与货包（trim.fabric.canvas）。
约束与禁忌：畜栏是开放围合，碰撞应使用 mesh 而非整体包围盒；渡口以岸线为原点，河面在 Blender z=-1.05。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_kit as ft
from frontier_fauna import hide_bag
from frontier_finish import finish
from frontier_kit import Piece, place


def _straw_mound(p: Piece, center, radius: float, height: float, slot: str, rng: random.Random, flat: bool = False):
    phase = rng.uniform(0, 6.28)
    if flat:
        prof = [(0.0, -0.03), (1.0, -0.03), (0.92, 0.04), (0.5, 0.07), (0.0, 0.065)]
        h1, h2, h3 = rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)
        warp = (lambda a, i, r, z: (r * (1 + 0.14 * math.sin(2 * a + phase) + 0.08 * math.sin(3 * a + h1) + 0.05 * math.sin(5 * a + h2)
                                         + 0.03 * math.sin(9 * a + h3)), z))
    else:
        prof = [(0.0, -0.05), (1.0, -0.05), (0.95, 0.22), (0.76, 0.5), (0.46, 0.66), (0.0, 0.72)]
        warp = (lambda a, i, r, z: (r * (1 + 0.08 * math.sin(4 * a + i * 1.3 + phase) + 0.05 * math.sin(9 * a)),
                                    z + 0.05 * math.sin(5 * a + phase) * (i > 1)))
    ft.lathe(p, [(r * radius, z * height / 0.72 if not flat else z * height / 0.07) for r, z in prof], slot, 16 if not flat else 14,
             center, warp=warp)


def pen():
    """畜栏：14×9 米，原木桩与两道劈杆横栏、绑扎；南侧半开栅门；西北角草顶披棚；水槽、草堆与散草。"""
    asset = "fauna-pen"
    wood = ft.bind(asset, "wall", "trim.nature.bark", (0.5, 0.44, 0.38), 1.2)
    straw = ft.bind(asset, "roof", "trim.nature.moss", (0.82, 0.7, 0.44), 1.0)
    split = ft.bind(asset, "trim", "trim.wood.planks", (0.62, 0.56, 0.48), 1.0)
    p = Piece(f"bld.{asset}.lod0", wood, straw, split)
    rng = random.Random(7606)
    hx, hy, gate = 7.0, 4.5, 1.3
    corners = [(gate, -hy), (hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy), (-gate, -hy)]
    spots = []
    for (x0, y0), (x1, y1) in zip(corners[:-1], corners[1:]):
        n = max(1, round(math.hypot(x1 - x0, y1 - y0) / 1.75))
        spots += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
    spots.append(corners[-1])
    posts = []
    for i, (x, y) in enumerate(spots):
        is_gate = i in (0, len(spots) - 1)
        h = 1.95 if is_gate else rng.uniform(1.45, 1.65)
        r = 0.13 if is_gate else rng.uniform(0.085, 0.1)
        base = Vector((x + rng.uniform(-0.06, 0.06), y + rng.uniform(-0.06, 0.06), -0.35))
        top = Vector((base.x + rng.uniform(-0.06, 0.06), base.y + rng.uniform(-0.06, 0.06), h))
        ft.sweep(p, [base, base.lerp(top, 0.5) + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 0)), top],
                 [r * 1.06, r, r * 0.9], wood, 8)
        posts.append((base, top, r))

    def on_post(index, z, outward):
        base, top, r = posts[index]
        return base.lerp(top, (z - base.z) / (top.z - base.z)) + outward * (r + 0.05)

    for i in range(len(posts) - 1):
        a, b = posts[i][0], posts[i + 1][0]
        d = Vector((b.x - a.x, b.y - a.y, 0)).normalized()
        out = Vector((d.y, -d.x, 0))
        mid = (a + b) / 2
        if out.dot(Vector((mid.x, mid.y, 0))) < 0:
            out = -out
        for z in (0.55, 1.15):
            za, zb = z + rng.uniform(-0.05, 0.05), z + rng.uniform(-0.05, 0.05)
            p0, p1 = on_post(i, za, out) - d * 0.18, on_post(i + 1, zb, out) + d * 0.18
            ft.rope(p, p0, p1, split, rng.uniform(0.045, 0.055), 0.03, 4, 6)
            for k, zz in ((i, za), (i + 1, zb)):
                ft.lashing(p, on_post(k, zz, out) - out * 0.06, (0, 0, 1), posts[k][2] + 0.035, split, 2, 0.03, 0.01, 8)
    # 栅门：铰在西门柱，向内半开。
    hinge = posts[-1][0].copy()
    hinge.z = 0.0
    theta = math.radians(35)
    d = Vector((math.cos(theta), math.sin(theta), 0))
    width = 2.45
    for u in (0.1, width - 0.08):
        q = hinge + d * u
        p.builder.oriented_box(place((q.x, q.y, 0.85), theta), (0.1, 0.1, 1.4), split)
    for z in (0.3, 0.8, 1.35):
        q = hinge + d * (width / 2)
        p.builder.oriented_box(place((q.x, q.y, z), theta), (width, 0.07, 0.12), split)
    q = hinge + d * (width / 2)
    p.builder.oriented_box(place((q.x, q.y, 0.82), theta, -math.atan2(1.0, width - 0.3)), (math.hypot(1.0, width - 0.3), 0.06, 0.1), split)
    for z in (0.45, 1.2):
        ft.lashing(p, posts[-1][0].lerp(posts[-1][1], (z + 0.35) / 2.3), (0, 0, 1), posts[-1][2] + 0.03, split, 2, 0.035)
    g0, g1 = posts[0][1], posts[-1][1]
    ft.tube(p, g1 + Vector((-0.2, 0, -0.12)), g0 + Vector((0.2, 0, -0.12)), 0.075, wood, 8)
    for side in (-1, 1):
        c = (g0 + g1) / 2 + Vector((side * 0.12, -0.02, -0.06))
        ft.root(p, [c, c + Vector((side * 0.22, -0.05, 0.12)), c + Vector((side * 0.3, -0.1, 0.38)), c + Vector((side * 0.2, -0.12, 0.52))],
                0.05, 0.012, split, 3, 6)
    # 水槽：掏空的半段原木。
    tx, ty = 4.0, 2.6
    grid = [[Vector((tx + x, ty + math.cos(math.radians(a)) * 0.3, 0.45 + math.sin(math.radians(a)) * 0.3))
             for a in range(200, 341, 20)] for x in (-1.2, 0.0, 1.2)]
    ft.panel(p, grid, 0.07, split)
    for x in (-1.2, 1.2):
        p.builder.box((tx + x, ty, 0.33), (0.06, 0.56, 0.26), split)
    for x in (-0.75, 0.75):
        ft.tube(p, (tx + x, ty - 0.45, 0.1), (tx + x, ty + 0.45, 0.1), 0.09, wood, 7)
    # 西北角草顶披棚。
    for x in (-6.5, -4.6, -2.8):
        ft.tube(p, (x, 1.9, -0.3), (x + rng.uniform(-0.05, 0.05), 1.9, 2.02), 0.1, wood, 8, radius_end=0.085)
    for x in (-6.5, -2.8):
        ft.tube(p, (x, 4.25, -0.3), (x, 4.25, 1.55), 0.09, wood, 8)
    ft.tube(p, (-6.9, 1.9, 1.98), (-2.4, 1.9, 2.0), 0.09, wood, 8)
    ft.tube(p, (-6.9, 4.25, 1.5), (-2.4, 4.25, 1.52), 0.08, wood, 8)
    for x in (-6.6, -5.4, -4.0, -2.7):
        ft.tube(p, (x, 1.5, 2.16), (x, 4.6, 1.6), 0.05, wood, 6)
    roof = []
    for r in range(5):
        y = 1.45 + 3.3 * r / 4
        row = []
        for c in range(7):
            x = -7.0 + 4.7 * c / 6
            jy = rng.uniform(-0.12, 0.06) if r == 0 else 0.0
            row.append(Vector((x, y + jy, 2.36 - 0.6 * r / 4 - 0.05 * math.sin(math.pi * c / 6) + rng.uniform(-0.025, 0.025))))
        roof.append(row)
    ft.panel(p, roof, 0.2, straw)
    for center, radius, height in (((-5.6, 3.3, -0.05), 1.0, 0.75), ((-3.9, 3.5, -0.05), 0.8, 0.6), ((-4.6, 2.6, -0.05), 0.6, 0.42)):
        _straw_mound(p, center, radius, height, straw, rng)
    for _ in range(6):
        _straw_mound(p, (rng.uniform(-5.5, 5.5), rng.uniform(-3.2, 3.0), -0.02), rng.uniform(0.6, 1.3), 0.07, straw, rng, flat=True)
    obj, sockets = finish(p, ground_z=-0.35, rust_height=0.9)
    return obj, {"sockets": sockets, "collision": "mesh (open enclosure; a box proxy would block the pen interior)",
                 "notes": "gate opening (2.6 m) faces +Z; lean-to in the back-left corner"}


def ferry_landing():
    """灰角渡口：岸线在 Blender -Y（glTF +Z），栈桥向河心延伸；桥面高出岸 0.32 米，木筏浮于 z=-1.05 的河面。"""
    asset = "fauna-ferry-landing"
    plank = ft.bind(asset, "wall", "trim.wood.planks", (0.52, 0.47, 0.41), 1.5)
    log = ft.bind(asset, "roof", "trim.nature.bark", (0.46, 0.41, 0.36), 1.2)
    rope = ft.bind(asset, "trim", "trim.fabric.canvas", (0.66, 0.58, 0.46), 0.6)
    p = Piece(f"bld.{asset}.lod0", plank, log, rope)
    rng = random.Random(7707)
    x0, x1, y0, y1, deck = -3.7, 0.3, -5.5, 7.2, 0.32
    for y in (-4.6, -1.6, 1.4, 4.4, 6.9):
        for x in (-3.55, -1.7, 0.15):
            tall = x != -1.7 and y in (-1.6, 4.4, 6.9)
            r = rng.uniform(0.17, 0.2)
            top = 0.95 if tall else -0.02
            ft.sweep(p, [Vector((x + rng.uniform(-0.05, 0.05), y, -3.2)), Vector((x, y, -1.2)), Vector((x, y, top))],
                     [r * 1.05, r, r * 0.95], log, 9)
            if tall:
                ft.lashing(p, (x, y, 0.7), (0, 0, 1), r + 0.02, rope, 4, 0.03, 0.008)
        ft.tube(p, (x0 - 0.35, y, -0.06), (x1 + 0.35, y + rng.uniform(-0.05, 0.05), -0.04), 0.16, log, 9)
    for x in (-3.3, -2.2, -1.1, 0.0):
        ft.tube(p, (x, y0 - 0.2, 0.16), (x, y1 + 0.1, 0.16), 0.1, log, 8)
    y = y0
    while y < y1:
        w = rng.uniform(0.24, 0.3)
        if abs(y - 2.9) > 0.15:
            length = (x1 - x0) + rng.uniform(-0.18, 0.08)
            p.builder.oriented_box(place(((x0 + x1) / 2 + rng.uniform(-0.08, 0.08), y + w / 2, deck - 0.03 + rng.uniform(-0.01, 0.01)),
                                         rng.uniform(-0.015, 0.015), rng.uniform(-0.01, 0.01)), (length, w - 0.02, 0.06), plank)
        y += w + 0.015
    slope = math.atan2(deck - 0.03, 2.1)
    for x in (-3.2, -0.2):
        ft.tube(p, (x, -7.7, -0.08), (x, y0, deck - 0.16), 0.1, log, 8)
    for i in range(8):
        t = (i + 0.5) / 8
        p.builder.oriented_box(place(((x0 + x1) / 2, -7.6 + 2.1 * t, 0.03 + (deck - 0.03) * t - 0.03), rng.uniform(-0.02, 0.02),
                                     0.0, slope), (x1 - x0 - 0.3, 0.24, 0.06), plank)
    for x in (x0 + 0.12, x1 - 0.12):
        ft.tube(p, (x, y0, deck + 0.1), (x, y1, deck + 0.1), 0.1, log, 8)
    for y in (1.4, 4.4, 6.9):
        ft.tube(p, (x0 - 1.7, y - 0.3, -1.5), (x0 - 0.12, y + 0.1, 0.32), 0.15, log, 8)
    ft.tube(p, (x0 - 0.75, 0.9, -0.55), (x0 - 0.75, 7.3, -0.5), 0.12, log, 8)
    # 绳渡木筏。
    rx0, rx1, ry0, ry1, water = 1.0, 3.75, 1.0, 6.3, -1.05
    for i in range(8):
        x = rx0 + 0.17 + (rx1 - rx0 - 0.34) * i / 7
        ft.tube(p, (x, ry0 + rng.uniform(0, 0.2), water + 0.07), (x, ry1 - rng.uniform(0, 0.2), water + 0.07), 0.17, log, 9)
    for y in (1.5, 3.65, 5.8):
        ft.tube(p, (rx0 - 0.1, y, water + 0.37), (rx1 + 0.1, y, water + 0.37), 0.11, log, 8)
        for x in (rx0 + 0.1, rx1 - 0.1):
            ft.lashing(p, (x, y, water + 0.37), (1, 0, 0), 0.13, rope, 2, 0.03)
    for i in range(12):
        y = 2.0 + i * 0.28
        p.builder.oriented_box(place(((rx0 + rx1) / 2, y, water + 0.52), rng.uniform(-0.02, 0.02)), (rx1 - rx0 - 0.1, 0.25, 0.05), plank)
    raft_posts = [Vector((x, y, water + 0.5)) for x in (rx0 + 0.1, rx1 - 0.1) for y in (1.5, 3.65, 5.8)]
    for q in raft_posts:
        ft.tube(p, q, q + Vector((0, 0, 0.85)), 0.06, log, 7)
    for x in (rx0 + 0.1, rx1 - 0.1):
        ft.rope(p, (x, 1.5, water + 1.25), (x, 3.65, water + 1.25), rope, 0.02, 0.08, 6)
        ft.rope(p, (x, 3.65, water + 1.25), (x, 5.8, water + 1.25), rope, 0.02, 0.08, 6)
    bow = Vector((2.4, 6.15, water + 0.5))
    ft.tube(p, bow, bow + Vector((0, 0, 1.4)), 0.09, log, 8)
    ring = bow + Vector((0, 0, 1.3))
    ft.sweep(p, [ring + Vector((math.cos(t) * 0.14, 0, math.sin(t) * 0.14)) for t in (2 * math.pi * i / 10 for i in range(10))],
             0.025, rope, 5, closed=True)
    for c in ((1.9, 2.6), (2.9, 3.2), (2.2, 4.4)):
        ft.boulder(p, (c[0], c[1], water + 0.78), (0.42, 0.3, 0.24), rope, rng, 16, 0.12, yaw=rng.uniform(0, 3), soft=True)
    ft.rope(p, (rx0 + 0.1, 3.65, water + 1.0), (0.15, 4.4, 0.75), rope, 0.02, 0.12)
    ft.rope(p, (rx0 + 0.1, 5.8, water + 1.0), (0.15, 6.9, 0.75), rope, 0.02, 0.12)
    # 岸上绞盘。
    cx, cy = -1.5, -7.2
    for s in (-1.1, 1.1):
        ft.tube(p, (cx - 1.3, cy + s, 0.06), (cx + 1.3, cy + s, 0.06), 0.12, log, 8)
        ft.tube(p, (cx + s, cy - 1.3, 0.2), (cx + s, cy + 1.3, 0.2), 0.11, log, 8)
        for t in (-1.1, 1.1):
            ft.tube(p, (cx + s * 1.25, cy + t * 1.18, -0.4), (cx + s * 1.25, cy + t * 1.18, 0.38), 0.06, log, 6)
    drum = [(0.0, 0.15), (0.5, 0.15), (0.5, 0.25), (0.34, 0.3), (0.3, 0.6), (0.34, 0.95), (0.5, 1.0), (0.5, 1.12), (0.0, 1.12)]
    ft.lathe(p, drum, log, 16, (cx, cy, 0.0))
    for z, a in ((1.2, 0.0), (1.27, math.pi / 2)):
        d = Vector((math.cos(a), math.sin(a), 0)) * 1.7
        ft.tube(p, Vector((cx, cy, z)) - d, Vector((cx, cy, z)) + d, 0.05, log, 7)
    coil = [Vector((cx + math.cos(t) * 0.33, cy + math.sin(t) * 0.33, 0.38 + 0.47 * t / (8 * math.pi))) for t in
            (8 * math.pi * i / 48 for i in range(49))]
    ft.sweep(p, coil, 0.03, rope, 5)
    ft.tube(p, (cx + 0.75, cy - 0.5, -0.2), (cx + 0.45, cy - 0.3, 0.55), 0.05, log, 6)
    guides = [Vector((0.18, y, deck + 0.7)) for y in (-4.0, -0.5, 3.0)]
    for g in guides:
        ft.tube(p, g - Vector((0, 0, 0.7)), g, 0.06, log, 7)
        ft.sweep(p, [g + Vector((0, math.cos(t) * 0.07, 0.04 + math.sin(t) * 0.07)) for t in (2 * math.pi * i / 8 for i in range(8))],
                 0.015, rope, 4, closed=True)
    cable = [Vector((cx + 0.3, cy + 0.15, 0.85)), *[g + Vector((0, 0, 0.04)) for g in guides], Vector((0.15, 6.9, 0.98)), ring]
    for a, b in zip(cable[:-1], cable[1:]):
        ft.rope(p, a, b, rope, 0.022, 0.04 * (b - a).length / 3, 8)
    # 渡口信号杆与货包。
    mast = [Vector((-3.4, 6.9, -0.5)), Vector((-3.38, 6.92, 2.8)), Vector((-3.35, 6.95, 5.6))]
    ft.sweep(p, mast, [0.1, 0.085, 0.06], log, 8)
    ft.tube(p, (-4.2, 6.95, 4.95), (-2.5, 6.95, 5.0), 0.045, log, 6)
    ft.lashing(p, (-3.37, 6.94, 4.97), (0, 0, 1), 0.09, rope, 3, 0.035)
    ft.lashing(p, (-3.4, 6.9, 0.55), (0, 0, 1), 0.12, rope, 4, 0.035)
    for x in (-4.0, -3.6, -3.0, -2.65):
        ft.strip(p, (x, 6.95, 4.95), rng.uniform(0.7, 1.2), 0.12, rope, rng, (0.9, -0.4))
    hide_bag(p, (-2.7, 6.95, 4.97), rope, rope, rng, 0.9, 0.3)
    for c in ((-2.9, -4.7), (-2.3, -4.2)):
        ft.boulder(p, (c[0], c[1], deck + 0.24), (0.38, 0.3, 0.26), rope, rng, 16, 0.12, yaw=rng.uniform(0, 3), soft=True)
    for k, rr in enumerate((0.3, 0.24, 0.18)):
        ft.sweep(p, [Vector((-1.0 + math.cos(t) * rr, -4.5 + math.sin(t) * rr, deck + 0.03 + k * 0.035)) for t in
                     (2 * math.pi * i / 14 for i in range(14))], 0.03, rope, 5, closed=True)
    obj, sockets = finish(p, ground_z=-1.05, rust_height=1.4)
    return obj, {"sockets": sockets, "collision": "mesh",
                 "waterLevel": -1.05,
                 "notes": "bank/approach at +Z (glTF), river toward -Z; deck top 0.32 m above bank; raft floats on waterLevel"}
