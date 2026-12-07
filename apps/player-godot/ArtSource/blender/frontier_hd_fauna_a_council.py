"""巡裔议事场（fauna-council-ring）重建：三氏族共用的围合议事地。

核心职责：半径约 12 米的十八块立石圈（2–3.5 米、各自倾斜，入口两侧门石最高并刻路线纹，长老背后两块也刻纹）；
          西半圈立石之间以低矮干砌挡风堤相连（迎西风）；东、南两处入口各立两根骨杆，杆顶角冠，杆间与杆顶拉经幡绳；
          西北侧三处长老毛皮石座各配氏族标记（灰角颅骨杆 / 长尾编辫绳 / 断风羽状条），其上兽皮遮篷（低边朝西）；
          中央石圈火塘（余烬为 hearth 槽）与发言石；其余五处坐石/坐木围火；两条入口踏石小径。
交互契约：council_ring() 返回 kit_hd.finish_hd 的 (对象 bld.fauna-council-ring, 附件)；槽 stone / hide / bone / hearth；
          挂点 socket.fire.0（火心地面）、socket.seat.0..7（0–2 为长老座）、socket.door.0（东入口）、socket.door.1（南入口）。
约束与禁忌：占地 ≤ 28×28 米、埋深 ≤ 0.6 米；随机数固定种子；无锯材、无钉、无金属；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_fauna_a_council_parts as cp
import frontier_hd_fauna_a_props as pr
import frontier_hd_fauna_a_rock as rk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

KEY = "fauna-council-ring"
STONE = (0.52, 0.5, 0.47)
HIDE = (0.55, 0.42, 0.3)
BONE = (0.74, 0.69, 0.59)
EMBER = (0.34, 0.24, 0.17)
RADIUS = 12.0
ENTRANCES = (0.0, -math.pi / 2)
FALLEN = 3  # 70° 处的立石已倒伏半埋


def _polar(a: float, r: float, z: float = 0.0) -> Vector:
    return Vector((math.cos(a) * r, math.sin(a) * r, z))


def council_ring():
    stone, hide, bone, glow = hd.materials(
        KEY, ("stone", "env.grayharbor.rock", STONE, 2.5), ("hide", "trim.fabric.leather", HIDE, 1.2),
        ("bone", "trim.nature.bark", BONE, 1.0), ("hearth", "env.grayharbor.rock", EMBER, 2.0, None, {"role": "hearth"}))
    p = hd.new_piece(f"bld.{KEY}", [stone, hide, bone, glow])
    rng = random.Random(9303)
    tops = _ring(p, stone, bone, rng)
    _bank(p, stone, bone, rng)
    # 东半圈没有挡风堤：相邻立石顶之间拉经幡绳，围出边界。
    for i, j in ((1, 2), (15, 16)):
        if i in tops and j in tops:
            pr.flag_line(p, tops[i] + UP * 0.02, tops[j] + UP * 0.02, hide, hide, rng, 0.42, (0.3, 0.6), 0.5)
    for i, e in enumerate(ENTRANCES):
        _entrance(p, stone, hide, bone, rng, e, tops)
        p.socket(f"socket.door.{i}", tuple(_polar(e, RADIUS + 0.2)))
    _elders(p, stone, hide, bone, rng)
    _hearth(p, stone, hide, bone, glow, rng)
    return hd.finish_hd(p, ground_z=0.0, rust_height=1.0)


def _ring(p, stone, bone_slot, rng: random.Random):
    """十八块立石：入口门石高 3.2–3.5 米并刻纹、内侧小石堆上搁一副鹿角；长老背后两块刻纹；其余高瘦柱、宽矮板、
    中等板三类混杂、各自倾斜，西南一块已倒伏半埋。返回各立石顶点（世界坐标）。"""
    tops = {}
    for i in range(18):
        a = math.radians(10 + 20 * i)
        portal = any(abs(math.atan2(math.sin(a - e), math.cos(a - e))) < 0.2 for e in ENTRANCES)
        elder = abs(a - math.radians(130)) < 0.01 or abs(a - math.radians(150)) < 0.01
        kind = rng.random()
        if portal:
            h, w = rng.uniform(3.25, 3.5), rng.uniform(1.2, 1.45)
        elif kind < 0.35:
            h, w = rng.uniform(2.6, 3.1), rng.uniform(0.75, 0.95)
        elif kind < 0.7:
            h, w = rng.uniform(1.9, 2.4), rng.uniform(1.35, 1.7)
        else:
            h, w = rng.uniform(2.2, 2.8), rng.uniform(1.0, 1.3)
        t = rng.uniform(0.45, 0.7)
        lean = (rng.uniform(-0.03, 0.04), rng.uniform(-0.03, 0.03)) if portal else (rng.uniform(-0.12, 0.08), rng.uniform(-0.11, 0.11))
        r = RADIUS + rng.uniform(-0.25, 0.25)
        base = _polar(a, r)
        if i == FALLEN:
            lean, base = (-1.38, 0.08), base + Vector((0.0, 0.0, 0.12))
        m = cp.standing_stone(p, stone, rng, base, a - math.pi / 2, w, t, h, lean, carve=portal or elder)
        tops[i] = m @ Vector((0.0, 0.0, h * 0.97))
        if i == FALLEN:
            del tops[i]
        if portal:
            inner = _polar(a, r - 0.95)
            rk.cairn(p, stone, rng, (inner.x, inner.y), 0.45, 0.55, 9)
            pr.antler(p, inner + Vector((0.0, 0.0, 0.5)), (0.0, 0.0, 0.2), (math.cos(a + 1.2), math.sin(a + 1.2), 0.0), 0.7, 0.04,
                      bone_slot, rng, 3)
        for k in range(rng.randint(2, 4)):
            q = _polar(a + rng.uniform(-0.06, 0.06), r + rng.choice((-1, 1)) * rng.uniform(0.45, 0.8))
            s = rng.uniform(0.16, 0.3)
            ft.stone(p, (q.x, q.y, s * 0.2), (s * 1.3, s, s * 0.6), stone, rng, yaw=rng.uniform(0, 3), chamfer=0.6, jitter=0.1)
    return tops


def _bank(p, stone, bone, rng: random.Random):
    """西半圈挡风堤：立石之间的低矮干砌墙（立石嵌在堤中），两端渐低收头；堤顶隔段摆一具角颅骨。"""
    for a0, a1 in ((95, 172), (188, 265)):
        pts = [(math.cos(math.radians(d)) * RADIUS, math.sin(math.radians(d)) * RADIUS) for d in range(a0, a1 + 1, 4)]
        rk.drystone(p, stone, rng, pts, 0.95, 1.05, 0.65, course=0.32, length=(0.6, 1.0), z0=-0.2, end_taper=1.2, cheap=True)
    for deg in (120, 160, 200, 240):
        a = math.radians(deg)
        q = _polar(a, RADIUS, 1.02)
        pr.horn_skull(p, q, (-math.cos(a), -math.sin(a), -0.1), bone, rng, 1.0)


def _entrance(p, stone, hide, bone, rng: random.Random, e: float, tops):
    """入口：两根骨杆（杆顶鹿角冠、皮带缠绑）立在门石内侧，杆顶之间与杆顶到门石顶拉经幡绳；入口到火塘的踏石小径。"""
    poles = []
    for s in (-1, 1):
        base = _polar(e + s * 0.12, RADIUS - 0.75)
        top = base + Vector((0.0, 0.0, 4.7 + rng.uniform(-0.15, 0.15)))
        pr.pole(p, base - UP * 0.35, top, 0.13, 0.075, bone, rng, 0.012, 7)
        for z in (1.2, 2.4, 3.5):
            ft.lashing(p, base + UP * z, (0, 0, 1), 0.09 - 0.008 * z, hide, 3, 0.035)
        out = Vector((math.cos(e), math.sin(e), 0.0))
        for side in (-1, 1):
            side_v = Vector((-out.y, out.x, 0.0)) * side
            pr.antler(p, top - UP * 0.12, -out * 0.4, side_v, 0.8, 0.045, bone, rng, 3)
        pr.strips(p, top - UP * 0.3, 3, hide, rng, (0.8, 1.4), (0.08, 0.13))
        pr.hide_bag(p, top - UP * 0.9 + out * 0.1, hide, hide, rng, 0.8, 0.15)
        poles.append(top - UP * 0.25)
    pr.flag_line(p, poles[0], poles[1], hide, hide, rng, 0.4, (0.35, 0.65), 0.45)
    for q in poles:
        near = min(tops.values(), key=lambda v: (v - q).length)
        pr.flag_line(p, q, near + UP * 0.02, hide, hide, rng, 0.45, (0.3, 0.55), 0.35)
    for k in range(7):
        r = RADIUS - 2.2 - k * 1.25
        q = _polar(e + rng.uniform(-0.03, 0.03), r)
        ft.stone(p, (q.x, q.y, 0.02), (rng.uniform(0.55, 0.75), rng.uniform(0.45, 0.6), 0.13), stone, rng, yaw=rng.uniform(0, 3),
                 chamfer=0.55, jitter=0.08)


def _elders(p, stone, hide, bone, rng: random.Random):
    """西北侧三处长老座（各配氏族标记）与其上兽皮遮篷；遮篷后低（西风侧）前高（朝火）。"""
    marks = (cp.grey_horn, cp.long_tail, cp.broken_wind)
    for i, deg in enumerate((112, 135, 158)):
        a = math.radians(deg)
        c = _polar(a, 5.2)
        z = cp.elder_seat(p, stone, hide, rng, (c.x, c.y), a + math.pi)
        p.socket(f"socket.seat.{i}", (c.x, c.y, z))
        marks[i](p, bone, hide, rng, _polar(a, 7.4), -Vector((math.cos(a), math.sin(a), 0.0)), 3.5)
    corners = []
    for deg, r, h in ((101, 6.6, 2.15), (169, 6.6, 2.15), (171, 4.1, 2.9), (99, 4.1, 2.9)):
        a = math.radians(deg)
        base = _polar(a, r)
        top = base + Vector((0.0, 0.0, h))
        pr.pole(p, base - UP * 0.3, top + UP * 0.15, 0.065, 0.05, bone, rng, 0.015)
        ft.lashing(p, top, (0, 0, 1), 0.07, hide, 2, 0.035)
        corners.append(top + UP * 0.05)
        if r > 5:
            out = Vector((math.cos(a), math.sin(a), 0.0))
            peg = base + out * 1.6
            ft.rope(p, top, peg + UP * 0.05, hide, 0.014, 0.05, 6, 4)
            ft.stone(p, (peg.x, peg.y, 0.1), (0.4, 0.32, 0.25), stone, rng, yaw=a, chamfer=0.55)
    a, b, c, d = corners
    mid_ab, mid_dc = a.lerp(b, 0.52), d.lerp(c, 0.48)
    pr.hide_sheet(p, (a, mid_ab + (b - a) * 0.04, mid_dc + (c - d) * 0.04, d), hide, rng, 5, 5, 0.2, (0.0, 0.0, -1.0), 0.16, 0.03)
    pr.hide_sheet(p, (mid_ab - (b - a) * 0.04 + UP * 0.05, b + UP * 0.03, c + UP * 0.03, mid_dc - (c - d) * 0.04 + UP * 0.05), hide,
                  rng, 5, 5, 0.2, (0.0, 0.0, -1.0), 0.16, 0.03)
    for q0, q1 in ((a, d), (b, c)):
        pr.strips(p, q0.lerp(q1, 0.5) - UP * 0.1, 2, hide, rng, (0.5, 0.8))
    for q0, q1 in ((a, b), (d, c)):
        pr.pole(p, q0 + UP * 0.05, q1 + UP * 0.05, 0.04, 0.035, bone, rng, 0.005)


def _hearth(p, stone, hide, bone, glow, rng: random.Random):
    """中央火塘、发言石与其余五处坐位。"""
    pr.fire_pit(p, (0.0, 0.0), stone, glow, bone, rng, 1.05, 14)
    p.socket("socket.fire.0", (0.0, 0.0, 0.0))
    # 火塘外一圈被踩实的铺地石（不连续）。
    for k in range(26):
        a = 2 * math.pi * k / 26 + rng.uniform(-0.05, 0.05)
        if rng.random() < 0.25 or abs(math.atan2(math.sin(a + 0.7), math.cos(a + 0.7))) < 0.42:
            continue
        r = rng.uniform(1.85, 2.6)
        q = _polar(a, r)
        ft.stone(p, (q.x, q.y, 0.0), (rng.uniform(0.5, 0.7), rng.uniform(0.4, 0.55), 0.12), stone, rng, yaw=a + rng.uniform(-0.3, 0.3),
                 chamfer=0.5, jitter=0.08)
    sa = math.radians(-40)
    c = _polar(sa, 2.5)
    rk.rock_block(p, (c.x, c.y, 0.2), (1.25, 1.0, 0.62), stone, rng, yaw=sa, rounding=(0.3, 0.55), top_round=0.9)
    step = _polar(sa, 3.25)
    rk.rock_block(p, (step.x, step.y, 0.08), (0.7, 0.55, 0.3), stone, rng, yaw=sa + 0.3, rounding=(0.35, 0.6))
    pr.route_disc(p, c + Vector((0.0, 0.0, 0.53)), (0.0, 0.0, 1.0), 0.28, bone, hide, rng)
    seats = ((200, "log"), (228, "stone"), (318, "stone"), (40, "log"), (72, "stone"))
    for i, (deg, kind) in enumerate(seats, start=3):
        a = math.radians(deg)
        c = _polar(a, 4.6)
        if kind == "stone":
            rk.rock_block(p, (c.x, c.y, 0.15), (0.75, 0.58, 0.46), stone, rng, yaw=a, rounding=(0.4, 0.7))
            pr.hide_rug(p, (c.x, c.y), (0.66, 0.52), a + math.pi / 2, hide, rng, 0.39)
            p.socket(f"socket.seat.{i}", (c.x, c.y, 0.41))
        else:
            t = Vector((-math.sin(a), math.cos(a), 0.0))
            q = Vector((c.x, c.y, 0.21))
            pr.pole(p, q - t * 1.1, q + t * 1.1, 0.21, 0.19, bone, rng, 0.01, 7)
            for s in (-0.7, 0.7):
                b = q + t * s
                ft.stone(p, (b.x, b.y, 0.04), (0.3, 0.35, 0.16), stone, rng, yaw=a, chamfer=0.55)
            p.socket(f"socket.seat.{i}", (c.x, c.y, 0.42))
