"""城建 HD 石作与小构件助手（使节馆、档案室、战前档案库共用）：矩形洞口墙段、圆窗、方杆件、旗杆、低面数沙袋与货箱。

核心职责：补 kit_hd 拱窗之外的“便宜但讲究”的洞口：石窗台、平拱过梁带拱心石、贴脸、漆框中梃与玻璃、窄长采光缝、
          双开板门与门槛、封堵窗；圆窗（石圈 + 十字棂 + 玻璃）；两点间方截面杆件；带石座与铜顶球的旗杆；
          五边截面低面数沙袋；带箍木箱。全部写入 frontier_kit.Piece，细小件用 facet（不倒角）省面。
交互契约：墙段坐标沿用 kit_hd.wall_frame（x 沿墙、y 外法线、z 向上，墙体占 y∈[-t,0]）；rect_wall 返回该坐标系；
          玻璃面以 Piece.mark_glass 标记，由引擎夜间点亮；槽名由调用方传入（墙、窗框、石饰可分属不同槽）。
约束与禁忌：不写文字；随机数由调用方传入固定种子；不改共享套件；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
import kit_hd_fixtures as fx
from frontier_kit import UP

BAG = ((-0.5, 0.0), (0.5, 0.0), (0.5, 0.55), (0.0, 1.0), (-0.5, 0.55))


def cols(o, x, y, z) -> Matrix:
    o, x, y, z = Vector(o), Vector(x), Vector(y), Vector(z)
    return Matrix(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1)))


def member(p, a, c, w: float, h: float, slot: str, up=(0.0, 0.0, 1.0), facet: bool = True):
    """两点间方截面杆件：w 沿 up×轴向，h 与之正交。"""
    a, c = Vector(a), Vector(c)
    z = (c - a).normalized()
    x = Vector(up).cross(z)
    if x.length < 1e-4:
        x = Vector((1.0, 0.0, 0.0)).cross(z)
    x.normalize()
    return hd.oblock(p, cols((a + c) / 2, x, z.cross(x), z), (0, 0, 0), (w, h, (c - a).length), slot, facet)


def box(p, center, size, slot: str, yaw: float = 0.0, facet: bool = True):
    return hd.oblock(p, Matrix.Translation(Vector(center)) @ Matrix.Rotation(yaw, 4, "Z"), (0, 0, 0), size, slot, facet)


def new_faces(p, build) -> list:
    before = set(p.bm.faces)
    build()
    return [f for f in p.bm.faces if f not in before]


def glass_lathe(p, profile, slot: str, segments: int, **kw):
    p.mark_glass(new_faces(p, lambda: ft.lathe(p, profile, slot, segments, **kw)))


def soften_small(p, area: float = 0.1) -> None:
    """收尾前调用：面积小于 area 的硬表面面改为 facet（不倒角）。大体块（墙、台、柱身）仍倒角出高光，
    拱券石、台阶前缘、细小五金不再倒角，省下大量面数（kit_hd 的拱券、台阶不提供 facet 开关，在此统一处理）。"""
    for f in p.bm.faces:
        if f[p.soft] == 0 and f.calc_area() < area:
            f[p.soft] = ft.FACETED


# ---------------------------------------------------------------------------
# 矩形洞口墙段
# ---------------------------------------------------------------------------

@dataclass
class Rect:
    """矩形洞口：offset 为洞口中心距墙段起点；kind = window | slit | door | blind | open。"""
    offset: float
    width: float
    sill: float
    height: float
    kind: str = "window"
    shutters: bool = False


def rect_wall(p, start, end, z0: float, height: float, t: float, openings, wall: str, frame: str, dress: str,
              recess: float = 0.14, facet: bool = False) -> Matrix:
    """带矩形洞口的墙段：洞间墙垛、窗下墙、过梁上墙；洞口细部见 _fill。"""
    m = hd.wall_frame(start, end, z0)
    length = (Vector(end) - Vector(start)).length
    cursor = 0.0
    for o in sorted(openings, key=lambda q: q.offset):
        x0, x1, top = o.offset - o.width / 2, o.offset + o.width / 2, o.sill + o.height
        if x0 > cursor + 1e-3:
            hd.oblock(p, m, ((cursor + x0) / 2, -t / 2, height / 2), (x0 - cursor, t, height), wall, facet)
        if o.sill > 1e-3:
            hd.oblock(p, m, (o.offset, -t / 2, o.sill / 2), (o.width, t, o.sill), wall, facet)
        if top < height - 1e-3:
            hd.oblock(p, m, (o.offset, -t / 2, (top + height) / 2), (o.width, t, height - top), wall, facet)
        _fill(p, m, o, t, frame, dress, recess)
        cursor = x1
    if cursor < length - 1e-3:
        hd.oblock(p, m, ((cursor + length) / 2, -t / 2, height / 2), (length - cursor, t, height), wall, facet)
    return m


def _fill(p, m: Matrix, o: Rect, t: float, frame: str, dress: str, recess: float):
    x, w, z0, h = o.offset, o.width, o.sill, o.height
    top = z0 + h
    y = -recess
    if o.kind == "open":
        return
    if o.kind == "blind":
        hd.oblock(p, m, (x, y - 0.06, z0 + h / 2), (w, 0.12, h), dress, facet=True)
        hd.oblock(p, m, (x, 0.04, top + 0.12), (w + 0.3, 0.08, 0.24), dress, facet=True)
        return
    # 石作：贴脸、平拱过梁（两半 + 突出的拱心石）、窗台。
    for s in (-1, 1):
        hd.oblock(p, m, (x + s * (w / 2 + 0.07), 0.02, z0 + h / 2), (0.14, 0.04, h), dress, facet=True)
        hd.oblock(p, m, (x + s * (w / 4 + 0.14), 0.025, top + 0.15), (w / 2 + 0.08, 0.05, 0.3), dress, facet=True)
    hd.oblock(p, m, (x, 0.04, top + 0.17), (0.2, 0.08, 0.36), dress, facet=True)
    if o.kind == "door":
        for s in (-1, 1):
            hd.oblock(p, m, (x + s * (w / 2 - 0.04), y, h / 2 + z0), (0.08, 0.1, h), frame, facet=True)
            cx = x + s * w / 4
            hd.oblock(p, m, (cx, y - 0.04, z0 + h / 2), (w / 2 - 0.06, 0.06, h - 0.08), frame, facet=True)
            for zz in (0.3, 0.62):
                hd.oblock(p, m, (cx, y + 0.0, z0 + h * zz), (w / 2 - 0.26, 0.03, h * 0.24), frame, facet=True)
            hd.oblock(p, m, (x + s * 0.07, y + 0.03, z0 + h * 0.5), (0.04, 0.05, 0.24), dress, facet=True)
        hd.oblock(p, m, (x, y, top - 0.04), (w, 0.1, 0.08), frame, facet=True)
        hd.oblock(p, m, (x, 0.12, z0 - 0.06), (w + 0.4, 0.3, 0.12), dress, facet=True)
        return
    hd.oblock(p, m, (x, 0.07, z0 - 0.04), (w + 0.26, 0.18, 0.08), dress, facet=True)
    rail = 0.06
    for s in (-1, 1):
        hd.oblock(p, m, (x + s * (w / 2 - rail / 2), y, z0 + h / 2), (rail, 0.08, h), frame, facet=True)
    for zz in (z0 + rail / 2, top - rail / 2):
        hd.oblock(p, m, (x, y, zz), (w, 0.08, rail), frame, facet=True)
    if o.kind == "window":
        hd.oblock(p, m, (x, y, z0 + h * 0.68), (w, 0.07, 0.045), frame, facet=True)
        if w > 0.8:
            hd.oblock(p, m, (x, y, z0 + h / 2), (0.045, 0.07, h), frame, facet=True)
    p.mark_glass(hd.oblock(p, m, (x, y - 0.02, z0 + h / 2), (w - 0.04, 0.02, h - 0.04), frame, facet=True))
    if o.shutters:
        for s in (-1, 1):
            hd.oblock(p, m, (x + s * (w * 0.75 + 0.18), 0.05, z0 + h / 2), (w / 2, 0.04, h), frame, facet=True)
            for zz in (0.2, 0.8):
                hd.oblock(p, m, (x + s * (w / 2 + 0.16), 0.04, z0 + h * zz), (0.08, 0.05, 0.05), dress, facet=True)


def pyramid_roof(p, cx: float, cy: float, half: float, z_eave: float, pitch_deg: float, slot: str, spacing: float = 0.5,
                 fascia: float = 0.16) -> float:
    """攒尖四坡顶：带封檐厚度的四棱锥 + 每坡立边咬口（止于斜脊）+ 斜脊包角。返回顶点高度。"""
    rise = half * math.tan(math.radians(pitch_deg))
    apex = z_eave + fascia + rise
    ft.lathe(p, [(0.0, z_eave), (half * math.sqrt(2), z_eave), (half * math.sqrt(2), z_eave + fascia), (0.0, apex)], slot, 4,
             matrix=Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.pi / 4, 4, "Z"), soft=False)
    top = Vector((cx, cy, apex))
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        mid = Vector((cx + dx * half, cy + dy * half, z_eave + fascia))
        up = top - mid
        fm = fx.slope_frame(mid, (-dy, dx, 0), up)
        n = int(half / spacing)
        for k in range(-n, n + 1):
            x = k * spacing
            yl = up.length * (1 - abs(x) / half) - 0.1
            if yl > 0.3:
                hd.oblock(p, fm, (x, yl / 2 + 0.03, 0.022), (0.04, yl, 0.045), slot, facet=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ft.tube(p, (cx + sx * half, cy + sy * half, z_eave + fascia + 0.02), top + UP * 0.02, 0.05, slot, 6)
    return apex


def shed_roof(p, high, low, span: float, z_hi: float, z_lo: float, slot: str, trim: str, overhang: float = 0.3,
              thick: float = 0.14, spacing: float = 0.45) -> Matrix:
    """单坡顶：high/low 为高边与低边（墙线）中点 (x, y)，span 为沿檐长度；屋面板 + 低檐封檐板 + 立边咬口。返回坡面坐标系。"""
    hi, lo = Vector((high[0], high[1], z_hi)), Vector((low[0], low[1], z_lo))
    slope = (lo - hi).normalized()
    run = Vector((slope.x, slope.y, 0.0)).normalized()
    along = Vector((-run.y, run.x, 0.0))
    eave = lo + slope * (overhang / max(0.3, slope.dot(run)))
    top = hi - slope * 0.08
    m = fx.slope_frame(eave, along, top - eave)
    length = (top - eave).length
    width = span + 2 * overhang
    hd.oblock(p, m, (0, length / 2, -thick / 2), (width, length, thick), slot)
    hd.oblock(p, m, (0, 0.03, -thick / 2 - 0.03), (width, 0.06, thick + 0.12), trim, facet=True)
    fx.seams(p, m, width - 0.12, length - 0.06, slot, spacing)
    return m


def oculus(p, center, normal, radius: float, ring_slot: str, frame: str, segments: int = 12):
    """圆窗：石圈（环形截面）+ 玻璃圆片 + 十字棂。"""
    m = dk.axis(center, normal)
    r = radius
    ft.lathe(p, [(r, -0.06), (r + 0.16, -0.06), (r + 0.16, 0.06), (r, 0.06)], ring_slot, segments, matrix=m, soft=False, loop=True)
    glass_lathe(p, [(0.0, -0.1), (r + 0.02, -0.1), (r + 0.02, -0.07), (0.0, -0.07)], frame, segments, matrix=m, soft=False)
    for a in (0.0, math.pi / 2):
        hd.oblock(p, m @ Matrix.Rotation(a, 4, "Z"), (0, 0, -0.05), (2 * r, 0.05, 0.05), frame, facet=True)


def flagpole(p, x: float, y: float, height: float, pole: str, base: str, knob: str):
    """独立旗杆：两级石座 + 收分杆身 + 系绳耳 + 顶球；旗面由引擎另挂。"""
    box(p, (x, y, 0.2), (0.7, 0.7, 0.4), base, facet=False)
    box(p, (x, y, 0.5), (0.5, 0.5, 0.2), base, facet=False)
    ft.lathe(p, [(0.0, 0.6), (0.1, 0.6), (0.1, 0.75), (0.07, 0.8), (0.045, height), (0.0, height)], pole, 8, center=(x, y, 0), soft=True)
    ft.lathe(p, [(0.0, height - 0.02), (0.06, height + 0.02), (0.08, height + 0.1), (0.06, height + 0.18), (0.0, height + 0.21)],
             knob, 8, center=(x, y, 0), soft=True)
    box(p, (x + 0.08, y, 1.5), (0.06, 0.03, 0.18), pole)
    ft.tube(p, (x + 0.06, y, height - 0.15), (x + 0.07, y, 1.55), 0.005, pole, 3, soft=False)


def sandbag(p, at, yaw: float, slot: str, rng: random.Random, length: float = 0.62, width: float = 0.36, height: float = 0.17):
    """低面数沙袋：五边截面三环放样（平滑后呈鼓包），两端扎口收窄，底面平贴。"""
    m = ft.place(at, yaw + rng.uniform(-0.08, 0.08), 0.0, rng.uniform(-0.03, 0.03))
    rings = [[p.bm.verts.new(m @ Vector((x, y * width * sw, z * height * sh))) for y, z in BAG]
             for x, sw, sh in ((-length / 2, 0.7, 0.62), (0.0, 1.0, 1.0), (length / 2, 0.7, 0.62))]
    k = len(BAG)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(k):
            ft._face(p, (r0[i], r0[(i + 1) % k], r1[(i + 1) % k], r1[i]), slot, True)
    ft._face(p, list(reversed(rings[0])), slot, True)
    ft._face(p, rings[-1], slot, True)


def crate(p, x: float, y: float, z: float, size, yaw: float, slot: str, bands: str | None = None):
    """木箱：箱体（倒角）+ 上下两道外箍（facet）。"""
    sx, sy, sz = size
    m = Matrix.Translation((x, y, z + sz / 2)) @ Matrix.Rotation(yaw, 4, "Z")
    hd.oblock(p, m, (0, 0, 0), (sx, sy, sz), slot)
    for dz in (-sz / 2 + 0.06, sz / 2 - 0.06):
        hd.oblock(p, m, (0, 0, dz), (sx + 0.03, sy + 0.03, 0.06), bands or slot, facet=True)


def lantern_box(p, at, size: float, body: str, glass_slot: str):
    """方形铜框灯：顶帽 + 四角柱 + 玻璃芯（标记玻璃）+ 底托；at 为顶部吊点。"""
    x, y, z = at
    s = size
    ft.lathe(p, [(0.0, z - 0.02), (s * 0.85, z - 0.08), (s * 0.85, z - 0.11), (0.0, z - 0.11)], body, 4,
             matrix=Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.pi / 4, 4, "Z"), soft=False)
    ft.lathe(p, [(0.0, z + 0.03), (0.03, z + 0.03), (0.03, z - 0.02), (0.0, z - 0.02)], body, 6, center=(x, y, 0), soft=False)
    p.mark_glass(box(p, (x, y, z - 0.11 - s * 0.6), (s * 0.9, s * 0.9, s * 1.2), glass_slot))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(p, (x + sx * s * 0.47, y + sy * s * 0.47, z - 0.11 - s * 0.6), (0.03, 0.03, s * 1.2), body)
    box(p, (x, y, z - 0.13 - s * 1.2), (s * 1.0, s * 1.0, 0.05), body)
