"""巡裔皮帐的门帘与户外器物：卷起的门帘、斜靠的背架与皮卷、坐石与毛皮、木棍撑起的门帘遮檐、火塘三脚架与煮囊、骨橇。

核心职责：给 frontier_hd_fauna_b_tent 两款皮帐提供“正在迁徙途中”的近景细节；全部是弯杆、骨、皮与石，没有锯材与金属。
交互契约：函数接收调用方的曲面函数与槽名；seat_roll 返回坐面挂点；随机数由调用方传入固定种子的 random.Random。
约束与禁忌：构件均为闭合体；不悬空（落地、靠在帐面上或挂在杆上）；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_fauna_b_kit as fk
import frontier_kit as ft
from frontier_kit import UP


def door_flap_rolled(p, surf, ud: float, du: float, dv: float, hide, rng: random.Random):
    """门帘卷起绑在门楣上，一侧垂下半幅。"""
    a = fk.on(surf, ud - du * 1.1, dv - 0.02, 0.16)
    b = fk.on(surf, ud + du * 1.1, dv - 0.02, 0.16)
    fk.bundle(p, a, b, 0.11, hide, hide, rng, 2)
    grid = []
    for r in range(4):
        t = r / 3
        row = []
        for c in range(3):
            u = ud + du * (0.35 + 0.65 * c / 2)
            v = dv - 0.03 - (dv - 0.12) * t
            row.append(fk.on(surf, u, v, 0.14 + 0.06 * t + 0.02 * math.sin(c * 2 + t * 3)))
        grid.append(row)
    ft.panel(p, grid, 0.03, hide)


def pack_frame(p, base, azimuth: float, bone, hide, rng: random.Random):
    """背架：两根侧杆斜靠帐面、三道横撑绑扎，架上绑一卷皮、挂一只皮囊，旁边地上再放一卷。"""
    out = Vector((math.cos(azimuth), math.sin(azimuth), 0.0))
    side = Vector((-out.y, out.x, 0.0))
    b = Vector(base)
    feet, tops = [], []
    for k in (1, -1):
        foot = b + out * 0.95 + side * k * 0.3 - Vector((0, 0, 0.05))
        top = b + out * 0.28 + side * k * 0.24 + Vector((0, 0, 1.45))
        fk.pole(p, foot, top, bone, 0.04, 0.03)
        feet.append(foot)
        tops.append(top)
    for t in (0.15, 0.5, 0.85):
        fk.pole(p, feet[0].lerp(tops[0], t) + side * 0.04, feet[1].lerp(tops[1], t) - side * 0.04, bone, 0.025, 0.025)
    mid = (feet[0].lerp(tops[0], 0.55) + feet[1].lerp(tops[1], 0.55)) / 2 + out * 0.17
    fk.bundle(p, mid + side * 0.42, mid - side * 0.42, 0.16, hide, hide, rng, 2)
    fk.bag(p, (feet[0].lerp(tops[0], 0.86) + feet[1].lerp(tops[1], 0.86)) / 2 + out * 0.05, hide, hide, rng, 1.0, 0.18)
    g = b + out * 1.3 - side * 0.7
    fk.bundle(p, g + side * 0.4 + Vector((0, 0, 0.15)), g - side * 0.4 + Vector((0, 0, 0.16)), 0.15, hide, hide, rng, 2)


def seat_roll(p, pos, yaw: float, hide, stone, rng: random.Random):
    """坐处：一块扁平坐石上搭折叠的毛皮。返回坐面挂点。"""
    c = Vector((pos[0], pos[1], 0.0))
    fk.pillow(p, c + Vector((0, 0, 0.15)), (0.6, 0.46, 0.34), stone, rng, yaw)
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    s = Vector((-d.y, d.x, 0.0))
    grid = [[c + d * (-0.36 + 0.72 * j / 3) + s * (-0.3 + 0.6 * i / 3)
             + Vector((0, 0, 0.36 - 0.13 * (i in (0, 3)) - 0.07 * (j in (0, 3)) + 0.01 * math.sin(i + j))) for j in range(4)] for i in range(4)]
    ft.panel(p, grid, 0.035, hide)
    return c + Vector((0, 0, 0.38))


def prop_flap(p, surf, ridge_end, hide, bone, stone, rng: random.Random):
    """窝棚东口北半边的门帘：上沿缝在口沿，外角用一根木棍撑起成遮檐，低角拉绳压石。"""
    r1 = Vector(ridge_end)
    stick_top = Vector((r1.x + 1.05, 0.3, 1.78))
    low = Vector((r1.x + 0.75, 1.3, 0.5))
    grid = []
    for r in range(4):
        t = r / 3
        row = []
        for c in range(5):
            w = c / 4
            e = fk.on(surf, 0.5 + 0.38 * w, 0.0, 0.06)
            o = stick_top.lerp(low, w)
            row.append(e.lerp(o, t) - Vector((0, 0, 0.1 * math.sin(math.pi * t) * math.sin(math.pi * (0.3 + 0.7 * w)))))
        grid.append(row)
    ft.panel(p, grid, 0.03, hide)
    fk.pole(p, Vector((stick_top.x + 0.06, stick_top.y - 0.04, -0.18)), stick_top + Vector((0, 0, 0.14)), bone, 0.035, 0.028)
    fk.tie_down(p, low, Vector((low.x + 0.5, low.y + 0.28, 0.0)), hide, stone, rng, 0.03, 0.32)


def fire_sticks(p, fire, bone, hide, rng: random.Random):
    """火塘上的三脚架与吊着的煮食皮囊。"""
    c = Vector(fire)
    apex = c + Vector((0.02, 0.0, 1.35))
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        foot = c + Vector((math.cos(a) * 0.52, math.sin(a) * 0.52, -0.1))
        fk.pole(p, foot, apex + (apex - foot).normalized() * 0.22, bone, 0.035, 0.025)
    ft.lashing(p, apex, UP, 0.06, hide, 2, 0.03)
    fk.bag(p, apex - Vector((0, 0, 0.05)), hide, hide, rng, 1.25, 0.32)


def sled(p, pos, yaw: float, bone, hide, rng: random.Random):
    """骨橇：两根前端上翘的骨滑木、四道绑扎横档，上载皮卷与皮囊。"""
    c = Vector(pos)
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    s = Vector((-d.y, d.x, 0.0))
    for k in (1, -1):
        o = c + s * k * 0.3
        path = [o - d * 0.9 + UP * 0.05, o - d * 0.2 + UP * 0.05, o + d * 0.6 + UP * 0.06, o + d * 0.95 + UP * 0.22, o + d * 1.02 + UP * 0.4]
        ft.sweep(p, ft.curve(path, 2), [(0.045, 0.03)] * 9, bone, 6, normal_hint=UP)
    for x in (-0.7, -0.2, 0.3, 0.75):
        ft.tube(p, c + d * x + s * 0.38 + UP * 0.1, c + d * x - s * 0.38 + UP * 0.1, 0.025, bone, 5)
    fk.bundle(p, c - d * 0.55 + UP * 0.28, c + d * 0.35 + UP * 0.28, 0.17, hide, hide, rng, 3)
    fk.bag(p, c + d * 0.55 + s * 0.1 + UP * 0.5, hide, hide, rng, 1.0, 0.02)
