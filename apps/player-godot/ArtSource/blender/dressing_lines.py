"""线路与管廊类装点资产：战前钢格构输电塔、临时木电杆、架空保温供热管段、拉线式无线电桅杆。

核心职责：输电塔=角钢主材四腿（腰部以下收分）+ 每面 X 形斜材与辅助材 + 三层横担六相悬垂绝缘子串 + 地线峰 + 混凝土基础墩、
          防攀刺架、脚钉、旧通信板与接线盒（一根斜材换成捆扎的旧管、一根被撞弯）；木电杆=略斜的防腐木杆、横担斜撑、针式绝缘子、
          低压副线架、补裂铁箍、钠灯挑臂、电表箱与拉线地锚；管段=两根包帆布保温层的供热管、对接法兰、钢支架与混凝土墩、
          阀门手轮、压力表与破损保温层；桅杆=三角格构红白警示段、三层拉线与地锚、信标、八木/鞭状天线、抛物面与机房小屋。
交互契约：返回 (对象, extra)。导线沿 Blender/glTF 的 X 轴架设，两侧出线段末端为 socket.cable.w<i>（-X）与 socket.cable.e<i>（+X）；
          管段沿 X 无缝拼接，长 12 米，端面为成对法兰的一半（extra.tileable）。
约束与禁忌：钠灯与信标只用 glow 槽（role signal）；横担、管顶与墩顶留出可积雪的平面；不写可读文字。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import UP, place

CORNERS = ((1, -1), (1, 1), (-1, 1), (-1, -1))
FACES = ((3, 0, Vector((0, -1, 0))), (0, 1, Vector((1, 0, 0))), (1, 2, Vector((0, 1, 0))), (2, 3, Vector((-1, 0, 0))))


def _insulator_string(p, top, length: float, disc: str, fit: str, discs: int = 8):
    top = Vector(top)
    ft.tube(p, top, top - UP * length, 0.014, fit, 5)
    ft.lathe(p, [(0.0, -0.1), (0.05, -0.1), (0.05, 0.0), (0.0, 0.0)], fit, 6, top, soft=False)
    for i in range(discs):
        z = top.z - 0.16 - i * (length - 0.3) / max(1, discs - 1)
        ft.lathe(p, [(0.0, -0.035), (0.13, -0.015), (0.12, 0.012), (0.045, 0.04), (0.0, 0.045)], disc, 9, (top.x, top.y, z), soft=False)
    clamp = top - UP * length
    dk.plank(p, clamp, (0.34, 0.08, 0.1), fit, facet=True)
    return clamp


def pylon_lattice():
    """战前钢格构输电/通信塔：约 22.8 米；方形塔身自 5.6 米收至 1.8 米腰部后直上，三层横担（双回路六相）+ 地线峰；
    每相 I 型悬垂绝缘子串与两侧下垂出线段；四个削角混凝土基础墩；塔身正面挂旧通信板，腿脚有接线盒与下引管。"""
    asset = "pylon-lattice"
    names = dk.slots(asset, ("trim.metal.painted", (0.5, 0.53, 0.55), 1.5, 1.0),
                     ("trim.architecture.concrete", (0.64, 0.63, 0.6), 2.0),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0))
    steel, stone, fit, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(4101)
    waist = 14.4
    levels = [0.5, 3.0, 5.4, 7.6, 9.6, 11.4, 13.0, 14.4, 15.6, 17.4, 18.6, 20.4, 21.4]

    def half(z):
        return 0.9 + 1.9 * max(0.0, 1.0 - z / waist) ** 1.12

    def leg(k, z):
        sx, sy = CORNERS[k]
        return Vector((sx * half(z), sy * half(z), z))

    for k, (sx, sy) in enumerate(CORNERS):
        s = sx * sy / math.sqrt(2)
        prof = dk.angle_profile(0.17, 0.016, (-1 / math.sqrt(2), s), (-1 / math.sqrt(2), -s))
        dk.member(p, [leg(k, -0.3)] + [leg(k, z) for z in levels], steel, prof, hint=(sx, sy, 0))
        foot = leg(k, 0.0)
        dk.frustum(p, foot, (1.6, 1.6), (1.05, 1.05), -0.4, 0.45, stone, rng.uniform(-0.04, 0.04))
        dk.plank(p, (foot.x, foot.y, 0.47), (0.5, 0.5, 0.04), fit)
        for bx in (-0.17, 0.17):
            for by in (-0.17, 0.17):
                ft.tube(p, (foot.x + bx, foot.y + by, 0.44), (foot.x + bx, foot.y + by, 0.58), 0.022, fit, 6)
    for f, (k0, k1, normal) in enumerate(FACES):
        for i in range(len(levels) - 1):
            z0, z1 = levels[i], levels[i + 1]
            dk.bar(p, leg(k0, z1), leg(k1, z1), steel, 0.09, 0.012, normal)
            a, b, c, d = leg(k0, z0), leg(k1, z1), leg(k1, z0), leg(k0, z1)
            if (f, i) == (3, 1):
                ft.tube(p, a + normal * 0.1, b + normal * 0.1, 0.05, fit, 8)
                for t in (0.2, 0.8):
                    q = a.lerp(b, t) + normal * 0.05
                    dk.ring(p, q, b - a, 0.075, 0.012, fit, 8, 4)
            elif (f, i) == (2, 2):
                mid = a.lerp(b, 0.5) + normal * 0.32
                dk.member(p, [a, a.lerp(b, 0.35) + normal * 0.18, mid, b], steel, [(0.006, -0.04), (0.006, 0.04), (-0.006, 0.04), (-0.006, -0.04)], normal)
            else:
                dk.bar(p, a, b, steel, 0.08, 0.012, normal)
            dk.bar(p, c, d, steel, 0.08, 0.012, normal)
            if i < 4:
                cross = (a + b + c + d) / 4
                dk.bar(p, a.lerp(d, 0.5), cross, steel, 0.06, 0.01, normal)
                dk.bar(p, c.lerp(b, 0.5), cross, steel, 0.06, 0.01, normal)
    # 横担：下 / 中 / 上三层，各两侧一相；地线峰在塔顶。
    phase = 0
    for z, reach in ((14.4, 4.5), (17.4, 5.3), (20.4, 4.5)):
        top_z = levels[levels.index(z) + 1]
        for sy in (-1, 1):
            tip = Vector((0.0, sy * reach, z))
            ks = [k for k, (cx, cy) in enumerate(CORNERS) if cy == sy]
            prof = dk.angle_profile(0.11, 0.012, (-0.7071, 0.7071), (-0.7071, -0.7071))
            for k in ks:
                dk.member(p, [leg(k, z), tip], steel, prof, hint=(0, 0, -1))
                dk.member(p, [leg(k, top_z), tip + UP * 0.12], steel, prof, hint=(CORNERS[k][0], 0, 0))
            for t in (0.25, 0.5, 0.75):
                b0, b1 = leg(ks[0], z).lerp(tip, t), leg(ks[1], z).lerp(tip, t)
                dk.bar(p, b0, b1, steel, 0.06, 0.01, UP)
                for k, bk in ((ks[0], b0), (ks[1], b1)):
                    tk = leg(k, top_z).lerp(tip, t + 0.25)
                    dk.bar(p, bk, tk, steel, 0.06, 0.01, Vector((CORNERS[k][0], 0, 0)))
            clamp = _insulator_string(p, tip - UP * 0.05, 1.55, stone, fit)
            for side, tag in ((-1, "w"), (1, "e")):
                dk.cable_stub(p, clamp, (side, 0, 0), fit, 3.0, 0.36, 0.024, f"socket.cable.{tag}{phase}")
            phase += 1
    peak = Vector((0.0, 0.0, 22.8))
    for k in range(4):
        dk.bar(p, leg(k, 21.4), peak, steel, 0.07, 0.012, Vector((CORNERS[k][0], CORNERS[k][1], 0)).normalized())
    dk.plank(p, peak + UP * 0.08, (0.3, 0.12, 0.16), fit, facet=True)
    for side, tag in ((-1, "w"), (1, "e")):
        dk.cable_stub(p, peak + UP * 0.12, (side, 0, 0), fit, 3.0, 0.32, 0.014, f"socket.cable.{tag}{phase}")
    # 防攀刺架、脚钉、警示牌。
    for k0, k1, normal in FACES:
        a, b = leg(k0, 3.4) + normal * 0.08, leg(k1, 3.4) + normal * 0.08
        dk.bar(p, a, b, fit, 0.05, 0.01, UP)
        for i in range(1, 9):
            q = a.lerp(b, i / 9)
            ft.tube(p, q, q + normal * 0.28 + UP * 0.2, 0.01, fit, 4)
    for i in range(24):
        z = 3.9 + i * 0.42
        base = leg(0, z)
        d = Vector((0, -1, 0)) if i % 2 else Vector((1, 0, 0))
        ft.tube(p, base, base + d * 0.2, 0.016, fit, 5)
    plate = leg(3, 2.6).lerp(leg(0, 2.6), 0.5) + Vector((0, -0.05, 0))
    dk.plank(p, plate, (0.34, 0.02, 0.24), fit, facet=True)
    # 旧通信板：正面挑出的板状天线 + 沿腿下行的馈线与接线盒。
    arm = Vector((0.0, -half(11.2), 11.2))
    ft.tube(p, arm, arm + Vector((0, -0.6, 0)), 0.04, fit, 6)
    ft.tube(p, arm + Vector((0, 0, 0.9)), arm + Vector((0, -0.6, 0.9)), 0.04, fit, 6)
    dk.plank(p, arm + Vector((0.0, -0.66, 0.45)), (0.4, 0.14, 1.6), steel)
    feed = [arm + Vector((0.12, -0.55, 0.0)), leg(3, 10.4) + Vector((0.1, -0.05, 0)), leg(3, 4.0) + Vector((0.12, -0.08, 0)),
            leg(3, 1.9) + Vector((0.12, -0.1, 0))]
    ft.sweep(p, ft.curve(feed, 3), 0.025, fit, 5)
    box = leg(3, 1.6) + Vector((0.3, -0.22, 0))
    dk.plank(p, box, (0.5, 0.26, 0.62), fit)
    ft.tube(p, box - UP * 0.3, Vector((box.x, box.y, -0.2)), 0.04, fit, 6)
    obj, sockets = finish(p, ground_z=0.0, rust_height=2.2)
    return obj, {"sockets": sockets, "collision": "box per leg footing (4 × 1.6 m) + optional tower box 2 m wide; arms are not walkable",
                 "notes": "double-circuit suspension tower; line runs along X; 6 phases (0-5) + earth wire (6)"}


def pylon_wood():
    """临时木电杆：约 9.5 米；略斜防腐木杆 + 横担与两道斜撑 + 三只针式绝缘子 + 低压副线架 + 朝正面挑出的钠灯；
    杆身有补裂铁箍、脚钉、电表箱与下引管、杆脚防腐包皮与卡木；一根拉线落到背后的地锚。"""
    asset = "pylon-wood"
    names = dk.slots(asset, ("trim.wood.planks", (0.42, 0.37, 0.32), 1.0),
                     ("trim.metal.painted", (0.64, 0.64, 0.6), 1.0, 1.0),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0),
                     ("trim.metal.painted", (1.0, 0.72, 0.4), 1.0, 1.0, {"role": "signal"}))
    wood, paint, fit, glow = names
    p = dk.piece(asset, names)
    rng = random.Random(4202)

    def at(z):
        return Vector((0.016 * z, 0.009 * z, z))

    ft.sweep(p, [at(-1.0), at(3.0) + Vector((0.02, 0, 0)), at(6.5), at(9.5)], [0.17, 0.155, 0.14, 0.125], wood, 11)
    dk.plank(p, at(9.53), (0.3, 0.3, 0.04), fit, pitch=0.12)
    for z in (3.3, 3.52, 3.74):
        dk.ring(p, at(z), (0.016, 0.009, 1), 0.162, 0.01, fit, 12, 4)
    ft.lathe(p, [(0.0, -0.3), (0.19, -0.3), (0.19, 0.55), (0.0, 0.55)], fit, 12, at(0.0), soft=False)
    for yaw in (0.3, 0.3 + math.pi / 2):
        dk.plank(p, (0.0, 0.0, 0.03), (1.5, 0.16, 0.16), wood, yaw)
    # 横担与针式绝缘子（导线沿 X，横担沿 Y）。
    arm = at(8.6) + Vector((-0.2, 0.0, 0.0))
    dk.plank(p, arm, (0.11, 2.7, 0.11), wood, roll=rng.uniform(-0.02, 0.02))
    ft.tube(p, arm + Vector((-0.08, 0, 0)), arm + Vector((0.4, 0, 0)), 0.02, fit, 6)
    for sy in (-1, 1):
        dk.bar(p, at(7.85) + Vector((-0.17, 0, 0)), arm + Vector((0, sy * 0.8, -0.05)), fit, 0.05, 0.008, (-1, 0, 0))
    lines = 0
    for y in (-1.15, 0.45, 1.15):
        base = arm + Vector((0, y, 0.055))
        ft.tube(p, base, base + UP * 0.12, 0.018, fit, 6)
        ft.lathe(p, [(0.0, 0.0), (0.05, 0.0), (0.11, 0.03), (0.07, 0.06), (0.095, 0.1), (0.05, 0.13), (0.05, 0.17), (0.0, 0.19)],
                 paint, 10, base + UP * 0.08)
        top = base + UP * 0.24
        for side, tag in ((-1, "w"), (1, "e")):
            dk.cable_stub(p, top, (side, 0, 0), fit, 2.6, 0.3, 0.012, f"socket.cable.{tag}{lines}")
        lines += 1
    rack = at(6.3) + Vector((-0.19, 0, 0))
    dk.plank(p, rack, (0.04, 0.08, 0.9), fit)
    for z in (0.28, -0.22):
        spool = rack + Vector((-0.12, 0, z))
        ft.tube(p, rack + Vector((0, 0, z)), spool, 0.012, fit, 4)
        ft.lathe(p, [(0.0, -0.05), (0.06, -0.05), (0.045, 0.0), (0.06, 0.05), (0.0, 0.05)], paint, 8, spool)
        for side, tag in ((-1, "w"), (1, "e")):
            dk.cable_stub(p, spool + Vector((0, 0, 0.0)), (side, 0, 0), fit, 2.4, 0.28, 0.01, f"socket.cable.{tag}{lines}")
        lines += 1
    # 钠灯挑臂（朝正面 -Y）。
    root = at(7.1) + Vector((0, -0.13, 0))
    bend = [root, root + Vector((0, -0.55, 0.3)), root + Vector((0, -1.15, 0.42)), root + Vector((0, -1.5, 0.4))]
    ft.sweep(p, ft.curve(bend, 3), 0.032, fit, 7)
    ft.tube(p, at(6.6) + Vector((0, -0.12, 0)), root + Vector((0, -0.8, 0.36)), 0.018, fit, 5)
    dk.lamp_head(p, root + Vector((0, -1.56, 0.36)), paint, glow, 0.85)
    ft.rope(p, root + Vector((0.03, -1.4, 0.44)), at(6.0) + Vector((0.12, -0.08, 0)), fit, 0.008, 0.18, 6, 4)
    # 电表箱、下引管、脚钉、拉线。
    box = at(2.1) + Vector((0, -0.25, 0))
    dk.plank(p, box, (0.38, 0.2, 0.52), paint)
    dk.plank(p, box + Vector((0, -0.11, 0.0)), (0.34, 0.03, 0.46), paint, facet=True)
    ft.tube(p, box + Vector((0.1, 0.0, 0.26)), at(6.1) + Vector((0.1, -0.16, 0)), 0.022, fit, 6)
    ft.tube(p, box - UP * 0.26, Vector((box.x, box.y, -0.2)), 0.022, fit, 6)
    for i in range(12):
        z = 2.7 + i * 0.42
        d = Vector((1, 0, 0)) if i % 2 else Vector((0, 1, 0))
        ft.tube(p, at(z), at(z) + d * 0.3, 0.014, fit, 5)
    guy_top = at(8.1)
    anchor = Vector((0.1, 4.3, 0.05))
    ft.rope(p, guy_top, anchor, fit, 0.012, 0.1, 8, 4)
    mid = guy_top.lerp(anchor, 0.42)
    ft.lathe(p, [(0.0, -0.08), (0.05, -0.06), (0.05, 0.06), (0.0, 0.08)], paint, 8, matrix=dk.axis(mid, anchor - guy_top))
    guard = anchor.lerp(guy_top, 0.25)
    ft.tube(p, anchor + (guy_top - anchor).normalized() * 0.15, guard, 0.03, paint, 7)
    ft.tube(p, anchor, anchor + (guy_top - anchor).normalized() * 0.25 - UP * 0.6, 0.02, fit, 5)
    dk.plank(p, (anchor.x, anchor.y + 0.25, -0.35), (0.5, 0.06, 0.4), fit, pitch=0.0, roll=0.7)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.6)
    return obj, {"sockets": sockets, "collision": "capsule r=0.3 along the pole; guy wire not collidable",
                 "notes": "crossarm across Y; 3 primary (0-2) + 2 low-voltage (3-4) conductors along X; sodium lamp faces +Z"}


def _jacket(x0: float, x1: float, r: float, core: float):
    """保温层轮廓：两端收口到管径，每个整数米处一道接缝凹槽（外箍钢带），两缝之间略鼓。"""
    seams = list(range(math.ceil(x0 + 0.3), math.floor(x1 - 0.3) + 1))
    radius = {x0: core + 0.01, x0 + 0.08: r, x1 - 0.08: r, x1: core + 0.01}
    for s in seams:
        radius.update({s - 0.04: r, s: r * 0.97, s + 0.04: r})
    for s in range(math.floor(x0), math.ceil(x1)):
        if x0 + 0.2 < s + 0.5 < x1 - 0.2:
            radius[s + 0.5] = r * 1.015
    xs = sorted(radius)
    return xs, [radius[x] for x in xs], seams


def pipe_run():
    """架空保温供热管段：长 12 米沿 X 无缝拼接；两根钢管外包帆布保温层（每米一道接缝与钢带），端部为成对法兰的一半；
    两座钢支架立在混凝土墩上（鞍座与 U 形抱箍、斜撑）；前管中段一组闸阀与手轮，后管保温层破口露出锈管、残布下垂。"""
    asset = "pipe-run"
    names = dk.slots(asset, ("trim.fabric.canvas", (0.64, 0.62, 0.57), 1.0),
                     ("trim.metal.rust", (0.55, 0.43, 0.34), 1.0, 1.0),
                     ("trim.architecture.concrete", (0.6, 0.6, 0.58), 1.5))
    jacket, steel, stone, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(4303)
    half, z = 6.0, 1.38
    pipes = ((-0.5, 0.3, 0.15, [(-5.62, 0.12), (1.08, 5.62)]), (0.5, 0.26, 0.13, [(-5.62, 1.55), (3.25, 5.62)]))
    xaxis = Vector((1, 0, 0))
    for y, r, core, spans in pipes:
        ft.tube(p, (-half, y, z), (half, y, z), core, steel, 12)
        for end in (-1, 1):
            x = end * (half - 0.03)
            ft.lathe(p, [(0.0, -0.03), (core * 1.8, -0.03), (core * 1.8, 0.03), (0.0, 0.03)], steel, 16,
                     matrix=dk.axis((x, y, z), xaxis), soft=False)
            for k in range(8):
                a = 2 * math.pi * (k + 0.5) / 8
                q = Vector((x, y + math.cos(a) * core * 1.5, z + math.sin(a) * core * 1.5))
                ft.tube(p, q - xaxis * 0.05 * end, q + xaxis * 0.025 * end, 0.016, steel, 5)
        for x0, x1 in spans:
            xs, radii, seams = _jacket(x0, x1, r, core)
            ft.sweep(p, [Vector((x, y, z)) for x in xs], radii, jacket, 12)
            for s in seams:
                dk.ring(p, (s, y, z), xaxis, r * 0.985, 0.014, steel, 12, 4)
    for x0 in (1.55, 3.25):
        top = Vector((x0, 0.5, z + 0.26))
        for k in range(2):
            ft.strip(p, top + Vector((rng.uniform(-0.15, 0.15), 0.1 * k, 0.0)), rng.uniform(0.35, 0.6), 0.16, jacket, rng, (0.2, 1.0))
    # 前管闸阀。
    vx, vy = 0.6, -0.5
    for fx in (0.2, 1.0):
        ft.lathe(p, [(0.0, -0.035), (0.27, -0.035), (0.27, 0.035), (0.0, 0.035)], steel, 16, matrix=dk.axis((fx, vy, z), xaxis), soft=False)
    ft.lathe(p, [(0.0, -0.38), (0.17, -0.34), (0.25, -0.12), (0.25, 0.12), (0.17, 0.34), (0.0, 0.38)], steel, 14,
             matrix=dk.axis((vx, vy, z), xaxis))
    ft.tube(p, (vx, vy, z + 0.15), (vx, vy, z + 0.48), 0.09, steel, 10)
    for dx in (-0.09, 0.09):
        dk.bar(p, (vx + dx, vy, z + 0.46), (vx + dx, vy, z + 0.82), steel, 0.05, 0.02, (1, 0, 0))
    ft.tube(p, (vx, vy, z + 0.46), (vx, vy, z + 1.0), 0.018, steel, 5)
    dk.handwheel(p, (vx, vy, z + 0.88), UP, 0.27, steel, 5)
    dk.plank(p, (vx + 0.2, vy - 0.12, z + 0.62), (0.12, 0.01, 0.08), steel, facet=True)
    # 后管压力表与前管放水阀。
    g = Vector((-4.2, 0.5, z + 0.26))
    ft.tube(p, g, g + UP * 0.22, 0.02, steel, 6)
    ft.lathe(p, [(0.0, -0.03), (0.09, -0.03), (0.09, 0.03), (0.0, 0.03)], steel, 12, matrix=dk.axis(g + UP * 0.3, (0, -1, 0)), soft=False)
    d = Vector((-1.8, -0.5, z - 0.3))
    ft.tube(p, d, d - UP * 0.25, 0.03, steel, 6)
    dk.handwheel(p, d - UP * 0.14 + Vector((0, -0.06, 0)), (0, -1, 0), 0.07, steel, 3)
    # 支架：混凝土墩 + 钢柱 + 横梁 + 鞍座与抱箍 + 斜撑。
    for tx in (-3.0, 3.0):
        for py in (-0.82, 0.82):
            dk.frustum(p, (tx, py), (0.75, 0.75), (0.5, 0.5), -0.35, 0.22, stone, rng.uniform(-0.05, 0.05))
            dk.plank(p, (tx, py, 0.24), (0.32, 0.32, 0.03), steel)
            dk.plank(p, (tx, py, 0.62), (0.16, 0.16, 0.76), steel)
            dk.bar(p, (tx, py, 0.36), (tx, py * 0.35, 0.92), steel, 0.06, 0.012, (1, 0, 0))
        dk.plank(p, (tx, 0.0, 1.0), (0.2, 2.1, 0.18), steel)
        for y, r, core, _ in pipes:
            dk.plank(p, (tx, y, z - r - 0.03), (0.3, 0.36, 0.08), steel)
            strap = [Vector((tx, y + math.cos(a) * (r + 0.02), z + math.sin(a) * (r + 0.02))) for a in
                     (math.pi * i / 10 for i in range(11))]
            ft.sweep(p, strap, (0.04, 0.008), steel, 4, normal_hint=xaxis)
            for side in (-1, 1):
                ft.tube(p, (tx, y + side * (r + 0.02), z), (tx, y + side * (r + 0.02), 1.06), 0.014, steel, 5)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.2)
    return obj, {"sockets": sockets, "collision": "box 12 × 2 × 1.7 m (pipes and trestles)",
                 "tileable": {"axis": "X", "lengthMeters": 12.0, "note": "flange halves at x=±6 mate into a bolted joint"},
                 "notes": "two insulated heating pipes along X; valve on the front pipe faces +Z"}


def signal_mast():
    """拉线式无线电桅杆：约 30 米三角格构，每 6 米红白相间航空警示漆；三层拉线落到三个混凝土地锚（转向螺扣）；
    顶部信标与避雷针、15 米两盏中层信标；八木与鞭状天线、抛物面、沿腿下行的馈线与桥架，底部为机房小屋。"""
    asset = "signal-mast"
    names = dk.slots(asset, ("trim.metal.painted", (0.74, 0.74, 0.71), 1.5, 1.0),
                     ("trim.metal.painted", (0.62, 0.27, 0.21), 1.5, 1.0),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0),
                     ("trim.metal.painted", (1.0, 0.45, 0.35), 1.0, 1.0, {"role": "signal"}))
    white, red, fit, glow = names
    p = dk.piece(asset, names)
    rng = random.Random(4404)
    radius, top = 0.42, 30.0
    angles = [math.radians(a) for a in (90, 210, 330)]

    def leg(k, z):
        return Vector((math.cos(angles[k]) * radius, math.sin(angles[k]) * radius, z))

    def band(z):
        return red if int(min(z, top - 0.01) // 6) % 2 == 0 else white

    for s in range(5):
        for k in range(3):
            ft.tube(p, leg(k, s * 6.0), leg(k, s * 6.0 + 6.0), 0.045, red if s % 2 == 0 else white, 8)
    step = 0.75
    for i in range(int(top / step)):
        z0, z1 = i * step, (i + 1) * step
        for k in range(3):
            k2 = (k + 1) % 3
            a, b = (leg(k, z0), leg(k2, z1)) if i % 2 == 0 else (leg(k2, z0), leg(k, z1))
            ft.tube(p, a, b, 0.016, band(z0 + 0.3), 4)
            if i % 2 == 0:
                ft.tube(p, leg(k, z1), leg(k2, z1), 0.016, band(z1), 4)
    dk.frustum(p, (0.0, 0.0), (1.8, 1.8), (1.2, 1.2), -0.4, 0.35, white, 0.2)
    ft.lathe(p, [(0.0, 0.35), (0.25, 0.35), (0.12, 0.5), (0.0, 0.5)], fit, 10, soft=False)
    # 拉线与地锚。
    reach = 13.0
    for k in range(3):
        a = angles[k]
        anchor = Vector((math.cos(a) * reach, math.sin(a) * reach, 0.0))
        dk.frustum(p, anchor, (1.4, 1.0), (1.0, 0.7), -0.5, 0.3, white, a)
        plate = anchor + Vector((0, 0, 0.55)) - Vector((math.cos(a), math.sin(a), 0)) * 0.3
        ft.tube(p, anchor + Vector((0, 0, 0.25)), plate, 0.04, fit, 6)
        dk.plank(p, plate, (0.34, 0.06, 0.3), fit, a + math.pi / 2)
        for z in (9.6, 19.2, 28.6):
            hook = leg(k, z) + Vector((math.cos(a), math.sin(a), 0)) * 0.05
            ft.rope(p, hook, plate + Vector((0, 0, 0.1)), fit, 0.013, 0.05 * z / 10, 10, 4)
            low = plate.lerp(hook, 0.06)
            ft.lathe(p, [(0.0, -0.22), (0.03, -0.2), (0.03, 0.2), (0.0, 0.22)], fit, 6, matrix=dk.axis(low, hook - plate))
    # 顶部：平台、避雷针、信标、鞭状天线；中层信标。
    ft.lathe(p, [(0.0, top), (0.75, top), (0.75, top + 0.1), (0.0, top + 0.1)], red, 3, soft=False, matrix=place((0, 0, 0), math.pi / 2))
    ft.tube(p, (0.0, 0.0, top), (0.0, 0.0, top + 2.6), 0.03, fit, 6, radius_end=0.01)
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.16, 0.12), (0.0, 0.12)], red, 10, (0.0, 0.0, top + 0.1), soft=False)
    ft.lathe(p, [(0.0, 0.0), (0.12, 0.0), (0.1, 0.16), (0.0, 0.22)], glow, 10, (0.0, 0.0, top + 0.22))
    for k in (1, 2):
        base = leg(k, top + 0.1)
        ft.tube(p, base, base + Vector((0, 0, 3.0 + k * 0.4)), 0.022, fit, 5, radius_end=0.008)
    for k in (0, 2):
        q = leg(k, 15.0) + Vector((math.cos(angles[k]), math.sin(angles[k]), 0)) * 0.18
        ft.lathe(p, [(0.0, 0.0), (0.11, 0.0), (0.11, 0.09), (0.0, 0.09)], red, 8, q, soft=False)
        ft.lathe(p, [(0.0, 0.0), (0.08, 0.0), (0.07, 0.11), (0.0, 0.15)], glow, 8, q + UP * 0.09)
    # 八木天线（朝正面与 +X）、抛物面。
    for z, direction in ((24.0, Vector((0, -1, 0))), (22.5, Vector((1, 0.15, 0)).normalized())):
        root = Vector((0, 0, z)) + direction * radius
        side = direction.cross(UP)
        ft.tube(p, root, root + direction * 0.5, 0.03, fit, 6)
        boom0, boom1 = root + direction * 0.5 - side * 0.0, root + direction * 2.4
        ft.tube(p, boom0, boom1, 0.022, white, 6)
        for e in range(7):
            q = boom0.lerp(boom1, e / 6)
            half_len = 0.62 - e * 0.05
            ft.tube(p, q - side * half_len, q + side * half_len, 0.008, white, 4)
    dish_at = leg(1, 12.0) + Vector((-0.55, -0.3, 0))
    m = dk.axis(dish_at, (-0.55, -1.0, 0.05))
    prof = [(0.0, 0.0), (0.25, 0.03), (0.5, 0.11), (0.68, 0.22), (0.66, 0.24), (0.48, 0.13), (0.24, 0.05), (0.0, 0.03)]
    ft.lathe(p, prof, white, 16, matrix=m)
    ft.tube(p, m @ Vector((0, 0, 0.04)), m @ Vector((0, 0, 0.5)), 0.018, fit, 5)
    ft.tube(p, dish_at, leg(1, 12.0), 0.035, fit, 6)
    # 馈线、桥架、机房小屋。
    for i, dx in enumerate((-0.06, 0.0, 0.06)):
        path = [leg(0, 24.0) + Vector((dx, -0.08, 0)), leg(0, 3.2) + Vector((dx, -0.08, 0)), leg(0, 2.5) + Vector((dx, -0.6, -0.1)),
                Vector((2.3 + dx, -2.6, 2.25))]
        ft.sweep(p, ft.curve(path, 3), 0.02, fit, 5)
    hut = Vector((3.4, -3.2, 0.0))
    dk.frustum(p, hut, (2.9, 2.4), (2.9, 2.4), -0.3, 0.15, white)
    dk.plank(p, hut + Vector((0, 0, 1.25)), (2.5, 2.0, 2.2), white)
    dk.plank(p, hut + Vector((0, 0, 2.43)), (2.8, 2.3, 0.16), red, pitch=0.04)
    dk.plank(p, hut + Vector((0.4, -1.02, 1.05)), (0.9, 0.06, 1.95), red)
    dk.plank(p, hut + Vector((-0.75, -1.02, 1.7)), (0.6, 0.08, 0.4), fit)
    for i in range(4):
        dk.plank(p, hut + Vector((-0.75, -1.07, 1.56 + i * 0.09)), (0.56, 0.03, 0.03), fit, facet=True)
    tray = [Vector((1.0, -1.4, 2.25)), Vector((2.15, -2.4, 2.25))]
    dk.plank(p, (tray[0] + tray[1]) / 2, ((tray[1] - tray[0]).length, 0.3, 0.05), fit, math.atan2(-1.0, 1.15))
    ft.tube(p, (1.6, -1.9, 0.0), (1.6, -1.9, 2.2), 0.04, fit, 6)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.8)
    return obj, {"sockets": sockets,
                 "collision": "mast cylinder r=0.6 + 3 anchor boxes + hut box; guy wires are not collidable",
                 "notes": "guy anchors at 13 m radius (one behind, two in front); beacons blink via role=signal"}
