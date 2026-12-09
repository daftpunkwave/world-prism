"""泊星者残轨场（alien-c 组）残骸共享构件：材质槽、夹层蒙皮板、等距接缝瓦板、分槽棱柱梁、线缆扇、六角垫木垛、
拆下板材堆、编号牌、撞击土堤与土块、地下裁切与居中。

核心职责：给坠落桁柱、环壳弧段与断轨提供统一的“高等文明轨道设施残骸”语言——浅色哑光复合材料蒙皮（0.6 米节距接缝）+
          深色合金结构与夹层芯（板边一律露出深色芯层，像层压板）+ 极少量残存冷光；泊星者拆解痕迹（整齐切口、码放的拆下板、
          编号牌、六角合金垫木）；地面撞击土堤用泥土槽。全部写入同一 frontier_kit.Piece，由 kit_hd.finish_hd 收尾。
交互契约：new_piece(key) 登记 hull / alloy / [ground] / light 四槽（与 alien-b 共用 COMPOSITE、DARK、LIGHT 元组；
          Piece.wall=hull、roof=alloy、trim=ground、glow=light）；局部坐标系函数一律 x 沿宽、y 沿长、z 为外法线；
          clip_below() 把 z 以下的几何整片裁掉（埋入端）；recenter() 把 0.25 米以上部分的 XY 包围盒中心移到原点。
约束与禁忌：不用 trim.metal.painted、不用锈蚀材质；冷光槽只给残存灯条/端口；随机数由调用方传入固定种子的
          random.Random；不写文字（编号牌用刻度短杠表示）；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

import bmesh
from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_hd_alien_b_kit as ak
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import FACETED, Piece

GROUND = ("env.grayharbor.mud", (0.5, 0.46, 0.42), 3.0, 0.0)
PITCH = ak.PITCH
MAJOR_PITCH = ak.PITCH * ak.MAJOR


def new_piece(key: str, ground: bool = True) -> Piece:
    """登记 hull / alloy / [ground] / light 槽，返回对象名为 bld.<key> 的 Piece。"""
    specs = [("hull", *ak.COMPOSITE), ("alloy", *ak.DARK)]
    if ground:
        specs.append(("ground", *GROUND))
    specs.append(("light", *ak.LIGHT))
    names = hd.materials(key, *specs)
    return Piece(f"bld.{key}", names[0], names[1], names[2] if ground else names[1], glow=names[-1])


def frame(origin, x_axis, y_axis) -> Matrix:
    return ak.frame(origin, x_axis, y_axis)


# ---------------------------------------------------------------------------
# 板：夹层板、等距接缝瓦板、卷曲剥落板
# ---------------------------------------------------------------------------

def slab(p: Piece, m: Matrix, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, top: str, side: str,
         bottom: str | None = None, chamfer: float = 0.0, skew=None) -> list:
    """局部长方体板：顶面（+z）用 top 槽，四周侧面（层压板边）用 side 槽，底面用 bottom（缺省 side）。
    chamfer>0 时顶边斜切一圈；skew(x, y) 可给顶点额外 z 偏移（弯折）。全部不倒角。返回顶面。"""
    def v(x, y, z):
        dz = skew(x, y) if skew else 0.0
        return p.bm.verts.new(m @ Vector((x, y, z + dz)))

    c = min(chamfer, (x1 - x0) * 0.3, (y1 - y0) * 0.3, (z1 - z0) * 0.6)
    lo = [v(x0, y0, z0), v(x1, y0, z0), v(x1, y1, z0), v(x0, y1, z0)]
    if c > 0:
        mid = [v(x0, y0, z1 - c), v(x1, y0, z1 - c), v(x1, y1, z1 - c), v(x0, y1, z1 - c)]
        hi = [v(x0 + c, y0 + c, z1), v(x1 - c, y0 + c, z1), v(x1 - c, y1 - c, z1), v(x0 + c, y1 - c, z1)]
        layers = [(lo, mid, side), (mid, hi, top)]
    else:
        hi = [v(x0, y0, z1), v(x1, y0, z1), v(x1, y1, z1), v(x0, y1, z1)]
        layers = [(lo, hi, side)]
    for a, b, slot in layers:
        for i in range(4):
            j = (i + 1) % 4
            ft._face(p, (a[i], a[j], b[j], b[i]), slot, False)
    top_face = ft._face(p, hi, top, False)
    ft._face(p, list(reversed(lo)), bottom or side, False)
    return [top_face]


def tiles(p: Piece, m: Matrix, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, top: str, side: str,
          origin: float = 0.0, gap: float = 0.025, chamfer: float = 0.015, skew=None, top_of=None) -> list:
    """蒙皮瓦板：y0..y1 按 origin + 0.6k 处的接缝切开（缝宽 gap），每块是露深色芯边的夹层板；top_of(i) 可逐块换顶面槽。
    返回各块 (y0, y1)。"""
    cuts = [origin + PITCH * k for k in range(math.ceil((y0 - origin) / PITCH), math.floor((y1 - origin) / PITCH) + 1)]
    edges = [y0] + [c for c in cuts if y0 + 0.15 < c < y1 - 0.15] + [y1]
    out = []
    for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        a2 = a + (gap / 2 if a != y0 else 0.0)
        b2 = b - (gap / 2 if b != y1 else 0.0)
        slab(p, m, x0, x1, a2, b2, z0, z1, top_of(i) if top_of else top, side, chamfer=chamfer, skew=skew)
        out.append((a2, b2))
    return out


def curl_panel(p: Piece, m: Matrix, width: float, length: float, thick: float, curl: float, top: str, side: str,
               rows: int = 6, twist: float = 0.0) -> None:
    """自铰边（局部 y=0）卷起剥落的蒙皮板：沿 y 方向以曲率 curl（弧度总量）向外（+z）卷，twist 让两侧卷度不同。
    外表面 top、内表面与板边 side（深色芯层）。"""
    cols = 2
    grid = []
    for r in range(rows + 1):
        t = r / rows
        row = []
        for c in range(cols + 1):
            u = c / cols - 0.5
            ang = curl * t * (1.0 + twist * u)
            rad = length / max(abs(curl), 1e-3)
            if abs(curl) < 1e-3:
                y, z = length * t, 0.0
            else:
                y, z = rad * math.sin(ang), rad * (1.0 - math.cos(ang))
            row.append(m @ Vector((u * width, y, z)))
        grid.append(row)
    before = len(p.bm.faces)
    ft.panel(p, grid, thick, top, soft=False)
    p.bm.faces.ensure_lookup_table()
    inner = p.builder.slot(side)
    for k, f in enumerate(p.bm.faces[before:]):
        # ft.panel 先按单元交替建外面、内面，最后建板边：内面与板边都露深色芯层。
        if k % 2 == 1 or k >= rows * cols * 2 or min(e.calc_length() for e in f.edges) < thick * 1.5:
            f.material_index = inner


# ---------------------------------------------------------------------------
# 分槽棱柱梁（轨梁、整流段）
# ---------------------------------------------------------------------------

def beam(p: Piece, m: Matrix, stations, prof, slot_of, caps=(None, None), soft: bool = False, warp=None) -> list:
    """局部 x 向棱柱梁：stations=[(x, scale)]，prof=[(y, z)]（逆时针，外法线朝外），slot_of(i, j) 给站位段 i、截面边 j 的槽；
    warp(i, j, Vector)->Vector 可逐点扰动（撕裂端参差）。caps 给两端封口槽（None 不封）。返回各环顶点。"""
    rings = []
    for i, (x, k) in enumerate(stations):
        ring = []
        for j, (y, z) in enumerate(prof):
            q = Vector((x, y * k, z * k))
            if warp:
                q = warp(i, j, q)
            ring.append(p.bm.verts.new(m @ q))
        rings.append(ring)
    n = len(prof)
    for i in range(len(rings) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            ft._face(p, (rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]), slot_of(i, j), soft)
    if caps[0]:
        ft._face(p, list(reversed(rings[0])), caps[0], False)
    if caps[1]:
        ft._face(p, rings[-1], caps[1], False)
    return rings


def chamfer_rect(w: float, h: float, c: float, z0: float = 0.0) -> list:
    """倒角矩形截面（局部 (y, z)，逆时针，底边在 z0）。"""
    return [(-w / 2 + c, z0), (w / 2 - c, z0), (w / 2, z0 + c), (w / 2, z0 + h - c), (w / 2 - c, z0 + h), (-w / 2 + c, z0 + h),
            (-w / 2, z0 + h - c), (-w / 2, z0 + c)]


# ---------------------------------------------------------------------------
# 线缆、垫木、板堆、编号牌
# ---------------------------------------------------------------------------

def cable_fan(p: Piece, origin, direction, ground_z: float, count: int, rng: random.Random, slot: str, spread: float = 0.9,
              reach=(1.2, 2.8), radius=(0.025, 0.06), segments: int = 5, slot_alt: str | None = None) -> list:
    """撕裂端扇形散开的线缆/光纤束：从 origin 附近沿 direction 伸出、向四周张开后受重力垂落到 ground_z 并在地面拖一段。
    返回各缆落地点。slot_alt 给定时约三分之一的缆用它（浅色护套）。"""
    d = Vector(direction).normalized()
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-3:
        side = Vector((1, 0, 0))
    side.normalize()
    up = side.cross(d).normalized()
    o = Vector(origin)
    ends = []
    for k in range(count):
        a = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / count
        rr = rng.uniform(0.05, 0.25)
        start = o + side * (math.cos(a) * rr) + up * (math.sin(a) * rr)
        fan = (side * math.cos(a) + up * math.sin(a)) * spread * rng.uniform(0.5, 1.2)
        reach_k = rng.uniform(*reach)
        p1 = start + d * (reach_k * 0.35) + fan * 0.5
        p2 = start + d * (reach_k * 0.75) + fan
        p2.z = max(ground_z + 0.3, p2.z - reach_k * 0.35)
        land = Vector((p2.x + d.x * 0.5 + fan.x * 0.4, p2.y + d.y * 0.5 + fan.y * 0.4, ground_z + 0.03))
        tail = land + Vector((d.x, d.y, 0.0)).normalized() * rng.uniform(0.3, 0.8) + Vector((fan.x, fan.y, 0.0)) * 0.3
        tail.z = ground_z + 0.03
        pts = [start - d * 0.3, start, p1, p2, land, tail]
        r = rng.uniform(*radius)
        use = slot_alt if slot_alt and k % 3 == 1 else slot
        ft.sweep(p, ft.curve(pts, 3), r, use, segments, soft=True)
        ends.append(tail)
    return ends


def cable_drape(p: Piece, origin, direction, ground_z: float, count: int, rng: random.Random, slot: str,
                slot_alt: str | None = None, out=(0.3, 0.9), back=(0.6, 2.6), radius=(0.035, 0.08), segments: int = 6) -> None:
    """从高处撕裂端垂下的粗线缆：先沿 direction 伸出一小段，再成弧垂落并回卷到端头下方地面上盘一段（不外伸出占地）。"""
    d = Vector(direction).normalized()
    dp = Vector((d.x, d.y, 0.0)).normalized()
    side = Vector((-dp.y, dp.x, 0.0))
    o = Vector(origin)
    for k in range(count):
        a = 2 * math.pi * k / count + rng.uniform(-0.3, 0.3)
        lat = side * (math.cos(a) * rng.uniform(0.1, 0.35))
        start = o + lat + Vector((0, 0, math.sin(a) * 0.25))
        spread = side * rng.uniform(-1.6, 1.6)
        p1 = start + d * rng.uniform(*out) + lat * 0.8
        h = max(0.3, p1.z - ground_z)
        p2 = p1 + Vector((0, 0, -h * 0.55)) + spread * 0.3 - dp * 0.2
        land = Vector((start.x, start.y, ground_z + 0.04)) - dp * rng.uniform(*back) + spread * 0.7
        tail = land - dp * rng.uniform(0.3, 0.9) + side * rng.uniform(-0.8, 0.8)
        tail.z = ground_z + 0.04
        r = rng.uniform(*radius)
        use = slot_alt if slot_alt and k % 3 == 1 else slot
        ft.sweep(p, ft.curve([start - d * 0.3, start, p1, p2, land, tail], 3), r, use, segments, soft=True)


def fibre_fan(p: Piece, origin, direction, count: int, rng: random.Random, slot: str, length=(0.5, 1.2),
              spread: float = 0.7) -> None:
    """撕裂断口处炸开的细光纤束：短、细、向四周张开并略下垂。"""
    d = Vector(direction).normalized()
    side = d.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
    up = side.cross(d).normalized()
    o = Vector(origin)
    for k in range(count):
        a = 2 * math.pi * k / count + rng.uniform(-0.2, 0.2)
        fan = side * math.cos(a) + up * math.sin(a)
        n = rng.uniform(*length)
        q0 = o + fan * rng.uniform(0.05, 0.2)
        q1 = q0 + d * (n * 0.5) + fan * (n * spread * 0.4)
        q2 = q0 + d * n + fan * (n * spread) - Vector((0, 0, n * 0.35))
        ft.sweep(p, ft.curve([q0, q1, q2], 2), rng.uniform(0.012, 0.022), slot, 4, soft=True)


def crib(p: Piece, center, yaw: float, layers: int, slot: str, length: float = 1.5, bar: float = 0.26,
         end_slot: str | None = None) -> float:
    """六角截面合金垫木垛：每层两根、上下层交叉；端面可用 end_slot（浅色端帽）。返回顶面高度。"""
    c = Vector(center)
    z = c.z
    r = bar / math.sqrt(3.0)
    for k in range(layers):
        a = yaw + (math.pi / 2 if k % 2 else 0.0)
        along = Vector((math.cos(a), math.sin(a), 0.0))
        across = Vector((-along.y, along.x, 0.0))
        for s in (-1, 1):
            mid = c + across * (s * length * 0.32)
            mid.z = z + bar * 0.5
            a0, a1 = mid - along * (length / 2), mid + along * (length / 2)
            ft.sweep(p, [a0, a1], r * 1.0, slot, 6, profile=ft.circle(6, math.pi / 6), soft=False,
                     normal_hint=(0, 0, 1))
            if end_slot:
                for q, sgn in ((a0, -1), (a1, 1)):
                    ft.sweep(p, [q, q + along * (0.035 * sgn)], r * 1.04, end_slot, 6, profile=ft.circle(6, math.pi / 6),
                             soft=False, normal_hint=(0, 0, 1))
        z += bar
    return z


def panel_stack(p: Piece, base, yaw: float, size, count: int, rng: random.Random, top: str, side: str,
                thick: float = 0.07) -> float:
    """拆下的蒙皮板整齐码放（略有错位）在两根垫木上；返回板堆顶面高度。"""
    w, length = size
    b = Vector(base)
    m0 = Matrix.Translation(b) @ Matrix.Rotation(yaw, 4, "Z")
    for s in (-1, 1):
        q = m0 @ Vector((0.0, s * length * 0.3, 0.0))
        ft.sweep(p, [q - (m0.to_3x3() @ Vector((w * 0.55, 0, 0))) + Vector((0, 0, 0.11)),
                     q + (m0.to_3x3() @ Vector((w * 0.55, 0, 0))) + Vector((0, 0, 0.11))],
                 0.13, side, 6, profile=ft.circle(6, math.pi / 6), soft=False, normal_hint=(0, 0, 1))
    z = 0.22
    for k in range(count):
        m = m0 @ Matrix.Translation((rng.uniform(-0.05, 0.05), rng.uniform(-0.06, 0.06), z)) @ Matrix.Rotation(
            rng.uniform(-0.04, 0.04), 4, "Z")
        tiles(p, m, -w / 2, w / 2, -length / 2, length / 2, 0.0, thick, top, side, origin=-length / 2, chamfer=0.012)
        z += thick + 0.004
    return b.z + z


def tag(p: Piece, m: Matrix, ticks: int = 3) -> None:
    """编号牌：浅色小牌（局部 XZ 面朝 −Y）+ 深色刻度短杠（代替数字）+ 一道深色挂扣。"""
    hd.oblock(p, m, (0.0, 0.0, 0.0), (0.24, 0.015, 0.15), p.wall, facet=True)
    for k in range(ticks):
        hd.oblock(p, m, (-0.07 + 0.045 * k, -0.01, -0.01 + (0.025 if k % 2 else 0.0)), (0.018, 0.01, 0.07 if k % 2 else 0.05),
                  p.roof, facet=True)
    hd.oblock(p, m, (0.0, 0.0, 0.09), (0.1, 0.02, 0.03), p.roof, facet=True)


def cut_line(p: Piece, m: Matrix, length: float, width: float = 0.03, proud: float = 0.006) -> None:
    """泊星者在待切位置划出的整齐切割线（深色细条，局部 x 向，贴在局部 z=0 表面）。"""
    hd.oblock(p, m, (0.0, 0.0, proud / 2), (length, width, proud + 0.004), p.roof, facet=True)


# ---------------------------------------------------------------------------
# 地面：撞击土堤、土块、裁切、居中
# ---------------------------------------------------------------------------

def berm(p: Piece, center, rx: float, ry: float, height: float, rng: random.Random, yaw: float = 0.0, skew: float = 0.0,
         segments: int = 14) -> None:
    """被犁起的泥土丘（略抬高，避免底部过深）。"""
    c = Vector(center)
    dk.mound(p, (c.x, c.y, c.z + 0.05), rx, ry, height, p.trim, rng, yaw=yaw, lumps=0.14, segments=segments, skew=skew)


def clods(p: Piece, center, spread: float, count: int, rng: random.Random, size=(0.25, 0.6), ring: float = 0.0,
          arc=(0.0, 2 * math.pi)) -> None:
    """散落的土块/冻土块：半埋于地面。ring>0 时沿半径 ring 的圆周（角度区间 arc）散布。"""
    c = Vector(center)
    for _ in range(count):
        a = rng.uniform(*arc)
        d = ring + rng.uniform(-spread, spread) if ring else rng.uniform(0, spread)
        s = rng.uniform(*size)
        q = (c.x + math.cos(a) * d, c.y + math.sin(a) * d, s * 0.18)
        ft.stone(p, q, (s, s * rng.uniform(0.6, 0.9), s * 0.55), p.trim, rng, yaw=rng.uniform(0, math.pi),
                 pitch=rng.uniform(-0.3, 0.3), chamfer=0.3)


def clip_below(p: Piece, z: float) -> None:
    """把 z 以下的全部几何裁掉（地下埋入端；截口在地下不可见）。"""
    bm = p.bm
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=(0.0, 0.0, z), plane_no=(0.0, 0.0, 1.0), clear_inner=True)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")


def recenter(p: Piece, above: float = -0.25) -> Vector:
    """平移使 above 以上部分（与构建驱动的占地口径一致）的 XY 包围盒中心落在原点；返回平移量。"""
    pts = [v.co for v in p.bm.verts if v.co.z >= above]
    lo = Vector((min(q.x for q in pts), min(q.y for q in pts), 0.0))
    hi = Vector((max(q.x for q in pts), max(q.y for q in pts), 0.0))
    shift = -(lo + hi) / 2
    p.transform(Matrix.Translation(shift))
    return shift


def facet_all_small(p: Piece, area: float = 0.06) -> None:
    for f in p.bm.faces:
        if f[p.soft] == 0 and f.calc_area() < area:
            f[p.soft] = FACETED
