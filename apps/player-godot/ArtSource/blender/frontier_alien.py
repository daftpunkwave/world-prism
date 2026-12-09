"""泊星者（锚区外围）据点资产：观测塔与技工模块舱；残轨场的残骸、轨段与龙门吊见 frontier_alien_salvage.py。

核心职责：观测塔=三柱收分桁架 + 中心井筒与爬梯 + 三层平台（栏杆、灯）+ 顶部设备舱、气象仪与转台；扫描头为独立子对象
          “Scanner”，轴心在竖直转轴上，引擎按读数慢速转动（“像一把慢慢转动的尺”）。模块舱=圆角方截面舱体、等距如标尺的
          环形接缝、千斤顶支腿、气闸门与格栅踏步、舷窗、接缝冷光、屋顶散热片阵列与天线、侧挂储罐。
交互契约：返回 (对象, extra)；观测塔 extra.children=[Scanner]（Blender 中以父子关系导出，glTF 节点名精确为 Scanner）。
          材质槽 wall=涂装金属、roof=深色甲板、trim=格栅、glow=冷青光（role anchor-light，只在配件上）。
约束与禁忌：冷青自发光只出现在灯具、接缝灯、扫描条与舷窗，不铺满壳体；不写可读文字；正面（门、梯）朝南（Blender -Y）。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_kit as ft
import kit_architecture as kit
from frontier_finish import finish
from frontier_kit import UP, Piece, place


def alien_slots(asset: str, frame_tint=(0.62, 0.66, 0.7), trim=("trim.metal.walkway", (0.5, 0.52, 0.54), 1.0)):
    frame = ft.bind(asset, "wall", "trim.metal.composite", frame_tint, 1.5, 0.6)
    hull = ft.bind(asset, "roof", "trim.metal.dark-plates", (0.42, 0.46, 0.5), 2.0, 1.0)
    third = ft.bind(asset, "trim", *trim, 1.0)
    glow = ft.bind(asset, "glow", "trim.metal.composite", (0.5, 0.9, 1.0), 1.0, 0.6, role="anchor-light")
    return frame, hull, third, glow


def lamp(p: Piece, base, housing: str, lens: str, size: float = 1.0, axis=None):
    """小型信号灯：深色灯座 + 冷光圆罩。"""
    base = Vector(base)
    m = Matrix.Translation(base) @ (UP.rotation_difference(Vector(axis)).to_matrix().to_4x4() if axis else Matrix())
    ft.lathe(p, [(0.0, 0.0), (0.1 * size, 0.0), (0.1 * size, 0.12 * size), (0.0, 0.12 * size)], housing, 10, matrix=m)
    ft.lathe(p, [(0.0, 0.1 * size), (0.08 * size, 0.1 * size), (0.07 * size, 0.17 * size), (0.0, 0.21 * size)], lens, 10, matrix=m)


def axis_matrix(origin, direction) -> Matrix:
    return Matrix.Translation(Vector(origin)) @ UP.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()


def dish(p: Piece, origin, direction, radius: float, slot: str, feed_slot: str):
    prof = [(0.0, 0.0), (0.3, 0.03), (0.6, 0.12), (0.8, 0.24), (1.0, 0.38), (0.97, 0.4), (0.58, 0.16), (0.28, 0.06), (0.0, 0.04)]
    m = axis_matrix(origin, direction)
    ft.lathe(p, [(r * radius, z * radius) for r, z in prof], slot, 16, matrix=m)
    ft.tube(p, m @ Vector((0, 0, 0.04)), m @ Vector((0, 0, radius * 0.75)), 0.025 * radius / 0.8, feed_slot, 6)
    ft.tube(p, m @ Vector((0, 0, radius * 0.72)), m @ Vector((0, 0, radius * 0.86)), 0.07 * radius / 0.8, feed_slot, 8)


def scanner(frame: str, hull: str, grate: str, glow: str):
    """扫描头：轴心即转轴；长臂箱梁 + 下弦桁架 + 斜置传感阵列（背肋等距如刻度）+ 冷光扫描条 + 端舱 + 配重。"""
    p = Piece("Scanner", frame, hull, grate, glow=glow)
    bb = p.builder
    ft.lathe(p, [(0.0, -0.2), (0.85, -0.2), (0.85, 0.45), (0.6, 0.72), (0.0, 0.72)], hull, 20)
    bb.box((2.3, 0.0, 0.25), (11.8, 0.5, 0.6), hull)
    ft.tube(p, (-3.0, 0.0, -0.45), (7.8, 0.0, -0.45), 0.07, frame, 8)
    for i in range(11):
        x0, x1 = -3.0 + i * 1.0, -2.0 + i * 1.0
        ft.tube(p, (x0, 0.0, -0.45), (x0, 0.0, -0.05), 0.04, frame, 6)
        ft.tube(p, (x0, 0.0, -0.45), (x1, 0.0, -0.05), 0.035, frame, 6)
    panel = place((5.3, -0.55, -0.05), 0.0, 0.0, math.radians(-25))
    bb.oriented_box(panel, (5.6, 0.12, 1.1), hull)
    for i in range(12):
        bb.oriented_box(panel @ Matrix.Translation((-2.75 + i * 0.5, 0.1, 0.0)), (0.04, 0.1, 1.14), frame)
    bb.oriented_box(panel @ Matrix.Translation((0.0, -0.08, -0.5)), (5.5, 0.05, 0.06), glow)
    for i in range(14):
        bb.box((-2.9 + i * 0.8, 0.0, 0.6), (0.05, 0.32, 0.12 if i % 2 else 0.2), frame)
    m = Matrix.Translation((8.45, 0.0, 0.15)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    ft.lathe(p, [(0.0, -0.45), (0.3, -0.35), (0.36, 0.0), (0.3, 0.35), (0.0, 0.42)], hull, 14, matrix=m)
    lamp(p, (8.45, 0.0, 0.5), hull, glow, 0.8)
    bb.box((-3.4, 0.0, 0.2), (1.3, 1.0, 1.0), hull)
    for x in (-3.85, -3.4, -2.95):
        bb.box((x, 0.0, 0.2), (0.05, 1.06, 1.06), frame)
    bb.box((-4.07, 0.0, 0.2), (0.04, 0.5, 0.06), glow)
    ft.tube(p, (0.0, 0.0, 0.72), (0.0, 0.0, 2.3), 0.035, frame, 6, radius_end=0.015)
    lamp(p, (0.0, 0.0, 2.25), hull, glow, 0.6)
    return p


def observation_tower():
    """观测塔：约 43 米；三柱桁架自 4.6 米收至 1.35 米，中心井筒、正面爬梯，14.4 / 29.6 / 37.2 米三层平台；顶部转台上为 Scanner。"""
    asset = "alien-observation-tower"
    frame, hull, grate, glow = alien_slots(asset)
    p = Piece(f"bld.{asset}.lod0", frame, hull, grate, glow=glow)
    bb = p.builder
    levels = [0.4, 4.0, 7.6, 11.0, 14.4, 17.6, 20.8, 23.8, 26.8, 29.6, 32.4, 35.0, 37.2]
    decks = {14.4: 1.0, 29.6: 0.9, 37.2: 2.0}
    legs = [math.pi / 2 + k * 2 * math.pi / 3 for k in range(3)]

    def radius(z):
        return 4.6 - 3.25 * (max(z, 0.0) / 37.2) ** 0.85

    def leg(k, z):
        return Vector((math.cos(legs[k]) * radius(z), math.sin(legs[k]) * radius(z), z))

    for k in range(3):
        ft.sweep(p, [leg(k, z) for z in [-0.3] + levels], 0.24, frame, 8)
        foot = leg(k, 0.0)
        bb.box((foot.x, foot.y, 0.15), (1.8, 1.8, 0.6), hull)
        bb.box((foot.x, foot.y, 0.6), (1.2, 1.2, 0.4), hull)
    for i, z in enumerate(levels):
        for k in range(3):
            a, b = leg(k, z), leg((k + 1) % 3, z)
            ft.tube(p, a, b, 0.14 if z in decks else 0.1, frame, 6)
            ft.tube(p, a - UP * 0.2, a + UP * 0.2, 0.32, frame, 8)
            if i < len(levels) - 1:
                z2 = levels[i + 1]
                ft.tube(p, a, leg((k + 1) % 3, z2), 0.075, frame, 6)
                ft.tube(p, b, leg(k, z2), 0.075, frame, 6)
    bb.box((0.0, 0.0, 18.6), (1.0, 1.0, 37.2), hull)
    for z in range(3, 37, 3):
        bb.box((0.0, 0.0, z), (1.12, 1.12, 0.14), frame)
    for z in decks:
        for k in range(3):
            ft.tube(p, (math.cos(legs[k]) * 0.5, math.sin(legs[k]) * 0.5, z - 0.3), leg(k, z - 0.3), 0.09, frame, 6)
    for x in (-0.22, 0.22):
        ft.tube(p, (x, -0.64, 0.0), (x, -0.64, 37.4), 0.03, frame, 6)
    for i in range(1, 83):
        ft.tube(p, (-0.22, -0.64, i * 0.45), (0.22, -0.64, i * 0.45), 0.018, frame, 4)
    for z in (2.6, 5.0, 16.6, 19.0, 31.8, 34.2):
        ft.sweep(p, [Vector((math.cos(t) * 0.42, -0.64 - math.sin(t) * 0.42, z)) for t in (math.pi * i / 9 for i in range(10))],
                 0.025, frame, 5)
    for z, extra in decks.items():
        rr = radius(z) + extra
        hexagon = [(math.cos(math.pi / 2 + j * math.pi / 3) * rr, math.sin(math.pi / 2 + j * math.pi / 3) * rr) for j in range(6)]
        bb.prism(hexagon, z - 0.12, z, grate, cap_top=True, cap_bottom=True)
        kit.railing(p, [(x, y, z) for x, y in hexagon + hexagon[:1]], 1.05, 1.4)
        for j in (1, 3, 5):
            lamp(p, (hexagon[j][0], hexagon[j][1], z + 1.08), hull, glow, 0.9)
    # 顶层：设备舱、转台、气象仪。
    top = 37.2
    bb.box((0.0, 0.2, top + 1.15), (2.6, 2.2, 2.3), hull)
    bb.box((0.0, 0.2, top + 2.38), (2.9, 2.5, 0.16), frame)
    for x in (-1.3, 1.3):
        for i in range(4):
            bb.box((x * 1.01, -0.6 + i * 0.55, top + 1.15), (0.05, 0.05, 2.2), frame)
    for i in range(5):
        bb.box((-1.04 + i * 0.52, -0.92, top + 1.15), (0.05, 0.05, 2.2), frame)
    bb.box((0.0, -0.9, top + 1.0), (0.9, 0.08, 2.0), frame)
    bb.box((0.0, -0.95, top + 2.08), (0.9, 0.05, 0.06), glow)
    ft.lathe(p, [(0.0, top + 2.4), (0.55, top + 2.4), (0.55, top + 3.25), (0.95, top + 3.3), (0.95, top + 3.55), (0.0, top + 3.55)], hull, 20)
    mast = Vector((2.3, 1.2, top))
    ft.tube(p, mast, mast + Vector((0, 0, 2.4)), 0.05, frame, 6)
    for k in range(3):
        a = 2 * math.pi * k / 3
        tip = mast + Vector((math.cos(a) * 0.35, math.sin(a) * 0.35, 2.45))
        ft.tube(p, mast + Vector((0, 0, 2.45)), tip, 0.015, frame, 4)
        ft.lathe(p, [(0.0, 0.0), (0.06, 0.0), (0.06, 0.03), (0.0, 0.07)], hull, 8, matrix=axis_matrix(tip, (-math.sin(a), math.cos(a), 0)))
    vane = Vector((-2.3, 1.0, top))
    ft.tube(p, vane, vane + Vector((0, 0, 2.2)), 0.05, frame, 6)
    bb.box((vane.x + 0.25, vane.y, top + 2.2), (0.6, 0.045, 0.25), frame)
    bb.box((vane.x - 0.15, vane.y, top + 2.2), (0.2, 0.12, 0.05), frame)
    screen = Vector((-1.9, -1.5, top))
    ft.tube(p, screen, screen + Vector((0, 0, 1.0)), 0.04, frame, 6)
    bb.box((screen.x, screen.y, top + 1.25), (0.5, 0.42, 0.5), hull)
    for i in range(3):
        bb.box((screen.x, screen.y - 0.22, top + 1.08 + i * 0.15), (0.48, 0.05, 0.05), frame)
    # 29.6 米平台：两根鞭状天线与一面碟形天线。
    for j, a in ((0, legs[1] + 0.5), (1, legs[2] - 0.5)):
        base = Vector((math.cos(a) * (radius(29.6) + 0.6), math.sin(a) * (radius(29.6) + 0.6), 29.6))
        ft.tube(p, base, base + Vector((0, 0, 4.0 + j)), 0.04, frame, 6, radius_end=0.012)
    a = legs[0] + 0.6
    base = Vector((math.cos(a) * (radius(29.6) + 0.4), math.sin(a) * (radius(29.6) + 0.4), 30.6))
    dish(p, base, (math.cos(a), math.sin(a), 0.35), 0.8, hull, frame)
    ft.tube(p, base - Vector((0, 0, 1.0)), base, 0.05, frame, 6)
    # 底座：设备小屋与沿井筒上行的导管。
    bb.box((2.0, -1.4, 1.1), (2.4, 1.8, 2.2), hull)
    bb.box((2.0, -1.4, 2.28), (2.6, 2.0, 0.14), frame)
    bb.box((2.0, -2.32, 1.0), (0.9, 0.06, 1.9), frame)
    lamp(p, (2.0, -2.33, 2.05), hull, glow, 0.7, (0, -1, 0))
    for x in (0.38, 0.5):
        ft.tube(p, (x + 0.12, 0.62, 0.0), (x + 0.12, 0.62, 14.3), 0.06, hull, 8)
    for z in range(2, 14, 2):
        bb.box((0.56, 0.62, z), (0.36, 0.16, 0.08), frame)
    obj, sockets = finish(p, ground_z=0.0, rust_height=3.0)
    sp = scanner(frame, hull, grate, glow)
    scan, _ = finish(sp, ground_z=-(top + 3.7), rust_height=0.5)
    scan.location = (0.0, 0.0, top + 3.7)
    scan.parent = obj
    return obj, {"children": [scan], "sockets": sockets, "collision": "box",
                 "rotatingNodes": {"Scanner": {"axis": "Y (glTF up)", "pivot": [0.0, round(top + 3.7, 3), 0.0],
                                               "note": "rotate slowly about local Y; the scan bar sweeps a 16 m circle"}}}


def module_hab():
    """技工模块舱：10×6 米舱体（圆角方截面，环形接缝间距 0.9 米），六只千斤顶支腿，南侧气闸门与格栅踏步，舷窗与接缝冷光，
    屋顶散热片阵列、通风机与天线，背侧储罐。"""
    asset = "alien-module-hab"
    frame, hull, grate, glow = alien_slots(asset, (0.72, 0.74, 0.76))
    p = Piece(f"bld.{asset}.lod0", frame, hull, grate, glow=glow)
    bb = p.builder
    hw, hh, rc, zc = 2.6, 1.8, 0.7, 2.75
    prof = []
    for cx, cy, a0 in ((hh - rc, hw - rc, 0.0), (-(hh - rc), hw - rc, 90.0), (-(hh - rc), -(hw - rc), 180.0), (hh - rc, -(hw - rc), 270.0)):
        for i in range(5):
            a = math.radians(a0 + 90.0 * i / 4)
            prof.append((cx + rc * math.cos(a), cy + rc * math.sin(a)))
    seams = [-4.5 + 0.9 * k for k in range(11)]
    stations = [(-4.85, 0.55), (-4.76, 0.82), (-4.64, 0.96)]
    for s in seams:
        stations += [(s - 0.025, 1.0), (s - 0.012, 0.984), (s + 0.012, 0.984), (s + 0.025, 1.0)]
    stations += [(4.64, 0.96), (4.76, 0.82), (4.85, 0.55)]
    ft.sweep(p, [Vector((x, 0.0, zc)) for x, _ in stations], [k for _, k in stations], frame, profile=prof, normal_hint=(0, 0, 1),
             soft=False)
    for s in seams[1:-1]:
        for side in (-1, 1):
            bb.box((s, side * (hw - 0.015), zc), (0.05, 0.05, 0.34), glow)
    for x in (-3.6, 0.0, 3.6):
        for y in (-1.9, 1.9):
            ft.tube(p, (x, y, 0.3), (x, y, 1.25), 0.16, hull, 10)
            ft.tube(p, (x, y, 0.02), (x, y, 0.45), 0.11, frame, 10)
            ft.lathe(p, [(0.0, -0.05), (0.42, -0.05), (0.42, 0.04), (0.2, 0.12), (0.0, 0.12)], hull, 14, (x, y, 0.0))
    for y in (-1.9, 1.9):
        bb.box((0.0, y, 1.1), (9.0, 0.3, 0.3), hull)
    door_x, door_z = -2.0, 1.7
    for x in (door_x - 0.6, door_x + 0.6):
        bb.box((x, -hw - 0.08, door_z + 1.0), (0.2, 0.3, 2.2), hull)
    for z in (door_z - 0.05, door_z + 2.05):
        bb.box((door_x, -hw - 0.08, z), (1.4, 0.3, 0.2), hull)
    bb.box((door_x, -hw - 0.02, door_z + 0.98), (1.0, 0.06, 1.9), frame)
    bb.box((door_x, -hw - 0.06, door_z + 1.4), (0.5, 0.04, 0.3), hull)
    bb.box((door_x, -hw - 0.25, door_z + 2.2), (1.2, 0.05, 0.06), glow)
    bb.box((door_x, -hw - 0.5, door_z - 0.03), (1.4, 0.7, 0.06), grate)
    for i in range(5):
        bb.box((door_x, -hw - 0.98 - i * 0.32, door_z - 0.34 * (i + 1)), (1.1, 0.3, 0.05), grate)
    for x in (door_x - 0.6, door_x + 0.6):
        ft.tube(p, (x, -hw - 0.85, door_z - 0.05), (x, -hw - 2.7, 0.0), 0.05, hull, 6)
        ft.tube(p, (x, -hw - 0.85, door_z + 1.0), (x, -hw - 2.6, 1.0), 0.03, frame, 6)
        ft.tube(p, (x, -hw - 0.85, door_z - 0.05), (x, -hw - 0.85, door_z + 1.0), 0.025, frame, 6)
        ft.tube(p, (x, -hw - 2.6, 0.0), (x, -hw - 2.6, 1.0), 0.025, frame, 6)
    for side, xs in ((-1, (0.2, 1.6, 3.0)), (1, (-2.4, 1.0))):
        for x in xs:
            m = axis_matrix((x, side * hw, 2.95), (0, side, 0))
            ft.lathe(p, [(0.26, -0.1), (0.37, -0.1), (0.37, 0.1), (0.3, 0.12), (0.26, 0.1)], hull, 16, matrix=m, loop=True)
            ft.lathe(p, [(0.0, -0.05), (0.27, -0.05), (0.27, 0.04), (0.0, 0.05)], glow, 16, matrix=m)
    roof = zc + hh
    bb.box((-2.0, 0.0, roof + 0.12), (3.0, 1.6, 0.25), hull)
    for i in range(10):
        bb.box((-3.35 + i * 0.3, 0.0, roof + 0.5), (0.04, 1.5, 0.5), frame)
    bb.box((1.0, -0.6, roof + 0.25), (0.8, 0.8, 0.5), hull)
    for i in range(4):
        bb.box((1.0, -1.03, roof + 0.1 + i * 0.12), (0.7, 0.05, 0.05), frame)
    ft.lathe(p, [(0.0, roof + 0.5), (0.3, roof + 0.5), (0.3, roof + 0.56), (0.0, roof + 0.56)], frame, 14, (1.0, -0.6, 0.0))
    mast = Vector((2.8, 0.8, roof))
    ft.tube(p, mast, mast + Vector((0, 0, 1.6)), 0.05, hull, 6)
    dish(p, mast + Vector((0, 0, 1.0)), (0.6, -0.5, 0.6), 0.45, hull, frame)
    ft.tube(p, mast + Vector((0, 0, 1.6)), mast + Vector((0, 0, 2.6)), 0.02, frame, 4, radius_end=0.008)
    lamp(p, mast + Vector((0, 0, 1.6)), hull, glow, 0.7)
    bb.box((0.0, 0.0, roof + 0.02), (8.2, 0.6, 0.04), grate)
    for x in (-1.8, 1.8):
        m = Matrix.Translation((x, hw + 0.4, 1.75)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        ft.lathe(p, [(0.0, -1.3), (0.3, -1.3), (0.45, -1.1), (0.45, 1.1), (0.3, 1.3), (0.0, 1.3)], hull, 16, matrix=m)
        for dx in (-0.7, 0.7):
            ft.sweep(p, [Vector((x + dx, hw + 0.4 + math.cos(t) * 0.47, 1.75 + math.sin(t) * 0.47)) for t in
                         (2 * math.pi * i / 16 for i in range(16))], 0.025, frame, 4, closed=True)
            bb.box((x + dx, hw + 0.05, 1.75), (0.1, 0.3, 0.1), frame)
    ft.tube(p, (-4.3, -hw - 0.08, 3.95), (4.3, -hw - 0.08, 3.95), 0.05, hull, 8)
    for s in seams:
        bb.box((s, -hw - 0.05, 3.95), (0.08, 0.1, 0.14), frame)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.2)
    return obj, {"sockets": sockets, "collision": "box", "notes": "airlock door and stair face +Z; cold cyan seam lights on glow slot"}
