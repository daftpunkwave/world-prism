"""档案室的两翼与附属：收发间与装卸台（右前）、锅炉/除湿间与铜管线（右后）、装订间（左后单坡）、晒图棚（左前）。

核心职责：给书库塔与阅览厅补上“档案是怎么运转的”：右翼收发间地坪与装卸台同高（1 米），宽板门、木雨棚与滑轮吊钩、
          台上档案木箱与手推车；锅炉/除湿间平顶带女儿墙、砖石烟囱（挂点 smoke.0）、屋面两台除湿机组（百叶、排汽口挂点
          steam.0）与通往书库塔和收发间的铜管（法兰、阀门、墙托）；装订间单坡铜顶、炉管（挂点 smoke.1）、侧墙柴垛与木梯；
          晒图棚靠阅览厅山墙搭建，木柱斜撑、铜皮单坡顶，棚下两排晒图架挂满图板，另有一张摊图长桌。
交互契约：各函数把几何写入同一 Piece；槽由调用方传入（stone 石块 / copper 铜绿铜 / wood 木）；平面坐标与
          buildings_hd_archive 的书库塔（x ±4.5，y 1–10）和阅览厅（x ±6.5，y −7.5–1）咬合。
约束与禁忌：几何 z ≥ 0、|x|,|y| ≤ 11.25；不写文字；随机数只用调用方的固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_stonework import Rect, box, crate, member, rect_wall, shed_roof
from frontier_kit import UP


def _gable_infill(p, a, b, z0: float, z_a: float, z_b: float, t: float, slot: str):
    """单坡房前后墙顶的斜三角补墙：a→b 墙线（外法线朝左手外侧），墙顶由 z0 升到 a 端 z_a、b 端 z_b。"""
    m = hd.wall_frame(a, b, 0.0)
    length = (Vector(b) - Vector(a)).length
    hd.prism(p, m, [(0.0, z0), (length, z0), (length, z_b), (0.0, z_a)], -t, 0.0, slot, facet=False)


# ---------------------------------------------------------------------------
# 收发间与装卸台
# ---------------------------------------------------------------------------

def receiving_wing(p, stone, copper, wood, rng: random.Random):
    x0, x1, y0, y1, floor, top, z_hi = 6.5, 10.9, -3.0, 7.0, 1.0, 5.0, 6.3
    box(p, ((x0 + x1) / 2, (y0 + y1) / 2, floor / 2), (x1 - x0 - 0.1, y1 - y0 - 0.1, floor), stone, facet=False)
    hd.band(p, hd.outline_rect(x1 - x0, y1 - y0, ((x0 + x1) / 2, (y0 + y1) / 2)), hd.plinth_profile(floor, 0.12), stone)
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    h = top - floor
    front = rect_wall(p, c[0], c[1], floor, h, 0.4, [Rect(2.4, 2.4, 0.0, 2.7, "door")], stone, wood, stone)
    rect_wall(p, c[1], c[2], floor, h, 0.4, [Rect(o, 1.0, 1.0, 1.6, shutters=k == 1) for k, o in enumerate((1.6, 4.1, 6.6, 9.0))],
              stone, wood, stone)
    rect_wall(p, c[2], c[3], floor, h, 0.4, [], stone, wood, stone)
    rect_wall(p, c[3], c[0], floor, h, 0.4, [Rect(1.5, 1.0, 1.0, 1.6), Rect(3.8, 1.0, 0.0, 2.2, "door")], stone, wood, stone)
    _gable_infill(p, c[0], c[1], top, z_hi, top + 0.12, 0.4, stone)
    _gable_infill(p, c[2], c[3], top, top + 0.12, z_hi, 0.4, stone)
    box(p, (x0 + 0.2, (y0 + y1) / 2, (top + z_hi) / 2), (0.4, y1 - y0, z_hi - top), stone, facet=False)
    shed_roof(p, (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2), y1 - y0, z_hi + 0.15, top + 0.25, copper, wood, overhang=0.3)
    eave_z = top + 0.25 - 0.3 * (z_hi - top) / (x1 - x0)
    fx.gutter(p, (x1 + 0.28, y0 - 0.3, eave_z - 0.12), (x1 + 0.28, y1 + 0.3, eave_z - 0.12), copper)
    fx.downpipe(p, (x1 + 0.28, y0 + 0.25, eave_z - 0.15), (x1, y0 + 0.25), floor + 0.02, (1, 0), copper, standoff=0.14)
    fx.wall_lamp(p, front, 0.55, 2.9, copper, reach=0.38)
    fx.sign_blank(p, front, 2.4, 3.35, 1.4, 0.36, wood, copper, standoff=0.05)
    # 装卸台：石台、木护舷、端部台阶；木柱铜皮雨棚、椽子；滑轮吊钩。
    dy0 = -5.5
    box(p, ((x0 + 0.2 + x1) / 2, (dy0 + y0) / 2, floor / 2), (x1 - x0 - 0.2, y0 - dy0, floor), stone, facet=False)
    box(p, ((x0 + 0.2 + x1) / 2 + 0.6, dy0 - 0.08, floor - 0.16), (x1 - x0 - 1.4, 0.16, 0.22), wood)
    for x in (8.6, 9.9):
        box(p, (x, dy0 - 0.17, floor - 0.42), (0.36, 0.14, 0.3), wood)
    hd.stairs(p, (7.45, dy0 - 1.4, 0.0), 0.0, 1.1, 5, 0.2, 0.28, stone)
    posts = (7.05, 8.95, 10.7)
    for x in posts:
        box(p, (x, dy0 + 0.22, floor + 0.05), (0.32, 0.32, 0.1), stone)
        box(p, (x, dy0 + 0.22, (floor + 4.0) / 2), (0.2, 0.2, 4.0 - floor), wood)
    box(p, ((posts[0] + posts[-1]) / 2, dy0 + 0.22, 4.1), (posts[-1] - posts[0] + 0.5, 0.22, 0.22), wood)
    for x in posts:
        for s in (-1, 1):
            if posts[0] <= x + s * 0.55 <= posts[-1]:
                member(p, (x, dy0 + 0.22, 3.45), (x + s * 0.55, dy0 + 0.22, 4.0), 0.1, 0.1, wood)
    for x in (7.0, 8.2, 9.4, 10.6):
        member(p, (x, y0, 4.55), (x, dy0 + 0.05, 4.2), 0.08, 0.14, wood, up=(1, 0, 0))
    shed_roof(p, ((x0 + x1) / 2 + 0.1, y0), ((x0 + x1) / 2 + 0.1, dy0 + 0.22), x1 - x0 - 0.2, 4.72, 4.27, copper, wood, overhang=0.28)
    hook_x = 8.9
    member(p, (hook_x, y0, 3.95), (hook_x, -4.75, 3.95), 0.14, 0.18, wood)
    ft.lathe(p, [(0.0, -0.03), (0.16, -0.03), (0.16, 0.03), (0.0, 0.03)], copper, 12, matrix=dk.axis((hook_x, -4.6, 3.72), (1, 0, 0)),
             soft=False)
    ft.tube(p, (hook_x, -4.6, 3.86), (hook_x, -4.6, 3.8), 0.02, copper, 4)
    for dx in (-0.03, 0.03):
        ft.tube(p, (hook_x + dx, -4.44, 3.72), (hook_x + dx, -4.44, 2.3), 0.012, wood, 4, soft=False)
    ft.sweep(p, ft.curve([(hook_x, -4.44, 2.3), (hook_x, -4.44, 2.12), (hook_x, -4.3, 2.08), (hook_x, -4.26, 2.2)], 2), 0.025, copper, 5)
    # 台上档案箱、手推车；台下两只箱子。
    for x, y, z, size, yaw in ((10.15, -4.25, floor, (0.8, 0.6, 0.55), 0.05), (10.15, -4.2, floor + 0.55, (0.62, 0.48, 0.45), -0.12),
                               (9.3, -3.75, floor, (0.7, 0.55, 0.5), 0.2), (7.9, -6.4, 0.0, (0.7, 0.55, 0.5), -0.3)):
        crate(p, x, y, z, size, yaw, wood, copper)
    cart = Matrix.Translation((7.95, -4.4, floor + 0.38)) @ Matrix.Rotation(0.35, 4, "Z")
    hd.oblock(p, cart, (0, 0, 0), (1.1, 0.62, 0.06), wood)
    for s in (-1, 1):
        hd.oblock(p, cart, (0, s * 0.3, 0.12), (1.1, 0.04, 0.2), wood, facet=True)
        ft.lathe(p, [(0.0, -0.03), (0.2, -0.03), (0.2, 0.03), (0.0, 0.03)], copper, 10,
                 matrix=cart @ dk.axis((0.2, s * 0.36, -0.18), (0, s, 0)), soft=False)
        ft.tube(p, cart @ Vector((-0.55, s * 0.26, 0.05)), cart @ Vector((-1.05, s * 0.26, 0.42)), 0.022, wood, 5)


# ---------------------------------------------------------------------------
# 锅炉/除湿间与铜管线
# ---------------------------------------------------------------------------

def boiler_annex(p, stone, copper, wood, rng: random.Random):
    x0, x1, y0, y1, top = 4.5, 9.8, 7.0, 10.9, 4.4
    hd.band(p, hd.outline_rect(x1 - x0, y1 - y0, ((x0 + x1) / 2, (y0 + y1) / 2)), hd.plinth_profile(0.5, 0.1), stone)
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    rect_wall(p, c[0], c[1], 0.0, top, 0.4, [Rect(1.0, 1.0, 0.2, 2.1, "door")], stone, wood, stone)
    rect_wall(p, c[1], c[2], 0.0, top, 0.4, [Rect(1.9, 1.2, 1.5, 1.4)], stone, wood, stone)
    back = rect_wall(p, c[2], c[3], 0.0, top, 0.4, [Rect(1.4, 1.1, 1.5, 1.4), Rect(3.8, 1.1, 1.5, 1.4, "blind")], stone, wood, stone)
    box(p, ((x0 + x1) / 2, (y0 + y1) / 2, top - 0.1), (x1 - x0 - 0.2, y1 - y0 - 0.2, 0.2), copper)
    hd.band(p, hd.outline_rect(x1 - x0, y1 - y0, ((x0 + x1) / 2, (y0 + y1) / 2)), [(-0.3, 0.0), (0.05, 0.0), (0.05, 0.55), (-0.3, 0.55)],
            stone, z=top)
    hd.band(p, hd.outline_rect(x1 - x0, y1 - y0, ((x0 + x1) / 2, (y0 + y1) / 2)), [(-0.34, 0.0), (0.09, 0.0), (0.09, 0.06), (-0.34, 0.06)],
            copper, z=top + 0.55)
    fx.louver(p, back, 3.8, 3.68, 0.9, 0.55, copper, slat=0.12)
    sx, sy, stop = 8.75, 9.85, 13.6
    fx.stack(p, sx, sy, top, stop, 0.5, 0.36, stone, copper, bands=4, segments=12)
    p.socket("socket.smoke.0", (sx, sy, stop + 0.1))
    # 屋面两台除湿机组：铜壳、正面百叶、顶部排汽管与防雨帽。
    for k, (ux, uy) in enumerate(((6.1, 8.2), (7.6, 8.2))):
        box(p, (ux, uy, top + 0.55), (1.15, 0.85, 1.1), copper, facet=False)
        fx.louver(p, Matrix.Translation((ux, uy - 0.43, 0)), 0.0, top + 0.55, 0.85, 0.7, copper, slat=0.1, depth=0.06)
        box(p, (ux, uy, top + 1.13), (1.25, 0.95, 0.06), copper)
        if k == 1:
            ft.tube(p, (ux + 0.3, uy + 0.15, top + 1.1), (ux + 0.3, uy + 0.15, top + 1.9), 0.09, copper, 10)
            ft.lathe(p, [(0.0, top + 1.95), (0.2, top + 1.95), (0.2, top + 1.98), (0.0, top + 2.12)], copper, 10,
                     center=(ux + 0.3, uy + 0.15, 0), soft=False)
            p.socket("socket.steam.0", (ux + 0.3, uy + 0.15, top + 1.95))
    # 铜管：机组 → 书库塔右墙（上层）；机组 → 沿收发间左墙走廊 → 入收发间；书库塔右墙一根冷凝水下水管。
    fx.pipe(p, [(6.1, 8.62, top + 0.8), (6.1, 9.3, top + 0.8), (6.1, 9.3, 6.4), (4.5, 9.3, 6.4)], 0.11, copper)
    fx.valve(p, (6.1, 9.3, top + 1.4), (1, 0, 0), 0.11, copper)
    fx.pipe(p, [(5.55, 8.2, top + 0.4), (5.0, 8.2, top + 0.4), (5.0, 7.0, top + 0.4), (5.0, 2.4, top + 0.4), (6.5, 2.4, top + 0.4)],
            0.09, copper)
    fx.pipe(p, [(4.68, 6.8, 6.3), (4.68, 6.8, 1.6), (4.95, 6.8, 1.2), (4.95, 6.8, 0.2)], 0.05, copper, flanges=False)
    for y in (6.2, 4.3):
        member(p, (4.5, y, top + 0.4), (5.12, y, top + 0.4), 0.06, 0.1, copper)
        member(p, (5.12, y, top + 0.28), (5.12, y, top + 0.52), 0.06, 0.06, copper)
    fx.valve(p, (5.0, 4.9, top + 0.4), (0, 0, 1), 0.09, copper)
    # 后墙下：煤堆木挡板与一只铁桶。
    box(p, (6.4, y1 + 0.18, 0.35), (1.6, 0.06, 0.7), wood)
    dk.drum(p, (x1 + 0.4, 9.2, 0.0), copper)


# ---------------------------------------------------------------------------
# 装订间（左后单坡）
# ---------------------------------------------------------------------------

def bindery(p, stone, copper, wood, rng: random.Random):
    x0, x1, y0, y1, top, z_hi = -8.8, -4.5, 2.0, 9.6, 4.0, 5.6
    hd.band(p, hd.outline_rect(x1 - x0, y1 - y0, ((x0 + x1) / 2, (y0 + y1) / 2)), hd.plinth_profile(0.5, 0.1), stone)
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    front = rect_wall(p, c[0], c[1], 0.0, top, 0.4, [Rect(1.2, 1.1, 1.0, 1.5), Rect(3.0, 1.0, 0.15, 2.1, "door")], stone, wood, stone)
    rect_wall(p, c[2], c[3], 0.0, top, 0.4, [Rect(2.2, 1.1, 1.0, 1.5)], stone, wood, stone)
    rect_wall(p, c[3], c[0], 0.0, top, 0.4, [Rect(offset, 1.1, 1.0, 1.5, shutters=has_shutters)
                                                   for offset, has_shutters in ((1.6, False), (3.8, True), (6.0, False))],
              stone, wood, stone)
    _gable_infill(p, c[0], c[1], top, top + 0.1, z_hi, 0.4, stone)
    _gable_infill(p, c[2], c[3], top, z_hi, top + 0.1, 0.4, stone)
    shed_roof(p, (x1, (y0 + y1) / 2), (x0, (y0 + y1) / 2), y1 - y0, z_hi + 0.15, top + 0.25, copper, wood, overhang=0.3)
    eave_z = top + 0.25 - 0.3 * (z_hi - top) / (x1 - x0)
    fx.gutter(p, (x0 - 0.28, y0 - 0.3, eave_z - 0.12), (x0 - 0.28, y1 + 0.3, eave_z - 0.12), copper)
    fx.downpipe(p, (x0 - 0.28, y1 - 0.3, eave_z - 0.15), (x0, y1 - 0.3), 0.02, (-1, 0), copper, standoff=0.14)
    fx.wall_lamp(p, front, 3.0 + 0.85, 2.4, copper, reach=0.35)
    # 炉管（装订间的胶锅与取暖炉）。
    px, py = -7.4, 7.6
    zr = top + 0.25 + (px - x0) / (x1 - x0) * (z_hi - top) + 0.1
    ft.tube(p, (px, py, zr - 0.5), (px, py, zr + 1.5), 0.08, copper, 10)
    ft.lathe(p, [(0.0, zr - 0.05), (0.2, zr - 0.05), (0.1, zr + 0.18), (0.0, zr + 0.18)], copper, 10, center=(px, py, 0), soft=False)
    ft.lathe(p, [(0.0, zr + 1.55), (0.22, zr + 1.55), (0.22, zr + 1.58), (0.0, zr + 1.72)], copper, 10, center=(px, py, 0), soft=False)
    for k in range(3):
        a = 2 * math.pi * k / 3
        q = Vector((px + math.cos(a) * 0.07, py + math.sin(a) * 0.07, zr + 1.48))
        ft.tube(p, q, q + Vector((math.cos(a) * 0.08, math.sin(a) * 0.08, 0.09)), 0.01, copper, 4, soft=False)
    p.soot_points.append((px, py, zr + 1.65))
    p.socket("socket.smoke.1", (px, py, zr + 1.6))
    # 侧墙柴垛与靠墙木梯。
    dk.log_stack(p, (x0 - 0.45, 6.9, 0.012), 0.0, 0.9, 3, 5, 0.1, wood, rng)
    dk.ladder(p, (x0 - 0.75, 4.9, 0.03), (x0 - 0.12, 4.9, top + 0.25), (0, 1, 0), wood, 0.46, 0.3, 0.026)


# ---------------------------------------------------------------------------
# 晒图棚（左前，靠阅览厅山墙）
# ---------------------------------------------------------------------------

def drying_shed(p, stone, copper, wood, rng: random.Random):
    x_wall, x_post, y0, y1, z_hi, z_lo = -6.5, -10.55, -7.2, 1.6, 4.0, 2.9
    posts = (-6.9, -4.15, -1.4, 1.3)
    for y in posts:
        box(p, (x_post, y, 0.09), (0.36, 0.36, 0.18), stone)
        box(p, (x_post, y, (z_lo + 0.18) / 2), (0.2, 0.2, z_lo - 0.18), wood)
    box(p, (x_post, (y0 + y1) / 2, z_lo + 0.1), (0.24, y1 - y0, 0.22), wood)
    for k in range(len(posts) - 1):
        for ya, yb in ((posts[k], posts[k] + 0.7), (posts[k + 1], posts[k + 1] - 0.7)):
            member(p, (x_post, ya, z_lo - 0.6), (x_post, yb, z_lo), 0.1, 0.1, wood)
    box(p, (x_wall - 0.1, (y0 + y1) / 2, z_hi - 0.18), (0.2, y1 - y0, 0.22), wood)
    for k in range(6):
        y = y0 + 0.3 + (y1 - y0 - 0.6) * k / 5
        member(p, (x_wall - 0.1, y, z_hi - 0.05), (x_post - 0.2, y, z_lo + 0.14), 0.08, 0.16, wood, up=(0, 1, 0))
    shed_roof(p, (x_wall, (y0 + y1) / 2), (x_post, (y0 + y1) / 2), y1 - y0, z_hi + 0.12, z_lo + 0.3, copper, wood, overhang=0.32)
    # 晒图架两排：端柱、顶梁、两道横杆，横杆下夹挂图板（略有偏转）。
    for rx in (-9.55, -8.15):
        ry0, ry1 = y0 + 0.6, y1 - 0.8
        for y in (ry0, ry1):
            box(p, (rx, y, 1.2), (0.1, 0.1, 2.4), wood)
            box(p, (rx, y, 0.04), (0.6, 0.1, 0.08), wood)
        box(p, (rx, (ry0 + ry1) / 2, 2.42), (0.1, ry1 - ry0 + 0.1, 0.06), wood)
        for z in (1.25, 2.15):
            ft.tube(p, (rx, ry0, z), (rx, ry1, z), 0.018, copper, 5, soft=False)
            n = int((ry1 - ry0) / 0.82)
            for i in range(n):
                y = ry0 + 0.45 + i * (ry1 - ry0 - 0.9) / max(1, n - 1)
                if rng.random() < 0.15:
                    continue
                hd.oblock(p, ft.place((rx + 0.02, y, z - 0.32), rng.uniform(-0.04, 0.04), 0.0, rng.uniform(-0.06, 0.06)), (0, 0, 0),
                          (0.02, rng.uniform(0.55, 0.7), rng.uniform(0.5, 0.6)), wood, facet=True)
    # 摊图长桌：桌面、四腿、压图石与卷筒。
    tx, ty = -7.15, -3.2
    box(p, (tx, ty, 0.88), (0.85, 3.0, 0.06), wood)
    for dx in (-0.35, 0.35):
        for dy in (-1.35, 1.35):
            box(p, (tx + dx, ty + dy, 0.43), (0.07, 0.07, 0.86), wood)
    for dy, w in ((-0.9, 0.7), (0.4, 0.6)):
        box(p, (tx, ty + dy, 0.915), (0.7, w, 0.01), wood)
        box(p, (tx + 0.25, ty + dy + w / 2 - 0.08, 0.95), (0.12, 0.12, 0.07), stone)
    for k in range(3):
        ft.tube(p, (tx - 0.3 + k * 0.1, ty + 1.0, 0.95), (tx - 0.3 + k * 0.1, ty + 1.45, 0.95), 0.04, wood, 6)
