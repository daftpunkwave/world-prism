"""巡裔半地下石屋的入口与户外器物：颌骨门柱与鹿角门楣、拉开的门帘、内门帘、牛粪饼垛与浮木、绷皮架、门边坐石。

核心职责：给 frontier_hd_fauna_b_hut 提供“有人在过冬”的近景细节——入口一对弯曲颌骨立柱、横楣骨杆上交叉的两支鹿角、
          半拉开并系在柱上的毛边门帘；屋内内门帘；蜂巢状码放的干牛粪饼垛与斜靠的浮木堆；弯杆圈绷着兽皮、皮绳放射拉紧的
          绷皮架（两根腿杆、顶横杆与后撑）；门边两块垫石托起的坐石与搭在上面的毛皮。
交互契约：入口函数接收石屋的 at(r, lat, z) 入口坐标函数；hide_frame 返回工作挂点位置，door_seat 返回坐面挂点位置，
          由调用方写 socket；槽名由调用方传入。
约束与禁忌：不用锯材与金属；随机数由调用方传入固定种子的 random.Random；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_fauna_b_kit as fk
import frontier_kit as ft
from frontier_kit import UP


def _axes(at):
    o = at(0.0)
    return (at(1.0) - o).normalized(), (at(0.0, 1.0) - o).normalized()


def mouth(p, at, stone, hide, bone, rng: random.Random, pass_z: float, r: float = 4.9):
    """廊口：两根外弯内收的颌骨立柱、横楣骨杆、两支交叉鹿角、半拉开的门帘与系绳、柱上挂囊。"""
    d, lat = _axes(at)
    for s in (1, -1):
        fk.curved(p, [at(r - 0.02, s * 0.74, pass_z - 0.06), at(r, s * 0.84, 0.25), at(r + 0.02, s * 0.78, 1.05),
                      at(r + 0.03, s * 0.6, 1.58)], bone, 0.1, 0.06)
    fk.pole(p, at(r + 0.07, 0.98, 1.47), at(r + 0.07, -0.98, 1.47), bone, 0.06, 0.055, bow=0.04, side=UP)
    for s in (1, -1):
        ft.lashing(p, at(r + 0.05, s * 0.72, 1.47), lat, 0.085, hide, 2, 0.035)
        fk.antler(p, at(r + 0.1, s * 0.1, 1.5), lat * s * 0.7 + UP * 0.75 + d * 0.1, 1.45, bone, rng, 4, up=d * 0.6 + UP * 0.4 + lat * s * 0.3,
                  r0=0.075)
    ft.lashing(p, at(r + 0.08, 0.0, 1.5), lat, 0.11, hide, 3, 0.04)
    grid = []
    for i in range(5):
        t = i / 4
        z = 1.42 - (1.42 - pass_z - 0.1) * t
        left, right = 0.72, -0.05 + 0.42 * t ** 1.3
        grid.append([at(r + 0.13 + 0.04 * math.sin(c * 2.1 + t * 3), left + (right - left) * c / 3, z) for c in range(4)])
    ft.panel(p, grid, 0.03, hide)
    ft.sweep(p, [at(r + 0.2, 0.32, 0.15), at(r + 0.16, 0.6, 0.2), at(r + 0.05, 0.84, 0.25)], 0.016, hide, 4)
    fk.bag(p, at(r + 0.12, -0.86, 1.1), hide, hide, rng, 0.9, 0.2)


def inner_flap(p, at, hide, bone, floor: float, r: float = 2.74):
    """内门帘：横杆挂在内门洞上沿，帘子半掩，留出一条透光缝。"""
    fk.pole(p, at(r, 0.72, 1.4), at(r, -0.72, 1.4), bone, 0.04, 0.035)
    grid = []
    for i in range(4):
        t = i / 3
        z = 1.36 - (1.36 - floor - 0.08) * t
        left, right = 0.62, -0.12 + 0.36 * t ** 1.5
        grid.append([at(r - 0.04 + 0.03 * math.sin(c * 2.4 + t * 2), left + (right - left) * c / 3, z) for c in range(4)])
    ft.panel(p, grid, 0.03, hide)


def fuel_stack(p, xy, stone, hide, bone, rng: random.Random, yaw: float = 0.3):
    """燃料：横码的浮木垛上搭一张压石兽皮，旁边几摞晒干的牛粪饼，再旁边斜靠成锥的浮木。"""
    c = Vector((xy[0], xy[1], 0.0))
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    s = Vector((-d.y, d.x, 0.0))
    for row, n in enumerate((5, 4, 3)):
        for k in range(n):
            x = (k - (n - 1) / 2) * 0.2
            z = 0.09 + row * 0.16
            ft.tube(p, c + s * x - d * (0.65 + rng.uniform(-0.08, 0.08)) + Vector((0, 0, z)),
                    c + s * x + d * (0.65 + rng.uniform(-0.08, 0.08)) + Vector((0, 0, z + rng.uniform(-0.02, 0.02))),
                    rng.uniform(0.07, 0.095), bone, 6)
    grid = [[c + d * (-0.75 + 1.5 * j / 3) + s * (-0.62 + 1.24 * i / 3)
             + Vector((0, 0, 0.6 - 0.84 * abs(i / 3 - 0.5) ** 1.5 + 0.03 * math.sin(j * 2.2))) for j in range(4)] for i in range(4)]
    ft.panel(p, grid, 0.03, hide)
    for k in (-1, 1):
        fk.cobble(p, c + d * k * 0.45 + Vector((0, 0, 0.7)), (0.3, 0.26, 0.2), stone, rng, yaw)
    for j in range(3):
        base = c - s * (0.95 + 0.05 * j) + d * (-0.4 + 0.4 * j)
        for k in range(rng.randint(4, 7)):
            fk.cobble(p, base + Vector((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), 0.05 + 0.085 * k)), (0.3, 0.28, 0.08), hide,
                      rng, rng.uniform(0, 3), rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), count=8, box=0.85)
    w = c + d * 1.4 - s * 0.2
    apex = w + Vector((0.05, 0.02, 1.55))
    for k in range(7):
        a = 2 * math.pi * k / 7 + rng.uniform(-0.2, 0.2)
        base = w + Vector((math.cos(a) * 0.5, math.sin(a) * 0.5, -0.08))
        fk.pole(p, base, apex + (apex - base).normalized() * rng.uniform(0.1, 0.35), bone, rng.uniform(0.035, 0.055), 0.025,
                bow=rng.uniform(-0.06, 0.06))
    ft.lashing(p, apex - Vector((0, 0, 0.05)), UP, 0.08, hide, 2, 0.035)


def hide_frame(p, xy, facing: float, hide, bone, rng: random.Random):
    """绷皮架：两根腿杆 + 顶横杆 + 后撑，弯杆圈绑在腿杆间，兽皮用放射皮绳拉紧。返回工作挂点。"""
    f = Vector((math.cos(facing), math.sin(facing), 0.0))
    s = Vector((-f.y, f.x, 0.0))
    lean = 0.2
    u = UP * math.cos(lean) - f * math.sin(lean)
    c0 = Vector((xy[0], xy[1], 0.0))
    for side in (1, -1):
        fk.pole(p, c0 + s * side * 0.95 - u * 0.15, c0 + s * side * 0.9 + u * 2.05, bone, 0.05, 0.035, bow=0.03 * side, side=s)
    fk.pole(p, c0 + s * 1.1 + u * 1.95, c0 - s * 1.1 + u * 1.95, bone, 0.04, 0.035, bow=0.03, side=UP)
    fk.pole(p, c0 - f * 1.05 + Vector((0, 0, -0.1)), c0 + u * 1.97 - f * 0.05, bone, 0.045, 0.035)
    c = c0 + u * 1.08
    hoop = []
    for i in range(18):
        t = 2 * math.pi * i / 18
        k = 1 + 0.04 * math.sin(3 * t + 0.7)
        hoop.append(c + s * math.cos(t) * 0.82 * k + u * math.sin(t) * 0.76 * k)
    ft.sweep(p, hoop, 0.04, bone, 6, closed=True)
    for side in (1, -1):
        ft.lashing(p, c + s * side * 0.86, u, 0.07, hide, 2, 0.03)
    grid = []
    for i in range(5):
        y = -1 + 2 * i / 4
        row = []
        for j in range(5):
            x = -1 + 2 * j / 4
            corner = 0.16 if (i in (0, 4) and j in (0, 4)) else 0.0
            px = x * math.sqrt(1 - y * y / 2) * (1 + corner)
            py = y * math.sqrt(1 - x * x / 2) * (1 + corner)
            bulge = 0.05 * (1 - x * x) * (1 - y * y)
            row.append(c + s * px * 0.6 + u * py * 0.56 + f * (0.02 + bulge))
        grid.append(row)
    ft.panel(p, grid, 0.025, hide)
    for i in range(5):
        for j in range(5):
            if i not in (0, 4) and j not in (0, 4):
                continue
            q = grid[i][j]
            rel = q - c
            th = math.atan2(rel.dot(u) / 0.76, rel.dot(s) / 0.82)
            ft.tube(p, q, c + s * math.cos(th) * 0.8 + u * math.sin(th) * 0.74, 0.008, hide, 4)
    return c0 + f * 0.9


def door_seat(p, pos, yaw: float, stone, hide, rng: random.Random):
    """门边坐石：两块垫石托一块平石，上搭毛皮。返回坐面挂点。"""
    c = Vector((pos[0], pos[1], 0.0))
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    for k in (-1, 1):
        fk.cobble(p, c + d * k * 0.3 + Vector((0, 0, 0.12)), (0.3, 0.32, 0.3), stone, rng, yaw)
    fk.slab(p, c + Vector((0, 0, 0.33)), (0.95, 0.46, 0.14), stone, rng, yaw)
    s = Vector((-d.y, d.x, 0.0))
    grid = [[c + d * (-0.42 + 0.84 * j / 3) + s * (-0.3 + 0.6 * i / 3) + Vector((0, 0, 0.42 - 0.12 * (i in (0, 3)) - 0.06 * (j in (0, 3))))
             for j in range(4)] for i in range(4)]
    ft.panel(p, grid, 0.03, hide)
    return c + Vector((0, 0, 0.44))
