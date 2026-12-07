"""外环采石场：下挖的阶梯石坑、木吊杆（桅杆式起重杆）、推车轨道、料石垛与碎石堆。

核心职责：用闭合高度场做 14.5 × 14.5 米的坑场：西、南两侧三级台阶（-1 / -2 / -3 米），东、北两侧为陡峭采掘面，
          东壁一条坡道自南沿地面降到坑底；陡面上嵌入凸包毛石形成断裂面，台阶脚下散落碎石；东侧地面立木桅杆吊杆
          （铁箍、三根拉索与地锚、手摇绞车、顶索与吊钩，吊着一块刚切下的石块悬在坑底上方）；推车轨道沿东侧通向南边料场
          （木推车载着料石）；南侧码放成品料石垛与毛石堆；东北角木披棚（工具架、磨石轮、水桶）；坑沿木桩绳栏、坑内木梯与拖橇。
交互契约：quarry() 返回 (对象, extra)；extra.terrainCutout 声明引擎地形需要按占地挖开（模型自带 z≈0.03 的坑沿面）；
          材质 wall(岩)/roof(木)/trim(铁)/stone(料石) 四槽。
约束与禁忌：坑底最低 -3.0 米、全部落在占地内；高度场裙边埋在坑沿下方；吊杆不做动画；不写可读文字。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import buildings_works2_kit as bk
import dressing_kit as dk
import frontier_kit as ft
from buildings_works2_kit import done, materials, piece
from frontier_kit import UP, Piece

PX0, PX1, PY0, PY1 = -6.7, 1.6, -4.0, 6.7  # 坑口
RAMP = (0.35, 1.6)  # 坡道 x 范围（东壁）
SQUARE = [(1, 1), (-1, 1), (-1, -1), (1, -1)]


def _smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _depth(x: float, y: float) -> float:
    noise = 0.12 * math.sin(x * 1.3 + y * 0.5) + 0.07 * math.sin(y * 2.1 - x * 0.9) + 0.03 * math.sin(x * 4.1 + y * 3.3)
    return min(x - PX0, (PX1 - x) * 3.0, y - PY0, (PY1 - y) * 2.5) + noise


def _height(x: float, y: float) -> float:
    d = _depth(x, y)
    h = 0.03 + 0.025 * math.sin(x * 2.3) * math.sin(y * 1.9)
    if d > 0.0:
        h = 0.03 - sum(_smooth((d - s) / 0.26) for s in (0.0, 1.5, 3.0)) * 1.01
    if RAMP[0] <= x <= RAMP[1] and PY0 - 0.3 <= y <= 4.2:
        ramp = 0.03 - 3.03 * _smooth((y - PY0 + 0.2) / 7.4)
        h += (ramp - h) * _smooth((x - RAMP[0]) / 0.3)
    return max(h, -3.0)


def _faces(p: Piece, rock: str, rng: random.Random) -> None:
    """陡面嵌入凸包毛石（断裂面）与台阶脚碎石。"""
    step = 0.55
    y = PY0 - 0.2
    while y < PY1 + 0.3:
        x = PX0 - 0.2
        while x < PX1 + 0.3:
            qx, qy = x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2)
            gx = (_height(qx + 0.15, qy) - _height(qx - 0.15, qy)) / 0.3
            gy = (_height(qx, qy + 0.15) - _height(qx, qy - 0.15)) / 0.3
            slope = math.hypot(gx, gy)
            if slope > 2.2 and rng.random() < 0.4:
                ux, uy = gx / slope * 0.25, gy / slope * 0.25
                z = (_height(qx + ux, qy + uy) + _height(qx - ux, qy - uy)) / 2
                s = rng.uniform(0.28, 0.55)
                ft.stone(p, (qx, qy, z), (s * rng.uniform(1.2, 1.8), s * rng.uniform(0.7, 1.0), s * rng.uniform(0.8, 1.3)), rock, rng,
                         math.atan2(gy, gx) + math.pi / 2 + rng.uniform(-0.3, 0.3), rng.uniform(-0.15, 0.15), rng.uniform(-0.2, 0.2), 0.22, 0.08)
            elif 0.15 < slope < 1.0 and _height(qx, qy) < -0.5 and rng.random() < 0.2:
                s = rng.uniform(0.12, 0.3)
                ft.stone(p, (qx, qy, _height(qx, qy) + s * 0.15), (s * 1.3, s, s * 0.7), rock, rng, rng.uniform(0, 3), 0.2, 0.1, 0.3, 0.07)
            x += step
        y += step


def _derrick(p: Piece, wood: str, iron: str, stone: str, rng: random.Random) -> None:
    m = Vector((4.4, 1.6, 0.0))
    top = m + UP * 7.9
    dk.plank(p, m + UP * 3.95, (0.3, 0.3, 7.9), wood, 0.1)
    dk.frustum(p, (m.x, m.y), (1.0, 1.0), (0.7, 0.7), -0.1, 0.25, stone)
    for z in (0.6, 2.2, 4.4, 6.6, 7.7):
        dk.plank(p, m + UP * z, (0.34, 0.34, 0.08), iron, 0.1)
    ft.lathe(p, [(0.0, 0.0), (0.22, 0.0), (0.22, 0.12), (0.08, 0.3), (0.0, 0.32)], iron, 10, top, soft=False)
    tip = Vector((-0.4, 2.5, 6.3))
    heel = m + Vector((-0.3, 0.05, 0.9))
    ft.sweep(p, [heel, tip], [(0.16, 0.16), (0.1, 0.1)], wood, 4, profile=SQUARE, normal_hint=UP)
    for t in (0.06, 0.35, 0.65, 0.95):
        dk.ring(p, heel.lerp(tip, t), tip - heel, 0.24 - 0.09 * t, 0.02, iron, 8, 4)
    dk.ring(p, tip + Vector((0.05, 0, -0.05)), (0, 1, 0), 0.16, 0.035, iron, 10, 4)
    dk.ring(p, heel, (0, 1, 0), 0.16, 0.04, iron, 10, 4)
    # 顶索（双股）与吊绳、吊钩、悬着的石块。
    for dy in (-0.06, 0.06):
        ft.rope(p, top + Vector((-0.1, dy, 0.25)), tip + Vector((0.05, dy, 0.1)), wood, 0.016, 0.25, 8, 4)
    hook = Vector((tip.x - 0.05, tip.y, -0.95))
    ft.tube(p, tip + Vector((0, 0, -0.12)), hook + UP * 0.25, 0.018, wood, 4)
    ft.sweep(p, ft.curve([hook + UP * 0.25, hook, hook + Vector((0.14, 0, -0.12)), hook + Vector((0.18, 0, 0.0))], 3), 0.035, iron, 6)
    for sx in (-1, 1):
        ft.tube(p, hook + Vector((0.05, 0, -0.1)), hook + Vector((sx * 0.45, 0.0, -0.75)), 0.014, iron, 4)
    dk.plank(p, hook + Vector((0.0, 0.0, -1.1)), (1.2, 0.75, 0.7), stone, 0.35)
    ft.tube(p, heel + Vector((0, 0, 0.14)), tip + Vector((0, 0, 0.12)), 0.016, wood, 4)
    # 手摇绞车：两块三角侧板、卷筒、曲柄；吊绳经桅杆脚回到卷筒。
    winch = Vector((5.6, 0.4, 0.0))
    for dy in (-0.42, 0.42):
        dk.hexa(p, [winch + Vector((x, dy + t, z)) for z, xs in ((0.0, (-0.55, 0.55)), (1.0, (-0.12, 0.12))) for t in (-0.04, 0.04)
                    for x in xs], wood)
    ft.lathe(p, [(0.0, -0.4), (0.2, -0.4), (0.2, 0.4), (0.0, 0.4)], wood, 10, matrix=dk.axis(winch + UP * 0.75, (0, 1, 0)), soft=False)
    for dy in (-0.55, 0.55):
        ft.tube(p, winch + Vector((0, dy * 0.8, 0.75)), winch + Vector((0, dy, 0.75)), 0.025, iron, 6)
        ft.tube(p, winch + Vector((0, dy, 0.75)), winch + Vector((0.32, dy, 0.55)), 0.02, iron, 5)
        ft.tube(p, winch + Vector((0.32, dy, 0.55)), winch + Vector((0.32, dy * 1.25, 0.55)), 0.03, wood, 6)
    ft.tube(p, winch + Vector((-0.1, 0, 0.9)), m + Vector((0.12, -0.12, 0.5)), 0.016, wood, 4)
    # 三根拉索与地锚（木桩 + 压石）。
    for ax, ay in ((6.7, 4.2), (6.7, -2.6), (3.0, 6.7)):
        a = Vector((ax, ay, 0.0))
        ft.rope(p, top + UP * 0.2, a + UP * 0.35, wood, 0.014, 0.35, 10, 4)
        dk.plank(p, a + UP * 0.2, (0.16, 0.16, 0.7), wood, 0.3, 0.25)
        for _ in range(3):
            ft.stone(p, a + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 0.1)), (0.32, 0.26, 0.2), stone, rng,
                     rng.uniform(0, 3), 0.1, 0.1, 0.3, 0.05)


def _yard(p: Piece, rock: str, wood: str, iron: str, stone: str, rng: random.Random) -> None:
    bk.track(p, [(2.75, 3.4, 0.0), (2.75, -6.9, 0.0)], iron, wood, 0.6, 0.6, rng)
    dk.plank(p, (2.75, -6.95, 0.35), (0.9, 0.2, 0.36), wood)
    cart = Vector((2.75, -2.2, 0.17))
    dk.plank(p, cart + UP * 0.42, (0.9, 1.5, 0.1), wood)
    for sx in (-1, 1):
        dk.plank(p, cart + Vector((sx * 0.28, 0, 0.28)), (0.1, 1.3, 0.2), wood)
        for sy in (-1, 1):
            ft.lathe(p, [(0.0, -0.04), (0.17, -0.04), (0.17, -0.02), (0.14, -0.01), (0.14, 0.04), (0.0, 0.04)], iron, 10,
                     matrix=dk.axis(cart + Vector((sx * 0.3, sy * 0.45, 0.0)), (sx, 0, 0)), soft=False)
    for sx in (-1, 1):
        ft.tube(p, cart + Vector((sx * 0.35, 0.75, 0.5)), cart + Vector((sx * 0.35, 1.1, 0.95)), 0.025, wood, 5)
    ft.tube(p, cart + Vector((-0.4, 1.1, 0.95)), cart + Vector((0.4, 1.1, 0.95)), 0.03, wood, 5)
    dk.plank(p, cart + UP * 0.8, (0.8, 1.1, 0.66), stone, 0.06)
    # 成品料石垛：垫木上三层错缝。
    for cx, cy, yaw in ((-4.6, -5.8, 0.04), (-1.4, -6.1, -0.05)):
        for dx in (-1.3, 0.0, 1.3):
            dk.plank(p, (cx + dx, cy, 0.06), (0.14, 1.7, 0.12), wood, yaw)
        for layer, count in enumerate((4, 3, 2)):
            for i in range(count):
                x = cx + (i - (count - 1) / 2) * 0.95
                dk.plank(p, (x + rng.uniform(-0.04, 0.04), cy + rng.uniform(-0.05, 0.05), 0.36 + layer * 0.5), (0.88, 1.2, 0.48), stone,
                         yaw + rng.uniform(-0.04, 0.04))
    # 毛石堆与碎石带。
    for _ in range(46):
        a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random())
        s = rng.uniform(0.2, 0.5)
        ft.stone(p, (5.2 + math.cos(a) * r * 1.6, -5.4 + math.sin(a) * r * 1.4, max(0.0, 1.3 * (1 - r)) + s * 0.12),
                 (s * 1.4, s * 1.0, s * 0.75), rock, rng, rng.uniform(0, 3), rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.3, 0.07)
    dk.rubble(p, (0.8, -5.2, 0.0), 1.6, rock, rng, 24, (0.08, 0.22), 0.5)
    dk.rubble(p, (-3.0, -4.6, 0.0), 1.2, rock, rng, 12, (0.06, 0.18), 0.5)
    # 木披棚：工具架、磨石轮、水桶。
    sx0, sx1, sy0, sy1 = 4.6, 6.9, 4.9, 6.8
    for x in (sx0, (sx0 + sx1) / 2, sx1):
        ft.tube(p, (x, sy0, 0.0), (x, sy0, 2.2), 0.07, wood, 6)
        ft.tube(p, (x, sy1, 0.0), (x, sy1, 2.6), 0.07, wood, 6)
    pitch = math.atan2(0.4, sy1 - sy0)
    for i in range(9):
        y = sy0 - 0.3 + i * 0.28
        dk.plank(p, ((sx0 + sx1) / 2, y, 2.27 + 0.4 * (y - sy0) / (sy1 - sy0)), (sx1 - sx0 + 0.5, 0.27, 0.04), wood, 0.0, 0.0,
                 pitch + rng.uniform(-0.02, 0.02))
    for i in range(8):
        dk.plank(p, (sx0 + 0.15 + i * 0.29, sy1 + 0.09, 1.25), (0.27, 0.04, 2.5), wood, 0.0, rng.uniform(-0.01, 0.01))
    dk.plank(p, ((sx0 + sx1) / 2, sy1 - 0.15, 1.4), (sx1 - sx0 - 0.2, 0.08, 0.08), wood)
    for i in range(5):
        x = sx0 + 0.35 + i * 0.42
        ft.tube(p, (x, sy1 - 0.2, 0.05), (x + 0.05, sy1 - 0.12, 1.45), 0.025, wood, 5)
        dk.plank(p, (x, sy1 - 0.22, 0.12 if i % 2 else 0.1), (0.16, 0.08, 0.14) if i % 2 else (0.32, 0.06, 0.08), iron)
    g = Vector((sx0 + 0.6, sy0 - 0.9, 0.0))
    ft.lathe(p, [(0.0, -0.08), (0.42, -0.08), (0.42, 0.08), (0.0, 0.08)], stone, 16, matrix=dk.axis(g + UP * 0.7, (1, 0, 0)), soft=False)
    for dx in (-0.2, 0.2):
        ft.tube(p, g + Vector((dx, -0.3, 0.0)), g + Vector((dx, 0.0, 0.72)), 0.04, wood, 5)
        ft.tube(p, g + Vector((dx, 0.3, 0.0)), g + Vector((dx, 0.0, 0.72)), 0.04, wood, 5)
    ft.tube(p, g + Vector((-0.3, 0, 0.7)), g + Vector((0.45, 0, 0.7)), 0.02, iron, 5)
    dk.drum(p, (sx1 - 0.4, sy0 - 0.6, 0.0), wood, 0.3, 0.75)


def _fence(p: Piece, wood: str, posts) -> None:
    for q in posts:
        ft.tube(p, q - UP * 0.2, q + UP * 1.05, 0.05, wood, 6)
    for a, b in zip(posts[:-1], posts[1:]):
        ft.rope(p, a + UP * 0.95, b + UP * 0.95, wood, 0.012, 0.12, 6, 4)


def _pit_dressing(p: Piece, rock: str, wood: str, iron: str, stone: str, rng: random.Random) -> None:
    for x, y, d in ((-3.0, 0.6, Vector((-1, 0, 0))), (-4.6, 2.4, Vector((-1, 0, 0))), (-6.15, 3.6, Vector((-1, 0, 0))),
                    (-1.8, -3.45, Vector((0, -1, 0)))):
        top = Vector((x, y, 0.0)) + d * 0.5
        dk.ladder(p, (x, y, _height(x, y) - 0.05), top + UP * (_height(top.x, top.y) + 0.7), Vector((d.y, -d.x, 0)), wood, 0.4, 0.3, 0.025)
    for i, (x, y, yaw) in enumerate(((-2.2, 1.6, 0.2), (-1.0, 4.4, -0.3), (-2.6, 4.6, 0.6))):
        dk.plank(p, (x, y, -3.0 + 0.32), (1.3, 0.8, 0.64), stone if i else rock, yaw)
    for x in (-2.75, -2.4, -2.05):
        ft.tube(p, (x, 1.75, -2.45), (x + 0.02, 1.75, -2.05), 0.02, iron, 4)
    sled = Vector((-0.9, 0.2, -3.0))
    for sx in (-1, 1):
        ft.sweep(p, ft.curve([sled + Vector((sx * 0.4, -0.8, 0.06)), sled + Vector((sx * 0.4, 0.6, 0.06)), sled + Vector((sx * 0.4, 0.9, 0.28))], 3),
                 (0.05, 0.035), wood, 4, profile=SQUARE, normal_hint=UP)
    for i in range(5):
        dk.plank(p, sled + Vector((0, -0.65 + i * 0.3, 0.13)), (0.95, 0.2, 0.04), wood)
    n = 4
    _fence(p, wood, [Vector((PX0 + 0.2 + (0.1 - PX0 - 0.2) * i / n, PY0 - 0.3 + rng.uniform(-0.05, 0.05), 0.0)) for i in range(n + 1)])
    _fence(p, wood, [Vector((PX0 - 0.3, PY0 + 0.5 + i * 1.6, 0.0)) for i in range(7)])


def quarry():
    """采石场：三级台阶石坑 + 东壁坡道 + 木桅杆吊杆吊着石块 + 推车轨道与料石垛 + 毛石堆 + 工具披棚。"""
    asset = "quarry"
    names = materials(asset, [("wall", ("env.grayharbor.rock", (0.64, 0.62, 0.59), 3.0)),
                              ("roof", ("trim.wood.planks", (0.52, 0.45, 0.37), 1.2)),
                              ("trim", ("trim.metal.rust", (0.5, 0.41, 0.34), 1.0, 1.0)),
                              ("stone", ("trim.architecture.stone-block", (0.74, 0.72, 0.67), 1.5))])
    rock, wood, iron, stone = names
    p = piece(asset, names)
    rng = random.Random(8303)
    half = 7.0
    dk.heightfield(p, -half, half, -half, half, 72, 72, _height, lambda c: rock, base=-3.05)
    _faces(p, rock, rng)
    _derrick(p, wood, iron, stone, rng)
    _yard(p, rock, wood, iron, stone, rng)
    _pit_dressing(p, rock, wood, iron, stone, rng)
    p.socket("socket.dust.face", (-2.0, 6.0, -1.5))
    obj, sockets = done(p, ground_z=-3.0, rust_height=1.2)
    return obj, {"sockets": sockets,
                 "terrainCutout": {"shape": "rect", "sizeMeters": [14.0, 14.0], "depthMeters": 3.0, "previewHole": 7.0,
                                   "note": "the model carries its own rim surface at y≈0.03 across the whole footprint; cut the terrain to "
                                           "the footprint so the terraced pit (down to y=-3.0) shows"},
                 "collision": "rim slab with a 8.3 × 10.7 m pit (three 1 m benches on the -X/+Z sides, ramp along +X) + derrick mast",
                 "notes": "pit opening x∈[-6.7,1.6], z∈[-6.7,4.0] (glTF); the ramp descends from the +Z rim along the +X wall"}
