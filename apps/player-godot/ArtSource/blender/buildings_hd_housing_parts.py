"""居所（HD）共享构件：省面盒体、开洞墙、窗/门（抹灰窗套或木贴脸、百叶板窗、钉板封窗、窗台花箱）、双坡与单坡屋顶、
瓦层/瓦楞铁皮、檐沟落水、搭接板墙（含山墙三角）。

核心职责：给两种居所（抹灰砖石小屋 / 搭接板木屋）提供低面数但层次清楚的墙、洞口与屋面构件；
          大构件倒角出高光，细小件一律 facet（不倒角）以守住全城 140 栋的面数。
交互契约：几何写入 frontier_kit.Piece；墙段坐标系沿用 kit_hd.wall_frame（x 沿墙、y 外法线、z 向上，墙体占 y∈[-t,0]）；
          屋顶在局部系（屋脊沿局部 x）内构造，经 origin/yaw 放到世界，返回坡面坐标系供铺瓦或铺铁皮。
约束与禁忌：不写文字；随机数由调用方传入固定种子的 random.Random；不改共享套件；单文件 < 500 行。
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, field

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd_fixtures as fx
from frontier_kit import FACETED, Piece
from kit_hd import faces_hexa, oblock

X_AXIS = Vector((1.0, 0.0, 0.0))


# ---------------------------------------------------------------------------
# 基元
# ---------------------------------------------------------------------------

def fbox(p: Piece, m: Matrix, center, size, slot: str) -> list:
    """不倒角的小盒（12 三角面）。"""
    return oblock(p, m, center, size, slot, facet=True)


def bbox(p: Piece, m: Matrix, center, size, slot: str) -> list:
    """倒角盒（大构件，出高光）。"""
    return oblock(p, m, center, size, slot)


def at(x: float, y: float, z: float = 0.0, yaw: float = 0.0) -> Matrix:
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z")


@contextmanager
def faceted(p: Piece):
    """块内新建的硬表面基元改为自带削角（不倒角），用于调用共享套件时省面。"""
    before = set(p.bm.faces)
    try:
        yield
    finally:
        for f in p.bm.faces:
            if f not in before and f[p.soft] == 0:
                f[p.soft] = FACETED


def solid(p: Piece, ring_a, ring_b, slot: str, facet: bool = True) -> list:
    """两个对应多边形之间的闭合棱柱（山墙三角、脊瓦、斜顶墙块）。"""
    a = [p.bm.verts.new(Vector(q)) for q in ring_a]
    b = [p.bm.verts.new(Vector(q)) for q in ring_b]
    n = len(a)
    out = [ft._face(p, (a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]), slot, False) for i in range(n)]
    out += [ft._face(p, list(reversed(a)), slot, False), ft._face(p, b, slot, False)]
    out = [f for f in out if f is not None]
    if not facet:
        for f in out:
            f[p.soft] = 0
    return out


def extrude_x(p: Piece, m: Matrix, poly_yz, x0: float, x1: float, slot: str, facet: bool = True) -> list:
    """局部 YZ 截面沿局部 x 从 x0 拉到 x1。"""
    return solid(p, [m @ Vector((x0, y, z)) for y, z in poly_yz], [m @ Vector((x1, y, z)) for y, z in poly_yz], slot, facet)


def slanted(p: Piece, m: Matrix, x0: float, x1: float, z0: float, top0: float, top1: float, y0: float, y1: float,
            slot: str, facet: bool = False) -> list:
    """墙段坐标系内斜顶墙块（单坡屋檐下的山尖墙）：x0..x1，底 z0，顶 top0→top1，厚 y0..y1。"""
    corners = [m @ Vector((x, y, z)) for z_pair in ((z0, z0), (top0, top1)) for y in (y0, y1)
               for x, z in ((x0, z_pair[0]), (x1, z_pair[1]))]
    return faces_hexa(p, corners, slot, facet)


# ---------------------------------------------------------------------------
# 墙与洞口
# ---------------------------------------------------------------------------

@dataclass
class Hole:
    """洞口：x 为洞口中心距墙段起点；sill/h 自墙段底（z0）起算。"""
    x: float
    w: float
    sill: float
    h: float
    kind: str = "window"  # 窗门类型：window | door | boarded | blind
    shutters: int = 0      # 0 / 1 / 2 扇外开板窗
    box: bool = False      # 窗台花箱
    light: bool = True     # 门上小亮窗


@dataclass
class Style:
    """洞口做法：frame 窗框/门框槽、sill 窗台槽、leaf 门扇/板窗槽、surround 窗套（抹灰凸框或木贴脸）槽。"""
    frame: str
    sill: str
    leaf: str
    surround: str | None
    recess: float = 0.14
    band: float = 0.13
    proud: float = 0.03
    keystone: bool = False
    drip: bool = False
    extra: dict = field(default_factory=dict)


def pierced_wall(p: Piece, m: Matrix, length: float, height: float, thick: float, holes, slot: str, facet: bool = False) -> None:
    """开洞墙：洞间墙垛 + 窗下墙 + 过梁上墙（墙垛侧面即洞口内壁）；facet=True 用于被板墙盖住的芯墙（倒角看不见）。"""
    cursor = 0.0
    t = thick
    box = fbox if facet else bbox
    for h in sorted(holes, key=lambda o: o.x):
        left, right = h.x - h.w / 2, h.x + h.w / 2
        if left > cursor + 1e-3:
            box(p, m, ((cursor + left) / 2, -t / 2, height / 2), (left - cursor, t, height), slot)
        if h.sill > 1e-3:
            box(p, m, (h.x, -t / 2, h.sill / 2), (h.w, t, h.sill), slot)
        top = h.sill + h.h
        if top < height - 1e-3:
            box(p, m, (h.x, -t / 2, (top + height) / 2), (h.w, t, height - top), slot)
        cursor = right
    if cursor < length - 1e-3:
        box(p, m, ((cursor + length) / 2, -t / 2, height / 2), (length - cursor, t, height), slot)


def _surround(p: Piece, m: Matrix, h: Hole, st: Style, base: float) -> float:
    """窗套/贴脸：两侧立框 + 过梁（可带拱心石或木滴水板）；返回外表面 y。"""
    if st.surround is None:
        return 0.0
    b, pr = st.band, st.proud
    top = h.sill + h.h
    for side in (-1, 1):
        fbox(p, m, (h.x + side * (h.w / 2 + b / 2), pr / 2 - 0.01, (base + top) / 2), (b, pr + 0.02, top - base), st.surround)
    fbox(p, m, (h.x, pr / 2 - 0.01, top + b / 2), (h.w + 2 * b, pr + 0.02, b), st.surround)
    if st.keystone:
        fbox(p, m, (h.x, pr / 2 + 0.005, top + b / 2 + 0.01), (0.2, pr + 0.05, b + 0.08), st.surround)
    if st.drip:
        fbox(p, m, (h.x, pr + 0.03, top + b + 0.025), (h.w + 2 * b + 0.08, 0.1, 0.05), st.surround)
    return pr


def window(p: Piece, m: Matrix, h: Hole, st: Style, rng=None) -> None:
    """窗：内凹窗框 + 十字棂 + 玻璃（或钉板封窗）+ 外挑窗台 + 窗套 + 外开板窗 / 花箱。"""
    x, w, z0, ht = h.x, h.w, h.sill, h.h
    y = -st.recess
    r = 0.07
    for side in (-1, 1):
        fbox(p, m, (x + side * (w / 2 - r / 2), y, z0 + ht / 2), (r, 0.09, ht), st.frame)
    for zz in (z0 + r / 2, z0 + ht - r / 2):
        fbox(p, m, (x, y, zz), (w - 2 * r, 0.09, r), st.frame)
    if h.kind == "boarded":
        fbox(p, m, (x, y - 0.03, z0 + ht / 2), (w - 0.1, 0.02, ht - 0.1), st.frame)
        for k, zz in enumerate((0.22, 0.5, 0.8)):
            tilt = (rng.uniform(-0.12, 0.12) if rng else 0.05 * (k - 1))
            mm = m @ Matrix.Translation((x, 0.04 + 0.012 * k, z0 + ht * zz)) @ Matrix.Rotation(tilt, 4, "Y")
            fbox(p, mm, (0, 0, 0), (w + 0.28, 0.035, 0.2), st.leaf)
    elif h.kind == "window":
        fbox(p, m, (x, y + 0.005, z0 + ht / 2), (0.045, 0.06, ht - 2 * r), st.frame)
        fbox(p, m, (x, y + 0.005, z0 + ht * 0.64), (w - 2 * r, 0.06, 0.045), st.frame)
        p.mark_glass(fbox(p, m, (x, y - 0.02, z0 + ht / 2), (w - 0.08, 0.012, ht - 0.08), st.frame))
    pr = _surround(p, m, h, st, z0 - 0.02)
    reach = pr + 0.07
    bbox(p, m, (x, (reach - st.recess) / 2, z0 - 0.04), (w + 0.18 + (2 * st.band if st.surround else 0), reach + st.recess, 0.08),
         st.sill)
    lead = (st.band if st.surround else 0.0) + 0.02
    for side in (-1, 1)[: h.shutters]:
        cx = x + side * (w / 2 + lead + w / 4)
        bbox(p, m, (cx, pr + 0.02, z0 + ht / 2), (w / 2 - 0.02, 0.04, ht), st.leaf)
        for zz in (z0 + 0.22, z0 + ht - 0.22):
            fbox(p, m, (cx, pr + 0.05, zz), (w / 2 - 0.1, 0.025, 0.09), st.leaf)
        mm = m @ Matrix.Translation((cx, pr + 0.05, z0 + ht / 2)) @ Matrix.Rotation(side * math.atan2(w / 2 - 0.14, ht - 0.5), 4, "Y")
        fbox(p, mm, (0, 0, 0), (0.07, 0.022, math.hypot(ht - 0.5, w / 2 - 0.14)), st.leaf)
    if h.box:
        bz = z0 - 0.08 - 0.13
        bbox(p, m, (x, reach + 0.12, bz), (w + 0.1, 0.24, 0.26), st.leaf)
        fbox(p, m, (x, reach + 0.12, bz + 0.12), (w, 0.2, 0.03), st.frame)
        for side in (-1, 1):
            fbox(p, m, (x + side * (w / 2 - 0.1), reach + 0.08, bz - 0.2), (0.04, 0.16, 0.16), st.leaf)
        if rng is not None:
            for k in range(3):
                q = m @ Vector((x - w / 2 + 0.2 + (w - 0.4) * k / 2 + rng.uniform(-0.04, 0.04), reach + 0.12, bz + 0.12))
                r = rng.uniform(0.11, 0.15)
                ft.lathe(p, [(0.0, 0.0), (r, 0.02), (r * 0.8, r * 0.7), (0.0, r * 0.95)], st.extra.get("plant", st.frame), 6,
                         center=q, soft=True)


def door(p: Piece, m: Matrix, h: Hole, st: Style) -> None:
    """板门：门框 + 内凹门扇 + 三道横带与斜撑 + 门上小亮窗（夜间透光）+ 把手 + 门套。"""
    x, w, z0, ht = h.x, h.w, h.sill, h.h
    y = -st.recess
    for side in (-1, 1):
        fbox(p, m, (x + side * (w / 2 - 0.05), y + 0.02, z0 + ht / 2), (0.1, 0.13, ht), st.frame)
    fbox(p, m, (x, y + 0.02, z0 + ht - 0.05), (w - 0.2, 0.13, 0.1), st.frame)
    lw, lh = w - 0.2, ht - 0.12
    bbox(p, m, (x, y - 0.03, z0 + lh / 2), (lw, 0.06, lh), st.leaf)
    zs = [z0 + 0.3, z0 + lh * 0.48] + ([z0 + lh - 0.55] if h.light else [z0 + lh - 0.25])
    for zz in zs:
        fbox(p, m, (x, y + 0.012, zz), (lw - 0.1, 0.025, 0.11), st.leaf)
    mm = m @ Matrix.Translation((x, y + 0.012, (zs[0] + zs[1]) / 2)) @ Matrix.Rotation(math.atan2(zs[1] - zs[0], lw - 0.2), 4, "Y")
    fbox(p, mm, (0, 0, 0), (math.hypot(lw - 0.2, zs[1] - zs[0]), 0.022, 0.09), st.leaf)
    if h.light:
        lz = z0 + lh - 0.28
        p.mark_glass(fbox(p, m, (x, y + 0.004, lz), (0.42, 0.012, 0.26), st.frame))
        fbox(p, m, (x, y + 0.012, lz), (0.035, 0.02, 0.28), st.frame)
    fbox(p, m, (x + lw / 2 - 0.12, y + 0.04, z0 + 1.0), (0.04, 0.05, 0.18), st.extra.get("metal", st.frame))
    _surround(p, m, h, st, z0)


# ---------------------------------------------------------------------------
# 屋顶
# ---------------------------------------------------------------------------

@dataclass
class Roof:
    slopes: list          # [(坡面坐标系, 沿檐长度, 坡长)]，顺序为局部 −y 坡、+y 坡
    ridge_z: float        # 屋脊处板底
    top_z: float          # 屋脊处板顶
    eave_z: float         # 檐口板底
    reach: float          # 屋脊到檐口的水平距
    length: float         # 含出挑的沿脊长度
    m: Matrix             # 局部→世界


def _spans(a: float, b: float, cuts) -> list:
    out, cursor = [], a
    for c0, c1 in sorted(cuts):
        if c0 > cursor + 0.05:
            out.append((cursor, c0))
        cursor = max(cursor, c1)
    if cursor < b - 0.05:
        out.append((cursor, b))
    return out


def gable_roof(p: Piece, w: float, d: float, z: float, pitch: float, overhang: float, thick: float, slab: str, board: str,
               gable: str | None, ridge: str | None = None, origin=(0.0, 0.0), yaw: float = 0.0, gable_t: float = 0.3,
               ends=(True, True), barge=(True, True), fascia=(True, True), fascia_cuts=((), ()), cap_pieces: int = 8,
               gable_rise: float | None = None) -> Roof:
    """双坡屋顶（局部屋脊沿 x）：两片有厚度的坡板、封檐板（可断开让位）、博风板、山墙三角、分段脊瓦。"""
    m = at(origin[0], origin[1], 0.0, yaw)
    a = math.radians(pitch)
    ca, sa, ta = math.cos(a), math.sin(a), math.tan(a)
    half = d / 2
    rise = half * ta
    reach = half + overhang
    eave_z = z - overhang * ta
    length = w + 2 * overhang
    slope = reach / ca
    ridge_z = z + rise
    top_z = ridge_z + thick / ca
    slopes = []
    for k, sign in enumerate((-1, 1)):
        u = Vector((0, -sign * ca, sa))
        n = Vector((0, sign * sa, ca))
        e0 = Vector((0, sign * reach, eave_z))
        e1 = e0 + n * thick
        r0, r1 = Vector((0, 0, ridge_z)), Vector((0, 0, top_z))
        bottom = (e0, r0) if sign < 0 else (r0, e0)
        top = (e1, r1) if sign < 0 else (r1, e1)
        faces_hexa(p, [m @ (q + X_AXIS * x) for pair in (bottom, top) for q in pair for x in (-length / 2, length / 2)], slab)
        slopes.append((fx.slope_frame(m @ e1, m.to_3x3() @ X_AXIS, m.to_3x3() @ u), length, slope))
        if fascia[k]:
            for x0, x1 in _spans(-length / 2, length / 2, fascia_cuts[k]):
                bbox(p, m, ((x0 + x1) / 2, sign * (reach + sa * thick + 0.02), eave_z + 0.02), (x1 - x0, 0.04, 0.24), board)
        for e, on in zip((-1, 1), barge):
            if not on:
                continue
            xs = (length / 2, length / 2 + 0.05) if e > 0 else (-length / 2 - 0.05, -length / 2)
            ss = (0.0, slope + 0.12) if sign < 0 else (slope + 0.12, 0.0)
            faces_hexa(p, [m @ (e0 + u * s + n * hh + X_AXIS * x) for hh in (-0.1, thick + 0.07) for s in ss for x in xs], board)
    for e, on in zip((-1, 1), ends):
        if not on or gable is None:
            continue
        x0, x1 = (w / 2 - gable_t, w / 2) if e > 0 else (-w / 2, -w / 2 + gable_t)
        apex = ridge_z if gable_rise is None else z + gable_rise
        tri = [(-half, z), (half, z), (0.0, apex)]
        extrude_x(p, m, tri, x0, x1, gable, facet=False)
    if ridge:
        cw = 0.22
        o = top_z + 0.09
        i = o - 0.065
        poly = [(-cw, o - cw * ta), (0.0, o), (cw, o - cw * ta), (cw, i - cw * ta), (0.0, i), (-cw, i - cw * ta)]
        span = (length + 0.06) / cap_pieces
        for k in range(cap_pieces):
            x0 = -length / 2 - 0.03 + span * k
            extrude_x(p, m, poly, x0 + 0.01, x0 + span - 0.01, ridge)
    return Roof(slopes, ridge_z, top_z, eave_z, reach, length, m)


def shed_roof(p: Piece, m: Matrix, w: float, d: float, z_hi: float, z_lo: float, thick: float, overhang: float, slab: str,
              board: str, side_overhang: float = 0.2, back: float = 0.06):
    """单坡屋顶（局部 x 沿檐、局部 y 自高侧墙面 0 向低侧 d 下降）：坡板 + 低檐封檐板 + 两侧博风板。
    返回 (坡面坐标系, 沿檐长度, 坡长)。"""
    g = (z_hi - z_lo) / d
    c = 1.0 / math.sqrt(1 + g * g)
    y0, y1 = -back, d + overhang
    xa, xb = -w / 2 - side_overhang, w / 2 + side_overhang

    def zb(y):
        return z_hi - g * y

    faces_hexa(p, [m @ Vector((x, y, zb(y) + lift)) for lift in (0.0, thick / c) for y in (y0, y1) for x in (xa, xb)], slab)
    bbox(p, m, (0, y1 + 0.02, zb(y1) + 0.04), (xb - xa, 0.04, 0.22), board)
    for x in (xa - 0.025, xb + 0.025):
        faces_hexa(p, [m @ Vector((xx, y, zb(y) + hh)) for hh in (-0.08, thick / c + 0.05) for y in (y0, y1)
                       for xx in (x - 0.025, x + 0.025)], board, facet=True)
    origin = m @ Vector((0, y1, zb(y1) + thick / c))
    frame = fx.slope_frame(origin, m.to_3x3() @ X_AXIS, m.to_3x3() @ Vector((0, -1, g)))
    return frame, xb - xa, (y1 - y0) / c


def slate(p: Piece, roof_slopes, slot: str, rng, course: float = 0.3, lift: float = 0.035, tile=None) -> None:
    for frame, length, slope in roof_slopes:
        fx.courses(p, frame, length - 0.05, slope - 0.12, slot, course=course, lift=lift, tile=tile, rng=rng)


def corrugated(p: Piece, frame: Matrix, width: float, length: float, slot: str, rng, sheet: float = 0.95, pitch: float = 0.3,
               depth: float = 0.03, overrun: float = 0.06) -> None:
    """真实瓦楞铁皮：沿檐分张铺设，相邻张搭接 8 厘米并交替抬高，每张带极小偏转（手工钉装）。
    8 毫米厚板的两端不封口（任何视距都看不见，省下约一半面数）。"""
    n = max(1, round(width / sheet))
    sw = width / n
    for i in range(n):
        xc = -width / 2 + sw * (i + 0.5)
        mm = frame @ Matrix.Translation((xc, -overrun, 0.006 + 0.01 * (i % 2))) @ Matrix.Rotation(rng.uniform(-0.01, 0.01), 4, "Z")
        dk.extrude(p, mm, dk.corrugation(sw + 0.08, pitch, depth, 0.008, "sine"), length + overrun, slot, caps=False)


def patch(p: Piece, frame: Matrix, x: float, y: float, w: float, h: float, slot: str, yaw: float = 0.0, lift: float = 0.045) -> None:
    """补丁铁板：坡面/墙面坐标系内斜钉的一块平板，四角铆钉头。"""
    mm = frame @ Matrix.Translation((x, y, lift)) @ Matrix.Rotation(yaw, 4, "Z")
    fbox(p, mm, (0, 0, 0), (w, h, 0.012), slot)
    for sx in (-1, 1):
        for sy in (-1, 1):
            fbox(p, mm, (sx * (w / 2 - 0.06), sy * (h / 2 - 0.06), 0.01), (0.035, 0.035, 0.02), slot)


# ---------------------------------------------------------------------------
# 雨水
# ---------------------------------------------------------------------------

def gutter_run(p: Piece, a, b, slot: str, bracket_every: float = 0.9) -> None:
    """半圆檐沟 + 吊带。"""
    fx.gutter(p, a, b, slot)
    a, b = Vector(a), Vector(b)
    d = b - a
    yaw = math.atan2(d.y, d.x)
    n = max(1, int(d.length / bracket_every))
    for k in range(n + 1):
        q = a.lerp(b, (0.1 + (d.length - 0.2) * k / n) / d.length)
        fbox(p, at(q.x, q.y, q.z, yaw), (0, 0, -0.085), (0.03, 0.2, 0.02), slot)


def downpipe(p: Piece, top, wall_point, bottom_z: float, out, slot: str, splash: str | None = None) -> None:
    """落水管（套件 downpipe 的省面版：6 边截面）：出水口鹅颈弯回墙面，离墙下行，末端外踢；每 1.6 米一道管卡；
    splash 给槽时在出水口下放一块泄水石。"""
    o = Vector((out[0], out[1], 0.0)).normalized()
    t = Vector(top)
    run = Vector((wall_point[0], wall_point[1], 0.0)) + o * 0.12
    bz = max(bottom_z, 0.06)
    gooseneck = ft.curve([t, t - Vector((0, 0, 0.2)), Vector((run.x, run.y, t.z - 0.7))], 3)
    path = gooseneck + [Vector((run.x, run.y, bz + 0.3)), Vector((run.x, run.y, bz + 0.12)) + o * 0.06,
                        Vector((run.x, run.y, bz + 0.06)) + o * 0.22]
    ft.sweep(p, path, 0.05, slot, 6, soft=True)
    yaw = math.atan2(o.y, o.x)
    z = t.z - 1.2
    while z > bz + 0.6:
        fbox(p, at(wall_point[0], wall_point[1], z, yaw), (0.085, 0, 0), (0.18, 0.13, 0.05), slot)
        z -= 1.6
    if splash:
        o = Vector((out[0], out[1], 0)).normalized()
        q = Vector((wall_point[0], wall_point[1], 0)) + o * 0.45
        bbox(p, at(q.x, q.y, 0, math.atan2(o.y, o.x)), (0, 0, 0.04), (0.5, 0.32, 0.08), splash)


# ---------------------------------------------------------------------------
# 搭接板墙
# ---------------------------------------------------------------------------

def siding(p: Piece, m: Matrix, x0: float, x1: float, z0: float, z1: float, slot: str, holes=(), board: float = 0.27,
           apex=None) -> None:
    """搭接板墙；apex=(xc, z_eave, half, rise) 时为山墙三角，逐行按坡线收窄。"""
    if apex is None:
        fx.clapboard(p, m, x0, x1, z0, z1, slot, board=board, holes=holes)
        return
    xc, ze, half, rise = apex
    rows = max(1, int((z1 - z0) / board))
    step = (z1 - z0) / rows
    for i in range(rows):
        za, zb = z0 + i * step, z0 + (i + 1) * step + 0.02
        e = half * (1 - (zb - ze) / rise) - 0.03
        if e < 0.12:
            break
        fx.clapboard(p, m, max(x0, xc - e), min(x1, xc + e), za, za + step, slot, board=step + 0.001, holes=holes)
