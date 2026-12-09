"""巡裔（风隙营地）据点资产：半地下石屋、干砌石墙、皮帐、议事场石圈、路标杆。

核心职责：用凸包毛石逐层干砌（错缝、收分、立砌压顶），皮张按瓦叠分层并带垂边与松垂，杆件以骨与漂白木表现，
          绳索、皮囊、骨片与布条作为近景细节；剪影记忆点为“几圈低矮石墙 + 圆顶 + 交叉杆顶 + 挂满标记的杆”。
交互契约：每个函数返回 (对象, extra)；extra 可含 sockets（socket.smoke / socket.fire）与写入 model.json 的说明字段。
          材质槽：wall=毛石（env.grayharbor.rock）、roof=兽皮（trim.fabric.leather）、trim=漂白木与骨（trim.wood.planks）。
约束与禁忌：入口朝南（Blender -Y，glTF +Z）；石墙段两端严格止于 ±4 米以便首尾平铺；不做可读文字与图腾人脸。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import Piece

ROCK = (0.6, 0.59, 0.56)
HIDE = (0.56, 0.44, 0.33)
BONE = (0.72, 0.68, 0.6)
DOOR = -math.pi / 2


def ring_course(p: Piece, slot: str, rng: random.Random, radius: float, z: float, height: float, depth: float,
                start: float, end: float, length=(0.55, 0.85), gap: float = 0.03):
    """沿圆弧干砌一层毛石，末块按剩余弧长收口。"""
    a = start
    while a < end - 1e-4:
        step = rng.uniform(*length) / radius
        if a + step > end - 0.3 / radius:
            step = end - a
        mid = a + step / 2
        size = (step * radius - gap, depth * rng.uniform(0.8, 1.0), height * rng.uniform(0.78, 1.16))
        rr = radius + rng.uniform(-0.05, 0.05)
        center = (math.cos(mid) * rr, math.sin(mid) * rr, z + size[2] / 2 + rng.uniform(-0.03, 0.03))
        ft.stone(p, center, size, slot, rng, yaw=mid + math.pi / 2 + rng.uniform(-0.05, 0.05), pitch=rng.uniform(-0.09, 0.09),
                 roll=rng.uniform(-0.07, 0.07), chamfer=rng.uniform(0.28, 0.5), jitter=0.06)
        a += step


def line_course(p: Piece, slot: str, rng: random.Random, x0: float, x1: float, z: float, height: float, depth: float,
                length=(0.5, 0.9), stagger: float = 1.0, gap: float = 0.025, origin=(0.0, 0.0), yaw: float = 0.0):
    """直线干砌一层：首块按 stagger 缩短形成错缝，末块严格止于 x1。"""
    frame = Matrix.Translation((origin[0], origin[1], 0.0)) @ Matrix.Rotation(yaw, 4, "Z")
    x = x0
    first = True
    while x < x1 - 1e-4:
        ln = rng.uniform(*length) * (stagger if first else 1.0)
        first = False
        if x + ln > x1 - 0.22:
            ln = x1 - x
        size = (ln - gap, depth * rng.uniform(0.86, 1.0), height * rng.uniform(0.88, 1.08))
        center = frame @ Vector((x + ln / 2, rng.uniform(-0.03, 0.03), z + size[2] / 2))
        ft.stone(p, center, size, slot, rng, yaw=yaw + rng.uniform(-0.04, 0.04), pitch=rng.uniform(-0.04, 0.04),
                 roll=rng.uniform(-0.05, 0.05))
        x += ln


def hide_bag(p: Piece, top, slot: str, cord_slot: str, rng: random.Random, scale: float = 1.0, cord: float = 0.3):
    """收口皮囊：鼓腹、扎颈、系绳下垂。"""
    top = Vector(top)
    prof = [(0.0, -0.36), (0.09, -0.35), (0.16, -0.29), (0.18, -0.18), (0.16, -0.07), (0.09, 0.0), (0.05, 0.03),
            (0.075, 0.07), (0.0, 0.085)]
    phase = rng.uniform(0, 6.28)
    center = top - Vector((0, 0, cord + 0.085 * scale))
    ft.lathe(p, [(r * scale, z * scale) for r, z in prof], slot, 10, center,
             warp=lambda a, i, r, z: (r * (1 + 0.09 * math.sin(3 * a + phase) * (0 < i < 6)), z))
    ft.sweep(p, [top, center + Vector((0, 0, 0.07 * scale))], 0.012, cord_slot, 4)


def stone_hut():
    """半地下圆石屋：四层干砌圆墙、三层瓦叠兽皮穹顶、交叉杆顶与烟孔、压皮石绳网、骨梁低入口与兽牙拱。"""
    asset = "fauna-stone-hut"
    wall = ft.bind(asset, "wall", "env.grayharbor.rock", ROCK, 2.0)
    roof = ft.bind(asset, "roof", "trim.fabric.leather", HIDE, 1.5)
    trim = ft.bind(asset, "trim", "trim.wood.planks", BONE, 1.2)
    p = Piece(f"bld.{asset}.lod0", wall, roof, trim)
    rng = random.Random(7101)
    gap = math.radians(17)
    z = -0.35
    for course, h in enumerate((0.36, 0.34, 0.32, 0.3)):
        ring_course(p, wall, rng, 3.15 - course * 0.05, z, h, 0.78 - course * 0.05,
                    DOOR + gap, DOOR - gap + 2 * math.pi, (0.6, 0.9))
        z += h * 0.98
    for side in (-1, 1):
        z = -0.35
        for h in (0.36, 0.34, 0.32, 0.3):
            line_course(p, wall, rng, 0.0, 1.85, z, h, 0.55, (0.5, 0.8), rng.uniform(0.5, 1.0), origin=(side * 0.98, -3.1),
                        yaw=-math.pi / 2)
            z += h * 0.98
    for y, zz in ((-3.75, -0.3), (-4.45, -0.2)):
        ft.stone(p, (0.0, y, zz), (1.1, 0.6, 0.16), wall, rng, chamfer=0.25)

    a_ax, b_ax, zc = 3.3, 3.9, -0.41

    def dome(a, phi, lift=0.0):
        nr, nz = math.cos(phi) / a_ax, math.sin(phi) / b_ax
        length = math.hypot(nr, nz)
        r = a_ax * math.cos(phi) + nr / length * lift
        return Vector((r * math.cos(a), r * math.sin(a), zc + b_ax * math.sin(phi) + nz / length * lift))

    for k, (p0, p1) in enumerate(((20, 45), (41, 66), (62, 83))):
        offset = k * 0.21 + rng.uniform(0, 0.1)
        for j in range(10):
            a0 = offset + 2 * math.pi * j / 10 - 0.03
            a1 = offset + 2 * math.pi * (j + 1) / 10 + 0.03
            odd = 0.03 if j % 2 else 0.0
            jit = [rng.uniform(-1.6, 1.6) for _ in range(5)]
            grid = []
            for r in range(4):
                t = r / 3
                grid.append([dome(a0 + (a1 - a0) * c / 4, math.radians(p0 + (p1 - p0) * t + (jit[c] if r == 0 else 0.0)),
                                  0.11 * (1 - t) + 0.02 + odd - 0.045 * math.sin(math.pi * c / 4) * (0.4 + 0.6 * t))
                             for c in range(5)])
            ft.panel(p, grid, 0.03, roof)
    ft.sweep(p, [Vector((math.cos(a) * 0.44, math.sin(a) * 0.44, 3.5)) for a in (2 * math.pi * i / 16 for i in range(16))],
             0.07, trim, 6, closed=True)
    for k in range(6):
        a = k * math.pi / 3 + 0.2
        base = dome(a, math.radians(68), -0.05)
        tip = Vector((-math.cos(a) * 0.32, -math.sin(a) * 0.32, 4.3 + rng.uniform(-0.1, 0.15)))
        ft.sweep(p, [base, base.lerp(tip, 0.5) + Vector((0, 0, 0.04)), tip], [0.055, 0.047, 0.034], trim, 6)
    ft.lashing(p, (0, 0, 3.98), (0, 0, 1), 0.16, roof, 2, 0.05)
    for k in range(8):
        a = DOOR + math.pi / 8 + k * math.pi / 4
        path = [dome(a, math.radians(phi), 0.19) for phi in (82, 72, 60, 48, 36, 26, 20)]
        path += [Vector((math.cos(a) * 3.66, math.sin(a) * 3.66, 1.02)), Vector((math.cos(a) * 3.8, math.sin(a) * 3.8, 0.72))]
        ft.sweep(p, ft.curve(path, 2), 0.022, roof, 4)
        ft.stone(p, (math.cos(a) * 3.84, math.sin(a) * 3.84, 0.52), (0.26, 0.2, 0.3), wall, rng, yaw=a + math.pi / 2)
    ft.sweep(p, [dome(a, math.radians(50), 0.2) for a in (2 * math.pi * i / 40 for i in range(40))], 0.02, roof, 4, closed=True)
    # 入口：兽皮廊顶、骨梁与一对交叉兽牙。
    # 廊顶兽皮搭在三道骨拱上，两侧垂边压住廊墙。
    drape = []
    for r in range(4):
        y = -3.0 - 2.1 * r / 3
        row = []
        for c in range(7):
            u = c / 6
            edge = 1.0 if c in (0, 6) else 0.0
            row.append(Vector((-1.45 + 2.9 * u, y + (0.06 * math.sin(c * 2.3) if r == 3 else 0.0),
                               1.06 + 0.32 * math.sin(math.pi * u) - 0.05 * r / 3 - 0.2 * edge)))
        drape.append(list(reversed(row)))
    ft.panel(p, drape, 0.04, roof)
    for y in (-3.3, -4.05, -4.8):
        ft.sweep(p, ft.curve([(-1.2, y, 0.95), (0.0, y, 1.36), (1.2, y, 0.95)], 3), 0.045, trim, 6)
    ft.sweep(p, ft.curve([(-1.42, -5.0, 1.03), (0.0, -5.02, 1.12), (1.42, -5.0, 1.04)], 4),
             [0.12, 0.09, 0.08, 0.075, 0.075, 0.08, 0.085, 0.1, 0.13], trim, 8)
    for side in (-1, 1):
        ft.boulder(p, (side * 1.46, -5.0, 1.04), (0.14, 0.12, 0.13), trim, rng, 14, 0.1, soft=True)
        ft.root(p, [(side * 1.48, -5.28, -0.25), (side * 1.58, -5.36, 0.8), (side * 1.12, -5.45, 1.62),
                    (-side * 0.32, -5.52, 2.02)], 0.13, 0.03, trim, 4, 7)
    flap = [[Vector((-0.78 + 1.15 * c / 3, -4.9 - 0.06 * math.sin(c * 1.9) - 0.04 * r, 0.98 - 1.18 * r / 3)) for c in range(4)]
            for r in range(4)]
    ft.panel(p, flap, 0.03, roof)
    # 柴垛与晾皮架。
    for layer, count in enumerate((4, 3, 2)):
        for i in range(count):
            y = -3.6 + (i - (count - 1) / 2) * 0.18
            r = rng.uniform(0.07, 0.09)
            x0 = 1.8 + rng.uniform(-0.08, 0.08)
            ft.sweep(p, [Vector((x0, y, 0.08 + layer * 0.15)), Vector((x0 + rng.uniform(1.0, 1.2), y + rng.uniform(-0.05, 0.05),
                                                                         0.08 + layer * 0.15))], r, trim, 7)
    a = 0.24
    out = Vector((math.cos(a), math.sin(a), 0))
    side_v = Vector((-out.y, out.x, 0))
    poles = []
    for s in (-0.85, 0.85):
        base = out * 4.45 + side_v * s + Vector((0, 0, -0.2))
        top = out * 3.95 + side_v * s + Vector((0, 0, 2.05))
        ft.tube(p, base, top, 0.05, trim, 6, radius_end=0.035)
        poles.append((base, top))
    for t in (0.22, 0.92):
        ft.tube(p, poles[0][0].lerp(poles[0][1], t) - side_v * 0.1, poles[1][0].lerp(poles[1][1], t) + side_v * 0.1, 0.035, trim, 6)
    # 绷皮：兽皮轮廓中间宽、四角拉出腿皮，用皮绳绑到框上。
    hide = []
    for r in range(5):
        t = r / 4
        width = 0.62 + 0.18 * math.sin(math.pi * t) + (0.12 if r in (0, 4) else 0.0)
        row = []
        for c in range(5):
            u = c / 4
            s = 0.5 + (u - 0.5) * width + rng.uniform(-0.02, 0.02)
            h = 0.28 + 0.6 * t + (0.04 * math.sin(u * 9) if r in (0, 4) else 0.0)
            left = poles[0][0].lerp(poles[0][1], h)
            right = poles[1][0].lerp(poles[1][1], h)
            row.append(left.lerp(right, s) + out * (0.05 + 0.05 * math.sin(math.pi * u) * math.sin(math.pi * t)))
        hide.append(row)
    ft.panel(p, hide, 0.025, roof)
    for r in (0, 2, 4):
        for c, pole in ((0, poles[0]), (4, poles[1])):
            ft.rope(p, hide[r][c], pole[0].lerp(pole[1], 0.28 + 0.6 * r / 4), roof, 0.012, 0.0, 2, 4)
    p.soot_points.append((0.0, 0.0, 3.6))
    p.socket("socket.smoke", (0.0, 0.0, 3.75))
    obj, sockets = finish(p, ground_z=-0.35, rust_height=1.2)
    return obj, {"sockets": sockets, "collision": "box", "notes": "entrance passage faces +Z; smoke hole at socket.smoke"}


def stone_wall():
    """干砌石墙段：8 米、收分四层错缝、贯石外露、立砌压顶、楔石与苔垫；两端止于 ±4 米可首尾平铺。"""
    asset = "fauna-stone-wall"
    wall = ft.bind(asset, "wall", "env.grayharbor.rock", ROCK, 2.0)
    moss = ft.bind(asset, "roof", "trim.nature.moss", (0.5, 0.54, 0.4), 1.5)
    p = Piece(f"bld.{asset}.lod0", wall, moss, wall)
    rng = random.Random(7202)
    half = 4.0
    z = -0.22
    tops = []
    for height, depth, length, stagger in ((0.32, 0.98, (0.75, 1.1), 1.0), (0.28, 0.88, (0.5, 0.85), 0.55),
                                           (0.25, 0.8, (0.45, 0.8), 0.3), (0.22, 0.72, (0.42, 0.75), 0.7)):
        line_course(p, wall, rng, -half, half, z, height, depth, length, stagger)
        tops.append((z, height, depth))
        z += height * 0.97
    for x in (-2.6, 0.3, 2.9):
        cz, ch, _ = tops[2]
        ft.stone(p, (x, 0.0, cz + ch / 2), (0.34, 1.12, 0.2), wall, rng, yaw=rng.uniform(-0.06, 0.06))
    x = -half
    while x < half - 0.08:
        t = min(rng.uniform(0.17, 0.27), half - x)
        h = rng.uniform(0.26, 0.36)
        ft.stone(p, (x + t / 2, rng.uniform(-0.03, 0.03), z + h / 2 - 0.03), (t - 0.015, rng.uniform(0.5, 0.6), h), wall, rng,
                 pitch=rng.uniform(-0.12, 0.12), chamfer=0.3)
        x += t
    for _ in range(12):
        cz, ch, depth = tops[rng.randrange(1, 4)]
        side = rng.choice((-1, 1))
        ft.stone(p, (rng.uniform(-3.6, 3.6), side * (depth / 2 + 0.01), cz), (0.14, 0.1, 0.07), wall, rng, yaw=rng.uniform(-0.4, 0.4))
    for _ in range(5):
        ft.boulder(p, (rng.uniform(-3.4, 3.4), rng.uniform(-0.12, 0.12), z + 0.28), (0.24, 0.18, 0.07), moss, rng, 16, 0.2, soft=True)
    for _ in range(3):
        side = rng.choice((-1, 1))
        ft.boulder(p, (rng.uniform(-3.4, 3.4), side * 0.52, 0.02), (0.3, 0.2, 0.08), moss, rng, 16, 0.2, soft=True)
    obj, sockets = finish(p, ground_z=-0.22, rust_height=0.8)
    return obj, {"sockets": sockets, "collision": "box", "tiling": "segment spans exactly x -4..4 m; place end to end along X"}


def hide_tent():
    """皮帐（锥形拉沃帐）：十二根交叉杆、三层瓦叠皮面、门帘与卷边、门缝木栓、烟口风翼、压边石与风绳、旁置晾架与皮囊。"""
    asset = "fauna-hide-tent"
    hide = ft.bind(asset, "wall", "trim.fabric.leather", (0.6, 0.48, 0.36), 1.5)
    rock = ft.bind(asset, "roof", "env.grayharbor.rock", ROCK, 1.5)
    wood = ft.bind(asset, "trim", "trim.wood.planks", BONE, 1.0)
    p = Piece(f"bld.{asset}.lod0", hide, rock, wood)
    rng = random.Random(7303)
    r0, r1, z0, z1 = 2.45, 0.36, 0.02, 3.7

    def cone(a, h, lift=0.0):
        r = r0 + (r1 - r0) * h + lift
        return Vector((r * math.cos(a), r * math.sin(a), z0 + (z1 - z0) * h))

    pole_angles = [DOOR + math.pi / 12 + k * math.pi / 6 for k in range(12)]
    for k, (h0, h1) in enumerate(((0.0, 0.42), (0.38, 0.74), (0.7, 1.0))):
        for j in range(12):
            if k == 0 and j == 11:
                continue
            a0, a1 = pole_angles[j] - 0.03, pole_angles[j] + math.pi / 6 + 0.03
            odd = 0.025 if j % 2 else 0.0
            jit = [rng.uniform(-0.02, 0.02) if k else 0.0 for _ in range(5)]
            grid = [[cone(a0 + (a1 - a0) * c / 4, h0 + (h1 - h0) * r / 3 + (jit[c] if r == 0 else 0.0),
                          0.07 * (1 - r / 3) + 0.01 + odd - 0.05 * math.sin(math.pi * c / 4) * (1 - (h0 + (h1 - h0) * r / 3) * 0.7))
                     for c in range(5)] for r in range(4)]
            ft.panel(p, grid, 0.03, hide)
    for k, a in enumerate(pole_angles):
        base = Vector((math.cos(a) * 2.36, math.sin(a) * 2.36, -0.1))
        cross = Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 3.95))
        tip = cross + (cross - base).normalized() * rng.uniform(0.9, 1.4)
        ft.sweep(p, [base, base.lerp(cross, 0.5) + Vector((math.cos(a), math.sin(a), 0)) * 0.03, cross, tip],
                 [0.06, 0.052, 0.045, 0.032], wood, 6)
    for z in (3.86, 3.98):
        ft.sweep(p, [Vector((math.cos(t) * 0.17, math.sin(t) * 0.17, z)) for t in (2 * math.pi * i / 12 for i in range(12))],
                 0.025, hide, 4, closed=True)
    for side in (-1, 1):
        a_mid = DOOR + math.pi + side * 0.55
        flap = [[Vector((math.cos(a_mid + (c - 1.5) * 0.25) * (r1 + 0.08 + 0.55 * r / 2), math.sin(a_mid + (c - 1.5) * 0.25)
                         * (r1 + 0.08 + 0.55 * r / 2), 3.55 + 0.6 * r / 2)) for c in range(4)] for r in range(3)]
        ft.panel(p, flap, 0.02, hide)
    for i in range(5):
        h = 0.46 + i * 0.1
        ft.tube(p, cone(DOOR - 0.07, h, 0.1), cone(DOOR + 0.07, h, 0.1), 0.018, wood, 5)
    door = [[cone(DOOR - 0.27 + 0.24 * c / 3, 0.42 - 0.42 * r / 3, 0.06 + 0.1 * r / 3 + 0.02 * math.sin(c * 2.1)) for c in range(4)]
            for r in range(4)]
    ft.panel(p, door, 0.03, hide)
    ft.sweep(p, [cone(DOOR - 0.02 + 0.06 * i, 0.4, 0.12) for i in range(5)], 0.08, hide, 8)
    ft.lathe(p, [(0.0, 0.0), (2.25, 0.0), (2.25, 0.04), (0.0, 0.04)], hide, 24)
    for k in range(7):
        a = 2 * math.pi * k / 7
        ft.stone(p, (math.cos(a) * 0.42, math.sin(a) * 0.42, 0.08), (0.2, 0.16, 0.14), rock, rng, yaw=a)
    for k in range(16):
        a = 2 * math.pi * k / 16 + rng.uniform(-0.08, 0.08)
        if abs(math.atan2(math.sin(a - DOOR), math.cos(a - DOOR))) < 0.22:
            continue
        rr = 2.62 + rng.uniform(-0.05, 0.08)
        ft.boulder(p, (math.cos(a) * rr, math.sin(a) * rr, 0.05), (rng.uniform(0.18, 0.26), rng.uniform(0.14, 0.18), 0.14), rock, rng,
                   16, 0.22, yaw=a + math.pi / 2)
    ft.rope(p, (0.0, 0.0, 3.9), (3.55, 1.55, 0.3), hide, 0.015, 0.25, 10)
    ft.tube(p, (3.62, 1.6, -0.3), (3.55, 1.55, 0.36), 0.04, wood, 6)
    ft.boulder(p, (3.75, 1.7, 0.1), (0.25, 0.2, 0.16), rock, rng)
    apex = Vector((-3.0, -1.3, 2.2))
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.4
        base = Vector((-3.0 + math.cos(a) * 0.75, -1.3 + math.sin(a) * 0.75, -0.1))
        ft.tube(p, base, apex + (apex - base).normalized() * 0.35, 0.04, wood, 6, radius_end=0.028)
    ft.lashing(p, apex, (0, 0, 1), 0.07, hide, 2, 0.04)
    hide_bag(p, apex - Vector((0.05, 0.0, 0.05)), hide, hide, rng, 1.1, 0.55)
    hide_bag(p, apex + Vector((0.1, 0.05, -0.08)), hide, hide, rng, 0.8, 0.25)
    ft.strip(p, apex + Vector((-0.08, 0.06, -0.05)), 1.1, 0.12, hide, rng, (0.8, 0.4))
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.0)
    return obj, {"sockets": sockets, "collision": "box", "notes": "door faces +Z; pole tips cross above the smoke opening"}


def bone_string(p: Piece, top, count: int, slot: str, cord_slot: str, rng: random.Random):
    """骨片串：皮绳穿起的骨珠，末端一块扁骨牌。"""
    top = Vector(top)
    length = 0.12 + count * 0.11
    ft.sweep(p, [top, top - Vector((0.02, 0.0, length))], 0.008, cord_slot, 4)
    bead = [(0.0, -0.03), (0.045, -0.025), (0.055, 0.0), (0.045, 0.025), (0.0, 0.03)]
    for i in range(count):
        s = rng.uniform(0.8, 1.2)
        ft.lathe(p, [(r * s, z * s) for r, z in bead], slot, 6, top - Vector((0.02 * (i + 1) / count, 0.0, 0.14 + i * 0.11)))
    ft.stone(p, top - Vector((0.02, 0.0, length + 0.06)), (0.09, 0.025, 0.13), slot, rng, yaw=rng.uniform(0, 3.1), chamfer=0.4)


def council_ring():
    """议事场：十二块立石围成约 16 米石圈、入口三石门、石间矮垣与垫脚石、中央火塘（灰床、焦木、三脚架与皂石锅）、
    内圈原木长凳与长老披皮石座。"""
    asset = "fauna-council-ring"
    wall = ft.bind(asset, "wall", "env.grayharbor.rock", ROCK, 2.5)
    roof = ft.bind(asset, "roof", "trim.fabric.leather", HIDE, 1.2)
    trim = ft.bind(asset, "trim", "trim.wood.planks", BONE, 1.2)
    p = Piece(f"bld.{asset}.lod0", wall, roof, trim)
    rng = random.Random(7404)
    radius, gate = 7.6, 0.18
    angles = [DOOR - gate, DOOR + gate] + [DOOR + gate + (k + 1) * (2 * math.pi - 2 * gate) / 11 for k in range(10)]
    for i, a in enumerate(angles):
        h = rng.uniform(2.6, 2.7) if i < 2 else rng.uniform(1.5, 2.4)
        w, t = rng.uniform(0.95, 1.3), rng.uniform(0.42, 0.6)
        ft.monolith(p, (math.cos(a) * radius, math.sin(a) * radius, h / 2 - 0.35), w, t, h, wall, rng, yaw=a + math.pi / 2,
                    roll=0.0 if i < 2 else rng.uniform(-0.04, 0.1))
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-out.y, out.x, 0))
        for o in (out * 0.45 + side * rng.uniform(-0.3, 0.3), -out * 0.45 + side * rng.uniform(-0.3, 0.3), side * 0.7):
            q = out * radius + o
            ft.boulder(p, (q.x, q.y, 0.02), (rng.uniform(0.16, 0.24), 0.15, 0.13), wall, rng, 14, 0.2, yaw=rng.uniform(0, 3))
        if i >= 2 and i % 3 == 0:
            top = out * radius + Vector((0, 0, h - 0.35))
            ft.root(p, [top + side * 0.3, top + side * 0.05 + Vector((0, 0, 0.12)), top - side * 0.25 + Vector((0, 0, 0.28))],
                    0.035, 0.01, trim, 3, 5)
    portal = [Vector((math.cos(a) * radius, math.sin(a) * radius, 0)) for a in angles[:2]]
    ft.monolith(p, ((portal[0].x + portal[1].x) / 2, (portal[0].y + portal[1].y) / 2, 2.42), 0.5, 0.48, 3.8, wall, rng,
                pitch=math.pi / 2)
    for i in range(1, len(angles)):
        a0, a1 = angles[i], angles[(i + 1) % len(angles)] + (2 * math.pi if i == len(angles) - 1 else 0.0)
        count = 3 if (a1 - a0) * radius > 4.0 else 2
        for k in range(count):
            a = a0 + (a1 - a0) * (k + 1) / (count + 1) + rng.uniform(-0.02, 0.02)
            rr = radius + rng.uniform(-0.12, 0.12)
            ft.boulder(p, (math.cos(a) * rr, math.sin(a) * rr, 0.06), (rng.uniform(0.28, 0.38), 0.22, rng.uniform(0.16, 0.22)), wall,
                       rng, 18, 0.2, yaw=a + math.pi / 2 + rng.uniform(-0.2, 0.2))
    # 火塘。
    for k in range(11):
        a = 2 * math.pi * k / 11 + rng.uniform(-0.05, 0.05)
        ft.stone(p, (math.cos(a) * 1.15, math.sin(a) * 1.15, 0.08), (0.42, 0.32, 0.28), wall, rng, yaw=a + math.pi / 2, chamfer=0.4)
    ft.lathe(p, [(0.0, -0.02), (1.0, -0.02), (0.95, 0.04), (0.5, 0.075), (0.0, 0.065)], wall, 20)
    for k in range(4):
        t = k * math.pi / 2 + rng.uniform(-0.2, 0.2)
        ft.root(p, [(math.cos(t) * 0.95, math.sin(t) * 0.95, 0.12), (math.cos(t) * 0.5, math.sin(t) * 0.5, 0.17),
                    (math.cos(t) * 0.1, math.sin(t) * 0.1, 0.22)], 0.09, 0.06, trim, 2, 7, rng, 0.1)
    apex = Vector((0.0, 0.0, 2.35))
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.3
        base = Vector((math.cos(a) * 1.65, math.sin(a) * 1.65, -0.1))
        ft.tube(p, base, apex + (apex - base).normalized() * 0.32, 0.05, trim, 6, radius_end=0.035)
    ft.lashing(p, apex, (0, 0, 1), 0.08, roof, 3, 0.035)
    ft.sweep(p, [apex, Vector((0, 0, 1.4))], 0.012, roof, 4)
    pot = [(0.0, 0.62), (0.2, 0.63), (0.3, 0.72), (0.32, 0.85), (0.29, 0.95), (0.31, 0.99), (0.27, 1.01), (0.25, 0.92), (0.0, 0.9)]
    ft.lathe(p, pot, wall, 14)
    for k in range(3):
        a = 2 * math.pi * k / 3
        ft.sweep(p, [Vector((math.cos(a) * 0.3, math.sin(a) * 0.3, 1.0)), Vector((0, 0, 1.4))], 0.01, roof, 4)
    # 内圈长凳与长老石座。
    seat = [(max(min(math.cos(t), 0.4), -1.0), math.sin(t)) for t in (2 * math.pi * i / 12 for i in range(12))]
    for k in range(5):
        a = DOOR + 0.75 + k * (2 * math.pi - 1.5) / 4
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-out.y, out.x, 0))
        center = out * 4.5
        if k == 2:
            for s in (-1.1, 0.0, 1.1):
                c = out * 4.7 + side * s
                ft.stone(p, (c.x, c.y, 0.18), (0.75, 0.62, 0.5), wall, rng, yaw=a + math.pi / 2, chamfer=0.45)
                grid = []
                for r in range(5):
                    row = []
                    for col in range(5):
                        du, dv = col / 4 - 0.5, r / 4 - 0.5
                        droop = max(abs(du), abs(dv)) * 2
                        q = c + side * du * 1.0 + out * dv * 0.9
                        row.append(Vector((q.x, q.y, 0.46 - 0.32 * droop ** 3 + rng.uniform(-0.01, 0.01))))
                    grid.append(row)
                ft.panel(p, grid, 0.025, roof)
            continue
        for s in (-0.75, 0.75):
            q = center + side * s
            ft.stone(p, (q.x, q.y, 0.1), (0.42, 0.38, 0.3), wall, rng, yaw=a + math.pi / 2)
        ft.sweep(p, [center - side * 1.05 + Vector((0, 0, 0.36)), center + side * 1.05 + Vector((0, 0, 0.38))], 0.2, trim,
                 profile=seat, normal_hint=(0, 0, 1))
    p.soot_points.extend([(0.0, 0.0, 0.3), (0.0, 0.0, 1.0)])
    p.socket("socket.fire", (0.0, 0.0, 0.3))
    obj, sockets = finish(p, ground_z=-0.35, rust_height=1.0)
    return obj, {"sockets": sockets, "collision": "mesh (open enclosure; a box proxy would block the council ground)",
                 "notes": "trilithon gate faces +Z; fire pit at socket.fire"}


def route_pole():
    """路标杆：石堆基座、略弯漂白木杆、两道十字横杆、皮带缠绑、顶部角架；挂皮囊、骨片串与顺风布条。"""
    asset = "fauna-route-pole"
    rock = ft.bind(asset, "wall", "env.grayharbor.rock", ROCK, 1.5)
    hide = ft.bind(asset, "roof", "trim.fabric.leather", (0.58, 0.42, 0.3), 1.0)
    bone = ft.bind(asset, "trim", "trim.wood.planks", BONE, 0.8)
    p = Piece(f"bld.{asset}.lod0", rock, hide, bone)
    rng = random.Random(7505)
    for ring_r, z, n, s in ((0.62, 0.1, 8, 0.36), (0.42, 0.34, 6, 0.3), (0.22, 0.55, 4, 0.24)):
        for k in range(n):
            a = 2 * math.pi * k / n + rng.uniform(-0.15, 0.15) + z * 3
            ft.stone(p, (math.cos(a) * ring_r, math.sin(a) * ring_r, z), (s * rng.uniform(0.9, 1.3), s * rng.uniform(0.8, 1.1), s * 0.75),
                     rock, rng, yaw=a + math.pi / 2, pitch=rng.uniform(-0.15, 0.15), roll=rng.uniform(-0.2, 0.05), chamfer=0.62,
                     jitter=0.08)
    path = ft.curve([(0, 0, -0.4), (0.03, -0.02, 1.5), (0.0, 0.03, 3.0), (0.06, -0.02, 4.7)], 3)
    ft.sweep(p, path, [0.1 - 0.04 * i / (len(path) - 1) for i in range(len(path))], bone, 8)

    def at(z):
        for a, b in zip(path[:-1], path[1:]):
            if a.z <= z <= b.z:
                return a.lerp(b, (z - a.z) / (b.z - a.z))
        return path[-1]

    ft.sweep(p, ft.curve([(-1.0, 0.02, 3.82), (0.0, 0.0, 3.9), (1.0, -0.02, 3.88)], 3), 0.045, bone, 6)
    ft.sweep(p, ft.curve([(0.02, -0.72, 3.02), (0.0, 0.0, 3.05), (0.0, 0.7, 2.98)], 3), 0.04, bone, 6)
    for z, bands in ((3.87, 3), (3.02, 3), (1.25, 4), (2.3, 2)):
        ft.lashing(p, at(z), (0, 0, 1), 0.1 - 0.008 * z, hide, bands, 0.045)
    top = path[-1]
    for side in (-1, 1):
        base = top - Vector((0, 0, 0.22))
        beam = [base, base + Vector((side * 0.22, 0.0, 0.14)), base + Vector((side * 0.45, 0.05, 0.42)),
                base + Vector((side * 0.52, 0.1, 0.78))]
        main = ft.root(p, beam, 0.035, 0.012, bone, 3, 6)
        for i in (3, 5, 7):
            q = main[i]
            ft.root(p, [q, q + Vector((side * 0.04, -0.12, 0.12)), q + Vector((side * 0.02, -0.18, 0.3))], 0.018, 0.006, bone, 2, 5)
    ft.lashing(p, top - Vector((0, 0, 0.2)), (0, 0, 1), 0.075, hide, 3, 0.03)
    wind = (1.0, 0.3)
    hide_bag(p, (-0.85, 0.02, 3.8), hide, hide, rng, 1.0, 0.35)
    hide_bag(p, (0.02, -0.55, 3.0), hide, hide, rng, 0.75, 0.22)
    bone_string(p, (0.78, -0.01, 3.84), 4, bone, hide, rng)
    bone_string(p, (0.0, 0.52, 2.97), 3, bone, hide, rng)
    for x, length in ((-0.45, 0.85), (-0.3, 1.1), (0.3, 0.95), (0.45, 0.7)):
        ft.strip(p, (x, 0.0, 3.82), length, rng.uniform(0.08, 0.12), hide, rng, wind)
    ft.strip(p, (0.0, 0.18, 2.98), 0.8, 0.1, hide, rng, wind)
    for k in range(3):
        ft.strip(p, top - Vector((0.0, 0.0, 0.35 + k * 0.08)), rng.uniform(1.1, 1.5), 0.1, hide, rng, wind)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.8)
    return obj, {"sockets": sockets, "collision": "box"}
