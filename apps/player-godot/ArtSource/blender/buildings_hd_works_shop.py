"""城建高精度建筑（HD）工坊（内环，物资 +10/天）：石砌锯齿形天窗厂房。

核心职责：剪影记忆点——正立面山墙随三道锯齿屋面起伏（女儿墙 + 压顶 + 壁柱），朝西的竖向天窗带撑开的气窗、
          西墙外砖砌锻炉烟囱；正面大吊挂推拉门（一扇半开可见门内车床）、门上伸出的吊运单轨与门架、手动葫芦与吊钩，
          右侧雨棚下钳工台与由墙上天轴皮带驱动的砂轮机，左侧小门、气瓶与手推车，西侧悬臂料架（木料、钢管、型材），
          东侧搭接板工具棚，背面柴垛、油桶与废料堆。
交互契约：由 buildings_hd_works.workshop() 调用 build()，返回 kit_hd.finish_hd 的 (对象, 挂点)；对象 bld.workshop.t1.lod0；
          挂点 socket.smoke.0（锻炉烟囱口）、socket.door（大门前地面）；Blender 内 −Y 为正面，轴心在底面中心。
约束与禁忌：wall/roof/trim 三槽（石块 / 瓦楞铁 / 木板）；玻璃全部 mark_glass；不写可读文字（招牌只用齿轮图形）；
          占地 14.5×14.5 以内、几何不低于 z=0；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_core_parts as cp
import buildings_hd_works_parts as wk
import buildings_hd_works_props as pr
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from kit_architecture import Opening

X0, X1, YF, YB = -5.4, 5.4, -4.0, 5.0
WT, Z0, WH, TH, PH, T = 0.45, 0.2, 4.6, 1.8, 0.3, 3.6
XS = [X0 + k * T for k in range(4)]
YC = (YF + YB) / 2
TOP = WH + TH + PH
GLASS_VENTS = {(0, 0), (0, 2), (1, 1), (2, 0), (2, 2)}


def build():
    wall, roof, trim = hd.materials("workshop",
                                    ("wall", "trim.architecture.stone-block", (0.62, 0.53, 0.47), 2.5),
                                    ("roof", "trim.metal.corrugated", (0.5, 0.51, 0.5), 2.0, 1.0),
                                    ("trim", "trim.wood.planks", (0.48, 0.4, 0.33), 1.5))
    p = hd.new_piece("bld.workshop.t1.lod0", [wall, roof, trim])
    rng = random.Random(23)
    _hall(p)
    for k in range(3):
        _tooth(p, k)
    _front(p, rng)
    _west(p, rng)
    _east(p)
    _back(p, rng)
    return hd.finish_hd(p)


# ---------------------------------------------------------------------------
# 厂房墙体、女儿墙、壁柱
# ---------------------------------------------------------------------------

def _hall(p):
    wall, roof = p.wall, p.roof
    sides = (((X0, YF), (X1, YF), [Opening(1.4, 1.5, 0.9, 2.3, "open"), Opening(2.75, 1.0, 0.0, 2.2, "door"),
                                   Opening(5.4, 3.0, 0.0, 3.4, "open"), Opening(9.0, 2.0, 0.9, 2.3, "open")]),
             ((X1, YF), (X1, YB), [Opening(1.5, 1.4, 0.9, 2.0, "open"), Opening(8.0, 0.9, 0.9, 2.0, "open")]),
             ((X1, YB), (X0, YB), [Opening(1.8, 2.0, 0.9, 2.3, "open"), Opening(4.8, 1.2, 0.0, 2.3, "door"),
                                   Opening(9.0, 2.0, 0.9, 2.3, "open")]),
             ((X0, YB), (X0, YF), [Opening(3.3, 1.4, 0.9, 2.0, "open")]))
    for k, (a, b, ops) in enumerate(sides):
        m = kit.wall_segment(p, a, b, Z0, WH - Z0, WT, ops)
        for o in ops:
            if o.kind == "open" and o.sill > 0:
                pr.industrial_window(p, m, o.offset, o.sill, o.width, o.height, roof, wall, cols=max(2, round(o.width / 0.5)), rows=3)
        if k == 0:
            hd.oblock(p, m, (5.4, 0.04, 3.52), (3.5, 0.1, 0.24), roof)
            for x in (3.9 + 0.25 * i for i in range(13)):
                ft.lathe(p, [(0.0, 0.0), (0.025, 0.0), (0.0, 0.02)], roof, 6, matrix=dk.axis(m @ Vector((x, 0.09, 3.52)), (0, -1, 0)),
                         soft=False)
    plinth = hd.plinth_profile(0.55, 0.1)
    for run in ([(1.5, YF), (X1, YF), (X1, YB), (1.2, YB)], [(0.0, YB), (X0, YB), (X0, YF), (-3.15, YF)], [(-2.15, YF), (-1.5, YF)]):
        hd.band(p, run, plinth, wall, closed=False)
    hd.band(p, hd.outline_rect(X1 - X0, YB - YF, (0.0, YC)), hd.string_profile(0.2, 0.08), wall, z=3.9)
    fx.quoins(p, (X0, YF), (1, 0), (0, 1), 0.55, 3.85, wall, course=0.42, long=0.55, short=0.3)
    fx.quoins(p, (X1, YF), (-1, 0), (0, 1), 0.55, 3.85, wall, course=0.42, long=0.55, short=0.3)
    # 锯齿女儿墙：前后山墙顶随屋面起伏，高出屋面 PH；斜边压顶，齿根处壁柱直通地面。
    poly = [(X0, WH), (X1, WH), (X1, WH + PH), (XS[2], TOP), (XS[2], WH + PH), (XS[1], TOP), (XS[1], WH + PH), (X0, TOP)]
    for face, sgn in ((YF, -1), (YB, 1)):
        y0 = face if sgn < 0 else face - WT
        hd.prism(p, Matrix(), poly, y0, y0 + WT, wall, facet=False)
        yc = face - sgn * 0.185
        for k in range(3):
            a, b = Vector((XS[k + 1], y0 + WT / 2, WH + PH)), Vector((XS[k], y0 + WT / 2, TOP))
            d = (b - a).normalized()
            n = Vector((-d.z, 0, d.x))
            n = n if n.z > 0 else -n
            cp.beam(p, a + n * 0.05, b + n * 0.05, WT + 0.12, 0.1, wall)
        for x in XS[1:3]:
            hd.oblock(p, Matrix(), (x, yc, (TOP + 0.06) / 2), (0.55, WT + 0.16, TOP + 0.06), wall)
            hd.oblock(p, Matrix(), (x, yc, TOP + 0.12), (0.7, WT + 0.3, 0.12), wall)
        for x, top in ((X0 + 0.2, TOP), (X1 - 0.2, WH + PH)):
            hd.oblock(p, Matrix(), (x, yc, (WH - 0.3 + top + 0.06) / 2), (0.5, WT + 0.16, top + 0.36 - WH), wall)
            hd.oblock(p, Matrix(), (x, yc, top + 0.12), (0.64, WT + 0.3, 0.12), wall)
    # 山尖百叶通风口与拉杆锚板（外墙上的十字铁件，拉住屋架）。
    for face, mm in ((YF, hd.wall_frame((X0, YF), (X1, YF))), (YB, hd.wall_frame((X1, YB), (X0, YB)))):
        local = (lambda x: x - X0) if face == YF else (lambda x: X1 - x)
        for x in (XS[0] + 1.25, XS[2] + 1.25) if face == YF else (XS[0] + 1.25, XS[1] + 1.25, XS[2] + 1.25):
            fx.louver(p, mm, local(x), WH + 0.62, 0.8, 0.5, roof)
        for x in (-3.6, 0.0, 3.6) if face == YB else (-3.6, 3.6):
            for a in (0.785, -0.785):
                hd.oblock(p, mm @ Matrix.Translation((local(x), 0.03, 4.32)) @ Matrix.Rotation(a, 4, "Y"), (0, 0, 0), (0.42, 0.04, 0.06),
                          roof, facet=True)
            ft.lathe(p, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.06), (0.0, 0.08)], roof, 6,
                     matrix=dk.axis(mm @ Vector((local(x), 0.04, 4.32)), mm.to_3x3() @ Vector((0, 1, 0))), soft=False)
    hd.oblock(p, Matrix(), (0.0, YC, 0.1), (X1 - X0 - 0.8, YB - YF - 0.8, 0.2), wall, facet=True)
    hd.oblock(p, Matrix(), (0.0, YF + 0.25, 0.1), (3.0, 0.5, 0.2), wall, facet=True)
    hd.faces_hexa(p, [(-1.75, YF - 0.9, 0.0), (1.75, YF - 0.9, 0.0), (-1.75, YF + 0.02, 0.0), (1.75, YF + 0.02, 0.0),
                      (-1.75, YF - 0.9, 0.02), (1.75, YF - 0.9, 0.02), (-1.75, YF + 0.02, 0.2), (1.75, YF + 0.02, 0.2)], wall)


# ---------------------------------------------------------------------------
# 锯齿屋面：竖向天窗 + 瓦楞铁斜坡 + 天沟与落水
# ---------------------------------------------------------------------------

def _tooth(p, k: int):
    wall, roof = p.wall, p.roof
    ys0, ys1 = YF + WT, YB - WT
    posts = [ys0 + (ys1 - ys0) * j / 3 for j in range(4)]
    xg = XS[k] + (WT / 2 if k == 0 else 0.0)
    if k == 0:
        hd.oblock(p, Matrix(), (X0 + WT / 2, YC, WH + 0.06), (WT + 0.1, YB - YF, 0.12), wall)
    else:
        hd.oblock(p, Matrix(), (XS[k] - 0.24, YC, WH + 0.03), (0.56, ys1 - ys0 + 0.1, 0.08), roof)
        hd.oblock(p, Matrix(), (XS[k] - 0.5, YC, WH + 0.1), (0.04, ys1 - ys0 + 0.1, 0.14), roof, facet=True)
    cp.beam(p, (xg, ys0 - 0.05, WH + 0.13), (xg, ys1 + 0.05, WH + 0.13), 0.16, 0.1, roof)
    cp.beam(p, (xg, ys0 - 0.05, WH + TH - 0.06), (xg, ys1 + 0.05, WH + TH - 0.06), 0.18, 0.12, roof)
    for y in posts[1:3]:
        cp.beam(p, (xg, y, WH + 0.18), (xg, y, WH + TH - 0.12), 0.1, 0.12, roof)
    for j in range(3):
        c = [(xg, posts[j + 1], WH + 0.18), (xg, posts[j], WH + 0.18), (xg, posts[j], WH + TH - 0.12), (xg, posts[j + 1], WH + TH - 0.12)]
        wk.bay(p, c, roof, cols=3, rows=2, outward=(-1, 0, 0), vent=1 if (k, j) in GLASS_VENTS else None, angle=0.4)
    # 瓦楞铁坡面：三幅搭接（隔幅抬高免共面），东端挑檐。
    d = Vector((T, 0.0, -TH)).normalized()
    nrm = Vector((-d.z, 0.0, d.x))
    x_start = XS[k] + 0.02
    x_end = XS[k + 1] + (0.3 if k == 2 else -0.12)
    length = (x_end - x_start) / d.x
    for j in range(3):
        o = Vector((x_start, YF + 0.25 + 1.475 + j * 2.775, WH + TH + 0.02)) + nrm * (0.014 * (j % 2))
        m = Matrix(((0, d.x, nrm.x, o.x), (-1, 0, 0, o.y), (0, d.z, nrm.z, o.z), (0, 0, 0, 1)))
        dk.sheet(p, m, 2.95, length, roof, pitch=0.22, depth=0.035, thick=0.01)
    top = Vector((XS[k], YC, WH + TH + 0.02))
    cp.beam(p, top + d * 0.12 + nrm * 0.07 + Vector((0, YF + 0.3 - YC, 0)), top + d * 0.12 + nrm * 0.07 + Vector((0, YB - 0.3 - YC, 0)),
            0.3, 0.03, roof, facet=True, up=nrm)
    hd.oblock(p, Matrix(), (XS[k] - 0.04 + (WT / 2 if k == 0 else 0.0), YC, WH + TH - 0.02), (0.04, ys1 - ys0, 0.14), roof, facet=True)
    if k == 1:
        hd.oblock(p, Matrix(), (XS[k] + 1.1, 0.6, WH + TH - 0.55 - 0.1), (1.3, 1.0, 0.03), roof)
    yc = (-1.2, 2.6, -0.5)[k]
    pr.cowl(p, (XS[k] + 0.5 * T, yc, WH + TH * 0.5 - 0.06), roof)
    if k == 2:
        fx.gutter(p, (X1 + 0.38, YF + 0.2, WH - 0.22), (X1 + 0.38, YB - 0.2, WH - 0.22), roof)
        for y in (YF + 0.35, YB - 0.35):
            fx.downpipe(p, (X1 + 0.38, y, WH - 0.26), (X1, y), 0.0, (1, 0), roof)
    else:
        x = XS[k + 1] - 0.42
        hd.oblock(p, Matrix(), (x, YB + 0.15, WH + 0.05), (0.36, 0.26, 0.32), roof)
        fx.downpipe(p, (x, YB + 0.18, WH - 0.12), (x, YB), 0.0, (0, 1), roof)


# ---------------------------------------------------------------------------
# 正面：推拉门、吊运单轨、小门、钳工台与砂轮机、手推车、废料斗
# ---------------------------------------------------------------------------

def _front(p, rng: random.Random):
    wall, roof, wood = p.wall, p.roof, p.trim
    mw = hd.wall_frame((X0, YF), (X1, YF))
    ox = -X0
    pr.sliding_leaf(p, mw, -1.6 + ox, 0.05 + ox, 0.22, 3.62, 0.2, wood, roof)
    pr.sliding_leaf(p, mw, 1.55 + ox, 3.2 + ox, 0.22, 3.62, 0.2, wood, roof, handle_left=True)
    cp.beam(p, (-1.75, YF - 0.2, 3.86), (3.35, YF - 0.2, 3.86), 0.1, 0.12, roof)
    for x in (-1.65, 0.0, 1.45, 3.25):
        hd.oblock(p, Matrix(), (x, YF - 0.1, 3.86), (0.06, 0.2, 0.1), roof, facet=True)
    # 吊运单轨：工字钢自门内穿墙伸出，外端落在门架横梁上；葫芦、手拉链与吊钩。
    zc, yt = 4.29, -5.5
    pr.i_beam(p, (0.0, YF + 3.0, zc), (0.0, -6.95, zc), roof)
    hd.oblock(p, Matrix(), (0.0, YF - 0.03, zc), (0.5, 0.06, 0.5), roof)
    hd.oblock(p, Matrix(), (0.0, -6.87, zc - 0.05), (0.2, 0.06, 0.3), roof, facet=True)
    for sx in (-1, 1):
        x = sx * 1.75
        pr.i_beam(p, (x, -6.4, 0.15), (x, -6.4, 3.84), roof, h=0.22, f=0.2, web_dir=(1, 0, 0))
        hd.oblock(p, Matrix(), (x, -6.4, 0.075), (0.55, 0.55, 0.15), wall)
        cp.beam(p, (x, -6.4, 3.0), (x * 0.55, -6.4, 3.84), 0.08, 0.08, roof, facet=True)
        hd.oblock(p, Matrix(), (sx * 0.11, yt, zc - 0.12), (0.03, 0.42, 0.22), roof, facet=True)
    pr.i_beam(p, (-1.95, -6.4, 3.99), (1.95, -6.4, 3.99), roof, h=0.3, f=0.2)
    hd.oblock(p, Matrix(), (0.0, yt, zc - 0.27), (0.26, 0.42, 0.06), roof, facet=True)
    hd.oblock(p, Matrix(), (0.0, yt, zc - 0.52), (0.24, 0.3, 0.4), roof)
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.16, 0.05), (0.0, 0.05)], roof, 12, matrix=dk.axis((0.14, yt, zc - 0.52), (1, 0, 0)), soft=False)
    for dy, z in ((-0.13, 1.35), (0.13, 1.5)):
        ft.tube(p, (0.2, yt + dy, zc - 0.55), (0.2, yt + dy, z), 0.008, roof, 4, soft=False)
    ft.tube(p, (0.0, yt, zc - 0.72), (0.0, yt, 2.55), 0.014, roof, 4, soft=False)
    ft.lathe(p, [(0.0, 0.0), (0.07, 0.0), (0.06, 0.14), (0.0, 0.16)], roof, 8, center=(0.0, yt, 2.4), soft=True)
    dk.ring(p, (0.0, yt, 2.28), (1, 0, 0), 0.08, 0.022, roof, 10, 5, arc=(math.radians(-200), math.radians(60)))
    # 吊钩上用链索兜着一段待加工的工字钢。
    for sx in (-1, 1):
        ft.tube(p, (0.0, yt, 2.22), (sx * 0.62, yt, 1.84), 0.012, roof, 4, soft=False)
    pr.i_beam(p, (-0.95, yt, 1.76), (0.95, yt, 1.76), roof, h=0.16, f=0.1)
    # 小门：铁皮门罩 + 斜撑 + 壁灯；门旁气瓶（焊割用）与护柱。
    hd.oblock(p, ft.place((-2.65, YF - 0.42, 2.74), 0.0, 0.0, 0.22), (0, 0, 0), (1.5, 0.86, 0.05), roof)
    for sx in (-0.62, 0.62):
        cp.beam(p, (-2.65 + sx, YF - 0.02, 2.3), (-2.65 + sx, YF - 0.72, 2.64), 0.04, 0.04, roof, facet=True)
    fx.wall_lamp(p, mw, -2.65 + ox, 3.3, roof)
    for x in (-3.55, -3.82):
        cp.gas_cylinder(p, (x, YF - 0.45, 0.0), roof)
    ft.tube(p, (-3.95, YF - 0.33, 1.15), (-3.4, YF - 0.33, 1.15), 0.01, roof, 4, soft=False)
    for x in (-1.85, 1.85):
        cp.bollard(p, (x, YF - 0.45, 0.0), wall, roof)
    fx.sign_blank(p, mw, ox, 5.05, 2.2, 0.62, wood, roof)
    pr.cog_sign(p, mw, ox, 5.05, 0.17, roof, standoff=0.15)
    # 右侧雨棚下钳工台；墙上天轴皮带轮经平皮带带动台上砂轮机。
    pr.workbench(p, (4.3, YF - 0.68, 0.0), 0.0, 1.9, wood, roof)
    pulley = pr.grinder(p, (4.95, YF - 0.73, 0.92), roof, (0.0, 1.0))
    top = Vector((4.95, pulley.y, 3.3))
    ft.tube(p, (4.95, YF + 0.05, 3.3), (4.95, pulley.y - 0.08, 3.3), 0.035, roof, 8, soft=False)
    hd.oblock(p, Matrix(), (4.95, YF - 0.08, 3.3), (0.22, 0.16, 0.32), roof)
    ft.lathe(p, [(0.0, -0.035), (0.24, -0.035), (0.22, 0.0), (0.24, 0.035), (0.0, 0.035)], roof, 16, matrix=dk.axis(top, (0, 1, 0)), soft=False)
    for sx in (-1, 1):
        pr.belt(p, pulley + Vector((sx * 0.08, 0, 0)), top + Vector((sx * 0.24, 0, 0)), wood, (0, 1, 0))
    d = Vector((0.0, -1.6, -0.65)).normalized()
    nrm = Vector((-1.0, 0.0, 0.0)).cross(d)
    o = Vector((4.33, YF - 0.02, 3.85))
    dk.sheet(p, Matrix(((-1, d.x, nrm.x, o.x), (0, d.y, nrm.y, o.y), (0, d.z, nrm.z, o.z), (0, 0, 0, 1))), 2.05, 1.75, roof, pitch=0.2)
    hd.oblock(p, Matrix(), (4.33, YF - 0.05, 3.78), (2.1, 0.1, 0.12), wood)
    for x in (3.4, 5.25):
        cp.beam(p, (x, -5.45, 0.0), (x, -5.45, 3.22), 0.1, 0.1, wood)
    cp.beam(p, (3.3, -5.45, 3.24), (5.35, -5.45, 3.24), 0.1, 0.12, wood)
    cp.hanging_lamp(p, 4.3, -4.95, 3.42, 0.3, roof)
    pr.handcart(p, (-3.6, -6.0, 0.0), 0.35, wood, roof)
    pr.skip_bin(p, (5.3, -6.5, 0.0), 0.1, roof, wall, rng)
    # 门内可见：车床与吊灯。
    pr.lathe_machine(p, (0.75, -2.3, 0.2), 0.0, roof)
    cp.hanging_lamp(p, 0.0, -2.6, zc - 0.15, 1.0, roof)
    p.socket("socket.door", (0.0, YF - 1.4, 0.0))


# ---------------------------------------------------------------------------
# 西侧：锻炉烟囱、煤箱、淬火桶、悬臂料架与雨棚
# ---------------------------------------------------------------------------

def _west(p, rng: random.Random):
    wall, roof, wood = p.wall, p.roof, p.trim
    cx, cy = -5.87, 3.85
    hd.oblock(p, Matrix(), (-5.92, cy, 1.2), (1.2, 1.3, 2.4), wall)
    dk.frustum(p, (-5.92, cy), (1.2, 1.3), (1.04, 1.04), 2.4, 2.85, wall)
    fx.chimney_hd(p, cx, cy, 2.8, 9.6, 1.04, wall, roof, pots=1)
    for z in (5.2, 7.4):
        hd.oblock(p, Matrix(), (cx, cy, z), (1.1, 1.1, 0.07), roof, facet=True)
    ft.tube(p, (cx + 0.3, cy + 0.3, 8.2), (X0 + 0.2, YB - 0.2, TOP + 0.18), 0.025, roof, 5, soft=False)
    hd.oblock(p, Matrix(), (-6.54, cy, 0.55), (0.06, 0.6, 0.5), roof)
    p.socket("socket.smoke.0", (cx, cy, 10.25))
    bx, by = -6.88, 2.5
    for x, y, sx, sy, h in ((bx, by + 0.55, 0.6, 0.05, 0.7), (bx, by - 0.55, 0.6, 0.05, 0.45), (bx - 0.28, by, 0.05, 1.1, 0.7),
                            (bx + 0.28, by, 0.05, 1.1, 0.7)):
        hd.oblock(p, Matrix(), (x, y, h / 2), (sx, sy, h), wood, facet=True)
    hd.oblock(p, Matrix(), (bx, by, 0.2), (0.52, 1.05, 0.4), roof, facet=True)
    dk.rubble(p, (bx, by, 0.0), 0.35, roof, rng, count=6, size=(0.14, 0.24), flat=0.6, z=0.42)
    cp.barrel(p, (-6.85, 1.45, 0.0), 0.3, 0.85, wood, roof)
    # 悬臂料架：三根立柱 + 三层上翘悬臂；下层木料、中层钢管、上层扁钢与小工字钢；顶上铁皮雨棚。
    xc, ys = X0 - 0.25, (-3.4, -1.45, 0.5)
    for y in ys:
        cp.beam(p, (xc, y, 0.0), (xc, y, 3.46), 0.14, 0.16, roof)
        hd.oblock(p, Matrix(), (xc - 0.55, y, 0.06), (1.3, 0.14, 0.12), roof)
        for z in (0.75, 1.5, 2.25):
            cp.beam(p, (xc - 0.05, y, z), (xc - 1.35, y, z + 0.08), 0.08, 0.1, roof, facet=True)
            hd.oblock(p, Matrix(), (xc - 1.33, y, z + 0.18), (0.04, 0.08, 0.14), roof, facet=True)
        cp.beam(p, (X0, y, 3.56), (-7.12, y, 3.26), 0.08, 0.12, wood)
    for i in range(5):
        x = xc - 0.2 - i * 0.22
        hd.oblock(p, Matrix(), (x, -1.45, 0.86 + 0.012 * i), (0.2, 4.6, 0.05), wood, facet=True)
        if i < 4:
            hd.oblock(p, Matrix(), (x - 0.1, -1.55 + 0.1 * (i % 2), 0.92 + 0.012 * i), (0.2, 4.3, 0.06), wood, facet=True)
    for i in range(6):
        r = 0.045 + 0.015 * (i % 3)
        x = xc - 0.2 - i * 0.19
        ft.tube(p, (x, -3.8 + 0.1 * (i % 2), 1.6 + r + 0.01 * i), (x, 0.85 - 0.15 * (i % 3), 1.6 + r + 0.01 * i), r, roof, 8, soft=False)
    for i in range(3):
        hd.oblock(p, Matrix(), (xc - 0.25 - i * 0.2, -1.45, 2.36 + 0.01 * i), (0.14, 4.4, 0.03), roof, facet=True)
    pr.i_beam(p, (xc - 1.0, -3.6, 2.42), (xc - 1.0, 0.7, 2.42), roof, h=0.12, f=0.08)
    hd.oblock(p, Matrix(), (X0 - 0.05, -1.45, 3.58), (0.1, 4.9, 0.14), wood)
    d = Vector((-1.75, 0.0, -0.3)).normalized()
    nrm = Vector((0.0, 1.0, 0.0)).cross(d)
    o = Vector((X0 - 0.02, -1.45, 3.66))
    dk.sheet(p, Matrix(((0, d.x, nrm.x, o.x), (1, 0, 0, o.y), (0, d.z, nrm.z, o.z), (0, 0, 0, 1))), 4.8, 1.78, roof, pitch=0.22)


# ---------------------------------------------------------------------------
# 东侧：搭接板工具棚
# ---------------------------------------------------------------------------

def _east(p):
    wall, roof, wood = p.wall, p.roof, p.trim
    x0, x1, y0, y1, zh, zl = X1, 6.95, -1.0, 3.4, 3.25, 2.55
    for y, sgn in ((y0, -1), (y1, 1)):
        yy = y - sgn * 0.03
        hd.faces_hexa(p, [(x0, yy - 0.02, 0.0), (x1, yy - 0.02, 0.0), (x0, yy + 0.02, 0.0), (x1, yy + 0.02, 0.0),
                          (x0, yy - 0.02, zh), (x1, yy - 0.02, zl), (x0, yy + 0.02, zh), (x1, yy + 0.02, zl)], wood)
        hd.oblock(p, Matrix(), ((x0 + x1) / 2, y - sgn * 0.02, 0.12), (x1 - x0, 0.3, 0.24), wall)
    hd.oblock(p, Matrix(), (x1 - 0.03, (y0 + y1) / 2, zl / 2), (0.04, y1 - y0, zl), wood)
    hd.oblock(p, Matrix(), (x1 + 0.02, (y0 + y1) / 2, 0.12), (0.3, y1 - y0, 0.24), wall)
    mf, me, mb = hd.wall_frame((x0, y0), (x1, y0)), hd.wall_frame((x1, y0), (x1, y1)), hd.wall_frame((x1, y1), (x0, y1))
    fx.clapboard(p, mf, 0.05, 1.65, 0.24, 2.45, wood, board=0.22, holes=[(0.45, 1.35, 0.0, 2.08)])
    fx.clapboard(p, me, 0.05, 4.35, 0.24, 2.45, wood, board=0.22, holes=[(2.55, 3.45, 1.15, 1.95)])
    fx.clapboard(p, mb, 0.05, 1.65, 0.24, 2.45, wood, board=0.22)
    for x, y in ((x1 - 0.05, y0 + 0.05), (x1 - 0.05, y1 - 0.05), (x0 + 0.06, y0 + 0.05), (x0 + 0.06, y1 - 0.05)):
        cp.beam(p, (x, y, 0.0), (x, y, zh - (x - x0) * (zh - zl) / (x1 - x0)), 0.12, 0.12, wood)
    hd.oblock(p, mf, (0.9, 0.04, 1.03), (0.86, 0.05, 2.02), wood)
    for z in (0.3, 1.03, 1.76):
        hd.oblock(p, mf, (0.9, 0.08, z), (0.8, 0.03, 0.14), wood, facet=True)
        hd.oblock(p, mf, (0.66, 0.1, z), (0.34, 0.02, 0.05), roof, facet=True)
    cp.beam(p, mf @ Vector((0.6, 0.08, 0.35)), mf @ Vector((1.2, 0.08, 1.0)), 0.12, 0.03, wood, facet=True, up=(0, -1, 0))
    wk.glaze(p, [me @ Vector(q) for q in ((2.6, 0.02, 1.2), (3.4, 0.02, 1.2), (3.4, 0.02, 1.9), (2.6, 0.02, 1.9))], wood, 2, 2, (1, 0, 0),
             bar=0.035, rim=0.06)
    hd.oblock(p, me, (3.0, 0.07, 1.14), (0.95, 0.12, 0.06), wood, facet=True)
    hd.oblock(p, Matrix(), (x0 + 0.05, (y0 + y1) / 2, zh), (0.1, y1 - y0 + 0.2, 0.14), wood)
    run = Vector((x1 + 0.18 - x0, 0.0, -(zh - zl) - 0.18 * (zh - zl) / (x1 - x0)))
    d = run.normalized()
    nrm = Vector((-d.z, 0.0, d.x))
    for y in (y0 + 0.1, (y0 + y1) / 2, y1 - 0.1):
        cp.beam(p, (x0 + 0.05, y, zh + 0.03), Vector((x0 + 0.05, y, zh + 0.03)) + d * (run.length - 0.08), 0.08, 0.1, wood, facet=True)
    o = Vector((x0 + 0.02, (y0 + y1) / 2, zh + 0.1))
    dk.sheet(p, Matrix(((0, d.x, nrm.x, o.x), (-1, 0, 0, o.y), (0, d.z, nrm.z, o.z), (0, 0, 0, 1))), y1 - y0 + 0.2, run.length, roof,
             pitch=0.22)
    for x, y in ((6.55, -1.5), (6.9, -2.05)):
        dk.drum(p, (x, y, 0.0), roof)


# ---------------------------------------------------------------------------
# 背面：柴垛、油桶、废料堆、木箱、后门灯
# ---------------------------------------------------------------------------

def _back(p, rng: random.Random):
    wall, roof, wood = p.wall, p.roof, p.trim
    for x in (-4.1, -2.3):
        hd.oblock(p, Matrix(), (x, 6.3, 0.04), (0.14, 1.3, 0.08), wood, facet=True)
    dk.log_stack(p, (-3.2, 6.3, 0.1), math.pi / 2, 2.4, 3, 4, 0.13, wood, rng)
    for x, y in ((2.6, 5.75), (3.25, 5.85), (2.9, 6.4)):
        cp.barrel(p, (x, y, 0.0), 0.3, 0.9, wood, roof)
    dk.rubble(p, (4.4, 6.4, 0.0), 0.6, roof, rng, count=7, size=(0.2, 0.42), flat=0.5, z=0.18)
    for k in range(4):
        a = rng.uniform(0, math.pi)
        q = Vector((4.4 + rng.uniform(-0.4, 0.4), 6.4 + rng.uniform(-0.3, 0.3), 0.25))
        ft.tube(p, q, q + Vector((math.cos(a) * 1.0, math.sin(a) * 0.6, rng.uniform(0.15, 0.4))), rng.uniform(0.03, 0.05), roof, 6,
                soft=False)
    cp.crate(p, (-0.9, 5.6, 0.0), (0.7, 0.5, 0.45), 0.1, wood)
    cp.crate(p, (-0.85, 5.62, 0.45), (0.6, 0.45, 0.4), -0.12, wood)
    cp.crate(p, (-1.65, 5.7, 0.0), (0.6, 0.5, 0.4), 0.3, wood)
    fx.wall_lamp(p, hd.wall_frame((X1, YB), (X0, YB)), X1 + 0.35, 2.9, roof)
