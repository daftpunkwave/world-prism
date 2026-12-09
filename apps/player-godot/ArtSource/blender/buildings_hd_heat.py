"""热站（HD）：环间橙光的来源——石砌锅炉房 + 高砖烟囱 + 正立面两组护栅散热片 + 斜皮带上煤与钢煤斗 + 两侧保温热力管。

核心职责：按剪影记忆点（细高烟囱、锅炉房屋脊气楼、前立面的橙色散热片）拼装热站：带勒脚/隅石/檐口的石砌锅炉房，
          弓形拱窗与敞开的锅炉门（门扇外开，可见炉门与窥孔的火光），瓦楞铁皮双坡顶（逐张铺设、上压下）与百叶气楼、
          屋面安全阀排汽管，西侧砖烟囱（收分、加固箍、护笼爬梯）与烟道，东侧斜皮带输送机自煤堆上煤到钢煤斗、
          斜溜槽入炉；两根保温热力管自东西山墙出、贴地走向相邻地块（西段带 Ω 形伸缩弯，管端入地处有混凝土护口），
          闸阀手轮与压力表；前院补水罐、灰桶、独轮车、铁锹与矮石煤仓墙。
交互契约：heat_station() 返回 kit_hd.finish_hd 的 (对象, 挂点)；对象 bld.heat-station.t1.lod0；
          槽 wall=石砌（锅炉房、烟囱、基座、管墩、煤仓墙）、roof=锈铁（屋面、门扇、管道、钢构、煤斗、输送机、护栅、煤堆）、
          trim=只放发光件（散热片、炉门、窥孔），role radiator，整槽随城市热度发橙光；
          挂点 socket.smoke.0（烟囱口）、socket.steam.0（排汽管口）、socket.door（锅炉门前地面）。Blender 内 −Y 为正面。
约束与禁忌：占地 ≤ 14.5×6.5、几何 z ≥ 0；trim 槽不得放非发光件；不写文字；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import buildings_civic2 as c2
import buildings_hd_yard_parts as yp
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_yard_parts import I4, at, member
from frontier_kit import UP

X0, X1, Y0, Y1 = -4.3, 2.5, -1.1, 2.7
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
W, D = X1 - X0, Y1 - Y0
EAVE, PITCH, OVER, T = 5.0, 30.0, 0.35, 0.45
RIDGE = EAVE + D / 2 * math.tan(math.radians(PITCH))
STACK = (-5.7, 2.0)
MAINS, MZ, MR = (-0.35, 0.25), 0.62, 0.16
HOP, HOP_TOP = (4.2, 1.6), 3.0
FOOT, HEAD = Vector((6.35, -2.6, 0.55)), Vector((4.45, 1.25, 3.9))


def heat_station():
    names = hd.materials(
        "heat-station",
        ("wall", "trim.architecture.stone-block", (0.6, 0.5, 0.44), 2.6),
        ("roof", "trim.metal.rust", (0.46, 0.43, 0.4), 2.0, 1.0),
        ("trim", "trim.metal.rust-plate", (0.62, 0.5, 0.42), 1.5, 1.0, {"role": "radiator"}))
    p = hd.new_piece("bld.heat-station.t1.lod0", names)
    rng = random.Random(2964)
    front = boiler_house(p, rng)
    for cx in (-3.0, 1.2):
        radiator_bank(p, cx, 1.9, 2.0, 0.55)
    boiler_front(p, front)
    chimney_stack(p)
    heat_mains(p)
    coal_line(p, rng)
    yard(p, rng)
    p.socket("socket.door", (CX, Y0 - 1.3, 0.0))
    return hd.finish_hd(p)


# ---------------------------------------------------------------------------
# 锅炉房
# ---------------------------------------------------------------------------

def boiler_house(p, rng):
    wall, roof = p.wall, p.roof
    outline = hd.outline_rect(W, D, (CX, CY))
    hd.band(p, outline, hd.plinth_profile(0.55, 0.14), wall)
    corners = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    win = dict(width=1.1, sill=2.6, spring=1.3, rise=0.28, voussoirs=5)
    arches = [
        [hd.Arch(CX - X0, 1.7, 0.0, 2.35, kind="open", rise=0.4, voussoirs=9),
         hd.Arch(-3.0 - X0, 1.2, 3.0, 1.0, rise=0.3, voussoirs=7), hd.Arch(1.2 - X0, 1.2, 3.0, 1.0, rise=0.3, voussoirs=7)],
        [],
        [hd.Arch(X1 - 0.6, **win), hd.Arch(X1 + 2.4, **win)],
        [hd.Arch(Y1, **win)],
    ]
    frames = [hd.arched_wall(p, corners[i], corners[(i + 1) % 4], 0.0, EAVE, T, arches[i], arch_steps=8, dress=wall,
                             frame_slot=roof) for i in range(4)]
    hd.band(p, outline, hd.cornice_profile(0.42, 0.3), wall, z=EAVE - 0.42)
    fx.quoins(p, (X0, Y0), (1, 0), (0, 1), 0.55, EAVE - 0.42, wall, course=0.74)
    fx.quoins(p, (X1, Y0), (-1, 0), (0, 1), 0.55, EAVE - 0.42, wall, course=0.74)
    with c2.slots_as(p, trim=roof):
        kit.gable_roof(p, W, D, EAVE, PITCH, overhang=OVER, thickness=0.12, origin=(CX, CY))
    for k, (m, length, slope) in enumerate(yp.gable_frames(W, D, EAVE, PITCH, OVER, 0.12, (CX, CY))):
        yp.slope_sheets(p, m, length - 0.1, slope - 0.05, roof, rng, sheet=1.05, pitch=0.21, runs=2 - k, lifted=(3,) if k == 0 else (6,))
    ft.tube(p, (X0 - OVER, CY, RIDGE + 0.2), (X1 + OVER, CY, RIDGE + 0.2), 0.11, roof, 8, soft=True)
    monitor(p)
    eave_z = EAVE - OVER * math.tan(math.radians(PITCH))
    for sign in (-1, 1):
        y = CY + sign * (D / 2 + OVER + 0.08)
        fx.gutter(p, (X0 - OVER, y, eave_z - 0.06), (X1 + OVER, y, eave_z - 0.06), roof)
    fx.downpipe(p, (X0 - 0.2, Y0 - OVER - 0.08, eave_z - 0.1), (X0, Y0 + 0.15), 0.0, (-1, 0), roof)
    fx.downpipe(p, (X1 + 0.2, Y0 - OVER - 0.08, eave_z - 0.1), (X1, Y0 + 0.15), 0.0, (1, 0), roof)
    fx.downpipe(p, (X1 + 0.2, Y1 + OVER + 0.08, eave_z - 0.1), (X1, Y1 - 0.25), 0.0, (1, 0), roof)
    # 屋面安全阀排汽管（穿后坡，带泛水环与安全阀体）。
    vx, vy = 1.5, 2.0
    vz = EAVE + (Y1 - vy) * math.tan(math.radians(PITCH))
    fx.pipe(p, [(vx, vy, vz - 0.2), (vx, vy, 7.3)], 0.09, roof)
    ft.lathe(p, [(0.0, vz + 0.05), (0.26, vz + 0.05), (0.12, vz + 0.3), (0.0, vz + 0.3)], roof, 10, center=(vx, vy, 0), soft=False)
    ft.lathe(p, [(0.0, 6.3), (0.15, 6.3), (0.17, 6.45), (0.1, 6.6), (0.0, 6.6)], roof, 10, center=(vx, vy, 0), soft=True)
    p.socket("socket.steam.0", (vx, vy, 7.35))
    # 正门：两扇外开钢板门、扇形亮子铁栅、门上无字铭牌（散热片图形）与两盏壁灯。
    fm = frames[0]
    for side in (-1, 1):
        hx = CX + side * 0.85
        hd.oblock(p, I4, (hx - side * 0.03, Y0 - 0.43, 1.18), (0.05, 0.84, 2.3), roof)
        for z in (0.45, 1.2, 1.95):
            hd.oblock(p, I4, (hx - side * 0.06, Y0 - 0.43, z), (0.03, 0.8, 0.08), roof, facet=True)
        member(p, (hx - side * 0.06, Y0 - 0.06, 0.5), (hx - side * 0.06, Y0 - 0.8, 1.9), 0.07, 0.03, roof, up=(1, 0, 0))
        hd.oblock(p, I4, (hx, Y0 + 0.02, 0.5), (0.08, 0.08, 0.16), roof, facet=True)
        hd.oblock(p, I4, (hx, Y0 + 0.02, 1.9), (0.08, 0.08, 0.16), roof, facet=True)
    hd.oblock(p, I4, (CX, Y0 + 0.1, 2.35), (1.7, 0.08, 0.07), roof, facet=True)
    for k in (1, 2, 3):
        a = math.pi * k / 4
        ft.tube(p, (CX, Y0 + 0.1, 2.35), (CX + 0.8 * math.cos(a), Y0 + 0.1, 2.35 + 0.37 * math.sin(a)), 0.02, roof, 4, soft=False)
    fx.sign_blank(p, fm, CX - X0, 3.6, 1.2, 0.5, roof, roof)
    # 铭牌图形：圆心 + 六道放射短条（“热源”图示，非文字）。
    sun = fm @ Vector((CX - X0, 0.15, 3.6))
    ft.lathe(p, [(0.0, 0.0), (0.08, 0.0), (0.08, 0.03), (0.0, 0.03)], wall, 8, matrix=dk.axis(sun, (0, -1, 0)), soft=False)
    for k in range(6):
        a = k * math.pi / 3
        hd.oblock(p, fm @ yp.at(CX - X0, 0.15, 3.6) @ ft.place((0, 0, 0), 0, a), (0.16, 0.0, 0.0), (0.09, 0.03, 0.035), wall, facet=True)
    for side in (-1, 1):
        fx.wall_lamp(p, fm, CX - X0 + side * 0.98, 3.3, roof)
    fx.wall_lamp(p, frames[1], 2.1, 3.1, roof)
    return fm


def monitor(p):
    """屋脊百叶气楼：钢框 + 两侧百叶 + 端板 + 小双坡立边顶。"""
    roof = p.roof
    x0, x1, half = -3.0, 1.0, 0.55
    zb, zt = RIDGE - 0.1, RIDGE + 0.8
    mx = (x0 + x1) / 2
    hd.oblock(p, I4, (mx, CY, zb + 0.12), (x1 - x0 + 0.12, half * 2 + 0.12, 0.34), roof)
    for x in (x0, x1):
        hd.oblock(p, I4, (x, CY, (zb + zt) / 2 + 0.1), (0.06, half * 2, zt - zb - 0.2), roof)
    for s in (-1, 1):
        y = CY + s * half
        m = hd.wall_frame((x0, y) if s < 0 else (x1, y), (x1, y) if s < 0 else (x0, y), zb + 0.28)
        fx.louver(p, m, (x1 - x0) / 2, 0.27, x1 - x0 - 0.06, 0.5, roof)
    rise = 0.32
    ang = math.atan2(rise, half + 0.25)
    for s in (-1, 1):
        m = fx.slope_frame((mx, CY + s * (half + 0.25), zt), (1, 0, 0), (0, -s * math.cos(ang), math.sin(ang)))
        length = (half + 0.25) / math.cos(ang)
        hd.oblock(p, m, (0, length / 2, 0.03), (x1 - x0 + 0.4, length, 0.06), roof)
        fx.seams(p, m @ ft.place((0, 0, 0.06)), x1 - x0 + 0.3, length - 0.05, roof, spacing=0.45)
    ft.tube(p, (x0 - 0.2, CY, zt + rise + 0.06), (x1 + 0.2, CY, zt + rise + 0.06), 0.06, roof, 6)


def radiator_bank(p, cx: float, width: float, height: float, depth: float):
    """护栅散热片组：混凝土底座 + 竖向散热片（发光槽）+ 上下集管与入墙支管 + 角钢框 + 前护栅与顶格栅。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    yb = Y0 - 0.08 - depth / 2
    z0, z1 = 0.32, 0.32 + height
    hd.oblock(p, I4, (cx, Y0 - (depth + 0.4) / 2, 0.16), (width + 0.4, depth + 0.4, 0.32), wall)
    hd.oblock(p, I4, (cx, Y0 - 0.1, (z0 + z1) / 2), (width - 0.06, 0.04, height - 0.12), trim, facet=True)
    n = int(width / 0.095)
    for k in range(n):
        x = cx - width / 2 + 0.06 + (width - 0.12) * (k + 0.5) / n
        hd.oblock(p, I4, (x, yb, (z0 + z1) / 2), (0.022, depth - 0.12, height - 0.2), trim, facet=True)
    for z in (z0 + 0.1, z1 - 0.1):
        ft.tube(p, (cx - width / 2 - 0.02, yb, z), (cx + width / 2 + 0.02, yb, z), 0.065, roof, 8, soft=True)
    side = 1 if cx < CX else -1
    xs = cx + side * (width / 2 + 0.16)
    fx.pipe(p, [(cx + side * width / 2, yb, z1 - 0.1), (xs, yb, z1 - 0.1), (xs, Y0 + 0.02, z1 - 0.1)], 0.055, roof, flanges=False)
    fx.pipe(p, [(cx + side * width / 2, yb, z0 + 0.1), (xs, yb, z0 + 0.1), (xs, Y0 + 0.02, z0 + 0.1)], 0.055, roof, flanges=False)
    yf = Y0 - 0.12 - depth
    for sx in (-1, 1):
        for y in (Y0 - 0.04, yf):
            member(p, (cx + sx * (width / 2 + 0.05), y, z0 - 0.02), (cx + sx * (width / 2 + 0.05), y, z1 + 0.08), 0.06, 0.06, roof)
        hd.oblock(p, I4, (cx + sx * (width / 2 + 0.05), (Y0 + yf) / 2 - 0.02, (z0 + z1) / 2), (0.02, depth + 0.06, height), roof,
                  facet=True)
    for y in (Y0 - 0.04, yf):
        hd.oblock(p, I4, (cx, y, z1 + 0.06), (width + 0.16, 0.06, 0.06), roof, facet=True)
    bars = int(width / 0.13)
    for k in range(bars + 1):
        x = cx - width / 2 + width * k / bars
        ft.tube(p, (x, yf - 0.03, z0), (x, yf - 0.03, z1 + 0.04), 0.013, roof, 4, soft=False)
    for z in (z0 + 0.05, (z0 + z1) / 2, z1 - 0.02):
        hd.oblock(p, I4, (cx, yf - 0.06, z), (width + 0.1, 0.02, 0.05), roof, facet=True)
    for k in range(int(width / 0.16) + 1):
        x = cx - width / 2 + 0.03 + (width - 0.06) * k / int(width / 0.16)
        hd.oblock(p, I4, (x, (Y0 + yf) / 2 - 0.02, z1 + 0.08), (0.03, depth + 0.1, 0.02), roof, facet=True)
    yp.gauge(p, (cx - side * (width / 2 - 0.15), yb, z1 + 0.09), (0, -1, 0), roof, stem=0.2, r=0.07)


def boiler_front(p, fm):
    """门洞里可见的锅炉前脸：钢板炉面 + 发光炉门与两只窥孔 + 灰坑门 + 水位计与压力表。"""
    roof, trim = p.roof, p.trim
    yb = Y0 + 0.85
    hd.oblock(p, I4, (CX, yb + 0.15, 1.6), (2.6, 0.3, 3.2), roof)
    hd.oblock(p, I4, (CX, yb - 0.03, 0.98), (0.95, 0.06, 0.72), roof)
    hd.oblock(p, I4, (CX, yb - 0.07, 0.98), (0.72, 0.06, 0.52), trim)
    hd.oblock(p, I4, (CX + 0.3, yb - 0.12, 0.98), (0.05, 0.06, 0.2), roof, facet=True)
    for sx in (-0.36, 0.36):
        ft.lathe(p, [(0.0, 0.0), (0.1, 0.0), (0.1, 0.05), (0.0, 0.05)], roof, 10, matrix=dk.axis((CX + sx, yb - 0.05, 1.72), (0, -1, 0)),
                 soft=False)
        ft.lathe(p, [(0.0, 0.0), (0.06, 0.0), (0.06, 0.07), (0.0, 0.07)], trim, 8, matrix=dk.axis((CX + sx, yb - 0.05, 1.72), (0, -1, 0)),
                 soft=False)
    hd.oblock(p, I4, (CX, yb - 0.03, 0.32), (0.8, 0.06, 0.34), roof)
    ft.tube(p, (CX + 0.72, yb - 0.08, 1.8), (CX + 0.72, yb - 0.08, 2.45), 0.03, roof, 6, soft=False)
    yp.gauge(p, (CX - 0.7, yb - 0.02, 2.25), (0, -1, 0), roof, stem=0.15, r=0.1)
    ft.tube(p, (CX - 1.3, yb - 0.1, 2.75), (CX + 1.3, yb - 0.1, 2.75), 0.07, roof, 8)
    p.soot_points.append((CX, Y0 - 0.1, 2.6))


# ---------------------------------------------------------------------------
# 烟囱、热力管、上煤线
# ---------------------------------------------------------------------------

def chimney_stack(p):
    wall, roof = p.wall, p.roof
    sx, sy = STACK
    hd.oblock(p, at(sx, sy), (0, 0, 0.65), (1.9, 1.9, 1.3), wall)
    hd.band(p, hd.outline_rect(1.9, 1.9, (sx, sy)), hd.string_profile(0.22, 0.1), wall, z=1.1)
    top = fx.stack(p, sx, sy, 1.3, 16.4, 0.78, 0.5, wall, roof, bands=4, segments=14, ladder_side=math.radians(-125))
    hd.oblock(p, I4, (sx, sy - 0.97, 0.6), (0.6, 0.06, 0.5), roof)
    hd.oblock(p, I4, (sx + 0.2, sy - 1.01, 0.6), (0.06, 0.04, 0.12), roof, facet=True)
    fx.pipe(p, [(X0 + 0.05, sy, 3.4), (sx + 0.6, sy, 3.4)], 0.32, roof)
    ft.tube(p, (sx + 0.53, sy, top - 0.3), (sx + 0.53, sy, top + 1.0), 0.012, roof, 4, soft=False)
    p.socket("socket.smoke.0", (sx, sy, top))


def heat_mains(p):
    """供回水两根保温管：自东西山墙出，贴地走向相邻地块；西段 Ω 形伸缩弯；入地处混凝土护口；闸阀与压力表。"""
    wall, roof = p.wall, p.roof
    for y in MAINS:
        yp.insulated(p, [(X0 - 0.01, y, MZ), (-5.15, y, MZ), (-5.15, y, 2.35), (-6.35, y, 2.35), (-6.35, y, MZ), (-6.95, y, MZ),
                         (-6.95, y, 0.0)], MR, roof)
        yp.insulated(p, [(X1 + 0.01, y, MZ), (6.95, y, MZ), (6.95, y, 0.0)], MR, roof)
        if y == MAINS[0]:
            fx.valve(p, (X0 - 0.32, y, MZ), (0, 0, 1), MR, roof)
            fx.valve(p, (X1 + 0.55, y, MZ), (0, 0, 1), MR, roof)
    ys = (MAINS[0] - 0.32, MAINS[1] + 0.32)
    for x in (-5.0, -6.62, 3.7, 5.0):
        yp.sleeper(p, x, ys[0], ys[1], MZ - MR, wall, roof, MAINS)
    for x in (-6.88, 6.88):
        hd.oblock(p, I4, (x, sum(MAINS) / 2, 0.11), (0.62, 1.25, 0.22), wall)
    yp.gauge(p, (-6.72, MAINS[0], MZ + MR), (0, -1, 0), roof, stem=0.32)
    yp.gauge(p, (3.45, MAINS[0], MZ + MR), (0, -1, 0), roof, stem=0.32)


def coal_line(p, rng):
    """钢煤斗（四腿、加劲肋、检修梯）+ 斜溜槽入炉 + 斜皮带输送机（槽钢纵梁、刮板、托辊、机头电机、受料斗、中间支架）。"""
    wall, roof = p.wall, p.roof
    hx, hy = HOP
    top = HOP_TOP
    hd.oblock(p, at(hx, hy), (0, 0, top - 0.45), (1.8, 1.8, 0.9), roof)
    dk.frustum(p, (hx, hy), (0.42, 0.42), (1.8, 1.8), 1.3, 2.1, roof)
    hd.band(p, hd.outline_rect(1.8, 1.8, (hx, hy)), [(-0.02, 0.0), (0.05, 0.0), (0.05, 0.09), (-0.02, 0.09)], roof, z=top - 0.09)
    for k in (-0.45, 0.0, 0.45):
        for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c = (hx + nx * 0.92 + ny * k, hy + ny * 0.92 + nx * k, top - 0.45)
            hd.oblock(p, I4, c, (0.05 if nx else 0.04, 0.05 if ny else 0.04, 0.86), roof, facet=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = (hx + sx * 0.95, hy + sy * 0.95)
            member(p, (*q, 0.0), (*q, top), 0.11, 0.11, roof)
            hd.oblock(p, I4, (*q, 0.1), (0.36, 0.36, 0.2), wall, facet=True)
    for a, b in (((1, -1), (1, 1)), ((-1, 1), (1, 1))):
        pa = Vector((hx + a[0] * 0.95, hy + a[1] * 0.95, 0.3))
        pb = Vector((hx + b[0] * 0.95, hy + b[1] * 0.95, 1.9))
        member(p, pa, pb, 0.05, 0.05, roof)
        member(p, Vector((pa.x, pa.y, 1.9)), Vector((pb.x, pb.y, 0.3)), 0.05, 0.05, roof)
    hd.oblock(p, I4, (hx, hy, 1.2), (0.52, 0.52, 0.2), roof)
    member(p, (hx - 0.1, hy, 1.12), (X1 + 0.02, hy, 0.82), 0.44, 0.3, roof, facet=False)
    member(p, (hx + 0.26, hy - 0.26, 1.25), (hx + 0.7, hy - 0.5, 1.6), 0.03, 0.03, roof)
    dk.ladder(p, (hx + 1.08, hy + 0.45, 0.0), (hx + 1.08, hy + 0.45, top + 0.9), (0, 1, 0), roof, 0.42, 0.3, 0.018)
    hd.oblock(p, I4, (hx, HEAD.y, top + 0.06), (1.9, 0.12, 0.12), roof, facet=True)
    conveyor(p)


def conveyor(p):
    wall, roof = p.wall, p.roof
    d = HEAD - FOOT
    length = d.length
    u = d.normalized()
    side = Vector((u.y, -u.x, 0.0)).normalized()
    nrm = side.cross(u)
    m = yp.cols(FOOT, side, u, nrm)
    for s in (-1, 1):
        hd.oblock(p, m, (s * 0.34, length / 2, 0.0), (0.06, length + 0.3, 0.26), roof)
        hd.oblock(p, m, (s * 0.31, length / 2, 0.1), (0.06, length + 0.3, 0.04), roof, facet=True)
    hd.oblock(p, m, (0, length / 2, 0.1), (0.58, length, 0.025), roof, facet=True)
    for k in range(int(length / 0.42)):
        hd.oblock(p, m, (0, 0.25 + k * 0.42, 0.135), (0.54, 0.035, 0.05), roof, facet=True)
    for k in range(1, int(length / 0.9)):
        ft.tube(p, m @ Vector((-0.31, k * 0.9, -0.02)), m @ Vector((0.31, k * 0.9, -0.02)), 0.04, roof, 6, soft=False)
    for y in (0.0, length):
        ft.tube(p, m @ Vector((-0.4, y, 0.02)), m @ Vector((0.4, y, 0.02)), 0.15, roof, 10)
    hd.oblock(p, m, (0.66, length - 0.2, 0.05), (0.42, 0.55, 0.38), roof)
    ft.lathe(p, [(0.0, 0.0), (0.18, 0.0), (0.18, 0.05), (0.0, 0.05)], roof, 12, matrix=dk.axis(m @ Vector((0.43, length - 0.2, 0.05)), side),
             soft=False)
    hd.oblock(p, m, (0.47, length - 0.1, 0.06), (0.06, 0.4, 0.3), roof, facet=True)
    head = m @ Vector((0.66, length - 0.2, 0.3))
    c2.cable(p, c2.catenary((X1 + 0.12, 0.9, 4.35), head, 0.25, 6), 0.018, roof)
    ft.lathe(p, [(0.0, 0.0), (0.05, 0.0), (0.06, 0.08), (0.04, 0.12), (0.0, 0.12)], roof, 6, center=(X1 + 0.1, 0.9, 4.3), soft=True)
    hd.oblock(p, I4, (X1 + 0.06, 0.9, 4.3), (0.12, 0.05, 0.05), roof, facet=True)
    for s in (-1, 1):
        a = m @ Vector((s * 0.34, length - 0.35, -0.12))
        member(p, a, Vector((a.x, a.y, HOP_TOP + 0.12)), 0.07, 0.07, roof)
    yaw = math.atan2(u.y, u.x) - math.pi / 2
    boot = at(FOOT.x, FOOT.y, 0.0, yaw)
    hd.oblock(p, boot, (0, 0.05, 0.3), (0.9, 0.8, 0.6), roof)
    dk.hexa(p, [boot @ Vector((x * k, y * k - 0.1, z)) for z, k in ((0.6, 0.6), (0.95, 1.0)) for y in (-0.3, 0.3) for x in (-0.45, 0.45)],
            roof)
    q = FOOT + d * 0.4
    for s in (-1, 1):
        top = q + side * s * 0.34 - nrm * 0.12
        member(p, Vector((top.x + side.x * s * 0.25, top.y + side.y * s * 0.25, 0.18)), top, 0.08, 0.08, roof)
        hd.oblock(p, I4, (top.x + side.x * s * 0.25, top.y + side.y * s * 0.25, 0.09), (0.3, 0.3, 0.18), wall)
    member(p, q - side * 0.45 - nrm * 0.12 + Vector((0, 0, -1.2)), q + side * 0.45 - nrm * 0.12, 0.05, 0.05, roof)


# ---------------------------------------------------------------------------
# 前院
# ---------------------------------------------------------------------------

def yard(p, rng):
    wall, roof = p.wall, p.roof
    # 补水罐：卧式、混凝土鞍座、抱箍、人孔、通气弯管与入墙补水管。
    tx, ty, tz, tl, tr = -6.95, -2.3, 1.15, 2.2, 0.6
    ft.lathe(p, [(0.0, 0.0), (0.42, 0.03), (tr - 0.02, 0.14), (tr, 0.26), (tr, tl - 0.26), (tr - 0.02, tl - 0.14), (0.42, tl - 0.03),
                 (0.0, tl)], roof, 16, matrix=dk.axis((tx, ty, tz), (1, 0, 0)), soft=True)
    for x in (tx + 0.5, tx + tl - 0.5):
        hd.oblock(p, I4, (x, ty, 0.36), (0.32, 1.05, 0.72), wall)
        dk.ring(p, (x, ty, tz), (1, 0, 0), tr + 0.015, 0.02, roof, 16, 4)
    ft.lathe(p, [(0.0, tz + tr - 0.05), (0.22, tz + tr - 0.05), (0.22, tz + tr + 0.12), (0.25, tz + tr + 0.15), (0.0, tz + tr + 0.15)],
             roof, 10, center=(tx + 1.1, ty, 0), soft=False)
    ft.sweep(p, ft.curve([(tx + 0.4, ty, tz + tr - 0.05), (tx + 0.4, ty, tz + tr + 0.45), (tx + 0.5, ty - 0.05, tz + tr + 0.6),
                          (tx + 0.65, ty - 0.1, tz + tr + 0.5)], 3), 0.045, roof, 6, soft=True)
    fx.pipe(p, [(-5.0, ty, tz + tr - 0.05), (-5.0, ty, 2.05), (-5.0, -0.62, 2.05), (X0 + 0.02, -0.62, 2.05)], 0.05, roof)
    ft.tube(p, (tx - 0.02, ty - 0.35, tz - 0.4), (tx - 0.02, ty - 0.35, tz + 0.4), 0.025, roof, 6, soft=False)
    # 煤仓矮墙、煤堆、铁锹；灰桶；独轮车；门边靠墙的火钩与铲。
    hd.oblock(p, I4, (6.05, -1.62, 0.32), (2.2, 0.3, 0.64), wall)
    hd.oblock(p, I4, (7.0, -2.42, 0.32), (0.3, 1.3, 0.64), wall)
    yp.coal_heap(p, (5.5, -2.3), 0.95, 0.55, 0.6, roof, rng, lumps=5)
    yp.coal_heap(p, (6.45, -2.15), 0.42, 0.4, 0.42, roof, rng, lumps=2)
    yp.shovel(p, (5.25, -2.25, 0.35), (4.95, -2.0, 1.45), roof)
    yp.bin_box(p, 2.05, -2.7, 0.12, roof)
    yp.wheelbarrow(p, -2.35, -2.55, math.radians(150), roof, roof)
    p.soot_points.append((5.0, 1.6, 3.4))
