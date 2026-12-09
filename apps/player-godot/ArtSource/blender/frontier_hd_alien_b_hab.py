"""泊星者居住舱（alien-module-hab）与连舱管廊（alien-tube-walkway）。

核心职责：居住舱=长 10 米、直径 4 米的胶囊舱（轴高 3.2 米、舱底约 2 米），筒身 0.6 米节距浅接缝、每 1.8 米一道凸起深色
          大刻度环，两侧连续冷光窗带，深色舱腹，圆肩收口到两端对接环（环心正好在 ±X 端、z=3.2）；−Y 侧倒角六边形气闸门与
          沿舱身放下的折叠梯；四条外撇细腿与六边形垫脚；舱顶散热片阵列与细桅灯；舱底维修导管与落地脐带。
          管廊=沿 X 从 −5 到 +5 米的封闭圆管（外径 2.4、轴高 3.2），同样的刻度环与深色下腹、底部一线冷光，两端开口带对接环，
          x=0 处一根细支柱落地。
交互契约：居住舱挂点 socket.door（梯脚地面）、socket.link.0/1（−X/+X 对接环端面中心 (∓5, 0, 3.2)）、socket.glow.0（门楣灯）；
          管廊挂点 socket.link.0/1 为两端端面中心；管廊端面与舱的对接环端面重合即对接（舱心距 = 20 米）。
约束与禁忌：冷光只在窗带、对接环光圈、门楣与管廊底线；不用玻璃标记；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_core_parts import facet_small_boxes

AXIS_Z = 3.2
HULL_R = 2.0
END_X = 5.0
IDENTITY_MATRIX = Matrix()


# ---------------------------------------------------------------------------
# 居住舱
# ---------------------------------------------------------------------------

SHOULDER_X, NECK_X, NECK_R = 3.0, 4.7, 1.5


def _hab_r(x: float) -> float:
    """舱壳半径：|x|≤3 为直筒，之后椭圆圆肩收到 4.7 米处半径 1.5（对接环）。"""
    u = (abs(x) - SHOULDER_X) / (NECK_X - SHOULDER_X)
    if u <= 0:
        return HULL_R
    return NECK_R + (HULL_R - NECK_R) * math.sqrt(max(0.0, 1.0 - min(u, 1.0) ** 2))


def _hab_stations():
    """整舱站位：左对接环 → 圆肩（刻度延续到肩上）→ 直筒（窗带区）→ 圆肩 → 右对接环（端面在 x=±5.0）。"""
    extra = [s * x for x in (3.2, 3.4, 3.8, 4.0, 4.38, 4.52, 4.62, 4.67) for s in (-1, 1)]
    body = ak.ruler_stations(-NECK_X, NECK_X, _hab_r, win=(-3.3, 3.3), rib_proud=0.03, rib="hull", extra=extra)
    collar = [(NECK_X, NECK_R, False, "alloy"), (NECK_X, 1.6, False, "alloy"), (4.77, 1.6, False, "alloy"),
              (4.77, 1.565, False, "light"), (4.86, 1.565, False, "alloy"), (4.86, 1.6, False, "alloy"), (4.97, 1.6, False, "alloy"),
              (END_X, 1.565, False, "alloy"), (END_X, 1.33, False, "alloy"), (4.95, 1.33, False, "light"), (4.95, 1.2, False, "alloy"),
              (4.975, 1.2, False, "hull"), (4.975, 0.0, False, "hull")]
    return ak.mirror_stations(collar) + body[1:-1] + collar


def _leg(p, hip, foot):
    """外撇细腿：深色髋部整流罩 + 上套筒 + 膝环 + 浅色下活塞 + 球铰 + 六边形垫脚（埋入地下 0.3 米以贴合起伏地面）。"""
    hip, foot = Vector(hip), Vector(foot)
    d = (foot - hip).normalized()
    knee = hip.lerp(foot, 0.5)
    ankle = Vector((foot.x, foot.y, 0.3))
    ft.lathe(p, [(0.0, -0.45), (0.2, -0.45), (0.24, -0.1), (0.24, 0.12), (0.15, 0.3), (0.0, 0.32)], p.roof, 10,
             matrix=ak.axis(hip, d), soft=False)
    ak.rod(p, hip, knee + d * 0.08, 0.13, p.roof, 10, 0.11)
    ft.lathe(p, [(0.0, -0.08), (0.155, -0.08), (0.155, 0.08), (0.0, 0.08)], p.roof, 10, matrix=ak.axis(knee, d), soft=False)
    ak.rod(p, knee, ankle, 0.075, p.wall, 8, 0.07)
    ft.lathe(p, [(0.0, -0.13), (0.1, -0.11), (0.13, 0.0), (0.1, 0.11), (0.0, 0.13)], p.roof, 8, matrix=ak.axis(ankle, (0, 0, 1)))
    ft.lathe(p, [(0.0, -0.3), (0.42, -0.3), (0.5, 0.04), (0.42, 0.14), (0.2, 0.2), (0.0, 0.22)], p.roof, 6,
             center=(foot.x, foot.y, 0.0), soft=False)


def _hatch_and_stair(p, door_x: float):
    """−Y 侧气闸门（倒角六边形门框嵌入舱壳）+ 门口平台 + 沿 +X 下行的折叠梯与外侧扶手。返回梯脚位置。"""
    clear = ak.portal(p, ak.facing(door_x, 0.0, 0.0), 1.62, 3.0, 2.25, -0.9, frame_w=0.19, recess=0.13, z0=1.85)
    assert clear >= 2.6, clear
    y_in, y_out = -2.25, -3.2
    x0, x1 = door_x - 0.8, door_x + 0.8
    yc, width = (y_in + y_out) / 2, y_in - y_out
    hd.oblock(p, IDENTITY_MATRIX, ((x0 + x1) / 2, yc, 1.96), (x1 - x0, width, 0.08), p.trim, facet=True)
    hd.oblock(p, IDENTITY_MATRIX, ((x0 + x1) / 2, y_out + 0.03, 1.86), (x1 - x0, 0.06, 0.16), p.roof, facet=True)
    hd.oblock(p, IDENTITY_MATRIX, ((x0 + x1) / 2, y_out + 0.003, 1.86), (x1 - x0 - 0.2, 0.02, 0.035), p.glow, facet=True)
    for x in (x0 + 0.15, x1 - 0.15):
        ak.rod(p, (x, y_in - 0.05, 1.9), (x, -0.9, 1.6), 0.05, p.roof, 6)
    steps, rise, run = 8, 0.25, 0.3
    for k in range(1, steps):
        hd.oblock(p, IDENTITY_MATRIX, (x1 + run * (k - 0.5), yc, 2.0 - rise * k - 0.03), (run - 0.02, width - 0.12, 0.05), p.trim, facet=True)
    foot_x = x1 + run * steps
    for y in (y_in - 0.03, y_out + 0.03):
        corners = [Vector((xx, yy, zz + dz)) for dz in (0.0, 0.22) for yy in (y - 0.025, y + 0.025)
                   for xx, zz in ((x1, 1.8), (foot_x, -0.02))]
        hd.faces_hexa(p, corners, p.roof, facet=True)
    rail_y = y_out + 0.03
    a, b, c = Vector((x0 + 0.05, rail_y, 2.95)), Vector((x1, rail_y, 2.95)), Vector((foot_x - 0.15, rail_y, 0.95))
    ak.rod(p, a, b, 0.03, p.wall)
    ak.rod(p, b, c, 0.03, p.wall)
    ak.rod(p, (a.x, y_in - 0.05, 2.95), a, 0.03, p.wall)
    for q in (a, b):
        ak.rod(p, (q.x, q.y, 2.0), q, 0.025, p.wall)
    ak.rod(p, (c.x, rail_y, 0.0), c, 0.025, p.wall)
    mid = b.lerp(c, 1.2 / (c.x - b.x))
    ak.rod(p, (mid.x, rail_y, 2.0 - rise * 4), mid, 0.025, p.wall)
    return Vector((foot_x + 0.35, yc, 0.0))


def _roof_and_belly(p):
    top = AXIS_Z + HULL_R
    ak.plate(p, [(0.45, -0.75), (2.75, -0.75), (2.75, 0.75), (0.45, 0.75)], top - 0.22, top + 0.12, p.wall, chamfer=0.05)
    for k in range(9):
        x = 0.6 + k * 0.25
        corners = [Vector((xx, y, z)) for z, half in ((top + 0.1, 0.72), (top + 0.55, 0.5)) for y in (-half, half)
                   for xx in (x - 0.018, x + 0.018)]
        hd.faces_hexa(p, corners, p.roof, facet=True)
    ak.rod(p, (0.45, 0.0, top + 0.13), (2.75, 0.0, top + 0.13), 0.05, p.roof, 6)
    mast = Vector((-2.7, 0.55, top - 0.1))
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.12, 0.24), (0.0, 0.26)], p.roof, 8, center=mast)
    ak.rod(p, mast, mast + Vector((0, 0, 1.9)), 0.035, p.wall, 6, 0.02)
    ft.lathe(p, [(0.0, -0.06), (0.05, -0.04), (0.05, 0.04), (0.0, 0.07)], p.glow, 8, center=mast + Vector((0, 0, 1.95)))
    # 舱底维修导管：三根沿 X，卡在刻度环位置的托架上；一根脐带落地接地插箱。
    bottom = AXIS_Z - HULL_R
    for x in (-1.8, 0.0, 1.8):
        hd.oblock(p, IDENTITY_MATRIX, (x, 0.0, bottom - 0.02), (0.16, 0.95, 0.34), p.roof, facet=True)
    for y in (-0.3, 0.0, 0.3):
        ak.rod(p, (-3.0, y, bottom - 0.1), (2.4, y, bottom - 0.1), 0.055 if y else 0.075, p.roof, 8)
    ak.conduit(p, [(2.4, 0.0, bottom - 0.1), (2.75, 0.2, bottom - 0.2), (2.6, 1.2, 0.5), (2.2, 1.7, 0.14)], 0.075, p.roof)
    hd.oblock(p, IDENTITY_MATRIX, (2.15, 1.75, 0.12), (0.5, 0.4, 0.36), p.roof)
    ak.light_dot(p, (2.15, 1.55, 0.18), (0, -1, 0), 0.05)


def module_hab():
    """居住舱：胶囊壳 + 对接环 + 气闸门与折叠梯 + 四腿 + 舱顶散热片/桅灯 + 舱底导管。"""
    p = ak.new_piece("alien-module-hab", grate=True)
    ak.shell(p, _hab_stations(), ak.angle_ring(30, [(12.0, 24.0), (156.0, 168.0)]), ak.x_axis(AXIS_Z), (216.0, 324.0))
    door_x = -0.9
    stair_foot = _hatch_and_stair(p, door_x)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = math.radians(240.0 if sy < 0 else 300.0)
            _leg(p, (sx * 2.7, HULL_R * math.cos(a), AXIS_Z + HULL_R * math.sin(a)), (sx * 3.95, sy * 2.75, 0.0))
    _roof_and_belly(p)
    facet_small_boxes(p)
    p.socket("socket.door", stair_foot)
    p.socket("socket.link.0", (-END_X, 0.0, AXIS_Z))
    p.socket("socket.link.1", (END_X, 0.0, AXIS_Z))
    p.socket("socket.glow.0", (door_x, -2.5, 4.45))
    return hd.finish_hd(p, rust_height=0.8)


# ---------------------------------------------------------------------------
# 管廊
# ---------------------------------------------------------------------------

TUBE_R, TUBE_IN = 1.2, 1.08


def _tube_stations():
    """外壁站位：左端面（内唇 → 外缘）→ 对接环 → 筒身（刻度环、底线冷光区）→ 右对接环 → 右端面内唇。"""
    barrel = ak.ruler_stations(-4.2, 4.2, lambda s: TUBE_R, win=(-4.5, 4.5), rib_proud=0.04, rib="hull")
    right = [(4.72, TUBE_R, False, "alloy"), (4.72, 1.55, False, "alloy"), (4.82, 1.55, False, "alloy"),
             (4.82, 1.515, False, "light"), (4.9, 1.515, False, "alloy"), (4.9, 1.55, False, "alloy"), (4.97, 1.55, False, "alloy"),
             (END_X, 1.52, False, "alloy"), (END_X, TUBE_IN, False, "alloy")]
    return ak.mirror_stations(right) + barrel + right


def tube_walkway():
    """管廊：外径 2.4 米的封闭圆管，x∈[−5, 5]，轴高 3.2；底部一线冷光；x=0 细支柱落地；内有步行底板。"""
    p = ak.new_piece("alien-tube-walkway")
    bands = [(20.0, 35.0), (145.0, 160.0), (264.0, 276.0)]
    ak.shell(p, _tube_stations(), ak.angle_ring(24, bands), ak.x_axis(AXIS_Z), (210.0, 330.0), loop=True)
    hd.oblock(p, IDENTITY_MATRIX, (0.0, 0.0, 2.3), (2 * END_X - 0.04, 1.16, 0.06), p.roof, facet=True)
    # 支柱：六边形垫脚 + 渐细六棱柱 + 抱住 x=0 刻度环下半圈的深色托鞍。
    ak.hex_base(p, (0.0, 0.0), 1.1, -0.4, 0.18, p.roof, 0.06)
    saddle_r = TUBE_R + 0.1
    top = AXIS_Z - saddle_r - 0.05
    ft.lathe(p, [(0.0, 0.18), (0.27, 0.18), (0.27, 0.35), (0.2, top - 0.3), (0.3, top - 0.05), (0.3, top + 0.08), (0.0, top + 0.08)],
             p.wall, 6, soft=False)
    arc = [Vector((0.0, saddle_r * math.cos(a), AXIS_Z + saddle_r * math.sin(a)))
           for a in (math.radians(222.0 + 96.0 * k / 12) for k in range(13))]
    ft.sweep(p, arc, 1.0, p.roof, profile=[(-0.17, -0.07), (0.17, -0.07), (0.17, 0.07), (-0.17, 0.07)], soft=False,
             normal_hint=(1.0, 0.0, 0.0))
    ak.light_dot(p, (0.0, -0.216, 0.75), (0, -1, 0), 0.06)
    facet_small_boxes(p)
    p.socket("socket.link.0", (-END_X, 0.0, AXIS_Z))
    p.socket("socket.link.1", (END_X, 0.0, AXIS_Z))
    return hd.finish_hd(p, rust_height=0.6)
