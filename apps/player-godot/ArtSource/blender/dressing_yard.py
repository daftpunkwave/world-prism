"""堆场与水泵类装点资产：锈蚀集装箱堆、油罐区、简易风力水泵（转子为独立子节点 Rotor）。

核心职责：集装箱=梯形瓦楞侧壁/端壁 + 浅瓦楞顶 + 角柱、上下边梁与角件 + 双开门（锁杆、凸轮座、铰链，可半开）；五只箱两层错叠，
          其中一只改作住人（烟囱、开门、踏板）；油罐区=防火堤（踏步翻越、缺口与碎块）+ 锥顶罐（护笼爬梯、罐顶护栏、液位标尺、
          人孔、补板与凹陷）+ 拱顶罐（螺旋梯）+ 出油管汇、闸阀、泵组与越堤管、装车立管；风泵=角钢塔架、平台与护栏、转台机头、
          尾舵、抽水杆与泵头、木桶水箱与饮水槽，多叶转子另成子节点。
交互契约：返回 (对象, extra)；风泵 extra.children=[Rotor]，Rotor 轴心在轮毂、绕局部 Z（glTF）旋转，叶轮朝 +Z 迎风。
          材质槽：集装箱 wall=褪色涂装、roof=重锈板、trim=锈铁五金；油罐 wall=褪色白漆罐体、roof=混凝土、trim=锈铁管件；
          风泵 wall=镀锌涂装、roof=木、trim=锈铁。
约束与禁忌：不写箱号与可读文字；改作住人的集装箱只加烟熏点，不发光。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import UP, place

WIDTH, HEIGHT = 2.44, 2.59


def _leaf(p, hinge, u, normal, width, slot, hw, flip):
    """集装箱门扇：hinge 为铰边底点，u 指向自由边，normal 朝外；flip 用于右扇保持右手系。"""
    h = HEIGHT - 0.4
    c1 = -u if flip else u
    m = Matrix(((c1.x, 0, normal.x, 0), (c1.y, 0, normal.y, 0), (c1.z, 1, normal.z, 0), (0, 0, 0, 1)))
    m.translation = hinge + u * (width / 2) + normal * 0.02
    dk.extrude(p, m, dk.corrugation(width - 0.04, 0.3, 0.025, 0.012), h, slot)
    for t in (0.3, 0.72):
        base = hinge + u * (width * t) + normal * 0.08
        ft.tube(p, base + UP * 0.05, base + UP * (h + 0.05), 0.022, hw, 6)
        for z in (0.12, h - 0.02):
            dk.block(p, dk.frame3(base + UP * z - normal * 0.03, u, UP), (0.09, 0.1, 0.07), hw, facet=True)
        ft.tube(p, base + UP * 1.05, base + UP * 1.05 + u * 0.22 + normal * 0.03, 0.016, hw, 5)
    for z in (0.35, 1.1, 1.85):
        dk.block(p, dk.frame3(hinge + UP * z + normal * 0.06, u, UP), (0.12, 0.05, 0.12), hw, facet=True)


def _ribbed(p, m: Matrix, width: float, height: float, slot: str, pitch: float = 0.28, depth: float = 0.04):
    """梯形瓦楞壁：薄底板 + 等距梯形肋（不倒角）；m 的局部 x 为横截方向、y 为顺楞方向、z 为外法线。"""
    dk.block(p, m @ Matrix.Translation((0.0, height / 2, -0.006)), (width, height, 0.012), slot)
    n = max(1, round(width / pitch))
    a, b = width / n * 0.26, width / n * 0.16
    for i in range(n):
        x = -width / 2 + (i + 0.5) * width / n
        dk.hexa(p, [m @ Vector((x + sx * rib_depth, y, z)) for z, rib_depth in ((0.0, a), (depth, b))
                    for y in (0.0, height) for sx in (-1, 1)],
                slot, facet=True)


def _container(p, origin, yaw: float, length: float, body: str, hw: str, doors=(0.0, 0.0), pitch: float = 0.0, roll: float = 0.0):
    """标准集装箱：底面中心在 origin，长度沿局部 +X，门端在 +X；doors=(左扇, 右扇) 开启角（弧度）。"""
    m = place(origin, yaw, pitch, roll)
    l2, w2 = length / 2, WIDTH / 2
    for sy in (-1, 1):
        dk.block(p, m @ Matrix.Translation((0, sy * (w2 - 0.08), 0.12)), (length, 0.16, 0.24), body)
        dk.block(p, m @ Matrix.Translation((0, sy * (w2 - 0.06), HEIGHT - 0.07)), (length, 0.12, 0.14), body)
    for sx in (-1, 1):
        dk.block(p, m @ Matrix.Translation((sx * (l2 - 0.08), 0, 0.12)), (0.16, WIDTH, 0.24), body)
        dk.block(p, m @ Matrix.Translation((sx * (l2 - 0.07), 0, HEIGHT - 0.08)), (0.14, WIDTH, 0.16), body)
        for sy in (-1, 1):
            dk.block(p, m @ Matrix.Translation((sx * (l2 - 0.08), sy * (w2 - 0.08), HEIGHT / 2)), (0.16, 0.16, HEIGHT), body)
            for z in (0.06, HEIGHT - 0.06):
                dk.block(p, m @ Matrix.Translation((sx * (l2 - 0.09), sy * (w2 - 0.09), z)), (0.19, 0.19, 0.13), hw)
    span = length - 0.32
    sides = (Matrix(((1, 0, 0, 0), (0, 0, -1, -(w2 - 0.05)), (0, 1, 0, 0.24), (0, 0, 0, 1))),
             Matrix(((-1, 0, 0, 0), (0, 0, 1, w2 - 0.05), (0, 1, 0, 0.24), (0, 0, 0, 1))))
    for side in sides:
        _ribbed(p, m @ side, span, HEIGHT - 0.38, body)
    rear = Matrix(((0, 0, -1, -(l2 - 0.05)), (-1, 0, 0, 0), (0, 1, 0, 0.24), (0, 0, 0, 1)))
    _ribbed(p, m @ rear, WIDTH - 0.3, HEIGHT - 0.38, body)
    roof = Matrix(((1, 0, 0, 0), (0, 1, 0, -(w2 - 0.1)), (0, 0, 1, HEIGHT - 0.05), (0, 0, 0, 1)))
    _ribbed(p, m @ roof, span, WIDTH - 0.2, body, 0.55, 0.025)
    dk.block(p, m @ Matrix.Translation((0, 0, 0.2)), (length - 0.3, WIDTH - 0.2, 0.05), hw)
    rot = m.to_3x3()
    door_x = l2 - 0.04
    leaf_w = WIDTH / 2 - 0.1
    for sy, angle, flip in ((-1, doors[0], False), (1, doors[1], True)):
        hinge = m @ Vector((door_x, sy * (w2 - 0.1), 0.24))
        u = rot @ Vector((math.sin(angle), -sy * math.cos(angle), 0.0))
        normal = rot @ Vector((math.cos(angle), sy * math.sin(angle), 0.0))
        _leaf(p, hinge, u, normal, leaf_w, body, hw, flip)
    return m


def container_stack():
    """锈蚀集装箱堆：两只 40 英尺箱并排、三只 20 英尺箱（一只落地斜放改作住人，两只叠在上层）；一只门半开、积雪可灌入，
    侧靠一架铁梯，落地箱顶有铁皮烟囱，门前托盘上两只油桶。"""
    asset = "container-stack"
    names = dk.slots(asset, ("trim.metal.painted", (0.4, 0.47, 0.52), 1.5, 1.0),
                     ("trim.metal.rust-plate", (0.56, 0.43, 0.34), 1.5, 1.0),
                     ("trim.metal.rust", (0.52, 0.4, 0.32), 1.0, 1.0))
    paint, rust, hw, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(6101)
    _container(p, (0.0, -1.35, 0.0), 0.0, 12.19, paint, hw)
    _container(p, (0.7, 1.48, 0.0), math.pi + 0.025, 12.19, rust, hw, doors=(math.radians(112), math.radians(28)))
    c = _container(p, (-5.6, -5.0, 0.0), math.pi + 0.38, 6.06, paint, hw, doors=(math.radians(96), math.radians(18)), roll=math.radians(1.5))
    _container(p, (-2.7, -1.3, HEIGHT + 0.01), 0.05, 6.06, rust, hw)
    _container(p, (3.6, 0.08, HEIGHT + 0.01), math.pi - 0.07, 6.06, paint, hw, doors=(math.radians(8), 0.0))
    stove = c @ Vector((-1.2, 0.4, HEIGHT - 0.02))
    ft.tube(p, stove, stove + UP * 1.4, 0.09, hw, 8)
    ft.lathe(p, [(0.0, 0.0), (0.22, 0.0), (0.05, 0.18), (0.0, 0.2)], hw, 8, stove + UP * 1.45, soft=False)
    ft.tube(p, stove + UP * 1.4, stove + UP * 1.45, 0.02, hw, 4)
    p.soot_points.append(tuple(stove + UP * 1.5))
    step = c @ Vector((3.4, 0.0, 0.0))
    dk.plank(p, step + Vector((0, 0, 0.12)), (0.7, 1.4, 0.24), hw, 0.38)
    dk.ladder(p, (-3.6, -2.75, 0.0), (-3.6, -2.62, HEIGHT + 0.5), (1, 0, 0), hw, 0.45, 0.3, 0.022)
    for x in (-6.6, -7.4):
        dk.plank(p, (x, 2.2 + rng.uniform(-0.1, 0.1), 0.07), (0.75, 1.1, 0.14), hw, rng.uniform(-0.1, 0.1))
    dk.drum(p, (-6.75, 2.0, 0.14), hw)
    dk.drum(p, (-7.35, 2.5, 0.14), rust)
    dk.drum(p, (-7.7, 1.2, 0.3), hw, direction=(-0.3, 1.0, 0.05))
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.6)
    return obj, {"sockets": sockets, "collision": "one box per container (12.2 or 6.1 × 2.44 × 2.59 m)",
                 "notes": "two-tier stack; container doors face +X; the grounded 20 ft box is a lived-in shelter (stovepipe soot)"}


def _tank(p, center, radius: float, height: float, shell: str, conc: str, iron: str, rng: random.Random, dome: bool):
    cx, cy = center
    ft.lathe(p, [(0.0, -0.3), (radius + 0.35, -0.3), (radius + 0.35, 0.3), (radius + 0.15, 0.45), (0.0, 0.45)], conc, 28, (cx, cy, 0.0),
             soft=False)
    prof = [(0.0, 0.45), (radius, 0.45)]
    courses = 4
    for i in range(courses):
        z0 = 0.45 + (height - 0.45) * i / courses
        z1 = 0.45 + (height - 0.45) * (i + 1) / courses
        prof += [(radius, z0 + 0.02), (radius + 0.025, z0 + 0.05), (radius, z0 + 0.08), (radius, z1)]
    if dome:
        prof += [(radius * math.cos(a), height + radius * 0.32 * math.sin(a)) for a in (math.radians(d) for d in (12, 30, 50, 70))]
        prof += [(0.0, height + radius * 0.33)]
    else:
        prof += [(radius + 0.08, height + 0.02), (0.3, height + 0.72), (0.0, height + 0.74)]
    dent = rng.uniform(0, 2 * math.pi)

    def warp(a, i, r, z):
        d = math.cos(a - dent)
        k = 1.0 - (0.06 * max(0.0, d) ** 6 * math.sin(math.pi * min(1.0, max(0.0, (z - 1.6) / 2.2)))) if 1.6 < z < 3.8 else 1.0
        return r * k, z
    ft.lathe(p, prof, shell, 32, (cx, cy, 0.0), warp=warp)
    top = height + (radius * 0.33 if dome else 0.74)
    ft.tube(p, (cx, cy, top - 0.05), (cx, cy, top + 0.5), 0.12, iron, 8)
    ft.lathe(p, [(0.0, 0.0), (0.3, 0.0), (0.06, 0.2), (0.0, 0.22)], iron, 10, (cx, cy, top + 0.5), soft=False)
    return top


def _rail_ring(p, center, radius: float, z: float, slot: str, gap=None, posts: int = 16):
    cx, cy = center
    a0, a1 = (gap[1], gap[0] + 2 * math.pi) if gap else (0.0, 2 * math.pi)
    for h in (1.0, 0.5):
        path = [Vector((cx + math.cos(a0 + (a1 - a0) * i / 24) * radius, cy + math.sin(a0 + (a1 - a0) * i / 24) * radius, z + h))
                for i in range(25)]
        ft.sweep(p, path, 0.025, slot, 5)
    for i in range(posts + 1):
        a = a0 + (a1 - a0) * i / posts
        q = Vector((cx + math.cos(a) * radius, cy + math.sin(a) * radius, z))
        ft.tube(p, q, q + UP * 1.0, 0.022, slot, 5)


def fuel_tank_farm():
    """油罐区（约 18×10 米防火堤）：锥顶罐（直径 5.8 米，护笼爬梯、罐顶护栏、液位标尺、人孔、补板、凹陷）与拱顶罐（螺旋梯）；
    出油管汇与三只闸阀、泵组、越堤管与装车立管；防火堤正面有翻越踏步，一段堤墙崩缺、碎块散落。"""
    asset = "fuel-tank-farm"
    names = dk.slots(asset, ("trim.metal.painted", (0.67, 0.67, 0.62), 2.0, 1.0),
                     ("trim.architecture.concrete", (0.6, 0.6, 0.57), 2.0),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0))
    shell, conc, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(6202)
    hx, hy, wall_h = 9.0, 5.0, 1.1
    breach = (14.2, 15.6)
    for (xa, ya), (xb, yb) in (((-hx, -hy), (hx, -hy)), ((hx, -hy), (hx, hy)), ((hx, hy), (-hx, hy)), ((-hx, hy), (-hx, -hy))):
        m = dk.basis((xa, ya, 0.0), (xb - xa, yb - ya, 0.0))
        length = math.hypot(xb - xa, yb - ya)
        pieces = [(0.0, length, wall_h, wall_h)]
        if ya == yb == hy:
            pieces = [(0.0, breach[0], wall_h, 0.62), (breach[1], length, 0.48, wall_h)]
        for c0, c1, h0, h1 in pieces:
            dk.slab(p, m, c0, c1, -0.3, h0, h1, 0.3, conc, y0=0.15)
            if h0 == h1:
                dk.slab(p, m, c0 - 0.05, c1 + 0.05, wall_h, wall_h + 0.1, wall_h + 0.1, 0.4, conc, y0=0.2)
    dk.rubble(p, (hx - (breach[0] + breach[1]) / 2, hy + 0.6, 0.0), 1.1, conc, rng, 9, (0.25, 0.55))
    for i in range(4):
        top = 0.28 * (i + 1)
        for y in (-hy - 1.05 + i * 0.28, -hy + 1.05 - i * 0.28):
            dk.plank(p, (-6.5, y, top / 2), (1.2, 0.3, top), conc)
    t1, t2 = (-3.9, 0.7), (4.4, -0.6)
    top1 = _tank(p, t1, 2.9, 6.2, shell, conc, iron, rng, dome=False)
    top2 = _tank(p, t2, 2.4, 5.0, shell, conc, iron, rng, dome=True)
    _rail_ring(p, t1, 2.95, 6.22, iron, gap=(math.radians(-128), math.radians(-112)))
    # 锥顶罐护笼爬梯（朝左前方）。
    a = math.radians(-120)
    out = Vector((math.cos(a), math.sin(a), 0.0))
    side = Vector((-out.y, out.x, 0.0))
    base = Vector((t1[0], t1[1], 0.0)) + out * 3.15
    dk.ladder(p, base + UP * 0.45, base + UP * 7.2, side, iron, 0.46, 0.3, 0.024)
    for z in [2.4 + 0.9 * i for i in range(6)]:
        hoop = [base + UP * z + side * 0.3 * math.cos(t) + out * (0.38 * math.sin(t) + 0.1) for t in (math.pi * i / 8 for i in range(9))]
        ft.sweep(p, hoop, 0.018, iron, 4)
    for t in (0.5 * math.pi, 0.25 * math.pi, 0.75 * math.pi):
        ft.tube(p, base + UP * 2.4 + side * 0.3 * math.cos(t) + out * (0.38 * math.sin(t) + 0.1),
                base + UP * 6.9 + side * 0.3 * math.cos(t) + out * (0.38 * math.sin(t) + 0.1), 0.015, iron, 4)
    for z in (1.0, 3.5, 6.0):
        ft.tube(p, base + UP * z, base + UP * z - out * 0.2, 0.03, iron, 5)
    gauge = Vector((t1[0], t1[1], 0.0)) + Vector((math.cos(-1.7), math.sin(-1.7), 0)) * 2.97
    dk.plank(p, gauge + UP * 3.2, (0.24, 0.05, 5.4), shell, -1.7 + math.pi / 2)
    dk.plank(p, gauge + UP * 4.3 + Vector((math.cos(-1.7), math.sin(-1.7), 0)) * 0.06, (0.3, 0.05, 0.12), iron, -1.7 + math.pi / 2)
    man = Vector((t1[0], t1[1], 0.0)) + Vector((math.cos(-0.7), math.sin(-0.7), 0)) * 2.9 + UP * 1.0
    dk.ring(p, man, (math.cos(-0.7), math.sin(-0.7), 0), 0.33, 0.05, iron, 14, 5)
    ft.lathe(p, [(0.0, 0.0), (0.36, 0.0), (0.36, 0.06), (0.0, 0.06)], iron, 14, matrix=dk.axis(man, (math.cos(-0.7), math.sin(-0.7), 0)),
             soft=False)
    for ang, z in ((-0.2, 2.2), (0.9, 4.6)):
        n = Vector((math.cos(ang), math.sin(ang), 0))
        dk.block(p, dk.frame3(Vector((t1[0], t1[1], z)) + n * 2.92, Vector((-n.y, n.x, 0)), UP), (1.1, 0.8, 0.03), shell)
    # 拱顶罐螺旋梯。
    c2 = Vector((t2[0], t2[1], 0.0))
    steps = 20
    rail = []
    for i in range(steps):
        ang = math.radians(-160 + 165 * i / (steps - 1))
        n = Vector((math.cos(ang), math.sin(ang), 0))
        z = 0.5 + (5.0 - 0.5) * (i + 1) / steps
        dk.block(p, dk.frame3(c2 + n * 2.85 + UP * z, n, Vector((-n.y, n.x, 0))), (0.8, 0.28, 0.05), iron)
        ft.tube(p, c2 + n * 2.42 + UP * (z - 0.2), c2 + n * 2.6 + UP * (z - 0.03), 0.025, iron, 4)
        rail.append(c2 + n * 3.22 + UP * (z + 0.95))
        if i % 3 == 0:
            ft.tube(p, c2 + n * 3.22 + UP * z, rail[-1], 0.02, iron, 4)
    ft.sweep(p, rail, 0.025, iron, 5)
    _rail_ring(p, t2, 2.0, top2 - 0.32, iron, posts=10)
    # 管汇、闸阀、泵组、越堤管、装车立管。
    ft.tube(p, (t1[0] + 1.6, t1[1] - 2.45, 0.6), (t1[0] + 1.6, -3.4, 0.6), 0.12, iron, 10)
    ft.tube(p, (t2[0] - 1.3, t2[1] - 2.05, 0.6), (t2[0] - 1.3, -3.4, 0.6), 0.12, iron, 10)
    ft.tube(p, (-2.6, -3.4, 0.6), (3.4, -3.4, 0.6), 0.14, iron, 10)
    for x in (-2.3, 3.1):
        dk.ring(p, (x, -3.4, 0.6), (1, 0, 0), 0.14, 0.03, iron, 12, 4)
    for x in (-1.4, 0.6, 2.4):
        ft.lathe(p, [(0.0, -0.25), (0.2, -0.22), (0.24, 0.0), (0.2, 0.22), (0.0, 0.25)], iron, 12, matrix=dk.axis((x, -3.4, 0.6), (1, 0, 0)))
        ft.tube(p, (x, -3.4, 0.75), (x, -3.4, 1.2), 0.05, iron, 6)
        dk.handwheel(p, (x, -3.4, 1.25), UP, 0.2, iron, 4)
    for x in (-2.0, 0.0, 2.0):
        dk.plank(p, (x, -3.4, 0.22), (0.3, 0.5, 0.44), conc)
    dk.plank(p, (-0.4, -2.2, 0.15), (2.0, 0.9, 0.3), conc)
    ft.lathe(p, [(0.0, -0.45), (0.28, -0.45), (0.3, -0.35), (0.3, 0.35), (0.28, 0.45), (0.0, 0.45)], shell, 14,
             matrix=dk.axis((-0.9, -2.2, 0.62), (1, 0, 0)), soft=False)
    ft.lathe(p, [(0.0, -0.25), (0.25, -0.2), (0.32, 0.0), (0.25, 0.2), (0.0, 0.25)], iron, 12, matrix=dk.axis((0.2, -2.2, 0.6), (1, 0, 0)))
    dk.plank(p, (-0.35, -2.2, 0.62), (0.25, 0.5, 0.5), iron)
    ft.tube(p, (0.2, -2.2, 0.6), (0.2, -3.4, 0.6), 0.09, iron, 8)
    riser = [Vector((3.4, -3.4, 0.6)), Vector((3.6, -3.4, 0.62)), Vector((3.7, -3.8, 1.7)), Vector((3.7, -6.0, 1.7)), Vector((3.7, -6.3, 1.4)),
             Vector((3.7, -6.3, 0.0))]
    ft.sweep(p, ft.curve(riser, 2), 0.12, iron, 10)
    for y in (-4.5, -5.6):
        ft.tube(p, (3.5, y, 0.0), (3.5, y, 1.58), 0.05, iron, 6)
        ft.tube(p, (3.9, y, 0.0), (3.9, y, 1.58), 0.05, iron, 6)
        dk.plank(p, (3.7, y, 1.6), (0.6, 0.1, 0.06), iron)
    swing = [Vector((3.7, -6.3, 1.4)), Vector((4.4, -6.5, 2.4)), Vector((5.6, -6.6, 2.6)), Vector((6.1, -6.6, 1.9))]
    ft.sweep(p, ft.curve(swing, 3), 0.08, iron, 8)
    ft.rope(p, (6.1, -6.6, 1.85), (5.4, -6.2, 0.05), iron, 0.06, 0.3, 6, 7)
    dk.plank(p, (-7.8, -3.9, 0.45), (0.8, 0.6, 0.9), iron)
    dk.plank(p, (-7.8, -3.9, 0.93), (0.86, 0.66, 0.06), iron, pitch=0.12)
    obj, sockets = finish(p, ground_z=0.0, rust_height=2.0)
    return obj, {"sockets": sockets, "collision": "two cylinders (r 2.9 h 7, r 2.4 h 5.8) + four thin boxes for the bund walls",
                 "notes": "bund 18 × 10 m; step stile and loading riser on the +Z side; breach in the back wall"}


def _rotor(paint: str, wood: str, iron: str, rng: random.Random):
    """多叶转子：局部原点即轮毂，转轴为 Blender 局部 Y（glTF 局部 Z），迎风面朝 -Y。"""
    p = dk.piece("windmill-pump", (paint, wood, iron, None), name="Rotor")
    y_axis = Vector((0, 1, 0))
    ft.lathe(p, [(0.0, -0.42), (0.1, -0.38), (0.2, -0.22), (0.22, 0.1), (0.14, 0.22), (0.0, 0.24)], iron, 12,
             matrix=dk.axis((0, 0, 0), (0, -1, 0)), soft=True)
    for radius, y in ((0.75, -0.06), (1.72, -0.13)):
        dk.ring(p, (0, y, 0), y_axis, radius, 0.03, iron, 28, 5)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.26
        d = Vector((math.cos(a), 0, math.sin(a)))
        ft.tube(p, d * 0.18, d * 1.74 + Vector((0, -0.13, 0)), 0.025, iron, 5)
    blades, missing, planks = 18, {11}, {3, 8, 15}
    for k in range(blades):
        if k in missing:
            continue
        phi = 2 * math.pi * k / blades
        d = Vector((math.cos(phi), 0, math.sin(phi)))
        tang = Vector((-math.sin(phi), 0, math.cos(phi)))
        wooden = k in planks
        rows = []
        for r, w, beta in ((0.62, 0.16, 0.62), (1.5, 0.28, 0.5), (2.38, 0.36 if not wooden else 0.24, 0.42)):
            chord = tang * math.cos(beta) + y_axis * math.sin(beta)
            normal = d.cross(chord).normalized()
            c = d * r + Vector((0, -0.09, 0))
            camber = 0.0 if wooden else 0.035
            rows.append([c - chord * w / 2, c + normal * camber, c + chord * w / 2])
        ft.panel(p, rows, 0.022 if wooden else 0.012, wood if wooden else paint, soft=not wooden)
        for r in (0.75, 1.72):
            q = d * r + Vector((0, -0.09, 0))
            ft.tube(p, q - y_axis * 0.05, q + y_axis * 0.04, 0.012, iron, 4)
    return p


def windmill_pump():
    """简易风力水泵：约 14.2 米；角钢塔架（一根斜撑换成捆扎的木杆）、木平台与护栏、转台机头与尾舵、抽水杆与导向架、
    井口泵头与手压杆、木桶水箱（三道铁箍）与饮水槽；多叶转子（18 叶，三片换成木板、缺一片）为独立子节点 Rotor。"""
    asset = "windmill-pump"
    names = dk.slots(asset, ("trim.metal.painted", (0.57, 0.59, 0.59), 1.5, 1.0),
                     ("trim.wood.planks", (0.5, 0.45, 0.38), 1.2),
                     ("trim.metal.rust", (0.55, 0.42, 0.33), 1.0, 1.0))
    paint, wood, iron, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(6303)
    corners = ((1, -1), (1, 1), (-1, 1), (-1, -1))
    levels = [0.0, 2.5, 4.7, 6.7, 8.5, 10.0, 11.0]

    def half(z):
        return 1.65 - 1.2 * z / 11.0

    def leg(k, z):
        return Vector((corners[k][0] * half(z), corners[k][1] * half(z), z))

    for k, (sx, sy) in enumerate(corners):
        s = sx * sy / math.sqrt(2)
        dk.member(p, [leg(k, -0.3), leg(k, 11.05)], paint, dk.angle_profile(0.1, 0.01, (-0.7071, s), (-0.7071, -s)), hint=(sx, sy, 0))
        foot = leg(k, 0.0)
        dk.plank(p, (foot.x, foot.y, 0.05), (1.2, 0.26, 0.2), wood, math.atan2(sy, sx) + math.pi / 2)
        ft.tube(p, foot + Vector((0, 0, -0.2)), foot + Vector((0, 0, 0.35)), 0.03, iron, 5)
    faces = ((3, 0, Vector((0, -1, 0))), (0, 1, Vector((1, 0, 0))), (1, 2, Vector((0, 1, 0))), (2, 3, Vector((-1, 0, 0))))
    for f, (k0, k1, normal) in enumerate(faces):
        for i in range(len(levels) - 1):
            z0, z1 = levels[i], levels[i + 1]
            if i > 0:
                dk.bar(p, leg(k0, z0), leg(k1, z0), paint, 0.06, 0.01, normal)
            for j, (a, b) in enumerate(((leg(k0, z0), leg(k1, z1)), (leg(k1, z0), leg(k0, z1)))):
                if (f, i, j) == (0, 1, 0):
                    ft.sweep(p, [a + normal * 0.08, a.lerp(b, 0.5) + normal * 0.12, b + normal * 0.08], 0.06, wood, 7)
                    for t in (0.15, 0.85):
                        dk.ring(p, a.lerp(b, t) + normal * 0.05, b - a, 0.075, 0.01, iron, 8, 3)
                else:
                    ft.tube(p, a, b, 0.014, paint, 4)
    dk.ladder(p, (0.0, -half(0.0) - 0.06, 0.0), (0.0, -half(11.0) - 0.06, 11.0), (1, 0, 0), iron, 0.4, 0.32, 0.02)
    for i in range(9):
        dk.plank(p, (-0.95 + i * 0.237, 0.0, 11.08), (0.22, 2.0, 0.05), wood, rng.uniform(-0.02, 0.02))
    for x in (-0.6, 0.6):
        dk.plank(p, (x, 0.0, 11.0), (0.1, 2.0, 0.1), wood)
    rail = [Vector((-1.0, -1.0, 11.1)), Vector((-1.0, 1.0, 11.1)), Vector((1.0, 1.0, 11.1)), Vector((1.0, -1.0, 11.1)), Vector((0.3, -1.0, 11.1))]
    for a, b in zip(rail[:-1], rail[1:]):
        ft.tube(p, a + UP * 0.9, b + UP * 0.9, 0.022, iron, 5)
        ft.tube(p, a, a + UP * 0.9, 0.022, iron, 5)
    ft.tube(p, rail[-1], rail[-1] + UP * 0.9, 0.022, iron, 5)
    # 转台机头、尾舵、抽水杆。
    ft.lathe(p, [(0.0, 11.13), (0.36, 11.13), (0.36, 11.3), (0.26, 11.36), (0.0, 11.36)], iron, 14, soft=False)
    dk.plank(p, (0.0, -0.1, 11.68), (0.56, 1.1, 0.62), paint)
    ft.lathe(p, [(0.0, -0.55), (0.28, -0.55), (0.28, 0.55), (0.0, 0.55)], paint, 12, matrix=dk.axis((0.0, -0.1, 11.98), (0, 1, 0)), soft=False)
    ft.tube(p, (0.0, -0.6, 11.75), (0.0, -0.78, 11.75), 0.07, iron, 8)
    for dx in (-0.12, 0.12):
        ft.tube(p, (dx, 0.4, 11.75), (0.0, 3.4, 11.95), 0.035, iron, 6)
    ft.tube(p, (0.0, 0.4, 11.45), (0.0, 3.4, 11.95), 0.03, iron, 6)
    dk.plank(p, (0.0, 3.55, 12.05), (0.03, 2.2, 1.45), paint, pitch=0.0, roll=0.04)
    for y in (2.75, 3.5, 4.25):
        dk.plank(p, (0.03, y, 12.05), (0.04, 0.05, 1.4), iron)
    dk.plank(p, (0.03, 3.55, 12.72), (0.04, 2.2, 0.05), iron)
    ft.tube(p, (0.0, 0.0, 11.1), (0.0, 0.0, 0.95), 0.025, iron, 5)
    for z in (2.5, 4.7, 6.7, 8.5):
        dk.bar(p, leg(3, z), leg(1, z), iron, 0.05, 0.01, UP)
        dk.plank(p, (0.0, 0.0, z), (0.12, 0.12, 0.06), iron)
    # 井口泵头、手压杆、木桶水箱、饮水槽。
    ft.lathe(p, [(0.0, -0.3), (0.16, -0.3), (0.16, 0.55), (0.2, 0.6), (0.2, 0.68), (0.13, 0.72), (0.13, 1.25), (0.08, 1.32), (0.0, 1.33)],
             iron, 12, (0.0, 0.0, 0.0), soft=False)
    ft.sweep(p, ft.curve([Vector((0.1, 0.0, 1.0)), Vector((0.45, 0.0, 1.0)), Vector((0.62, 0.0, 0.85))], 3), 0.05, iron, 7)
    ft.tube(p, (-0.05, 0.0, 1.28), (-0.9, 0.0, 1.55), 0.025, iron, 5)
    tank = Vector((3.3, 1.6, 0.0))
    for dx in (-0.6, 0.6):
        dk.plank(p, tank + Vector((dx, 0, 0.12)), (0.24, 2.4, 0.24), wood)
    ft.lathe(p, [(0.0, 0.24), (1.02, 0.24), (1.08, 0.9), (1.02, 1.62), (0.96, 1.62), (0.96, 1.5), (0.0, 1.5)], wood, 22, tank)
    for z in (0.45, 0.95, 1.45):
        dk.ring(p, tank + UP * z, UP, 1.06 + 0.04 * math.sin(math.pi * (z - 0.24) / 1.38), 0.025, iron, 22, 4)
    for i in range(4):
        dk.plank(p, tank + Vector((-0.45 + i * 0.25, 0.1, 1.6)), (0.22, 1.5, 0.04), wood, rng.uniform(-0.05, 0.05))
    ft.sweep(p, ft.curve([Vector((0.62, 0.0, 0.85)), Vector((1.6, 0.5, 0.95)), Vector((2.4, 1.1, 1.72)), Vector((2.7, 1.3, 1.78))], 3),
             0.05, iron, 7)
    trough = Vector((-1.6, -2.2, 0.0))
    for sy in (-1, 1):
        dk.plank(p, trough + Vector((0, sy * 0.3, 0.35)), (2.4, 0.05, 0.5), wood, roll=-sy * 0.25)
    dk.plank(p, trough + Vector((0, 0, 0.12)), (2.4, 0.42, 0.05), wood)
    for sx in (-1.15, 1.15):
        dk.plank(p, trough + Vector((sx, 0, 0.35)), (0.05, 0.72, 0.5), wood)
    obj, sockets = finish(p, ground_z=0.0, rust_height=1.5)
    hub = Vector((0.0, -0.95, 11.75))
    rp = _rotor(paint, wood, iron, rng)
    rotor, _ = finish(rp, ground_z=-hub.z, rust_height=0.3)
    rotor.location = hub
    rotor.parent = obj
    return obj, {"children": [rotor], "sockets": sockets, "collision": "box 3.4 × 3.4 m around the tower base + cistern cylinder",
                 "rotatingNodes": {"Rotor": {"axis": "Z (glTF local; the shaft points toward +Z, the rotor faces the wind at +Z)",
                                             "pivot": [0.0, round(hub.z, 3), round(-hub.y, 3)],
                                             "note": "spin about local Z; 0.5-2 rev/s scaled by wind"}},
                 "notes": "tail vane trails toward -Z; pump head under the tower, cistern and trough beside it"}
