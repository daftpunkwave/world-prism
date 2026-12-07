"""巡裔岩洞聚居的洞口与营地装点（供 frontier_hd_fauna_a_cave 调用）。

核心职责：主洞——半封洞口的干砌挡风墙、弯枝拱架与门帘（西半垂帘、东半卷起）、洞内火塘余烬与皮褥、皮棚门廊
          （岩檐下骨角钉承脊、漂木叉柱与椽、三张搭接兽皮、西侧石墙加皮墙封风、东侧敞开）、门廊前交叉长牙拱与灰角头骨；
          东小洞——弧形挡风墙与弯枝门帘；上洞——岩台挡风墙、横杆门帘、岩台踏石与皮绳扶手、刻口独木梯；
          前场——石圈火塘与三脚吊锅、四处坐石/坐木、柴垛、粪饼垛、晾皮架；岩顶——峰顶石堆与经幡角冠杆。
交互契约：位置与 frontier_hd_fauna_a_cave 的空腔常量一致（主洞口 x −5.25..−0.75、口线 y≈−3.7；东洞 x 5.4..8.4；
          上洞 x −12.3..−9.8、洞底 z 3.25）；挂点 door/fire/seat/work 在此登记；keep_clear 给倒石堆避让区。
约束与禁忌：盛行风自西：挡风墙与皮墙都在西侧，开口朝东；无锯材、无钉、无金属；随机数由调用方传入；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_fauna_a_props as pr
import frontier_hd_fauna_a_rock as rk
import frontier_hd_fauna_a_strata as st
import frontier_kit as ft
from frontier_kit import UP

FIRE = (3.4, -7.0)


def keep_clear(x: float, y: float) -> bool:
    """倒石堆避让：门廊、火塘、柴垛、各洞口与洞内、晾皮架、梯脚。"""
    if -5.9 < x < 2.0 and -7.6 < y < -3.3:
        return False
    if math.hypot(x - FIRE[0], y - FIRE[1]) < 2.7:
        return False
    if 1.0 < x < 5.4 and -4.7 < y < -2.6:
        return False
    if -5.6 < x < -0.4 and y > -4.6:
        return False
    if 4.5 < x < 9.1 and y > -5.7:
        return False
    if 9.4 < x < 13.0 and -5.8 < y < -3.0:
        return False
    return not (-9.4 < x < -6.8 and -7.6 < y < -4.4)


# ---------------------------------------------------------------------------
# 主洞与门廊
# ---------------------------------------------------------------------------

def main_mouth(p, rock, hide, bone, glow, rng: random.Random, runs):
    """主洞西半：干砌矮墙 + 横杆垂帘（上沿留出黑洞口）；东半为皮棚门廊入口；洞内余烬火塘、皮褥与皮囊。"""
    rk.drystone(p, rock, rng, [(-5.55, -3.45), (-4.7, -3.9), (-3.85, -3.85)], 1.0, 0.75, z0=-0.2, end_taper=0.4)
    bar_a, bar_b = Vector((-5.45, -4.1, 2.72)), Vector((-1.85, -4.1, 2.62))
    pr.peg(p, (-5.65, -3.7, 2.72), (-0.2, -1.0, 0.0), bone, 0.3, 0.045)
    pr.pole(p, bar_a, bar_b, 0.05, 0.045, bone, rng, 0.006)
    # 白天门帘拢到西侧并束起，洞口敞开。
    pr.curtain(p, bar_a + Vector((0.15, -0.05, -0.03)), bar_a + Vector((1.05, -0.05, -0.04)), 2.3, hide, rng, 3.5, 0.16, 10, 4,
               0.04, 0.18)
    ft.lashing(p, bar_a + Vector((0.6, -0.14, -1.25)), (0, 0, 1), 0.24, hide, 2, 0.04)
    pr.curtain(p, bar_b + Vector((-0.85, -0.05, -0.02)), bar_b + Vector((-0.1, -0.05, -0.02)), 1.7, hide, rng, 3.0, 0.14, 9, 3,
               0.03, 0.12)
    # 洞内：余烬火塘、皮褥、靠壁皮囊。
    ft.lathe(p, [(0.0, 0.02), (0.55, 0.02), (0.6, 0.07), (0.3, 0.1), (0.0, 0.12)], glow, 10, center=(-2.6, -1.1, 0.0))
    for k in range(7):
        a = 2 * math.pi * k / 7
        ft.stone(p, (-2.6 + math.cos(a) * 0.68, -1.1 + math.sin(a) * 0.68, 0.08), (0.3, 0.22, 0.22), rock, rng, yaw=a, chamfer=0.45)
    pr.hide_rug(p, (-4.3, -1.6), (1.5, 1.0), 0.3, hide, rng)
    pr.hide_rug(p, (-1.4, -0.7), (1.3, 0.9), -0.5, hide, rng)
    for x, y in ((-4.7, -0.7), (-4.2, -0.4), (-1.0, -1.9)):
        ft.lathe(p, [(0.0, 0.0), (0.2, 0.02), (0.24, 0.25), (0.15, 0.48), (0.08, 0.55), (0.0, 0.56)], hide, 8, center=(x, y, 0.0))
    # 洞口两侧骨角挂钉：皮囊、结绳路标、骨串。
    tip = pr.peg(p, (-5.6, -3.95, 2.25), (-0.25, -1.0, 0.0), bone)
    pr.hide_bag(p, tip, hide, hide, rng, 1.0, 0.25)
    tip = pr.peg(p, (-5.75, -4.05, 1.55), (-0.4, -1.0, 0.0), bone, 0.3)
    pr.knot_cord(p, tip, 0.75, hide, rng, 5)
    tip = pr.peg(p, (-0.4, -4.2, 2.1), (0.3, -1.0, 0.0), bone)
    pr.bone_string(p, tip, 4, bone, hide, rng)
    pr.knot_cord(p, tip + Vector((0.06, 0, 0)), 0.9, hide, rng, 4)
    p.socket("socket.door.0", (-1.9, -3.0, 0.0))
    porch(p, rock, hide, bone, rng)


def porch(p, rock, hide, bone, rng: random.Random):
    """皮棚门廊（罩住主洞东半入口）：洞口线上两根叉柱 + 东端岩缝骨钉承脊，前排三根叉柱承前梁，七根椽、两张搭接兽皮；
    西侧皮墙挡风（被西风压得内凹），东侧敞开；前梁挂水囊。"""
    ridge_y, ridge_z, front_y, front_z = -3.98, 2.38, -6.35, 1.98
    x0, x1 = -2.0, 1.35

    def forked(x, y, z):
        base = Vector((x, y - 0.03, -0.3))
        top = Vector((x + rng.uniform(-0.05, 0.05), y, z - 0.05))
        pr.pole(p, base, top, 0.09, 0.075, bone, rng, 0.015)
        for s in (-1, 1):
            ft.root(p, [top - UP * 0.05, top + Vector((s * 0.1, 0.0, 0.18)), top + Vector((s * 0.16, -0.02, 0.3))], 0.05, 0.025,
                    bone, 2, 5)

    for x in (-1.85, 1.25):
        forked(x, ridge_y, ridge_z)
    pr.peg(p, (1.3, -3.3, ridge_z + 0.02), (0.0, -1.0, 0.0), bone, 0.75, 0.06)
    pr.pole(p, (x0 - 0.1, ridge_y, ridge_z + 0.07), (x1 + 0.1, ridge_y, ridge_z + 0.05), 0.075, 0.06, bone, rng, 0.006)
    for x in (-1.85, 1.25):
        forked(x, front_y, front_z)
        ft.lashing(p, (x, front_y, front_z + 0.07), (1, 0, 0), 0.095, hide, 3, 0.035)
        ft.lashing(p, (x, ridge_y, ridge_z + 0.07), (1, 0, 0), 0.095, hide, 3, 0.035)
    pr.pole(p, (x0 - 0.1, front_y, front_z + 0.07), (x1 + 0.15, front_y, front_z + 0.07), 0.075, 0.065, bone, rng, 0.006)
    slope = Vector((0.0, front_y - ridge_y, front_z - ridge_z)).normalized()
    for i in range(5):
        x = x0 + 0.1 + i * (x1 - x0 - 0.2) / 4
        a = Vector((x, ridge_y + 0.2, ridge_z + 0.13))
        b = Vector((x + rng.uniform(-0.08, 0.08), front_y, front_z + 0.13)) + slope * 0.45
        pr.pole(p, a, b, 0.05, 0.042, bone, rng, 0.008)
    lift = Vector((0.0, 0.0, 0.16))
    for xa, xb in ((x0 - 0.15, 0.0), (-0.3, x1 + 0.2)):
        a = Vector((xa, ridge_y + 0.25, ridge_z + 0.13)) + lift
        b = Vector((xb, ridge_y + 0.25, ridge_z + 0.13)) + lift
        c = Vector((xb, front_y, front_z + 0.1)) + slope * 0.5 + lift
        d = Vector((xa, front_y, front_z + 0.1)) + slope * 0.5 + lift
        pr.hide_sheet(p, (a, b, c, d), hide, rng, 4, 6, 0.06, (0.0, 0.0, -1.0), 0.08, 0.03)
    for x in (-0.9, 0.6):
        q = Vector((x, front_y - 0.42, front_z + 0.14))
        ft.rope(p, q + Vector((0, 2.5, 0.45)), q, hide, 0.014, -0.04, 6, 4)
    pr.hide_sheet(p, ((x0 - 0.05, ridge_y - 0.05, ridge_z), (x0 - 0.02, front_y - 0.05, front_z), (x0, front_y - 0.05, 0.95),
                      (x0 - 0.03, ridge_y - 0.05, 0.95)), hide, rng, 3, 5, 0.13, (1.0, 0.0, 0.0), 0.06, 0.03)
    for x, s, sl in ((-1.2, 1.1, 1.6), (-0.7, 0.95, 1.45), (0.5, 0.85, 1.0), (0.9, 0.9, 1.3)):
        pr.hide_bag(p, (x, front_y - 0.02, front_z), hide, hide, rng, s, 0.16, sl)
    tusk_arch(p, rock, hide, bone, rng, front_y - 0.45, -2.15, 1.55)


def tusk_arch(p, rock, hide, bone, rng: random.Random, y: float, xl: float, xr: float):
    """门廊前的交叉长牙拱：两根巨牙自石堆中拔起、向内弯并在顶部交叉，皮绳捆扎，挂灰角头骨、路标盘与骨铃。"""
    left, right = Vector((xl, y, -0.35)), Vector((xr, y, -0.35))
    a = pr.tusk(p, left, (xr - 0.9, y - 0.15, 4.2), (-1.0, -0.12, 0.45), 0.22, 0.06, bone, 6, 9)
    b = pr.tusk(p, right, (xl + 0.9, y - 0.15, 4.2), (1.0, -0.12, 0.45), 0.22, 0.06, bone, 6, 9)
    cross = min(((qa, qb) for qa in a for qb in b), key=lambda t: (t[0] - t[1]).length)
    mid = (cross[0] + cross[1]) / 2
    ft.lashing(p, mid, (0, 0, 1), 0.2, hide, 4, 0.05)
    pr.horn_skull(p, mid + Vector((0.0, -0.26, 0.08)), (0.0, -1.0, -0.2), bone, rng, 1.15)
    pr.route_disc(p, mid + Vector((0.0, -0.12, -0.72)), (0.0, -1.0, 0.0), 0.3, bone, hide, rng)
    ft.sweep(p, [mid + Vector((0.0, -0.1, -0.1)), mid + Vector((0.0, -0.12, -0.42))], 0.012, hide, 4)
    for q, n in ((a[len(a) * 2 // 3], 3), (b[len(b) * 2 // 3], 3)):
        for k in range(n):
            pr.bell(p, q + Vector((rng.uniform(-0.1, 0.1), -0.05, -0.05 - k * 0.04)), bone, hide, 0.07, 0.12 + 0.12 * k)
        pr.strips(p, q + Vector((0, -0.05, 0.05)), 3, hide, rng, (0.5, 0.9))
    for q in (left, right):
        rk.cairn(p, rock, rng, (q.x, q.y), 0.62, 0.7, 12)


# ---------------------------------------------------------------------------
# 东小洞、上洞、梯
# ---------------------------------------------------------------------------

def east_mouth(p, rock, hide, bone, glow, rng: random.Random, runs):
    rk.drystone(p, rock, rng, [(5.05, -3.0), (4.85, -4.05), (5.55, -4.9), (6.75, -5.1)], 1.35, 0.78, z0=-0.2, end_taper=0.6)
    pr.bent_arch(p, (5.55, -3.25), (8.25, -3.25), 2.3, 0.06, bone, rng, lean=(0.0, 0.05))
    pr.pole(p, (5.55, -3.3, 2.05), (7.2, -3.3, 2.2), 0.035, 0.03, bone, rng, 0.01)
    pr.curtain(p, (5.65, -3.36, 2.02), (7.1, -3.36, 2.15), 2.0, hide, rng, 2.0, 0.07, 7, 3, 0.15)
    pr.hide_rug(p, (7.0, -1.0), (1.4, 1.0), 0.4, hide, rng)
    tip = pr.peg(p, (8.75, -3.05, 1.85), (0.4, -1.0, 0.0), bone)
    pr.hide_bag(p, tip, hide, hide, rng, 0.9, 0.2)
    pr.strips(p, tip + Vector((0.05, 0, 0)), 2, hide, rng, (0.5, 0.8))
    p.socket("socket.door.1", (7.4, -2.3, 0.0))


def upper_mouth(p, rock, hide, bone, glow, rng: random.Random, runs):
    z = 3.25
    rk.drystone(p, rock, rng, [(-12.75, -3.2), (-12.6, -4.35), (-11.7, -4.8)], z + 1.1, 0.7, z0=z - 0.15, end_taper=0.5)
    pr.pole(p, (-12.55, -3.35, 5.35), (-9.55, -3.35, 5.4), 0.06, 0.05, bone, rng, 0.006)
    pr.curtain(p, (-12.25, -3.42, 5.3), (-11.45, -3.42, 5.31), 1.95, hide, rng, 3.0, 0.1, 6, 3, 0.05)
    pr.curtain(p, (-10.4, -3.42, 5.32), (-9.95, -3.42, 5.33), 1.6, hide, rng, 2.0, 0.08, 4, 3, 0.05)
    pr.hide_rug(p, (-11.0, -1.4), (1.4, 0.9), 0.2, hide, rng, z + 0.02)
    p.socket("socket.door.2", (-10.5, -2.4, z))
    # 岩台踏石与皮绳扶手。
    for i, x in enumerate((-9.45, -8.85, -8.3)):
        ft.stone(p, (x, -4.1 + 0.15 * (i % 2), z + 0.04), (0.62, 0.55, 0.12), rock, rng, yaw=rng.uniform(-0.4, 0.4), chamfer=0.4)
    tips = [pr.peg(p, (x, st.front_at(runs, x, zz, -3.0) + 0.05, zz), (0.0, -1.0, 0.0), bone, 0.3) for x, zz in
            ((-7.6, 4.35), (-9.2, 4.45), (-10.0, 4.45))]
    for a, b in zip(tips, tips[1:]):
        ft.rope(p, a, b, hide, 0.014, 0.12, 6, 4)
    pr.knot_cord(p, tips[0], 0.8, hide, rng, 3)
    pr.notched_ladder(p, (-8.05, -6.65, -0.15), (-7.95, -5.2, 3.75), 0.17, bone, rng)
    pr.strips(p, (-7.95, -5.2, 3.72), 3, hide, rng, (0.6, 1.0))


# ---------------------------------------------------------------------------
# 前场与岩顶
# ---------------------------------------------------------------------------

def yard(p, rock, hide, bone, glow, rng: random.Random):
    fx, fy = FIRE
    pr.fire_pit(p, (fx, fy), rock, glow, bone, rng, 0.75)
    pr.tripod_pot(p, (fx, fy), bone, rock, hide, rng)
    p.socket("socket.fire.0", (fx, fy, 0.0))
    seats = ((150, "stone"), (232, "log"), (308, "stone"), (22, "log"))
    for i, (deg, kind) in enumerate(seats):
        a = math.radians(deg)
        x, y = fx + math.cos(a) * 1.8, fy + math.sin(a) * 1.8
        if kind == "stone":
            rk.rock_block(p, (x, y, 0.16), (0.7, 0.55, 0.5), rock, rng, yaw=a, detail=True, rounding=(0.3, 0.5), top_round=1.2)
            pr.hide_rug(p, (x, y), (0.62, 0.5), a + math.pi / 2, hide, rng, 0.41)
            p.socket(f"socket.seat.{i}", (x, y, 0.43))
        else:
            t = Vector((-math.sin(a), math.cos(a), 0.0))
            c = Vector((x, y, 0.2))
            pr.pole(p, c - t * 0.9, c + t * 0.9, 0.2, 0.18, bone, rng, 0.01, 7)
            p.socket(f"socket.seat.{i}", (x, y, 0.4))
    pr.woodpile(p, (2.75, -3.55), -math.pi / 2, 1.7, 4, 3, bone, rng, 0.1)
    p.socket("socket.work.1", (2.75, -4.45, 0.0))
    pr.dung_stack(p, (4.1, -3.45), 0.05, hide, rng, 4, 3, 0.32)
    pr.drying_frame(p, (11.2, -4.2), 0.0, 2.3, 2.35, bone, hide, rng)
    p.socket("socket.work.0", (11.2, -5.0, 0.0))
    frame2 = pr.drying_frame(p, (13.4, -3.2), -0.35, 1.7, 1.9, bone, hide, rng)
    pr.strips(p, frame2[1][1], 2, hide, rng, (0.4, 0.7))


def summit_marker(p, rock, hide, bone, rng: random.Random, base):
    """峰顶：石堆 + 漂木经幡杆（角冠、皮囊、骨铃、顺风长条），60 米外也能看见的营地记号。"""
    x, y, z = base
    ztop = rk.cairn(p, rock, rng, (x, y, z), 0.9, 0.9, 14)
    top = Vector((x + 0.1, y, ztop + 3.6))
    path = pr.pole(p, (x, y, z), top, 0.12, 0.06, bone, rng, 0.02, 7, 4)
    for side in (-1, 1):
        pr.antler(p, top - UP * 0.15, (0.0, 0.3, 0.0), (side, 0.0, 0.0), 0.95, 0.05, bone, rng, 3)
    ft.lashing(p, top - UP * 0.2, (0, 0, 1), 0.075, hide, 3, 0.035)
    for k in range(4):
        pr.strips(p, path[-2] - UP * (0.3 + 0.35 * k), 2, hide, rng, (1.0, 1.8), (0.1, 0.16))
    pr.hide_bag(p, path[-3] + Vector((0.08, 0, 0)), hide, hide, rng, 0.9, 0.15)
    pr.bell(p, path[-2] + Vector((-0.08, 0, 0)), bone, hide, 0.09, 0.2)
