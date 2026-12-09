"""城建高精度建筑（HD）生产类：温室（食物 +18/天）与工坊（物资 +10/天）。

核心职责：温室——石砌矮墙上立细钢格玻璃房（双坡顶 + 屋脊通风气楼，若干气窗撑开），正面玻璃门斗，东端石山墙后接锅炉房
          与钢烟囱，供暖管沿基座走、檐沟落水进雨水桶，周边冷床、育苗台、堆肥箱、煤仓、补光灯杆；夜间玻璃整体亮起即“运行中”。
          工坊——见 buildings_hd_works_shop（锯齿形北向天窗厂房），此处仅保留入口函数。
交互契约：build_buildings_hd 的 CATALOG 调用 greenhouse() / workshop()，各返回 kit_hd.finish_hd 的 (对象, 挂点)；
          对象名 bld.greenhouse.t1.lod0 / bld.workshop.t1.lod0；Blender 内 −Y 为正面，轴心在底面中心；
          挂点：socket.smoke.0（烟囱口）、socket.door（门斗前地面）。
约束与禁忌：材质只用 wall/roof/trim 三槽且只引用允许的表面族；玻璃面全部 mark_glass；不写可读文字；雪、湿、锈、烟熏由着色器负责；
          占地 22.5×6.5（温室）/ 14.5×14.5（工坊）以内，几何不低于 z=0；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_core_parts as cp
import buildings_hd_works_parts as wk
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from kit_architecture import Opening

# 温室主体尺寸：玻璃房 x∈[GX0, GX1]，矮墙外皮 y=±HD，玻璃面内缩 GI。
GX0, GX1 = -9.5, 4.5
HD, GI = 2.15, 0.12
W2 = HD - GI
KW, KT = 0.72, 0.8
EZ = 2.5
PITCH = math.radians(30.0)
TAN, SIN, COS = math.tan(PITCH), math.sin(PITCH), math.cos(PITCH)
RZ = EZ + W2 * TAN
NB = 8
BX = [GX0 + GI + i * (GX1 - GX0 - GI) / NB for i in range(NB + 1)]
LW2, LH = 0.55, 0.55
LZ = EZ + (W2 - LW2) * TAN
PORCH = 3
PX, PW = (BX[PORCH] + BX[PORCH + 1]) / 2, (BX[PORCH + 1] - BX[PORCH]) / 2
PF = -HD - 0.8
PFG, PWG = PF + GI, PW - GI
PT = math.tan(math.radians(40.0))
PZ = EZ + PWG * PT
AX0, AX1, AY0, AY1, AH = GX1 + 0.4, 8.3, -1.75, 2.15, 2.9

ROOF_VENTS = {(-1, 0), (-1, 2), (-1, 5), (1, 3), (1, 7)}
WALL_VENTS = {(-1, 1), (-1, 6), (1, 2), (1, 5)}
LANTERN_VENTS = {(-1, 1), (-1, 3), (-1, 4), (1, 2), (1, 5), (1, 6)}


def _n(s: int) -> Vector:
    return Vector((0.0, s * SIN, COS))


def _r(x: float, s: int, d: float, off: float = 0.0) -> Vector:
    """主坡面上一点：s=-1 前坡 / +1 后坡，d 为距屋脊的水平距离，off 沿坡面外法线抬起。"""
    return Vector((x, s * d, EZ + (W2 - d) * TAN)) + _n(s) * off


def greenhouse():
    wall, roof, trim = hd.materials("greenhouse",
                                    ("wall", "trim.architecture.stone-block", (0.64, 0.61, 0.56), 2.5),
                                    ("roof", "trim.metal.painted", (0.5, 0.56, 0.53), 1.5, 1.0),
                                    ("trim", "trim.wood.planks", (0.5, 0.42, 0.34), 1.5))
    p = hd.new_piece("bld.greenhouse.t1.lod0", [wall, roof, trim])
    rng = random.Random(41)
    _masonry(p)
    _frame(p)
    _roof(p)
    _lantern(p)
    _porch(p)
    _annex(p)
    _services(p)
    _yard(p, rng)
    return hd.finish_hd(p)


def workshop():
    import buildings_hd_works_shop as shop
    return shop.build()


# ---------------------------------------------------------------------------
# 石作：矮墙、勒脚、压顶、墙墩、东山墙
# ---------------------------------------------------------------------------

def _masonry(p):
    knee = [(-0.36, 0.0), (0.0, 0.0), (0.0, KW), (-0.36, KW)]
    cope = [(-0.42, KW - 0.01), (0.05, KW - 0.01), (0.05, KT), (-0.42, KT)]
    plinth = hd.plinth_profile(0.3, 0.07)
    xl, xr = PX - PW, PX + PW
    runs = [[(PX + 0.5, PF), (xr, PF), (xr, -HD), (GX1, -HD)],
            [(GX1, HD), (GX0, HD), (GX0, -HD), (xl, -HD), (xl, PF), (PX - 0.5, PF)]]
    for run in runs:
        for prof in (knee, cope, plinth):
            hd.band(p, run, prof, p.wall, closed=False)
    for s in (-1, 1):
        for i in range(1, NB):
            if s < 0 and i in (PORCH, PORCH + 1):
                continue
            hd.oblock(p, Matrix(), (BX[i], s * (HD + 0.03), 0.3 + (KW - 0.3) / 2), (0.34, 0.1, KW - 0.3), p.wall, facet=True)
        for i in range(NB):
            if s < 0 and i == PORCH:
                continue
            hd.oblock(p, Matrix(), ((BX[i] + BX[i + 1]) / 2, s * (HD + 0.005), 0.47), (0.26, 0.03, 0.14), p.roof, facet=True)
    # 东山墙：锅炉房与玻璃房之间的防火石墙，山尖高出玻璃屋面成女儿墙。
    m = Matrix(((0, 1, 0, GX1), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    top = RZ + 0.35
    hd.prism(p, m, [(-HD - 0.02, 0.0), (HD + 0.02, 0.0), (HD + 0.02, EZ + 0.1), (0.0, top), (-HD - 0.02, EZ + 0.1)], 0.0, 0.4,
             p.wall, facet=False)
    xc = GX1 + 0.2
    for s in (-1, 1):
        a, b = Vector((xc, s * (HD + 0.02), EZ + 0.1)), Vector((xc, 0.0, top))
        perp = Vector((1, 0, 0)).cross((b - a).normalized())
        perp = perp if perp.z > 0 else -perp
        cp.beam(p, a + perp * 0.06 + (a - b).normalized() * 0.08, b + perp * 0.06, 0.12, 0.54, p.wall, up=(1, 0, 0))
        hd.oblock(p, Matrix(), (xc, s * (HD - 0.12), EZ + 0.02), (0.56, 0.36, 0.3), p.wall)
    hd.oblock(p, Matrix(), (xc, 0.0, top + 0.12), (0.5, 0.4, 0.26), p.wall)
    ft.lathe(p, [(0.0, 0.0), (0.12, 0.0), (0.16, 0.12), (0.1, 0.24), (0.0, 0.26)], p.wall, 8, center=(xc, 0.0, top + 0.25), soft=True)
    fx.quoins(p, (GX1 + 0.4, -HD - 0.02), (-1, 0), (0, 1), 0.3, EZ, p.wall, course=0.4, long=0.4, short=0.25)


# ---------------------------------------------------------------------------
# 钢格玻璃：立柱、檐梁、侧墙玻璃开间、西山玻璃
# ---------------------------------------------------------------------------

def _frame(p):
    for s in (-1, 1):
        y = s * W2
        runs = [(BX[0] - 0.05, BX[PORCH]), (BX[PORCH + 1], GX1)] if s < 0 else [(BX[0] - 0.05, GX1)]
        for x0, x1 in runs:
            cp.beam(p, (x0, y, EZ + 0.06), (x1, y, EZ + 0.06), 0.16, 0.14, p.roof)
            cp.beam(p, (x0, y, KT + 0.03), (x1, y, KT + 0.03), 0.1, 0.06, p.roof, facet=True)
        for i in range(NB):
            cp.beam(p, (BX[i], y, KT), (BX[i], y, EZ), 0.1 if i == 0 else 0.08, 0.1, p.roof, facet=i > 0)
            if s < 0 and i == PORCH:
                continue
            c = [(BX[i], y, KT + 0.06), (BX[i + 1], y, KT + 0.06), (BX[i + 1], y, EZ), (BX[i], y, EZ)]
            wk.bay(p, c, p.roof, cols=3, rows=2, outward=(0, s, 0), vent=1 if (s, i) in WALL_VENTS else None, angle=0.35)
    x = BX[0]
    wk.bay(p, [(x, W2, KT + 0.06), (x, -W2, KT + 0.06), (x, -W2, EZ), (x, W2, EZ)], p.roof, cols=6, rows=2, outward=(-1, 0, 0))
    cp.beam(p, (x, -W2, EZ + 0.04), (x, W2, EZ + 0.04), 0.1, 0.12, p.roof)
    for y in (-W2 / 3, W2 / 3):
        cp.beam(p, (x, y, KT), (x, y, EZ + (W2 - abs(y)) * TAN), 0.07, 0.09, p.roof, facet=True)
    wk.glaze_tri(p, (x, -W2, EZ + 0.1), (x, W2, EZ + 0.1), (x, 0.0, RZ - 0.02), p.roof, cols=6, outward=(-1, 0, 0))


def _roof(p):
    for s in (-1, 1):
        n = _n(s)
        for i in range(NB):
            top = LW2 if 1 <= i <= NB - 2 else 0.0
            c = [_r(BX[i], s, W2 + 0.12, 0.07), _r(BX[i + 1], s, W2 + 0.12, 0.07), _r(BX[i + 1], s, top, 0.07), _r(BX[i], s, top, 0.07)]
            wk.bay(p, c, p.roof, cols=3, rows=2, outward=n, vent=1 if (s, i) in ROOF_VENTS else None)
        for i in range(NB):
            top = LW2 if 2 <= i <= NB - 2 else 0.0
            cp.beam(p, _r(BX[i], s, W2 + 0.1), _r(BX[i], s, top), 0.07, 0.12, p.roof, facet=i > 0, up=n)
    cp.beam(p, (BX[0], 0, RZ), (GX1, 0, RZ), 0.12, 0.16, p.roof)
    for x0, x1 in ((BX[0] - 0.08, BX[1] + 0.06), (BX[NB - 1] - 0.06, GX1)):
        ft.tube(p, (x0, 0, RZ + 0.1), (x1, 0, RZ + 0.1), 0.07, p.roof, 8, soft=True)
    ft.lathe(p, [(0.0, 0.0), (0.05, 0.0), (0.03, 0.2), (0.07, 0.3), (0.03, 0.4), (0.0, 0.55)], p.roof, 8,
             center=(BX[0] - 0.08, 0, RZ + 0.12), soft=True)


def _lantern(p):
    """屋脊气楼：两侧竖向玻璃带（多扇撑开）+ 铁皮小坡顶（立边咬口）+ 两端铁皮山板。"""
    xa, xb = BX[1], BX[NB - 1]
    apex = LZ + LH + (LW2 + 0.14) * TAN
    for s in (-1, 1):
        y = s * LW2
        cp.beam(p, (xa, y, LZ + 0.03), (xb, y, LZ + 0.03), 0.1, 0.1, p.roof, facet=True)
        cp.beam(p, (xa, y, LZ + LH), (xb, y, LZ + LH), 0.1, 0.08, p.roof, facet=True)
        for i in range(1, NB - 1):
            cp.beam(p, (BX[i], y, LZ), (BX[i], y, LZ + LH), 0.06, 0.06, p.roof, facet=True)
            c = [(BX[i], y, LZ + 0.08), (BX[i + 1], y, LZ + 0.08), (BX[i + 1], y, LZ + LH - 0.04), (BX[i], y, LZ + LH - 0.04)]
            wk.bay(p, c, p.roof, cols=2, rows=1, outward=(0, s, 0), vent=0 if (s, i) in LANTERN_VENTS else None, angle=0.5)
        a = Vector(((xa + xb) / 2, s * (LW2 + 0.14), LZ + LH + 0.03))
        b = Vector(((xa + xb) / 2, 0.0, apex + 0.03))
        cp.beam(p, a, b, xb - xa + 0.26, 0.05, p.roof)
        up = (b - a).normalized()
        fx.seams(p, fx.slope_frame(a + Vector((0, 0, 0.025)) + _n(s) * 0.0, (1, 0, 0), up), xb - xa + 0.2, (b - a).length,
                 p.roof, spacing=0.5, height=0.035)
    ft.tube(p, (xa - 0.13, 0, apex + 0.06), (xb + 0.13, 0, apex + 0.06), 0.05, p.roof, 8, soft=True)
    poly = [(-LW2, LZ), (LW2, LZ), (LW2, LZ + LH), (0.0, apex), (-LW2, LZ + LH)]
    for x in (xa, xb):
        hd.prism(p, Matrix(((0, 1, 0, x), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))), poly, -0.03, 0.03, p.roof, facet=False)


# ---------------------------------------------------------------------------
# 门斗
# ---------------------------------------------------------------------------

def _porch(p):
    roof, wood = p.roof, p.trim
    xa, xb = PX - PWG, PX + PWG
    for x in (xa, xb):
        cp.beam(p, (x, PFG, KT), (x, PFG, EZ + 0.02), 0.09, 0.09, roof, facet=True)
        cp.beam(p, (x, PFG, EZ + 0.06), (x, -W2, EZ + 0.06), 0.12, 0.12, roof)
        side = -1 if x < PX else 1
        wk.bay(p, [(x, PFG, KT + 0.06), (x, -W2, KT + 0.06), (x, -W2, EZ), (x, PFG, EZ)], roof, cols=1, rows=2, outward=(side, 0, 0))
    for x in (PX - 0.5, PX + 0.5):
        cp.beam(p, (x, PFG, 0.0), (x, PFG, EZ + 0.02), 0.1, 0.12, roof)
    cp.beam(p, (PX - 0.5, PFG, 2.15), (PX + 0.5, PFG, 2.15), 0.1, 0.1, roof, facet=True)
    cp.beam(p, (xa - 0.05, PFG, EZ + 0.05), (xb + 0.05, PFG, EZ + 0.05), 0.12, 0.12, roof)
    for x0, x1 in ((xa, PX - 0.55), (PX + 0.55, xb)):
        wk.bay(p, [(x0, PFG, KT + 0.06), (x1, PFG, KT + 0.06), (x1, PFG, EZ), (x0, PFG, EZ)], roof, cols=1, rows=2, outward=(0, -1, 0))
    wk.glaze(p, [(PX - 0.45, PFG, 2.2), (PX + 0.45, PFG, 2.2), (PX + 0.45, PFG, EZ), (PX - 0.45, PFG, EZ)], roof, 3, 1, (0, -1, 0))
    wk.glaze_tri(p, (xa, PFG, EZ + 0.11), (xb, PFG, EZ + 0.11), (PX, PFG, PZ - 0.02), roof, cols=4, outward=(0, -1, 0))
    # 门：下半实木板、上半玻璃，钢把手；门前踏石。
    hd.oblock(p, Matrix(), (PX, PFG, 0.55), (0.9, 0.05, 1.06), wood)
    for z in (0.3, 0.8):
        hd.oblock(p, Matrix(), (PX, PFG - 0.03, z), (0.7, 0.02, 0.32), wood, facet=True)
    wk.glaze(p, [(PX - 0.45, PFG, 1.08), (PX + 0.45, PFG, 1.08), (PX + 0.45, PFG, 2.1), (PX - 0.45, PFG, 2.1)], wood, 2, 2, (0, -1, 0),
             bar=0.04, rim=0.08)
    ft.tube(p, (PX + 0.32, PFG - 0.03, 1.0), (PX + 0.32, PFG - 0.1, 1.0), 0.015, roof, 5, soft=False)
    hd.oblock(p, Matrix(), (PX, PF - 0.12, 0.06), (1.4, 0.24, 0.12), p.wall)
    hd.oblock(p, Matrix(), (PX, PF + 0.18, 0.04), (1.0, 0.36, 0.08), p.wall)
    # 门斗坡顶：两片玻璃坡插入主屋面，屋脊压条。
    for sx in (-1, 1):
        n = Vector((sx * math.sin(math.radians(40)), 0.0, math.cos(math.radians(40))))
        ze = EZ - 0.1 * PT
        c = [Vector((PX + sx * (PWG + 0.1), PFG - 0.1, ze)), Vector((PX + sx * (PWG + 0.1), -0.8, ze)),
             Vector((PX, -0.8, PZ)), Vector((PX, PFG - 0.1, PZ))]
        wk.glaze(p, [q + n * 0.07 for q in c], roof, 4, 1, n)
        cp.beam(p, Vector((PX + sx * (PWG + 0.08), PFG, ze + 0.02)), Vector((PX, PFG, PZ)), 0.07, 0.12, roof, facet=True, up=n)
    cp.beam(p, (PX, PFG - 0.1, PZ), (PX, -0.85, PZ), 0.1, 0.14, roof)
    ft.tube(p, (PX, PFG - 0.18, PZ + 0.1), (PX, -0.9, PZ + 0.1), 0.06, roof, 8, soft=True)
    # 门侧挑出的铁臂挂一盏红纸灯笼（夜间透光）。
    ft.sweep(p, ft.curve([(PX - 0.5, PFG - 0.06, 2.3), (PX - 0.64, PFG - 0.16, 2.37), (PX - 0.72, PFG - 0.26, 2.34)], 3), 0.014,
             roof, 5, soft=True)
    _paper_lantern(p, PX - 0.72, PFG - 0.26, 2.33, wood, roof)


def _paper_lantern(p, x: float, y: float, z_top: float, wood: str, metal: str):
    ft.tube(p, (x, y, z_top), (x, y, z_top - 0.1), 0.008, metal, 4, soft=False)
    z = z_top - 0.1
    ft.lathe(p, [(0.0, 0.0), (0.08, 0.0), (0.1, -0.04), (0.0, -0.04)], wood, 8, center=(x, y, z), soft=False)
    p.mark_glass(cp.lathe_faces(p, [(0.0, -0.04), (0.12, -0.06), (0.18, -0.18), (0.19, -0.28), (0.16, -0.4), (0.1, -0.47),
                                    (0.0, -0.48)], wood, 10, center=(x, y, z)))
    ft.lathe(p, [(0.0, -0.46), (0.09, -0.46), (0.07, -0.51), (0.0, -0.51)], wood, 8, center=(x, y, z), soft=False)
    ft.tube(p, (x, y, z - 0.51), (x, y, z - 0.68), 0.018, wood, 4, soft=False)


# ---------------------------------------------------------------------------
# 锅炉房、钢烟囱
# ---------------------------------------------------------------------------

def _annex(p):
    wall, roof, wood = p.wall, p.roof, p.trim
    sides = [((AX0, AY0), (AX1, AY0), [Opening(1.15, 1.0, 0.0, 2.1, "door"), Opening(2.6, 0.8, 0.95, 0.9)]),
             ((AX1, AY0), (AX1, AY1), [Opening(2.3, 1.0, 0.85, 1.1, "shutter")]),
             ((AX1, AY1), (AX0, AY1), [Opening(2.4, 0.8, 1.3, 0.5, "vent")])]
    frames = [kit.wall_segment(p, a, b, 0.2, AH - 0.2, 0.4, ops) for a, b, ops in sides]
    for run in ([(AX0, AY0), (AX0 + 0.65, AY0)], [(AX0 + 1.65, AY0), (AX1, AY0), (AX1, AY1), (AX0, AY1)]):
        hd.band(p, run, hd.plinth_profile(0.45, 0.08), wall, closed=False)
    hd.band(p, [(AX0, AY0), (AX1, AY0), (AX1, AY1), (AX0, AY1)], hd.string_profile(0.2, 0.08), wall, closed=False, z=AH - 0.28)
    fx.quoins(p, (AX1, AY0), (-1, 0), (0, 1), 0.45, AH - 0.28, wall, course=0.42, long=0.5, short=0.3)
    ox, oy, aw, ad = (AX0 + AX1) / 2, (AY0 + AY1) / 2, AX1 - AX0, AY1 - AY0
    kit.gable_roof(p, aw, ad, AH, 35, overhang=0.3, thickness=0.14, ridge_along_x=False, origin=(ox, oy))
    fx.gable_courses(p, aw, ad, AH, 35, 0.3, 0.14, roof, origin=(ox, oy), ridge_along_x=False, kind="seams", spacing=0.45)
    ridge = AH + aw / 2 * math.tan(math.radians(35))
    mf = frames[0]
    fx.louver(p, hd.wall_frame((AX0, AY0), (AX1, AY0)), aw / 2, AH + 0.5, 0.6, 0.42, roof)
    fx.wall_lamp(p, hd.wall_frame((AX0, AY0), (AX1, AY0)), 1.95, 2.25, roof)
    # 门罩：两支斜撑托一块铁皮。
    hood = Matrix.Translation((AX0 + 1.15, AY0 - 0.36, 2.52)) @ Matrix.Rotation(-0.2, 4, "X")
    hd.oblock(p, hood, (0, 0, 0), (1.4, 0.74, 0.05), roof)
    for sx in (-0.6, 0.6):
        cp.beam(p, (AX0 + 1.15 + sx, AY0 - 0.02, 2.1), (AX0 + 1.15 + sx, AY0 - 0.62, 2.45), 0.04, 0.04, roof, facet=True)
    # 东墙煤斗口：铰接铁板盖。
    hd.oblock(p, Matrix(), (AX1 + 0.03, 0.9, 0.75), (0.06, 0.7, 0.55), roof)
    for z in (0.6, 0.9):
        hd.oblock(p, Matrix(), (AX1 + 0.07, 0.9, z), (0.03, 0.74, 0.05), roof, facet=True)
    # 钢烟囱：自锅炉房屋面伸出，带泛水圈、加固箍与三根拉索。
    sx, sy = 7.5, 1.0
    z_roof = ridge - (sx - ox) * math.tan(math.radians(35)) + 0.14
    fx.stack(p, sx, sy, z_roof - 0.4, 8.8, 0.3, 0.24, roof, roof, bands=4, segments=12)
    ft.lathe(p, [(0.0, z_roof - 0.25), (0.5, z_roof - 0.25), (0.33, z_roof + 0.25), (0.0, z_roof + 0.25)], roof, 12,
             center=(sx, sy, 0), soft=False)
    p.socket("socket.smoke.0", (sx, sy, 9.0))
    for a in ((8.55, 2.4, AH - 0.2), (8.55, -2.0, AH - 0.2), (5.4, 2.4, 3.1)):
        dk.wire(p, (sx, sy, 7.5), a, roof, sag=0.05, radius=0.012)
    return mf


# ---------------------------------------------------------------------------
# 雨水、供暖管
# ---------------------------------------------------------------------------

def _services(p):
    roof = p.roof
    gz = EZ - 0.1
    for s in (-1, 1):
        y = s * (W2 + 0.22)
        runs = [(BX[0] - 0.12, BX[PORCH] - 0.05), (BX[PORCH + 1] + 0.05, GX1)] if s < 0 else [(BX[0] - 0.12, GX1)]
        for x0, x1 in runs:
            fx.gutter(p, (x0, y, gz), (x1, y, gz), roof)
        for x in (BX[0] + 0.25, GX1 - 0.3):
            standoff = 0.12 if s < 0 else 0.2
            fx.downpipe(p, (x, y, gz - 0.02), (x, s * HD), 1.18, (0, s), roof, standoff=standoff)
            wk.water_butt(p, (x, s * (2.68 if s < 0 else 2.76)), p.wall, p.trim, roof, tap_dir=(0, s) if s < 0 else (1, 0))
    # 锅炉供回水管：出锅炉房后墙，沿后矮墙外侧走到西端再进墙；每开间一道管托。
    for z in (0.32, 0.56):
        fx.pipe(p, [(5.7, AY1 - 0.1, z), (5.7, HD + 0.17, z), (BX[0] + 0.3, HD + 0.17, z), (BX[0] + 0.3, HD - 0.1, z)], 0.055, roof,
                bend=0.16, segments=8, flange_every=6.0)
    for x in BX[1:NB] + [GX1 - 0.6]:
        hd.oblock(p, Matrix(), (x, HD + 0.1, 0.42), (0.06, 0.2, 0.36), roof, facet=True)
        hd.oblock(p, Matrix(), (x, HD + 0.17, 0.66), (0.06, 0.16, 0.04), roof, facet=True)
    fx.valve(p, (5.15, HD + 0.17, 0.56), (0, 1, 0), 0.07, roof)


# ---------------------------------------------------------------------------
# 院内器物与室内
# ---------------------------------------------------------------------------

def _yard(p, rng: random.Random):
    wall, roof, wood = p.wall, p.roof, p.trim
    for k, y in enumerate((-1.0, 0.9)):
        wk.cold_frame(p, (-10.45, y, 0.0), -math.pi / 2, wood, roof, wall, open_light=1 if k == 0 else None)
    wk.lamp_pole(p, (-10.45, 2.3), 2.7, (0.0, -0.85), roof, wall)
    wk.lamp_pole(p, (-10.45, -2.75), 2.7, (0.0, 0.85), roof, wall)
    wk.potting_bench(p, (-7.6, -2.6, 0.0), 0.0, 2.0, wood, wall, roof, rng)
    wk.barrow(p, (-1.3, -2.78, 0.0), 0.25, wood, roof, load=wall)
    cp.crate(p, (0.35, -2.7, 0.0), (0.62, 0.42, 0.34), 0.05, wood)
    cp.crate(p, (0.38, -2.7, 0.34), (0.62, 0.42, 0.34), -0.08, wood)
    cp.crate(p, (1.08, -2.74, 0.0), (0.62, 0.42, 0.34), 0.12, wood)
    for k in range(2):
        cp.sack(p, (1.75 + k * 0.42, -2.66 - 0.06 * (k % 2), 0.02), wood, rng, 0.62, 0.2)
    wk.seed_trays(p, (2.9, -2.7, 0.0), 0.08, 6, wood)
    wk.pot_stack(p, (3.45, -2.62, 0.0), wall, 4, 0.13, 0.22)
    wk.pot_stack(p, (3.6, -2.9, 0.0), wall, 3, 0.13, 0.22)
    # 煤仓：三面矮石墙 + 前挡板，煤块堆，插一把铁锹。
    cx, cy = 9.5, -2.05
    for x, y, sx, sy in ((cx, cy + 0.7, 1.9, 0.25), (cx - 0.82, cy, 0.25, 1.4), (cx + 0.82, cy, 0.25, 1.4)):
        hd.oblock(p, Matrix(), (x, y, 0.4), (sx, sy, 0.8), wall)
        hd.oblock(p, Matrix(), (x, y, 0.84), (sx + 0.06, sy + 0.06, 0.08), wall)
    for z in (0.12, 0.3):
        hd.oblock(p, Matrix(), (cx, cy - 0.66, z), (1.4, 0.05, 0.16), wood, facet=True)
    hd.oblock(p, Matrix(), (cx, cy, 0.05), (1.4, 1.2, 0.1), wall, facet=True)
    dk.rubble(p, (cx, cy + 0.05, 0.0), 0.55, roof, rng, count=8, size=(0.18, 0.32), flat=0.5, z=0.16)
    ft.tube(p, (cx + 0.3, cy - 0.2, 0.3), (cx + 0.45, cy - 0.45, 1.25), 0.02, wood, 5, soft=False)
    hd.oblock(p, ft.place((cx + 0.27, cy - 0.15, 0.25), 0.0, 0.0, -0.35), (0, 0, 0), (0.24, 0.03, 0.3), roof, facet=True)
    wk.compost_bins(p, (9.85, 1.4, 0.0), 0.0, 3, wood, wall, rng)
    wk.watering_can(p, (4.75, -2.25, 0.0), 2.4, roof)
    # 室内（只从撑开的气窗与门斗望见）：地坪、两排育苗台与土槽。
    hd.oblock(p, Matrix(), ((BX[0] + GX1) / 2, 0.0, 0.03), (GX1 - BX[0] - 0.2, 2 * HD - 0.75, 0.06), wall, facet=True)
    for s in (-1, 1):
        hd.oblock(p, Matrix(), ((BX[0] + GX1) / 2, s * 1.2, 0.8), (GX1 - BX[0] - 0.6, 0.8, 0.05), wood, facet=True)
        hd.oblock(p, Matrix(), ((BX[0] + GX1) / 2, s * 1.2, 0.92), (GX1 - BX[0] - 0.8, 0.6, 0.2), wall, facet=True)
    p.socket("socket.door", (PX, PF - 0.6, 0.0))
