"""战前遗构装点资产：断讯站（死去的中继分站）、混凝土框架三层废楼、石砌两层废宅。

核心职责：断讯站=八角混凝土台基与机房（壁柱、脱落的墙板与靠在台基上的残板、半开铁门）+ 环形检修走台（护栏断垂）+ 铜质炉芯柱
          与熄灭的散热鳍（缺失、外翻、掉落）+ 方格桅杆 + 残缺歪斜的天线环（一段断弧垂挂）+ 自环上垂落拖地的粗电缆、变压柜；
          废楼=通用“残墙”算法：沿墙长切条、按洞口扣除、顶线按坍塌轮廓锯齿裁切，再叠加混凝土柱、层间圈梁、残存楼板（断边、
          下垂板块、外露钢筋）、楼梯、阳台残栏、窗框残件与坍塌堆；石宅=毛石墙、浅色石质隅石/窗台/过梁与拱门、山墙与烟囱、
          烧黑的残椽与倒下的脊檩、残存楼板格栅与碎石堆。
交互契约：返回 (对象, extra)；正面（门、射击面、断讯站铁门）朝 Blender -Y（glTF +Z）。断讯站铜件绑定 patina（铜绿）参数。
约束与禁忌：断讯站是“死”的：不设发光槽；不写可读文字；墙体厚度与层高遵守建模规格（层高 3.1 米、窗 1.2×1.5 米、门 1×2.1 米以上）。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import UP, place


def _ruin_wall(p, m: Matrix, length: float, thick: float, z0: float, openings, top, slot: str, step: float = 0.9):
    """残墙：沿墙长按洞口边与 step 切条，每条扣除洞口后的实体区间按 top(s) 裁顶（锯齿断口），等高相邻块合并；
    块间不倒角（免得拼缝成竖槽）。openings=[(s中心, 宽, 底, 顶)]。"""
    cuts = {0.0, length}
    for s, w, _, _ in openings:
        cuts.update((s - w / 2, s + w / 2))
    marks = sorted(c for c in cuts if 0.0 <= c <= length)
    edges = []
    for a, b in zip(marks[:-1], marks[1:]):
        n = max(1, round((b - a) / step))
        edges += [a + (b - a) * i / n for i in range(n)]
    edges.append(length)
    pending = {}
    for a, b in zip(edges[:-1], edges[1:]):
        mid = (a + b) / 2
        holes = sorted((lo, hi) for s, w, lo, hi in openings if s - w / 2 - 1e-4 <= mid <= s + w / 2 + 1e-4)
        spans, cursor = [], z0
        for lo, hi in holes:
            spans.append((cursor, lo))
            cursor = hi
        spans.append((cursor, 1e9))
        ta, tb = top(a), top(b)
        alive = set()
        for lo, hi in spans:
            if hi - lo < 0.05 or max(ta, tb) < lo + 0.12:
                continue
            t0, t1 = min(hi, ta), min(hi, tb)
            run = pending.get(lo)
            if abs(t0 - t1) < 1e-6 and run and abs(run[1] - a) < 1e-6 and abs(run[2] - t0) < 1e-6:
                run[1] = b
                alive.add(lo)
                continue
            if run:
                dk.slab(p, m, run[0], run[1], lo, run[2], run[2], thick, slot, facet=True)
                del pending[lo]
            if abs(t0 - t1) < 1e-6:
                pending[lo] = [a, b, t0]
                alive.add(lo)
            else:
                dk.slab(p, m, a, b, lo, t0, t1, thick, slot, facet=True)
        for lo in [k for k in pending if k not in alive]:
            run = pending.pop(lo)
            dk.slab(p, m, run[0], run[1], lo, run[2], run[2], thick, slot, facet=True)
    for lo, run in pending.items():
        dk.slab(p, m, run[0], run[1], lo, run[2], run[2], thick, slot, facet=True)


def _profile(keys, rng: random.Random, rough: float = 0.35):
    """坍塌轮廓：keys=[(s, h)] 分段线性 + 固定种子的锯齿噪声。"""
    noise = {}
    peak = max(h for _, h in keys)

    def top(s):
        for (s0, h0), (s1, h1) in zip(keys[:-1], keys[1:]):
            if s0 <= s <= s1:
                h = h0 + (h1 - h0) * (s - s0) / max(1e-6, s1 - s0)
                break
        else:
            h = keys[-1][1]
        k = round(s * 4)
        if k not in noise:
            noise[k] = rng.uniform(-rough, rough)
        return h + (noise[k] if h < peak - 0.01 else 0.0)

    return top


def relay_substation_ruin():
    """断讯站：约 18.6 米；八角台基与机房（壁柱、两块脱落墙板、半开铁门）、环形走台与断垂护栏、铜炉芯与熄灭的散热鳍（缺失、外翻、
    掉落）、方格桅杆、缺一段并垂挂断弧的天线环与歪斜的小环、自环上垂落拖地的粗电缆、两台变压柜。"""
    asset = "relay-substation-ruin"
    names = dk.slots(asset, ("trim.architecture.concrete", (0.6, 0.6, 0.58), 2.0),
                     ("trim.metal.copper", (0.62, 0.5, 0.42), 1.5, 1.0, {"patina": 0.65}),
                     ("trim.metal.rust", (0.5, 0.39, 0.31), 1.0, 1.0))
    conc, copper, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(1601)
    octa = place((0, 0, 0), math.pi / 8)
    ft.lathe(p, [(0.0, -0.3), (4.4, -0.3), (4.4, 0.6), (4.1, 0.8), (3.7, 0.8), (3.7, 1.25), (3.5, 1.35), (0.0, 1.35)], conc, 8, matrix=octa,
             soft=False)
    ft.lathe(p, [(0.0, 1.3), (2.75, 1.3), (2.75, 5.1), (3.05, 5.2), (3.05, 5.5), (0.0, 5.5)], conc, 8, matrix=octa, soft=False)
    missing = {4, 7}
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        corner = Vector((math.cos(a) * 2.86, math.sin(a) * 2.86, 3.2))
        dk.block(p, place(corner, a), (0.42, 0.5, 3.8), conc)
        mid_a = a + math.pi / 8
        n = Vector((math.cos(mid_a), math.sin(mid_a), 0))
        face = n * 2.54
        if k in missing:
            dk.block(p, dk.frame3(face + UP * 3.2 + n * 0.02, (-n.y, n.x, 0), UP), (1.7, 2.9, 0.04), iron)
            fall = n * 3.75 + UP * 1.75
            dk.block(p, dk.frame3(fall, (-n.y, n.x, 0), n * -0.45 + UP), (1.8, 2.4, 0.22), conc)
        elif k != 5:
            dk.block(p, dk.frame3(face + UP * 3.2 + n * 0.05, (-n.y, n.x, 0), UP), (1.6, 3.2, 0.1), conc)
    door = Vector((0.0, -2.56, 1.35))
    ang = math.radians(48)
    u = Vector((math.cos(ang), -math.sin(ang), 0))
    for x in (-0.65, 0.65):
        dk.plank(p, (x, -2.6, 2.6), (0.12, 0.2, 2.5), iron)
    dk.plank(p, (0.0, -2.6, 3.9), (1.42, 0.2, 0.14), iron)
    dk.block(p, dk.frame3(door + Vector((-0.6, -0.08, 1.2)) + u * 0.6, u, UP), (1.2, 2.35, 0.08), iron)
    for i in range(5):
        h = 1.35 - (i + 1) * 0.27
        dk.plank(p, (0.0, -3.7 - i * 0.36, h / 2), (1.6, 0.36, h), conc)
    # 走台与护栏。
    ft.lathe(p, [(1.55, 5.5), (3.2, 5.5), (3.2, 5.6), (1.55, 5.6)], iron, 24, loop=True, soft=False)
    rail = [Vector((math.cos(a) * 3.15, math.sin(a) * 3.15, 6.55)) for a in (math.radians(d) for d in range(-60, 181, 12))]
    ft.sweep(p, rail, 0.03, iron, 5)
    for q in rail[::2]:
        ft.tube(p, q - UP * 0.95, q, 0.025, iron, 5)
    hang = [Vector((math.cos(math.radians(-72)) * 3.15, math.sin(math.radians(-72)) * 3.15, 6.5)), Vector((1.5, -3.6, 5.0)),
            Vector((2.3, -3.4, 3.9))]
    ft.sweep(p, ft.curve(hang, 3), 0.03, iron, 5)
    # 铜炉芯、熄灭的散热鳍、顶盖。
    ft.lathe(p, [(0.0, 5.5), (1.5, 5.5), (1.5, 11.0), (1.62, 11.05), (1.62, 11.3), (1.1, 11.75), (0.55, 11.85), (0.0, 11.85)], copper, 24)
    for z in (6.0, 8.2, 10.4):
        dk.ring(p, (0, 0, z), UP, 1.52, 0.05, copper, 24, 4)
    for k in range(24):
        a = 2 * math.pi * k / 24
        if k in (3, 4, 11, 17, 18, 21):
            continue
        n = Vector((math.cos(a), math.sin(a), 0))
        bent = {7: 0.3, 8: 0.45, 14: 0.25, 22: 0.6}.get(k, 0.0)
        base = n * 1.5 + UP * 5.9
        m = dk.frame3(base, n, UP)
        if bent:
            m = m @ Matrix.Rotation(-bent, 4, "Z")
        dk.block(p, m @ Matrix.Translation((0.28, 2.3, 0.0)), (0.56, 4.6, 0.06), copper)
    for a in (0.9, 3.9):
        n = Vector((math.cos(a), math.sin(a), 0))
        dk.block(p, dk.frame3(n * 2.4 + UP * 5.66, (-n.y, n.x, 0), n), (4.0, 0.56, 0.06), copper)
    # 方格桅杆。
    corners = ((1, 1), (-1, 1), (-1, -1), (1, -1))

    def leg(k, z):
        w = 0.75 - 0.45 * (z - 11.8) / 5.5
        return Vector((corners[k][0] * w, corners[k][1] * w, z))

    levels = [11.8, 13.2, 14.6, 15.9, 17.3]
    for k in range(4):
        ft.tube(p, leg(k, 11.4), leg(k, 17.3), 0.06, iron, 6)
        for z0, z1 in zip(levels[:-1], levels[1:]):
            ft.tube(p, leg(k, z1), leg((k + 1) % 4, z1), 0.03, iron, 4)
            ft.tube(p, leg(k, z0), leg((k + 1) % 4, z1), 0.025, iron, 4)
    ft.tube(p, (0, 0, 17.3), (0, 0, 18.6), 0.05, iron, 6, radius_end=0.015)
    # 天线环：主环缺一段、断弧垂挂、一根辐条折断；小环歪斜。
    zr, rr = 15.6, 2.8
    dk.ring(p, (0, 0, zr), UP, rr, 0.07, iron, 26, 5, arc=(math.radians(40), math.radians(300)))
    for a in (math.radians(d) for d in (60, 150, 240)):
        ft.tube(p, leg(0, zr).lerp(leg(2, zr), 0.5) + Vector((math.cos(a) * 0.4, math.sin(a) * 0.4, 0)),
                Vector((math.cos(a) * rr, math.sin(a) * rr, zr)), 0.04, iron, 5)
    stub = math.radians(330)
    ft.tube(p, Vector((math.cos(stub) * 0.45, math.sin(stub) * 0.45, zr)), Vector((math.cos(stub) * 1.4, math.sin(stub) * 1.4, zr - 0.25)),
            0.04, iron, 5)
    pivot = Vector((math.cos(math.radians(40)) * rr, math.sin(math.radians(40)) * rr, zr))
    arc = [Vector((math.cos(math.radians(d)) * rr, math.sin(math.radians(d)) * rr, zr)) for d in range(40, -21, -10)]
    swing = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(-72), 4, Vector((-math.sin(math.radians(40)), math.cos(math.radians(40)), 0))) \
        @ Matrix.Translation(-pivot)
    ft.sweep(p, [swing @ q for q in arc], 0.07, iron, 5)
    tilt = Matrix.Translation((0, 0, 17.0)) @ Matrix.Rotation(math.radians(18), 4, "X")
    ring2 = [tilt @ Vector((math.cos(a) * 1.5, math.sin(a) * 1.5, 0)) for a in (2 * math.pi * i / 20 for i in range(20))]
    ft.sweep(p, ring2, 0.045, iron, 5, closed=True)
    for a in (0.3, 2.4, 4.4):
        ft.tube(p, Vector((0, 0, 17.0)), tilt @ Vector((math.cos(a) * 1.5, math.sin(a) * 1.5, 0)), 0.03, iron, 4)
    end = swing @ arc[-1]
    cable = ft.curve([end, Vector((4.0, -3.4, 9.0)), Vector((5.2, -4.6, 3.0)), Vector((5.6, -5.3, 0.12)), Vector((6.6, -4.4, 0.1)),
                      Vector((7.4, -5.5, 0.1)), Vector((8.4, -4.9, 0.09))], 4)
    ft.sweep(p, cable, 0.075, iron, 7)
    # 变压柜与导管。
    for x, y, yaw in ((-3.2, 1.6, 0.4), (2.3, 2.9, -0.5)):
        dk.plank(p, (x, y, 1.35 + 0.8), (1.3, 0.9, 1.6), iron, yaw)
        for i in range(5):
            dk.plank(p, (x + math.cos(yaw) * (-0.5 + i * 0.25), y + math.sin(yaw) * (-0.5 + i * 0.25), 2.1), (0.04, 1.2, 1.2), iron, yaw)
        ft.sweep(p, ft.curve([Vector((x, y, 2.9)), Vector((x * 0.85, y * 0.85, 3.4)), Vector((x * 0.7, y * 0.7, 3.5))], 2), 0.06, iron, 6)
    dk.rubble(p, (3.6, -3.2, 0.1), 1.1, conc, rng, 7, (0.25, 0.55))
    obj, sockets = finish(p, ground_z=0.0, rust_height=2.0)
    return obj, {"sockets": sockets, "collision": "cylinder r=4.4 h=5.5 (plinth and housing) + cylinder r=1.6 for the core",
                 "notes": "dead relay sub-station (断讯站); no glow; copper core uses patina; door faces +Z; fallen cable trails toward +X/+Z"}


def ruin_building_a():
    """混凝土框架三层废楼：12×9 米，层高 3.1 米；正立面右侧与右山墙塌落成锯齿断口，背立面两层半；混凝土柱与圈梁随断口参差，
    柱顶外露钢筋；二层楼板左半完好、断边一块下垂，三层楼板只剩左后一角；楼梯、二层阳台残栏、残窗框、雨水管与坍塌堆。"""
    asset = "ruin-building-a"
    names = dk.slots(asset, ("trim.architecture.plaster", (0.66, 0.64, 0.6), 2.0),
                     ("trim.architecture.concrete", (0.6, 0.6, 0.57), 2.0),
                     ("trim.metal.rust", (0.5, 0.39, 0.31), 1.0, 1.0))
    plaster, conc, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(1701)
    hx, hy, t = 6.0, 4.5, 0.3
    floors = (0.3, 3.4, 6.5)

    def windows(length, skip=()):
        return [(s, 1.2, f + 0.9, f + 2.4) for f in floors for s in [b * 4 + o for b in range(int(length // 4)) for o in (1.0, 3.0)]
                if (s, f) not in skip]

    sides = (
        ((-hx, -hy), (1, 0), 2 * hx, [(0.0, 9.6), (4.6, 9.6), (6.2, 7.0), (8.4, 4.2), (10.4, 2.4), (12.0, 1.3)],
         [(6.0, 2.6, 0.3, 2.9)] + windows(12, {(5.0, 0.3), (7.0, 0.3)})),
        ((hx, -hy), (0, 1), 2 * hy, [(0.0, 1.3), (3.5, 2.2), (6.5, 3.6), (9.0, 6.2)], windows(8)),
        ((hx, hy), (-1, 0), 2 * hx, [(0.0, 6.2), (5.0, 7.0), (8.5, 9.0), (12.0, 9.6)], windows(12)),
        ((-hx, hy), (0, -1), 2 * hy, [(0.0, 9.6), (9.0, 9.6)], windows(8, {(1.0, 6.5)})))
    for (ox, oy), d, length, keys, holes in sides:
        m = dk.basis((ox, oy, 0.0), (d[0], d[1], 0.0))
        top = _profile(keys, rng)
        _ruin_wall(p, m, length, t, 0.3, holes, top, plaster)
        for s in [c * 4.0 for c in range(int(length // 4) + 1)]:
            s = min(max(s, 0.2), length - 0.2)
            h = top(s) + 0.25
            dk.slab(p, m, s - 0.22, s + 0.22, 0.0, h, h + rng.uniform(-0.2, 0.2), 0.42, conc, y0=0.08)
            if h < 9.4:
                for k in range(3):
                    dk.rebar(p, m @ Vector((s + (k - 1) * 0.12, -0.1, h)), m.to_3x3() @ Vector((rng.uniform(-0.3, 0.3), 0.2, 1.0)),
                             rng.uniform(0.35, 0.8), iron, rng)
        for f in floors[1:]:
            run = None
            cells = [i * 0.75 for i in range(int(length / 0.75) + 1)]
            for a in cells:
                ok = top(a) > f + 0.3 and a < length - 0.01
                if ok and run is None:
                    run = a
                elif not ok and run is not None:
                    dk.slab(p, m, run, a, f - 0.2, f + 0.2, f + 0.2, 0.36, conc, y0=0.05)
                    run = None
            if run is not None:
                dk.slab(p, m, run, length, f - 0.2, f + 0.2, f + 0.2, 0.36, conc, y0=0.05)
    dk.hexa(p, [(x, y, z) for z in (0.0, 0.3) for y in (-hy - 0.3, hy + 0.3) for x in (-hx - 0.3, hx + 0.3)], conc)
    # 楼板：二层左半（断边参差、一块下垂），三层只剩左后角。
    for j in range(6):
        y0, y1 = -hy + 1.5 * j, -hy + 1.5 * (j + 1)
        x_end = rng.uniform(0.4, 2.2)
        dk.hexa(p, [(x, y, z) for z in (3.22, 3.45) for y in (y0, y1) for x in (-hx + 0.1, x_end)], conc)
        dk.rebar(p, (x_end, (y0 + y1) / 2, 3.32), (1.0, rng.uniform(-0.3, 0.3), -0.3), rng.uniform(0.4, 0.8), iron, rng)
        if j >= 3:
            x_end2 = rng.uniform(-3.0, -1.2)
            dk.hexa(p, [(x, y, z) for z in (6.32, 6.55) for y in (y0, y1) for x in (-hx + 0.1, x_end2)], conc)
    dk.block(p, place((2.9, -0.4, 2.4), 0.05, 0.62, 0.0), (2.4, 2.6, 0.22), conc)
    for k in range(5):
        dk.rebar(p, (2.1, -1.4 + k * 0.5, 3.15), (0.4, 0.0, -1.0), 0.5, iron, rng)
    # 楼梯（左后）、阳台、窗框残件、雨水管。
    for i in range(10):
        z = 0.3 + i * 0.31
        dk.plank(p, (-5.0, 1.2 + i * 0.28, z + 0.15), (1.2, 0.3, 0.3), conc)
    dk.block(p, place((-5.0, 2.45, 1.75), 0.0, 0.0, math.atan2(3.1, 2.8)), (1.2, 4.2, 0.18), conc)
    dk.hexa(p, [(x, y, z) for z in (3.25, 3.45) for y in (-hy - 1.1, -hy) for x in (-5.0, -3.0)], conc)
    rail = [Vector((-5.0, -hy - 1.05, 3.45)), Vector((-4.0, -hy - 1.1, 4.1)), Vector((-3.4, -hy - 1.2, 3.7)), Vector((-3.0, -hy - 1.4, 3.1))]
    ft.sweep(p, ft.curve(rail, 3), 0.025, iron, 5)
    for x in (-4.8, -4.4, -4.0):
        ft.tube(p, (x, -hy - 1.05, 3.45), (x + 0.05, -hy - 1.08, 4.3), 0.015, iron, 4)
    for x, f in ((-5.0, 3.4), (-1.0, 0.3), (-3.0, 6.5), (1.0, 3.4)):
        z0 = f + 0.9
        for dx in (-0.58, 0.0, 0.58):
            ft.tube(p, (x + dx, -hy - 0.02, z0), (x + dx, -hy - 0.02, z0 + 1.5 - (0.5 if dx > 0 and f > 1 else 0.0)), 0.03, iron, 4)
        ft.tube(p, (x - 0.6, -hy - 0.02, z0 + 0.8), (x + 0.6, -hy - 0.02, z0 + 0.82), 0.025, iron, 4)
    ft.tube(p, (-hx - 0.12, -hy - 0.12, 0.0), (-hx - 0.12, -hy - 0.12, 9.4), 0.07, iron, 7)
    # 坍塌堆。
    for c, r, h in (((4.8, -4.0), 2.8, 1.3), ((5.6, 1.5), 2.0, 0.9), ((2.6, -1.0), 1.8, 0.8)):
        dk.mound(p, (c[0], c[1], -0.05), r, r * 0.8, h, conc, rng, rng.uniform(0, 3), 0.3, 16,
                 ((0.0, -0.25), (1.0, -0.25), (0.92, 0.12), (0.7, 0.42), (0.45, 0.72), (0.2, 0.93), (0.0, 1.0)))
        dk.rubble(p, (c[0], c[1], h * 0.35), r * 0.95, [conc, plaster], rng, 16, (0.3, 0.9))
    for _ in range(8):
        q = Vector((rng.uniform(3.0, 7.5), rng.uniform(-5.6, -2.0), rng.uniform(0.3, 1.4)))
        dk.rebar(p, q, (rng.uniform(-1, 1), rng.uniform(-1, 1), 0.7), rng.uniform(0.5, 1.2), iron, rng)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.6)
    return obj, {"sockets": sockets, "collision": "box per surviving wall (0.3 m thick) + convex hulls for the rubble mounds",
                 "notes": "front with ground-floor shop opening faces +Z; collapsed corner at front-right (+X)"}


def ruin_building_b():
    """石砌两层废宅：11×8.5 米，檐高 6.2 米、山墙尖 8.8 米；毛石墙、浅色隅石/窗台/过梁与拱门；后墙塌到 1.5–3 米，
    右山墙斜向断裂；左山墙完整并有烟囱；烧黑的残椽、倒下的脊檩、残存楼板格栅、内隔墙残段与碎石堆。"""
    asset = "ruin-building-b"
    names = dk.slots(asset, ("trim.architecture.stone-block", (0.6, 0.58, 0.54), 2.0),
                     ("trim.wood.planks", (0.32, 0.28, 0.25), 1.0),
                     ("trim.architecture.plaster", (0.72, 0.7, 0.66), 1.5))
    stone, wood, dress, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(1802)
    hx, hy, t, eave, peak = 5.5, 4.25, 0.55, 6.2, 8.8

    def gable(s, length):
        return eave + (peak - eave) * (1 - abs(s - length / 2) / (length / 2))

    front_holes = [(2.0, 1.1, 0.0, 1.9), (5.5, 1.4, 0.0, 2.6), (9.0, 1.1, 0.0, 1.9)] + [(s, 1.0, 3.9, 5.3) for s in (2.0, 5.5, 9.0)]
    back_holes = [(s, 1.0, 1.0, 2.4) for s in (2.0, 5.5, 9.0)]
    sides = (
        ((-hx, -hy), (1, 0), 2 * hx, lambda s: eave + (0.0 if s < 7.5 else -1.2 * (s - 7.5) / 3.5), front_holes),
        ((hx, -hy), (0, 1), 2 * hy, _profile([(0.0, 7.2), (2.5, 7.4), (5.0, 4.2), (8.5, 2.4)], rng, 0.3), [(4.25, 1.0, 1.2, 2.5)]),
        ((hx, hy), (-1, 0), 2 * hx, _profile([(0.0, 2.6), (3.0, 1.5), (6.0, 3.2), (11.0, 2.2)], rng, 0.35), back_holes),
        ((-hx, hy), (0, -1), 2 * hy, lambda s: gable(s, 2 * hy), [(4.25, 1.0, 1.2, 2.5), (4.25, 1.0, 4.0, 5.2), (4.25, 0.6, 6.7, 7.3)]))
    for (ox, oy), d, length, top, holes in sides:
        m = dk.basis((ox, oy, 0.0), (d[0], d[1], 0.0))
        _ruin_wall(p, m, length, t, -0.2, holes, top, stone, 0.7)
        for s, w, lo, hi in holes:
            if top(s) < hi + 0.3:
                continue
            if lo > 0.1:
                dk.slab(p, m, s - w / 2 - 0.1, s + w / 2 + 0.1, lo - 0.12, lo, lo, t + 0.1, dress, y0=0.08)
            if w > 1.2:
                for k in range(7):
                    a = math.pi * k / 6
                    c = Vector((s + math.cos(a) * w / 2 * 0.95, 0.04, hi - 0.25 + math.sin(a) * 0.4))
                    dk.block(p, m @ Matrix.Translation(c) @ Matrix.Rotation(-(a - math.pi / 2), 4, "Y"), (0.24, t + 0.08, 0.38), dress)
            else:
                dk.slab(p, m, s - w / 2 - 0.15, s + w / 2 + 0.15, hi, hi + 0.25, hi + 0.25, t + 0.06, dress, y0=0.03)
        for s, starts_at_origin in ((0.0, True), (length, False)):
            for k in range(int(min(top(min(max(s, 0.3), length - 0.3)), 6.0) / 0.5)):
                w = 0.55 if k % 2 == 0 else 0.32
                a, b = (s, s + w) if starts_at_origin else (s - w, s)
                dk.slab(p, m, a, b, k * 0.5 + 0.02, k * 0.5 + 0.48, k * 0.5 + 0.48, t + 0.06, dress, y0=0.03)
    chim = Vector((-hx + 0.1, 0.0, 0.0))
    dk.plank(p, (chim.x - 0.1, chim.y, 5.1), (0.75, 1.0, 10.2), stone)
    dk.plank(p, (chim.x, chim.y, 10.25), (0.9, 1.15, 0.14), dress)
    for y in (-0.22, 0.22):
        ft.lathe(p, [(0.0, 0.0), (0.13, 0.0), (0.11, 0.42), (0.14, 0.48), (0.0, 0.48)], dress, 10, (chim.x, y, 10.32), soft=False)
    p.soot_points.append((chim.x, 0.0, 10.6))
    # 残椽、倒下的脊檩、楼板格栅、内隔墙。
    ridge_a = Vector((-hx + 0.3, 0.0, peak - 0.25))
    ft.sweep(p, [ridge_a, Vector((1.8, 0.4, 2.6)), Vector((3.2, 0.8, 0.2))], 0.13, wood, 8)
    for x in (-4.6, -3.4, -2.3):
        for sy in (-1, 1):
            if (x, sy) == (-2.3, 1):
                continue
            a = Vector((x, sy * 0.1, gable(hy, 2 * hy) - 0.4 - (x + hx) * 0.08))
            b = Vector((x + rng.uniform(-0.1, 0.1), sy * (hy - 0.2), eave - 0.1 if sy < 0 else rng.uniform(1.8, 2.4)))
            ft.sweep(p, [a, a.lerp(b, 0.5) + Vector((0, 0, -0.08)), b], (0.1, 0.06), wood, 6)
    for i in range(7):
        y = -hy + 0.6 + i * 1.15
        x1 = -1.6 + rng.uniform(-0.5, 0.6)
        dk.plank(p, ((-hx + 0.2 + x1) / 2, y, 3.2), (x1 + hx - 0.2, 0.18, 0.24), wood, pitch=rng.uniform(-0.02, 0.06))
    for i in range(9):
        x = -hx + 0.5 + i * 0.32
        dk.plank(p, (x, -1.2 + rng.uniform(-0.2, 0.2), 3.36), (0.3, rng.uniform(1.8, 3.6), 0.04), wood, rng.uniform(-0.04, 0.04))
    mid = dk.basis((0.6, -hy + t, 0.0), (0, 1, 0))
    _ruin_wall(p, mid, 2 * hy - 2 * t, 0.35, -0.2, [(3.0, 1.0, 0.0, 2.1)], _profile([(0.0, 3.4), (4.0, 2.4), (7.4, 1.2)], rng, 0.3), stone)
    for c, r, h in (((2.5, hy + 0.9), 2.4, 1.2), ((hx + 1.0, 1.5), 2.0, 1.0), ((-1.0, 1.5), 1.6, 0.8)):
        dk.mound(p, (c[0], c[1], -0.05), r, r * 0.75, h, stone, rng, rng.uniform(0, 3), 0.2, 16)
        dk.rubble(p, (c[0], c[1], h * 0.35), r * 0.85, stone, rng, 10, (0.25, 0.6))
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.4)
    return obj, {"sockets": sockets, "collision": "box per surviving wall (0.55 m thick) + convex hulls for the rubble heaps",
                 "notes": "arched door faces +Z; intact chimney gable at -X; collapsed back wall (-Z) and broken +X gable"}
