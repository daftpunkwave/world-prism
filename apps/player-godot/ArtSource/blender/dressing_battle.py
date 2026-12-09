"""旧战场装点资产：坍塌的混凝土地堡、之字形堑壕段（沿 X 无缝拼接）、烧毁的旧装甲车残骸。

核心职责：地堡=1 米厚墙体、外八字斜面射击孔（上方吊着歪斜的钢挡板）、大倒角顶板，左后角顶板断成三块塌进室内、断口钢筋外翻，
          后墙铁门半开，入口两道沙袋墙，顶上一排沙袋，两侧土垛、后侧碎块堆；堑壕=闭合高度场土垛（壕底、壕壁、胸墙、外坡）
          + 木板护壁与圆木桩（一段换成瓦楞铁皮）+ 两段射击踏台 + 走道木格栅 + 胸墙沙袋 + 前方螺旋桩、三道铁丝与一段蛇腹刺网；
          装甲车=窄下车体 + 宽上车体（长倾斜首上装甲）、侧裙板（缺失、歪挂）、补焊装甲与备用履带板、发动机格栅与排气管、
          铸造炮塔被炸离座圈歪斜、炮管下垂、指挥塔舱盖掀开；左侧履带断开甩在车前，整车侧倾下陷并被风积雪埋住一侧。
交互契约：返回 (对象, extra)。堑壕 extra.tileable 沿 X 16 米，两端截面一致；地堡射击孔与装甲车车首朝 glTF +Z/+X 见 notes。
约束与禁忌：只做残骸，不出现可辨认的现实军队徽记与型号；未爆弹不建模为可交互物；烧蚀只用烟熏遮罩表现。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import UP, place


def bunker_ruin():
    """坍塌地堡：外形 9.2×6.8 米、顶高约 3 米；正面外八字射击孔与歪挂钢挡板，左后角顶板断成三块塌入，断口钢筋外翻；
    后墙铁门半开，入口两道沙袋墙，顶部前沿一排沙袋；两侧土垛、前方低矮土坡，后侧混凝土碎块与钢筋。"""
    asset = "bunker-ruin"
    names = dk.slots(asset, ("trim.architecture.concrete", (0.6, 0.6, 0.57), 2.0),
                     ("trim.fabric.canvas", (0.55, 0.5, 0.4), 0.8),
                     ("trim.metal.rust", (0.52, 0.4, 0.32), 1.0, 1.0))
    conc, bag, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(8101)
    hx, hy, t, base, top = 4.6, 3.4, 1.0, -0.6, 2.2
    yo, yi = -hy, -hy + t
    for corners in (
            [(-hx, yo, base), (-1.6, yo, base), (-hx, yi, base), (-1.3, yi, base), (-hx, yo, top), (-1.6, yo, top), (-hx, yi, top), (-1.3, yi, top)],
            [(1.6, yo, base), (hx, yo, base), (1.3, yi, base), (hx, yi, base), (1.6, yo, top), (hx, yo, top), (1.3, yi, top), (hx, yi, top)],
            [(-1.6, yo, base), (1.6, yo, base), (-1.3, yi, base), (1.3, yi, base), (-1.6, yo, 0.85), (1.6, yo, 0.85), (-1.3, yi, 1.05), (1.3, yi, 1.05)],
            [(-1.6, yo, 1.75), (1.6, yo, 1.75), (-1.3, yi, 1.5), (1.3, yi, 1.5), (-1.6, yo, top), (1.6, yo, top), (-1.3, yi, top), (1.3, yi, top)]):
        dk.hexa(p, corners, conc)
    right = dk.basis((hx, -hy, 0.0), (0, 1, 0))
    dk.slab(p, right, 0.0, 2 * hy, base, top, top, t, conc)
    left = dk.basis((-hx, hy, 0.0), (0, -1, 0))
    tops = dk.jagged(rng, 0.0, hy - 0.4, 0.4, 1.9, 0.5, 0.3)
    for (a, ha), (b, hb) in zip(tops[:-1], tops[1:]):
        dk.slab(p, left, a, b, base, ha, hb, t, conc)
    dk.slab(p, left, hy - 0.4, 2 * hy, base, top, top, t, conc)
    back = dk.basis((hx, hy, 0.0), (-1, 0, 0))
    dk.slab(p, back, 0.0, 1.4, base, top, top, t, conc)
    dk.slab(p, back, 1.4, 2.4, 1.95, top, top, t, conc)
    dk.slab(p, back, 2.4, hx, base, top, top, t, conc)
    tops = dk.jagged(rng, hx, 2 * hx, 1.8, 0.5, 0.5, 0.3)
    for (a, ha), (b, hb) in zip(tops[:-1], tops[1:]):
        dk.slab(p, back, a, b, base, ha, hb, t, conc)
    # 顶板：大倒角，左后角断裂塌入。
    o = 0.3
    dk.hexa(p, [(x, y, z) for z, (x0, x1, y0, y1) in ((top, (-hx - o, hx + o, -hy - o, 0.4)), (top + 0.8, (-hx, hx, -hy, 0.4)))
                for y in (y0, y1) for x in (x0, x1)], conc)
    dk.hexa(p, [(x, y, z) for z, (x0, x1, y0, y1) in ((top, (0.0, hx + o, 0.4, hy + o)), (top + 0.8, (0.0, hx, 0.4, hy)))
                for y in (y0, y1) for x in (x0, x1)], conc)
    dk.block(p, place((-2.5, 1.5, 1.75), 0.08, 0.12, -0.5), (3.6, 1.9, 0.75), conc)
    dk.block(p, place((-1.3, 2.8, 0.55), -0.2, 0.55, 0.3), (2.0, 1.7, 0.7), conc)
    dk.block(p, place((-3.6, 2.9, -0.1), 0.4, 0.1, -0.2), (2.0, 1.4, 0.7), conc)
    for i in range(11):
        x = -hx - 0.2 + i * 0.42
        dk.rebar(p, (x, 0.42, top + 0.2 + rng.uniform(0, 0.4)), (rng.uniform(-0.2, 0.2), 1.0, -0.5), rng.uniform(0.4, 0.9), iron, rng)
    for i in range(7):
        y = 0.6 + i * 0.45
        dk.rebar(p, (-0.02, y, top + 0.2 + rng.uniform(0, 0.4)), (-1.0, rng.uniform(-0.2, 0.2), -0.4), rng.uniform(0.4, 0.8), iron, rng)
    dk.rubble(p, (-2.6, 1.9, base + 0.2), 1.6, conc, rng, 11, (0.25, 0.65))
    # 射击孔挡板、烟熏、通风管。
    dk.block(p, place((0.15, yo - 0.32, 1.95), 0.06, 0.04, 0.55), (3.3, 0.06, 0.75), iron)
    for x in (-1.4, 1.5):
        ft.tube(p, (x, yo + 0.02, 2.05), (x, yo - 0.3, 2.2), 0.03, iron, 5)
    p.soot_points.append((0.0, yo - 0.1, 1.3))
    vent = [Vector((2.4, -1.0, top + 0.7)), Vector((2.4, -1.0, top + 1.5)), Vector((2.55, -1.2, top + 1.75))]
    ft.sweep(p, vent, 0.11, iron, 8)
    # 后墙铁门与门框、沙袋墙。
    d0, d1 = hx - 2.4, hx - 1.4
    for x in (d0 - 0.02, d1 + 0.02):
        dk.plank(p, (x, hy + 0.02, 0.85), (0.08, 0.12, 2.2), iron)
    dk.plank(p, ((d0 + d1) / 2, hy + 0.02, 1.97), (1.12, 0.12, 0.08), iron)
    ang = math.radians(38)
    u = Vector((-math.cos(ang), math.sin(ang), 0))
    dk.block(p, dk.frame3(Vector((d1 - 0.02, hy + 0.08, 0.98)) + u * 0.5, u, UP), (0.98, 1.9, 0.07), iron)
    for i in range(3):
        dk.block(p, dk.frame3(Vector((d1 - 0.02, hy + 0.12, 0.4 + i * 0.6)) + u * 0.5, u, UP), (0.9, 0.06, 0.04), iron, facet=True)
    for x in (d0 - 0.5, d1 + 0.55):
        dk.sandbag_wall(p, (x, hy + 0.25, 0.0), (x, hy + 2.4, 0.0), 4, bag, rng, drop=lambda i, r: r == 3 and i > 1)
    dk.sandbag_wall(p, (-2.6, yo + 0.35, top + 0.8), (2.6, yo + 0.35, top + 0.8), 2, bag, rng, drop=lambda i, r: (i, r) in ((3, 1), (6, 0)))
    dk.sandbag_wall(p, (-3.6, yo - 0.9, 0.0), (-2.0, yo - 0.7, 0.0), 2, bag, rng)
    for _ in range(5):
        sx = rng.uniform(-3.4, -2.1)
        dk.sandbag(p, (sx, yo - rng.uniform(1.2, 1.7), 0.07), rng.uniform(0, 3), bag, pitch=rng.uniform(-0.2, 0.2))

    def berm(x, y):
        return max(dk.ridge(x, y, (-5.55, -3.2), (-5.55, 2.8), 1.7, 0.7, 3.0),
                   dk.ridge(x, y, (5.55, 3.2), (5.55, -3.2), 1.8, 0.7, 3.0),
                   dk.ridge(x, y, (-5.4, -4.2), (5.4, -4.1), 0.35, 2.2, 0.9))

    dk.snowfield(p, -9.2, 9.2, -6.6, 5.4, 0.42, berm, conc, ripple=0.04)
    dk.rubble(p, (-4.2, 4.4, 0.0), 1.7, conc, rng, 12, (0.3, 0.8))
    for _ in range(4):
        q = Vector((rng.uniform(-5.6, -3.0), rng.uniform(3.8, 5.2), 0.15))
        dk.rebar(p, q, (rng.uniform(-1, 1), rng.uniform(-1, 1), 0.6), rng.uniform(0.5, 1.0), iron, rng)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.4)
    return obj, {"sockets": sockets, "collision": "box 9.2 × 6.8 × 3 m for the casemate + convex hulls for the side berms",
                 "notes": "firing slit faces +Z; entrance with steel door and sandbag walls at -Z; collapsed corner at back-left"}


def _offset(pts, d):
    out = []
    for i in range(len(pts)):
        t0 = (pts[i] - pts[max(0, i - 1)]) if i > 0 else (pts[1] - pts[0])
        t1 = (pts[min(len(pts) - 1, i + 1)] - pts[i]) if i < len(pts) - 1 else t0
        n0 = Vector((-t0.y, t0.x)).normalized()
        n1 = Vector((-t1.y, t1.x)).normalized()
        m = (n0 + n1).normalized()
        out.append(pts[i] + m * d / max(0.3, m.dot(n0)))
    return out


def _segments(pts):
    return list(zip(pts[:-1], pts[1:]))


def trench_segment():
    """之字形堑壕段：长 16 米沿 X 无缝拼接（两端为同一直段截面）；壕内宽 1.2 米、胸墙高约 1.1 米并缓坡入地；
    木板护壁与圆木桩（前壁一段换成瓦楞铁皮）、两段射击踏台、木格栅走道、前胸墙沙袋；前方螺旋桩、三道铁丝与一段蛇腹刺网。"""
    asset = "trench-segment"
    names = dk.slots(asset, ("trim.wood.planks", (0.5, 0.45, 0.39), 1.2),
                     ("env.grayharbor.mud", (0.56, 0.52, 0.47), 3.0),
                     ("trim.metal.rust", (0.52, 0.4, 0.32), 1.0, 1.0))
    wood, earth, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(8202)
    line = [Vector(q) for q in ((-8.0, 0.0), (-5.5, 0.0), (-4.3, 1.3), (-1.2, 1.3), (0.0, 0.0), (1.2, -1.3), (4.3, -1.3), (5.5, 0.0), (8.0, 0.0))]
    segs = _segments(line)

    def dist(x, y):
        q = Vector((x, y))
        best = 1e9
        for a, b in segs:
            ab = b - a
            t = max(0.0, min(1.0, (q - a).dot(ab) / ab.length_squared))
            best = min(best, (q - (a + ab * t)).length)
        return best

    def height(x, y):
        d = dist(x, y)
        wave = 0.05 * math.sin(2 * math.pi * x * 3 / 16 + y) + 0.03 * math.sin(2 * math.pi * x * 5 / 16 - 2 * y)
        if d < 0.62:
            return -0.06
        if d < 0.78:
            return -0.06 + (1.12 + wave) * (d - 0.62) / 0.16
        if d < 1.3:
            return 1.08 + wave
        k = min(1.0, (d - 1.3) / 2.4)
        return -0.06 + (1.14 + wave) * (1 - k * k * (3 - 2 * k))

    dk.heightfield(p, -8.0, 8.0, -4.4, 4.4, 48, 26, height, lambda c: earth, base=-0.5)
    for side in (-1, 1):
        wall = _offset(line, side * 0.64)
        for k, (a, b) in enumerate(_segments(wall)):
            d = b - a
            yaw = math.atan2(d.y, d.x)
            mid = (a + b) / 2
            if side < 0 and k == 5:
                m = dk.frame3(Vector((a.x, a.y, -0.1)), (d.x, d.y, 0), UP)
                count = max(1, round(d.length / 0.85))
                for i in range(count):
                    dk.sheet(p, m @ Matrix.Translation(((i + 0.5) * d.length / count, 0.0, 0.0)), d.length / count + 0.08, 1.2, iron,
                             0.15, 0.03)
            else:
                for z in (0.17, 0.5, 0.83):
                    dk.plank(p, (mid.x, mid.y, z + rng.uniform(-0.02, 0.02)), (d.length + 0.06, 0.04, 0.3), wood, yaw,
                             rng.uniform(-0.01, 0.01), rng.uniform(-0.03, 0.03))
            n = Vector((-d.y, d.x)).normalized() * side * 0.07
            count = max(1, round(d.length / 1.1))
            for i in range(count):
                q = a + d * ((i + 0.5) / count) + n
                ft.tube(p, (q.x, q.y, -0.4), (q.x + rng.uniform(-0.03, 0.03), q.y, 1.18 + rng.uniform(-0.05, 0.08)), 0.065, wood, 7)
    for k, (a, b) in enumerate(segs):
        d = b - a
        yaw = math.atan2(d.y, d.x)
        n = Vector((-d.y, d.x)).normalized()
        for s in (-0.3, 0.3):
            q = (a + b) / 2 + n * s
            dk.plank(p, (q.x, q.y, 0.03), (d.length + (0.0 if k in (0, len(segs) - 1) else 0.3), 0.08, 0.07), wood, yaw)
        count = int(d.length / 0.28)
        for i in range(count):
            q = a + d * ((i + 0.5) / count)
            dk.plank(p, (q.x, q.y, 0.085), (0.1, 0.82, 0.035), wood, yaw, 0.0, rng.uniform(-0.02, 0.02), facet=True)
        if k in (2, 5):
            q = (a + b) / 2 - n * 0.4
            dk.plank(p, (q.x, q.y, 0.24), (d.length - 0.4, 0.36, 0.42), wood, yaw)
    front = _offset(line, -1.05)
    for k, (a, b) in enumerate(_segments(front)):
        if k in (0, 7):
            continue
        dk.sandbag_wall(p, (a.x, a.y, 1.04), (b.x, b.y, 1.04), 2 if k in (2, 5) else 1, earth, rng, (0.58, 0.32, 0.15),
                        drop=lambda i, r: (i * 7 + r * 3 + k) % 9 == 0)
    # 铁丝障碍：螺旋桩（周期 8 米，跨段连续）、三道铁丝与一段蛇腹刺网。
    posts = [Vector((x, -3.35 + 0.15 * math.sin(math.pi * x / 4), 0.0)) for x in (-7.0, -5.0, -3.0, -1.0, 1.0, 3.0, 5.0, 7.0)]
    for q in posts:
        ft.tube(p, q - UP * 0.3, q + UP * 1.25, 0.018, iron, 5)
        for z in (0.35, 0.75, 1.15):
            dk.ring(p, q + Vector((0, 0.04, z)), (1, 0, 0), 0.035, 0.008, iron, 6, 3)
    ends = [Vector((-8.0, -3.35, 0.0))] + posts + [Vector((8.0, -3.35, 0.0))]
    for a, b in zip(ends[:-1], ends[1:]):
        for z in (0.35, 0.75, 1.15):
            dk.wire(p, a + UP * z, b + UP * z, iron, 0.05, 0.007, 5)
    dk.concertina(p, (-5.5, -4.0, 0.0), (3.5, -4.0, 0.0), iron, rng, 0.38, 0.32, 6)
    helmet = Vector((-2.6, 0.2, 1.12))
    ft.lathe(p, [(0.0, 0.0), (0.18, 0.0), (0.19, 0.02), (0.15, 0.1), (0.08, 0.15), (0.0, 0.16)], iron, 10, helmet, soft=True)
    dk.plank(p, (2.4, -0.6, 0.25), (0.5, 0.3, 0.3), iron, 0.4)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.9)
    return obj, {"sockets": sockets, "collision": "mesh (berm heightfield); the trench floor sits at ground level",
                 "tileable": {"axis": "X", "lengthMeters": 16.0, "note": "end sections are identical straight runs; wire pickets every 2 m"},
                 "notes": "front (enemy side, wire) faces +Z; earth berms rise 1.1 m and blend into the terrain at |z|=4.4"}


def _turret(p, hull: str, iron: str):
    """铸造炮塔（局部原点在座圈中心、炮口朝 +X）。"""
    def warp(a, i, r, z):
        return r * (1 + 0.2 * math.cos(a) ** 2) * (1 - 0.1 * max(0.0, -math.cos(a))), z

    ft.lathe(p, [(0.0, 0.0), (1.4, 0.0), (1.48, 0.2), (1.36, 0.58), (1.04, 0.84), (0.42, 0.94), (0.0, 0.95)], hull, 22, warp=warp)
    dk.hexa(p, [(x, y, z) for z, xs, w in ((0.12, (-2.45, -1.2), 0.85), (0.78, (-2.3, -1.2), 0.75)) for y in (-w, w) for x in xs], hull)
    for y in (-0.88, 0.88):
        ft.tube(p, (-2.5, y, 0.82), (-1.3, y, 0.82), 0.025, iron, 5)
    dk.hexa(p, [(x, y, z) for z, xs in ((0.18, (1.45, 1.95)), (0.78, (1.45, 1.8))) for y in (-0.55, 0.55) for x in xs], hull)
    droop = math.radians(-9)
    d = Vector((math.cos(droop), 0.0, math.sin(droop)))
    root = Vector((1.9, 0.0, 0.48))
    tip = root + d * 4.3 + Vector((0.0, 0.07, -0.1))
    ft.sweep(p, [root, root + d * 1.6, tip], [0.15, 0.12, 0.1], hull, 12)
    ft.lathe(p, [(0.0, -0.3), (0.15, -0.3), (0.16, -0.24), (0.16, 0.24), (0.15, 0.3), (0.0, 0.3)], hull, 10, matrix=dk.axis(tip, d), soft=False)
    for s in (-1, 1):
        dk.block(p, dk.frame3(tip + d * 0.05 + Vector((0, s * 0.16, 0)), d, (0, 0, 1)), (0.3, 0.06, 0.24), iron, facet=True)
    cupola = Vector((-0.35, 0.55, 0.9))
    ft.lathe(p, [(0.0, 0.0), (0.4, 0.0), (0.4, 0.26), (0.33, 0.3), (0.0, 0.3)], hull, 12, cupola, soft=False)
    ft.lathe(p, [(0.0, -0.03), (0.34, -0.03), (0.34, 0.03), (0.0, 0.03)], hull, 12, matrix=dk.axis(cupola + Vector((-0.05, 0.36, 0.62)),
                                                                                                    (0.2, 1.0, 0.35)), soft=False)
    ft.lathe(p, [(0.0, 0.0), (0.3, 0.0), (0.3, 0.05), (0.0, 0.05)], hull, 10, (-0.2, -0.55, 0.92), soft=False)
    for s in (-1, 1):
        for k in range(3):
            q = Vector((0.9, s * (1.15 + 0.02 * k), 0.4 + k * 0.13))
            ft.tube(p, q, q + Vector((0.18, s * 0.12, 0.08)), 0.045, iron, 6)
    ft.tube(p, (-1.0, -0.8, 0.85), (-1.0, -0.8, 1.35), 0.025, iron, 5)


def tank_hulk():
    """烧毁的旧装甲车残骸：车体 6.9 米；窄下车体 + 宽上车体（长倾斜首上装甲、补焊钢板与备用履带板）、发动机格栅与排气管、
    侧裙板（缺失、歪挂）、尾部原木；铸造炮塔被炸离座圈、歪转 34°、炮管下垂；左侧履带断开甩在车前；整车侧倾下陷，左侧风积雪。"""
    asset = "tank-hulk"
    names = dk.slots(asset, ("trim.metal.rust-plate", (0.5, 0.44, 0.38), 2.0, 1.0),
                     ("env.grayharbor.snow", (0.93, 0.95, 0.98), 4.0),
                     ("trim.metal.rust", (0.5, 0.39, 0.31), 1.0, 1.0))
    hull, snow, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(8303)
    _turret(p, hull, iron)
    p.transform(Matrix.Translation((0.5, 0.32, 1.93)) @ Matrix.Rotation(math.radians(34), 4, "Z") @ Matrix.Rotation(math.radians(5), 4, "Y")
                @ Matrix.Rotation(math.radians(-8), 4, "X"))
    lower = [(x, y, z) for y in (-1.0, 1.0) for x, z in ((-3.35, 0.32), (3.0, 0.32), (3.5, 0.82), (3.45, 1.25), (-3.45, 1.25), (-3.5, 0.55))]
    ft.hull(p, lower, hull)
    upper = [(x, y * s, z) for s in (-1, 1) for x, y, z in ((3.45, 1.75, 1.25), (-3.5, 1.75, 1.25), (2.3, 1.45, 1.86), (-3.4, 1.5, 1.86),
                                                          (2.95, 1.75, 1.45), (-3.5, 1.75, 1.6))]
    ft.hull(p, upper, hull)
    glacis = dk.frame3((2.9, 0.0, 1.55), (0, 1, 0), (-1.15, 0, 0.61))
    for y, size, rot in ((-0.7, (0.9, 0.75, 0.04), 0.06), (0.55, (1.1, 0.55, 0.04), -0.1)):
        dk.block(p, glacis @ Matrix.Translation((y, -0.05, 0.04)) @ Matrix.Rotation(rot, 4, "Z"), size, hull)
    for i in range(6):
        dk.block(p, glacis @ Matrix.Translation((-1.2 + i * 0.34, 0.32, 0.06)), (0.3, 0.16, 0.06), iron, facet=True)
    for i in range(6):
        dk.plank(p, (-2.95 + i * 0.24, 0.0, 1.88), (0.1, 2.2, 0.04), iron, facet=True)
    for s in (-1, 1):
        ft.sweep(p, ft.curve([Vector((-3.4, s * 1.0, 1.45)), Vector((-3.75, s * 1.0, 1.4)), Vector((-3.8, s * 1.0, 0.95))], 2), 0.09, iron, 8)
        p.soot_points.append((-3.8, s * 1.0, 0.9))
        ft.sweep(p, [Vector((x, s * 1.62, 1.55 + 0.08 * math.sin(x * 2.6))) for x in (-2.8, -1.6, -0.4, 0.8, 2.0)], 0.035, iron, 5)
    p.soot_points.append((-2.2, 0.0, 1.9))
    p.soot_points.append((0.5, 0.3, 2.6))
    ft.tube(p, (-3.62, -1.6, 1.68), (-3.62, 1.6, 1.68), 0.13, hull, 8)
    for s in (-1, 1):
        for i in range(6):
            x = -3.0 + i * 1.12
            if s < 0 and i in (1, 4):
                continue
            hinge = Vector((x, s * 1.79, 1.25))
            tilt = 0.45 if (s, i) == (-1, 2) else 0.0
            m = Matrix.Translation(hinge) @ Matrix.Rotation(s * tilt, 4, "X") @ Matrix.Rotation(0.25 if tilt else 0.0, 4, "Y")
            dk.block(p, m @ Matrix.Translation((0, 0, -0.27)), (1.06, 0.035, 0.52), hull)
    wheels = [(-3.15, 0.74, 0.42), (3.2, 0.7, 0.4)] + [(x, 0.42, 0.4) for x in (2.3, 1.4, 0.5, -0.4, -1.3, -2.2)]
    for y in (-1.35, 1.35):
        dk.track_unit(p, wheels, y, 0.6, iron, iron, 0.08, 0.25, broken=(0.43, 0.52) if y < 0 else None)
        for x in (1.6, 0.0, -1.6):
            ft.lathe(p, [(0.0, -0.2), (0.12, -0.2), (0.12, 0.2), (0.0, 0.2)], iron, 8, matrix=dk.axis((x, y, 1.06), (0, 1, 0)), soft=False)
    dk.ring(p, (0.0, 0.0, 1.88), UP, 1.2, 0.07, iron, 28, 4)
    run = [Vector((3.62, -1.35, 0.42)), Vector((4.1, -1.45, 0.05)), Vector((5.4, -1.85, 0.04)), Vector((6.3, -2.4, 0.04))]
    path = ft.curve(run, 4)
    for a, b in zip(path[:-1], path[1:]):
        d = b - a
        count = max(1, int(d.length / 0.25))
        for i in range(count):
            q = a + d * ((i + 0.5) / count)
            dk.block(p, dk.frame3(q + Vector((0, 0, 0.02)), d, (-d.y, d.x, 0)), (0.22, 0.6, 0.07), iron, facet=True)
    p.transform(Matrix.Translation((0.0, 0.0, -0.24)) @ Matrix.Rotation(math.radians(3), 4, "Y") @ Matrix.Rotation(math.radians(5), 4, "X"))

    def drifts(x, y):
        return max(dk.ridge(x, y, (-4.6, -2.25), (3.0, -2.15), 0.95, 3.6, 0.45, 0.3),
                   dk.ridge(x, y, (-4.0, 2.2), (-3.9, -2.4), 0.8, 2.2, 0.7),
                   dk.ridge(x, y, (-2.0, 2.4), (2.6, 2.6), 0.45, 0.8, 2.0, 0.4))

    dk.snowfield(p, -7.6, 7.0, -6.2, 5.2, 0.32, drifts, snow)
    ft.lathe(p, [(0.0, 0.0), (0.4, 0.0), (0.42, 0.06), (0.42, 0.22), (0.4, 0.28), (0.0, 0.28)], iron, 14,
             matrix=Matrix.Translation((4.6, -3.3, 0.05)) @ Matrix.Rotation(0.3, 4, "X"), soft=False)
    for _ in range(6):
        dk.plank(p, (rng.uniform(3.5, 6.5), rng.uniform(-4.5, 1.0), 0.04), (rng.uniform(0.4, 1.1), rng.uniform(0.3, 0.7), 0.04), hull,
                 rng.uniform(0, 3), rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.3)
    return obj, {"sockets": sockets, "collision": "box 7.2 × 3.6 × 2.4 m (hull) + box for the turret; the snow apron is walkable",
                 "notes": "hull front toward +X; turret blown off its ring and turned 34°; thrown left track in front"}
