"""旧港类装点资产：旧堤段、码头栈桥（含冰封小艇）、冰封锈蚀拖网渔船残骸。

核心职责：堤段=1:2.5 收分毛石临海面（逐块错缝、凸凹不一、局部混凝土补砌）+ 混凝土压顶与挡浪矮墙 + 背面挡墙、扶壁与毛石护坡
          + 系船环、凹入爬梯、排水口、系缆桩与堤脚抛石；码头=岸端混凝土桥台与翼墙 + 木桩排架、帽梁、剪刀撑、纵梁与横铺木板
          + 混凝土墩头（断角下沉、钢筋外露）+ 系缆桩、爬梯、护舷桩与熄灭的灯杆，东侧冻着一条木壳小艇；渔船=放样船壳（U 形中段、
          V 形船首、方尾）+ 甲板、舷墙扶手与护舷 + 两层驾驶楼、烟囱、折断的前桅与吊杆、拖网门架与 A 形尾架、绞车、舱口与垂落索具。
交互契约：返回 (对象, extra)。堤段沿 X 拼接 16 米（extra.tileable）；码头原点在岸线（桥台前沿），岸在 glTF +Z、海在 -Z，
          冰面在 extra.waterLevel；渔船原点在冰面船中，船首朝 +X，横倾后浸入冰下约 2 米。
约束与禁忌：冰与雪由引擎冰面与着色器参数表现，不在几何里画死；不写船名与可读文字。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import UP, place


def _bollard(p, at, slot: str, scale: float = 1.0):
    s = scale
    ft.lathe(p, [(0.0, 0.0), (0.26 * s, 0.0), (0.26 * s, 0.08 * s), (0.17 * s, 0.13 * s), (0.15 * s, 0.42 * s), (0.23 * s, 0.52 * s),
                 (0.23 * s, 0.6 * s), (0.12 * s, 0.66 * s), (0.0, 0.67 * s)], slot, 14, at, soft=False)


def dyke_wall():
    """旧港堤段：长 16 米沿 X 无缝拼接；临海面（Blender -Y）毛石逐块错缝砌筑并收分，局部有混凝土补砌；混凝土压顶每 4 米一道缝，
    临海一侧带挡浪矮墙（爬梯处留口）；背面混凝土挡墙、四道扶壁与毛石护坡；系船环、爬梯、排水口、系缆桩、堤脚抛石。"""
    asset = "dyke-wall"
    names = dk.slots(asset, ("trim.architecture.stone-block", (0.6, 0.59, 0.56), 2.0),
                     ("trim.architecture.concrete", (0.63, 0.63, 0.61), 2.0),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0))
    stone, conc, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(5101)
    half, height, toe, crest = 8.0, 4.0, -2.6, -1.0
    face_n = Vector((0.0, -height, crest - toe)).normalized()
    face_up = Vector((0.0, crest - toe, height)).normalized()

    def face(z):
        return toe + (crest - toe) * z / height

    patch = (0.6, 2.7, 1.0, 2.5)
    for c in range(8):
        z0, z1 = c * 0.5, c * 0.5 + 0.5
        lengths = []
        while sum(lengths) < 16.0:
            lengths.append(rng.uniform(0.7, 1.45))
        scale = 16.0 / sum(lengths)
        cursor = -half + rng.uniform(0.0, lengths[0] * scale)
        for length in lengths:
            xa, xb = cursor, cursor + length * scale
            cursor = xb
            pieces = [(xa, xb)] if xb <= half else [(xa, half), (-half, xb - 16.0)]
            for a, b in pieces:
                if patch[0] < (a + b) / 2 < patch[1] and patch[2] < (z0 + z1) / 2 < patch[3]:
                    continue
                if b - a < 0.08:
                    continue
                bulge0, bulge1 = rng.uniform(0.0, 0.06), rng.uniform(0.0, 0.06)
                g = 0.018
                corners = []
                for z, bulge in ((z0 + g, bulge0), (z1 - g, bulge1)):
                    for y in (face(z) - bulge, face(z) + 0.5):
                        corners += [(a + g, y, z), (b - g, y, z)]
                dk.hexa(p, corners, stone)
    dk.hexa(p, [(x, y, z) for z in (0.0, height) for y in (face(z) + 0.03, 1.0) for x in (-half, half)], stone)
    x0, x1, z0, z1 = patch
    dk.hexa(p, [(x, face(z) - 0.03, z) if y == 0 else (x, face(z) + 0.4, z) for z in (z0, z1) for y in (0, 1) for x in (x0, x1)], conc)
    # 压顶、挡浪矮墙、背面挡墙与扶壁、护坡。
    for k in range(4):
        a, b = -half + k * 4 + 0.015, -half + (k + 1) * 4 - 0.015
        dk.hexa(p, [(x, y, z) for z, ys in ((height, (crest - 0.25, 1.15)), (height + 0.5, (crest - 0.25, 1.15))) for y in ys
                    for x in (a, b)], conc)
        segs = [(a, b)] if not (a < -6.0 < b) else [(a, -6.6), (-5.4, b)]
        for s0, s1 in segs:
            dk.hexa(p, [(x, y, z) for z in (height + 0.5, height + 1.1) for y in ((crest - 0.22, crest + 0.22) if z < height + 0.6
                        else (crest - 0.16, crest + 0.2)) for x in (s0, s1)], conc)
    dk.hexa(p, [(x, y, z) for z in (1.3, height) for y in (0.88, 1.15) for x in (-half, half)], conc)
    for x in (-6.0, -2.0, 2.0, 6.0):
        dk.hexa(p, [(xx, y, z) for z, ys in ((0.0, (1.15, 2.9)), (height - 0.2, (1.15, 1.55))) for y in ys for xx in (x - 0.3, x + 0.3)], conc)
    slope = [(-1.15, 1.6), (-1.6, 1.25), (-2.6, 0.62), (-3.6, 0.15), (-4.3, -0.3), (-1.15, -0.3)]
    dk.extrude(p, Matrix(((0, 1, 0, -half), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))), slope, 16.0, stone)
    for _ in range(7):
        x = rng.uniform(-6.5, 6.5)
        ft.stone(p, (x, rng.uniform(2.2, 3.6), 0.35), (rng.uniform(0.5, 0.9), rng.uniform(0.4, 0.7), 0.35), stone, rng,
                 rng.uniform(0, 3), 0.35, 0.0, 0.3, 0.06)
    for _ in range(10):
        x = rng.uniform(-6.6, 6.6)
        ft.stone(p, (x, rng.uniform(-3.7, -2.7), 0.1), (rng.uniform(0.7, 1.4), rng.uniform(0.6, 1.0), rng.uniform(0.45, 0.8)), stone, rng,
                 rng.uniform(0, 3), rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.3, 0.06)
    # 系船环、爬梯、排水口、系缆桩。
    for x in (-3.0, 5.0):
        c = Vector((x, face(2.4), 2.4)) + face_n * 0.03
        dk.block(p, dk.frame3(c, (1, 0, 0), face_up), (0.32, 0.32, 0.06), iron)
        eye = c + face_n * 0.08
        dk.ring(p, eye, (1, 0, 0), 0.06, 0.02, iron, 8, 4, arc=(0.0, math.pi))
        dk.ring(p, eye + face_n * 0.04 - face_up * 0.2, face_n, 0.2, 0.028, iron, 14, 5)
    lx = -6.0
    ladder_base = Vector((lx, face(0.2), 0.2)) + face_n * 0.14
    ladder_top = Vector((lx, face(height), height)) + face_n * 0.14
    dk.ladder(p, ladder_base, ladder_top, (1, 0, 0), iron, 0.46, 0.3, 0.024)
    for sx in (-0.23, 0.23):
        hoop = [ladder_top + Vector((sx, 0, 0)), ladder_top + Vector((sx, 0.05, 0.75)), Vector((lx + sx, crest + 0.4, height + 1.0)),
                Vector((lx + sx, crest + 0.9, height + 0.5))]
        ft.sweep(p, ft.curve(hoop, 3), 0.024, iron, 6)
    for z in (0.8, 2.0, 3.2):
        for sx in (-0.23, 0.23):
            q = Vector((lx + sx, face(z), z))
            ft.tube(p, q + face_n * 0.03, q + face_n * 0.15, 0.02, iron, 5)
    drain = Vector((5.4, face(3.2), 3.2))
    ft.tube(p, drain - face_n * 0.3, drain + face_n * 0.38 - UP * 0.04, 0.11, iron, 10)
    _bollard(p, (2.4, -0.2, height + 0.5), iron)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.8)
    return obj, {"sockets": sockets, "collision": "convex hull of the trapezoid section per 16 m segment (box 16 × 5 × 5 m is acceptable)",
                 "tileable": {"axis": "X", "lengthMeters": 16.0, "note": "stone courses wrap across the seam; cap joints every 4 m"},
                 "notes": "sea face (battered masonry, rings, ladder) faces +Z; toe at ground level; crest walkway at 4.5 m"}


def _boat(p, wood: str, iron: str, rng: random.Random):
    """木壳小渔艇（船长 7.2 米，沿局部 +Y，龙骨底在 z=0）：放样船壳、护舷、艉部小舵房（窗洞、斜顶、铁皮烟囱）、
    前坐板、方尾与舷外机架、横放的桨与盘绳。"""
    rows, length = 11, 7.2

    def b(t):
        return max(0.05, 1.2 * math.sqrt(max(0.0, 1.0 - ((t - 0.4) / 0.6) ** 2)))

    def s(t):
        return 1.15 + 0.35 * t * t

    def k(t):
        return 0.3 * max(0.0, (t - 0.72) / 0.28) ** 2

    sec = [(1.0, 1.0), (0.97, 0.62), (0.86, 0.32), (0.6, 0.11), (0.28, 0.025), (0.0, 0.0)]
    cols = [(-x, z) for x, z in sec] + [(x, z) for x, z in reversed(sec[:-1])]
    grid = []
    for r in range(rows):
        t = r / (rows - 1)
        grid.append([Vector((b(t) * x, t * length, k(t) + (s(t) - k(t)) * z)) for x, z in cols])
    ft.panel(p, grid, 0.05, wood, soft=True)
    for side in (-1, 1):
        ft.sweep(p, [Vector((side * (b(r / 8) + 0.03), r / 8 * length, s(r / 8) + 0.02)) for r in range(9)], 0.05, wood, 6)
    dk.plank(p, (0.0, 0.62 * length, s(0.62) * 0.68), (b(0.62) * 1.86, 0.24, 0.05), wood)
    stern = [(b(0) * x, k(0) + (s(0) - k(0)) * z) for x, z in cols]
    dk.extrude(p, Matrix(((-1, 0, 0, 0), (0, -1, 0, 0.04), (0, 0, 1, 0), (0, 0, 0, 1))), stern, 0.06, wood)
    dk.plank(p, (0.0, 0.1 * length, 0.3), (1.6, 1.6, 0.05), wood)
    dk.plank(p, (0.0, 0.26 * length, 1.05), (1.3, 1.5, 1.4), wood)
    dk.plank(p, (0.0, 0.26 * length - 0.05, 1.82), (1.5, 1.8, 0.08), wood, pitch=0.0, roll=-0.12)
    for x in (-0.66, 0.66):
        dk.plank(p, (x, 0.26 * length, 1.32), (0.02, 0.9, 0.36), iron)
    dk.plank(p, (0.0, 0.26 * length + 0.76, 1.32), (0.9, 0.02, 0.36), iron)
    ft.tube(p, (0.35, 0.22 * length, 1.8), (0.35, 0.22 * length, 2.5), 0.05, iron, 6)
    p.soot_points.append((0.35, 0.22 * length, 2.55))
    dk.plank(p, (0.0, -0.08, 1.0), (0.36, 0.14, 0.42), iron)
    dk.plank(p, (0.25, 4.4, 1.0), (0.07, 3.2, 0.05), wood, 0.18, 0.0, 0.1)
    for i, rr in enumerate((0.22, 0.17, 0.12)):
        dk.ring(p, (-0.3, 5.4, 0.45 + i * 0.03), UP, rr, 0.022, iron, 12, 4)
    ft.tube(p, (0.0, length - 0.05, 1.45), (0.0, length + 0.1, 1.5), 0.04, iron, 6)


def harbor_pier():
    """码头栈桥：原点在岸线（桥台前沿）；桥台与翼墙 → 17 米木栈桥（桩排架、帽梁、剪刀撑、纵梁、横铺木板，缺板两处）
    → 6.5 米混凝土墩头（东北角断裂下沉、钢筋外露）；系缆桩 6 只、爬梯 2 处、护舷桩、熄灭的灯杆；东侧冻着一条木壳小艇。"""
    asset = "harbor-pier"
    names = dk.slots(asset, ("trim.wood.planks", (0.5, 0.46, 0.4), 1.5),
                     ("trim.architecture.concrete", (0.62, 0.62, 0.6), 2.0),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0))
    wood, conc, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(5202)
    water, deck = -1.8, 0.3
    _boat(p, wood, iron, rng)
    p.transform(Matrix.Translation((3.65, 7.0, water - 0.1)) @ Matrix.Rotation(math.radians(-9), 4, "Y")
                @ Matrix.Rotation(math.radians(2.5), 4, "X") @ Matrix.Rotation(math.radians(3), 4, "Z"))
    # 桥台与翼墙。
    dk.hexa(p, [(x, y, z) for z in (-2.4, 0.12) for y in (-2.6, 0.6) for x in (-3.0, 3.0)], conc)
    for sx in (-1, 1):
        dk.hexa(p, [(sx * x, y, z) for z in (-1.6, 0.1) for y, xs in ((-3.4, (4.5, 5.0)), (0.6, (3.0, 3.5))) for x in
                    (sorted(xs) if sx > 0 else sorted(xs, reverse=True))], conc)
    dk.hexa(p, [(x, y, z) for z in (0.12, 0.36) for y in (0.25, 0.6) for x in (-3.0, 3.0)], conc)
    # 木栈桥：桩排架、帽梁、剪刀撑、纵梁、木板、护轮木。
    bents = [2.0, 5.2, 8.4, 11.6, 14.8]
    for y in bents:
        for x in (-1.65, 0.0, 1.65):
            r = rng.uniform(0.15, 0.18)
            ft.sweep(p, [Vector((x + rng.uniform(-0.06, 0.06), y, -3.4)), Vector((x, y, water)), Vector((x, y, -0.33))],
                     [r * 1.05, r, r * 0.97], wood, 9)
        dk.plank(p, (0.0, y, -0.2), (4.0, 0.32, 0.3), wood)
        for a, b in (((-1.65, -1.55), (1.65, -0.45)), ((1.65, -1.55), (-1.65, -0.45))):
            dk.plank(p, (0.0, y + 0.22, (a[1] + b[1]) / 2), (math.hypot(b[0] - a[0], b[1] - a[1]), 0.08, 0.2), wood,
                     pitch=-math.atan2(b[1] - a[1], b[0] - a[0]))
    for x in (-1.6, -0.8, 0.0, 0.8, 1.6):
        dk.plank(p, (x, 9.3, 0.09), (0.2, 17.4, 0.28), wood)
    y = 0.62
    missing = {17, 41}
    index = 0
    while y < 17.95:
        w = rng.uniform(0.24, 0.29)
        if index not in missing:
            dk.plank(p, (rng.uniform(-0.07, 0.07), y + w / 2, deck - 0.035), (3.6 + rng.uniform(-0.15, 0.1), w - 0.025, 0.07), wood,
                     rng.uniform(-0.012, 0.012), 0.0, rng.uniform(-0.012, 0.012))
        y += w
        index += 1
    for x in (-1.72, 1.72):
        dk.plank(p, (x, 9.3, deck + 0.1), (0.18, 17.2, 0.18), wood)
    for y in (6.6, 10.2, 13.8):
        ft.sweep(p, [Vector((2.15, y, -3.0)), Vector((2.12, y, deck + 0.7))], 0.14, wood, 8)
        ft.lashing(p, (2.12, y, deck + 0.2), (0, 0, 1), 0.16, iron, 2, 0.04)
        dk.plank(p, (1.98, y, deck - 0.1), (0.3, 0.2, 0.18), wood)
    # 混凝土墩头（东北角断裂下沉）。
    y0, y1, brk = 18.0, 24.5, (1.1, 22.4)
    for x in (-2.4, 2.4):
        for y in (19.0, 21.8, 24.0):
            if (x, y) == (2.4, 24.0):
                continue
            dk.frustum(p, (x, y), (0.8, 0.8), (0.7, 0.7), -3.0, -0.1, conc)
    dk.hexa(p, [(x, y, z) for z in (-0.1, 0.35) for y in (y0, brk[1]) for x in (-3.2, 3.2)], conc)
    dk.hexa(p, [(x, y, z) for z in (-0.1, 0.35) for y in (brk[1], y1) for x in (-3.2, brk[0])], conc)
    chunk = place((2.2, 23.5, -0.62), 0.12, -0.32, 0.55)
    dk.block(p, chunk, (2.0, 2.1, 0.45), conc)
    for _ in range(9):
        q = Vector((rng.uniform(brk[0], 3.1), brk[1] + rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.3)))
        if rng.random() < 0.5:
            q = Vector((brk[0] + rng.uniform(-0.05, 0.05), rng.uniform(brk[1], y1 - 0.1), rng.uniform(-0.05, 0.3)))
        dk.rebar(p, q, (rng.uniform(0.2, 1.0), rng.uniform(0.3, 1.0), -0.3), rng.uniform(0.4, 0.9), iron, rng)
    dk.rubble(p, (2.3, 23.4, water + 0.1), 1.2, conc, rng, 6, (0.3, 0.6))
    for xa, xb, ya, yb in ((-3.2, -2.9, y0, y1), (2.9, 3.2, y0, brk[1]), (-2.9, brk[0], y1 - 0.3, y1)):
        if ya < 21.0 < yb and xa < 0:
            dk.hexa(p, [(x, y, z) for z in (0.35, 0.58) for y in (ya, 20.5) for x in (xa, xb)], conc)
            dk.hexa(p, [(x, y, z) for z in (0.35, 0.58) for y in (21.6, yb) for x in (xa, xb)], conc)
        else:
            dk.hexa(p, [(x, y, z) for z in (0.35, 0.58) for y in (ya, yb) for x in (xa, xb)], conc)
    for at in ((-2.5, 19.0), (2.5, 19.2), (-2.5, 23.6), (0.2, 23.8)):
        _bollard(p, (at[0], at[1], 0.35), iron)
    for at in ((1.45, 6.0), (1.45, 12.6)):
        _bollard(p, (at[0], at[1], deck), iron, 0.75)
    dk.ladder(p, (-3.32, 21.05, water - 0.3), (-3.32, 21.05, 0.35), (0, 1, 0), iron, 0.5, 0.3, 0.024)
    for sy in (-0.25, 0.25):
        ft.sweep(p, ft.curve([Vector((-3.32, 21.05 + sy, 0.35)), Vector((-3.32, 21.05 + sy, 1.1)), Vector((-2.9, 21.05 + sy, 1.15)),
                              Vector((-2.75, 21.05 + sy, 0.58))], 3), 0.024, iron, 6)
    dk.ladder(p, (1.9, 10.9, water - 0.2), (1.9, 10.9, deck), (0, 1, 0), iron, 0.44, 0.3, 0.022)
    post = Vector((-2.7, 24.0, 0.35))
    ft.tube(p, post, post + UP * 5.2, 0.08, iron, 8, radius_end=0.06)
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.16, 0.5), (0.0, 0.5)], iron, 8, post, soft=False)
    ft.sweep(p, ft.curve([post + UP * 5.0, post + Vector((0.4, 0, 5.4)), post + Vector((1.2, 0, 5.45))], 3), 0.04, iron, 6)
    ft.lathe(p, [(0.0, -0.05), (0.26, -0.03), (0.28, 0.02), (0.12, 0.18), (0.0, 0.2)], iron, 10, post + Vector((1.3, 0, 5.28)), soft=False)
    ft.rope(p, (1.45, 6.0, deck + 0.35), (3.5, 6.95, water + 0.95), iron, 0.022, 0.25, 8, 5)
    ft.rope(p, (1.45, 12.6, deck + 0.35), (3.6, 14.2, water + 1.35), iron, 0.022, 0.3, 8, 5)
    # 墩头手摇吊杆、油桶与木箱。
    crane = Vector((1.9, 20.4, 0.35))
    dk.frustum(p, crane, (0.9, 0.9), (0.6, 0.6), 0.0, 0.3, iron)
    ft.tube(p, crane, crane + UP * 3.6, 0.11, iron, 10)
    jib_tip = crane + Vector((1.9, 1.2, 3.4))
    ft.tube(p, crane + UP * 3.5, jib_tip, 0.07, iron, 8)
    ft.tube(p, crane + UP * 1.3, crane + Vector((1.1, 0.7, 3.3)), 0.05, iron, 6)
    ft.lathe(p, [(0.0, -0.2), (0.22, -0.2), (0.22, 0.2), (0.0, 0.2)], iron, 12, matrix=dk.axis(crane + Vector((0.0, -0.25, 1.1)), (0, 1, 0)),
             soft=False)
    dk.handwheel(p, crane + Vector((0.0, -0.5, 1.1)), (0, 1, 0), 0.28, iron, 4)
    ft.tube(p, jib_tip, jib_tip - UP * 1.6, 0.012, iron, 4)
    dk.ring(p, jib_tip - UP * 1.7, (1, 0, 0), 0.09, 0.022, iron, 8, 4, arc=(0.0, math.pi * 1.5))
    for q, d in (((-1.6, 22.6), (0, 0, 1)), ((-1.0, 22.9), (0, 0, 1)), ((-1.3, 22.1), (0.9, 0.3, 0.1))):
        dk.drum(p, (q[0], q[1], 0.35 if d[2] == 1 else 0.64), iron, direction=d)
    for i, (x, y, z) in enumerate(((0.0, 23.0, 0.35), (0.7, 23.1, 0.35), (0.35, 23.05, 0.9))):
        dk.plank(p, (x, y, z + 0.27), (0.62, 0.62, 0.54), wood, rng.uniform(-0.2, 0.2))
    obj, sockets = finish(p, ground_z=water, rust_height=2.0)
    return obj, {"sockets": sockets, "collision": "box for the deck (3.6 × 17.4 m at y=0.3) + box for the pier head; piles not needed",
                 "waterLevel": water,
                 "notes": "origin on the shoreline at the abutment face; shore/approach at +Z (glTF), pier runs toward -Z; "
                          "frozen sea surface at waterLevel; the boat is part of the mesh"}


def trawler_wreck():
    """冰封拖网渔船残骸：船长约 26 米（首朝 +X），放样船壳 + 甲板 + 舷墙扶手与两道护舷 + 方尾；
    两层驾驶楼（前窗斜置）、烟囱、雷达桅；前桅在 5.5 米处折断横倒甲板，吊杆斜搁舱口；右舷两座拖网门架、A 形尾架、绞车；
    左舷近首部一块撕裂外翻的船壳板；整体右倾 11°、首略上翘，浸入冰面下约 2 米。"""
    asset = "trawler-wreck"
    names = dk.slots(asset, ("trim.metal.rust-plate", (0.52, 0.43, 0.37), 2.0, 1.0),
                     ("trim.metal.painted", (0.6, 0.62, 0.6), 1.5, 1.0),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0))
    hull, paint, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(5303)
    x0, x1 = -12.5, 13.0

    def b(t):
        if t < 0.42:
            return 3.3 - 0.8 * ((0.42 - t) / 0.42) ** 2
        return max(0.08, 3.3 * math.sqrt(max(0.0, 1.0 - ((t - 0.42) / 0.58) ** 2)))

    def s(t):
        return 4.4 + (0.6 * ((0.4 - t) / 0.4) ** 2 if t < 0.4 else 1.9 * ((t - 0.4) / 0.6) ** 2)

    def k(t):
        return 2.2 * max(0.0, (t - 0.8) / 0.2) ** 2 + 0.9 * max(0.0, (0.1 - t) / 0.1) ** 1.5

    u_sec = [(1.0, 1.0), (1.0, 0.7), (0.97, 0.42), (0.86, 0.2), (0.62, 0.07), (0.3, 0.015), (0.0, 0.0)]
    v_sec = [(1.0, 1.0), (0.9, 0.7), (0.75, 0.45), (0.56, 0.26), (0.36, 0.12), (0.16, 0.04), (0.0, 0.0)]

    def section(t):
        w = min(1.0, max(0.0, (t - 0.55) / 0.4)) ** 1.5
        return [(u[0] * (1 - w) + v[0] * w, u[1] * (1 - w) + v[1] * w) for u, v in zip(u_sec, v_sec)]

    def at(t, side, zn):
        """船壳表面点：side=±1，zn 为自龙骨（0）到舷顶（1）的比例。"""
        sec = section(t)
        for (xa, za), (xb, zb) in zip(sec[:-1], sec[1:]):
            if zb <= zn <= za:
                f = (zn - zb) / max(1e-6, za - zb)
                xn = xb + (xa - xb) * f
                break
        else:
            xn = 0.0
        return Vector((x0 + (x1 - x0) * t, side * b(t) * xn, k(t) + (s(t) - k(t)) * zn))

    ts = [i / 19 for i in range(20)]
    grid = []
    for t in ts:
        sec = section(t)
        cols = [(-x, z) for x, z in sec] + [(x, z) for x, z in reversed(sec[:-1])]
        grid.append([Vector((x0 + (x1 - x0) * t, b(t) * x, k(t) + (s(t) - k(t)) * z)) for x, z in cols])
    ft.panel(p, grid, 0.12, hull, soft=True)
    stern = [(-q.y, q.z) for q in grid[0]]
    dk.extrude(p, Matrix(((0, 1, 0, x0 - 0.06), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))), stern, 0.14, hull)
    ft.sweep(p, [Vector((x1 + 0.02, 0, k(1.0) - 0.2)), Vector((x1 + 0.05, 0, s(1.0) - 1.5)), Vector((x1 + 0.12, 0, s(1.0) + 0.1))],
             0.14, iron, 8)
    deck_t = ts[1:-1]
    deck_rows = [[at(t, -1, (s(t) - 1.05 - k(t)) / (s(t) - k(t))) + Vector((0, 0.1, 0)), Vector((x0 + (x1 - x0) * t, 0, s(t) - 1.0)),
                  at(t, 1, (s(t) - 1.05 - k(t)) / (s(t) - k(t))) - Vector((0, 0.1, 0))] for t in deck_t]
    ft.panel(p, deck_rows, 0.16, hull, soft=False)
    for side in (-1, 1):
        ft.sweep(p, [at(t, side, 1.0) + Vector((0, side * 0.02, 0.06)) for t in ts], 0.08, iron, 6)
        ft.sweep(p, [at(t, side, 0.8) + Vector((0, side * 0.06, 0)) for t in ts[1:-1]], (0.1, 0.07), hull, 6)
        ft.sweep(p, [at(t, side, 0.5) + Vector((0, side * 0.04, 0)) for t in ts[2:-2]], 0.05, hull, 5)
        hawse = at(0.92, side, 0.82) + Vector((0, side * 0.08, 0))
        dk.ring(p, hawse, (0.3, side, 0.1), 0.22, 0.06, iron, 12, 5)
    # 左舷撕裂外翻的船壳板。
    tear = [[at(0.74 + 0.03 * c, -1, 0.42 + 0.12 * r) + Vector((0, -0.08 - 0.5 * (r / 2) ** 2 * (c / 3), 0.15 * (c / 3) * r)) for c in range(4)]
            for r in range(3)]
    ft.panel(p, tear, 0.06, hull, soft=False)
    dk.hexa(p, [at(t, -1, zn) - Vector((0, d, 0)) for zn in (0.4, 0.66) for d in (0.05, 0.008) for t in (0.735, 0.84)], iron)
    # 驾驶楼、烟囱、雷达桅。
    dz = s(0.3) - 1.0
    dk.plank(p, (-3.8, 0.0, dz + 1.15), (5.6, 4.6, 2.3), paint)
    dk.plank(p, (-3.8, 0.0, dz + 2.38), (6.0, 5.0, 0.16), paint)
    wz = dz + 2.46
    dk.hexa(p, [(x, y, z) for z, xs in ((wz, (-4.4, -1.35)), (wz + 2.1, (-4.4, -0.9))) for y in (-1.9, 1.9) for x in xs], paint)
    dk.plank(p, (-2.7, 0.0, wz + 2.2), (4.2, 4.4, 0.14), paint)
    for i in range(5):
        y = -1.5 + i * 0.75
        dk.hexa(p, [(x, yy, z) for z, xx in ((wz + 1.0, -1.136), (wz + 1.85, -0.954)) for yy in (y - 0.3, y + 0.3) for x in (xx - 0.03, xx + 0.04)],
                iron)
    for side in (-1, 1):
        for i in range(3):
            dk.plank(p, (-3.6 + i * 0.95, side * 1.92, wz + 1.35), (0.6, 0.05, 0.7), iron)
        for i in range(3):
            ft.lathe(p, [(0.0, -0.04), (0.2, -0.04), (0.2, 0.04), (0.0, 0.04)], iron, 10, matrix=dk.axis((-5.4 + i * 1.5, side * 2.32, dz + 1.3),
                                                                                                    (0, side, 0)), soft=False)
    funnel = Vector((-6.0, 0.0, dz + 2.3))
    fm = Matrix.Translation(funnel) @ Matrix.Rotation(math.radians(-8), 4, "Y")
    ft.lathe(p, [(0.0, 0.0), (0.75, 0.0), (0.72, 2.0), (0.74, 2.05), (0.74, 2.5), (0.6, 2.55), (0.0, 2.55)], [paint] * 3 + [iron] * 3, 16,
             warp=lambda a, i, r, z: (r * (1.0 + 0.35 * math.cos(a) ** 2), z), matrix=fm)
    ft.tube(p, fm @ Vector((0.5, 0.3, 1.8)), fm @ Vector((0.5, 0.3, 2.9)), 0.06, iron, 6)
    mast = Vector((-2.4, 0.0, wz + 2.27))
    ft.tube(p, mast, mast + UP * 3.6, 0.09, iron, 8, radius_end=0.06)
    ft.tube(p, mast + Vector((0, -1.0, 2.7)), mast + Vector((0, 1.0, 2.7)), 0.05, iron, 6)
    dk.plank(p, mast + Vector((0, 0, 2.0)), (0.2, 1.8, 0.12), iron, 0.6)
    kit_rail = [Vector((-4.6, -2.3, dz + 2.46)), Vector((-1.0, -2.3, dz + 2.46)), Vector((-1.0, 2.3, dz + 2.46)), Vector((-4.6, 2.3, dz + 2.46))]
    for a, c in zip(kit_rail[:-1], kit_rail[1:]):
        ft.tube(p, a + UP * 0.95, c + UP * 0.95, 0.03, iron, 5)
        for i in range(int((c - a).length / 1.2) + 1):
            q = a.lerp(c, i / max(1, int((c - a).length / 1.2)))
            ft.tube(p, q, q + UP * 0.95, 0.025, iron, 5)
    # 前桅（折断）、吊杆、舱口、绞车、门架、尾架。
    def deck_z(x):
        return s((x - x0) / (x1 - x0)) - 1.0

    fx = 6.0
    fz = deck_z(fx)
    ft.tube(p, (fx, 0, fz - 0.2), (fx, 0, fz + 5.5), 0.17, iron, 10, radius_end=0.13)
    top = Vector((fx + 0.4, -0.2, fz + 5.4))
    fallen = Vector((fx - 2.6, -3.4, fz + 1.4))
    ft.tube(p, top, fallen, 0.12, iron, 8, radius_end=0.09)
    ft.tube(p, top.lerp(fallen, 0.75) + Vector((0.8, 0.6, 0.3)), top.lerp(fallen, 0.75) - Vector((0.8, 0.6, 0.3)), 0.05, iron, 6)
    ft.tube(p, (fx, 0.0, fz + 1.2), (fx + 5.2, 0.3, deck_z(fx + 5.2) + 0.45), 0.1, iron, 8)
    hz = deck_z(fx + 2.4)
    dk.hexa(p, [(x, y, z) for z in (hz - 0.1, hz + 0.65) for y in (-1.3, 1.3) for x in (fx + 1.0, fx + 3.8)], paint)
    for i in range(5):
        dk.plank(p, (fx + 1.3 + i * 0.6, rng.uniform(-0.1, 0.1) - (0.5 if i == 3 else 0.0), hz + 0.7), (0.5, 2.6, 0.08), paint,
                 rng.uniform(-0.1, 0.1) + (0.5 if i == 3 else 0.0), 0.0, 0.25 if i == 3 else 0.0)
    wx = 1.2
    wzd = deck_z(wx)
    dk.plank(p, (wx, 0.0, wzd + 0.25), (1.6, 3.4, 0.6), paint)
    for y in (-1.0, 1.0):
        ft.lathe(p, [(0.0, -0.6), (0.55, -0.6), (0.55, -0.5), (0.35, -0.45), (0.35, 0.45), (0.55, 0.5), (0.55, 0.6), (0.0, 0.6)], iron, 14,
                 matrix=dk.axis((wx, y, wzd + 0.95), (0, 1, 0)), soft=False)
    for gx in (3.6, -8.6):
        gt = (gx - x0) / (x1 - x0)
        base = at(gt, 1, 1.0)
        ft.sweep(p, [base + Vector((-0.7, -0.1, 0)), base + Vector((-0.7, 0.3, 2.6)), base + Vector((0.7, 0.3, 2.6)), base + Vector((0.7, -0.1, 0))],
                 0.11, iron, 8)
    st = s(0.0) - 1.0
    for side in (-1, 1):
        ft.tube(p, (x0 + 1.4, side * 2.3, st), (x0 + 0.2, side * 1.0, st + 4.6), 0.15, iron, 8)
    ft.tube(p, (x0 + 0.2, -1.1, st + 4.6), (x0 + 0.2, 1.1, st + 4.6), 0.16, iron, 8)
    for _ in range(3):
        a = Vector((x0 + 0.2, rng.uniform(-0.8, 0.8), st + 4.5))
        ft.rope(p, a, a + Vector((-1.2, rng.uniform(-0.6, 0.6), -(st + 6.5))), iron, 0.03, 0.4, 6, 4)
    for side in (-1, 1):
        ft.rope(p, mast + UP * 3.4, at(0.12, side, 1.0) + UP * 0.1, iron, 0.015, 0.5, 8, 4)
        ft.rope(p, Vector((fx, 0, fz + 5.3)), at(0.86, side, 1.0) + UP * 0.1, iron, 0.015, 1.4, 8, 4)
    dk.mound(p, (fx - 1.8, 0.8, deck_z(fx - 1.8) + 0.08), 1.2, 0.9, 0.55, paint, rng, 0.4, 0.18, 12)
    # 拖网门板挂在右舷门架上；左舷排水口与锈穿洞；船首护栏（右侧一段倒伏）。
    for gx in (3.6, -8.6):
        top = at((gx - x0) / (x1 - x0), 1, 1.0) + Vector((0.0, 0.4, 2.55))
        board = top + Vector((0.2, 0.55, -1.9))
        for dx in (-0.6, 0.6):
            ft.tube(p, top + Vector((dx * 0.5, 0, 0)), board + Vector((dx, 0, 0.6)), 0.02, iron, 4)
        dk.block(p, place(board, 0.1, 0.0, 0.25), (2.3, 0.12, 1.25), iron)
        for dz in (-0.35, 0.35):
            dk.block(p, place(board + Vector((0, 0.08, dz)), 0.1, 0.0, 0.25), (2.2, 0.06, 0.1), hull, facet=True)
    for t in (0.18, 0.3, 0.46, 0.58, 0.68):
        q = at(t, -1, 0.9) - Vector((0, 0.02, 0))
        dk.block(p, dk.frame3(q, (1, 0, 0), (0, 0.1, 1)), (0.5, 0.22, 0.03), iron, facet=True)
    for t, zn, w in ((0.26, 0.55, 0.7), (0.52, 0.62, 0.45), (0.35, 0.42, 0.5), (0.63, 0.5, 0.35)):
        q = at(t, -1, zn) - Vector((0, 0.03, 0))
        dk.block(p, dk.frame3(q, (1, 0, 0), (0, 0.25, 1)), (w, w * 0.6, 0.03), iron, facet=True)
    for side in (-1, 1):
        stations = [0.84, 0.88, 0.92, 0.96]
        posts = [at(t, side, 1.0) - Vector((0, side * 0.1, 0)) for t in stations]
        for q in posts:
            ft.tube(p, q, q + UP * 0.9 + (Vector((0, side * 0.5, -0.4)) if side > 0 else Vector()), 0.025, iron, 5)
        ft.sweep(p, [q + UP * 0.9 + (Vector((0, side * 0.5, -0.4)) if side > 0 else Vector()) for q in posts], 0.03, iron, 5)
    p.transform(Matrix.Translation((-0.25, 0.0, -2.25)) @ Matrix.Rotation(math.radians(-3), 4, "Y") @ Matrix.Rotation(math.radians(13), 4, "X"))
    obj, sockets = finish(p, ground_z=0.0, rust_height=2.6)
    return obj, {"sockets": sockets, "collision": "convex hull of the hull (box 26 × 7 × 6 m acceptable)",
                 "notes": "bow toward +X; origin on the sea-ice surface amidships; ~2 m of hull sits below the ice; "
                          "pair with ice-ridge slabs around the hull for a pressure collar"}
