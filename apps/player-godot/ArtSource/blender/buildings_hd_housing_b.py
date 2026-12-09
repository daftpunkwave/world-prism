"""居所（HD）b 型：搭接板木屋——山墙朝前的 28° 瓦楞铁皮双坡、混凝土勒脚、角板与木贴脸、西侧封闭门廊（玻璃窗带 + 旧钢门）、
穿顶保温炉管；二级加盖悬挑二层（竖向贴板）、正面外挂楼梯与平台雨棚、东侧铁皮工棚。

核心职责：build_b(p, tier, rng) 把 b 型几何写入 Piece（由 buildings_hd_housing.housing 收尾与居中）。
交互契约：材质槽 wall=木板（墙、贴脸、封檐）、roof=瓦楞铁皮（屋面、补丁、炉管、落水、钢门）、trim=混凝土（勒脚、台阶）；
          挂点 socket.smoke.0（主炉管口）、socket.smoke.1（工棚炉管口，二级）、socket.door（门廊门前地面）；−Y 为正面。
约束与禁忌：占地 ≤ 14.5×6.5；面数 t1 ≤ 11000、t2 ≤ 16000；二级不放大一级；不写文字；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
import kit_hd_fixtures as fx
import buildings_hd_housing_props as pr
from buildings_hd_housing_parts import (Hole, Style, at, bbox, corrugated, door, downpipe, fbox, gable_roof, gutter_run, patch,
                                        pierced_wall, shed_roof, siding, slanted, window)

BW, BD, BT, BPL = 6.0, 4.4, 0.16, 0.4
TOP1, TOP2, JY = 3.2, 5.8, 0.12
PITCH, OV, RT = 28.0, 0.35, 0.12
HW, HD = BW / 2, BD / 2
TA = math.tan(math.radians(PITCH))
RISE = HW * TA
PX0, PX1, PY0, PY1, PZL, PZH = -5.0, -HW, -HD, 0.6, 2.4, 2.85


def build_b(p, tier: int, rng) -> None:
    wall, roof = p.wall, p.roof
    st = Style(frame=wall, sill=wall, leaf=wall, surround=wall, recess=0.06, band=0.1, proud=0.05, drip=True, extra={"metal": roof})
    _ground_b(p, tier, st, rng)
    top, half_d = (TOP1, HD) if tier == 1 else (TOP2, HD + JY)
    if tier == 2:
        _upper_b(p, st, rng)
    r = gable_roof(p, 2 * half_d, BW, top, PITCH, OV, RT, roof, wall, wall, ridge=roof, yaw=math.pi / 2, gable_t=BT, cap_pieces=1)
    for frame, length, slope in r.slopes:
        corrugated(p, frame, length - 0.02, slope - 0.05, roof, rng)
    f0, f1 = r.slopes[0][0], r.slopes[1][0]
    patch(p, f0, 0.9, 1.1, 1.0, 0.8, roof, 0.06, lift=0.06)
    patch(p, f1, -1.3, 0.8, 0.9, 1.1, roof, -0.05, lift=0.06)
    _gables_b(p, st, tier, top, half_d)
    _porch_b(p, st, rng)
    _rain_b(p, r, top, half_d, tier)
    sx, sy = 1.15, 0.7
    rz = top + RISE - sx * TA + RT / math.cos(math.radians(PITCH)) + 0.04
    flash = at(sx, sy, rz) @ Matrix.Rotation(math.radians(PITCH), 4, "Y")
    gz = lambda x: top + RISE - abs(x) * TA + 0.2
    mouth = pr.stovepipe(p, sx, sy, rz - 0.25, top + RISE + 1.35, roof, 0.1, sleeve=(rz + 0.05, rz + 0.85), flashing=flash,
                         guys=[(0.2, sy - 1.0, gz(0.2)), (0.2, sy + 1.0, gz(0.2)), (2.1, sy, gz(2.1))])
    p.socket("socket.smoke.0", tuple(mouth + Vector((0, 0, 0.35))))
    ca, sa = math.cos(math.radians(PITCH)), math.sin(math.radians(PITCH))
    zs = lambda x: top + RISE - abs(x) * TA + RT / ca + 0.046
    lx0, lx1 = HW + OV - 0.3, sx + 0.45
    pr.roof_ladder(p, (lx0, 0.2, zs(lx0)), (lx1, 0.2, zs(lx1)), (sa, 0, ca), wall)
    gx, ys = HW + OV - 0.45, half_d + OV - 0.15
    pr.snow_guard(p, (gx, -ys, zs(gx)), (gx, ys, zs(gx)), (sa, 0, ca), roof)
    pr.snow_guard(p, (-gx, -ys, zs(gx)), (-gx, ys, zs(gx)), (-sa, 0, ca), roof)
    if tier == 1:
        _yard_b1(p, rng)
    else:
        _stair_b(p, rng)
        _workshop_b(p, st, rng)
        _yard_b2(p, rng)


def _holes_cut(holes, st: Style):
    """贴脸外扩后的板墙开洞范围。"""
    b = st.band
    return [(h.x - h.w / 2 - b, h.x + h.w / 2 + b, h.sill - (0.1 if h.kind != "door" else 0.0), h.sill + h.h + b + 0.06) for h in holes]


def _clad_wall(p, m, length: float, height: float, holes, st: Style, rng, z0: float = BPL + 0.02, z1: float | None = None) -> None:
    pierced_wall(p, m, length, height, BT, holes, p.wall, facet=True)
    for h in holes:
        (door if h.kind == "door" else window)(p, m, h, st, *(() if h.kind == "door" else (rng,)))
    siding(p, m, 0.0, length, z0, z1 if z1 is not None else height - 0.02, p.wall, holes=_holes_cut(holes, st))


def _corner_boards(p, corners, z0: float, z1: float) -> None:
    """角板：每个外角两块竖板压住搭接板端头。"""
    for (cx, cy), (sx, sy) in corners:
        fbox(p, Matrix(), (cx - sx * 0.07, cy + sy * 0.03, (z0 + z1) / 2), (0.14, 0.06, z1 - z0), p.wall)
        fbox(p, Matrix(), (cx + sx * 0.03, cy - sy * 0.04, (z0 + z1) / 2), (0.06, 0.2, z1 - z0), p.wall)


def _ground_b(p, tier: int, st: Style, rng) -> None:
    wall, roof, trim = p.wall, p.roof, p.trim
    sill, wh, ww = BPL + 0.85, 1.35, 1.0
    zt = TOP1 if tier == 1 else TOP1 - 0.1
    mf = hd.wall_frame((-HW, -HD), (HW, -HD))
    _clad_wall(p, mf, BW, TOP1, [Hole(HW - 1.4, ww, sill, wh), Hole(HW + 1.5, ww, sill, wh)], st, rng, z1=zt)
    wp = mf @ Matrix.Translation((0.55, 0.0, 0.85)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    patch(p, wp, 0.0, 0.0, 0.75, 0.6, roof, 0.07, lift=0.035)
    me = hd.wall_frame((HW, -HD + BT), (HW, HD - BT))
    _clad_wall(p, me, BD - 2 * BT, TOP1, [Hole(BD / 2 - BT + 0.3, ww, sill + 0.1, wh - 0.1)], st, rng, z1=zt)
    mb = hd.wall_frame((HW, HD), (-HW, HD))
    _clad_wall(p, mb, BW, TOP1, [Hole(HW - 1.4, ww, sill, wh, "boarded"), Hole(HW + 1.4, ww, sill, wh)], st, rng, z1=zt)
    mw = hd.wall_frame((-HW, HD - BT), (-HW, -HD + BT))
    _clad_wall(p, mw, BD - 2 * BT, TOP1, [Hole(0.75, 0.8, sill, 1.1)], st, rng, z1=zt)
    hd.band(p, hd.outline_rect(BW, BD), hd.plinth_profile(BPL, 0.08), trim)
    _corner_boards(p, [((-HW, -HD), (-1, -1)), ((HW, -HD), (1, -1)), ((HW, HD), (1, 1)), ((-HW, HD), (-1, 1))], BPL, zt)
    for m, xs in ((mf, (0.9, 4.7)), (mb, (1.6, 4.4)), (me, (1.0, 3.1))):
        for x in xs:
            fbox(p, m, (x, 0.07, 0.2), (0.36, 0.04, 0.16), trim)
            for k in (-1, 0, 1):
                fbox(p, m, (x + k * 0.09, 0.1, 0.2), (0.025, 0.03, 0.12), roof)
    if tier == 1:
        for m in (mf, mb):
            bbox(p, m, (HW, 0.035, TOP1 - 0.06), (BW + 0.1, 0.07, 0.16), wall)


def _gables_b(p, st: Style, tier: int, top: float, half_d: float) -> None:
    """山墙三角：一级为搭接板 + 阁楼小窗（前）/ 百叶（后）；二级为竖向贴板，开窗/百叶同上。"""
    for sign in (-1, 1):
        y = sign * half_d
        m = hd.wall_frame((-HW, y), (HW, y)) if sign < 0 else hd.wall_frame((HW, y), (-HW, y))
        if sign < 0:
            h = Hole(HW, 0.6, top + 0.22, 0.7)
            gst = Style(frame=p.wall, sill=p.wall, leaf=p.wall, surround=p.wall, recess=-0.03, band=0.08, proud=0.05, drip=True)
            window(p, m, h, gst)
            holes = _holes_cut([h], gst)
        else:
            fx.louver(p, m, HW, top + 0.6, 0.6, 0.45, p.wall)
            holes = [(HW - 0.36, HW + 0.36, top + 0.3, top + 0.9)]
        if tier == 1:
            siding(p, m, 0.0, BW, top - 0.02, top + RISE, p.wall, holes=holes, apex=(HW, top, HW, RISE))
        else:
            _battens(p, m, top - 0.02, top + RISE, holes, apex=True)


def _battens(p, m, z0: float, z1: float, holes, apex: bool = False, length: float = BW, every: float = 0.5) -> None:
    """竖向贴板：芯墙外每 every 米一根压条；apex 时顶端随山墙坡线收。"""
    n = int(length / every)
    for k in range(1, n):
        x = k * length / n
        top = z1 if not apex else z0 + (z1 - z0) * (1 - abs(x - length / 2) / (length / 2)) - 0.08
        if top - z0 < 0.15:
            continue
        spans, cursor = [], z0
        for hx0, hx1, hz0, hz1 in sorted(holes, key=lambda o: o[2]):
            if hx0 - 0.04 < x < hx1 + 0.04 and hz0 < top and hz1 > cursor:
                spans.append((cursor, max(cursor, hz0)))
                cursor = hz1
        spans.append((cursor, top))
        for a, b in spans:
            if b - a > 0.12:
                fbox(p, m, (x, 0.018, (a + b) / 2), (0.07, 0.036, b - a), p.wall)


def _porch_b(p, st: Style, rng) -> None:
    """西侧封闭门廊（挡风雪的缓冲间）：矮墙 + 玻璃窗带、旧钢门、单坡瓦楞顶与檐沟、门边壁灯、台阶、雪铲、煤桶。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    t = 0.12
    zr = 2.36
    pst = Style(frame=wall, sill=wall, leaf=roof, surround=wall, recess=0.05, band=0.08, proud=0.045, drip=True, extra={"metal": roof})
    mf = hd.wall_frame((PX0, PY0), (PX1, PY0))
    dh = Hole(0.78, 0.92, 0.3, 2.0, "door")
    pierced_wall(p, mf, PX1 - PX0, zr, t, [dh], wall, facet=True)
    door(p, mf, dh, pst)
    slanted(p, mf, 0.0, PX1 - PX0, zr - 0.02, PZL, PZH, -t, 0.0, wall, facet=True)
    siding(p, mf, 0.0, PX1 - PX0, 0.32, zr - 0.02, wall, holes=_holes_cut([dh], pst))
    pr.lamp(p, mf, 1.66, 2.0, roof)
    mw = hd.wall_frame((PX0, PY1), (PX0, PY0))
    wins = [Hole(0.75, 0.85, 0.95, 1.1), Hole(2.05, 0.85, 0.95, 1.1)]
    pierced_wall(p, mw, PY1 - PY0, PZL, t, wins, wall, facet=True)
    for h in wins:
        window(p, mw, h, pst, rng)
    siding(p, mw, 0.0, PY1 - PY0, 0.32, PZL - 0.04, wall, holes=_holes_cut(wins, pst))
    mb = hd.wall_frame((PX1, PY1), (PX0, PY1))
    pierced_wall(p, mb, PX1 - PX0, zr, t, [], wall, facet=True)
    slanted(p, mb, 0.0, PX1 - PX0, zr - 0.02, PZH, PZL, -t, 0.0, wall, facet=True)
    siding(p, mb, 0.0, PX1 - PX0, 0.32, zr - 0.02, wall)
    for c, s in (((PX0, PY0), (-1, -1)), ((PX0, PY1), (-1, 1))):
        _corner_boards(p, [(c, s)], 0.3, PZL)
    hd.band(p, [(PX1, PY1), (PX0, PY1), (PX0, PY0), (PX1, PY0)], hd.plinth_profile(0.3, 0.07), trim, closed=False)
    frame, length, sl = shed_roof(p, at(PX1, (PY0 + PY1) / 2, 0.0, math.pi / 2), PY1 - PY0, PX1 - PX0, PZH, PZL, 0.08, 0.22,
                                  roof, wall, side_overhang=0.2)
    corrugated(p, frame, length - 0.02, sl - 0.04, roof, rng, sheet=0.85)
    g = (PZH - PZL) / (PX1 - PX0)
    gx, gz = PX0 - 0.22 - 0.085 - 0.06, PZL - 0.22 * g - 0.02
    gutter_run(p, (gx, PY0 - 0.2, gz), (gx, PY1 + 0.2, gz), roof)
    downpipe(p, (gx, PY1 - 0.1, gz - 0.05), (PX0, PY1 - 0.1), 0.0, (-1, 0), roof, splash=trim)
    bbox(p, Matrix(), (PX0 + 0.78, PY0 - 0.2, 0.15), (1.25, 0.4, 0.3), trim)
    pr.shovel(p, PX0 + 1.55, PY0 - 0.12, 0.0, wall, roof)
    pr.scuttle(p, PX0 + 0.12, PY0 - 0.3, roof)
    p.socket("socket.door", (PX0 + 0.78, PY0 - 0.75, 0.0))


def _rain_b(p, r, top: float, half_d: float, tier: int) -> None:
    """东檐沟落进油桶改的雨水桶；西檐沟（一级只做门廊以北一段，避开门廊坡顶）。"""
    roof, trim = p.roof, p.trim
    a = math.radians(PITCH)
    gx = HW + OV + math.sin(a) * RT + 0.04 + 0.085
    gz = r.eave_z - 0.03
    ye = half_d + OV - 0.05
    gutter_run(p, (gx, -ye, gz), (gx, ye, gz), roof)
    downpipe(p, (gx, -half_d + 0.35, gz - 0.05), (HW, -half_d + 0.35), 0.98, (1, 0), roof)
    pr.drum(p, HW + 0.36, -half_d + 0.35, roof)
    y0 = PY1 + 0.25 if tier == 1 else -ye
    gutter_run(p, (-gx, y0, gz), (-gx, ye, gz), roof)
    downpipe(p, (-gx, half_d - 0.3, gz - 0.05), (-HW, half_d - 0.3), 0.0, (-1, 0), roof, splash=trim)


def _yard_b1(p, rng) -> None:
    """一级院落：东墙下柴垛（压一张旧铁皮挡雪）、劈柴墩、东侧晾衣杆、门廊旁木箱与麻袋。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    pr.woodpile(p, at(HW + 0.62, 1.8, 0.0, -math.pi / 2), 3.05, 1.15, 0.6, wall, rng, spacing=0.27)
    dk.sheet(p, at(HW + 0.34, -1.35, 1.2) @ Matrix.Rotation(-0.08, 4, "Y"), 0.66, 3.2, roof, 0.3, 0.03, 0.008)
    ft.stone(p, (HW + 0.35, 0.3, 1.3), (0.28, 0.22, 0.16), trim, rng)
    pr.chopping_block(p, HW + 1.2, 2.0, wall, roof)
    a = pr.tpost(p, HW + 2.2, -1.75, 2.3, 0.9, 0.0, wall)
    b = pr.tpost(p, HW + 2.2, 1.75, 2.3, 0.9, 0.0, wall)
    pr.clothesline(p, a[0], b[0], wall, trim, rng, 4)
    pr.clothesline(p, a[1], b[1], wall, trim, rng, 3, sag=0.18)
    pr.crate(p, PX0 - 0.0 + 0.4, PY1 + 0.45, 0.0, (0.6, 0.5, 0.45), 0.2, wall)
    pr.sack(p, PX0 + 0.45, PY1 + 0.5, 0.45, 0.4, trim)
    pr.bench(p, 1.5, -HD - 0.3, 0.0, 1.4, wall)
    pr.coal_bin(p, -2.45, -HD - 0.32, 0.0, wall, roof)


# ---------------------------------------------------------------------------
# 二级：加盖二层、外挂楼梯与平台、东侧铁皮工棚
# ---------------------------------------------------------------------------

SX0, SX1, SY_IN, SY_OUT, SN = -2.3, 1.3, -HD - JY - 0.04, -HD - JY - 1.0, 15
LZ = TOP1 + 0.05


def _upper_b(p, st: Style, rng) -> None:
    """二层：前后悬挑 JY 的木构层，竖向贴板与楼面腰带、搁栅头；前墙开平台门。"""
    wall = p.wall
    y0, y1 = -HD - JY, HD + JY
    hd.band(p, hd.outline_rect(BW + 0.02, 2 * y1 + 0.02), [(-0.05, 0.0), (0.06, 0.0), (0.06, 0.3), (-0.05, 0.3)], wall, z=TOP1 - 0.1)
    for sign in (-1, 1):
        for k in range(10):
            x = -HW + 0.3 + k * (BW - 0.6) / 9
            fbox(p, Matrix(), (x, sign * (HD + JY / 2), TOP1 - 0.16), (0.1, JY + 0.04, 0.12), wall)
    zu, hu = TOP1 + 0.2, TOP2 - TOP1
    sill = 0.85
    specs = [
        (hd.wall_frame((-HW, y0, ), (HW, y0), TOP1), BW, [Hole(1.6, 1.0, sill, 1.2), Hole(5.1, 0.9, 0.05, 2.05, "door", light=True)]),
        (hd.wall_frame((HW, y0 + BT), (HW, y1 - BT), TOP1), y1 - y0 - 2 * BT, [Hole((y1 - y0) / 2 - BT, 1.0, sill, 1.2)]),
        (hd.wall_frame((HW, y1), (-HW, y1), TOP1), BW, [Hole(HW + 1.2, 1.0, sill, 1.2)]),
        (hd.wall_frame((-HW, y1 - BT), (-HW, y0 + BT), TOP1), y1 - y0 - 2 * BT, [Hole((y1 - y0) / 2 - BT, 0.8, sill, 1.1)]),
    ]
    for m, length, holes in specs:
        pierced_wall(p, m, length, hu, BT, holes, wall, facet=True)
        for h in holes:
            if h.kind == "door":
                door(p, m, h, Style(frame=wall, sill=wall, leaf=wall, surround=wall, recess=0.06, band=0.1, proud=0.05, drip=True,
                                    extra={"metal": p.roof}))
            else:
                window(p, m, h, st, rng)
        _battens(p, m, zu - TOP1, hu - 0.05, _holes_cut(holes, st), length=length)
    _corner_boards(p, [((-HW, y0), (-1, -1)), ((HW, y0), (1, -1)), ((HW, y1), (1, 1)), ((-HW, y1), (-1, 1))], zu, TOP2)


def _stair_b(p, rng) -> None:
    """正面外挂木楼梯：双斜梁 + 踏板 + 外侧扶手；顶端平台（两根立柱、栏杆）与门上铁皮小雨棚。"""
    wall, roof = p.wall, p.roof
    run = (SX1 - SX0) / SN
    rise = LZ / SN
    ang = math.atan2(LZ, SX1 - SX0)
    ymid = (SY_IN + SY_OUT) / 2

    def nosing(x):
        return (x - SX0) / run * rise + rise / 2 - 0.08

    a, b = Vector((SX0 + 0.1, nosing(SX0 + 0.1))), Vector((SX1, nosing(SX1)))
    length = (b - a).length
    for y in (SY_IN + 0.03, SY_OUT - 0.03):
        mm = at((a.x + b.x) / 2, y, (a.y + b.y) / 2) @ Matrix.Rotation(-ang, 4, "Y")
        bbox(p, mm, (0, 0, 0), (length, 0.06, 0.26), wall)
    for i in range(SN - 1):
        fbox(p, Matrix(), (SX0 + run * (i + 0.5), ymid, rise * (i + 1) - 0.02), (run + 0.03, SY_IN - SY_OUT, 0.045), wall)
    for x in (SX0 + 0.1, (SX0 + SX1) / 2, SX1 - 0.05):
        zb = (x - SX0) / (SX1 - SX0) * LZ
        fbox(p, Matrix(), (x, SY_OUT - 0.07, zb + 0.45), (0.07, 0.07, 1.0), wall)
    rail = at((SX0 + SX1) / 2, SY_OUT - 0.07, LZ / 2 + 0.92) @ Matrix.Rotation(-ang, 4, "Y")
    fbox(p, rail, (0, 0, 0), (length, 0.07, 0.06), wall)
    fbox(p, rail @ Matrix.Translation((0, 0, -0.45)), (0, 0, 0), (length, 0.04, 0.05), wall)
    xp = SX0 + 0.75
    zp = nosing(xp) - 0.18
    bbox(p, Matrix(), (xp, ymid, zp / 2), (0.12, 0.12, zp), wall)
    lx0, lx1, ly = SX1, HW - 0.1, SY_OUT - 0.08
    fbox(p, Matrix(), ((lx0 + lx1) / 2, (ly + SY_IN) / 2, LZ - 0.05), (lx1 - lx0, SY_IN - ly, 0.1), wall)
    for x in (lx0 + 0.06, lx1 - 0.06):
        bbox(p, Matrix(), (x, ly + 0.06, (LZ - 0.1) / 2), (0.12, 0.12, LZ - 0.1), wall)
    fbox(p, Matrix(), ((lx0 + lx1) / 2, ly + 0.06, LZ - 0.18), (lx1 - lx0, 0.08, 0.16), wall)
    for x0, y0, x1, y1 in ((lx0, ly + 0.03, lx1, ly + 0.03), (lx1 - 0.03, ly, lx1 - 0.03, SY_IN)):
        for z, s in ((LZ + 0.95, 0.06), (LZ + 0.5, 0.04)):
            fbox(p, Matrix(), ((x0 + x1) / 2, (y0 + y1) / 2, z), (abs(x1 - x0) + s, abs(y1 - y0) + s, s), wall)
        for k in range(4):
            q = Vector((x0, y0)).lerp(Vector((x1, y1)), k / 3)
            fbox(p, Matrix(), (q.x, q.y, LZ + 0.47), (0.06, 0.06, 0.95), wall)
    cx = 5.1 - HW
    frame, cl, csl = shed_roof(p, at(cx, -HD - JY, 0.0, math.pi), 1.4, 0.85, LZ + 2.3, LZ + 2.08, 0.05, 0.1, roof, wall, side_overhang=0.1)
    corrugated(p, frame, cl, csl - 0.02, roof, rng, sheet=0.8, pitch=0.25)
    for side in (-1, 1):
        mm = at(cx + side * 0.6, -HD - JY - 0.35, LZ + 1.9) @ Matrix.Rotation(math.radians(45), 4, "X")
        fbox(p, mm, (0, 0, 0), (0.05, 0.05, 0.7), wall)


def _workshop_b(p, st: Style, rng) -> None:
    """东侧铁皮工棚（用拆来的瓦楞板围的）：竖向搭接缝、吊轨推拉板门、侧窗、单坡顶与穿顶炉管（smoke.1）。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    x0, x1, y0, y1 = HW, HW + 2.5, -1.5, HD
    zh, zl, t = 2.95, 2.35, 0.1
    mf = hd.wall_frame((x0, y0), (x1, y0))
    pierced_wall(p, mf, x1 - x0, 2.3, t, [], roof, facet=True)
    slanted(p, mf, 0.0, x1 - x0, 2.28, zh, zl, -t, 0.0, roof, facet=True)
    me = hd.wall_frame((x1, y0 + t), (x1, y1))
    wh = Hole(2.2, 0.9, 1.1, 0.8)
    pierced_wall(p, me, y1 - y0 - t, zl, t, [wh], roof, facet=True)
    window(p, me, wh, Style(frame=wall, sill=roof, leaf=wall, surround=None, recess=0.05), rng)
    mb = hd.wall_frame((x1, y1), (x0, y1))
    pierced_wall(p, mb, x1 - x0, 2.3, t, [], roof, facet=True)
    slanted(p, mb, 0.0, x1 - x0, 2.28, zl, zh, -t, 0.0, roof, facet=True)
    for m, length, top in ((mf, x1 - x0, None), (me, y1 - y0 - t, zl), (mb, x1 - x0, None)):
        for k in range(1, int(length / 0.9) + 1):
            xk = k * length / (int(length / 0.9) + 1)
            zt = top if top is not None else (zh + (zl - zh) * xk / length if m is mf else zl + (zh - zl) * xk / length)
            fbox(p, m, (xk, 0.02, zt / 2 + 0.1), (0.05, 0.04, zt - 0.2), roof)
    fbox(p, mf, (1.25, 0.12, 2.3), (2.6, 0.08, 0.1), roof)
    bbox(p, mf, (1.0, 0.07, 1.1), (1.5, 0.06, 2.0), wall)
    for zz in (0.35, 1.1, 1.85):
        fbox(p, mf, (1.0, 0.11, zz), (1.4, 0.03, 0.1), wall)
    for xx in (0.45, 1.55):
        fbox(p, mf, (xx, 0.12, 2.15), (0.08, 0.06, 0.2), roof)
    hd.band(p, [(x0, y0), (x1, y0), (x1, y1), (x0 + 0.02, y1)], hd.plinth_profile(0.25, 0.06), trim, closed=False)
    frame, length, sl = shed_roof(p, at(x0, (y0 + y1) / 2, 0.0, -math.pi / 2), y1 - y0, x1 - x0, zh, zl, 0.08, 0.22, roof, wall)
    corrugated(p, frame, length - 0.02, sl - 0.04, roof, rng, sheet=0.9)
    px, py = x0 + 1.4, 1.2
    rz = zh - (zh - zl) * (px - x0) / (x1 - x0) + 0.13
    flash = at(px, py, rz) @ Matrix.Rotation(math.atan2(zh - zl, x1 - x0), 4, "Y")
    mouth = pr.stovepipe(p, px, py, rz - 0.2, 4.6, roof, 0.085, sleeve=(rz + 0.05, rz + 0.6), flashing=flash)
    p.socket("socket.smoke.1", tuple(mouth + Vector((0, 0, 0.35))))


def _yard_b2(p, rng) -> None:
    """二级院落：柴垛码在楼梯下；从平台拉到院角高杆的晾衣绳；工棚前木箱与油桶。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    pr.woodpile(p, at(0.9, SY_OUT + 0.02, 0.0, math.pi), 2.1, 1.0, 0.7, wall, rng, spacing=0.27)
    pr.chopping_block(p, -2.8, -2.95, wall, roof)
    px, py = HW + 3.2, -2.9
    bbox(p, Matrix(), (px, py, 2.2), (0.12, 0.12, 4.4), wall)
    fbox(p, Matrix(), (px, py, 4.3), (0.08, 0.6, 0.08), wall)
    pr.clothesline(p, (HW - 0.15, SY_OUT - 0.05, LZ + 0.95), (px, py - 0.25, 4.3), wall, trim, rng, 4, sag=0.3)
    pr.crate(p, HW + 2.9, -1.2, 0.0, (0.6, 0.5, 0.45), 0.25, wall)
    pr.crate(p, HW + 2.95, -0.6, 0.0, (0.5, 0.45, 0.4), -0.2, wall)
    pr.drum(p, -HW - 0.45, 1.2, roof)
    pr.bench(p, 2.0, -HD - 0.3, 0.0, 1.2, wall)
    pr.sack(p, PX0 + 0.45, PY1 + 0.45, 0.0, 0.4, trim)
