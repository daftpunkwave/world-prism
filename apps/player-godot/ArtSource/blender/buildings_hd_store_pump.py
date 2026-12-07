"""泵房（HD）：外环水闸边的半下沉混凝土泵房——护坡堤台 + 下沉采光井 + 铜绿大口径进出水管 + 室外增压泵组与门式吊梁。

核心职责：用“抬高的护坡堤台 + 围绕泵房的下沉采光井”表达半下沉（几何不入地，z ≥ 0）：堤台四周斜护坡与压顶，
          前侧台阶上堤、采光井内沿墙台阶下到泵房门；泵房为混凝土墙（勒脚、堤面腰线、窗、百叶）+ 瓦楞铁皮双坡顶与通风帽；
          西侧进水总管自堤面立管引出、过滤器鼓包、闸阀手轮、管墩，入泵房西墙；东侧出水管入室外增压泵组（蜗壳、联轴器、
          带散热筋的电机、飞轮、轴承座、混凝土基础），出水立管经闸阀与止回阀回堤下配水管；东山墙伸出门式吊梁（A 字架、
          小车、手拉葫芦）与吊装门；西侧小冷却水箱、溢流管与石砌排水明沟（带箅子与吐水口）、无字水位标尺板与静水管。
交互契约：pump_house() 返回 kit_hd.finish_hd 的 (对象, 挂点)；对象 bld.pump-house.t1.lod0；槽 wall=混凝土（泵房、堤台、护坡、
          明沟、基础）、roof=涂漆钢（屋面瓦楞板、门窗框、吊梁、电机、栏杆、标尺板）、trim=铜（全部水管、阀门、法兰、水箱，带铜绿）；
          挂点 socket.door（前台阶下地面）。Blender 内 −Y 为正面。
约束与禁忌：占地 ≤ 14.5×6.5、几何 z ≥ 0；不写文字；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import buildings_civic2 as c2
import buildings_hd_yard_parts as yp
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_yard_parts import I4, member

DECK = 1.0
EDGE_X, EDGE_Y = 6.65, 2.65
PIT = (-3.65, 3.65, -1.85, 2.2)
HALL = (-3.0, 3.0, -1.0, 2.2)
EAVE, PITCH, OVER = 4.4, 22.0, 0.35
SHAFT = 1.95
AXIS_Y = 0.6


def pump_house():
    names = hd.materials(
        "pump-house",
        ("wall", "trim.architecture.concrete", (0.6, 0.6, 0.57), 3.0),
        ("roof", "trim.metal.painted", (0.42, 0.5, 0.48), 1.5, 1.0),
        ("trim", "trim.metal.copper", (0.7, 0.6, 0.52), 1.2, 1.0, {"patina": 0.55}))
    p = hd.new_piece("bld.pump-house.t1.lod0", names)
    rng = random.Random(1964)
    embankment(p)
    hall(p, rng)
    intake(p)
    booster(p)
    gantry(p)
    west_yard(p)
    front_deck(p, rng)
    p.socket("socket.door", (4.5, -3.4, 0.0))
    return hd.finish_hd(p)


# ---------------------------------------------------------------------------
# 堤台与采光井
# ---------------------------------------------------------------------------

def embankment(p):
    """护坡堤台：四周斜护坡 + 压顶 + 四块堤身围出采光井 + 井沿栏杆 + 前侧上堤台阶 + 井内下行台阶。"""
    wall, roof = p.wall, p.roof
    sx0, sx1 = 3.9, 5.1
    ring = [(sx1, -EDGE_Y), (EDGE_X, -EDGE_Y), (EDGE_X, EDGE_Y), (-EDGE_X, EDGE_Y), (-EDGE_X, -EDGE_Y), (sx0, -EDGE_Y)]
    hd.band(p, ring, [(-0.05, 0.0), (0.48, 0.0), (0.04, DECK - 0.08), (-0.05, DECK - 0.08)], wall, closed=False)
    hd.band(p, ring, [(-0.05, DECK - 0.1), (0.1, DECK - 0.1), (0.1, DECK + 0.06), (-0.05, DECK + 0.06)], wall, closed=False)
    x0, x1, y0, y1 = PIT
    blocks = (((-EDGE_X + sx0) / 2, (-EDGE_Y + y0) / 2, sx0 + EDGE_X, y0 + EDGE_Y), ((sx1 + EDGE_X) / 2, (-EDGE_Y + y0) / 2, EDGE_X - sx1, y0 + EDGE_Y),
              (0.0, (y1 + EDGE_Y) / 2, EDGE_X * 2, EDGE_Y - y1), ((-EDGE_X + x0) / 2, (y0 + y1) / 2, x0 + EDGE_X, y1 - y0),
              ((x1 + EDGE_X) / 2, (y0 + y1) / 2, EDGE_X - x1, y1 - y0))
    for cx, cy, sx, sy in blocks:
        hd.oblock(p, I4, (cx, cy, DECK / 2), (sx, sy, DECK), wall, facet=True)
    pit = [(x0, y1), (x0, y0), (x1, y0), (x1, y1)]
    hd.band(p, pit, [(0.06, DECK - 0.04), (-0.12, DECK - 0.04), (-0.12, DECK + 0.08), (0.06, DECK + 0.08)], wall, closed=False)
    yp.rail(p, [(x0 + 0.1, y0 - 0.08, DECK), (x1 - 0.1, y0 - 0.08, DECK)], roof, 1.0, 1.3)
    yp.rail(p, [(x1 + 0.08, y0 + 0.95, DECK), (x1 + 0.08, AXIS_Y - 0.4, DECK)], roof, 1.0, 1.3)
    yp.rail(p, [(x1 + 0.08, AXIS_Y + 0.4, DECK), (x1 + 0.08, y1 - 0.1, DECK)], roof, 1.0, 1.3)
    hd.stairs(p, ((sx0 + sx1) / 2, -EDGE_Y - 0.5, 0.0), 0.0, sx1 - sx0 - 0.1, 5, DECK / 5, (y0 + EDGE_Y + 0.5) / 5, wall)
    hd.stairs(p, (x1 - 1.55, (y0 + HALL[2]) / 2, 0.0), -math.pi / 2, (HALL[2] - y0) - 0.04, 5, DECK / 5, 0.31, wall, cheeks=False)
    hy = y0 + 0.08
    ft.tube(p, (x1 - 1.75, hy, 0.0), (x1 - 1.75, hy, 0.9), 0.022, roof, 6, soft=False)
    ft.sweep(p, [Vector((x1 - 1.75, hy, 0.9)), Vector((x1 - 1.5, hy, 0.95)), Vector((x1 - 0.1, hy, DECK + 0.9))], 0.022, roof, 6, soft=True)


# ---------------------------------------------------------------------------
# 泵房
# ---------------------------------------------------------------------------

def hall(p, rng):
    wall, roof, trim = p.wall, p.roof, p.trim
    x0, x1, y0, y1 = HALL
    w, d = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hd.oblock(p, I4, (cx, cy, 0.1), (w, d, 0.2), wall, facet=True)
    outline = hd.outline_rect(w, d, (cx, cy))
    hd.band(p, outline, hd.plinth_profile(0.55, 0.12), wall)
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    openings = [[kit.Opening(1.0, 1.0, 2.0, 1.3), kit.Opening(2.6, 1.0, 2.0, 1.3), kit.Opening(4.2, 1.0, 0.0, 2.1, "door")],
                [], [kit.Opening(1.2, 1.0, 2.2, 1.1), kit.Opening(4.8, 1.0, 2.2, 1.1)], []]
    frames = []
    with c2.slots_as(p, trim=roof):
        for i in range(4):
            frames.append(kit.wall_segment(p, corners[i], corners[(i + 1) % 4], 0.2, EAVE - 0.2, 0.32, openings[i]))
        kit.gable_roof(p, w, d, EAVE, PITCH, overhang=OVER, thickness=0.12, origin=(cx, cy))
    hd.band(p, outline, hd.string_profile(0.2, 0.09), wall, z=DECK + 0.05)
    hd.band(p, outline, hd.cornice_profile(0.32, 0.2), wall, z=EAVE - 0.32)
    for x in (x0 + 0.18, x1 - 0.18):
        for y in (y0, y1):
            hd.oblock(p, I4, (x, y + (0.04 if y == y1 else -0.04), (DECK + EAVE) / 2), (0.36, 0.1, EAVE - DECK - 0.3), wall, facet=True)
    for k, (m, length, slope) in enumerate(yp.gable_frames(w, d, EAVE, PITCH, OVER, 0.12, (cx, cy))):
        yp.slope_sheets(p, m, length - 0.1, slope - 0.04, roof, rng, sheet=1.05, pitch=0.21, lifted=(2,) if k else ())
    ridge = EAVE + d / 2 * math.tan(math.radians(PITCH))
    ft.tube(p, (x0 - OVER, cy, ridge + 0.17), (x1 + OVER, cy, ridge + 0.17), 0.1, roof, 8, soft=True)
    ft.lathe(p, [(0.0, ridge), (0.32, ridge), (0.2, ridge + 0.2), (0.2, ridge + 0.55), (0.34, ridge + 0.6), (0.0, ridge + 0.85)], roof, 10,
             center=(-1.2, cy, 0), soft=False)
    eave_z = EAVE - OVER * math.tan(math.radians(PITCH))
    for sign in (-1, 1):
        y = cy + sign * (d / 2 + OVER + 0.08)
        fx.gutter(p, (x0 - OVER, y, eave_z - 0.06), (x1 + OVER, y, eave_z - 0.06), roof)
    fx.downpipe(p, (x0 - 0.2, y0 - OVER - 0.08, eave_z - 0.1), (x0, y0 + 0.2), 0.0, (-1, 0), roof)
    fx.downpipe(p, (x1 + 0.2, y1 + OVER + 0.08, eave_z - 0.1), (x1, y1 - 0.35), 0.0, (1, 0), roof)
    fm, em, bm, wm = frames
    fx.wall_lamp(p, fm, 5.15, 2.35, roof)
    fx.sign_blank(p, fm, 4.2, 2.85, 0.8, 0.5, roof, roof)
    hd.oblock(p, fm @ yp.at(4.2, 0.15, 2.85) @ ft.place((0, 0, 0), 0, math.radians(45)), (0, 0, 0), (0.24, 0.03, 0.24), trim, facet=True)
    fx.louver(p, bm, 3.0, 3.0, 1.0, 0.55, roof)
    fx.louver(p, wm, 0.8, 3.1, 0.8, 0.5, roof)
    # 东山墙吊装门（吊梁下）：钢框 + 两扇钢板门 + 外挑小平台（避开下方出水管）。
    hz = 2.95
    for s in (-1, 1):
        hd.oblock(p, em, (1.6 + s * 0.7, 0.05, hz), (0.08, 0.1, 1.38), roof, facet=True)
        hd.oblock(p, em, (1.6 + s * 0.34, 0.04, hz), (0.66, 0.06, 1.3), roof)
        hd.oblock(p, em, (1.6 + s * 0.34, 0.08, hz), (0.5, 0.03, 0.06), roof, facet=True)
    hd.oblock(p, em, (1.6, 0.05, hz + 0.7), (1.5, 0.1, 0.08), roof, facet=True)
    hd.oblock(p, em, (1.6, 0.3, hz - 0.73), (1.5, 0.6, 0.08), roof, facet=True)
    for s in (-1, 1):
        member(p, em @ Vector((1.6 + s * 0.7, 0.58, hz - 0.77)), em @ Vector((1.6 + s * 0.7, 0.02, hz - 1.2)), 0.05, 0.05, roof)


# ---------------------------------------------------------------------------
# 水管与泵组
# ---------------------------------------------------------------------------

def intake(p):
    """进水总管：堤面混凝土护口 → 立管 → 过滤器鼓包 → 闸阀 → 管墩 → 泵房西墙；西墙水位标尺板与静水管。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    x0 = HALL[0]
    hd.oblock(p, I4, (-6.15, AXIS_Y, DECK + 0.1), (0.9, 0.9, 0.2), wall)
    fx.pipe(p, [(-6.15, AXIS_Y, DECK + 0.05), (-6.15, AXIS_Y, 1.9), (x0 + 0.05, AXIS_Y, 1.9)], 0.27, trim, bend=0.6)
    ft.lathe(p, [(0.0, 0.0), (0.3, 0.0), (0.4, 0.1), (0.42, 0.35), (0.38, 0.5), (0.3, 0.55), (0.0, 0.55)], trim, 12,
             matrix=dk.axis((-4.45, AXIS_Y, 1.9), (1, 0, 0)), soft=True)
    ft.lathe(p, [(0.0, 0.0), (0.14, 0.0), (0.14, 0.12), (0.0, 0.12)], trim, 8, center=(-4.18, AXIS_Y, 2.3), soft=False)
    fx.valve(p, (-5.2, AXIS_Y, 1.9), (0, 0, 1), 0.27, trim)
    hd.oblock(p, I4, (-3.33, AXIS_Y, 0.81), (0.3, 0.6, 1.62), wall)
    hd.oblock(p, I4, (-3.33, AXIS_Y, 1.645), (0.26, 0.5, 0.05), roof, facet=True)
    yp.gauge(p, (-5.6, AXIS_Y, 2.17), (0, -1, 0), trim, stem=0.25, r=0.1)
    # 水位标尺板：双立柱 + 无字刻度板（长短刻度条）+ 浮子指针 + 静水管。
    bx, by = -6.0, -2.2
    for s in (-1, 1):
        hd.oblock(p, I4, (bx + s * 0.32, by + 0.06, DECK + 1.1), (0.08, 0.08, 2.2), roof, facet=True)
    hd.oblock(p, I4, (bx, by, DECK + 1.15), (0.5, 0.05, 1.9), roof)
    for k in range(13):
        long = k % 4 == 0
        hd.oblock(p, I4, (bx - 0.12 + (0.04 if not long else 0.0), by - 0.035, DECK + 0.35 + k * 0.13), (0.2 if long else 0.12, 0.02, 0.03),
                  wall, facet=True)
    hd.oblock(p, I4, (bx + 0.12, by - 0.04, DECK + 1.05), (0.16, 0.03, 0.06), trim, facet=True)
    ft.tube(p, (bx + 0.42, by + 0.05, DECK), (bx + 0.42, by + 0.05, DECK + 2.0), 0.06, trim, 8)
    ft.lathe(p, [(0.0, DECK + 2.0), (0.09, DECK + 2.0), (0.09, DECK + 2.08), (0.0, DECK + 2.08)], trim, 8, center=(bx + 0.42, by + 0.05, 0),
             soft=False)


def booster(p):
    """室外增压泵组：混凝土基础 + 蜗壳（轴向进水、顶部出水）+ 联轴器护罩 + 带散热筋的电机与接线盒 + 飞轮 + 轴承座；
    出水立管经闸阀、止回阀折回堤下。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    x1 = HALL[1]
    hd.oblock(p, I4, (5.35, AXIS_Y, DECK + 0.15), (2.6, 1.2, 0.3), wall)
    base = DECK + 0.3
    fx.pipe(p, [(x1 - 0.05, AXIS_Y, SHAFT), (4.3, AXIS_Y, SHAFT)], 0.2, trim)
    vol = dk.axis((4.3, AXIS_Y, SHAFT), (1, 0, 0))
    ft.lathe(p, [(0.0, 0.0), (0.22, 0.0), (0.3, 0.06), (0.44, 0.1), (0.47, 0.25), (0.44, 0.4), (0.25, 0.45), (0.0, 0.45)], trim, 14,
             matrix=vol, soft=True)
    hd.oblock(p, I4, (4.52, AXIS_Y, (base + SHAFT - 0.3) / 2), (0.36, 0.5, SHAFT - 0.3 - base), trim)
    fx.pipe(p, [(4.52, AXIS_Y, SHAFT + 0.4), (4.52, AXIS_Y, 2.75), (4.52, 2.05, 2.75), (4.52, 2.05, DECK + 0.05)], 0.17, trim)
    fx.valve(p, (4.52, 1.35, 2.75), (0, 0, 1), 0.17, trim)
    ft.lathe(p, [(0.0, 0.0), (0.22, 0.0), (0.27, 0.15), (0.27, 0.32), (0.22, 0.45), (0.0, 0.45)], trim, 10,
             matrix=dk.axis((4.52, 2.05, 1.6), (0, 0, 1)), soft=True)
    yp.gauge(p, (4.52 + 0.15, AXIS_Y, 2.55), (1, 0, 0), trim, stem=0.12, r=0.1, up=(1, 0, 0))
    hd.oblock(p, I4, (4.52, 2.05, DECK + 0.1), (0.6, 0.6, 0.2), wall)
    ft.tube(p, (4.75, AXIS_Y, SHAFT), (5.1, AXIS_Y, SHAFT), 0.06, roof, 8, soft=False)
    hd.oblock(p, I4, (4.92, AXIS_Y, SHAFT - 0.05), (0.34, 0.36, 0.3), roof)
    mot = dk.axis((5.05, AXIS_Y, SHAFT), (1, 0, 0))
    ft.lathe(p, [(0.0, 0.0), (0.26, 0.0), (0.33, 0.08), (0.35, 0.16), (0.35, 0.8), (0.33, 0.88), (0.24, 0.95), (0.0, 0.95)], roof, 14,
             matrix=mot, soft=True)
    for k in range(6):
        ft.lathe(p, [(0.33, 0.0), (0.4, 0.0), (0.4, 0.035), (0.33, 0.035)], roof, 14, matrix=mot @ ft.place((0, 0, 0.2 + k * 0.1)),
                 soft=False, loop=True)
    hd.oblock(p, I4, (5.5, AXIS_Y, SHAFT + 0.42), (0.28, 0.22, 0.16), roof)
    for s in (-1, 1):
        hd.oblock(p, I4, (5.5, AXIS_Y + s * 0.26, (base + SHAFT - 0.2) / 2), (0.7, 0.1, SHAFT - 0.2 - base), roof, facet=True)
    ft.tube(p, (6.0, AXIS_Y, SHAFT), (6.55, AXIS_Y, SHAFT), 0.05, roof, 8, soft=False)
    fly = dk.axis((6.2, AXIS_Y, SHAFT), (1, 0, 0))
    ft.lathe(p, [(0.0, -0.1), (0.12, -0.1), (0.12, -0.03), (0.46, -0.03), (0.46, -0.07), (0.56, -0.07), (0.56, 0.07), (0.46, 0.07),
                 (0.46, 0.03), (0.12, 0.03), (0.12, 0.1), (0.0, 0.1)], roof, 18, matrix=fly, soft=False)
    hd.oblock(p, I4, (6.5, AXIS_Y, (base + SHAFT + 0.1) / 2), (0.18, 0.32, SHAFT + 0.1 - base), roof)
    c2.cable(p, c2.catenary((x1 + 0.02, AXIS_Y + 0.9, 3.0), (5.5, AXIS_Y, SHAFT + 0.5), 0.2, 5), 0.018, roof)


def gantry(p):
    """门式吊梁：工字钢自东山墙内伸出，端部 A 字架（双腿、横撑、底板），小车与手拉葫芦停在电机正上方。"""
    wall, roof = p.wall, p.roof
    zb = 4.1
    yp.ibeam(p, (HALL[1] - 0.6, AXIS_Y, zb), (6.95, AXIS_Y, zb), 0.26, 0.14, roof)
    ax = 6.6
    for s in (-1, 1):
        member(p, (ax, AXIS_Y + s * 1.4, DECK + 0.04), (ax, AXIS_Y + s * 0.08, zb - 0.13), 0.12, 0.12, roof, up=(1, 0, 0), facet=False)
        hd.oblock(p, I4, (ax, AXIS_Y + s * 1.4, DECK + 0.03), (0.34, 0.34, 0.06), roof, facet=True)
    member(p, (ax, AXIS_Y - 0.86, 2.3), (ax, AXIS_Y + 0.86, 2.3), 0.08, 0.08, roof, up=(1, 0, 0))
    hd.oblock(p, I4, (ax, AXIS_Y, zb - 0.2), (0.2, 0.3, 0.14), roof, facet=True)
    hd.oblock(p, I4, (6.92, AXIS_Y, zb), (0.03, 0.2, 0.32), roof, facet=True)
    hd.oblock(p, I4, (5.5, AXIS_Y, zb - 0.2), (0.32, 0.26, 0.12), roof, facet=True)
    yp.chain_hoist(p, (5.5, AXIS_Y, zb - 0.26), 1.0, roof)


def west_yard(p):
    """西侧堤面：小冷却水箱（四腿、人孔、溢流管）+ 入墙冷却水管 + 石砌排水明沟（箅子）与护坡吐水口。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    tx, ty, tz = -5.1, 1.75, DECK + 0.65
    ft.lathe(p, [(0.0, tz), (0.46, tz), (0.5, tz + 0.06), (0.5, tz + 1.0), (0.46, tz + 1.06), (0.2, tz + 1.12), (0.0, tz + 1.12)], trim,
             14, center=(tx, ty, 0), soft=True)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        q = (tx + 0.38 * math.cos(a), ty + 0.38 * math.sin(a))
        member(p, (q[0], q[1], DECK), (q[0], q[1], tz + 0.1), 0.07, 0.07, roof)
        hd.oblock(p, I4, (q[0], q[1], DECK + 0.03), (0.2, 0.2, 0.06), wall, facet=True)
    dk.ring(p, (tx, ty, tz + 0.55), (0, 0, 1), 0.51, 0.02, trim, 14, 4)
    ft.lathe(p, [(0.0, tz + 1.1), (0.16, tz + 1.1), (0.16, tz + 1.22), (0.0, tz + 1.22)], trim, 8, center=(tx + 0.15, ty, 0), soft=False)
    fx.pipe(p, [(tx + 0.3, ty - 0.2, tz + 0.05), (tx + 0.3, ty - 0.2, 1.45), (HALL[0] + 0.03, ty - 0.2, 1.45)], 0.05, trim)
    cx = -4.5
    fx.pipe(p, [(tx + 0.48, ty + 0.1, tz + 0.95), (cx, ty + 0.1, tz + 0.95), (cx, ty + 0.1, DECK + 0.12), (cx, ty - 0.55, DECK + 0.12)],
            0.035, trim, flanges=False)
    y0, y1 = -EDGE_Y - 0.12, ty - 0.5
    hd.oblock(p, I4, (cx, (y0 + y1) / 2, DECK + 0.02), (0.5, y1 - y0, 0.04), wall, facet=True)
    for s in (-1, 1):
        hd.oblock(p, I4, (cx + s * 0.2, (y0 + y1) / 2, DECK + 0.07), (0.1, y1 - y0, 0.1), wall)
    for k in range(int((y1 - y0) / 0.9)):
        yy = y0 + 0.5 + k * 0.9
        for j in range(3):
            hd.oblock(p, I4, (cx - 0.1 + j * 0.1, yy, DECK + 0.09), (0.03, 0.4, 0.03), roof, facet=True)
    hd.oblock(p, I4, (cx, y0 - 0.12, DECK - 0.05), (0.42, 0.3, 0.12), wall)


def front_deck(p, rng):
    """前堤面的生活痕迹：公用取水立管与石水槽（谷寻在此放水）+ 水桶、备用铜管垛、工具箱、阀门井盖、泵房门雨披。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    ty = -2.3
    hd.oblock(p, I4, (-2.6, ty, DECK + 0.22), (1.2, 0.5, 0.44), wall)
    hd.oblock(p, I4, (-2.6, ty, DECK + 0.4), (1.04, 0.34, 0.1), roof, facet=True)
    fx.pipe(p, [(-3.35, ty, DECK), (-3.35, ty, DECK + 1.15), (-2.95, ty, DECK + 1.15), (-2.95, ty, DECK + 0.85)], 0.045, trim, flanges=False)
    dk.handwheel(p, (-3.35, ty - 0.12, DECK + 0.9), (0, -1, 0), 0.11, trim)
    ft.tube(p, (-3.35, ty, DECK + 0.9), (-3.35, ty - 0.12, DECK + 0.9), 0.015, trim, 5, soft=False)
    for k, (x, y) in enumerate(((-1.75, -2.4), (-1.4, -2.2))):
        ft.lathe(p, [(0.0, DECK), (0.13, DECK), (0.17, DECK + 0.34), (0.15, DECK + 0.34), (0.11, DECK + 0.04), (0.0, DECK + 0.04)], roof, 10,
                 center=(x, y, 0), soft=True)
        ft.sweep(p, [Vector((x - 0.16, y, DECK + 0.33)), Vector((x, y, DECK + 0.48 - 0.1 * k)), Vector((x + 0.16, y, DECK + 0.33))], 0.008,
                 roof, 4, soft=False)
    for x in (-0.7, 0.9):
        hd.oblock(p, I4, (x, -2.25, DECK + 0.06), (0.16, 0.7, 0.12), wall, facet=True)
    for k, (dy, dz) in enumerate(((-0.17, 0.0), (0.17, 0.0), (0.0, 0.27))):
        y, z = -2.25 + dy, DECK + 0.26 + dz
        ft.tube(p, (-1.05 + 0.1 * k, y, z), (1.3 + 0.1 * k, y, z), 0.14, trim, 8)
        for x in (-1.05 + 0.1 * k, 1.3 + 0.1 * k):
            ft.tube(p, (x - 0.02, y, z), (x + 0.04, y, z), 0.2, trim, 10, soft=False)
    bx = 2.55
    hd.oblock(p, I4, (bx, -2.3, DECK + 0.24), (0.9, 0.45, 0.48), roof)
    hd.oblock(p, I4, (bx, -2.3, DECK + 0.5), (0.94, 0.49, 0.05), roof, facet=True)
    for s in (-1, 1):
        hd.oblock(p, I4, (bx + s * 0.47, -2.3, DECK + 0.38), (0.04, 0.16, 0.04), roof, facet=True)
    hd.oblock(p, I4, (bx, -2.535, DECK + 0.4), (0.08, 0.03, 0.1), trim, facet=True)
    ft.lathe(p, [(0.0, DECK), (0.42, DECK), (0.42, DECK + 0.04), (0.36, DECK + 0.06), (0.0, DECK + 0.06)], roof, 14, center=(5.4, -1.2, 0),
             soft=False)
    hd.oblock(p, I4, (5.4, -1.2, DECK + 0.07), (0.3, 0.04, 0.02), roof, facet=True)
    fm = hd.wall_frame((HALL[0], HALL[2]), (HALL[1], HALL[2]))
    hd.oblock(p, fm, (4.2, 0.28, 2.6), (1.4, 0.56, 0.09), wall)
    for s in (-1, 1):
        member(p, fm @ Vector((4.2 + s * 0.6, 0.02, 2.3)), fm @ Vector((4.2 + s * 0.6, 0.5, 2.55)), 0.05, 0.05, roof)
