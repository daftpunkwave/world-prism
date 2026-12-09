"""城建高精度建筑（温室、工坊）的玻璃与园艺构件：带格条的平面玻璃面、三角玻璃山花、顶悬撑开气窗、玻璃开间、
花盆与盆垛、雨水桶、洒水壶、冷床、育苗台、堆肥箱、独轮车与补光灯杆。

核心职责：把“玻璃房是怎么搭起来、怎么用的”做成可复用构件——玻璃板（标记为玻璃，夜间由引擎点亮为“运行中”）
          之上压细格条，气窗绕上沿铰链外撑并带撑杆；温室周边的冷床、育苗台、堆肥箱、雨水桶等器物各有用途。
交互契约：几何写入 frontier_kit.Piece；平面玻璃面以四角点给出（c0→c1 为下沿、c3 在 c0 之上），outward 指定格条凸出方向；
          坐标为 Blender 局部（Z 上、−Y 为建筑正面）；slot 直接传材质名；随机数由调用方传入固定种子的 random.Random。
约束与禁忌：玻璃板用 facet（不倒角）以免玻璃标记错位；细小件一律 facet 省面；构件均为闭合体；不写可读文字；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_core_parts as cp
import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece


# ---------------------------------------------------------------------------
# 玻璃面
# ---------------------------------------------------------------------------

def _normal(c0: Vector, c1: Vector, c3: Vector, outward) -> Vector:
    n = (c1 - c0).cross(c3 - c0).normalized()
    if outward is not None and n.dot(Vector(outward)) < 0:
        n = -n
    return n


def pane(p: Piece, corners, slot: str, thick: float = 0.016) -> list:
    """平面四边形玻璃板（c0→c1 下沿、c2 右上、c3 左上）；标记为玻璃并返回面。"""
    c0, c1, c2, c3 = (Vector(q) for q in corners)
    n = (c1 - c0).cross(c3 - c0).normalized() * (thick / 2)
    faces = hd.faces_hexa(p, [q + s for s in (-n, n) for q in (c0, c1, c3, c2)], slot, facet=True)
    p.mark_glass(faces)
    return faces


def glaze(p: Piece, corners, slot: str, cols: int = 1, rows: int = 1, outward=None, bar: float = 0.045,
          depth: float = 0.05, rim: float = 0.0, glass: bool = True) -> Vector:
    """玻璃板 + 外压格条：cols-1 道竖条、rows-1 道横条（横条略低，避免与竖条顶面共面）；rim>0 时四周加框。返回外法线。"""
    c0, c1, c2, c3 = (Vector(q) for q in corners)
    n = _normal(c0, c1, c3, outward)
    if glass:
        pane(p, (c0, c1, c2, c3), slot)
    lift = n * (depth / 2)
    for i in range(1, cols):
        t = i / cols
        cp.beam(p, c0.lerp(c1, t) + lift, c3.lerp(c2, t) + lift, bar, depth, slot, facet=True, up=n)
    for j in range(1, rows):
        t = j / rows
        cp.beam(p, c0.lerp(c3, t) + lift * 0.8, c1.lerp(c2, t) + lift * 0.8, bar, depth * 0.8, slot, facet=True, up=n)
    if rim > 0:
        mid = (c0 + c1 + c2 + c3) / 4
        for k, (a, b) in enumerate(((c0, c1), (c1, c2), (c2, c3), (c3, c0))):
            inward = n.cross(b - a).normalized()
            if inward.dot(mid - (a + b) / 2) < 0:
                inward = -inward
            h = depth * (1.0 if k % 2 == 0 else 0.9)
            cp.beam(p, a + inward * rim / 2 + n * h / 2, b + inward * rim / 2 + n * h / 2, rim, h, slot, facet=True, up=n)
    return n


def glaze_tri(p: Piece, a, b, apex, slot: str, cols: int = 2, outward=None, bar: float = 0.045, depth: float = 0.05,
              thick: float = 0.016) -> None:
    """三角玻璃山花（apex 位于 a-b 中点正上方）：玻璃三棱板 + 竖向格条。"""
    a, b, apex = Vector(a), Vector(b), Vector(apex)
    n = _normal(a, b, apex, outward)
    h = n * thick / 2
    faces = ft.hull(p, [a - h, b - h, apex - h, a + h, b + h, apex + h], slot)
    p.mark_glass([f for f in faces if f is not None])
    lift = n * depth / 2
    for i in range(1, cols):
        t = i / cols
        q = a.lerp(b, t)
        top = a.lerp(apex, t * 2) if t <= 0.5 else apex.lerp(b, (t - 0.5) * 2)
        if (top - q).length > 0.08:
            cp.beam(p, q + lift, top + lift, bar, depth, slot, facet=True, up=n)


def sash(p: Piece, corners, slot: str, angle: float, outward, cols: int = 2, bar: float = 0.035, depth: float = 0.045,
         rim: float = 0.05, stay: bool = True) -> None:
    """顶悬气窗：corners 为窗洞（c0、c1 下沿，c3、c2 上沿为铰链），绕上沿向外撑开 angle 弧度，下沿中点加撑杆。"""
    c0, c1, c2, c3 = (Vector(q) for q in corners)
    n = _normal(c0, c1, c3, outward)
    axis = (c2 - c3).normalized()

    def swing(q, s):
        return Matrix.Rotation(s * angle, 3, axis) @ (q - c3) + c3

    s = 1.0 if (swing(c0, 1.0) - c0).dot(n) > 0 else -1.0
    o0, o1 = swing(c0, s), swing(c1, s)
    glaze(p, (o0, o1, c2, c3), slot, cols, 1, outward=n, bar=bar, depth=depth, rim=rim)
    if stay:
        mid, tip = (c0 + c1) / 2, (o0 + o1) / 2
        ft.tube(p, mid + n * 0.02, tip + n * (depth * 0.5), 0.011, slot, 4, soft=False)


def bay(p: Piece, corners, slot: str, cols: int = 2, rows: int = 1, outward=None, vent: int | None = None,
        angle: float = 0.42, bar: float = 0.045, depth: float = 0.05) -> Vector:
    """玻璃开间：自下而上 rows 行，行间压横档；vent 指定的行做成顶悬气窗（撑开）。返回外法线。"""
    c0, c1, c2, c3 = (Vector(q) for q in corners)
    n = _normal(c0, c1, c3, outward)
    for r in range(rows):
        a, b = r / rows, (r + 1) / rows
        q = (c0.lerp(c3, a), c1.lerp(c2, a), c1.lerp(c2, b), c0.lerp(c3, b))
        if r == vent:
            sash(p, q, slot, angle, n, cols)
        else:
            glaze(p, q, slot, cols, 1, outward=n, bar=bar, depth=depth)
        if r > 0:
            cp.beam(p, q[0] + n * depth * 0.45, q[1] + n * depth * 0.45, bar * 1.4, depth * 0.9, slot, facet=True, up=n)
    return n


# ---------------------------------------------------------------------------
# 园艺器物
# ---------------------------------------------------------------------------

def pot(p: Piece, base, slot: str, r: float = 0.11, h: float = 0.19, segments: int = 6) -> None:
    """陶花盆：收分盆身 + 外翻盆沿 + 盆土面。"""
    ft.lathe(p, [(0.0, 0.0), (r * 0.7, 0.0), (r * 0.98, h * 0.82), (r * 1.1, h * 0.84), (r * 1.1, h), (r * 0.9, h),
                 (0.0, h * 0.9)], slot, segments, center=base, soft=True)


def pot_stack(p: Piece, base, slot: str, count: int, r: float = 0.11, h: float = 0.19) -> None:
    """叠放的空花盆：逐个套入。"""
    x, y, z = base
    for k in range(count):
        pot(p, (x, y, z + k * h * 0.3), slot, r, h)


def watering_can(p: Piece, base, yaw: float, slot: str) -> None:
    """洒水壶：圆桶壶身 + 斜出壶嘴与莲蓬头 + 提把。"""
    m = ft.place(base, yaw)
    ft.lathe(p, [(0.0, 0.0), (0.11, 0.0), (0.12, 0.2), (0.1, 0.25), (0.0, 0.25)], slot, 9, matrix=m, soft=True)
    ft.tube(p, m @ Vector((0.08, 0, 0.05)), m @ Vector((0.34, 0, 0.3)), 0.018, slot, 5, soft=False)
    ft.lathe(p, [(0.0, 0.0), (0.03, 0.0), (0.045, 0.05), (0.0, 0.05)], slot, 6,
             matrix=dk.axis(m @ Vector((0.34, 0, 0.3)), m.to_3x3() @ Vector((0.6, 0, 0.6))), soft=False)
    ft.sweep(p, [m @ Vector((-0.1, 0, 0.2)), m @ Vector((-0.06, 0, 0.36)), m @ Vector((0.06, 0, 0.34)), m @ Vector((0.08, 0, 0.24))],
             0.012, slot, 4, soft=False)


def water_butt(p: Piece, base, stone: str, wood: str, metal: str, tap_dir=(0.0, -1.0), r: float = 0.3, h: float = 0.9) -> None:
    """雨水桶：两块垫石托高（桶下可放水壶）+ 箍桶 + 木盖 + 出水龙头。base 为地面 (x, y)。"""
    x, y = base[0], base[1]
    for k in (-1, 1):
        hd.oblock(p, Matrix.Translation((x, y, 0)), (k * r * 0.45, 0, 0.12), (r * 0.6, r * 1.7, 0.24), stone)
    z = 0.24
    cp.barrel(p, (x, y, z), r, h, wood, metal)
    ft.lathe(p, [(0.0, h - 0.02), (r * 0.9, h - 0.02), (r * 0.9, h + 0.025), (0.0, h + 0.025)], wood, 12,
             center=(x, y, z), soft=False)
    d = Vector((tap_dir[0], tap_dir[1], 0.0)).normalized()
    c = Vector((x, y, z + 0.16))
    ft.tube(p, c + d * r * 0.8, c + d * (r + 0.1), 0.022, metal, 6, soft=False)
    ft.tube(p, c + d * (r + 0.08), c + d * (r + 0.08) - UP * 0.07, 0.016, metal, 5, soft=False)


def cold_frame(p: Piece, center, yaw: float, wood: str, glass_slot: str, soil: str, length: float = 1.6,
               depth: float = 1.2, hb: float = 0.5, hf: float = 0.3, open_light: int | None = None) -> None:
    """冷床：四面木板箱（后高前低）+ 两扇玻璃顶盖（可撑开一扇）+ 箱内土面；局部 −Y 为低矮前沿。"""
    m = ft.place(center, yaw)
    t = 0.06
    L2, D2 = length / 2, depth / 2
    hd.oblock(p, m, (0, -D2 + t / 2, hf / 2), (length, t, hf), wood)
    hd.oblock(p, m, (0, D2 - t / 2, hb / 2), (length, t, hb), wood)
    for sx in (-1, 1):
        xa, xb = sx * L2, sx * (L2 - t)
        corners = [m @ Vector(q) for q in ((xa, -D2, 0), (xb, -D2, 0), (xa, D2, 0), (xb, D2, 0),
                                           (xa, -D2, hf), (xb, -D2, hf), (xa, D2, hb), (xb, D2, hb))]
        hd.faces_hexa(p, corners, wood)
    hd.oblock(p, m, (0, 0, 0.14), (length - 2 * t, depth - 2 * t, 0.06), soil, facet=True)
    cp.beam(p, m @ Vector((0, -D2, hf + 0.02)), m @ Vector((0, D2, hb + 0.02)), 0.06, 0.05, wood, facet=True)
    out = m.to_3x3() @ Vector((0, -(hb - hf), depth)).normalized()
    for k, (xa, xb) in enumerate(((-L2 + 0.02, -0.04), (0.04, L2 - 0.02))):
        c = [m @ Vector(q) for q in ((xa, -D2 - 0.03, hf + 0.03), (xb, -D2 - 0.03, hf + 0.03), (xb, D2, hb + 0.03),
                                     (xa, D2, hb + 0.03))]
        if k == open_light:
            sash(p, c, glass_slot, 0.5, out, 2, 0.03, 0.04, 0.05)
        else:
            glaze(p, c, glass_slot, 2, 1, outward=out, bar=0.03, depth=0.04, rim=0.05)
        hd.oblock(p, m, ((xa + xb) / 2, -D2 - 0.06, hf + 0.02), (0.14, 0.03, 0.03), glass_slot, facet=True)


def potting_bench(p: Piece, base, yaw: float, length: float, wood: str, clay: str, metal: str, rng: random.Random) -> None:
    """育苗台：三条台板 + 四腿 + 下层搁板 + 后挡板与小搁架；台上花盆、育苗盘、洒水壶，台下麻袋与盆垛。局部 +Y 靠墙。"""
    m = ft.place(base, yaw)
    L2 = length / 2
    for k in range(3):
        hd.oblock(p, m, (0, -0.2 + k * 0.2, 0.86), (length, 0.18, 0.04), wood, facet=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            hd.oblock(p, m, (sx * (L2 - 0.07), sy * 0.24, 0.42), (0.07, 0.07, 0.84), wood)
        hd.oblock(p, m, (sx * (L2 - 0.07), 0.29, 1.0), (0.06, 0.05, 0.5), wood, facet=True)
    for k in range(2):
        hd.oblock(p, m, (0, -0.1 + k * 0.22, 0.22), (length - 0.1, 0.2, 0.03), wood, facet=True)
    hd.oblock(p, m, (0, 0.31, 1.06), (length, 0.03, 0.36), wood, facet=True)
    hd.oblock(p, m, (0, 0.22, 1.2), (length, 0.16, 0.03), wood, facet=True)
    for k in range(3):
        q = m @ Vector((-L2 + 0.25 + k * (length - 0.5) / 2, 0.22, 1.215))
        pot(p, tuple(q), clay, 0.07, 0.12)
    for k in range(2):
        q = m @ Vector((-L2 + 0.4 + k * 0.5, -0.05, 0.88))
        pot_stack(p, tuple(q), clay, 2 + k)
    for k in range(3):
        hd.oblock(p, m, (L2 - 0.45, -0.02, 0.9 + k * 0.06), (0.5, 0.32, 0.05), wood, facet=True)
    watering_can(p, tuple(m @ Vector((0.05, -0.1, 0.88))), yaw + 0.4, metal)
    for k in range(2):
        cp.sack(p, tuple(m @ Vector((-L2 + 0.35 + k * 0.42, -0.05, 0.235))), wood, rng, 0.5, 0.18, yaw)
    pot_stack(p, tuple(m @ Vector((L2 - 0.35, 0.0, 0.235))), clay, 4)


def compost_bins(p: Piece, origin, yaw: float, bays: int, wood: str, fill: str, rng: random.Random, w: float = 0.85,
                 d: float = 0.95, h: float = 0.88) -> None:
    """堆肥箱：一排板条隔仓（后、侧、隔板为横板条，前面是可抽插的挡板，最后一仓挡板已抽掉），各仓堆着腐殖土丘。"""
    m = ft.place(origin, yaw)
    total = bays * w
    xs = [-total / 2 + k * w for k in range(bays + 1)]
    for x in xs:
        for sy in (-1, 1):
            hd.oblock(p, m, (x, sy * d / 2, (h + 0.06) / 2), (0.08, 0.08, h + 0.06), wood)
        for j in range(4):
            hd.oblock(p, m, (x, 0, 0.12 + j * 0.21), (0.03, d - 0.08, 0.15), wood, facet=True)
    for j in range(4):
        hd.oblock(p, m, (0, d / 2, 0.12 + j * 0.21), (total, 0.03, 0.15), wood, facet=True)
    for k in range(bays):
        cx = (xs[k] + xs[k + 1]) / 2
        boards = 2 if k < bays - 1 else 0
        for j in range(boards):
            hd.oblock(p, m, (cx, -d / 2 - 0.03, 0.12 + j * 0.21), (w - 0.1, 0.03, 0.17), wood, facet=True)
        hm = h * rng.uniform(0.55, 0.85)
        # 土丘剖面底部在中心以下 0.25 倍高，抬起以免穿到地面以下。
        dk.mound(p, tuple(m @ Vector((cx, 0.02, hm * 0.26))), w * 0.46, d * 0.46, hm, fill, rng,
                 yaw=yaw, lumps=0.14, segments=9)
    hd.oblock(p, m, (xs[-1] - w / 2, -d / 2 - 0.25, 0.04), (w - 0.2, 0.2, 0.06), wood, facet=True)


def barrow(p: Piece, base, yaw: float, wood: str, metal: str, load: str | None = None) -> None:
    """独轮车：斗（上大下小的梯形斗）+ 前轮 + 两根车把 + 两条支腿；load 给定时斗里装土。局部 +X 为车头。"""
    m = ft.place(base, yaw)
    pts = [(-0.42, -0.32, 0.62), (0.32, -0.3, 0.62), (-0.42, 0.32, 0.62), (0.32, 0.3, 0.62),
           (-0.25, -0.18, 0.3), (0.12, -0.16, 0.3), (-0.25, 0.18, 0.3), (0.12, 0.16, 0.3)]
    ft.hull(p, [m @ Vector(q) for q in pts], metal)
    if load:
        dk.mound(p, tuple(m @ Vector((-0.05, 0, 0.6))), 0.34, 0.26, 0.16, load, random.Random(5), yaw=yaw, segments=8)
    hub = m @ Vector((0.42, 0, 0.2))
    ft.lathe(p, [(0.0, -0.05), (0.2, -0.05), (0.2, 0.05), (0.0, 0.05)], metal, 12, matrix=dk.axis(hub, m.to_3x3() @ Vector((0, 1, 0))),
             soft=True)
    for sy in (-1, 1):
        ft.tube(p, m @ Vector((0.42, sy * 0.06, 0.2)), m @ Vector((-1.05, sy * 0.28, 0.58)), 0.022, wood, 6, soft=False)
        ft.tube(p, m @ Vector((-0.35, sy * 0.2, 0.42)), m @ Vector((-0.4, sy * 0.22, 0.012)), 0.018, metal, 5, soft=False)


def lamp_pole(p: Piece, base, height: float, arm, metal: str, stone: str) -> None:
    """补光灯杆：混凝土墩 + 钢杆 + 弯臂 + 碟形灯罩 + 玻璃灯泡（夜间点亮）+ 沿杆的电缆。"""
    x, y = base[0], base[1]
    hd.oblock(p, Matrix.Translation((x, y, 0)), (0, 0, 0.15), (0.36, 0.36, 0.3), stone)
    ft.tube(p, (x, y, 0.3), (x, y, height), 0.045, metal, 8, soft=True, radius_end=0.035)
    d = Vector((arm[0], arm[1], 0.0))
    top = Vector((x, y, height))
    tip = top + d + Vector((0, 0, -0.1))
    ft.sweep(p, ft.curve([top - UP * 0.25, top + d * 0.4 + UP * 0.08, tip], 3), 0.025, metal, 6, soft=True)
    ft.lathe(p, [(0.0, 0.06), (0.06, 0.06), (0.24, -0.07), (0.25, -0.1), (0.0, -0.1)], metal, 12, center=tuple(tip), soft=True)
    p.mark_glass(cp.lathe_faces(p, [(0.0, -0.1), (0.09, -0.12), (0.07, -0.2), (0.0, -0.22)], metal, 8, center=tuple(tip)))
    ft.tube(p, (x + 0.06, y, 0.3), (x + 0.06, y, height - 0.3), 0.012, metal, 4, soft=False)
    hd.oblock(p, Matrix.Translation((x, y, 0)), (0.0, 0.0, 1.2), (0.16, 0.16, 0.24), metal, facet=True)
    hd.oblock(p, Matrix.Translation((x, y, 0)), (0.0, -0.085, 1.2), (0.12, 0.02, 0.18), metal, facet=True)


def seed_trays(p: Piece, base, yaw: float, count: int, wood: str) -> None:
    """叠放的育苗盘：浅木盘逐层略错位。"""
    m = ft.place(base, yaw)
    for k in range(count):
        hd.oblock(p, m @ Matrix.Rotation(0.05 * (k % 2), 4, "Z"), (0.02 * (k % 2), 0, 0.04 + k * 0.075), (0.62, 0.38, 0.07), wood,
                  facet=True)
