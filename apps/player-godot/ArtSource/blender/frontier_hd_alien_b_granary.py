"""泊星者粮仓（alien-granary）：共用台座上的三座密封筒仓。

核心职责：倒角八边形台座（深色合金裙边与檐口、浅色复合墙面与等距面板缝）上立三座高低不同的密封筒仓（顶点 13.0 / 10.6 /
          8.2 米）：深色底法兰、0.6 米节距浅槽与每 1.8 米一道凸起深色箍带、顶部内嵌冷光状态环、椭圆穹顶与顶部舱口；
          正面竖向“料位计”深色导轨，冷光柱高度即存量；三座筒仓顶之间以弯曲输送管桥相连；台座正面倒角六边形气闸门，
          门左控制台，右前方装载托架上放两只密封货箱，台座墙上伸出卸料管。
交互契约：挂点 socket.door（气闸门前地面）、socket.work.0（托架端头）、socket.work.1（控制台前）；正面朝 −Y。
约束与禁忌：冷光只在状态环、料位柱、门楣、控制屏与货箱状态条；材质 3 槽（复合材料 / 深色合金 / 冷光）；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_core_parts import facet_small_boxes

PLINTH_TOP = 2.9
PLINTH = [(-6.8, -2.8), (6.8, -2.8), (6.8, 4.8), (-6.8, 4.8)]
SILOS = [((-4.2, 1.4), 2.3, 11.2, 1.8, 0.72), ((0.9, 2.2), 2.0, 9.0, 1.6, 0.45), ((4.85, 1.0), 1.6, 6.9, 1.3, 0.85)]
DOOR_X = -1.4
IDENTITY_MATRIX = Matrix()


def _chamfer_rect(pts, c: float) -> list:
    out = []
    n = len(pts)
    for i in range(n):
        a, b, d = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        out += [tuple(b + (a - b).normalized() * c), tuple(b + (d - b).normalized() * c)]
    return out


WALL0, WALL1, TAPER = 0.42, 2.66, 0.36


def wall_y(z: float) -> float:
    """收分正墙面在高度 z 处的 y（正面墙底在 y=−2.8，向上内收）。"""
    return -2.8 + TAPER * (z - WALL0) / (WALL1 - WALL0)


def _plinth(p):
    """台座：深色裙边（埋入 0.6 米）+ 内收的浅色墙身 + 沿坡面的等距面板 + 深色檐口；正面门洞处面板留空，檐下一线冷光。"""
    outline = _chamfer_rect(PLINTH, 1.6)
    ak.plate(p, ak.inset_polygon(outline, -0.12), -0.6, WALL0, p.roof, chamfer=0.1, bevel=True)
    ak.plate(p, outline, WALL0 - 0.05, WALL1, p.wall, taper=TAPER * (WALL1 - WALL0 + 0.05) / (WALL1 - WALL0))
    top = ak.inset_polygon(outline, TAPER)
    ak.plate(p, ak.inset_polygon(top, -0.12), WALL1 - 0.06, PLINTH_TOP, p.roof, chamfer=0.07, bevel=True)
    n = len(outline)
    height = WALL1 - WALL0
    for i in range(n):
        a, b = Vector(outline[i]), Vector(outline[(i + 1) % n])
        along = (b - a).normalized()
        inward = Vector((-along.y, along.x))
        up = Vector((inward.x * TAPER, inward.y * TAPER, height))
        slope = up.length
        m = ak.frame(Vector((a.x, a.y, WALL0)), Vector((along.x, along.y, 0.0)), up)
        length = (b - a).length
        front = abs(a.y + 2.8) < 1e-6 and abs(b.y + 2.8) < 1e-6
        count = max(1, round((length - 0.5) / 1.2))
        step = (length - 0.5) / count
        for k in range(count):
            x = 0.25 + step * (k + 0.5)
            if front and abs(a.x + x - DOOR_X) < 1.55:
                continue
            hd.oblock(p, m, (x, slope * 0.5, 0.005), (step - 0.06, slope - 0.4, 0.05), p.wall, facet=True)
        if front:
            for x0, x1 in ((0.3, DOOR_X - a.x - 1.5), (DOOR_X - a.x + 1.5, length - 0.3)):
                hd.oblock(p, m, ((x0 + x1) / 2, slope - 0.1, 0.0), (x1 - x0, 0.05, 0.03), p.glow, facet=True)


def _silo(p, center, radius: float, z_top: float, dome: float, fill: float):
    """筒仓：深色托杯 + 深色圆底（胶囊坐在杯里）+ 标尺筒身（细深色刻度箍、顶部冷光状态环）+ 椭圆穹顶 + 顶舱口；
    正面料位计。返回顶舱口中心。"""
    cx, cy = center
    cup = 0.62 * radius + 0.3
    ft.lathe(p, [(0.0, PLINTH_TOP - 0.05), (cup, PLINTH_TOP - 0.05), (cup, PLINTH_TOP + 0.25), (cup - 0.12, PLINTH_TOP + 0.55),
                 (0.0, PLINTH_TOP + 0.55)], p.roof, 32, center=(cx, cy, 0.0), soft=False)
    zb, hb = PLINTH_TOP + 0.25, 0.9
    z0 = zb + hb
    body, seg = ak.ruler_profile(lambda z: radius, z0, z_top, p.wall, p.roof, p.glow, lights=[(z_top - 0.55, 0.16)],
                                 band_w=0.12, proud=0.035, phase=2)
    prof = [(radius * math.sin(t), zb + hb * (1 - math.cos(t))) for t in (math.pi / 2 * k / 6 for k in range(6))] + body
    slots = [p.roof] * 6 + seg
    apex = z_top + dome
    for k in range(1, 8):
        t = math.pi / 2 * k / 9
        prof.append((radius * math.cos(t), z_top + dome * math.sin(t)))
        slots.append(p.wall)
    hatch = 0.42
    prof += [(hatch + 0.06, apex - 0.02), (hatch, apex + 0.12), (0.0, apex + 0.14)]
    slots += [p.wall, p.roof, p.roof]
    ft.lathe(p, prof, slots, 40, center=(cx, cy, 0.0), soft=True)
    # 料位计：朝正面偏左的深色竖导轨，冷光柱高度即存量。
    a = math.radians(-112.0)
    d = Vector((math.cos(a), math.sin(a), 0.0))
    yaw = math.atan2(d.y, d.x)
    lo, hi = z0 + 0.3, z_top - 1.0
    base = Vector((cx, cy, 0.0)) + d * (radius + 0.02)
    m = Matrix.Translation(base) @ Matrix.Rotation(yaw, 4, "Z")
    hd.oblock(p, m, (0.0, 0.0, (lo + hi) / 2), (0.16, 0.3, hi - lo), p.roof, facet=True)
    level = lo + 0.1 + (hi - lo - 0.2) * fill
    hd.oblock(p, m, (0.08, 0.0, (lo + 0.1 + level) / 2), (0.02, 0.11, level - lo - 0.1), p.glow, facet=True)
    for k in range(int((hi - lo) / ak.PITCH)):
        z = lo + 0.3 + k * ak.PITCH
        hd.oblock(p, m, (0.085, 0.0, z), (0.02, 0.3 if k % ak.MAJOR == 0 else 0.2, 0.03), p.wall, facet=True)
    return Vector((cx, cy, apex + 0.12))


def _duct(p, a: Vector, b: Vector, lift_a: float, lift_b: float):
    """穹顶舱口之间的弯曲输送管：两端深色法兰、中段一道法兰与冷光点。"""
    ctrl = [a, a + Vector((0, 0, lift_a * 0.6)), a.lerp(b, 0.3) + Vector((0, 0, lift_a)),
            a.lerp(b, 0.72) + Vector((0, 0, lift_b)), b + Vector((0, 0, lift_b * 0.5)), b]
    path = ft.curve(ctrl, 4)
    ft.sweep(p, path, 0.24, p.wall, 12)
    for i in (1, len(path) // 2, len(path) - 2):
        q = path[i]
        t = (path[i + 1] - path[i - 1]).normalized()
        ft.lathe(p, [(0.0, -0.06), (0.33, -0.06), (0.33, 0.06), (0.0, 0.06)], p.roof, 12, matrix=ak.axis(q, t), soft=False)
    for q in (a, b):
        ft.lathe(p, [(0.0, -0.02), (0.36, -0.02), (0.3, 0.3), (0.0, 0.3)], p.roof, 12, center=(q.x, q.y, q.z - 0.02), soft=False)


def _cradle(p):
    """右前方装载托架：两根深色纵梁 + 三道托鞍 + 两只密封货箱；台座墙上伸出卸料管到托架上方。返回工位。"""
    x0, x1 = 3.1, 5.9
    for y in (-3.45, -4.8):
        hd.oblock(p, IDENTITY_MATRIX, ((x0 + x1) / 2, y, 0.1), (x1 - x0, 0.18, 0.3), p.roof, facet=False)
    for x in (3.4, 4.5, 5.6):
        m = Matrix.Translation((x, 0.0, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Z")
        poly = [(-4.95 + 0.0, 0.0), (-3.3, 0.0), (-3.3, 0.46), (-3.42, 0.46), (-3.62, 0.3), (-3.88, 0.3), (-4.08, 0.46),
                (-4.18, 0.46), (-4.38, 0.3), (-4.64, 0.3), (-4.84, 0.46), (-4.95, 0.46)]
        hd.prism(p, m, poly, -0.07, 0.07, p.roof, facet=True)
    for y in (-3.75, -4.51):
        ak.sealed_case(p, (4.5, y, 0.3), math.pi / 2, (0.66, 2.3, 0.7))
    # 卸料管：墙上法兰 → 弯下 → 喷嘴（冷光圈）。
    wall = Vector((4.5, wall_y(2.15) - 0.1, 2.15))
    ft.lathe(p, [(0.0, -0.12), (0.4, -0.12), (0.4, 0.14), (0.0, 0.14)], p.roof, 12, matrix=ak.axis(wall, (0, -1, 0)), soft=False)
    path = ft.curve([wall, wall + Vector((0, -0.6, 0.05)), Vector((4.5, -3.75, 1.85)), Vector((4.5, -4.1, 1.45))], 4)
    ft.sweep(p, path, 0.17, p.wall, 10)
    tip = path[-1]
    ft.lathe(p, [(0.0, 0.0), (0.24, 0.0), (0.24, 0.12), (0.2, 0.18), (0.0, 0.18)], p.roof, 12,
             matrix=ak.axis(tip + Vector((0, 0.05, 0.05)), (0, -0.4, -1)), soft=False)
    ft.lathe(p, [(0.17, -0.02), (0.25, -0.02), (0.25, 0.02), (0.17, 0.02)], p.glow, 12,
             matrix=ak.axis(tip + Vector((0, -0.02, -0.12)), (0, -0.4, -1)), soft=False, loop=True)
    ak.rod(p, Vector((4.5, wall_y(1.25), 1.25)), Vector((4.5, -3.3, 1.95)), 0.05, p.roof, 6)
    return Vector((6.25, -4.1, 0.0))


def _console(p, x: float, y: float):
    """控制台：六棱深色立柱 + 斜置浅色台面 + 冷光屏。返回工位。"""
    ak.hex_base(p, (x, y), 0.9, -0.3, 0.12, p.roof, 0.04)
    ft.lathe(p, [(0.0, 0.1), (0.26, 0.1), (0.2, 0.95), (0.0, 0.95)], p.roof, 6, center=(x, y, 0.0), soft=False)
    m = Matrix.Translation((x, y, 1.05)) @ Matrix.Rotation(math.radians(35.0), 4, "X")
    hd.oblock(p, m, (0.0, 0.0, 0.0), (0.8, 0.55, 0.1), p.wall)
    hd.oblock(p, m, (0.0, -0.02, 0.055), (0.6, 0.36, 0.02), p.glow, facet=True)
    return Vector((x, y - 0.75, 0.0))


def granary():
    """粮仓：台座 + 三座筒仓 + 输送管桥 + 气闸门 + 控制台 + 装载托架。"""
    p = ak.new_piece("alien-granary")
    _plinth(p)
    tops = [_silo(p, c, r, zt, dome, fill) for c, r, zt, dome, fill in SILOS]
    _duct(p, tops[0], tops[1], 0.9, 1.7)
    _duct(p, tops[1], tops[2], 0.8, 1.5)
    m = ak.facing(DOOR_X, -2.8, 0.0)
    ak.portal(p, m, 2.6, 3.5, 0.8, 0.75, frame_w=0.26, recess=0.18)
    hd.oblock(p, IDENTITY_MATRIX, (DOOR_X, -3.85, 0.04), (2.4, 0.5, 0.12), p.roof, facet=True)
    work0 = _cradle(p)
    work1 = _console(p, -3.45, -3.65)
    facet_small_boxes(p)
    p.socket("socket.door", (DOOR_X, -4.3, 0.0))
    p.socket("socket.work.0", work0)
    p.socket("socket.work.1", work1)
    return hd.finish_hd(p, rust_height=0.8)
