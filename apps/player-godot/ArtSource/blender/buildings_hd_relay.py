"""中继炉（HD 地标）：灰港正中的热源、电源与通信塔——战前中继网络的炉体，被六百年后的守炉人一代代修着用。

核心职责：整体拼装：八角台基与四向台阶 → 石砌炉座（南面发热炉口、检修门、斜面仪表与通风格、阶梯扶壁）→ 石挑台与铜栏
          → 铆接铜炉身（箍带、铆钉、竖缝、补丁板）+ 四组散热片（发热光）+ 四根上升管 → 炉顶上平台（栏杆、四面读数表盘、
          吊杆葫芦）→ 铜穹顶与四个排汽口 → 三腿天线桅与两道天线环 → 四束输热干管；挂点与舞台布局约定一致。
交互契约：材质槽 4 个：wall（石）、trim（铜，铜绿）、radiator（散热片，按全城供热发热光）、antenna（天线本体，按信号闪烁）；
          挂点 socket.steam.0–3（蒸汽口，半径 3.6 米、高 30.4 米）、socket.antenna.ring（33 米）、socket.antenna.top（49 米）、
          socket.furnace-door（南炉口外）、socket.radiator（炉身中段）、socket.door（南台阶前）。
约束与禁忌：读数（稳定度、功率）只由引擎按投影驱动蒸汽与发光，几何不固化状态；无可读文字；随机数固定种子；
          地标预算 120,000 三角面。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_relay_parts import _gauge, antenna, drum, heat_main, plinth
from frontier_kit import Piece

BODY_R = 5.4
DECK_R = 8.6
CROWN_Z = 23.5
STEAM_R, STEAM_TOP = 3.6, 30.4


def relay_furnace():
    rng = random.Random(2964)
    wall, trim, rad, ant = hd.materials(
        "relay-furnace",
        ("wall", "trim.architecture.stone-block", (0.66, 0.64, 0.6), 3.0),
        ("trim", "trim.metal.copper", (0.5, 0.7, 0.62), 2.0, 1.0, {"patina": 0.65}),
        ("radiator", "trim.metal.rust-plate", (0.62, 0.5, 0.42), 1.5, 1.0, {"role": "radiator"}),
        ("antenna", "trim.metal.painted", (0.7, 0.74, 0.76), 1.0, 1.0, {"role": "signal"}),
    )
    p = Piece("bld.relay-furnace.t1.lod0", wall, trim, trim, glow=rad)
    p.builder.slots.append(ant)

    base = plinth(p, 0.9, 1.8, 11.0, 9.8, rng)
    deck = drum(p, base, 7.2, 7.0, rad, rng)
    _gallery(p, deck, rng)
    _body(p, deck + 0.35, CROWN_Z, rad, rng)
    _crown(p, rng)
    antenna(p, 26.6, 43.0, 49.0, ant, trim, rng)
    for k in range(4):
        heat_main(p, math.pi / 4 + k * math.pi / 2, 3.0, 7.0, trim, wall, rng)
    _caged_ladder(p, Vector((math.cos(math.radians(112)) * 7.45, math.sin(math.radians(112)) * 7.45, base)), deck + 0.35,
                  math.radians(112), trim)
    _caged_ladder(p, Vector((math.cos(math.radians(122)) * (BODY_R + 0.32), math.sin(math.radians(122)) * (BODY_R + 0.32), deck + 0.35)),
                  CROWN_Z + 0.5, math.radians(122), trim)
    _booth(p, deck + 0.35, math.radians(-58), rng)

    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        p.socket(f"socket.steam.{k}", (math.cos(a) * STEAM_R, math.sin(a) * STEAM_R, STEAM_TOP))
    p.socket("socket.antenna.ring", (0, 0, 33.0))
    p.socket("socket.antenna.top", (0, 0, 49.0))
    p.socket("socket.furnace-door", (0, -7.6, 4.0))
    p.socket("socket.radiator", (0, 0, 17.0))
    p.socket("socket.door", (0, -12.9, 0.0))
    return hd.finish_hd(p, bevel=0.02, rust_height=3.0)


def _frame_out(pos, angle: float) -> Matrix:
    """朝外坐标系：x 沿切向、y 沿径向朝外、z 向上（与墙段坐标系一致）。"""
    t = Vector((-math.sin(angle), math.cos(angle), 0))
    o = Vector((math.cos(angle), math.sin(angle), 0))
    q = Vector(pos)
    return Matrix(((t.x, o.x, 0, q.x), (t.y, o.y, 0, q.y), (0, 0, 1, q.z), (0, 0, 0, 1)))


def _gallery(p: Piece, z: float, rng: random.Random):
    """炉座顶的石挑台：圆环石板 + 16 个叠涩石托 + 铜栏杆（留出爬梯口）。"""
    wall, trim = p.wall, p.trim
    ft.lathe(p, [(BODY_R - 0.1, z), (DECK_R, z), (DECK_R + 0.08, z + 0.1), (DECK_R, z + 0.35), (BODY_R - 0.1, z + 0.35)], wall, 48,
             soft=False, loop=True)
    for k in range(16):
        a = 2 * math.pi * (k + 0.5) / 16
        for i, (r0, r1, h) in enumerate(((7.0, 8.0, 0.35), (7.0, 7.6, 0.75))):
            c = Vector((math.cos(a) * (r0 + r1) / 2, math.sin(a) * (r0 + r1) / 2, z - h / 2 - i * 0.02))
            hd.oblock(p, Matrix.Translation(c) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (r1 - r0, 0.5, h), wall)
    gap = math.radians(112)
    pts = []
    for i in range(49):
        a = gap + math.radians(6) + (2 * math.pi - math.radians(12)) * i / 48
        pts.append((math.cos(a) * (DECK_R - 0.15), math.sin(a) * (DECK_R - 0.15), z + 0.35))
    kit.railing(p, pts, 1.1, 1.6)


def _body(p: Piece, z0: float, z1: float, rad: str, rng: random.Random):
    """铆接铜炉身：主筒 + 箍带（每道 48 颗铆钉）+ 竖缝 + 补丁板 + 四组散热片（护栏）+ 四根上升管。"""
    trim = p.trim
    ft.lathe(p, [(BODY_R + 0.12, z0), (BODY_R, z0 + 0.25), (BODY_R, z1 - 0.3), (BODY_R + 0.2, z1)], trim, 48, soft=True)
    z = z0 + 0.9
    while z < z1 - 0.4:
        ft.lathe(p, [(BODY_R - 0.02, z - 0.11), (BODY_R + 0.07, z - 0.11), (BODY_R + 0.07, z + 0.11), (BODY_R - 0.02, z + 0.11)], trim, 48,
                 soft=False, loop=True)
        for k in range(48):
            a = 2 * math.pi * (k + 0.5) / 48
            for dz in (-0.06, 0.06):
                q = Vector((math.cos(a) * (BODY_R + 0.085), math.sin(a) * (BODY_R + 0.085), z + dz))
                hd.oblock(p, Matrix.Translation(q) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.03, 0.035, 0.035), trim, facet=True)
        z += 1.45
    for k in range(12):
        a = 2 * math.pi * k / 12 + 0.13
        q = Vector((math.cos(a) * (BODY_R + 0.02), math.sin(a) * (BODY_R + 0.02), (z0 + z1) / 2))
        hd.oblock(p, Matrix.Translation(q) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.05, 0.09, z1 - z0 - 0.8), trim, facet=True)
    for k in range(5):
        a = rng.uniform(0, 2 * math.pi)
        zz = rng.uniform(z0 + 1.5, z1 - 2.0)
        q = Vector((math.cos(a) * (BODY_R + 0.04), math.sin(a) * (BODY_R + 0.04), zz))
        hd.oblock(p, Matrix.Translation(q) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.06, rng.uniform(0.8, 1.3), rng.uniform(0.6, 1.0)), trim,
                  facet=True)
    # 四组散热片：正向四个方位各 7 片（发热光），上下框与三道铜护栏。
    fin_lo, fin_hi = z0 + 1.6, z1 - 1.5
    for bank in range(4):
        center = bank * math.pi / 2
        for k in range(7):
            a = center + math.radians(-24 + 8 * k)
            c = Vector((math.cos(a) * (BODY_R + 0.62), math.sin(a) * (BODY_R + 0.62), (fin_lo + fin_hi) / 2))
            hd.oblock(p, Matrix.Translation(c) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (1.2, 0.13, fin_hi - fin_lo), rad)
        for zz in (fin_lo - 0.1, fin_hi + 0.1):
            arc = [Vector((math.cos(center + math.radians(t)) * (BODY_R + 0.62), math.sin(center + math.radians(t)) * (BODY_R + 0.62), zz))
                   for t in range(-28, 29, 4)]
            ft.sweep(p, arc, 1.0, rad, profile=[(-0.62, -0.1), (0.62, -0.1), (0.62, 0.1), (-0.62, 0.1)], soft=False, normal_hint=(0, 0, 1))
        for zz in (fin_lo + 2.0, (fin_lo + fin_hi) / 2, fin_hi - 2.0):
            arc = [Vector((math.cos(center + math.radians(t)) * (BODY_R + 1.32), math.sin(center + math.radians(t)) * (BODY_R + 1.32), zz))
                   for t in range(-29, 30, 4)]
            ft.sweep(p, arc, 0.035, trim, 6, soft=True)
            for t in (-29, 29):
                aa = center + math.radians(t)
                ft.tube(p, (math.cos(aa) * (BODY_R + 1.32), math.sin(aa) * (BODY_R + 1.32), zz),
                        (math.cos(aa) * (BODY_R + 0.1), math.sin(aa) * (BODY_R + 0.1), zz), 0.03, trim, 5, soft=False)
    # 四根上升管：自挑台穿出，沿炉身上行，在炉肩弯入。
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        out = Vector((math.cos(a), math.sin(a), 0))
        fx.pipe(p, [out * 6.1 + Vector((0, 0, z0 - 0.2)), out * 6.1 + Vector((0, 0, z1 - 1.0)), out * (BODY_R - 0.2) + Vector((0, 0, z1 - 0.2))],
                0.42, trim, bend=0.9, flange_every=3.2, segments=14)
        for zz in (z0 + 3.0, z0 + 7.5, z1 - 3.5):
            q = out * 5.75 + Vector((0, 0, zz))
            hd.oblock(p, Matrix.Translation(q) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.7, 0.5, 0.16), trim)
        fx.valve(p, out * 6.1 + side_of(out) * 0.0 + Vector((0, 0, z0 + 1.2)), tuple(out), 0.3, trim)


def side_of(out: Vector) -> Vector:
    return Vector((-out.y, out.x, 0))


def _crown(p: Piece, rng: random.Random):
    """炉肩与炉顶：上平台（铜板 + 栏杆）、四面读数表盘、吊杆葫芦、铜穹顶（筋条）、四个排汽口（箍、阀、喇叭口）。"""
    trim, wall = p.trim, p.wall
    z = CROWN_Z
    ft.lathe(p, [(BODY_R, z - 0.1), (6.9, z + 0.15), (6.9, z + 0.5), (BODY_R - 0.3, z + 0.5)], trim, 48, soft=False, loop=True)
    for k in range(24):
        a = 2 * math.pi * (k + 0.5) / 24
        c = Vector((math.cos(a) * 6.2, math.sin(a) * 6.2, z - 0.2))
        hd.oblock(p, Matrix.Translation(c) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (1.3, 0.12, 0.5), trim, facet=True)
    gap = math.radians(122)
    pts = [(math.cos(gap + math.radians(7) + (2 * math.pi - math.radians(14)) * i / 40) * 6.75,
            math.sin(gap + math.radians(7) + (2 * math.pi - math.radians(14)) * i / 40) * 6.75, z + 0.5) for i in range(41)]
    kit.railing(p, pts, 1.05, 1.5)
    for k in range(4):
        a = k * math.pi / 2
        _gauge(p, _frame_out((math.cos(a) * 6.95, math.sin(a) * 6.95, z + 1.15), a), 0.7, trim, rng)
        hd.oblock(p, Matrix.Translation((math.cos(a) * 6.85, math.sin(a) * 6.85, z + 0.55)) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0),
                  (0.12, 0.12, 0.9), trim)
    # 吊杆与手拉葫芦（检修排汽口用）。
    a = math.radians(200)
    foot = Vector((math.cos(a) * 6.3, math.sin(a) * 6.3, z + 0.5))
    arm = [foot, foot + Vector((0, 0, 3.0)), foot + Vector((0, 0, 3.4)) + Vector((math.cos(a), math.sin(a), 0)) * 0.5,
           foot + Vector((0, 0, 3.4)) + Vector((math.cos(a), math.sin(a), 0)) * 1.6]
    ft.sweep(p, ft.curve(arm, 3), 0.08, trim, 8, soft=True)
    hook = arm[-1]
    ft.tube(p, hook, hook - Vector((0, 0, 1.6)), 0.018, trim, 4, soft=False)
    hd.oblock(p, Matrix.Translation(hook - Vector((0, 0, 0.5))), (0, 0, 0), (0.22, 0.14, 0.3), trim)
    # 铜穹顶：主曲面 + 16 条筋 + 顶环（桅脚座）。
    dome = [(BODY_R - 0.3, z + 0.5)] + [((BODY_R - 0.35) * math.cos(t), z + 0.5 + 2.75 * math.sin(t)) for t in
                                         (math.radians(v) for v in range(10, 76, 8))] + [(1.2, z + 3.25), (0.0, z + 3.3)]
    ft.lathe(p, dome, trim, 40, soft=True)
    for k in range(16):
        a = 2 * math.pi * k / 16
        path = [Vector((math.cos(a) * (BODY_R - 0.28) * math.cos(t), math.sin(a) * (BODY_R - 0.28) * math.cos(t), z + 0.5 + 2.8 * math.sin(t)))
                for t in (math.radians(v) for v in range(0, 70, 7))]
        ft.sweep(p, path, 0.05, trim, 5, soft=True)
    ft.lathe(p, [(2.4, 26.3), (3.0, 26.4), (3.0, 26.65), (0.0, 26.65)], wall, 24, soft=False)
    # 排汽口：自穹顶升起，箍带、侧阀、外翻喇叭口；口沿 30.4 米（蒸汽挂点）。
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        x, y = math.cos(a) * STEAM_R, math.sin(a) * STEAM_R
        ft.lathe(p, [(0.62, 25.2), (0.55, 25.5), (0.55, 29.6), (0.62, 29.75), (0.62, 29.95), (0.78, 30.3), (0.82, STEAM_TOP),
                     (0.7, STEAM_TOP), (0.48, 29.9), (0.48, 29.0)], trim, 16, center=(x, y, 0), soft=True)
        for zz in (26.6, 27.8, 29.0):
            ft.lathe(p, [(0.54, zz - 0.07), (0.62, zz - 0.07), (0.62, zz + 0.07), (0.54, zz + 0.07)], trim, 16, center=(x, y, 0), soft=False,
                     loop=True)
        out = Vector((math.cos(a), math.sin(a), 0))
        fx.valve(p, Vector((x, y, 27.2)) + out * 0.55, tuple(out), 0.16, trim)
        p.soot_points.append((x, y, STEAM_TOP))


def _caged_ladder(p: Piece, base: Vector, top_z: float, angle: float, slot: str):
    """护笼爬梯：梯身沿径向外侧，2.4 米以上每 0.9 米一道半圆护笼与三根竖条。"""
    out = Vector((math.cos(angle), math.sin(angle), 0))
    side = Vector((-out.y, out.x, 0))
    top = Vector((base.x, base.y, top_z + 1.0))
    dk.ladder(p, base, top, side, slot, 0.46, 0.3, 0.022)
    z = base.z + 2.4
    hoops = []
    while z < top_z + 0.9:
        c = Vector((base.x, base.y, z)) + out * 0.38
        arc = [c + (out * math.cos(t) + side * math.sin(t)) * 0.38 for t in (math.radians(v) for v in range(-90, 91, 30))]
        ft.sweep(p, arc, 0.016, slot, 4, soft=False)
        hoops.append(c)
        z += 0.9
    if len(hoops) > 1:
        for t in (-0.6, 0.0, 0.6):
            d = out * math.cos(t) + side * math.sin(t)
            ft.tube(p, hoops[0] + d * 0.38, hoops[-1] + d * 0.38, 0.014, slot, 4, soft=False)


def _booth(p: Piece, z: float, angle: float, rng: random.Random):
    """挑台上的值守小间（守炉人看读数的地方）：铜皮板墙、外侧带形窗、单坡顶、门与炉管、窗下仪表板。"""
    trim, wall = p.trim, p.wall
    r = 7.2
    m = _frame_out((math.cos(angle) * r, math.sin(angle) * r, z), angle)
    w, d, h = 2.8, 1.8, 2.4
    hd.oblock(p, m, (0, 0, 0.05), (w + 0.1, d + 0.1, 0.1), trim)
    hd.oblock(p, m, (0, d / 2, 0.55), (w, 0.08, 1.0), trim)
    hd.oblock(p, m, (0, d / 2, h - 0.25), (w, 0.08, 0.5), trim)
    for k in range(5):
        hd.oblock(p, m, (-w / 2 + w * k / 4, d / 2, (1.05 + h - 0.5) / 2), (0.08, 0.1, h - 1.55), trim)
    pane = hd.oblock(p, m, (0, d / 2 - 0.02, (1.05 + h - 0.5) / 2), (w - 0.1, 0.02, h - 1.6), trim)
    p.mark_glass(pane)
    for sx in (-1, 1):
        hd.oblock(p, m, (sx * w / 2, 0, h / 2), (0.08, d, h), trim)
    hd.oblock(p, m, (0.5, -d / 2, h / 2), (w - 1.1, 0.08, h), trim)
    hd.oblock(p, m @ Matrix.Translation((0, 0.1, h + 0.12)) @ Matrix.Rotation(-0.12, 4, "X"), (0, 0, 0), (w + 0.4, d + 0.6, 0.06), trim)
    for k in range(3):
        _gauge(p, m @ Matrix.Translation((-0.8 + k * 0.8, d / 2 + 0.04, 0.62)), 0.18, trim, rng)
    fx.pipe(p, [m @ Vector((w / 2 - 0.3, -0.2, h + 0.1)), m @ Vector((w / 2 - 0.3, -0.2, h + 1.2))], 0.07, trim, flanges=False)
    p.soot_points.append(tuple(m @ Vector((w / 2 - 0.3, -0.2, h + 1.2))))
