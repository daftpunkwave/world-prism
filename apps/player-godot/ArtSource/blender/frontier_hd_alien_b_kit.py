"""泊星者（alien-b 组）HD 资产共享构件：材质槽、网格回转壳、标尺刻度站位与截面、倒角/收分多边形板、倒角六边形门洞、
密封货箱、冷光点、六边形台座与导管。

核心职责：给居住舱、管廊、粮仓、甲板、锚桩与天线阵列提供统一的造型语言——浅色哑光复合材料主体 + 深色合金结构 +
          0.6 米节距的浅接缝（每 3 道一圈凸起的深色“大刻度”环，像标尺刻度）+ 内嵌冷青光带；全部写入同一 frontier_kit.Piece。
交互契约：new_piece(key, grate) 登记材质并返回 Piece（wall=复合材料、roof=深色合金、trim=格栅或深色合金、glow=anchor-light）；
          revolve() 按 (站位, 角度) 网格生成回转壳，可逐面指定槽、逐点内缩，同位顶点自动合并；ruler_stations() + angle_ring()
          + shell() 组成带内嵌光带的标尺壳；ruler_profile() 返回 lathe 截面与逐段槽；坐标为 Blender 局部（Z 上、−Y 为正面）。
约束与禁忌：冷光槽只给发光面；不写文字；不用随机数；不改共享套件；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

COMPOSITE = ("trim.metal.composite", (0.78, 0.80, 0.82), 2.0, 0.25)
DARK = ("trim.metal.dark-plates", (0.24, 0.26, 0.29), 1.5, 0.85)
GRATE = ("trim.metal.walkway", (0.45, 0.47, 0.5), 1.0, 0.6)
LIGHT = ("trim.metal.composite", (0.55, 0.92, 1.0), 1.0, 0.0, {"role": "anchor-light"})
PITCH = 0.6   # 接缝节距（标尺小刻度）
MAJOR = 3     # 每 3 个小刻度一道凸起大刻度环（1.8 米）


def new_piece(key: str, grate: bool = False) -> Piece:
    """登记 hull / alloy / [grate] / light 槽，返回对象名为 bld.<key> 的 Piece。"""
    specs = [("hull", *COMPOSITE), ("alloy", *DARK)]
    if grate:
        specs.append(("grate", *GRATE))
    specs.append(("light", *LIGHT))
    names = hd.materials(key, *specs)
    return Piece(f"bld.{key}", names[0], names[1], names[2] if grate else names[1], glow=names[-1])


def child_piece(p: Piece, name: str) -> Piece:
    """与主体共用材质槽的子对象（如转子 Rotor）。"""
    return Piece(name, p.wall, p.roof, p.trim, glow=p.glow)


def frame(origin, x_axis, y_axis) -> Matrix:
    """由 x、y 两轴（自动正交化）组成右手系，z = x × y。"""
    x = Vector(x_axis).normalized()
    y = Vector(y_axis)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    o = Vector(origin)
    return Matrix(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1)))


def axis(origin, direction) -> Matrix:
    """局部 +Z 指向 direction 的坐标系（回转体、圆环、灯）。"""
    return Matrix.Translation(Vector(origin)) @ UP.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()


def facing(cx: float, cy: float, yaw: float, z0: float = 0.0) -> Matrix:
    """墙面坐标系：x 沿墙、y 为外法线（yaw=0 时朝 −Y 正面）、z 向上。"""
    return Matrix.Translation((cx, cy, z0)) @ Matrix.Rotation(math.pi + yaw, 4, "Z")


# ---------------------------------------------------------------------------
# 回转壳与标尺截面
# ---------------------------------------------------------------------------

def x_axis(zc: float, yc: float = 0.0):
    """绕 X 轴的回转位置函数：角 0 指向 +Y、90° 指向 +Z。"""
    return lambda s, r, a: Vector((s, yc + r * math.cos(a), zc + r * math.sin(a)))


def revolve(p: Piece, stations, angles, place, slot_of, offset_of=None, soft: bool = True, loop: bool = False) -> list:
    """回转壳：stations=[(s, r)] 沿轴站位，angles=[a] 一周角度（可重复以做台阶），place(s, r, a)->Vector。
    slot_of(i, j) 给出站位 i→i+1、角度 j→j+1 网格面的槽；offset_of(i, j) 给出该点的径向偏移（内嵌光带）。
    同位顶点合并（极点、重复站位），退化面自动丢弃。loop=True 时站位首尾相连（带内壁的管）。"""
    cache = {}

    def vert(q):
        key = (round(q[0], 4), round(q[1], 4), round(q[2], 4))
        v = cache.get(key)
        if v is None:
            v = cache[key] = p.bm.verts.new(q)
        return v

    grid = [[vert(place(s, max(0.0, r + (offset_of(i, j) if offset_of else 0.0)), a)) for j, a in enumerate(angles)]
            for i, (s, r) in enumerate(stations)]
    n, m = len(stations), len(angles)
    faces = []
    for i in range(n if loop else n - 1):
        i2 = (i + 1) % n
        for j in range(m):
            j2 = (j + 1) % m
            try:
                f = ft._face(p, (grid[i][j], grid[i][j2], grid[i2][j2], grid[i2][j]), slot_of(i, j), soft)
            except ValueError:
                f = None
            if f is not None:
                faces.append(f)
    return faces


RIB_HALF = 0.07
GROOVE_HALF, GROOVE_DEPTH = 0.025, 0.022
WIN_INSET = 0.035


def ruler_stations(s0: float, s1: float, r_of, origin: float = 0.0, win=None, rib_proud: float = 0.04, rib: str = "alloy",
                   extra=()):
    """标尺刻度站位 [(s, r, win, kind)]（kind 为到下一站位的段：hull / alloy）：s=origin+0.6m 处刻度，m 为 3 的倍数时是
    凸起倒角环（槽 rib），其余为浅槽；win=(a, b) 区间内的点标 win=True（供光带内缩）。r_of(s) 允许收分，
    extra 为曲面处补的普通站位。"""
    feats = []
    m = math.ceil((s0 - origin) / PITCH - 1e-6)
    while origin + PITCH * m <= s1 + 1e-6:
        feats.append((origin + PITCH * m, "rib" if m % MAJOR == 0 else "groove"))
        m += 1
    feats += [(s, "plain") for s in extra if s0 < s < s1 and all(abs(s - f[0]) > 0.1 for f in feats)]
    if win is not None:
        feats += [(win[0], "on"), (win[1], "off")]
    feats.sort()
    first = feats[0][0] - (RIB_HALF if feats[0][1] == "rib" else GROOVE_HALF) if feats else s0
    out = [(min(s0, first), r_of(min(s0, first)), False, "hull")]
    lit = False
    for s, kind in feats:
        if kind in ("on", "off"):
            lit = kind == "on"
            out += [(s, r_of(s), not lit, "hull"), (s, r_of(s), lit, "hull")]
        elif kind == "plain":
            out.append((s, r_of(s), lit, "hull"))
        elif kind == "groove":
            a, b = s - GROOVE_HALF, s + GROOVE_HALF
            out += [(a, r_of(a), lit, "hull"), (a, r_of(a) - GROOVE_DEPTH, lit, "hull"), (b, r_of(b) - GROOVE_DEPTH, lit, "hull"),
                    (b, r_of(b), lit, "hull")]
        else:
            a, b, c = s - RIB_HALF, s + RIB_HALF, 0.025
            out += [(a, r_of(a), lit, rib), (a + c, r_of(a + c) + rib_proud, False, rib),
                    (b - c, r_of(b - c) + rib_proud, False, rib), (b, r_of(b), lit, "hull")]
    last = out[-1][0]
    if s1 > last + 1e-6:
        out.append((s1, r_of(s1), False, "hull"))
    # 同位站位只留后一个（其段槽才是下一段真正的槽）。
    return [q for k, q in enumerate(out) if k == len(out) - 1 or q[:3] != out[k + 1][:3]]


def mirror_stations(right):
    """右端站位（s 递增，kind 为到下一站位的段）镜像成左端（s 递增）。"""
    return [(-right[k][0], right[k][1], right[k][2], right[k - 1][3] if k > 0 else "hull") for k in range(len(right) - 1, -1, -1)]


def angle_ring(segments: int, bands=(), start: float = 0.0):
    """一周角度（度）[(a, inband)]：均分角去掉落在光带内的，光带两边界各放两次（外、内）以做内嵌台阶。"""
    out = [(start + 360.0 * k / segments, 0, False) for k in range(segments)]
    out = [o for o in out if not any(b0 - 1e-6 <= o[0] <= b1 + 1e-6 for b0, b1 in bands)]
    for b0, b1 in bands:
        out += [(b0, 0, False), (b0, 1, True), (b1, 0, True), (b1, 1, False)]
    out.sort()
    return [(a, inb) for a, _, inb in out]


def shell(p: Piece, stations, angles, place, belly=None, slots=None, inset: float = WIN_INSET, loop: bool = False,
          soft: bool = True) -> list:
    """标尺回转壳：stations 来自 ruler_stations（可拼接端部），angles 来自 angle_ring；win 站位 × 光带角内缩并用光槽；
    belly=(a0, a1) 角度区（度）用 alloy；slots 覆盖 kind→槽（缺省 hull=wall、alloy=roof、light=glow）。"""
    rad = [math.radians(a) for a, _ in angles]
    inb = [b for _, b in angles]
    n_a, n_s = len(angles), len(stations)
    kinds = {"hull": p.wall, "alloy": p.roof, "light": p.glow, **(slots or {})}

    def offset(i, j):
        return -inset if stations[i][2] and inb[j] else 0.0

    def slot_of(i, j):
        kind = stations[i][3]
        if kind != "hull":
            return kinds[kind]
        j2 = (j + 1) % n_a
        if inb[j] and inb[j2] and stations[i][2] and stations[(i + 1) % n_s][2]:
            return kinds["light"]
        if belly is not None:
            a = (angles[j][0] + angles[j2][0] + (360.0 if j2 == 0 else 0.0)) / 2
            if belly[0] <= a <= belly[1]:
                return kinds["alloy"]
        return kinds["hull"]

    return revolve(p, [(s[0], s[1]) for s in stations], rad, place, slot_of, offset, soft=soft, loop=loop)


def ruler_profile(r_of, z0: float, z1: float, hull: str, band: str, light: str, pitch: float = PITCH, major: int = MAJOR,
                  depth: float = 0.022, groove: float = 0.045, proud: float = 0.045, band_w: float = 0.16,
                  lights=(), phase: int = 1):
    """lathe 截面（自下而上 (r, z)）：z0..z1 之间每 pitch 一道浅槽、每 major 道换成凸起倒角环（band 槽），
    lights=[(z中心, 高)] 处为内嵌光带（light 槽，挤掉相邻刻度）。返回 (profile, 逐段槽)。"""
    events = []
    k = phase
    while z0 + pitch * k < z1 - pitch * 0.4:
        z = z0 + pitch * k
        kind = "band" if k % major == 0 else "groove"
        events.append((z, kind, band_w if kind == "band" else groove))
        k += 1
    for zc, h in lights:
        events = [e for e in events if abs(e[0] - zc) > (h + e[2]) / 2 + 0.06]
        events.append((zc, "light", h))
    events.sort()
    prof, seg = [(r_of(z0), z0)], []

    def add(r, z, slot):
        prof.append((r, z))
        seg.append(slot)

    for zc, kind, w in events:
        a, b = zc - w / 2, zc + w / 2
        ra, rb = r_of(a), r_of(b)
        add(ra, a, hull)
        if kind == "groove":
            add(ra - depth, a, hull)
            add(rb - depth, b, hull)
            add(rb, b, hull)
        elif kind == "band":
            c = min(proud * 0.7, w * 0.3)
            add(ra + proud, a + c, band)
            add(rb + proud, b - c, band)
            add(rb, b, band)
        else:
            add(ra - depth * 1.4, a, hull)
            add(rb - depth * 1.4, b, light)
            add(rb, b, hull)
    add(r_of(z1), z1, hull)
    return prof, seg


# ---------------------------------------------------------------------------
# 多边形板与环框
# ---------------------------------------------------------------------------

def hexagon(radius: float, start: float = 0.0, center=(0.0, 0.0)) -> list:
    return [(center[0] + radius * math.cos(start + k * math.pi / 3), center[1] + radius * math.sin(start + k * math.pi / 3))
            for k in range(6)]


def inset_polygon(pts, d: float) -> list:
    """凸多边形（逆时针）各边向内平移 d 后的新角点。"""
    n = len(pts)
    lines = []
    for i in range(n):
        a, b = Vector(pts[i]), Vector(pts[(i + 1) % n])
        e = (b - a).normalized()
        lines.append((a + Vector((-e.y, e.x)) * d, e))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1.x * d2.y - d1.y * d2.x
        if abs(den) < 1e-9:
            out.append((p2.x, p2.y))
            continue
        t = ((p2.x - p1.x) * d2.y - (p2.y - p1.y) * d2.x) / den
        q = p1 + d1 * t
        out.append((q.x, q.y))
    return out


def plate(p: Piece, poly, z0: float, z1: float, slot: str, chamfer: float = 0.0, bottom: bool = False, bevel: bool = False,
          m: Matrix | None = None, taper: float = 0.0) -> list:
    """水平多边形板（逆时针 poly）：z0..z1，可选顶边倒角、侧壁收分（顶面各边内收 taper）；m 给定时整体变换。返回顶面。"""
    m = m or Matrix()
    rings = [(poly, z0)]
    top = inset_polygon(poly, taper) if taper else poly
    if chamfer > 0:
        rings += [(top, z1 - chamfer), (inset_polygon(top, chamfer), z1)]
    else:
        rings.append((top, z1))
    verts = [[p.bm.verts.new(m @ Vector((x, y, z))) for x, y in pts] for pts, z in rings]
    n = len(poly)
    out = []
    for lo, hi in zip(verts[:-1], verts[1:]):
        for i in range(n):
            j = (i + 1) % n
            out.append(ft._face(p, (lo[i], lo[j], hi[j], hi[i]), slot, False))
    top = ft._face(p, verts[-1], slot, False)
    out.append(top)
    if bottom:
        out.append(ft._face(p, list(reversed(verts[0])), slot, False))
    if bevel:
        for f in out:
            if f is not None:
                f[p.soft] = 0
    return [top]


def ring_frame(p: Piece, m: Matrix, outer, inner, y0: float, y1: float, slot: str, bevel: bool = False) -> None:
    """局部 XZ 平面的多边形环（外框 outer、内洞 inner，点数相同）沿局部 Y 从 y0 拉到 y1（门框、对接环）。"""
    def ring(poly, y):
        return [p.bm.verts.new(m @ Vector((x, y, z))) for x, z in poly]
    o0, o1, i0, i1 = ring(outer, y0), ring(outer, y1), ring(inner, y0), ring(inner, y1)
    n = len(outer)
    faces = []
    for a in range(n):
        b = (a + 1) % n
        faces += [ft._face(p, (o0[a], o0[b], o1[b], o1[a]), slot, False), ft._face(p, (i0[b], i0[a], i1[a], i1[b]), slot, False),
                  ft._face(p, (o1[a], o1[b], i1[b], i1[a]), slot, False), ft._face(p, (o0[b], o0[a], i0[a], i0[b]), slot, False)]
    if bevel:
        for f in faces:
            f[p.soft] = 0


def portal_outline(w: float, h: float, c: float, z0: float = 0.0) -> list:
    """倒角六边形门洞轮廓（局部 XZ，逆时针）：底边平直、上两角斜切。"""
    return [(-w / 2, z0), (w / 2, z0), (w / 2, z0 + h - c), (w / 2 - c, z0 + h), (-w / 2 + c, z0 + h), (-w / 2, z0 + h - c)]


def portal(p: Piece, m: Matrix, w: float, h: float, depth: float, back: float, frame_w: float = 0.2, recess: float = 0.14,
           chamfer: float | None = None, z0: float = 0.0) -> float:
    """倒角六边形气闸门：深色合金门框环（局部 y 从 −back 到 depth）+ 内凹复合材料门扇（中缝）+ 门楣内嵌冷光条。
    m 为墙面坐标系（x 沿墙、y 外法线、z 向上）；返回门洞净高。"""
    c = chamfer if chamfer is not None else w * 0.28
    outer = portal_outline(w, h, c, z0)
    inner = portal_outline(w - 2 * frame_w, h - frame_w * 1.6, max(0.05, c - frame_w * 0.4), z0 + frame_w * 0.6)
    ring_frame(p, m, outer, inner, -back, depth, p.roof, bevel=True)
    hd.prism(p, m, inner, -back, depth - recess, p.wall)
    hd.prism(p, m, [(-0.012, inner[0][1] + 0.02), (0.012, inner[0][1] + 0.02), (0.012, inner[3][1] - 0.25), (-0.012, inner[3][1] - 0.25)],
             depth - recess - 0.02, depth - recess + 0.012, p.roof)
    top = inner[3][1] - 0.12
    hd.oblock(p, m, (0.0, depth - recess + 0.01, top), (w - 2 * frame_w - 0.3, 0.03, 0.06), p.glow, facet=True)
    return inner[3][1] - inner[0][1]


# ---------------------------------------------------------------------------
# 小件：密封箱、冷光点、六边形台座、细杆
# ---------------------------------------------------------------------------

def sealed_case(p: Piece, base, yaw: float, size=(0.8, 1.3, 0.7), light: bool = True) -> None:
    """密封货箱：倒角八边截面的复合材料箱体（沿局部 Y 长）+ 两端深色护角 + 侧面一道冷光状态条。base 为底面中心。"""
    w, length, h = size
    m = Matrix.Translation(Vector(base)) @ Matrix.Rotation(yaw, 4, "Z")
    c = min(w, h) * 0.18
    body = [(-w / 2, c), (-w / 2 + c, 0.0), (w / 2 - c, 0.0), (w / 2, c), (w / 2, h - c), (w / 2 - c, h), (-w / 2 + c, h), (-w / 2, h - c)]
    hd.prism(p, m, list(reversed(body)), -length / 2 + 0.08, length / 2 - 0.08, p.wall)
    cap = [(x * 1.06, (z - h / 2) * 1.06 + h / 2) for x, z in body]
    for y0, y1 in ((-length / 2, -length / 2 + 0.14), (length / 2 - 0.14, length / 2)):
        hd.prism(p, m, list(reversed(cap)), y0, y1, p.roof)
    if light:
        hd.oblock(p, m, (w / 2 + 0.005, 0.0, h * 0.62), (0.02, length * 0.5, 0.05), p.glow, facet=True)


def light_dot(p: Piece, center, normal, radius: float = 0.08, depth: float = 0.03, segments: int = 8) -> None:
    m = axis(center, normal)
    ft.lathe(p, [(0.0, -depth), (radius, -depth), (radius, 0.0), (0.0, 0.0)], p.glow, segments, matrix=m, soft=False)


def hex_base(p: Piece, center, flat: float, z_bottom: float, z_top: float, slot: str, chamfer: float = 0.12,
             start: float = 0.0, top_slot: str | None = None) -> float:
    """倒角六边形台座（lathe 6 段）：across-flats=flat，底部可埋入地下；返回外接圆半径。"""
    r = flat / math.sqrt(3.0)
    prof = [(0.0, z_bottom), (r, z_bottom), (r, z_top - chamfer), (r - chamfer, z_top), (0.0, z_top)]
    slots = [slot, slot, slot, top_slot or slot]
    m = Matrix.Translation(Vector((center[0], center[1], 0.0))) @ Matrix.Rotation(start, 4, "Z")
    ft.lathe(p, prof, slots, 6, matrix=m, soft=False)
    return r


def rod(p: Piece, a, b, radius: float, slot: str, segments: int = 6, radius_end: float | None = None) -> None:
    ft.tube(p, Vector(a), Vector(b), radius, slot, segments, soft=True, radius_end=radius_end)


def conduit(p: Piece, pts, radius: float, slot: str, samples: int = 3, segments: int = 8) -> list:
    """圆滑走线的导管（Catmull-Rom 过控制点）。"""
    path = ft.curve([Vector(q) for q in pts], samples)
    ft.sweep(p, path, radius, slot, segments)
    return path
