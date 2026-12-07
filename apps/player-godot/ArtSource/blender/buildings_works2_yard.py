"""边环废墟回收场：废料拼成的围栏圈出的料场、分拣棚、压扁车壳垛、管材垛、铁板垛、磁吊与切割架。

核心职责：三面围栏由立柱、横档与杂拼的瓦楞板/锈钢板组成（高低不齐、偶有缺口、顶上带刺铁丝外伸臂），正面为混凝土防撞墩
          + 两道铁丝与对开铁门（一扇向内敞开）；西北角单坡分拣棚（三格分拣仓：短管、板材、零碎件，分拣台与吊灯）；
          东北角四辆压扁车壳叠垛；西侧管材架上一垛开口钢管；西南铁板垛；中部偏东混凝土墩上的回转磁吊（转台、司机室、
          桁架吊臂、拉索、配重、电磁吸盘悬在待吊的卡车驾驶室残壳上方）；东南切割架（A 字架、手拉葫芦吊着发动机缸体、
          工作台、气瓶推车与胶管）；轮辋垛、油桶、散落碎铁与门口钠灯。
交互契约：salvage_yard() 返回 (对象, extra)；材质 wall(锈板)/roof(瓦楞)/trim(青灰涂装)/conc(混凝土) 四槽；
          socket.sparks.cut 为切割火花挂点。
约束与禁忌：占地 14.5 × 14.5 米内；车壳与零件不带品牌或可读文字；磁吊不做动画。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_works2_kit as bk
import dressing_kit as dk
import frontier_kit as ft
from buildings_works2_kit import done, ibeam, lamp, materials, pane, piece, roof_sheets
from frontier_kit import UP, Piece, place

F = 6.85  # 围栏线（外伸刺铁丝臂到 7.15）
FY = -6.92  # 正面防撞墩线
JERSEY = [(-0.3, 0.0), (0.3, 0.0), (0.3, 0.08), (0.12, 0.3), (0.08, 0.8), (-0.08, 0.8), (-0.12, 0.3), (-0.3, 0.08)]


def _fence_run(p: Piece, a, b, plate: str, tin: str, paint: str, rng: random.Random) -> None:
    """一段杂拼围栏：立柱 + 两道横档 + 每档随机挂瓦楞板或锈钢板（偶有缺口），柱顶外伸臂挂三道刺铁丝。"""
    a, b = Vector(a), Vector(b)
    along = (b - a).normalized()
    out = along.cross(UP)
    n = max(1, round((b - a).length / 2.0))
    posts = [a.lerp(b, i / n) for i in range(n + 1)]
    for q in posts:
        ft.tube(p, q - UP * 0.3, q + UP * 2.35, 0.05, paint, 6)
        ft.tube(p, q + UP * 2.3, q + UP * 2.62 + out * 0.3, 0.025, paint, 5)
    for z in (0.35, 1.75):
        ft.tube(p, posts[0] + UP * z - out * 0.05, posts[-1] + UP * z - out * 0.05, 0.03, paint, 6)
    for k in (0, 1, 2):
        dk.wire(p, posts[0] + UP * (2.4 + k * 0.1) + out * (0.1 + k * 0.1), posts[-1] + UP * (2.4 + k * 0.1) + out * (0.1 + k * 0.1),
                paint, 0.04, 0.007, 8)
    for q0, q1 in zip(posts[:-1], posts[1:]):
        roll = rng.random()
        width = (q1 - q0).length
        if roll < 0.08:
            continue
        if roll < 0.55:
            h = rng.uniform(1.8, 2.25)
            bk.sheets(p, q0 + UP * 0.05 + out * 0.02, along, UP, width, lambda t, h=h: [(0.0, h + rng.uniform(-0.12, 0.08))], tin, rng, 0.9,
                      tilt=0.02)
        else:
            x = 0.0
            while x < width - 0.2:
                w = min(width - x, rng.uniform(0.8, 1.5))
                h = rng.uniform(1.5, 2.2)
                c = q0 + along * (x + w / 2) + UP * (h / 2 + 0.05) + out * (0.04 + 0.03 * rng.random())
                dk.block(p, dk.frame3(c, along, UP) @ Matrix.Rotation(rng.uniform(-0.03, 0.03), 4, "Z"), (w + 0.08, h, 0.03), plate)
                x += w


def _car(p: Piece, at, yaw: float, plate: str, paint: str, rng: random.Random) -> None:
    """压扁的车壳：扭曲的车身板坯 + 压塌的驾驶室鼓包 + 压扁的轮辋 + 翘起的保险杠。"""
    m = place(at, yaw, rng.uniform(-0.03, 0.03), rng.uniform(-0.04, 0.04))
    L, W, H = 3.6, 1.7, 0.36
    corners = [m @ Vector((x * L / 2 + rng.uniform(-0.06, 0.06), y * W / 2 + rng.uniform(-0.05, 0.05), z * H + rng.uniform(-0.03, 0.03)))
               for z in (0, 1) for y in (-1, 1) for x in (-1, 1)]
    dk.hexa(p, corners, plate)
    cx = rng.uniform(-0.4, 0.3)
    cab = [m @ Vector((cx + x * (0.95 - 0.25 * z) + rng.uniform(-0.04, 0.04), y * (0.72 - 0.12 * z), H + z * 0.2 - 0.02))
           for z in (0, 1) for y in (-1, 1) for x in (-1, 1)]
    dk.hexa(p, cab, plate)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ft.lathe(p, [(0.0, -0.08), (0.3, -0.08), (0.3, 0.08), (0.0, 0.08)], plate, 10,
                     matrix=m @ Matrix.Translation((sx * 1.15, sy * 0.8, 0.18)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(0.55, 4, (0, 1, 0)),
                     soft=False)
        dk.block(p, m @ Matrix.Translation((sx * 1.83, 0, 0.18)) @ Matrix.Rotation(rng.uniform(-0.15, 0.15), 4, "Y"), (0.08, 1.75, 0.12), paint)


def _truck_cab(p: Piece, at, yaw: float, plate: str, paint: str, conc: str) -> None:
    """待吊的卡车驾驶室残壳：车门洞与窗洞、圆鼻引擎罩、翼子板，垫在两块混凝土块上。"""
    m = place(at, yaw)
    for y in (-0.55, 0.55):
        dk.block(p, m @ Matrix.Translation((0.0, y, 0.2)), (0.5, 0.4, 0.4), conc)
    dk.block(p, m @ Matrix.Translation((0.2, 0, 0.5)), (2.6, 1.7, 0.2), plate)
    for sy in (-1, 1):
        dk.block(p, m @ Matrix.Translation((0.55, sy * 0.83, 0.95)), (0.5, 0.04, 0.7), plate)
        dk.block(p, m @ Matrix.Translation((-0.38, sy * 0.83, 0.95)), (0.3, 0.04, 0.7), plate)
        for x in (-0.48, 0.25, 0.76):
            dk.block(p, m @ Matrix.Translation((x, sy * 0.8, 1.55)), (0.07, 0.07, 0.6), plate)
        ft.sweep(p, [m @ Vector((x, sy * 0.86, 0.45 + 0.35 * math.sin(math.pi * (x + 1.5) / 1.1))) for x in (-1.5, -1.2, -0.9, -0.55, -0.4)],
                 (0.025, 0.16), plate, 4, profile=[(1, 1), (-1, 1), (-1, -1), (1, -1)], normal_hint=UP)
    dk.block(p, m @ Matrix.Translation((0.82, 0, 1.0)), (0.05, 1.66, 0.85), plate)
    dk.block(p, m @ Matrix.Translation((0.15, 0, 1.88)), (1.4, 1.7, 0.06), plate)
    dk.block(p, m @ Matrix.Translation((-0.54, 0, 1.28)), (0.06, 1.62, 0.25), plate)
    dk.hexa(p, [m @ Vector(q) for q in ((-1.55, -0.62, 0.6), (-0.55, -0.66, 0.6), (-1.55, 0.62, 0.6), (-0.55, 0.66, 0.6),
                                        (-1.48, -0.42, 1.02), (-0.55, -0.5, 1.22), (-1.48, 0.42, 1.02), (-0.55, 0.5, 1.22))], paint)
    for k in range(5):
        dk.block(p, m @ Matrix.Translation((-1.57, -0.36 + k * 0.18, 0.8)), (0.04, 0.06, 0.34), plate, facet=True)


def _crane(p: Piece, paint: str, conc: str, plate: str, rng: random.Random) -> Vector:
    c = Vector((3.0, 0.8, 0.0))
    dk.frustum(p, (c.x, c.y), (2.2, 2.2), (1.7, 1.7), -0.1, 0.7, conc)
    ft.lathe(p, [(0.0, 0.7), (0.8, 0.7), (0.8, 0.95), (0.0, 0.95)], paint, 18, c, soft=False)
    tip = Vector((-1.0, -1.65, 6.9))
    d = Vector((tip.x - c.x, tip.y - c.y, 0)).normalized()
    side = d.cross(UP)
    yaw = math.atan2(d.y, d.x)
    dk.plank(p, c + Vector((0, 0, 1.6)), (1.8, 1.4, 1.3), paint, yaw)
    dk.plank(p, c + Vector((0, 0, 2.32)), (1.95, 1.55, 0.12), paint, yaw)
    cab = c + d * 0.55 + side * 0.45 + UP * 1.75
    pane(p, place(cab + d * 0.36, yaw), (0.02, 0.6, 0.6), paint)
    pane(p, place(cab + side * 0.36, yaw), (0.6, 0.02, 0.5), paint)
    dk.plank(p, c - d * 1.25 + UP * 1.6, (1.0, 1.2, 1.0), conc, yaw)
    head = c - d * 0.3 + UP * 5.3
    for s in (-1, 1):
        dk.bar(p, c + side * s * 0.5 - d * 0.6 + UP * 2.35, head + side * s * 0.12, paint, 0.16, 0.12, side)
    foot = c + d * 0.6 + UP * 2.45
    for s in (-1, 1):
        for zoff in (0.0, 0.45):
            a = foot + side * s * 0.28 + UP * zoff
            ft.tube(p, a, tip + side * s * 0.08 + UP * zoff * 0.25, 0.04, paint, 6)
        n = 8
        for k in range(n):
            q0 = foot.lerp(tip, k / n) + side * s * (0.28 - 0.2 * k / n)
            q1 = foot.lerp(tip, (k + 1) / n) + side * s * (0.28 - 0.2 * (k + 1) / n)
            lo, hi = (q0, q1 + UP * (0.45 - 0.34 * (k + 1) / n)) if k % 2 else (q0 + UP * (0.45 - 0.34 * k / n), q1)
            ft.tube(p, lo, hi, 0.022, paint, 4)
    for t in (0.25, 0.55, 0.85):
        q = foot.lerp(tip, t)
        ft.tube(p, q - side * 0.26, q + side * 0.26, 0.02, paint, 4)
    for s in (-1, 1):
        ft.tube(p, head + side * s * 0.12, tip + side * s * 0.06 + UP * 0.12, 0.014, paint, 4)
        ft.tube(p, head + side * s * 0.12, c - d * 1.25 + side * s * 0.4 + UP * 2.1, 0.014, paint, 4)
    dk.plank(p, head, (0.4, 0.5, 0.35), paint, yaw)
    lamp(p, head + d * 0.3 + UP * 0.2, paint, (d.x, d.y, -0.6), 0.5)
    # 电磁吸盘：吊索、吊环、三根链条、盘体与散热肋、垂下的电缆。
    mag = Vector((tip.x, tip.y, 2.75))
    ft.tube(p, tip + UP * 0.05, mag + UP * 0.75, 0.02, paint, 4)
    dk.ring(p, mag + UP * 0.72, side, 0.1, 0.02, paint, 8, 4)
    for k in range(3):
        a = 2 * math.pi * k / 3
        ft.tube(p, mag + UP * 0.66, mag + Vector((math.cos(a) * 0.4, math.sin(a) * 0.4, 0.28)), 0.016, paint, 4)
    ft.lathe(p, [(0.0, 0.0), (0.6, 0.0), (0.62, 0.05), (0.62, 0.22), (0.5, 0.3), (0.0, 0.32)], paint, 18, mag, soft=False)
    for k in range(6):
        a = math.pi * k / 3
        dk.plank(p, mag + Vector((math.cos(a) * 0.3, math.sin(a) * 0.3, 0.35)), (0.5, 0.04, 0.12), paint, a)
    ft.sweep(p, ft.curve([mag + UP * 0.3 + side * 0.4, mag + UP * 0.1 + side * 0.9, mag + side * 0.6 - UP * 0.8, mag + side * 1.1 - UP * 2.5], 3),
             0.02, plate, 5)
    return tip


def _shed(p: Piece, plate: str, tin: str, paint: str, conc: str, rng: random.Random) -> None:
    x0, x1, y0, y1 = -6.6, -0.95, 3.3, 6.55
    xs = [x0 + (x1 - x0) * i / 3 for i in range(4)]
    for x in xs:
        ibeam(p, (x, y0, 0.0), (x, y0, 3.0), paint, 0.16, 0.12, hint=(0, 1, 0))
        ibeam(p, (x, y1, 0.0), (x, y1, 3.7), paint, 0.16, 0.12, hint=(0, 1, 0))
        ibeam(p, (x, y0 - 0.1, 3.0), (x, y1 + 0.1, 3.7), paint, 0.16, 0.1, hint=UP)
    for y, z in ((y0, 2.95), (y1, 3.65)):
        ibeam(p, (x0 - 0.1, y, z), (x1 + 0.1, y, z), paint, 0.14, 0.1, hint=UP)
    roof_sheets(p, (x0 - 0.2, y1 + 0.25, 3.88), (x1 + 0.25, y1 + 0.25, 3.88), ((x0 + x1) / 2, y0 - 0.35, 3.1), tin, rng)
    for x in xs[1:-1]:
        dk.plank(p, (x, (y0 + y1) / 2 + 0.3, 0.55), (0.05, y1 - y0 - 0.6, 1.1), plate)
    dk.plank(p, ((x0 + x1) / 2, y1 - 0.12, 0.6), (x1 - x0, 0.05, 1.2), plate)
    # 分拣仓：短管、板材、零碎件。
    for i in range(9):
        a = Vector((rng.uniform(xs[0] + 0.3, xs[1] - 0.3), rng.uniform(y0 + 0.6, y1 - 0.5), 0.1 + 0.12 * (i // 3)))
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.1, 0.1))).normalized()
        r = rng.uniform(0.05, 0.12)
        ft.lathe(p, [(r * 0.75, -0.5), (r, -0.5), (r, 0.5), (r * 0.75, 0.5)], paint, 8, matrix=dk.axis(a + UP * r, d), loop=True)
    for k in range(7):
        dk.block(p, dk.frame3(Vector(((xs[1] + xs[2]) / 2 + rng.uniform(-0.1, 0.1), y1 - 0.35 - k * 0.09, 0.85)), (1, 0, 0), (0, -0.25, 1)),
                 (1.5 - 0.05 * k, 1.6, 0.025), plate)
    dk.rubble(p, ((xs[2] + xs[3]) / 2, (y0 + y1) / 2 + 0.4, 0.0), 0.8, plate, rng, 26, (0.08, 0.22), 0.6)
    for k in range(3):
        dk.ring(p, ((xs[2] + xs[3]) / 2 + 0.3 * k - 0.3, y0 + 0.9, 0.08 + 0.05 * k), UP, 0.22 - 0.03 * k, 0.03, paint, 12, 4)
    t = Vector(((xs[1] + xs[2]) / 2, y0 - 0.2, 0.0))
    dk.plank(p, t + UP * 0.86, (1.8, 0.8, 0.05), plate)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ft.tube(p, t + Vector((sx * 0.8, sy * 0.33, 0.0)), t + Vector((sx * 0.8, sy * 0.33, 0.84)), 0.03, paint, 5)
    dk.plank(p, t + Vector((0.3, 0.05, 0.95)), (0.4, 0.3, 0.14), plate, 0.4)
    ft.tube(p, ((xs[1] + xs[2]) / 2, y0 + 0.3, 3.05), ((xs[1] + xs[2]) / 2, y0 + 0.3, 2.5), 0.01, paint, 4)
    lamp(p, ((xs[1] + xs[2]) / 2, y0 + 0.3, 2.45), paint, (0, 0, -1), 0.5)


def salvage_yard():
    """废墟回收场：杂拼围栏 + 分拣棚 + 压扁车壳垛 + 管材/铁板垛 + 回转磁吊 + 切割架 + 门口钠灯。"""
    asset = "salvage-yard"
    names = materials(asset, [("wall", ("trim.metal.rust-plate", (0.6, 0.49, 0.42), 1.5, 1.0)),
                              ("roof", ("trim.metal.corrugated", (0.58, 0.55, 0.51), 2.0, 1.0)),
                              ("trim", ("trim.metal.painted", (0.4, 0.5, 0.49), 1.0, 1.0)),
                              ("conc", ("trim.architecture.concrete", (0.62, 0.61, 0.58), 2.5))])
    plate, tin, paint, conc = names
    p = piece(asset, names)
    rng = random.Random(8505)
    for a, b in (((F, -F, 0), (F, F, 0)), ((F, F, 0), (-F, F, 0)), ((-F, F, 0), (-F, -F, 0))):
        _fence_run(p, a, b, plate, tin, paint, rng)
    # 正面：防撞墩、两道铁丝、门柱与对开门（左扇向内敞开）。
    for x0, x1 in ((-F - 0.1, -2.2), (2.2, F + 0.1)):
        n = 3
        for i in range(n):
            xa = x0 + (x1 - x0) * i / n
            dk.extrude(p, dk.frame3(Vector((xa + 0.03, FY, 0.0)), (0, -1, 0), (1, 0, 0)), JERSEY, (x1 - x0) / n - 0.06, conc)
        for x in (x0 + 0.1, (x0 + x1) / 2, x1 - 0.1):
            ft.tube(p, (x, FY, 0.75), (x, FY, 1.8), 0.035, paint, 5)
        for z in (1.25, 1.7):
            dk.wire(p, (x0 + 0.1, FY, z), (x1 - 0.1, FY, z), paint, 0.05, 0.007, 8)
    for sx in (-1, 1):
        dk.plank(p, (sx * 2.25, FY, 1.25), (0.22, 0.22, 2.5), paint)
        dk.plank(p, (sx * 2.25, FY, 2.55), (0.3, 0.3, 0.1), paint)
    for hinge, ang in ((Vector((-2.12, FY, 0.15)), math.radians(70)), (Vector((2.12, FY, 0.15)), math.radians(180))):
        u = Vector((math.cos(ang), math.sin(ang), 0.0))
        corners = [hinge + u * x + UP * z for x, z in ((0.05, 0.0), (2.0, 0.0), (2.0, 1.9), (0.05, 1.9))]
        for q0, q1 in zip(corners, corners[1:] + corners[:1]):
            ft.tube(p, q0, q1, 0.035, paint, 6)
        ft.tube(p, corners[0], corners[2], 0.03, paint, 5)
        dk.block(p, dk.frame3(hinge + u * 1.0 + UP * 0.5, u, UP), (1.9, 0.9, 0.025), plate)
    ft.tube(p, (-2.25, FY, 2.4), (-2.25, FY, 4.8), 0.06, paint, 6)
    lamp(p, (-1.6, FY + 0.1, 4.75), paint, (0.3, 0.3, -1), 0.6, (-2.25, FY, 4.75))
    _shed(p, plate, tin, paint, conc, rng)
    for k in range(4):
        _car(p, (4.6 + rng.uniform(-0.15, 0.15), 5.3 + rng.uniform(-0.12, 0.12), k * 0.6), rng.uniform(-0.1, 0.1), plate, paint, rng)
    # 管材架与开口钢管垛（管口朝 -Y）。
    for y in (-1.2, 0.9):
        ibeam(p, (-6.7, y, 0.35), (-4.3, y, 0.35), paint, 0.16, 0.12, hint=UP)
        for x in (-6.6, -4.4):
            ft.tube(p, (x, y, 0.0), (x, y, 1.2), 0.04, paint, 5)
    r = 0.22
    for row, count in enumerate((5, 4, 3)):
        for i in range(count):
            x = -5.5 + (i - (count - 1) / 2) * 2 * r * 1.02
            z = 0.43 + r + row * r * 1.74
            rr = r * rng.uniform(0.82, 1.0)
            ft.lathe(p, [(rr * 0.82, -1.7), (rr, -1.7), (rr, 1.7), (rr * 0.82, 1.7)], paint if (i + row) % 3 else plate, 12,
                     matrix=dk.axis((x, -0.15 + rng.uniform(-0.15, 0.15), z), (0, 1, 0)), loop=True)
    # 铁板垛与斜靠围栏的板。
    for x in (-6.0, -4.5):
        dk.plank(p, (x, -4.5, 0.06), (0.14, 2.0, 0.12), conc)
    for k in range(9):
        dk.plank(p, (-5.25 + rng.uniform(-0.12, 0.12), -4.5 + rng.uniform(-0.1, 0.1), 0.15 + k * 0.055), (2.5, 1.6, 0.05), plate,
                 rng.uniform(-0.06, 0.06))
    for k in range(3):
        dk.block(p, dk.frame3(Vector((-F + 0.35 + k * 0.08, -2.6 + k * 0.4, 0.9)), (0, 1, 0), (-0.25, 0, 1)), (1.4, 1.85, 0.03), plate)
    tip = _crane(p, paint, conc, plate, rng)
    # 混合废料堆：锥堆 + 戳出的管子、板、轮辋与弯钢筋。
    pile = Vector((-2.6, 1.6, 0.0))
    bk.heap(p, pile, 1.5, 1.2, 1.4, plate, rng, 0.3, 48, (0.16, 0.42), 14, 0.26)
    for k in range(6):
        a = 2 * math.pi * k / 6 + rng.uniform(-0.3, 0.3)
        base = pile + Vector((math.cos(a) * 0.5, math.sin(a) * 0.4, 0.9 - 0.1 * k % 3))
        d = Vector((math.cos(a) * 0.8, math.sin(a) * 0.6, rng.uniform(0.2, 0.9))).normalized()
        if k % 2:
            ft.lathe(p, [(0.05, -0.6), (0.07, -0.6), (0.07, 0.6), (0.05, 0.6)], paint, 8, matrix=dk.axis(base, d), loop=True)
        else:
            dk.block(p, dk.frame3(base, d, d.cross(UP).normalized() if abs(d.z) < 0.95 else Vector((1, 0, 0))), (1.1, 0.6, 0.025), plate)
    dk.rebar(p, pile + Vector((0.3, -0.2, 1.1)), (0.2, -0.4, 1.0), 1.1, plate, rng, 0.015)
    dk.rebar(p, pile + Vector((-0.4, 0.3, 1.0)), (-0.5, 0.2, 1.0), 0.9, plate, rng, 0.015)
    ft.lathe(p, [(0.24, 0.0), (0.4, 0.0), (0.42, 0.04), (0.42, 0.2), (0.4, 0.24), (0.24, 0.24)], plate, 14,
             matrix=dk.axis(pile + Vector((0.7, -0.6, 0.55)), (0.5, -0.6, 0.6)), soft=False, loop=True)
    _truck_cab(p, (tip.x + 0.1, tip.y - 0.1, 0.0), 0.5, plate, paint, conc)
    # 切割架：A 字架、横梁、手拉葫芦吊着缸体、工作台、气瓶推车与胶管。
    cy = -4.7
    for x in (3.4, 6.5):
        for sy in (-1, 1):
            ft.tube(p, (x, cy + sy * 0.75, 0.0), (x, cy, 3.1), 0.06, paint, 6)
        ft.tube(p, (x, cy - 0.55, 0.6), (x, cy + 0.55, 0.6), 0.04, paint, 5)
    ibeam(p, (3.25, cy, 3.15), (6.65, cy, 3.15), paint, 0.2, 0.12, hint=UP)
    hx = 4.6
    dk.plank(p, (hx, cy, 2.85), (0.25, 0.25, 0.3), paint)
    dk.plank(p, (hx, cy, 2.55), (0.3, 0.22, 0.3), paint)
    ft.sweep(p, [Vector((hx + 0.1, cy, 2.4)), Vector((hx + 0.12, cy, 1.7)), Vector((hx + 0.22, cy, 1.5)), Vector((hx + 0.25, cy, 2.4))], 0.012,
             paint, 4)
    ft.tube(p, (hx - 0.05, cy, 2.4), (hx - 0.05, cy, 1.98), 0.016, paint, 4)
    dk.plank(p, (hx - 0.05, cy, 1.65), (0.95, 0.6, 0.62), plate, 0.1)
    for k in range(4):
        ft.lathe(p, [(0.0, 0.0), (0.1, 0.0), (0.1, 0.12), (0.0, 0.12)], plate, 8, (hx - 0.4 + k * 0.25, cy, 1.96), soft=False)
    dk.plank(p, (5.8, cy, 0.8), (1.2, 0.8, 0.06), plate)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ft.tube(p, (5.8 + sx * 0.52, cy + sy * 0.32, 0.0), (5.8 + sx * 0.52, cy + sy * 0.32, 0.78), 0.03, paint, 5)
    cart = Vector((6.1, -6.1, 0.0))
    for dx in (-0.17, 0.17):
        ft.lathe(p, [(0.0, 0.0), (0.12, 0.0), (0.12, 1.25), (0.09, 1.38), (0.03, 1.42), (0.0, 1.42)], paint if dx < 0 else plate, 10,
                 cart + Vector((dx, 0, 0.12)), soft=False)
    ft.tube(p, cart + Vector((-0.3, 0.15, 0.12)), cart + Vector((0.3, 0.15, 0.12)), 0.02, paint, 4)
    for dx in (-0.3, 0.3):
        ft.lathe(p, [(0.0, -0.03), (0.13, -0.03), (0.13, 0.03), (0.0, 0.03)], plate, 10, matrix=dk.axis(cart + Vector((dx, 0.15, 0.13)), (1, 0, 0)))
    ft.sweep(p, ft.curve([cart + Vector((-0.17, 0, 1.4)), cart + Vector((-0.6, 0.4, 0.4)), Vector((5.2, -5.2, 0.05)), Vector((5.5, cy, 0.86))], 4),
             0.015, plate, 4)
    p.socket("socket.sparks.cut", (hx - 0.05, cy - 0.3, 1.5))
    # 轮辋垛、油桶、散落碎铁。
    for k in range(5):
        ft.lathe(p, [(0.24, 0.0), (0.4, 0.0), (0.42, 0.04), (0.42, 0.2), (0.4, 0.24), (0.24, 0.24)], plate, 14,
                 (6.3 + rng.uniform(-0.04, 0.04), -1.6, k * 0.25), soft=False, loop=True)
    for q in ((6.4, 0.3), (6.0, 0.75), (6.45, 1.0)):
        dk.drum(p, (q[0], q[1], 0.0), paint if q[0] < 6.3 else plate)
    for c, rad, n in (((0.8, -3.8, 0.0), 1.8, 14), ((0.8, 2.8, 0.0), 1.1, 10), ((-3.0, -5.7, 0.0), 1.1, 8)):
        dk.rubble(p, c, rad, plate, rng, n, (0.12, 0.32), 0.45)
    obj, sockets = done(p, rust_height=1.6)
    return obj, {"sockets": sockets,
                 "collision": "fence boxes on three sides + jersey barriers at the front, shed box 6 × 3.4 × 3.8 m, car stack box, crane pedestal",
                 "notes": "gate at the -Y (glTF +Z) side; the magnet crane and its load are static"}
