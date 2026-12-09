"""战前档案库的土堤附属与 2964 年拾荒营地：土堤碎块、战前围栏残迹、上堤小路、通风竖井、逃生口与潜望塔、
倒塌天线阵、测量标志、门前营地。

核心职责：土堤上半埋的混凝土碎块；三座方形混凝土通风竖井带锈铁蘑菇帽（一顶被掀歪）；天线阵——两座三腿格构桅杆
          （横担振子、拉线与地锚，一根拉线断垂）、一座折成两截倒伏在堤顶与坡上的桅杆（底座残桩与弯断的腿）、一面锈蚀抛物面
          天线；测量标志——堤顶战前三角点石柱与铜/锈标牌、拾荒者插下的带布条测量桩、门前两根带锈箍的界桩；门前营地——
          靠左挡墙的橄榄色苫布披棚（立杆、拉绳与地钉、棚下铺盖与箱桌、提灯）、烧火铁桶（挂点 smoke.0）、伸进门缝的绞车钢缆、
          锈铁货箱堆（一只开盖）、靠墙与平放的两架梯子、发电机与灯杆吊灯。
交互契约：各函数把几何写入同一 Piece；berm_h(x, y) 由 buildings_hd_archive_vault 提供（土堤高度，用于落地）；
          槽 concrete=混凝土、moss=苔藓（土堤、苫布、铺盖、布条）、rust=锈铁。
约束与禁忌：几何 z ≥ −1.0、|x|,|y| ≤ 11.25；不写文字；随机数只用调用方的固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_civic2 as c2
import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_stonework import box, cols, crate, member, sandbag
from frontier_kit import UP


def _ground(berm_h, x: float, y: float) -> float:
    return max(0.0, berm_h(x, y))


def lattice_between(p, a, b, r0: float, r1: float, slot: str, panels: int = 7, phase: float = 0.0):
    """任意两点间的三腿格构杆：三根主腿、每节横隔与之字斜撑（4 棱细管省面）。"""
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    u = axis.cross(Vector((0.0, 0.0, 1.0)) if abs(axis.z) < 0.9 else Vector((1.0, 0.0, 0.0))).normalized()
    v = axis.cross(u)

    def at(k, t):
        ang = phase + 2 * math.pi * k / 3
        r = r0 + (r1 - r0) * t
        return a.lerp(b, t) + (u * math.cos(ang) + v * math.sin(ang)) * r

    for k in range(3):
        ft.tube(p, at(k, 0.0), at(k, 1.0), 0.04, slot, 5, soft=False)
    for i in range(panels):
        t0, t1 = i / panels, (i + 1) / panels
        for k in range(3):
            ft.tube(p, at(k, t1), at((k + 1) % 3, t1), 0.018, slot, 4, soft=False)
            ft.tube(p, at(k, t0), at((k + 1) % 3, t1), 0.015, slot, 4, soft=False)


# ---------------------------------------------------------------------------
# 土堤附属
# ---------------------------------------------------------------------------

def berm_rubble(p, concrete, rng: random.Random, berm_h):
    """土堤上半埋的碎块与门前两堆碎渣。"""
    placed = 0
    while placed < 32:
        x, y = rng.uniform(-9.5, 9.5), rng.uniform(-1.0, 9.6)
        h = berm_h(x, y)
        if h < 0.4:
            continue
        s = rng.uniform(0.35, 0.85)
        ft.stone(p, (x, y, h + s * 0.08), (s * 1.3, s, s * 0.6), concrete, rng, yaw=rng.uniform(0, math.pi),
                 pitch=rng.uniform(-0.3, 0.3), roll=rng.uniform(-0.3, 0.3), chamfer=0.25, jitter=0.06)
        placed += 1
    for cx, cy in ((-8.7, -6.4), (8.9, -6.9)):
        dk.rubble(p, (cx, cy, 0.0), 0.8, concrete, rng, count=5, size=(0.2, 0.5), flat=0.45)


def perimeter_fence(p, concrete, rust, rng: random.Random, berm_h):
    """战前围栏残迹：沿土堤左右坡脚的角钢立柱（混凝土墩，部分歪斜、一根倒地）与三道下垂铁丝（缺段）。"""
    for side, ys in ((-1, (-5.6, -3.0, -0.4, 2.2, 4.8, 7.4)), (1, (-5.2, -2.6, 0.0, 2.6, 5.2, 7.8))):
        tops = []
        for k, y in enumerate(ys):
            x = side * 10.25
            g = _ground(berm_h, x, y)
            box(p, (x, y, g + 0.1), (0.3, 0.3, 0.35), concrete)
            lean = Vector((side * rng.uniform(0.0, 0.25), rng.uniform(-0.15, 0.15), 1.0)).normalized()
            if side == 1 and k == 3:
                lean = Vector((0.15, 0.95, 0.12)).normalized()
            top = Vector((x, y, g + 0.2)) + lean * 1.9
            member(p, (x, y, g + 0.15), top, 0.07, 0.07, rust, up=(0, 1, 0))
            ft.tube(p, top, top + Vector((-side * 0.25, 0, 0.2)), 0.02, rust, 4, soft=False)
            tops.append((Vector((x, y, g + 0.2)), lean))
        for (b0, l0), (b1, l1) in zip(tops[:-1], tops[1:]):
            for h in (0.6, 1.2, 1.75):
                if rng.random() < 0.25:
                    continue
                dk.wire(p, b0 + l0 * h, b1 + l1 * h, rust, sag=0.18, radius=0.008, steps=5)


def scav_trail(p, concrete, rust, moss, rng: random.Random, berm_h):
    """拾荒者踩出的上堤小路：自左挡墙外侧坡脚斜上堤顶，坡面铺一串铁皮/木板踏板，一侧钉木桩拉扶绳。"""
    a, b = Vector((-9.4, -5.0, 0.0)), Vector((-5.5, 1.8, 0.0))
    n = 12
    stakes = []
    for k in range(n + 1):
        q = a.lerp(b, k / n) + Vector((0.35 * math.sin(k * 0.9), 0.0, 0.0))
        g = _ground(berm_h, q.x, q.y)
        if k < n:
            hd.oblock(p, ft.place((q.x, q.y, g + 0.03), math.atan2(b.y - a.y, b.x - a.x) + math.pi / 2 + rng.uniform(-0.2, 0.2), 0.0,
                                  0.0), (0, 0, 0), (0.75, 0.32, 0.05), rust, facet=True)
        if k % 2 == 0:
            s = Vector((q.x - 0.55, q.y + 0.3, g))
            s.z = _ground(berm_h, s.x, s.y)
            ft.tube(p, s - UP * 0.2, s + UP * 0.85, 0.03, rust, 5)
            stakes.append(s + UP * 0.78)
    for s0, s1 in zip(stakes[:-1], stakes[1:]):
        ft.rope(p, s0, s1, moss, 0.012, 0.12, 5, 4)


def vent_shafts(p, concrete, rust, berm_h):
    """方形混凝土通风竖井：井身、压顶、锈铁颈管与格栅、蘑菇帽（最后一顶被掀歪）。"""
    for x, y, rise, tilt in ((-4.4, 4.6, 1.8, 0.0), (3.9, 6.4, 2.2, 0.0), (-0.6, 8.3, 1.5, 0.42)):
        g = berm_h(x, y)
        top = g + rise
        box(p, (x, y, (g - 0.7 + top) / 2), (1.1, 1.1, top - g + 0.7), concrete, facet=False)
        box(p, (x, y, top + 0.08), (1.36, 1.36, 0.16), concrete)
        ft.lathe(p, [(0.0, top + 0.16), (0.36, top + 0.16), (0.36, top + 0.66), (0.0, top + 0.66)], rust, 10, center=(x, y, 0), soft=True)
        for k in range(8):
            a = 2 * math.pi * k / 8
            ft.tube(p, (x + math.cos(a) * 0.44, y + math.sin(a) * 0.44, top + 0.17), (x + math.cos(a) * 0.44, y + math.sin(a) * 0.44, top + 0.62),
                    0.018, rust, 4, soft=False)
        m = Matrix.Translation((x, y, top + 0.6)) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Translation((0.3 if tilt else 0.0, 0, 0))
        ft.lathe(p, [(0.0, 0.0), (0.82, 0.0), (0.82, 0.1), (0.56, 0.32), (0.0, 0.42)], rust, 12, matrix=m, soft=True)


def berm_details(p, concrete, rust, berm_h):
    """土堤顶：应急逃生口（混凝土圈 + 锈舱盖与转轮）、观察潜望塔（矮混凝土墩 + 锈穹顶与观察缝）、
    后坡露出的一段被掩埋库体的混凝土顶缘。"""
    x, y = 2.2, 3.1
    g = berm_h(x, y)
    ft.lathe(p, [(0.0, g - 0.4), (0.85, g - 0.4), (0.85, g + 0.35), (0.62, g + 0.42), (0.0, g + 0.42)], concrete, 12, center=(x, y, 0),
             soft=False)
    hatch = Matrix.Translation((x - 0.55, y, g + 0.45)) @ Matrix.Rotation(-0.35, 4, "Y") @ Matrix.Translation((0.55, 0, 0))
    ft.lathe(p, [(0.0, 0.0), (0.6, 0.0), (0.6, 0.08), (0.5, 0.14), (0.0, 0.16)], rust, 12, matrix=hatch, soft=False)
    dk.handwheel(p, hatch @ Vector((0, 0, 0.22)), hatch.to_3x3() @ UP, 0.22, rust)
    for s in (-1, 1):
        box(p, (x - 0.6, y + s * 0.25, g + 0.47), (0.16, 0.1, 0.12), rust)
    x, y = -5.6, 2.6
    g = berm_h(x, y)
    box(p, (x, y, g + 0.2), (1.5, 1.5, 1.2), concrete, facet=False)
    ft.lathe(p, [(0.0, g + 0.8), (0.62, g + 0.8), (0.62, g + 1.1), (0.5, g + 1.45), (0.25, g + 1.65), (0.0, g + 1.7)], rust, 12,
             center=(x, y, 0), soft=True)
    for a in (-0.6, 0.0, 0.6):
        q = Vector((x + math.sin(a) * 0.6, y - math.cos(a) * 0.6, g + 1.18))
        hd.oblock(p, cols(q, (math.cos(a), math.sin(a), 0), (math.sin(a), -math.cos(a), 0), UP), (0, 0, 0), (0.3, 0.06, 0.07), rust,
                  facet=True)
    for xx in (-3.2, 3.6):
        y = 9.0
        g = berm_h(xx, y)
        hd.faces_hexa(p, [Vector((xx + dx, y + dy, z)) for z in (g - 0.6, g + 0.35) for dy in (-0.35, 0.35) for dx in (-1.6, 1.6)],
                      concrete)
    # 右挡墙外侧半埋的六角碉堡：墙身、内收的射击缝带、厚顶板与顶上潜望镜管。
    x, y = 9.45, -4.3
    g = max(0.0, berm_h(x, y))
    ft.lathe(p, [(0.0, -0.4), (1.25, -0.4), (1.25, 1.0), (1.05, 1.02), (1.05, 1.22), (1.3, 1.25), (1.3, 1.6), (0.0, 1.6)], concrete, 6,
             center=(x, y, 0), soft=False)
    ft.lathe(p, [(0.0, 1.6), (0.12, 1.6), (0.12, 2.1), (0.2, 2.15), (0.2, 2.3), (0.0, 2.3)], rust, 8, center=(x, y, 0), soft=False)


def antenna_array(p, concrete, rust, rng: random.Random, berm_h):
    """天线阵：两座立着的三腿桅杆（横担、拉线、地锚，一根断线下垂）、一座折断倒伏的桅杆、一面锈抛物面天线。"""
    for x, y, height, phase in ((5.8, 4.8, 6.4, 0.3), (-6.4, 6.0, 5.2, 1.1)):
        g = _ground(berm_h, x, y)
        box(p, (x, y, g + 0.05), (1.3, 1.3, 0.7), concrete, facet=False)
        top = Vector((x, y, g + height))
        lattice_between(p, (x, y, g + 0.4), top, 0.42, 0.16, rust, panels=7, phase=phase)
        ft.tube(p, top, top + UP * 1.3, 0.03, rust, 5)
        for dz, span in ((0.2, 1.4), (0.9, 0.9)):
            ft.tube(p, top + Vector((-span, 0, dz)), top + Vector((span, 0, dz)), 0.022, rust, 4, soft=False)
            for s in (-1, 1):
                ft.tube(p, top + Vector((s * span, 0, dz)), top + Vector((s * span, 0, dz - 0.35)), 0.014, rust, 4, soft=False)
        for k in range(3):
            a = phase + 2 * math.pi * k / 3 + 0.5
            ax, ay = x + math.cos(a) * 3.4, y + math.sin(a) * 3.4
            ax, ay = max(-10.4, min(10.4, ax)), max(-6.0, min(10.2, ay))
            ag = _ground(berm_h, ax, ay)
            box(p, (ax, ay, ag + 0.08), (0.4, 0.4, 0.35), concrete)
            hi = top - UP * 0.6
            if k == 2 and phase > 1.0:
                ft.sweep(p, [hi, hi + (Vector((ax, ay, ag)) - hi) * 0.3, hi + Vector((0.15, 0.1, -2.6))], 0.01, rust, 4, soft=False)
            else:
                dk.wire(p, hi, (ax, ay, ag + 0.25), rust, sag=0.12, radius=0.01, steps=5)
    # 倒伏的桅杆：残桩底座、弯断腿、两截横卧杆身。
    bx, by = 1.2, 5.6
    g0 = _ground(berm_h, bx, by)
    box(p, (bx, by, g0 + 0.05), (1.3, 1.3, 0.7), concrete, facet=False)
    for k in range(3):
        a = 2 * math.pi * k / 3
        foot = Vector((bx + math.cos(a) * 0.4, by + math.sin(a) * 0.4, g0 + 0.38))
        ft.sweep(p, [foot, foot + Vector((0, 0, 0.5)), foot + Vector((-0.35, -0.15, 0.75))], 0.04, rust, 5, soft=False)
    d = Vector((-1.0, -0.42, 0.0)).normalized()
    a0 = Vector((bx, by, g0 + 0.7)) + d * 0.6
    e1 = Vector((bx, by, 0)) + d * 5.4
    e1.z = _ground(berm_h, e1.x, e1.y) + 0.42
    e2 = e1 + Vector((d.x * 0.9 - d.y * 0.5, d.y * 0.9 + d.x * 0.5, 0)).normalized() * 4.0
    e2.z = _ground(berm_h, e2.x, e2.y) + 1.2
    lattice_between(p, a0, e1, 0.4, 0.32, rust, panels=6, phase=0.4)
    lattice_between(p, e1 + (e2 - e1).normalized() * 0.2, e2, 0.3, 0.17, rust, panels=5, phase=1.3)
    ft.tube(p, e2, e2 + (e2 - e1).normalized() * 1.1, 0.03, rust, 5)
    # 两座只剩下半截的桅杆残桩（顶端扭断），横担掉在脚下。
    for sx, sy, hgt, yaw in ((-8.0, 7.4, 2.4, 0.4), (7.2, 8.3, 1.8, -0.9)):
        g = _ground(berm_h, sx, sy)
        box(p, (sx, sy, g + 0.05), (1.1, 1.1, 0.6), concrete, facet=False)
        lattice_between(p, (sx, sy, g + 0.35), (sx + 0.15, sy - 0.1, g + hgt), 0.38, 0.3, rust, panels=3, phase=yaw)
        tip = Vector((sx + 0.15, sy - 0.1, g + hgt))
        ft.sweep(p, [tip, tip + Vector((0.2, 0.1, 0.35)), tip + Vector((0.55, 0.0, 0.3))], 0.035, rust, 5, soft=False)
        a = Vector((sx + 1.0, sy - 0.9, 0)) + Vector((math.cos(yaw), math.sin(yaw), 0)) * 0.9
        b = Vector((sx + 1.0, sy - 0.9, 0)) - Vector((math.cos(yaw), math.sin(yaw), 0)) * 0.9
        a.z, b.z = _ground(berm_h, a.x, a.y) + 0.05, _ground(berm_h, b.x, b.y) + 0.05
        ft.tube(p, a, b, 0.03, rust, 5)
    # 锈蚀抛物面天线：底座、立柱、叉架、碟面（背肋）、馈源三脚。
    dx, dy = 4.3, 1.4
    g = _ground(berm_h, dx, dy)
    box(p, (dx, dy, g + 0.1), (1.0, 1.0, 0.6), concrete, facet=False)
    ft.tube(p, (dx, dy, g + 0.3), (dx, dy, g + 1.8), 0.12, rust, 8)
    aim = Vector((0.45, -0.6, 0.66)).normalized()
    m = dk.axis(Vector((dx, dy, g + 2.0)) - aim * 0.2, aim)
    prof = [(0.0, 0.0), (0.5, 0.06), (1.0, 0.24), (1.45, 0.52), (1.5, 0.56), (1.44, 0.6), (0.98, 0.32), (0.48, 0.13), (0.0, 0.08)]
    ft.lathe(p, prof, rust, 16, matrix=m, soft=True)
    for k in range(3):
        a = 2 * math.pi * k / 3
        rim = m @ Vector((math.cos(a) * 1.3, math.sin(a) * 1.3, 0.45))
        ft.tube(p, rim, m @ Vector((0, 0, 1.25)), 0.018, rust, 4, soft=False)
    ft.lathe(p, [(0.0, 1.2), (0.1, 1.2), (0.1, 1.4), (0.0, 1.4)], rust, 8, matrix=m, soft=False)
    member(p, (dx, dy, g + 1.8), Vector((dx, dy, g + 2.0)) - aim * 0.15, 0.2, 0.12, rust)


def survey_markers(p, concrete, rust, moss, berm_h):
    """测量标志：堤顶三角点石柱（锈标牌、中心钉）、拾荒者测量桩（布条）、门前两根带锈箍界桩。"""
    x, y = -2.3, 2.2
    g = _ground(berm_h, x, y)
    dk.frustum(p, (x, y), (0.7, 0.7), (0.42, 0.42), g - 0.3, g + 1.25, concrete)
    box(p, (x, y, g + 1.27), (0.3, 0.3, 0.04), rust)
    ft.lathe(p, [(0.0, g + 1.29), (0.04, g + 1.29), (0.03, g + 1.36), (0.0, g + 1.38)], rust, 6, center=(x, y, 0), soft=True)
    rng = random.Random(7)
    for sx, sy in ((-9.4, -5.3), (9.6, -5.6), (-7.6, 8.7), (8.0, 8.8), (-1.8, 9.6)):
        g = _ground(berm_h, sx, sy)
        ft.tube(p, (sx, sy, g - 0.2), (sx + 0.05, sy, g + 1.45), 0.022, rust, 5)
        ft.strip(p, (sx + 0.05, sy, g + 1.38), 0.32, 0.06, moss, rng, wind=(1.0, 0.25), steps=3)
    for sx in (-8.1, 8.2):
        box(p, (sx, -7.15, 0.45), (0.26, 0.26, 0.9), concrete, facet=False)
        for z in (0.55, 0.75):
            box(p, (sx, -7.15, z), (0.28, 0.28, 0.08), rust)


# ---------------------------------------------------------------------------
# 门前拾荒营地
# ---------------------------------------------------------------------------

def _tarp_shelter(p, moss, rust, rng: random.Random, wing_in, wing_top):
    """靠左挡墙的苫布披棚：苫布一边压在墙头/挂在墙面，一边搭在三根立杆的横杆上并垂下一段；拉绳、地钉、铺盖、箱桌与提灯。"""
    ys = [-2.55 - 2.9 * i / 5 for i in range(6)]
    pole_x, pole_z = -4.45, 1.55
    grid = []
    for i, y in enumerate(ys):
        wx = -wing_in(y) + 0.1
        wz = min(2.05, wing_top(y) + 0.08)
        row = []
        for j, t in enumerate((0.0, 0.33, 0.66, 1.0)):
            x = wx + (pole_x - wx) * t
            z = wz + (pole_z - wz) * t - 0.12 * math.sin(math.pi * t) - 0.05 * math.sin(math.pi * i / 5)
            row.append(Vector((x, y, z + rng.uniform(-0.02, 0.02))))
        row.append(Vector((pole_x + 0.22, y, pole_z - 0.45 - 0.08 * (i % 2))))
        grid.append(row)
    ft.panel(p, grid, 0.02, moss)
    for y in (ys[0] + 0.05, (ys[0] + ys[-1]) / 2, ys[-1] - 0.05):
        ft.tube(p, (pole_x, y, 0.12), (pole_x, y, pole_z + 0.08), 0.035, rust, 6)
        ft.tube(p, (pole_x, y, pole_z + 0.02), (pole_x + 1.05, y + 0.15, 0.14), 0.008, rust, 3, soft=False)
        box(p, (pole_x + 1.07, y + 0.15, 0.2), (0.04, 0.04, 0.2), rust)
    ft.tube(p, (pole_x, ys[0] + 0.05, pole_z - 0.02), (pole_x, ys[-1] - 0.05, pole_z - 0.02), 0.03, rust, 5)
    for k, (x, y0, y1) in enumerate(((-5.9, -2.9, -4.7), (-5.25, -3.0, -4.9))):
        ft.tube(p, (x, y0, 0.3), (x, y1, 0.3), 0.15 + 0.02 * k, moss, 8)
        ft.lathe(p, [(0.0, 0.0), (0.17, 0.0), (0.17, 0.06), (0.0, 0.06)], moss, 8, matrix=dk.axis((x, y0 + 0.02, 0.3), (0, -1, 0)))
    crate(p, -4.85, -5.3, 0.13, (0.6, 0.45, 0.42), 0.2, rust)
    c2.lantern(p, -4.85, -5.3, 0.99, 0.11, 0.22, rust, rust)


def ridge_tent(p, moss, rust, at, yaw: float, length: float = 2.2, width: float = 1.7, height: float = 1.25):
    """小人字帐篷：两端 A 字杆、脊杆、两片带下垂的帐面、后端封片、门帘半掀、拉绳与地钉。"""
    m = Matrix.Translation(Vector(at)) @ Matrix.Rotation(yaw, 4, "Z")
    hw, hl = width / 2, length / 2
    for s in (-1, 1):
        for side in (-1, 1):
            ft.tube(p, m @ Vector((s * hl, side * hw, 0.0)), m @ Vector((s * hl, 0.0, height)), 0.02, rust, 4, soft=False)
        ft.tube(p, m @ Vector((s * hl, 0.0, height)), m @ Vector((s * (hl + 0.6), 0.0, 0.02)), 0.006, rust, 3, soft=False)
    ft.tube(p, m @ Vector((-hl - 0.08, 0, height)), m @ Vector((hl + 0.08, 0, height)), 0.02, rust, 4, soft=False)
    for side in (-1, 1):
        grid = [[m @ Vector((x, side * hw * t, height * (1 - t) - 0.04 * math.sin(math.pi * t) + 0.02)) for t in (0.0, 0.35, 0.7, 1.0)]
                for x in (-hl - 0.05, -hl / 3, hl / 3, hl + 0.05)]
        ft.panel(p, grid, 0.015, moss)
    ft.panel(p, [[m @ Vector((-hl - 0.03, y, z)) for y in (-hw * (1 - z / height), 0.0, hw * (1 - z / height))] for z in (0.02, height * 0.5, height - 0.02)],
             0.015, moss)
    ft.panel(p, [[m @ Vector((hl + 0.03 + 0.25 * (1 - z / height), y, z)) for y in (0.0, hw * 0.5 * (1 - z / height), hw * (1 - z / height))]
                 for z in (0.02, height * 0.5, height - 0.02)], 0.015, moss)


def scavenger_camp(p, concrete, moss, rust, rng: random.Random, wing_in, wing_top, ladder_top: float):
    """门前营地：苫布披棚、烧火桶、绞车与伸进门缝的钢缆、货箱堆、两架梯子、发电机与灯杆吊灯。
    wing_in/wing_top 为挡土墙内侧线与墙顶高度函数，ladder_top 为端墙侧段压顶高度。"""
    _tarp_shelter(p, moss, rust, rng, wing_in, wing_top)
    ridge_tent(p, moss, rust, (1.35, -5.85, 0.12), 0.05)
    bx, by = -3.0, -6.05
    dk.drum(p, (bx, by, 0.13), rust)
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.3
        ft.tube(p, (bx + math.cos(a) * 0.12, by + math.sin(a) * 0.12, 0.9), (bx + math.cos(a) * 0.2, by + math.sin(a) * 0.2, 1.06),
                0.03, rust, 4, soft=False)
    p.soot_points.append((bx, by, 1.15))
    p.socket("socket.smoke.0", (bx, by, 1.05))
    # 绞车：滑橇、侧板、卷筒与缆、摇把；钢缆沿地面伸进左扇门旁的门缝，一直拖进隧道。
    wx, wy, z0 = -0.6, -4.85, 0.13
    for s in (-1, 1):
        member(p, (wx + s * 0.45, wy - 0.7, z0 + 0.06), (wx + s * 0.45, wy + 0.7, z0 + 0.06), 0.12, 0.12, rust)
        hd.oblock(p, Matrix.Translation((wx + s * 0.42, wy, z0 + 0.45)), (0, 0, 0), (0.05, 0.75, 0.7), rust)
    drum_m = dk.axis((wx - 0.37, wy, z0 + 0.5), (1, 0, 0))
    ft.lathe(p, [(0.0, 0.0), (0.3, 0.0), (0.3, 0.05), (0.2, 0.06), (0.2, 0.68), (0.3, 0.69), (0.3, 0.74), (0.0, 0.74)], rust, 12,
             matrix=drum_m, soft=False)
    ft.lathe(p, [(0.22, 0.08), (0.24, 0.08), (0.24, 0.66), (0.22, 0.66)], rust, 12, matrix=drum_m, soft=True, loop=True)
    crank = Vector((wx + 0.48, wy, z0 + 0.5))
    ft.tube(p, crank, crank + Vector((0.12, 0, 0)), 0.03, rust, 5)
    member(p, crank + Vector((0.12, 0, 0)), crank + Vector((0.12, 0.05, -0.35)), 0.05, 0.03, rust)
    ft.tube(p, crank + Vector((0.12, 0.05, -0.35)), crank + Vector((0.3, 0.05, -0.35)), 0.02, rust, 5)
    cable = [Vector((wx, wy + 0.25, z0 + 0.72)), Vector((wx + 0.1, wy + 1.2, 0.2)), Vector((-0.1, -2.6, 0.17)),
             Vector((0.3, -1.0, 0.17)), Vector((0.5, 1.2, 0.07)), Vector((0.2, 2.6, 0.06))]
    ft.sweep(p, ft.curve(cable, 3), 0.022, rust, 5)
    for s in (-1, 1):
        ft.sweep(p, [Vector((wx + s * 0.45, wy - 0.7, z0 + 0.1)), Vector((wx + s * 0.6, wy - 1.3, 0.16))], 0.02, rust, 4)
        box(p, (wx + s * 0.6, wy - 1.35, 0.18), (0.08, 0.08, 0.12), rust)
    # 货箱堆（一只开盖，盖子斜靠）。
    for x, y, z, size, yaw in ((4.75, -3.1, 0.14, (0.8, 0.55, 0.5), 0.1), (4.8, -3.15, 0.64, (0.62, 0.45, 0.4), -0.15),
                               (5.5, -4.1, 0.14, (0.7, 0.5, 0.45), 0.4), (4.5, -4.3, 0.14, (0.55, 0.42, 0.4), -0.3)):
        crate(p, x, y, z, size, yaw, rust)
    box(p, (5.1, -5.45, 0.36), (0.9, 0.6, 0.44), rust, yaw=0.25, facet=False)
    hd.oblock(p, ft.place((5.25, -5.9, 0.42), 0.25, 0.0, -1.05), (0, 0, 0), (0.95, 0.04, 0.62), rust)
    # 梯子：一架靠在端墙右侧上压顶，一架平放在坪上。
    dk.ladder(p, (5.3, -2.75, 0.16), (5.3, -1.86, ladder_top), (1, 0, 0), rust, 0.46, 0.3, 0.022)
    dk.ladder(p, (6.05, -2.4, 0.17), (6.85, -5.2, 0.19), (0.96, 0.27, 0.0), rust, 0.42, 0.3, 0.022)
    # 发电机（散热片、排气管）与灯杆吊灯，电缆引向门内。
    gx, gy = 6.15, -6.1
    box(p, (gx, gy, 0.32), (0.95, 0.55, 0.6), rust, facet=False)
    for k in range(5):
        box(p, (gx - 0.3 + k * 0.15, gy - 0.29, 0.34), (0.04, 0.04, 0.45), rust)
    ft.sweep(p, [Vector((gx + 0.35, gy, 0.6)), Vector((gx + 0.35, gy, 0.95)), Vector((gx + 0.55, gy, 1.05))], 0.035, rust, 6)
    p.soot_points.append((gx + 0.6, gy, 1.05))
    lx, ly = 2.7, -6.2
    ft.tube(p, (lx, ly, 0.12), (lx, ly, 3.9), 0.05, rust, 6)
    member(p, (lx, ly, 3.75), (lx + 0.85, ly, 3.75), 0.06, 0.06, rust)
    member(p, (lx, ly, 3.3), (lx + 0.55, ly, 3.73), 0.04, 0.04, rust)
    c2.hanging_lamp(p, lx + 0.78, ly, 3.72, 0.2, rust)
    ft.sweep(p, ft.curve([(gx - 0.45, gy, 0.35), (4.4, -6.45, 0.17), (lx + 0.1, ly - 0.1, 0.2), (lx + 0.05, ly, 3.5)], 2), 0.015, rust, 4)
    ft.sweep(p, ft.curve([(lx, ly, 3.6), (0.9, -4.2, 3.0), (0.0, -2.4, 3.3), (0.3, -0.8, 3.8), (0.4, 1.0, 4.2)], 3), 0.014, rust, 4)
    # 通道口橄榄色沙袋矮墙（防兽群夜袭），中间留出车道；两只电缆盘、一辆装着图筒箱的手推车。
    for x0, x1 in ((-7.3, -2.2), (2.2, 7.3)):
        for row in range(3):
            n = int((x1 - x0) / 0.6)
            for i in range(n - (row % 2)):
                if row == 2 and (i < 1 or i > n - 3):
                    continue
                x = x0 + 0.3 + i * (x1 - x0 - 0.6) / max(1, n - 1) + 0.3 * (row % 2)
                sandbag(p, (x, -7.05 + rng.uniform(-0.04, 0.04), 0.02 + row * 0.15), 0.0, moss, rng, length=0.6, width=0.34, height=0.17)
    for k, (rx, ry) in enumerate(((1.7, -2.6), (2.25, -2.95))):
        reel = dk.axis((rx, ry - 0.25, 0.75), (0, 1, 0))
        ft.lathe(p, [(0.0, 0.0), (0.6, 0.0), (0.6, 0.06), (0.25, 0.08), (0.25, 0.42), (0.6, 0.44), (0.6, 0.5), (0.0, 0.5)], rust, 14,
                 matrix=reel, soft=False)
        ft.lathe(p, [(0.25, 0.1), (0.46 - 0.08 * k, 0.1), (0.46 - 0.08 * k, 0.4), (0.25, 0.4)], rust, 14, matrix=reel, soft=True, loop=True)
    cart = Matrix.Translation((-2.2, -3.0, 0.62)) @ Matrix.Rotation(-0.4, 4, "Z")
    hd.oblock(p, cart, (0, 0, 0), (1.3, 0.75, 0.06), rust)
    for s in (-1, 1):
        hd.oblock(p, cart, (0, s * 0.36, 0.14), (1.3, 0.04, 0.24), rust, facet=True)
        ft.lathe(p, [(0.0, -0.04), (0.3, -0.04), (0.3, 0.04), (0.0, 0.04)], rust, 12, matrix=cart @ dk.axis((0.15, s * 0.44, -0.2), (0, s, 0)),
                 soft=False)
        ft.tube(p, cart @ Vector((-0.65, s * 0.3, 0.05)), cart @ Vector((-1.2, s * 0.3, 0.3)), 0.025, rust, 5)
    hd.oblock(p, cart, (-0.5, 0.0, -0.27), (0.06, 0.06, 0.45), rust, facet=True)
    case = cart @ Matrix.Translation((0.1, 0.0, 0.05))
    hd.oblock(p, case, (0, 0, 0.18), (0.9, 0.55, 0.3), rust)
    for k in range(5):
        ft.tube(p, case @ Vector((-0.36, -0.2 + k * 0.1, 0.4)), case @ Vector((0.36, -0.2 + k * 0.1, 0.43 + 0.02 * (k % 2))), 0.045,
                moss, 8)
