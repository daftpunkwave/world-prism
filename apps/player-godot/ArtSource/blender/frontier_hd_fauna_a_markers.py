"""巡裔营门（fauna-gate）与路标杆（fauna-route-pole）。

核心职责：营门——两根扁圆截面的巨肋自脚下石堆中拔起、外鼓后向内弯，在 5 米多高处交叉，生皮条多道捆扎并垂下皮带；
          交叉点下吊刻纹路标盘，两肋挂骨铃、皮囊、布条；石堆上各卧一副鹿角；门下一道齐地的踏石门槛。
          路标杆——石堆基座、漂木主杆上端以皮条续接一截长骨、杆顶鹿角冠；两道横担挂皮囊、骨铃、按路线编码的结绳与顺风布条。
交互契约：gate() / route_pole() 返回 kit_hd.finish_hd 的 (对象 bld.<key>, 附件)；营门槽 rock / hide / bone（纯骨，灰泥纹理
          牙白色），路标杆槽 rock / hide / bone（漂木与骨，树皮纹理）；营门挂点 socket.door（门洞中心地面）。
约束与禁忌：营门占地 ≤ 8.5×3.5、路标杆 ≤ 2.4×2.4；布条顺西风偏向 +X；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_fauna_a_props as pr
import frontier_hd_fauna_a_rock as rk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

ROCK = (0.52, 0.5, 0.47)
HIDE = (0.55, 0.42, 0.3)
IVORY = (0.82, 0.78, 0.68)
BLEACHED = (0.68, 0.62, 0.52)


def _rib(p, slot: str, ctrl, r0, r1, samples: int = 5):
    """扁圆截面巨肋：沿控制点弧线收分（根部粗、梢部细），截面在拱面内厚、前后方向略扁。返回中心线。"""
    path = ft.curve([Vector(c) for c in ctrl], samples)
    n = len(path)
    radii = []
    for i in range(n):
        t = (i / (n - 1)) ** 1.1
        rx = r0[0] + (r1[0] - r0[0]) * t
        ry = r0[1] + (r1[1] - r0[1]) * t
        radii.append((rx * (1 + 0.06 * math.sin(i * 1.7)), ry))
    ft.sweep(p, path, radii, slot, 10, normal_hint=(0.0, 1.0, 0.0))
    return path


def gate():
    key = "fauna-gate"
    rock, hide, bone = hd.materials(key, ("rock", "env.grayharbor.rock", ROCK, 2.0), ("hide", "trim.fabric.leather", HIDE, 1.0),
                                    ("bone", "trim.architecture.plaster", IVORY, 1.0))
    p = hd.new_piece(f"bld.{key}", [rock, hide, bone])
    rng = random.Random(9404)
    feet = (-2.95, 2.95)
    paths = []
    for s, x in zip((-1, 1), feet):
        dy = 0.07 * s
        ctrl = [(x, dy, -0.45), (s * 3.3, dy, 1.5), (s * 2.85, dy, 3.55), (s * 1.45, dy, 4.95), (s * 0.05, dy, 5.5),
                (-s * 0.75, dy, 5.6)]
        paths.append(_rib(p, bone, ctrl, (0.15, 0.3), (0.06, 0.1)))
        ft.boulder(p, (x + s * 0.1, dy, 0.98), (0.3, 0.22, 0.26), bone, rng, 16, 0.12, soft=True)
        path = paths[-1]
        for frac in (0.22, 0.36, 0.5):
            q = path[int(frac * (len(path) - 1))]
            d = (path[int(frac * (len(path) - 1)) + 1] - q).normalized()
            ft.lashing(p, q, d, 0.27 * (1.0 - 0.4 * frac), hide, 2, 0.05)
    a, b = paths
    qa, qb = min(((u, v) for u in a for v in b), key=lambda t: (t[0] - t[1]).length)
    knot = (qa + qb) / 2
    for k, dz in enumerate((-0.18, 0.0, 0.18)):
        ft.lashing(p, knot + UP * dz, (1.0, 0.0, 0.35 * (k - 1)), 0.2, hide, 2, 0.045)
    for s in (-1, 1):
        ft.sweep(p, ft.curve([knot + Vector((s * 0.12, -0.12, 0.0)), knot + Vector((s * 0.2, -0.2, -0.5)),
                              knot + Vector((s * 0.15 + 0.12, -0.18, -1.2))], 3), [0.03, 0.025, 0.02, 0.018, 0.015, 0.012, 0.01],
                 hide, profile=[(-0.3, -1), (0.3, -1), (0.3, 1), (-0.3, 1)], normal_hint=(0, -1, 0))
    disc_top = knot - UP * 0.25
    pr.route_disc(p, disc_top - UP * 0.85 + Vector((0.0, -0.05, 0.0)), (0.0, -1.0, 0.0), 0.42, bone, hide, rng)
    ft.sweep(p, [disc_top, disc_top - UP * 0.42], 0.015, hide, 4)
    for s in (-1, 1):
        ft.sweep(p, [disc_top + Vector((s * 0.05, 0, 0)), disc_top - UP * 0.42 + Vector((s * 0.3, -0.05, 0.0))], 0.012, hide, 4)
    pr.knot_cord(p, knot + Vector((0.25, -0.05, -0.1)), 1.5, hide, rng, 6)
    pr.knot_cord(p, knot + Vector((-0.25, -0.05, -0.1)), 1.2, hide, rng, 4)
    # 两肋上的挂件：骨铃、皮囊、布条（顺风）。
    for path in (a, b):
        for frac, kind in ((0.3, "bag"), (0.45, "bells"), (0.58, "strips"), (0.68, "bag"), (0.76, "bells")):
            q = path[int(frac * (len(path) - 1))] + Vector((0.0, -0.17, -0.06))
            if kind == "bag":
                pr.hide_bag(p, q, hide, hide, rng, 1.25, 0.35, 1.2)
            elif kind == "bells":
                for k in range(3):
                    pr.bell(p, q + Vector((0.08 * (k - 1), 0.0, -0.02 * k)), bone, hide, 0.11, 0.18 + 0.14 * k)
            else:
                pr.strips(p, q, 5, hide, rng, (0.9, 1.5), (0.1, 0.15), 0.08)
    pr.strips(p, knot + UP * 0.1, 5, hide, rng, (0.9, 1.5), (0.09, 0.14), 0.1)
    # 脚下石堆与卧角、门槛踏石。
    for s, x in zip((-1, 1), feet):
        rk.cairn(p, rock, rng, (x, 0.0), 0.78, 1.05, 18)
        pr.antler(p, Vector((x - s * 0.1, 0.05, 0.95)), (0.0, -0.4, 0.05), (s * 0.6, -0.2, 0.0), 1.0, 0.05, bone, rng, 4)
        pr.antler(p, Vector((x + s * 0.05, -0.05, 0.95)), (0.0, 0.4, 0.05), (s * 0.6, 0.2, 0.0), 0.95, 0.05, bone, rng, 3)
    for x in (-0.75, 0.05, 0.85):
        ft.stone(p, (x + rng.uniform(-0.08, 0.08), rng.uniform(-0.1, 0.1), -0.03), (0.8, rng.uniform(0.6, 0.75), 0.12), rock, rng,
                 yaw=rng.uniform(-0.3, 0.3), chamfer=0.55, jitter=0.06)
    p.socket("socket.door", (0.0, 0.0, 0.0))
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.9)


def route_pole():
    key = "fauna-route-pole"
    rock, hide, wood = hd.materials(key, ("rock", "env.grayharbor.rock", ROCK, 1.5), ("hide", "trim.fabric.leather", HIDE, 1.0),
                                    ("bone", "trim.nature.bark", BLEACHED, 0.8))
    p = hd.new_piece(f"bld.{key}", [rock, hide, wood])
    rng = random.Random(9505)
    rk.cairn(p, rock, rng, (0.0, 0.0), 0.72, 0.75, 13)
    pr.pole(p, (0.0, 0.0, -0.3), (0.04, -0.02, 3.3), 0.11, 0.085, wood, rng, 0.012, 7, 3)
    upper = ft.root(p, [(0.08, 0.02, 2.7), (0.1, 0.0, 3.8), (0.05, 0.03, 4.95)], 0.07, 0.035, wood, 3, 6)
    for z in (2.8, 3.05, 3.25):
        ft.lashing(p, (0.06, 0.0, z), (0, 0, 1), 0.12, hide, 2, 0.035)
    ft.lashing(p, (0.02, 0.0, 1.3), (0, 0, 1), 0.11, hide, 3, 0.035)
    top = upper[-1]
    for side in (-1, 1):
        pr.antler(p, top - UP * 0.12, (0.0, 0.25, 0.0), (side, 0.0, 0.0), 0.85, 0.052, wood, rng, 4)
    ft.lashing(p, top - UP * 0.14, (0, 0, 1), 0.06, hide, 2, 0.03)
    # 两道横担：上担（沿 X）挂皮囊与结绳，下担（沿 Y）挂骨铃与骨串。
    bar_z, bar2_z = 3.95, 3.35
    pr.pole(p, (-0.72, 0.02, bar_z), (0.72, -0.02, bar_z + 0.03), 0.04, 0.032, wood, rng, 0.01, 5, 2)
    pr.pole(p, (0.06, -0.62, bar2_z), (0.06, 0.62, bar2_z - 0.02), 0.035, 0.03, wood, rng, 0.01, 5, 2)
    ft.lashing(p, (0.06, 0.0, bar_z), (0, 0, 1), 0.09, hide, 2, 0.03)
    ft.lashing(p, (0.06, 0.0, bar2_z), (0, 0, 1), 0.1, hide, 2, 0.03)
    pr.hide_bag(p, (-0.62, 0.02, bar_z - 0.03), hide, hide, rng, 1.0, 0.3)
    pr.hide_bag(p, (0.06, 0.52, bar2_z - 0.03), hide, hide, rng, 0.8, 0.22)
    for x, n, ln in ((-0.3, 5, 1.1), (0.25, 3, 0.85), (0.5, 6, 1.3)):
        pr.knot_cord(p, (x, 0.0, bar_z - 0.03), ln, hide, rng, n)
    for y in (-0.5, -0.2):
        pr.bell(p, (0.06, y, bar2_z - 0.03), wood, hide, 0.075, 0.12)
    pr.bone_string(p, (0.06, 0.25, bar2_z - 0.03), 3, wood, hide, rng)
    pr.strips(p, (0.66, 0.0, bar_z + 0.02), 3, hide, rng, (0.55, 0.9), (0.07, 0.11), 0.04)
    pr.strips(p, top - UP * 0.35, 4, hide, rng, (0.9, 1.3), (0.08, 0.12), 0.05)
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.8)
