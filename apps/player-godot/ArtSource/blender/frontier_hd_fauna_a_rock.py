"""巡裔 A 组：天然岩体与干砌石作构件（岩洞聚居岩体、岩棚、议事场、营门石堆共用）。

核心职责：圆角块凸包（逐角随机圆钝：冻裂新茬锋利、风化老面圆钝，用于坠落巨石、坐石、卡石）；草皮斑块；
          干砌石墙（沿折线逐层错缝、收分、压顶，内含连续墙芯以便远景剔除小石后仍完整）与石堆。
          连续层理岩体见 frontier_hd_fauna_a_strata。
交互契约：所有函数把几何写入同一 frontier_kit.Piece；坐标沿用 Blender（Z 上、−Y 为正面）；槽名由调用方传入。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；不使用负缩放；凸包块均为闭合体；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_kit import Piece

DIRS_HI = [Vector(d).normalized() for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 0, 1), (0, 1, 1), (1, 1, 1))]
DIRS_LO = [Vector(d).normalized() for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1))]


# ---------------------------------------------------------------------------
# 圆角块
# ---------------------------------------------------------------------------

def block_points(size, rng: random.Random, rounding=(0.12, 0.42), top_round: float = 1.3, jitter: float = 0.035,
                 taper: float = 0.0, detail: bool = True):
    """圆角块点云：8 个角各一簇方向点，角半径逐角随机；top_round 放大顶部四角的圆钝，taper 让块体上小下大。"""
    sx, sy, sz = size
    m = min(sx, sy, sz) / 2
    dirs = DIRS_HI if detail else DIRS_LO
    pts = []
    for cz in (-1, 1):
        for cy in (-1, 1):
            for cx in (-1, 1):
                r = min(m * rng.uniform(*rounding) * (top_round if cz > 0 else 1.0), m * 0.9)
                c = Vector((cx * (sx / 2 - r) + rng.uniform(-jitter, jitter) * sx,
                            cy * (sy / 2 - r) + rng.uniform(-jitter, jitter) * sy,
                            cz * (sz / 2 - r) + rng.uniform(-jitter, jitter) * sz * 0.4))
                for d in dirs:
                    q = c + Vector((cx * d.x, cy * d.y, cz * d.z)) * r
                    k = 1.0 - taper * (q.z / sz + 0.5)
                    pts.append(Vector((q.x * k, q.y * k, q.z)))
    return pts


def rock_block(p: Piece, center, size, slot: str, rng: random.Random, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0,
               **kw):
    return ft.hull(p, block_points(size, rng, **kw), slot, ft.place(center, yaw, pitch, roll))


# ---------------------------------------------------------------------------
# 草皮
# ---------------------------------------------------------------------------

def turf(p: Piece, slot: str, rng: random.Random, center, rx: float, ry: float, height: float = 0.18, yaw: float = 0.0):
    """草皮斑块：贴在岩面上的低矮起伏垫，底部略埋入岩面。"""
    x, y, z = center
    dk.mound(p, (x, y, z - 0.02), rx, ry, height, slot, rng, yaw=yaw, lumps=0.22, segments=12)


# ---------------------------------------------------------------------------
# 干砌石墙、石堆
# ---------------------------------------------------------------------------

def _along(path, s: float):
    """折线上弧长 s 处的点与切向。"""
    pts = [Vector((q[0], q[1], 0.0)) for q in path]
    for a, b in zip(pts, pts[1:]):
        seg = (b - a).length
        if s <= seg or b is pts[-1]:
            t = min(max(s / max(seg, 1e-6), 0.0), 1.0)
            return a.lerp(b, t), (b - a).normalized()
        s -= seg
    return pts[-1], (pts[-1] - pts[-2]).normalized()


def path_length(path) -> float:
    return sum((Vector(b) - Vector(a)).length for a, b in zip(path, path[1:]))


def drystone(p: Piece, slot: str, rng: random.Random, path, height: float, depth: float, top_depth: float | None = None,
             course: float = 0.3, length=(0.42, 0.78), z0: float = -0.2, ragged: float = 0.15, core: bool = True,
             end_taper: float = 0.0, cheap: bool = False):
    """干砌石墙：沿平面折线逐层错缝砌毛石，上层收窄；末层不齐（缺石）；墙芯为连续梯形扫掠（远景剔除小石后仍完整）。
    end_taper > 0 时两端墙高渐低（自然收头）；cheap=True 时用低面数削角石（长墙省面）。"""
    top_depth = top_depth if top_depth is not None else depth * 0.62
    total = path_length(path)
    courses = max(1, round((height - z0) / course))
    ch = (height - z0) / courses
    if core:
        pts = [Vector((q[0], q[1], 0.0)) for q in path]
        prof_h = height - z0 - ch * 0.6
        prof = [(-depth / 2 + 0.07, 0.0), (depth / 2 - 0.07, 0.0), (top_depth / 2 - 0.06, prof_h), (-top_depth / 2 + 0.06, prof_h)]
        dense = []
        for i in range(max(2, int(total / 0.8)) + 1):
            q, _ = _along(path, total * i / max(2, int(total / 0.8)))
            dense.append(q + Vector((0, 0, z0)))
        ft.sweep(p, dense, 1.0, slot, profile=[(y, x) for x, y in prof], soft=False, normal_hint=(0, 0, 1))
    for k in range(courses):
        t = (k + 0.5) / courses
        dep = depth + (top_depth - depth) * t
        z = z0 + k * ch
        s = -rng.uniform(0.0, 0.5) * length[1]
        while s < total - 0.05:
            ln = rng.uniform(*length)
            a, b = max(s, 0.0), min(s + ln, total)
            s += ln
            if b - a < 0.18:
                continue
            mid = (a + b) / 2
            if end_taper > 0:
                edge = min(mid, total - mid) / end_taper
                if z > z0 + (height - z0) * min(1.0, 0.35 + edge):
                    continue
            if k == courses - 1 and rng.random() < ragged:
                continue
            q, tan = _along(path, mid)
            yaw = math.atan2(tan.y, tan.x)
            h = ch * rng.uniform(0.95, 1.35)
            if cheap:
                ft.stone(p, (q.x, q.y, z + h / 2), (b - a + 0.04, dep * rng.uniform(0.85, 1.05), h), slot, rng,
                         yaw=yaw + rng.uniform(-0.12, 0.12), pitch=rng.uniform(-0.1, 0.1), roll=rng.uniform(-0.1, 0.1),
                         chamfer=rng.uniform(0.5, 0.7), jitter=0.09)
                continue
            rock_block(p, (q.x, q.y, z + h / 2), (b - a + 0.04, dep * rng.uniform(0.85, 1.05), h), slot, rng,
                       yaw=yaw + rng.uniform(-0.12, 0.12), pitch=rng.uniform(-0.12, 0.12), roll=rng.uniform(-0.1, 0.1),
                       rounding=(0.35, 0.8), top_round=1.1, jitter=0.07, detail=False)
            if rng.random() < 0.3:
                side = rng.choice((-1, 1))
                n = Vector((-tan.y, tan.x, 0.0)) * side * dep * 0.48
                s = rng.uniform(0.1, 0.17)
                ft.stone(p, (q.x + n.x + tan.x * (b - a) / 2, q.y + n.y + tan.y * (b - a) / 2, z + h * 0.85),
                         (s * 1.4, s, s * 0.7), slot, rng, yaw=yaw, chamfer=0.45, jitter=0.1)


def cairn(p: Piece, slot: str, rng: random.Random, center, radius: float, height: float, stones: int = 14):
    """石堆：低面数圆丘芯 + 逐层收小的毛石；center 可带底面 z；返回顶面中心高度。"""
    x, y = center[0], center[1]
    base = center[2] if len(center) > 2 else 0.0
    ft.lathe(p, [(0.0, -0.3), (radius * 0.92, -0.3), (radius * 0.85, height * 0.25), (radius * 0.55, height * 0.65),
                 (radius * 0.25, height * 0.88), (0.0, height * 0.9)], slot, 9, center=(x, y, base), soft=False,
             warp=lambda a, i, r, z: (r * (1 + 0.12 * math.sin(3 * a + x)), z))
    placed = 0
    rows = max(2, int(height / 0.28))
    for row in range(rows):
        t = row / rows
        rr = radius * (1.0 - 0.8 * t)
        n = max(1, int(stones * (1.0 - t) / rows * 1.6))
        for i in range(n):
            if placed >= stones:
                break
            a = 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / n + row * 0.7
            s = rng.uniform(0.28, 0.42) * radius * (1.15 - 0.5 * t) / 0.6
            q = (x + math.cos(a) * rr * 0.8, y + math.sin(a) * rr * 0.8, base + height * t + s * 0.22)
            ft.stone(p, q, (s * 1.2, s * 0.9, s * 0.6), slot, rng, yaw=a + rng.uniform(-0.4, 0.4), pitch=rng.uniform(-0.25, 0.25),
                     roll=rng.uniform(-0.3, 0.1), chamfer=0.64, jitter=0.11)
            placed += 1
    return base + height
