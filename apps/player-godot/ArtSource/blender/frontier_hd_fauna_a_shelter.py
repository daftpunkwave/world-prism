"""巡裔岩棚（fauna-rock-shelter）：一块下部被掏空的层理巨岩，前沿岩檐外挑成避风的浅洞。

核心职责：层理岩体生成器铺出穹形巨岩（西侧最厚、背坡被冻土碎石坡埋住下半截），正面一处凹槽浅洞（口宽 3 米、高 2.5 米、
          进深约 2.7 米，后壁 hearth 槽），洞顶一层外挑约 1.2 米成岩檐，檐上一道烟缝；西侧干砌挡风墙弧形包住洞口西半，
          东半立一道漂木杆兽皮屏；洞内皮褥与余烬；洞前小石圈火塘、两处坐石/坐木、柴捆、骨角挂钉上的皮囊与结绳路标。
交互契约：rock_shelter() 返回 kit_hd.finish_hd 的 (对象 bld.fauna-rock-shelter, 附件)；槽 rock / hide / bone / hearth；
          挂点 socket.door、socket.fire.0、socket.seat.0..1、socket.smoke.0。正面 −Y；背面与两侧逐级降到地面。
约束与禁忌：占地 ≤ 16×11 米、埋深 ≤ 1.5 米；随机数固定种子；无锯材、无钉、无金属；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import dressing_kit as dk
import frontier_hd_fauna_a_props as pr
import frontier_hd_fauna_a_rock as rk
import frontier_hd_fauna_a_strata as st
import frontier_kit as ft
import kit_hd as hd

KEY = "fauna-rock-shelter"
ROCK = (0.52, 0.5, 0.47)
HIDE = (0.55, 0.42, 0.3)
BONE = (0.68, 0.62, 0.52)
EMBER = (0.34, 0.24, 0.17)

LEVELS = [-0.5, 0.95, 1.75, 2.5, 3.3, 4.35, 5.0, 5.6]
X_RANGE = (-6.3, 6.1)
MOUTH = st.Notch(0.3, 1.5, 0.8, -0.5, 2.5)
CLEFTS = [st.Cleft(1.05, 0.3, 2.5, 2.2), st.Cleft(-3.6, 0.26, -0.5, 2.6)]
FIRE = (1.7, -3.95)


def height(x: float, y: float) -> float:
    """穹形巨岩：西侧略高，背坡圆收。"""
    u = (x + 0.6) / 6.9
    v = (y - 0.2) / 4.6 if y > 0.2 else 0.0
    base = max(0.0, 1.0 - u * u - v * v)
    h = 5.6 * base ** 0.55 * (1.0 + 0.08 * math.sin(0.9 * x + 0.5))
    return h + 0.25 * math.sin(1.4 * x - 0.8 * y) * min(1.0, h / 2.0)


def front(k: int, x: float) -> float:
    noise = 0.14 * math.sin(1.5 * x + 2.3 * k) + 0.07 * math.sin(3.9 * x + k)
    y = -2.15 + 0.84 * (x / 6.0) ** 2
    t = min(max((x + 2.6) / 0.9, 0.0), 1.0) * min(max((3.4 - x) / 0.9, 0.0), 1.0)
    t = t * t * (3 - 2 * t)
    if k <= 2:
        y += 0.45 * t
    if k == 3:
        y -= 1.3 * t
    if k >= 4:
        y += 0.25 * (k - 3)
    return y + noise


def skirt(x: float, y: float) -> float:
    t = min(max((y + 2.2 - 3.2) / 2.0, 0.0), 1.0)
    ex = min(max((7.9 - abs(x)) / 1.6, 0.0), 1.0)
    ey = min(max((5.4 - y) / 1.5, 0.0), 1.0)
    s = (0.62 * height(x, y) - 0.2) * t * t * (3 - 2 * t) * ex * ey
    return max(s, 0.0) - 0.25


def keep_clear(x: float, y: float) -> bool:
    if -2.2 < x < 3.2 and y < -1.3:
        return False
    return math.hypot(x - FIRE[0], y - FIRE[1]) > 1.9 and skirt(x, y) < -0.2


def rock_shelter():
    rock, hide, bone, glow = hd.materials(
        KEY, ("rock", "env.grayharbor.rock", ROCK, 3.0), ("hide", "trim.fabric.leather", HIDE, 1.2),
        ("bone", "trim.nature.bark", BONE, 1.0), ("hearth", "env.grayharbor.rock", EMBER, 2.0, None, {"role": "hearth"}))
    p = hd.new_piece(f"bld.{KEY}", [rock, hide, bone, glow])
    rng = random.Random(9202)
    runs = st.strata(p, rock, glow, rng, LEVELS, X_RANGE, front, height, 4.9, [MOUTH], CLEFTS, step=0.4, joint=(2.0, 3.6),
                     erosion=0.9)
    dk.heightfield(p, -7.9, 7.9, -0.5, 5.4, 32, 12, skirt, lambda c: rock, base=-0.5)
    # 檐上烟缝：缝口卡石、缝底火光；岩顶孤石与草皮。
    c = CLEFTS[0]
    yf = st.front_at(runs, c.x - 0.5, 2.9, -3.2)
    rk.rock_block(p, (c.x, yf + 0.4, 3.05), (0.75, 0.7, 0.6), rock, rng, yaw=0.15, rounding=(0.25, 0.5))
    rk.rock_block(p, (c.x, yf + 1.5, 2.75), (c.gap + 0.08, 1.2, 0.4), glow, rng, detail=False)
    ztop = max(st.top_at(runs, c.x - 0.5, yf + 1.6), st.top_at(runs, c.x + 0.5, yf + 1.6))
    p.socket("socket.smoke.0", (c.x, yf + 1.6, ztop))
    p.soot_points += [(c.x, yf + 1.6, ztop - 0.2), (0.3, -2.6, 2.2), (0.3, -3.2, 2.9)]
    for x, y, s in ((-2.6, 1.2, 0.8), (2.4, 1.6, 0.65)):
        z = st.top_at(runs, x, y, 0.0)
        if z > 2.0:
            rk.rock_block(p, (x, y, z + 0.5 * s), (2.3 * s, 1.8 * s, 1.25 * s), rock, rng, yaw=rng.uniform(0, 3.1),
                          rounding=(0.35, 0.6), taper=0.12)
    for x, y in ((-1.2, 2.6), (1.2, 0.4), (-3.8, 0.8), (3.4, 2.2)):
        z = st.top_at(runs, x, y, 0.0)
        if z > 1.0:
            rk.turf(p, hide, rng, (x, y, z - 0.05), rng.uniform(0.5, 0.9), rng.uniform(0.4, 0.7), 0.15, rng.uniform(0, 3))
    for x, y, s in ((-6.9, -1.9, 0.85), (6.6, -1.2, 0.7), (-5.6, -3.4, 0.6), (5.2, 3.9, 0.8)):
        rk.rock_block(p, (x, y, max(0.0, skirt(x, y)) + s * 0.28), (s * 1.4, s * 1.05, s * 0.85), rock, rng,
                      yaw=rng.uniform(0, 3.1), pitch=rng.uniform(-0.3, 0.3), roll=rng.uniform(-0.3, 0.3), rounding=(0.12, 0.5),
                      taper=0.15)
    st.scree(p, rock, rng, runs, keep_clear, density=1.6, big=0.1, limit=(7.9, 5.4))
    _mouth(p, rock, hide, bone, glow, rng, runs)
    _yard(p, rock, hide, bone, glow, rng)
    return hd.finish_hd(p, ground_z=0.0, rust_height=1.0)


def _mouth(p, rock, hide, bone, glow, rng: random.Random, runs):
    """西侧弧形干砌挡风墙、东侧兽皮屏、洞内皮褥与余烬、洞口挂钉。"""
    rk.drystone(p, rock, rng, [(-1.3, -1.75), (-1.75, -2.9), (-1.2, -3.85), (-0.2, -4.2)], 1.25, 0.72, z0=-0.2, end_taper=0.55)
    poles = [Vector((1.0, -2.75, 0.0)), Vector((2.0, -2.55, 0.0)), Vector((2.75, -2.05, 0.0))]
    tops = []
    for q in poles:
        top = q + Vector((rng.uniform(-0.05, 0.05), 0.0, 2.15 + rng.uniform(-0.1, 0.1)))
        pr.pole(p, q - Vector((0, 0, 0.3)), top, 0.055, 0.04, bone, rng, 0.02)
        tops.append(top)
    for a, b in zip(tops, tops[1:]):
        pr.pole(p, a - Vector((0, 0, 0.08)), b - Vector((0, 0, 0.08)), 0.035, 0.03, bone, rng, 0.01)
        bot_a, bot_b = Vector((a.x, a.y, 0.22)), Vector((b.x, b.y, 0.22))
        pr.hide_sheet(p, (a - Vector((0, 0.05, 0.14)), b - Vector((0, 0.05, 0.14)), bot_b - Vector((0, 0.05, 0)),
                          bot_a - Vector((0, 0.05, 0))), hide, rng, 3, 4, 0.1, (0.4, 1.0, 0.0), 0.06, 0.025)
        ft.lashing(p, a - Vector((0, 0, 0.08)), (0, 0, 1), 0.06, hide, 2, 0.03)
    pr.strips(p, tops[-1] + Vector((0, 0, 0.05)), 3, hide, rng, (0.5, 0.9))
    # 洞内。
    ft.lathe(p, [(0.0, 0.02), (0.42, 0.02), (0.46, 0.06), (0.24, 0.09), (0.0, 0.1)], glow, 10, center=(0.6, -0.4, 0.0))
    for k in range(6):
        a = 2 * math.pi * k / 6
        ft.stone(p, (0.6 + math.cos(a) * 0.52, -0.4 + math.sin(a) * 0.52, 0.07), (0.26, 0.2, 0.2), rock, rng, yaw=a, chamfer=0.45)
    pr.hide_rug(p, (-0.6, -0.6), (1.4, 0.95), 0.4, hide, rng)
    pr.hide_rug(p, (1.0, -1.3), (1.1, 0.8), -0.3, hide, rng)
    for x, y in ((-0.85, 0.05), (1.55, -0.1)):
        ft.lathe(p, [(0.0, 0.0), (0.18, 0.02), (0.22, 0.22), (0.14, 0.42), (0.07, 0.48), (0.0, 0.49)], hide, 8, center=(x, y, 0.0))
    mouth_y = st.front_at(runs, -1.4, 1.2, -2.2)
    tip = pr.peg(p, (-1.45, mouth_y - 0.05, 1.95), (-0.3, -1.0, 0.0), bone)
    pr.hide_bag(p, tip, hide, hide, rng, 1.0, 0.22)
    pr.knot_cord(p, tip + Vector((0.05, 0, 0)), 0.8, hide, rng, 4)
    tip = pr.peg(p, (2.05, st.front_at(runs, 2.05, 1.5, -2.2) - 0.05, 1.7), (0.35, -1.0, 0.0), bone)
    pr.bone_string(p, tip, 4, bone, hide, rng)
    p.socket("socket.door", (0.4, -1.4, 0.0))


def _yard(p, rock, hide, bone, glow, rng: random.Random):
    fx, fy = FIRE
    pr.fire_pit(p, (fx, fy), rock, glow, bone, rng, 0.55, 9)
    p.socket("socket.fire.0", (fx, fy, 0.0))
    a = math.radians(200)
    x, y = fx + math.cos(a) * 1.35, fy + math.sin(a) * 1.35
    rk.rock_block(p, (x, y, 0.15), (0.68, 0.52, 0.46), rock, rng, yaw=a, rounding=(0.45, 0.75), top_round=1.0)
    pr.hide_rug(p, (x, y), (0.58, 0.46), a + math.pi / 2, hide, rng, 0.39)
    p.socket("socket.seat.0", (x, y, 0.41))
    a = math.radians(345)
    x, y = fx + math.cos(a) * 1.35, fy + math.sin(a) * 1.35
    t = Vector((-math.sin(a), math.cos(a), 0.0))
    c = Vector((x, y, 0.19))
    pr.pole(p, c - t * 0.8, c + t * 0.8, 0.19, 0.17, bone, rng, 0.01, 7)
    p.socket("socket.seat.1", (x, y, 0.38))
    pr.woodpile(p, (3.6, -2.0), -0.3, 1.2, 3, 3, bone, rng, 0.085)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        base = Vector((4.6 + math.cos(a) * 0.55, -3.3 + math.sin(a) * 0.55, -0.1))
        pr.pole(p, base, Vector((4.6, -3.3, 1.75)) + (Vector((4.6, -3.3, 1.75)) - base).normalized() * 0.25, 0.035, 0.025, bone,
                rng, 0.02)
    ft.lashing(p, (4.6, -3.3, 1.75), (0, 0, 1), 0.06, hide, 2, 0.03)
    pr.hide_bag(p, (4.62, -3.3, 1.7), hide, hide, rng, 1.2, 0.2, 1.5)
    pr.strips(p, (4.58, -3.28, 1.78), 3, hide, rng, (0.5, 0.9))
