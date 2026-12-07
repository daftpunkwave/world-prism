"""居所（HD）：全城最多的建筑（约 140 栋）。a 型抹灰砖石小屋（38° 石板瓦双坡、石板勒脚与隅石、板窗、砖烟囱、
十字山墙门斗），b 型搭接板木屋（28° 瓦楞铁皮山墙朝前、侧边封闭门廊、保温炉管，见 buildings_hd_housing_b）。

核心职责：housing(variant, tier) 按类型与等级拼装居所并收尾；二级是“这家人把房子扩了”——a 型加一翼（L 形平面）
          与西侧单坡工棚、第二根烟囱；b 型加盖二层（悬挑、竖向贴板）、外挂楼梯与平台、东侧铁皮工棚。
          共同的过冬叙事：门斗/封闭门廊、柴垛、落水管接雨水桶、檐沟、晾衣绳、门边壁灯、保温炉管、雪铲与煤桶。
交互契约：返回 kit_hd.finish_hd 的 (对象, 挂点)；对象名 bld.housing-<a|b>.t<tier>.lod0；材质槽 wall/roof/trim；
          挂点 socket.smoke.0（主烟囱口）、socket.smoke.1/2（次烟囱/炉管口）、socket.door（主入口前地面）；
          构建后整体平移使包围盒水平居中（轴心 = 底面中心），−Y 为正面。
约束与禁忌：占地 ≤ 14.5×6.5（含门廊、台阶、晾衣绳与杂物）；面数 t1 ≤ 11000、t2 ≤ 16000；不整体放大一级做二级；
          不写文字；雪/湿/锈/烟熏由着色器驱动；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_kit as ft
import kit_hd as hd
import kit_hd_fixtures as fx
import buildings_hd_housing_props as pr
from buildings_hd_housing_parts import (Hole, Style, at, bbox, door, faceted, fbox, gable_roof, gutter_run, downpipe,
                                        pierced_wall, shed_roof, slanted, slate, window)

W, D, T, PL, H = 8.4, 4.2, 0.4, 0.45, 3.0
TOP = PL + H
PITCH, OV, RT = 38.0, 0.35, 0.16
VX, VW, VD, VTOP = 0.0, 2.0, 1.1, 2.8
HW, HD = W / 2, D / 2


def housing(variant: str = "a", tier: int = 1):
    """居所入口：登记材质、拼装、水平居中并收尾。"""
    if variant == "a":
        names = hd.materials("housing-a", ("wall", "trim.architecture.plaster", (0.74, 0.71, 0.65), 2.5),
                             ("roof", "trim.architecture.roof-slate", (0.5, 0.53, 0.58), 2.0),
                             ("trim", "trim.wood.planks", (0.5, 0.42, 0.34), 1.5))
    else:
        names = hd.materials("housing-b", ("wall", "trim.wood.planks", (0.6, 0.47, 0.4), 1.6),
                             ("roof", "trim.metal.corrugated", (0.56, 0.53, 0.49), 2.0, 1.0),
                             ("trim", "trim.architecture.concrete", (0.64, 0.63, 0.6), 2.5))
    p = hd.new_piece(f"bld.housing-{variant}.t{tier}.lod0", names)
    rng = random.Random(4100 + tier * 7 + (0 if variant == "a" else 50))
    if variant == "a":
        build_a(p, tier, rng)
    else:
        import buildings_hd_housing_b as hb
        hb.build_b(p, tier, rng)
    _center(p)
    return hd.finish_hd(p)


def _center(p) -> None:
    xs = [v.co.x for v in p.bm.verts]
    ys = [v.co.y for v in p.bm.verts]
    p.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0.0)))


# ---------------------------------------------------------------------------
# a 型：抹灰砖石小屋
# ---------------------------------------------------------------------------

def build_a(p, tier: int, rng) -> None:
    wall, roof, trim = p.wall, p.roof, p.trim
    st = Style(frame=trim, sill=roof, leaf=trim, surround=wall, recess=0.15, keystone=True, extra={"metal": roof})
    _shell_a(p, tier, st, rng)
    _vestibule_a(p, st, rng)
    r = gable_roof(p, W, D, TOP, PITCH, OV, RT, roof, trim, wall, ridge=roof, cap_pieces=10,
                   fascia_cuts=(((VX - VW / 2 - 0.3, VX + VW / 2 + 0.3),), ()))
    slate(p, r.slopes, roof, rng)
    _gables_a(p, r, tier)
    cx = HW - 0.62
    fx.chimney_hd(p, cx, 0.0, TOP - 0.3, r.top_z + 0.95, 0.72, wall, roof, pots=2)
    p.socket("socket.smoke.0", (cx, 0.0, r.top_z + 0.95 + 0.6))
    a = math.radians(PITCH)
    zs = lambda y: TOP + (HD - abs(y)) * math.tan(a) + RT / math.cos(a) + 0.035
    ly0, ly1 = -(HD + OV - 0.3), -0.5
    pr.roof_ladder(p, (cx - 0.75, ly0, zs(ly0)), (cx - 0.75, ly1, zs(ly1)), (0, -math.sin(a), math.cos(a)), trim)
    _rainwater_a(p, r, tier)
    _back_stove_a(p, r)
    if tier == 1:
        _woodshed_a(p, rng)
        _yard_a1(p, rng)
    else:
        _wing_a(p, st, rng)
        _workshop_a(p, st, rng)
        _yard_a2(p, rng)


def _shell_a(p, tier: int, st: Style, rng) -> None:
    wall, roof = p.wall, p.roof
    sill, wh, ww = PL + 0.85, 1.4, 1.0
    front = hd.wall_frame((-HW, -HD), (HW, -HD))
    holes = [Hole(HW - 2.7, ww, sill, wh, shutters=2), Hole(HW + 2.7, ww, sill, wh, shutters=2 if tier == 1 else 1, box=True)]
    pierced_wall(p, front, W, TOP, T, holes, wall)
    for h in holes:
        window(p, front, h, st, rng)
    east = hd.wall_frame((HW, -HD + T), (HW, HD - T))
    holes = [Hole(D / 2 - T, ww, sill, wh, shutters=2)] if tier == 1 else []
    pierced_wall(p, east, D - 2 * T, TOP, T, holes, wall)
    for h in holes:
        window(p, east, h, st, rng)
    back = hd.wall_frame((HW, HD), (-HW, HD))
    holes = [Hole(HW - 2.2, ww, sill, wh, "boarded"), Hole(HW + 2.2, ww, sill, wh, shutters=1)]
    pierced_wall(p, back, W, TOP, T, holes, wall)
    for h in holes:
        window(p, back, h, st, rng)
    west = hd.wall_frame((-HW, HD - T), (-HW, -HD + T))
    pierced_wall(p, west, D - 2 * T, TOP, T, [], wall)
    outline = hd.outline_rect(W, D)
    hd.band(p, outline, hd.plinth_profile(PL, 0.1), roof)
    hd.band(p, outline, hd.string_profile(0.22, 0.09), wall, z=TOP - 0.3)
    with faceted(p):
        for c, a, b in (((-HW, -HD), (1, 0), (0, 1)), ((HW, -HD), (-1, 0), (0, 1)), ((HW, HD), (-1, 0), (0, -1)),
                        ((-HW, HD), (1, 0), (0, -1))):
            fx.quoins(p, c, a, b, PL, TOP - 0.3, roof)


def _vestibule_a(p, st: Style, rng) -> None:
    """门斗：正面开门的小砌体间，十字山墙小坡顶插入主屋檐；门前两级台阶、雪铲、煤桶。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    x0, x1, yf = VX - VW / 2, VX + VW / 2, -HD - VD
    t = 0.3
    m = hd.wall_frame((x0, yf), (x1, yf))
    dh = Hole(VW / 2, 0.95, PL, 2.05, "door")
    pierced_wall(p, m, VW, VTOP, t, [dh], wall)
    door(p, m, dh, st)
    pr.lamp(p, m, VW / 2, 2.98, roof, reach=0.28)
    pierced_wall(p, hd.wall_frame((x0, -HD), (x0, yf + t)), VD - t, VTOP, t, [], wall)
    me = hd.wall_frame((x1, yf + t), (x1, -HD))
    sh = Hole((VD - t) / 2, 0.42, PL + 0.95, 0.7)
    pierced_wall(p, me, VD - t, VTOP, t, [sh], wall)
    window(p, me, sh, Style(frame=trim, sill=roof, leaf=trim, surround=None, recess=0.1))
    path = [(x0, -HD + 0.02), (x0, yf), (x1, yf), (x1, -HD + 0.02)]
    hd.band(p, path, hd.plinth_profile(PL, 0.1), roof, closed=False)
    hd.band(p, path, hd.string_profile(0.18, 0.07), wall, closed=False, z=VTOP - 0.26)
    with faceted(p):
        fx.quoins(p, (x0, yf), (1, 0), (0, 1), PL, VTOP - 0.26, roof, course=0.3, long=0.44, short=0.26)
        fx.quoins(p, (x1, yf), (-1, 0), (0, 1), PL, VTOP - 0.26, roof, course=0.3, long=0.44, short=0.26)
    vr = gable_roof(p, VD, VW, VTOP, PITCH, 0.2, 0.14, roof, trim, wall, ridge=roof, origin=(VX, -HD - VD / 2),
                    yaw=math.pi / 2, ends=(True, False), barge=(True, False), cap_pieces=3, gable_t=t)
    slate(p, vr.slopes, roof, rng, course=0.28)
    bbox(p, Matrix(), (VX, yf - 0.09, PL / 2), (1.2, 0.18, PL), roof)
    bbox(p, Matrix(), (VX, yf - 0.18, 0.11), (1.4, 0.36, 0.22), roof)
    pr.shovel(p, x0 + 0.3, yf - 0.32, 0.15, trim, roof)
    pr.scuttle(p, x1 - 0.28, yf - 0.28, roof)
    p.socket("socket.door", (VX, yf - 0.7, 0.0))


def _gables_a(p, r, tier: int) -> None:
    """山墙通风百叶（冷屋面通风，防冰坝）。"""
    with faceted(p):
        for start, end in (((HW, -HD), (HW, HD)), ((-HW, HD), (-HW, -HD))):
            fx.louver(p, hd.wall_frame(start, end), HD, TOP + 0.75, 0.62, 0.5, p.trim)


def _rainwater_a(p, r, tier: int) -> None:
    """前后檐沟；前檐在门斗处断开分两段，各接一根落水管（右段落进雨水桶）；后檐一根落水管。"""
    roof, trim = p.roof, p.trim
    a = math.radians(PITCH)
    gy = HD + OV + math.sin(a) * RT + 0.04 + 0.085
    gz = r.eave_z - 0.03
    edge = HW + OV - 0.05
    gutter_run(p, (-edge, -gy, gz), (VX - VW / 2 - 0.35, -gy, gz), roof)
    right_end = edge if tier == 1 else HW - 0.15
    gutter_run(p, (VX + VW / 2 + 0.35, -gy, gz), (right_end, -gy, gz), roof)
    gutter_run(p, (-edge, gy, gz), (edge, gy, gz), roof)
    downpipe(p, (-HW + 0.3, -gy, gz - 0.05), (-HW + 0.3, -HD), 0.0, (0, -1), roof, splash=roof)
    downpipe(p, (HW - 0.25, -gy, gz - 0.05), (HW - 0.25, -HD), 1.0, (0, -1), roof)
    pr.rain_barrel(p, HW - 0.25, -HD - 0.4, trim, roof, lid=trim)
    downpipe(p, (HW - 0.3, gy, gz - 0.05), (HW - 0.3, HD), 0.0, (0, 1), roof, splash=roof)


def _back_stove_a(p, r) -> None:
    """后墙加装的厨灶炉管：出墙短管 + 弯头 + 贴墙上行、穿檐处包保温套、墙卡与拉线。"""
    roof = p.roof
    x, y = -0.6, HD + 0.24
    ft.tube(p, (x, HD - 0.1, 2.25), (x, y, 2.25), 0.1, roof, 10)
    ft.lathe(p, [(0.0, 2.1), (0.12, 2.1), (0.12, 2.4), (0.0, 2.4)], roof, 10, center=(x, y, 0), soft=False)
    gz = TOP + (HD - (y - 0.75)) * math.tan(math.radians(PITCH)) + 0.2
    mouth = pr.stovepipe(p, x, y, 2.38, 4.75, roof, 0.095, sleeve=(2.95, 3.75),
                         guys=[(x - 0.8, y - 0.75, gz), (x + 0.8, y - 0.75, gz)])
    for z in (2.85, 3.95):
        fbox(p, at(x, HD, z), (0, 0.13, 0), (0.05, 0.26, 0.04), roof)
    p.socket("socket.smoke.1", tuple(mouth + Vector((0, 0, 0.35))))


def _woodshed_a(p, rng) -> None:
    """西山墙柴棚：两根立柱 + 横梁 + 石板单坡；棚下顶墙码放的柴垛，棚外劈柴墩。"""
    roof, trim = p.roof, p.trim
    xo = -HW - 1.05
    for y in (-1.45, 1.55):
        bbox(p, Matrix(), (xo, y, 1.0), (0.12, 0.12, 2.0), trim)
    fbox(p, Matrix(), (xo, 0.05, 2.04), (0.12, 3.2, 0.12), trim)
    m = at(-HW, 0.05, 0.0, math.pi / 2)
    frame, length, sl = shed_roof(p, m, 3.3, 1.1, 2.48, 2.08, 0.08, 0.15, roof, trim, side_overhang=0.12)
    fx.courses(p, frame, length - 0.05, sl - 0.1, roof, course=0.28, lift=0.03, rng=rng)
    pr.woodpile(p, at(-HW - 0.95, -1.3, 0.0, math.pi / 2), 2.7, 1.45, 0.88, trim, rng)
    pr.chopping_block(p, -HW - 1.55, -2.05, trim, roof)


def _yard_a1(p, rng) -> None:
    """一级院落：东侧两根 T 形晾衣杆两条绳、窗下长凳、门斗边木箱。"""
    trim, wall = p.trim, p.wall
    a = pr.tpost(p, HW + 1.9, -1.75, 2.3, 0.9, 0.0, trim)
    b = pr.tpost(p, HW + 1.9, 1.75, 2.3, 0.9, 0.0, trim)
    pr.clothesline(p, a[0], b[0], trim, wall, rng, 4)
    pr.clothesline(p, a[1], b[1], trim, wall, rng, 3, sag=0.18)
    pr.bench(p, -HW + 1.5, -HD - 0.32, 0.0, 1.5, trim)
    pr.crate(p, VX - VW / 2 - 0.45, -HD - 0.42, 0.0, (0.55, 0.45, 0.42), 0.12, trim)


# ---------------------------------------------------------------------------
# a 型二级：东翼（L 形）+ 西侧工棚
# ---------------------------------------------------------------------------

WX0, WX1, WY0, WH = HW, HW + 3.0, -HD - 1.2, PL + 2.7


def _wing_a(p, st: Style, rng) -> None:
    """东翼：前凸 1.2 米的山墙朝前小翼，屋脊低于主脊（看得出是后加的），自带烟囱。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    sill = PL + 0.85
    mf = hd.wall_frame((WX0, WY0), (WX1, WY0))
    hf = Hole(1.5, 1.0, sill, 1.4, box=True)
    pierced_wall(p, mf, WX1 - WX0, WH, T, [hf], wall)
    window(p, mf, hf, st, rng)
    me = hd.wall_frame((WX1, WY0 + T), (WX1, HD - T))
    he = [Hole(1.4, 1.0, sill, 1.4, shutters=1), Hole(3.5, 1.0, sill, 1.4)]
    pierced_wall(p, me, HD - T - WY0 - T, WH, T, he, wall)
    for h in he:
        window(p, me, h, st, rng)
    mb = hd.wall_frame((WX1, HD), (WX0, HD))
    hb = Hole(1.5, 0.8, sill + 0.3, 1.0)
    pierced_wall(p, mb, WX1 - WX0, WH, T, [hb], wall)
    window(p, mb, hb, st, rng)
    pierced_wall(p, hd.wall_frame((WX0, -HD), (WX0, WY0 + T)), -HD - WY0 - T, WH, T, [], wall)
    path = [(WX0, -HD + 0.02), (WX0, WY0), (WX1, WY0), (WX1, HD), (WX0 - 0.02, HD)]
    hd.band(p, path, hd.plinth_profile(PL, 0.1), roof, closed=False)
    hd.band(p, path, hd.string_profile(0.2, 0.08), wall, closed=False, z=WH - 0.28)
    with faceted(p):
        for c, a, b in (((WX0, WY0), (1, 0), (0, 1)), ((WX1, WY0), (-1, 0), (0, 1)), ((WX1, HD), (-1, 0), (0, -1))):
            fx.quoins(p, c, a, b, PL, WH - 0.28, roof)
    span, ly = WX1 - WX0, HD - WY0
    oy = (HD + WY0) / 2
    wr = gable_roof(p, ly, span, WH, PITCH, 0.3, RT, roof, trim, wall, ridge=roof, origin=((WX0 + WX1) / 2, oy), yaw=math.pi / 2,
                    cap_pieces=7, fascia_cuts=((), ((-HD - oy - 0.1, ly / 2 + 0.4),)))
    slate(p, wr.slopes, roof, rng)
    with faceted(p):
        fx.louver(p, mf, 1.5, WH + 0.55, 0.5, 0.4, trim)
    cx, cy = (WX0 + WX1) / 2, WY0 + 1.5
    fx.chimney_hd(p, cx, cy, WH - 0.2, wr.top_z + 0.7, 0.62, wall, roof, pots=1)
    p.socket("socket.smoke.2", (cx, cy, wr.top_z + 0.7 + 0.6))
    a = math.radians(PITCH)
    gx = WX1 + 0.3 + math.sin(a) * RT + 0.04 + 0.085
    gz = wr.eave_z - 0.03
    gutter_run(p, (gx, WY0 - 0.25, gz), (gx, HD + 0.25, gz), roof)
    downpipe(p, (gx, WY0 + 0.3, gz - 0.05), (WX1, WY0 + 0.3), 0.0, (1, 0), roof, splash=roof)


def _workshop_a(p, st: Style, rng) -> None:
    """西侧单坡工棚：竖向木板墙、对开板门、侧窗、石板坡顶与穿顶炉管（铁匠炉/烘干炉）。"""
    roof, trim = p.roof, p.trim
    x0, x1, y0, y1 = -HW - 2.0, -HW, -1.9, 1.9
    zh, zl, t = 3.05, 2.35, 0.16
    wst = Style(frame=trim, sill=trim, leaf=trim, surround=trim, recess=0.06, band=0.1, proud=0.04, drip=True,
                extra={"metal": roof})
    mf = hd.wall_frame((x0, y0), (x1, y0))
    dh = Hole(1.05, 1.5, 0.15, 2.05, "door", light=False)
    pierced_wall(p, mf, x1 - x0, 2.3, t, [dh], trim)
    door(p, mf, dh, wst)
    slanted(p, mf, 0.0, x1 - x0, 2.3, zl + 0.02, zh, -t, 0.0, trim)
    mw = hd.wall_frame((x0, y1), (x0, y0))
    wh = Hole(1.9, 1.0, 1.0, 1.0)
    pierced_wall(p, mw, y1 - y0, zl, t, [wh], trim)
    window(p, mw, wh, wst, rng)
    mb = hd.wall_frame((x1, y1), (x0, y1))
    pierced_wall(p, mb, x1 - x0, 2.3, t, [], trim)
    slanted(p, mb, 0.0, x1 - x0, 2.3, zh, zl + 0.02, -t, 0.0, trim)
    for m, length, top in ((mf, x1 - x0, None), (mw, y1 - y0, zl), (mb, x1 - x0, None)):
        for k in range(1, int(length / 0.42)):
            xk = k * length / int(length / 0.42)
            ztop = top if top is not None else (zl + (zh - zl) * (xk / length if m is mf else 1 - xk / length))
            if m is mf and abs(xk - 1.05) < 0.95:
                continue
            if m is mw and abs(xk - 1.9) < 0.65:
                fbox(p, m, (xk, 0.015, 0.45), (0.06, 0.03, 0.7), trim)
                continue
            fbox(p, m, (xk, 0.015, ztop / 2 + 0.1), (0.06, 0.03, ztop - 0.2), trim)
    hd.band(p, [(x1, y1), (x0, y1), (x0, y0), (x1, y0)], [(-0.05, 0.0), (0.08, 0.0), (0.08, 0.22), (0.02, 0.28), (-0.05, 0.28)],
            roof, closed=False)
    frame, length, sl = shed_roof(p, at(x1, 0.0, 0.0, math.pi / 2), y1 - y0, x1 - x0, zh + 0.02, zl + 0.02, 0.1, 0.2, roof, trim)
    fx.courses(p, frame, length - 0.05, sl - 0.1, roof, course=0.3, lift=0.03, rng=rng)
    px, py = x0 + 0.75, 1.0
    rz = zh + 0.02 - (zh - zl) * (x1 - px) / (x1 - x0) + 0.12
    flash = at(px, py, rz) @ Matrix.Rotation(-math.atan2(zh - zl, x1 - x0), 4, "Y")
    mouth = pr.stovepipe(p, px, py, rz - 0.2, 4.7, roof, 0.09, sleeve=(rz + 0.05, rz + 0.7), flashing=flash)
    p.socket("socket.smoke.3", tuple(mouth + Vector((0, 0, 0.35))))
    pr.crate(p, x0 + 0.5, y0 - 0.45, 0.0, (0.6, 0.5, 0.45), -0.1, trim)
    pr.sack(p, x0 + 0.45, y0 - 0.5, 0.45, 0.3, trim)


def _yard_a2(p, rng) -> None:
    """二级院落：柴垛移到后檐下；门斗与东翼之间朝中继炉的暖院里拉晾衣绳；长凳与木箱。"""
    trim, wall = p.trim, p.wall
    pr.woodpile(p, at(-HW + 0.5, HD + 0.55, 0.0), 2.6, 1.15, 0.5, trim, rng)
    pr.chopping_block(p, 0.6, HD + 0.42, trim, p.roof)
    ya = -HD - 0.75
    for x in (VX + VW / 2 + 0.02, WX0 - 0.02):
        fbox(p, Matrix(), (x + (0.06 if x < 1 else -0.06), ya, 2.2), (0.12, 0.03, 0.03), trim)
    pr.clothesline(p, (VX + VW / 2 + 0.1, ya, 2.2), (WX0 - 0.1, ya, 2.2), trim, wall, rng, 4, sag=0.2)
    pr.bench(p, -HW + 1.5, -HD - 0.32, 0.0, 1.5, trim)
    pr.crate(p, VX - VW / 2 - 0.45, -HD - 0.42, 0.0, (0.55, 0.45, 0.42), 0.12, trim)
