"""医务所（HD）的附属部分：后部锅炉房 + 钢架水塔 + 圆烟囱与拉线、东侧帆布分诊帐与连廊、气瓶架、后院晾衣场、
双轮手推救护车。

核心职责：给 buildings_hd_clinic 的病房楼补上“怎么运转”的部分——锅炉房烧煤供热水（西侧煤堆盖苫布、东侧烟道接 13 米烟囱、
          屋面排汽口），屋顶钢格构水塔（检修平台、护栏、爬梯、进水管穿后墙进二层病房），分诊帐经帆布连廊接东门、
          帐前长椅与氧气瓶架，后院晾床单与雨水桶，车位停着带半圆帆布篷的手推救护车。
交互契约：各函数把几何写入同一 Piece（槽：p.wall 抹灰 / p.roof 帆布 / p.trim 涂装钢），坐标与病房楼一致（X0..X1 = −9.6..4.4，
          Y0..Y1 = −3.4..4.0）；写入挂点 socket.smoke.0（锅炉烟囱口）与 socket.steam.0（锅炉房排汽口）。
约束与禁忌：拉绳与地锚全部落在 22.5×14.5 占地内；不写文字；随机数只用调用方给的 rng；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_core_parts as parts
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from kit_architecture import Opening

Y1 = 4.0
BX0, BX1, BY0, BY1 = -9.4, -4.8, 4.0, 6.9
BCX, BCY = (BX0 + BX1) / 2, (BY0 + BY1) / 2
ROOF = 4.3
TCX, TCY = -7.25, 5.45
SX, SY, STACK_TOP = -3.9, 5.6, 13.4
TX, TY0, TY1, HALF = 7.5, -5.2, 2.4, 2.4


# ---------------------------------------------------------------------------
# 锅炉房、水塔、烟囱
# ---------------------------------------------------------------------------

def service_wing(p, rng: random.Random) -> None:
    sides = [((BX1, BY0), (BX1, BY1), [Opening(1.4, 0.8, 1.5, 0.9, "vent")]),
             ((BX1, BY1), (BX0, BY1), [Opening(1.2, 1.0, 1.5, 1.2), Opening(3.4, 1.2, 1.8, 0.9, "vent")]),
             ((BX0, BY1), (BX0, BY0), [Opening(1.5, 1.4, 0.0, 2.3, "door")])]
    for a, b, ops in sides:
        kit.wall_segment(p, a, b, 0.3, ROOF - 0.3, 0.35, ops)
    w, d = BX1 - BX0, BY1 - BY0
    hd.band(p, hd.outline_rect(w, d, (BCX, BCY)), hd.plinth_profile(0.35, 0.1), p.wall)
    parts.box(p, (BCX, BCY, ROOF + 0.1), (w, d, 0.2), p.wall)
    for (x0, y0), (x1, y1) in (((BX0, BY1), (BX1, BY1)), ((BX0, BY0 + 0.1), (BX0, BY1)), ((BX1, BY0 + 0.1), (BX1, BY1))):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sx, sy = abs(x1 - x0) + 0.25, abs(y1 - y0) + 0.25
        parts.box(p, (cx, cy, ROOF + 0.4), (max(sx, 0.25), max(sy, 0.25), 0.4), p.wall)
        parts.box(p, (cx, cy, ROOF + 0.64), (max(sx, 0.25) + 0.08, max(sy, 0.25) + 0.08, 0.08), p.trim, facet=True)
    # 排汽管（锅炉安全阀放汽）：屋面穿出、鹅颈弯口。
    vx, vy = BX1 - 0.6, BY1 - 0.55
    fx.pipe(p, [(vx, vy, ROOF + 0.1), (vx, vy, ROOF + 1.6), (vx + 0.35, vy, ROOF + 1.95)], 0.07, p.trim, flanges=False)
    p.socket("socket.steam.0", (vx + 0.45, vy, ROOF + 2.0))
    # 西门（运煤）雨罩与壁灯；北墙消防桶挂架。
    m_w = hd.wall_frame((BX0, BY1), (BX0, BY0))
    hd.oblock(p, m_w @ Matrix.Translation((1.5, 0.35, 2.75)) @ Matrix.Rotation(-0.2, 4, "X"), (0, 0, 0), (1.9, 0.75, 0.05), p.trim)
    for dx in (-0.85, 0.85):
        parts.beam(p, m_w @ Vector((1.5 + dx, 0.02, 2.3)), m_w @ Vector((1.5 + dx, 0.66, 2.66)), 0.05, 0.05, p.trim, facet=True)
    fx.wall_lamp(p, m_w, 0.45, 2.6, p.trim, 0.35)
    m_n = hd.wall_frame((BX1, BY1), (BX0, BY1))
    hd.oblock(p, m_n, (2.3, 0.04, 1.75), (0.95, 0.08, 0.1), p.trim, facet=True)
    for k in range(3):
        ft.lathe(p, [(0.0, -0.32), (0.06, -0.32), (0.15, -0.02), (0.16, 0.0), (0.0, 0.0)], p.trim, 10,
                 center=m_n @ Vector((2.0 + 0.3 * k, 0.18, 1.68)), soft=True)
    _water_tower(p)
    _stack(p)
    _coal(p, rng)


def _water_tower(p) -> None:
    z0, z1 = ROOF + 0.35, 9.6
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.box(p, (TCX + sx * 1.13, TCY + sy * 1.13, ROOF + 0.27), (0.5, 0.5, 0.15), p.wall, facet=True)
    fx.lattice(p, (TCX, TCY), z0, z1, 1.6, 1.36, p.trim, legs=4, panels=3, leg_radius=0.09, brace_radius=0.035, phase=math.pi / 4)
    parts.box(p, (TCX, TCY, z1 + 0.05), (3.2, 3.2, 0.1), p.trim)
    for dy in (-0.7, 0.7):
        parts.box(p, (TCX, TCY + dy, z1 - 0.08), (3.1, 0.12, 0.18), p.trim, facet=True)
    e = 1.55
    parts.rail(p, [(TCX - e, TCY - e, z1 + 0.1), (TCX + e, TCY - e, z1 + 0.1), (TCX + e, TCY + e, z1 + 0.1), (TCX - e, TCY + e, z1 + 0.1),
                   (TCX - e, TCY - e, z1 + 0.1)], p.trim, 1.0, 1.4)
    zt = z1 + 0.1
    r = 1.18
    ft.lathe(p, [(0.0, 0.0), (r, 0.0), (r, 0.06), (r + 0.02, 2.2), (r + 0.1, 2.26), (r + 0.1, 2.32), (0.3, 2.86), (0.3, 2.96), (0.0, 2.96)],
             p.trim, 20, center=(TCX, TCY, zt), soft=True)
    for z in (0.55, 1.15, 1.75):
        parts.hoop(p, (TCX, TCY, zt), r + 0.01, p.trim, z, 0.07, 0.02, 20)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        parts.box(p, (TCX + math.cos(a) * (r + 0.015), TCY + math.sin(a) * (r + 0.015), zt + 1.1), (0.05, 0.05, 2.1), p.trim, yaw=a, facet=True)
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.16, 0.2), (0.28, 0.24), (0.0, 0.36)], p.trim, 10, center=(TCX, TCY, zt + 2.94), soft=True)
    hd.oblock(p, Matrix.Translation((TCX + 0.75, TCY, zt + 2.62)) @ Matrix.Rotation(-0.5, 4, "Y"), (0, 0, 0), (0.5, 0.5, 0.06), p.trim)
    dk.ladder(p, (TCX + r + 0.14, TCY, zt), (TCX + r + 0.14, TCY, zt + 2.3), (0, 1, 0), p.trim, 0.42)
    dk.ladder(p, (TCX + 1.75, TCY + 0.4, ROOF + 0.5), (TCX + 1.75, TCY + 0.4, z1 + 1.1), (0, 1, 0), p.trim, 0.44)
    px = -7.35
    fx.pipe(p, [(px, TCY - 0.3, zt + 0.02), (px, TCY - 0.3, 5.3), (px, Y1 + 0.03, 5.3)], 0.08, p.trim, flange_every=2.0)
    fx.valve(p, (px, TCY - 0.3, 6.8), (1, 0, 0), 0.08, p.trim)
    fx.pipe(p, [(TCX - r - 0.05, TCY + 0.4, zt + 2.05), (TCX - r - 0.25, TCY + 0.4, zt + 2.05), (TCX - r - 0.25, TCY + 0.4, ROOF + 0.25)],
            0.045, p.trim, flanges=False)


def _stack(p) -> None:
    parts.box(p, (SX, SY, 0.35), (1.4, 1.4, 0.7), p.wall)
    fx.stack(p, SX, SY, 0.7, STACK_TOP, 0.5, 0.34, p.wall, p.trim, bands=6, ladder_side=0.0)
    p.socket("socket.smoke.0", (SX, SY, STACK_TOP + 0.15))
    fx.pipe(p, [(BX1 + 0.02, SY, 3.25), (SX - 0.3, SY, 3.25)], 0.2, p.trim, flange_every=0.5)
    zc = 9.4
    rc = 0.5 + (0.34 - 0.5) * (zc - 0.7) / (STACK_TOP - 0.7)
    parts.hoop(p, (SX, SY, 0), rc, p.trim, zc, 0.12, 0.04, 14)
    for ax, ay, az in ((-1.4, 6.95, 0.0), (-1.9, 4.45, 0.0), (BX1 - 0.15, BY1 - 0.2, ROOF + 0.68)):
        top = Vector((SX, SY, zc))
        d = Vector((ax, ay, az)) - top
        top = top + Vector((d.x, d.y, 0)).normalized() * (rc + 0.04)
        dk.wire(p, top, (ax, ay, az + 0.12), p.trim, 0.12, 0.011, 8)
        if az < 0.5:
            parts.box(p, (ax, ay, 0.1), (0.4, 0.4, 0.2), p.wall, facet=True)
        ft.tube(p, Vector((ax, ay, az + 0.12)) + (top - Vector((ax, ay, az))).normalized() * 0.15,
                Vector((ax, ay, az + 0.12)) + (top - Vector((ax, ay, az))).normalized() * 0.55, 0.025, p.trim, 6, soft=False)


def _coal(p, rng) -> None:
    """锅炉房西门外的煤堆：L 形矮挡墙、苫布盖着的煤堆（压沙袋）、靠墙铁锹与煤斗。"""
    parts.box(p, (-10.3, 6.95, 0.55), (1.6, 0.2, 1.1), p.wall)
    parts.box(p, (-11.0, 5.95, 0.55), (0.2, 2.2, 1.1), p.wall)
    dk.mound(p, (-10.25, 6.15, 0.2), 0.75, 0.68, 0.7, p.roof, rng, lumps=0.14)
    for a in (0.6, 2.2, 3.9):
        dk.sandbag(p, (-10.25 + math.cos(a) * 0.62, 6.15 + math.sin(a) * 0.55, 0.2), a + math.pi / 2, p.roof, (0.5, 0.3, 0.15))
    ft.tube(p, (BX0 - 0.12, 4.55, 0.05), (BX0 - 0.1, 4.62, 1.3), 0.018, p.trim, 5, soft=False)
    parts.box(p, (BX0 - 0.14, 4.53, 0.16), (0.24, 0.05, 0.28), p.trim, facet=True, roll=0.05)
    ft.lathe(p, [(0.0, 0.0), (0.24, 0.0), (0.3, 0.4), (0.27, 0.42), (0.0, 0.42)], p.trim, 10, center=(-10.2, 4.6, 0.0), soft=True)


# ---------------------------------------------------------------------------
# 分诊帐
# ---------------------------------------------------------------------------

def triage_annex(p, rng: random.Random) -> None:
    wins = [(1, TY0 + 1.9 * b + 0.475, TY0 + 1.9 * b + 1.425) for b in (0, 2)]
    parts.tent(p, TX, TY0, TY1, HALF, 2.0, 3.7, p.roof, p.trim, 4, door=(0.65, 2.2), windows=wins, guy_sides=(1,), stove_y=1.4,
               fly=(1.15, 2.2, 2.55, 2.15))
    parts.hanging_lamp(p, TX, TY0 - 0.55, 2.42, 0.12, p.trim)
    # 自病房楼东墙绝缘子托架拉一根电线到帐篷前脊杆（给帐内与天幕下的灯供电）。
    bracket = Vector((4.4, -2.9, 3.35))
    parts.box(p, bracket + Vector((0.2, 0, 0)), (0.4, 0.05, 0.05), p.trim, facet=True)
    tip = parts.insulator(p, bracket + Vector((0.36, 0, 0.02)), p.trim, 0.5)
    dk.wire(p, tip, (TX, TY0 + 0.04, 4.0), p.trim, 0.35, 0.012, 10)
    x0, x1, yc = 4.45, TX - HALF + 0.05, -1.2
    parts.beam(p, (x0, yc, 3.0), (x1 + 0.1, yc, 2.02), 1.95, 0.04, p.roof, facet=True)
    for y in (yc - 0.95, yc + 0.95):
        hd.faces_hexa(p, [(x0, y - 0.015, 0.0), (x1, y - 0.015, 0.0), (x0, y + 0.015, 0.0), (x1, y + 0.015, 0.0),
                          (x0, y - 0.015, 2.96), (x1, y - 0.015, 2.04), (x0, y + 0.015, 2.96), (x1, y + 0.015, 2.04)], p.roof, facet=True)
    parts.box(p, ((x0 + x1) / 2, yc, 0.25), (x1 - x0, 1.8, 0.5), p.wall)
    # 连廊外两只药品箱（刚卸下待拆）。
    parts.crate(p, (4.82, -2.75, 0.0), (0.42, 0.75, 0.42), 0.0, p.trim)
    parts.crate(p, (4.8, -2.7, 0.42), (0.4, 0.6, 0.34), 0.12, p.trim)
    parts.pictogram(p, (TX, TY0 - 0.08, 2.86), 0.0, 0.3, p.wall, p.trim, 0.03)
    parts.bench(p, (TX - 1.45, TY0 - 0.4, 0.0), 0.0, 1.3, p.trim)
    # 门内一张行军床（从门口看得见）。
    parts.box(p, (TX + 0.2, TY0 + 1.3, 0.48), (0.72, 1.9, 0.06), p.roof, facet=True)
    for dx in (-0.3, 0.3):
        for dy in (-0.85, 0.85):
            parts.box(p, (TX + 0.2 + dx, TY0 + 1.3 + dy, 0.23), (0.04, 0.04, 0.46), p.trim, facet=True)
    _cylinder_rack(p, rng)


def _cylinder_rack(p, rng) -> None:
    """氧气/麻醉气瓶架：混凝土垫、两根立柱、前链杆与后靠杆、单坡小雨棚；一只气瓶平放在架前待换。"""
    y, x0, x1 = -6.2, 9.25, 10.95
    xc = (x0 + x1) / 2
    parts.box(p, (xc, y, 0.04), (x1 - x0 + 0.1, 0.75, 0.08), p.wall, facet=True)
    for x in (x0, x1):
        parts.box(p, (x, y + 0.2, 0.9), (0.08, 0.08, 1.8), p.trim, facet=True)
        parts.box(p, (x, y - 0.2, 0.85), (0.08, 0.08, 1.7), p.trim, facet=True)
    for z, dy in ((1.05, -0.24), (0.55, -0.24), (1.2, 0.24)):
        ft.tube(p, (x0, y + dy, z), (x1, y + dy, z), 0.018, p.trim, 5, soft=False)
    hd.oblock(p, ft.place((xc, y, 1.86), 0.0, 0.0, 0.12), (0, 0, 0), (x1 - x0 + 0.3, 0.95, 0.04), p.trim)
    for k in range(5):
        parts.gas_cylinder(p, (x0 + 0.27 + 0.29 * k + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.03, 0.03), 0.08), p.trim, 0.11, 1.32)
    parts.gas_cylinder(p, (9.35, -6.98, 0.11), p.trim, 0.11, 1.32, 0.0, math.pi / 2)


# ---------------------------------------------------------------------------
# 后院
# ---------------------------------------------------------------------------

def back_yard(p, rng: random.Random) -> None:
    hd.stairs(p, (-0.7, Y1 + 1.03, 0.0), math.pi, 1.6, 2, 0.275, 0.3, p.wall)
    hd.oblock(p, ft.place((-0.7, Y1 + 0.45, 2.98), 0.0, 0.0, -0.16), (0, 0, 0), (1.9, 0.95, 0.05), p.trim)
    for dx in (-0.8, 0.8):
        parts.beam(p, (-0.7 + dx, Y1 + 0.02, 2.4), (-0.7 + dx, Y1 + 0.85, 2.92), 0.05, 0.05, p.trim, facet=True)
    parts.hanging_lamp(p, -0.7, Y1 + 0.6, 2.94, 0.12, p.trim)
    # 晾衣场：两端 T 形木杆、两道绳、中间撑杆；绳上床单、地上一只洗衣筐。
    xa, xb, h = 1.1, 10.5, 2.35
    lines = (5.25, 6.45)
    for x in (xa, xb):
        parts.box(p, (x, (lines[0] + lines[1]) / 2, h / 2), (0.1, 0.1, h), p.trim)
        parts.box(p, (x, (lines[0] + lines[1]) / 2, h - 0.05), (0.08, lines[1] - lines[0] + 0.5, 0.08), p.trim, facet=True)
    sag = 0.32
    for li, y in enumerate(lines):
        a, b = Vector((xa, y, h - 0.1)), Vector((xb, y, h - 0.1))
        mid = (xa + xb) / 2 + (0.6 if li else -0.4)
        zm = h - 0.1 + 0.05
        ft.rope(p, a, (mid, y, zm), p.roof, 0.009, sag * 0.45, 8, 4)
        ft.rope(p, (mid, y, zm), b, p.roof, 0.009, sag * 0.45, 8, 4)
        ft.tube(p, (mid, y + 0.45, 0.03), (mid, y, zm + 0.08), 0.025, p.trim, 5, soft=False)

        def line_z(x, mid=mid, zm=zm):
            if x < mid:
                t = (x - xa) / (mid - xa)
                base = h - 0.1 + (zm - h + 0.1) * t
            else:
                t = (x - mid) / (xb - mid)
                base = zm + (h - 0.1 - zm) * t
            return base - sag * 0.45 * 4 * t * (1 - t)

        spots = (1.95, 3.5, 6.9, 8.5) if li == 0 else (2.6, 4.3, 7.6, 9.4)
        for k, x in enumerate(spots):
            w = 1.25 if k % 2 == 0 else 1.05
            if abs(x - mid) < w / 2 + 0.15:
                continue
            ta, tb = (x - w / 2, y, line_z(x - w / 2) - 0.01), (x + w / 2, y, line_z(x + w / 2) - 0.01)
            parts.hung_sheet(p, ta, tb, rng.uniform(0.95, 1.2), p.roof, rng)
    ft.lathe(p, [(0.0, 0.0), (0.3, 0.0), (0.36, 0.34), (0.38, 0.36), (0.0, 0.36)], p.roof, 12, center=(2.1, 5.85, 0.0), soft=True)
    parts.box(p, (2.1, 5.85, 0.4), (0.5, 0.4, 0.12), p.roof, yaw=0.4, facet=True)
    # 焚化桶（烧换下的绷带与敷料）：两块垫砖上的铁桶、加料口、短烟管与防雨帽。
    ix, iy = -2.4, 6.45
    for dx in (-0.22, 0.22):
        parts.box(p, (ix + dx, iy, 0.1), (0.2, 0.7, 0.2), p.wall, facet=True)
    dk.drum(p, (ix, iy, 0.2), p.trim, 0.36, 0.92)
    parts.box(p, (ix, iy - 0.35, 0.6), (0.3, 0.06, 0.22), p.trim, facet=True)
    ft.tube(p, (ix + 0.1, iy + 0.1, 1.1), (ix + 0.1, iy + 0.1, 2.35), 0.07, p.trim, 8)
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.0, 0.12)], p.trim, 8, center=(ix + 0.1, iy + 0.1, 2.45), soft=False)
    p.soot_points.append((ix + 0.1, iy + 0.1, 2.45))


# ---------------------------------------------------------------------------
# 手推救护车
# ---------------------------------------------------------------------------

def hand_ambulance(p, base, yaw: float) -> None:
    """双轮手推救护车：辐条车轮与轴、两根车架长杆（前端撑脚、后端把手）、车上担架与头端半圆帆布篷。"""
    m = ft.place(base, yaw)
    zr = 0.46
    for s in (-1, 1):
        c = Vector((0.15, s * 0.42, zr))
        ax = m @ dk.axis(c, (0, s, 0))
        ft.lathe(p, [(0.38, -0.03), (0.45, -0.03), (0.45, 0.03), (0.38, 0.03)], p.trim, 16, matrix=ax, soft=False, loop=True)
        ft.lathe(p, [(0.0, -0.06), (0.07, -0.06), (0.07, 0.06), (0.0, 0.06)], p.trim, 8, matrix=ax, soft=False)
        for k in range(8):
            a = 2 * math.pi * k / 8
            ft.tube(p, ax @ Vector((0, 0, 0)), ax @ Vector((math.cos(a) * 0.4, math.sin(a) * 0.4, 0)), 0.012, p.trim, 4, soft=False)
    ft.tube(p, m @ Vector((0.15, -0.46, zr)), m @ Vector((0.15, 0.46, zr)), 0.025, p.trim, 6, soft=False)
    for s in (-1, 1):
        y = s * 0.3
        ft.sweep(p, [m @ Vector((-1.55, y, 0.62)), m @ Vector((-1.15, y, 0.76)), m @ Vector((1.1, y, 0.76))], 0.022, p.trim, 6, soft=False)
        ft.tube(p, m @ Vector((0.15, y, zr)), m @ Vector((0.15, y, 0.76)), 0.025, p.trim, 6, soft=False)
        ft.tube(p, m @ Vector((1.0, y, 0.76)), m @ Vector((1.12, y, 0.02)), 0.02, p.trim, 5, soft=False)
    parts.stretcher(p, m @ Vector((0.0, 0.0, 0.84)), yaw, p.trim, p.roof, 2.05, 0.56)
    grid = []
    for x in (0.35, 0.75, 1.05):
        grid.append([m @ Vector((x, -math.cos(t) * 0.34, 0.84 + math.sin(t) * 0.4)) for t in (math.pi * k / 8 for k in range(9))])
    ft.panel(p, grid, 0.015, p.roof)
    for x in (0.35, 1.05):
        ft.sweep(p, [m @ Vector((x, -math.cos(t) * 0.35, 0.84 + math.sin(t) * 0.41)) for t in (math.pi * k / 8 for k in range(9))],
                 0.014, p.trim, 5, soft=False)
