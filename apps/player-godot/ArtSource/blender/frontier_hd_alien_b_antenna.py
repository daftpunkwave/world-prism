"""泊星者天线阵列（alien-antenna-array）：相控阵塔 + 叉架上的可转向碟形天线 + 设备柜，同立在一座长六边形台座上。

核心职责：台座=深色合金长六边形底座（埋入 0.6 米）+ 1.2 米节距浅色甲板条；相控阵塔=六边形墩 + 渐细刻度六棱柱 +
          三面倒角三棱台阵列头（每面 4×6 块浅色阵元、深色框、底边冷光线）+ 顶部信标；碟形天线=六边形墩 + 带冷光环的
          方位转台 + 叉架双臂与俯仰耳轴 + 背锥 + 直径 4 米抛物面（同心刻度环、背面辐射肋）+ 三脚馈源与冷光尖；
          设备柜=倒角柜体、双门缝、状态灯与竖向冷光条；导管成对沿甲板走 45° 弯连到塔与转台。
交互契约：挂点 socket.work.0（设备柜前甲板上）；碟面朝 −Y 并仰起 40°；甲板顶面 z=0.45；正面朝 −Y。
约束与禁忌：冷光只在信标、阵列底线、转台环、馈源尖、设备柜灯；3 个材质槽；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_core_parts import facet_small_boxes

DECK = 0.45
BASE = [(-4.7, 0.0), (-2.9, -3.3), (2.9, -3.3), (4.7, 0.0), (2.9, 3.3), (-2.9, 3.3)]
TOWER = Vector((-2.45, 0.75, 0.0))
DISH = Vector((2.0, -0.35, 0.0))
IDENTITY_MATRIX = Matrix()


def _clip_x(poly, a: float, b: float) -> list:
    """凸多边形裁到 a ≤ x ≤ b。"""
    def clip(pts, keep, cut):
        out = []
        for i in range(len(pts)):
            p0, p1 = pts[i - 1], pts[i]
            k0, k1 = keep(p0), keep(p1)
            if k1:
                if not k0:
                    out.append(cut(p0, p1))
                out.append(p1)
            elif k0:
                out.append(cut(p0, p1))
        return out

    def at(x):
        return lambda p0, p1: (x, p0[1] + (p1[1] - p0[1]) * (x - p0[0]) / (p1[0] - p0[0]))

    pts = clip(list(poly), lambda q: q[0] >= a, at(a))
    return clip(pts, lambda q: q[0] <= b, at(b)) if pts else []


def _base(p):
    """台座：深色底座 + 甲板条（1.2 米节距，条缝 5 厘米）+ 正面踏步。"""
    ak.plate(p, ak.inset_polygon(BASE, -0.1), -0.6, DECK - 0.04, p.roof, chamfer=0.08, bevel=True)
    inner = ak.inset_polygon(BASE, 0.12)
    x = -4.8
    while x < 4.8:
        strip = _clip_x(inner, x, x + 1.2)
        if len(strip) >= 3:
            ak.plate(p, ak.inset_polygon(strip, 0.025), DECK - 0.06, DECK, p.wall)
        x += 1.2
    hd.oblock(p, IDENTITY_MATRIX, (-0.3, -3.62, 0.1), (1.6, 0.5, 0.24), p.roof)


def _tower(p):
    """相控阵塔：墩 + 刻度六棱柱 + 三面阵列头 + 信标。"""
    c = TOWER
    ak.hex_base(p, (c.x, c.y), 2.1, 0.2, DECK + 0.45, p.roof, 0.08)
    z0, z1 = DECK + 0.45, 4.55
    prof, seg = ak.ruler_profile(lambda z: 0.72 - 0.18 * (z - z0) / (z1 - z0), z0, z1, p.wall, p.roof, p.glow)
    ft.lathe(p, [(0.0, z0 - 0.02)] + prof + [(0.0, z1)], [p.wall] + seg + [p.wall], 6, center=(c.x, c.y, 0.0), soft=False)
    ft.lathe(p, [(0.0, 4.4), (1.05, 4.4), (1.05, 4.62), (0.0, 4.62)], p.roof, 6, center=(c.x, c.y, 0.0), soft=False)
    h0, h1 = 4.6, 8.0
    rb, rt = 1.7, 0.98
    rot = Matrix.Translation(c) @ Matrix.Rotation(math.radians(-30.0), 4, "Z")
    ft.lathe(p, [(0.0, h0), (rb - 0.1, h0), (rb, h0 + 0.1), (rt, h1 - 0.08), (rt - 0.1, h1), (0.0, h1)], p.roof, 3, matrix=rot,
             soft=False)
    for k in range(3):
        normal_a = math.radians(270.0 + 120.0 * k)
        a0 = normal_a - math.pi / 3
        a1 = normal_a + math.pi / 3
        lo = [c + Vector((math.cos(a) * rb, math.sin(a) * rb, h0 + 0.1)) for a in (a0, a1)]
        hi = [c + Vector((math.cos(a) * rt, math.sin(a) * rt, h1 - 0.08)) for a in (a0, a1)]
        along = (lo[1] - lo[0]).normalized()
        up = (hi[0] + hi[1]) / 2 - (lo[0] + lo[1]) / 2
        height = up.length
        if along.cross(up).dot(Vector((math.cos(normal_a), math.sin(normal_a), 0.0))) < 0:
            along = -along
        base_mid = (lo[0] + lo[1]) / 2
        m = ak.frame(base_mid, along, up)
        w0, w1 = (lo[1] - lo[0]).length, (hi[1] - hi[0]).length
        # 蜂窝阵元：尖顶六边形，行距 0.34、列距 0.386，奇数行错半格；每面三块点亮。
        tile, hp, vp = 0.2, 0.386, 0.34
        rows = int((height - 0.35) / vp)
        lit = {(1, 2), (4, 0), (6, 3)}
        for j in range(rows):
            v = 0.3 + vp * j
            half = (w0 + (w1 - w0) * (v + tile) / height) / 2 - 0.2
            xs = [(i + 0.5 * (j % 2)) * hp for i in range(-8, 9)]
            xs = [x for x in xs if abs(x) + tile * 0.87 <= half]
            for i, x in enumerate(xs):
                poly = ak.hexagon(tile, math.pi / 2, (x, v))
                ak.plate(p, poly, -0.02, 0.045, p.glow if (j, i) in lit else p.wall, m=m)
        hd.oblock(p, m, (0.0, 0.08, 0.0), (w0 - 0.7, 0.05, 0.04), p.glow, facet=True)
    ft.lathe(p, [(0.0, h1 - 0.02), (0.36, h1 - 0.02), (0.3, h1 + 0.25), (0.0, h1 + 0.3)], p.wall, 6, center=(c.x, c.y, 0.0),
             soft=False)
    ak.rod(p, c + Vector((0, 0, h1 + 0.25)), c + Vector((0, 0, h1 + 1.25)), 0.045, p.roof, 6, 0.03)
    ft.lathe(p, [(0.0, -0.08), (0.08, -0.05), (0.08, 0.05), (0.0, 0.1)], p.glow, 8, center=c + Vector((0, 0, h1 + 1.3)))


def _dish(p):
    """碟形天线：墩 + 方位转台（冷光环）+ 叉架 + 耳轴 + 背锥 + 抛物面 + 背肋 + 三脚馈源。"""
    c = DISH
    ak.hex_base(p, (c.x, c.y), 1.7, 0.2, DECK + 0.4, p.roof, 0.06)
    zt = DECK + 0.4
    ft.lathe(p, [(0.0, zt), (0.78, zt), (0.78, zt + 0.25), (0.74, zt + 0.25), (0.74, zt + 0.33), (0.78, zt + 0.33),
                 (0.78, zt + 0.55), (0.62, zt + 0.68), (0.0, zt + 0.68)],
             [p.wall, p.wall, p.wall, p.glow, p.wall, p.wall, p.wall, p.wall], 24, center=(c.x, c.y, 0.0), soft=True)
    axis_z = 3.4
    yoke_top = zt + 0.68
    for side in (-1, 1):
        x = c.x + side * 0.6
        corners = [Vector((xx, yy, zz)) for zz, half, yc in ((yoke_top - 0.05, 0.42, c.y), (axis_z + 0.16, 0.22, c.y))
                   for yy in (yc - half, yc + half) for xx in (x - 0.12, x + 0.12)]
        hd.faces_hexa(p, corners, p.wall)
    ft.lathe(p, [(0.0, -0.78), (0.2, -0.78), (0.2, 0.78), (0.0, 0.78)], p.roof, 12,
             matrix=ak.axis((c.x, c.y, axis_z), (1, 0, 0)), soft=True)
    el = math.radians(40.0)
    d = Vector((0.0, -math.cos(el), math.sin(el)))
    pivot = Vector((c.x, c.y, axis_z))
    ft.lathe(p, [(0.0, -0.3), (0.26, -0.3), (0.36, 0.1), (0.44, 0.36), (0.0, 0.36)], p.roof, 12, matrix=ak.axis(pivot, d), soft=False)
    vertex = pivot + d * 0.36
    m = ak.axis(vertex, d)
    radius, f = 2.0, 1.4
    rs = [0.0, 0.3, 0.58, 0.62, 0.9, 1.18, 1.22, 1.5, 1.78, 1.82, radius]
    front = [(r, r * r / (4 * f)) for r in rs]
    back = [(r, r * r / (4 * f) - 0.09) for r in rs]
    prof = back + [(radius + 0.07, front[-1][1] + 0.02), (radius + 0.03, front[-1][1] + 0.06)] + list(reversed(front))
    slots = [p.roof] * (len(back) - 1) + [p.roof, p.roof, p.roof]
    for k in range(len(rs) - 1, 0, -1):
        r0, r1 = rs[k - 1], rs[k]
        slots.append(p.roof if (r0, r1) in ((0.58, 0.62), (1.18, 1.22), (1.78, 1.82)) else p.wall)
    # 十二瓣折面抛物面（硬边）：工程化的花瓣面，而非人类的光滑锅。
    ft.lathe(p, prof, slots, 12, matrix=m, soft=False)
    for k in range(6):
        a = 2 * math.pi * k / 6
        pts = [m @ Vector((math.cos(a) * r, math.sin(a) * r, r * r / (4 * f) - 0.13)) for r in (0.45, 0.9, 1.4, 1.9)]
        ft.sweep(p, pts, 0.045, p.roof, 6)
    # 单根悬臂馈源杆：自碟缘最低处弯出，挑到焦点。
    feed = vertex + d * (f - 0.05)
    down = Vector((0.0, 0.0, -1.0))
    w = (down - d * down.dot(d)).normalized()
    rim = vertex + d * (1.9 * 1.9 / (4 * f)) + w * 1.9
    boom = ft.curve([rim, rim + d * 0.55 + w * 0.05, vertex + d * (f - 0.35) + w * 0.42, feed - d * 0.25], 4)
    ft.sweep(p, boom, [0.075 - 0.035 * i / (len(boom) - 1) for i in range(len(boom))], p.wall, 8)
    ft.lathe(p, [(0.0, -0.3), (0.13, -0.3), (0.16, 0.05), (0.32, 0.12), (0.32, 0.18), (0.0, 0.2)], p.wall, 12,
             matrix=ak.axis(feed, d), soft=False)
    ak.light_dot(p, feed + d * 0.205, d, 0.12, 0.03, 10)


CAB = Vector((-0.3, -2.3, 0.0))


def _cabinet(p):
    """设备柜：六棱收分柜体（深色底座、腰箍与倒角顶）+ 正面门缝、竖冷光条与三颗状态灯。返回工位。"""
    c = CAB
    z = DECK
    prof = [(0.0, z), (0.74, z), (0.74, z + 0.14), (0.64, z + 0.16), (0.62, z + 1.0), (0.66, z + 1.02), (0.66, z + 1.12),
            (0.62, z + 1.14), (0.6, z + 1.78), (0.46, z + 1.96), (0.0, z + 1.98)]
    slots = [p.roof, p.roof, p.roof, p.wall, p.roof, p.roof, p.roof, p.wall, p.roof, p.roof]
    ft.lathe(p, prof, slots, 6, center=(c.x, c.y, 0.0), soft=False)
    flat = 0.61 * math.cos(math.pi / 6)
    m = ak.facing(c.x, c.y - flat, 0.0, z)
    hd.oblock(p, m, (0.0, 0.0, 1.45), (0.025, 0.05, 0.6), p.roof, facet=True)
    hd.oblock(p, m, (0.0, 0.0, 0.58), (0.025, 0.05, 0.78), p.roof, facet=True)
    hd.oblock(p, m, (-0.2, 0.0, 1.45), (0.04, 0.045, 0.55), p.glow, facet=True)
    for k in range(3):
        ak.light_dot(p, m @ Vector((0.2, 0.012, 1.62 - k * 0.13)), m.to_3x3() @ Vector((0, 1, 0)), 0.035, 0.03, 6)
    return Vector((c.x, c.y - 0.95, DECK))


def _conduits(p):
    """成对导管：设备柜背后沿甲板 45° 走线到塔墩与转台墩，每米一道深色卡箍。"""
    z = DECK + 0.06
    runs = [[(-0.44, -1.85), (-0.44, -1.2), (-1.14, -0.5), (-1.45, -0.5)],
            [(-0.16, -1.85), (-0.16, -1.25), (0.44, -0.65), (1.12, -0.65)]]
    for run in runs:
        for off in (-0.06, 0.06):
            pts = [Vector((x + off, y, z)) for x, y in run]
            path = ak.conduit(p, pts, 0.05, p.roof, samples=3, segments=6)
        for k in range(1, len(path) - 1, 3):
            q = path[k]
            t = (path[k + 1] - path[k - 1]).normalized()
            hd.oblock(p, Matrix.Translation(q - Vector((0.07, 0, 0))) @ Matrix.Rotation(math.atan2(t.y, t.x), 4, "Z"), (0, 0, 0.0),
                      (0.08, 0.34, 0.13), p.roof, facet=True)


def antenna_array():
    """天线阵列：台座 + 相控阵塔 + 碟形天线 + 设备柜 + 导管。"""
    p = ak.new_piece("alien-antenna-array")
    _base(p)
    _tower(p)
    _dish(p)
    work = _cabinet(p)
    _conduits(p)
    facet_small_boxes(p)
    p.socket("socket.work.0", work)
    return hd.finish_hd(p, rust_height=0.8, hard_angle=25.0)
