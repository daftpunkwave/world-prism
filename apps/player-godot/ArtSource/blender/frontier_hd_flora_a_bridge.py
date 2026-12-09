"""根庭藤桥（flora-root-bridge）：一座由活根长成、横跨苔庭泻湖水道的拱桥。

核心职责：桥面由七股并生活根愈合而成（两侧边根更粗），上铺苔踏面；桥面下两侧各一束三股编辫拱根自两岸根结拱起托住桥面，
          拱根与桥面之间有短根连系；两侧扶手为三股细根编辫，立根与斜交网根把扶手与桥面边根织在一起，几处立根顶上
          托着发光根节；两端根结（母根）以板根抓住岸坡、部分顺岸坡扎入水中；拱下垂下气根直入水底，几处挂苔帘。
交互契约：root_bridge() 返回 kit_hd.finish_hd 的 (对象 bld.flora-root-bridge, 附件)；材质槽 bark / moss / glow(bio-glow)；
          跨度沿局部 X，桥面中线 z(x) = 0.35 + 2.0·(1 − (x/10.5)²)（|x| ≤ 10.5，±5 厘米），步行宽 2.1 米（y −1.05..1.05），
          扶手高出桥面约 1.0 米（y ±1.3）；两端根结在 |x| 9–11.5 坐在 z 0 的岸上；气根下到 z −2.15。
约束与禁忌：占地 ≤ 24×5.5（z > −0.25 部分）、埋深 ≤ 2.2、面数 ≤ 26000；桥面以上不放任何挡路的东西；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_a_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

KEY = "flora-root-bridge"
HALF = 10.5
RAIL_Y, RAIL_H = 1.3, 1.0


def deck_z(x: float) -> float:
    """桥面中线高度（合同剖面）；两端外延部分顺势下压进根结。"""
    ax = abs(x)
    if ax <= HALF:
        return 0.35 + 2.0 * (1 - (x / HALF) ** 2)
    return 0.35 - 0.85 * (ax - HALF)


def arch_z(x: float) -> float:
    return -0.7 + 2.05 * (1 - (x / 11.3) ** 2) ** 0.85


def xs(x0: float, x1: float, n: int) -> list[float]:
    return [x0 + (x1 - x0) * i / n for i in range(n + 1)]


def deck(p, bark: str, moss: str, rng: random.Random):
    """七股并生的桥面根（相邻两股缓缓互绕）+ 贴合合同剖面的苔踏面（边缘不规则、两侧露出边根）。"""
    for i in range(7):
        y0 = -0.9 + 0.3 * i
        edge = i in (0, 6)
        r = 0.22 if edge else rng.uniform(0.15, 0.19)
        drop = 0.28 if edge else 0.22
        ph = rng.uniform(0, 6)
        path = [Vector((x, y0 + 0.05 * math.sin(x * 0.8 + ph) * (not edge), deck_z(x) - drop + 0.03 * math.sin(x * 1.3 + ph)))
                for x in xs(-11.6, 11.6, 40)]
        fk.psweep(p, path, r, bark, 7)
    rows = []
    for j, x in enumerate(xs(-10.85, 10.85, 34)):
        z = deck_z(x)
        row = []
        for c in range(7):
            s = -1.0 + c / 3
            jag = 0.06 * math.sin(x * 3.1 + c * 1.7) if c in (0, 6) else 0.0
            lump = 0.018 * math.sin(x * 2.3 + c * 2.1) * math.cos(x * 1.1 - c) if 0 < c < 6 and 0 < j < 34 else 0.0
            row.append(Vector((x, s * (1.05 + jag), z + 0.015 * (1 - s * s) - 0.04 * s * s + lump)))
        rows.append(row)
    ft.panel(p, [list(reversed(r)) for r in rows], 0.12, moss)
    # 边根上的苔垫（步道以外），让踏面边缘长出来而不是铺上去。
    for i in range(12):
        x = -9.2 + 18.4 * i / 11 + rng.uniform(-0.4, 0.4)
        side = 1 if i % 2 else -1
        fk.cushion(p, Vector((x, side * 1.12, deck_z(x) - 0.08)), rng.uniform(0.3, 0.55), 0.2, 0.12, moss, rng, 0.0, 12)


def arch(p, bark: str, rng: random.Random):
    """两侧拱根（三股编辫）+ 拱与桥面间的连系短根 + 拱间横根。"""
    for side in (-1, 1):
        ctrl = [Vector((x, side * (1.0 + 0.06 * math.sin(x)), arch_z(x))) for x in (-11.3, -9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0, 11.3)]
        strands = ft.braid(p, ctrl, bark, 3, lambda t: 0.22 + 0.08 * abs(2 * t - 1), 0.2, 6.0, 4, 6, phase=side)
        center = ft.curve(ctrl, 4)
        _, _, ns, bs = ft.frames(center)
        for k, (i0, i1) in enumerate(((3, 15), (12, 26), (19, 31))):
            path = []
            for i in range(i0, i1 + 1):
                th = k * 2.1 + 2.2 * 2 * math.pi * (i - i0) / (i1 - i0)
                path.append(center[i] + (ns[i] * math.cos(th) + bs[i] * math.sin(th)) * 0.42)
            ft.sweep(p, ft.curve(path, 2), [0.07 - 0.03 * abs(2 * j / (2 * len(path) - 2) - 1) for j in range(2 * len(path) - 1)], bark, 5)
        for x in (-8.3, -6.1, -4.4, -2.2, -0.6, 1.4, 3.3, 5.0, 7.1, 8.6):
            xx = x + rng.uniform(-0.3, 0.3)
            lean = rng.uniform(-0.35, 0.35)
            ft.root(p, [Vector((xx, side * 1.0, arch_z(xx) - 0.05)), Vector((xx + lean * 0.5, side * 0.97, (arch_z(xx) + deck_z(xx)) / 2)),
                        Vector((xx + lean, side * 0.9, deck_z(xx + lean) - 0.2))], rng.uniform(0.1, 0.15), 0.09, bark, 2, 5)
    for x in (-6.5, -2.5, 1.5, 5.5):
        ft.root(p, [Vector((x, -1.05, arch_z(x) + 0.05)), Vector((x + 0.3, 0.0, arch_z(x) - 0.12)), Vector((x + 0.5, 1.05, arch_z(x + 0.5) + 0.05))],
                0.1, 0.09, bark, 3, 5)


def rails(p, bark: str, glow: str, rng: random.Random) -> list[Vector]:
    """扶手：三股细根编辫（端部下弯扎入根结）；立根 + 斜交网根；几处立根顶上托发光根节。返回发光根节位置。"""
    nodes = []
    for side in (-1, 1):
        y = side * RAIL_Y
        knot = Vector((-10.75, side * 1.75, 0.55))
        ctrl = [knot + Vector((-0.2, 0, -0.2)), Vector((-10.45, y * 1.12, deck_z(-10.5) + RAIL_H * 0.8))]
        ctrl += [Vector((x, y + 0.05 * math.sin(x * 0.9 + side), deck_z(x) + RAIL_H + 0.04 * math.sin(x * 1.7)))
                 for x in (-9.4, -7.0, -4.6, -2.3, 0.0, 2.3, 4.6, 7.0, 9.4)]
        ctrl += [Vector((10.45, y * 1.12, deck_z(10.5) + RAIL_H * 0.8)), Vector((10.95, side * 1.75, 0.35))]
        ft.braid(p, ctrl, bark, 3, lambda t: 0.06 + 0.05 * abs(2 * t - 1) ** 3, 0.065, 13.0, 3, 5, phase=side * 1.3)
        # 立根：间距不等，个别在顶部分叉；三处托发光根节。
        posts, x = [], -9.3 + rng.uniform(0.0, 0.4)
        while x < 9.4:
            posts.append(x)
            x += rng.uniform(1.3, 2.1)
        lamps = {min(range(len(posts)), key=lambda i: abs(posts[i] - t)) for t in ((-6.5, 0.4, 6.8) if side < 0 else (-3.2, 3.6))}
        for i, x in enumerate(posts):
            big = i in lamps
            r0 = 0.12 if big else rng.uniform(0.06, 0.09)
            top = deck_z(x) + RAIL_H
            base = Vector((x, side * 1.08, deck_z(x) - 0.22))
            bend = rng.uniform(-0.25, 0.25)
            ft.root(p, [base, Vector((x + bend * 0.6, side * 1.22, (base.z + top) / 2)), Vector((x + bend, y, top + (0.1 if big else 0.0)))],
                    r0, r0 * 0.6, bark, 2, 6 if big else 5)
            if not big and rng.random() < 0.35:
                mid = Vector((x + bend * 0.5, side * 1.2, base.z + (top - base.z) * 0.6))
                ft.root(p, [mid, Vector((x - bend - 0.3, y, top - 0.02))], r0 * 0.6, r0 * 0.45, bark, 2, 4)
            if big:
                q = Vector((x + bend, y, top + 0.32))
                fk.bulb(p, q, 0.16, glow, 8, 1.15)
                fk.cradle(p, q, 0.16, bark, rng, 3, 0.3, 0.035)
                nodes.append(q)
        # 网根：相邻立根之间一根弯曲斜根（方向、粗细、弓度各异），偶尔两根交叉。
        for a, b in zip(posts[:-1], posts[1:]):
            pairs = [(a, b) if rng.random() < 0.5 else (b, a)]
            if rng.random() < 0.35:
                pairs.append((pairs[0][1], pairs[0][0]))
            for x0, x1 in pairs:
                x0 += rng.uniform(-0.15, 0.15)
                x1 += rng.uniform(-0.15, 0.15)
                lo = Vector((x0, side * 1.1, deck_z(x0) - 0.08))
                hi = Vector((x1, side * 1.27, deck_z(x1) + RAIL_H - 0.04))
                sag = Vector((0, side * rng.uniform(0.0, 0.1), rng.uniform(-0.18, 0.05)))
                ft.sweep(p, [lo, lo.lerp(hi, 0.35) + sag, lo.lerp(hi, 0.7) + sag * 0.6, hi], [0.05, 0.042, 0.036, 0.03], bark, 4)
    return nodes


def abutments(p, bark: str, moss: str, rng: random.Random):
    """两端母根结：步道两侧各一团根瘤（扶手在此收头），板根四散抓住岸面并陡插入土；桥面根在中间顺坡没入岸土
    （步道保持通畅）；向水道一侧的根顺岸坡扎进水里。"""
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = Vector((sx * 10.8, sy * 1.75, 0.35))
            fk.cushion(p, c, 0.75, 0.62, 0.6, bark, rng, rng.uniform(0, 3), 18)
            fk.cushion(p, c + Vector((sx * 0.1, sy * 0.1, 0.42)), 0.5, 0.45, 0.2, moss, rng, rng.uniform(0, 3), 14)
            for k in range(5):
                a = (-0.2 + 1.7 * k / 4) * sy + rng.uniform(-0.12, 0.12)
                d = Vector((sx * math.cos(a), math.sin(a), 0.0))
                reach = rng.uniform(1.2, 2.0)
                end = c + d * reach
                end.x = sx * min(11.6, abs(end.x))
                end.y = max(-2.45, min(2.45, end.y))
                ft.root(p, [c + UP * 0.25 - d * 0.2, c.lerp(end, 0.45) + UP * 0.0, end + Vector((0, 0, -0.65)),
                            end + d * 0.6 + Vector((0, 0, -1.5))], 0.4, 0.1, bark, 3, 8, rng, 0.06, 0.9, flat=0.6)
        for sy in (-1, 1):
            base = Vector((sx * 10.0, sy * 1.15, 0.2))
            ft.root(p, [base + Vector((sx * 0.6, 0, 0.3)), base, Vector((sx * 9.0, sy * 1.55, -0.55)), Vector((sx * 8.3, sy * 1.85, -1.4)),
                        Vector((sx * 7.9, sy * 2.0, -1.95))], 0.3, 0.1, bark, 3, 7, rng, 0.06)


def hangings(p, bark: str, moss: str, rng: random.Random):
    """拱下气根（个别分叉）直入水底；几处苔帘挂在拱根上。"""
    for i, x in enumerate((-6.4, -5.9, -4.2, -2.9, -2.5, -0.9, 0.6, 1.1, 2.7, 4.3, 5.6, 6.1)):
        side = 1 if (i // 2) % 2 else -1
        top = Vector((x, side * 1.0, arch_z(x) - 0.15))
        reach_water = i % 4 != 3
        end_z = -2.1 if reach_water else rng.uniform(-0.4, 0.2)
        ctrl = [top + UP * 0.12]
        for t in (0.3, 0.6):
            ctrl.append(top.lerp(Vector((x, side * 1.2, end_z)), t) + Vector((rng.uniform(-0.25, 0.25), side * rng.uniform(0.0, 0.25), 0)))
        ctrl.append(Vector((x + rng.uniform(-0.4, 0.4), side * rng.uniform(1.0, 1.45), end_z)))
        path = ft.root(p, ctrl, rng.uniform(0.07, 0.1), 0.03, bark, 3, 5, rng, 0.12)
        if i % 3 == 0 and reach_water:
            q = path[len(path) // 3]
            ft.root(p, [q, q + Vector((0.35, side * 0.2, -0.7)), Vector((q.x + 0.55, q.y + side * 0.25, -2.05))], 0.045, 0.025, bark, 2, 4)
    for x, side, length in ((-5.4, -1, 1.2), (-2.0, 1, 0.9), (1.6, -1, 1.4), (3.4, 1, 1.0), (6.6, -1, 0.8), (-7.6, 1, 0.7)):
        for k in range(3):
            fk.beard(p, Vector((x + (k - 1) * 0.14, side * 1.14, arch_z(x) - 0.12)), length * rng.uniform(0.55, 1.0), moss, rng,
                     0.09, (0.0, side * 0.3))


def root_bridge():
    s = fk.slots(KEY, "bark", "moss", "glow")
    p = fk.piece(KEY, s)
    bark, moss, glow = s
    rng = random.Random(9202)
    deck(p, bark, moss, rng)
    arch(p, bark, rng)
    nodes = rails(p, bark, glow, rng)
    abutments(p, bark, moss, rng)
    hangings(p, bark, moss, rng)
    nodes.sort(key=lambda q: abs(q.x))
    p.socket("socket.glow.0", nodes[0])
    p.socket("socket.glow.1", nodes[1])
    return hd.finish_hd(p, bevel=0.0, ground_z=0.0, rust_height=1.0)
