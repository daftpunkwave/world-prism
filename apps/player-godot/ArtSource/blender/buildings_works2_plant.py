"""外环预制件厂：钢构锈蚀瓦楞厂房 + 龙门吊 + 成摞预制件 + 侧面骨料皮带机 + 蒸汽养护池。

核心职责：厂房=外露工字钢柱与檐梁、0.9 米混凝土勒脚上的竖向瓦楞墙（补丁板、高侧窗带）、双坡瓦楞顶与屋脊气楼、正面推拉大门
          （一扇推开、一扇半掩）与出料平车轨道；东侧堆场=两条吊车轨 + 琥珀色龙门吊（A 字腿、双箱梁、小车、吊钩与扁担吊着一块墙板、
          司机室与爬梯）+ 平放墙板垛、A 字架立放墙板、混凝土管垛、蒸汽养护池（盖板、蒸汽管与阀）；西侧=骨料斗 + 倾斜桁架皮带机
          （托辊、皮带上的骨料、A 字支架）伸进厂房山墙高处的落料罩。
交互契约：prefab_plant() 返回 (对象, extra)；对象名 bld.prefab-plant.t1.lod0；材质 wall/roof/trim/paint 四槽；
          socket.steam.cure 为养护池蒸汽挂点，socket.dust.hopper 为骨料斗粉尘挂点。
约束与禁忌：占地 14.5 × 14.5 米内；龙门吊不做动画；不写可读文字；锈与雪由着色器参数驱动。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_works2_kit as bk
import dressing_kit as dk
import frontier_kit as ft
from buildings_works2_kit import clad_wall, done, ibeam, lamp, materials, pane, piece, railing, roof_sheets
from frontier_kit import UP, Piece

X0, X1, Y0, Y1 = -5.4, 1.8, -5.9, 6.9  # 厂房墙线
EAVE, RISE = 7.6, 1.6
XC = (X0 + X1) / 2
BAYS = [Y0 + i * (Y1 - Y0) / 4 for i in range(5)]


def _hall_top(q) -> float:
    return EAVE + RISE * max(0.0, 1 - abs(q.x - XC) / ((X1 - X0) / 2))


def _hall(p: Piece, tin: str, conc: str, steel: str, paint: str, rng: random.Random) -> None:
    bay = (Y1 - Y0) / 4
    windows = [(i * bay + 0.35, (i + 1) * bay - 0.35, 5.5, 6.6) for i in range(4)]
    walls = {
        "south": ((X0, Y0), (X1, Y0), [(1.6, 5.6, 0.0, 5.2)]),
        "east": ((X1, Y0), (X1, Y1), windows[1:] + [(1.0, 2.1, 0.0, 2.2)]),
        "north": ((X1, Y1), (X0, Y1), [(5.0, 6.0, 0.0, 2.2), (2.2, 4.6, 4.0, 5.2)]),
        "west": ((X0, Y1), (X0, Y0), windows[1:] + [(2.0, 2.9, 6.0, 7.0)]),
    }
    for side, (a, b, holes) in walls.items():
        a3, b3 = Vector((*a, 0.0)), Vector((*b, 0.0))
        clad_wall(p, a3, b3, 0.9, _hall_top, holes, tin, rng, 1.05)
        m = dk.basis(a3, b3 - a3)
        length = (b3 - a3).length
        cuts = sorted(h for h in holes if h[2] < 0.5)
        x = -0.15
        for c0, c1, _, _ in cuts + [(length + 0.15, None, 0, 0)]:
            if c0 > x:
                dk.slab(p, m, x, c0, -0.1, 0.92, 0.92, 0.3, conc, y0=0.08)
            x = c1 if c1 is not None else x
        for c0, c1, z0, z1 in holes:
            for c in (c0, c1):
                dk.slab(p, m, c - 0.06, c + 0.06, max(z0, 0.9), z1, z1, 0.14, steel, y0=0.1)
            dk.slab(p, m, c0 - 0.06, c1 + 0.06, z1, z1 + 0.12, z1 + 0.12, 0.14, steel, y0=0.1)
            if z0 > 0.5:
                dk.slab(p, m, c0 - 0.1, c1 + 0.1, z0 - 0.08, z0, z0, 0.22, steel, y0=0.14)
                pane(p, m @ Matrix.Translation(((c0 + c1) / 2, -0.04, (z0 + z1) / 2)), (c1 - c0, 0.02, z1 - z0), steel)
                for k in range(1, max(2, round((c1 - c0) / 0.8))):
                    c = c0 + (c1 - c0) * k / max(2, round((c1 - c0) / 0.8))
                    dk.slab(p, m, c - 0.025, c + 0.025, z0, z1, z1, 0.06, steel, y0=0.0)
            elif side != "south":
                dk.slab(p, m, c0, c1, 0.02, z1, z1, 0.05, paint, y0=-0.1)
        # 补丁：横铺的旧瓦楞板（不同来源的铁皮），钉在竖板外侧。
        for t, z, w in ((rng.uniform(1.0, length - 2.5), rng.uniform(1.4, 3.2), rng.uniform(1.2, 2.0)),):
            sheet_m = dk.frame3(a3.lerp(b3, t / length) + UP * z + (b3 - a3).normalized().cross(UP) * 0.06, UP, -(b3 - a3).normalized())
            dk.sheet(p, sheet_m, 0.9, w, tin, 0.24, 0.03, 0.008, "trapezoid")
    # 外露钢柱、檐梁、山墙抗风柱与柱脚墩。
    for y in BAYS:
        for x, sx in ((X0 - 0.14, -1), (X1 + 0.14, 1)):
            ibeam(p, (x, y, 0.3), (x, y, EAVE + 0.05), steel, 0.28, 0.2, hint=(sx, 0, 0))
            dk.frustum(p, (x, y), (0.6, 0.6), (0.44, 0.44), -0.1, 0.32, conc)
            if y not in (Y0, Y1):
                ft.tube(p, (x, y - 0.6, EAVE - 0.9), (x, y, EAVE - 0.1), 0.04, steel, 6)
                ft.tube(p, (x, y + 0.6, EAVE - 0.9), (x, y, EAVE - 0.1), 0.04, steel, 6)
    for x, sx in ((X0 - 0.14, -1), (X1 + 0.14, 1)):
        ibeam(p, (x, Y0 - 0.1, EAVE + 0.12), (x, Y1 + 0.1, EAVE + 0.12), steel, 0.3, 0.16, hint=UP)
    for y, sy in ((Y0 - 0.14, -1), (Y1 + 0.14, 1)):
        for x in (XC - 1.9, XC + 1.9):
            if y > 0 or abs(x - XC) > 2.1:
                ibeam(p, (x, y, 0.3), (x, y, _hall_top(Vector((x, 0, 0))) - 0.05), steel, 0.24, 0.16, hint=(0, sy, 0))
    # 双坡屋面、屋脊盖板、封檐板、檐沟与落水管。
    over = 0.4
    drop = over * RISE / ((X1 - X0) / 2)
    for x_eave in (X0 - over, X1 + over):
        roof_sheets(p, (XC, Y0 - 0.28, EAVE + RISE + 0.12), (XC, Y1 + 0.26, EAVE + RISE + 0.12), (x_eave, 0.5, EAVE - drop + 0.12), tin, rng, 1.05)
        ft.tube(p, (x_eave, Y0 - 0.28, EAVE - drop - 0.02), (x_eave, Y1 + 0.26, EAVE - drop - 0.02), 0.09, steel, 8)
    for x_eave, y in ((X0 - over, Y1 - 0.4), (X1 + over, Y0 + 0.4), (X1 + over, Y1 - 0.4)):
        wall_x = X0 - 0.3 if x_eave < XC else X1 + 0.3
        ft.sweep(p, [Vector((x_eave, y, EAVE - drop - 0.05)), Vector((x_eave, y, EAVE - 1.0)), Vector((wall_x, y, EAVE - 1.35)),
                     Vector((wall_x, y, 0.25))], 0.06, steel, 6)
    for sy in (-1, 1):
        dk.plank(p, (XC + sy * 0.16, (Y0 + Y1) / 2, EAVE + RISE + 0.2), (0.36, Y1 - Y0 + 0.54, 0.02), tin, roll=0.0, pitch=sy * 0.42)
    slope = math.atan2(RISE, (X1 - X0) / 2)
    for y in (Y0 - 0.29, Y1 + 0.27):
        for sx in (-1, 1):
            half = (X1 - X0) / 2 + over
            c = Vector((XC + sx * half / 2, y, EAVE + RISE - half / 2 * math.tan(slope) + 0.16))
            dk.block(p, dk.frame3(c, (sx, 0, -math.tan(slope)), (0, 1, 0)), (half / math.cos(slope), 0.05, 0.3), paint)
    # 屋脊气楼：百叶侧板 + 小双坡顶。
    for sx in (-1, 1):
        for k in range(4):
            dk.plank(p, (XC + sx * 0.8, -0.3, EAVE + RISE + 0.18 + k * 0.2), (0.04, 9.6, 0.1), steel, pitch=sx * 0.5)
        for y in (-4.9, -0.3, 4.3):
            dk.plank(p, (XC + sx * 0.8, y, EAVE + RISE + 0.45), (0.08, 0.08, 0.9), steel)
        dk.plank(p, (XC + sx * 0.5, -0.3, EAVE + RISE + 1.0), (0.75, 10.0, 0.06), tin, pitch=sx * 0.35)
    dk.plank(p, (XC, -0.3, EAVE + RISE + 1.14), (0.2, 10.0, 0.06), tin)
    # 正面推拉门：门轨梁、一扇推开、一扇半掩；门内地坪与出料平车轨道。
    ibeam(p, (X0 - 0.6, Y0 - 0.35, 5.35), (X1 + 0.3, Y0 - 0.35, 5.35), steel, 0.2, 0.12, hint=UP)
    for x0, x1 in ((X0 - 0.55, X0 + 1.55), (XC + 1.05, XC + 3.1)):
        bk.sheets(p, (x0, Y0 - 0.3, 0.08), (1, 0, 0), UP, x1 - x0, lambda t: [(0.0, 5.15)], paint, rng, 0.7, 0.24, 0.03, lift=-0.04)
        for z in (0.4, 2.6, 5.0):
            dk.plank(p, ((x0 + x1) / 2, Y0 - 0.36, z), (x1 - x0, 0.06, 0.12), steel)
        ft.tube(p, (x0 + 0.2, Y0 - 0.38, 5.2), (x1 - 0.2, Y0 - 0.38, 5.2), 0.03, steel, 6)
        dk.plank(p, (x0 + 0.15, Y0 - 0.38, 2.6), (0.08, 0.06, 4.6), steel)
    dk.plank(p, (XC, (Y0 + Y1) / 2, 0.03), (X1 - X0 - 0.3, Y1 - Y0 - 0.3, 0.06), conc)
    rails = bk.track(p, [(XC, Y0 + 3.0, 0.0), (XC, -7.05, 0.0)], steel, conc, 1.0, 0.7, rng, 1.5)
    car = Vector((XC, -5.1, 0.0))
    dk.plank(p, car + Vector((0, 0, 0.62)), (1.9, 2.8, 0.14), steel)
    for sx in (-1, 1):
        dk.plank(p, car + Vector((sx * 0.5, 0, 0.45)), (0.16, 2.6, 0.22), steel)
        for sy in (-1, 1):
            ft.lathe(p, [(0.0, -0.05), (0.26, -0.05), (0.26, 0.03), (0.22, 0.05), (0.0, 0.05)], steel, 12,
                     matrix=dk.axis(car + Vector((sx * 0.5, sy * 0.85, 0.44)), (sx, 0, 0)), soft=False)
    dk.plank(p, car + Vector((0, 0, 0.82)), (1.6, 2.5, 0.24), conc, 0.03)
    dk.plank(p, car + Vector((0.1, -0.2, 1.06)), (1.3, 1.2, 0.24), conc, -0.05)


def _crane(p: Piece, paint: str, steel: str, conc: str, rng: random.Random) -> None:
    g = 0.3
    for rx in (2.75, 6.75):
        dk.plank(p, (rx, -0.15, 0.12), (0.5, 13.7, 0.26), conc)
        ibeam(p, (rx, -6.95, 0.31), (rx, 6.65, 0.31), steel, 0.12, 0.1, hint=UP)
        for y in (-6.85, 6.55):
            dk.plank(p, (rx, y, 0.55), (0.3, 0.2, 0.45), paint)
        dk.plank(p, (rx, g, 1.0), (0.42, 3.3, 0.5), paint)
        for sy in (-1, 1):
            ft.lathe(p, [(0.0, -0.09), (0.3, -0.09), (0.3, 0.05), (0.26, 0.09), (0.0, 0.09)], steel, 14,
                     matrix=dk.axis((rx, g + sy * 1.25, 0.67), (1, 0, 0)), soft=False)
            dk.bar(p, (rx, g + sy * 1.45, 1.2), (rx, g + sy * 0.42, 9.75), paint, 0.34, 0.28, (1, 0, 0))
        for z, w in ((4.0, 1.11), (6.9, 0.76)):
            dk.bar(p, (rx, g - w, z), (rx, g + w, z), paint, 0.2, 0.16, UP)
        bk.angle(p, (rx + 0.1, g - 1.11, 4.0), (rx + 0.1, g + 0.76, 6.9), paint, 0.1, (1, 0, 0))
    for sy in (-1, 1):
        y = g + sy * 0.45
        dk.plank(p, (4.72, y, 10.05), (4.76, 0.34, 0.7), paint)
        for k in range(7):
            dk.plank(p, (2.6 + k * 0.72, y + sy * 0.18, 10.05), (0.06, 0.03, 0.62), paint, facet=True)
        ibeam(p, (2.4, y, 10.47), (7.05, y, 10.47), steel, 0.1, 0.09, hint=UP)
    for x in (2.55, 6.9):
        dk.plank(p, (x, g, 10.05), (0.36, 1.25, 0.62), paint)
    dk.plank(p, (4.72, g - 0.9, 9.72), (4.7, 0.55, 0.05), steel)
    railing(p, [(2.45, g - 1.14, 9.75), (7.0, g - 1.14, 9.75)], paint, 1.0, 1.2)
    # 小车、卷筒、吊绳、吊钩、扁担与正在起吊的墙板。
    tx = 4.75
    dk.plank(p, (tx, g, 10.62), (1.3, 1.35, 0.22), paint)
    ft.lathe(p, [(0.0, -0.5), (0.3, -0.5), (0.3, 0.5), (0.0, 0.5)], steel, 14, matrix=dk.axis((tx - 0.15, g, 11.0), (0, 1, 0)), soft=False)
    for dy in (-0.52, 0.52):
        ft.lathe(p, [(0.0, -0.03), (0.38, -0.03), (0.38, 0.03), (0.0, 0.03)], paint, 16, matrix=dk.axis((tx - 0.15, g + dy, 11.0), (0, 1, 0)),
                 soft=False)
    dk.plank(p, (tx + 0.45, g + 0.2, 10.98), (0.42, 0.6, 0.5), paint)
    hook = Vector((tx - 0.15, g, 4.3))
    for dx, dy in ((-0.1, -0.12), (0.1, -0.12), (-0.1, 0.12), (0.1, 0.12)):
        ft.tube(p, (tx - 0.15 + dx, g + dy, 10.7), hook + Vector((dx * 0.6, dy * 0.6, 0.3)), 0.014, steel, 4)
    dk.plank(p, hook + Vector((0, 0, 0.25)), (0.5, 0.36, 0.5), paint)
    ft.sweep(p, ft.curve([hook, hook - UP * 0.3, hook + Vector((0.15, 0, -0.42)), hook + Vector((0.2, 0, -0.25))], 3), 0.045, steel, 6)
    beam_z = 3.55
    for sx in (-1, 1):
        ft.tube(p, hook + Vector((0.1, 0, -0.38)), Vector((hook.x + sx * 1.1, g, beam_z + 0.12)), 0.016, steel, 4)
        ft.tube(p, Vector((hook.x + sx * 1.1, g, beam_z - 0.1)), Vector((hook.x + sx * 1.0, g, 3.05)), 0.016, steel, 4)
    ibeam(p, (hook.x - 1.4, g, beam_z), (hook.x + 1.4, g, beam_z), paint, 0.22, 0.14, hint=UP)
    dk.plank(p, (hook.x, g, 2.05), (3.0, 0.2, 2.0), conc, 0.08)
    # 司机室（玻璃窗）与爬梯。
    cab = Vector((6.35, g - 1.05, 8.55))
    dk.plank(p, cab + Vector((0, 0, -0.75)), (1.2, 1.1, 0.12), paint)
    dk.plank(p, cab + Vector((0, 0, 0.78)), (1.3, 1.2, 0.1), paint)
    for sx in (-1, 1):
        dk.plank(p, cab + Vector((sx * 0.58, 0.52, 0)), (0.06, 0.06, 1.45), paint)
        dk.plank(p, cab + Vector((sx * 0.58, -0.52, 0)), (0.06, 0.06, 1.45), paint)
    dk.plank(p, cab + Vector((0, 0.53, -0.25)), (1.1, 0.05, 0.9), paint)
    pane(p, Matrix.Translation(cab + Vector((0, -0.54, 0.15))), (1.1, 0.02, 1.0), steel)
    pane(p, Matrix.Translation(cab + Vector((-0.59, 0, 0.15))), (0.02, 1.0, 1.0), steel)
    dk.plank(p, cab + Vector((0.59, 0, -0.3)), (0.04, 1.0, 0.8), paint)
    for dx in (-0.4, 0.4):
        ft.tube(p, cab + Vector((dx, 0.2, 0.83)), (cab.x + dx, g - 0.45, 9.72), 0.04, steel, 6)
    dk.ladder(p, (7.0, g - 1.6, 1.25), (7.0, g - 1.6, 9.75), (0, 1, 0), steel, 0.44, 0.3, 0.02)
    lamp(p, (2.4, g - 0.45, 9.55), steel, (0, 0, -1), 0.55)
    lamp(p, (6.95, g + 0.45, 9.55), steel, (0, 0, -1), 0.55)


def _stock(p: Piece, conc: str, steel: str, tin: str, paint: str, rng: random.Random) -> None:
    # 平放墙板垛（垫木上错位码放）。
    for x in (3.6, 4.75, 5.9):
        dk.plank(p, (x, -3.45, 0.07), (0.16, 1.7, 0.14), steel)
    for k in range(6):
        dk.plank(p, (4.75 + rng.uniform(-0.08, 0.08), -3.45 + rng.uniform(-0.05, 0.05), 0.24 + k * 0.205), (3.0, 1.45, 0.18), conc,
                 rng.uniform(-0.025, 0.025))
    # 混凝土管垛（两根托一根，楔块挡住）。
    for (y, z) in ((-6.3, 0.52), (-5.24, 0.52), (-5.77, 1.44)):
        ft.lathe(p, [(0.42, -0.75), (0.53, -0.75), (0.53, 0.75), (0.42, 0.75)], conc, 18, matrix=dk.axis((4.75, y, z), (1, 0, 0)), loop=True)
    for y in (-6.85, -4.7):
        dk.plank(p, (4.75, y, 0.12), (1.4, 0.16, 0.24), steel)
    # A 字架立放墙板。
    ry = 2.5
    for x in (3.25, 6.25):
        for sy in (-1, 1):
            dk.bar(p, (x, ry + sy * 0.9, 0.05), (x, ry, 2.4), steel, 0.12, 0.08, (1, 0, 0))
        dk.plank(p, (x, ry, 0.1), (0.14, 2.0, 0.14), steel)
    ibeam(p, (3.1, ry, 2.42), (6.4, ry, 2.42), steel, 0.14, 0.1, hint=UP)
    for x in (3.9, 5.6):
        for sy in (-1, 1):
            dk.bar(p, (x, ry + sy * 0.9, 0.05), (x, ry, 2.4), steel, 0.08, 0.05, (1, 0, 0))
        dk.plank(p, (x, ry, 0.1), (0.1, 2.0, 0.1), steel)
    for sy in (-1, 1):
        for k in range(3 if sy > 0 else 2):
            lean = 0.6 + k * 0.17
            c = Vector((4.75 + rng.uniform(-0.06, 0.06), ry + sy * lean, 1.1))
            dk.block(p, dk.frame3(c, (1, 0, 0), (0, -sy * 0.375, 1)), (2.6, 2.1, 0.15), conc)
    # 蒸汽养护池：混凝土池壁、池内墙板、瓦楞盖板（一块掀开斜靠）、蒸汽管与阀。
    px0, px1, py0, py1 = 3.25, 6.25, 4.15, 6.6
    for (a, b) in (((px0, py0), (px1, py0)), ((px1, py0), (px1, py1)), ((px1, py1), (px0, py1)), ((px0, py1), (px0, py0))):
        m = dk.basis((*a, 0.0), (b[0] - a[0], b[1] - a[1], 0.0))
        dk.slab(p, m, -0.05, math.hypot(b[0] - a[0], b[1] - a[1]) + 0.05, -0.1, 0.85, 0.85, 0.25, conc)
    dk.plank(p, ((px0 + px1) / 2, (py0 + py1) / 2, 0.05), (px1 - px0, py1 - py0, 0.1), conc)
    for k in range(3):
        dk.plank(p, ((px0 + px1) / 2, (py0 + py1) / 2, 0.2 + k * 0.2), (2.6, 1.9, 0.17), conc, 0.02 * k)
    for k, y in enumerate((py0 + 0.46, py0 + 1.26)):
        dk.sheet(p, dk.frame3(Vector((px0 - 0.05, y, 0.86 + 0.012 * k)), (0, -1, 0), (1, 0, 0)), 0.82, px1 - px0 + 0.1, tin, 0.24, 0.03, 0.008)
    dk.sheet(p, dk.frame3(Vector((px0 + 0.75, py1 - 0.16, 0.88)), (1, 0, 0), (0, 0.4, 0.92)), 0.8, 1.05, tin, 0.24, 0.03, 0.008)
    bk.flange_pipe(p, [(px0 - 0.2, py1 + 0.35, 0.5), (px1 + 0.2, py1 + 0.35, 0.5)], 0.08, steel)
    for x in (px0 + 0.6, px0 + 1.6, px0 + 2.6):
        ft.sweep(p, [Vector((x, py1 + 0.35, 0.5)), Vector((x, py1 + 0.35, 1.0)), Vector((x, py1 - 0.1, 1.05)), Vector((x, py1 - 0.3, 0.75))],
                 0.04, steel, 6)
        dk.handwheel(p, (x, py1 + 0.35, 0.82), UP, 0.1, paint)
    p.socket("socket.steam.cure", ((px0 + px1) / 2, (py0 + py1) / 2, 1.2))


def _conveyor(p: Piece, steel: str, conc: str, paint: str, rng: random.Random) -> None:
    a, b = Vector((-6.4, -4.9, 1.75)), Vector((-6.4, 3.9, 7.05))
    d = (b - a).normalized()
    side = Vector((1, 0, 0))
    n = Vector((0, -d.z, d.y))
    length = (b - a).length
    for sx in (-1, 1):
        top0, top1 = a + side * sx * 0.42, b + side * sx * 0.42
        dk.bar(p, top0, top1, steel, 0.2, 0.05, side)
        dk.bar(p, top0 - n * 0.6, top1 - n * 0.6, steel, 0.14, 0.05, side)
        steps = int(length / 0.9)
        for k in range(steps):
            q0, q1 = a.lerp(b, k / steps), a.lerp(b, (k + 1) / steps)
            lo, hi = (q0, q1) if k % 2 else (q1, q0)
            ft.tube(p, lo + side * sx * 0.42 - n * 0.58, hi + side * sx * 0.42 - n * 0.02, 0.025, steel, 5)
    for k in range(int(length / 0.7)):
        q = a.lerp(b, (k + 0.5) / int(length / 0.7)) + n * 0.12
        ft.tube(p, q - side * 0.4, q + side * 0.4, 0.055, steel, 8)
    dk.block(p, dk.frame3((a + b) / 2 + n * 0.19, side, d), (0.74, length, 0.025), paint)
    ft.sweep(p, [a.lerp(b, t) + n * 0.21 for t in (0.04, 0.5, 0.97)], (0.06, 0.26), conc, 6, normal_hint=n)
    for t in (0.28, 0.58, 0.86):
        q = a.lerp(b, t) - n * 0.6
        for sx in (-1, 1):
            ibeam(p, (q.x + sx * 0.62, q.y, 0.0), (q.x + sx * 0.42, q.y, q.z), steel, 0.14, 0.1, hint=(0, 1, 0))
            dk.frustum(p, (q.x + sx * 0.62, q.y), (0.34, 0.34), (0.26, 0.26), -0.1, 0.18, conc)
        dk.bar(p, (q.x - 0.6, q.y, q.z * 0.45), (q.x + 0.6, q.y, q.z * 0.45), steel, 0.12, 0.05, (0, 1, 0))
    dk.block(p, dk.frame3(b + n * 0.2 + d * 0.2, side, d), (1.0, 0.9, 0.9), paint)
    ft.lathe(p, [(0.0, -0.5), (0.3, -0.5), (0.3, 0.5), (0.0, 0.5)], steel, 12, matrix=dk.axis(b + n * 0.1, side), soft=False)
    dk.plank(p, (b.x, b.y + 0.25, b.z + 0.95), (0.6, 0.45, 0.4), paint)
    dk.block(p, dk.frame3(Vector((-5.78, b.y + 0.55, b.z - 0.35)), (1, 0, -0.6), (0, 1, 0)), (1.1, 0.7, 0.55), steel)
    dk.plank(p, (X0 - 0.2, b.y + 0.55, b.z - 0.55), (0.4, 1.2, 1.0), steel)
    # 骨料斗：倒四棱台斗身、口沿、四腿；斗里冒尖的骨料与地上散落堆。
    h = Vector((-6.5, -5.3, 0.0))
    corners = []
    for (s, z) in ((0.26, 1.95), (0.72, 3.25)):
        for y in (-s, s):
            for x in (-s, s):
                corners.append(h + Vector((x, y, z)))
    dk.hexa(p, corners, steel)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ibeam(p, h + Vector((sx * 0.66, sy * 0.66, 0.0)), h + Vector((sx * 0.62, sy * 0.62, 3.2)), steel, 0.12, 0.1, hint=(sx, 0, 0))
    bk.railing(p, [h + Vector((-0.72, -0.72, 3.25)), h + Vector((0.72, -0.72, 3.25))], steel, 0.5, 0.8)
    bk.heap(p, h + Vector((0, 0, 3.2)), 0.66, 0.66, 0.55, conc, rng, 0.0, 6, (0.05, 0.12), 12)
    bk.heap(p, (-6.55, -6.6, 0.0), 0.62, 0.55, 0.55, conc, rng, 0.3, 10, (0.05, 0.12), 14)
    p.socket("socket.dust.hopper", (h.x, h.y, 3.6))


def prefab_plant():
    """预制件厂：锈蚀瓦楞钢构厂房 + 琥珀色龙门吊吊着墙板 + 成摞预制件 + 西侧骨料皮带机 + 蒸汽养护池。"""
    asset = "prefab-plant"
    names = materials(asset, [("wall", ("trim.metal.corrugated", (0.62, 0.5, 0.41), 2.0, 1.0)),
                              ("roof", ("trim.architecture.concrete", (0.7, 0.69, 0.66), 2.5)),
                              ("trim", ("trim.metal.rust-plate", (0.5, 0.45, 0.41), 1.5, 1.0)),
                              ("paint", ("trim.metal.painted", (0.72, 0.53, 0.26), 1.0, 1.0))])
    tin, conc, steel, paint = names
    p = piece(asset, names)
    rng = random.Random(8202)
    _hall(p, tin, conc, steel, paint, rng)
    _crane(p, paint, steel, conc, rng)
    _stock(p, conc, steel, tin, paint, rng)
    _conveyor(p, steel, conc, paint, rng)
    ft.tube(p, (1.3, -6.85, 0.0), (1.3, -6.85, 6.0), 0.07, steel, 8)
    dk.frustum(p, (1.3, -6.85), (0.5, 0.5), (0.36, 0.36), -0.1, 0.3, conc)
    lamp(p, (2.0, -6.55, 5.9), steel, (0.4, 0.3, -1), 0.7, (1.3, -6.85, 5.9))
    for q in ((0.2, -6.85), (0.75, -6.75)):
        dk.drum(p, (q[0], q[1], 0.0), paint)
    obj, sockets = done(p, rust_height=2.4)
    return obj, {"sockets": sockets,
                 "collision": "box 7.6 × 13.2 × 9.2 m hall + crane portal boxes on the +X rails + conveyor strip on -X",
                 "notes": "hall door and the flatcar track face -Y (glTF +Z); gantry crane straddles the +X stockyard and is static"}
