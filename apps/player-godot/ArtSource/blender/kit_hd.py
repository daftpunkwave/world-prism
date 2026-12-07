"""城建高精度建筑（HD）共享构件：材质登记、带玻璃标记的统一收尾、斜接线脚、拱窗墙段、柱与栏杆、台阶。

核心职责：在 frontier_kit.Piece（继承 kit_architecture.Building，带玻璃/软面/UV 锁定面层与挂点）之上补齐精细建筑需要的
          构件：沿平面折线放样的斜接线脚（勒脚、腰线、檐口、女儿墙压顶）、半圆/弓形拱洞墙段（拱券石、拱心石、扇形亮子）、
          带柱础与柱头的圆柱、宝瓶栏杆、带踏步前缘的台阶；屋面、管线与附属件见 kit_hd_fixtures。
交互契约：所有函数把几何写入同一 Piece；墙段坐标系沿用 kit_architecture（x 沿墙、y 外法线、z 向上，墙体占 y∈[-t,0]）；
          玻璃面用 Piece.mark_glass 标记，finish_hd 写入 Mask.B 供引擎夜间窗光；Blender 内 −Y 为建筑正面（导出后为 +Z）。
约束与禁忌：不写可读文字；随机数由调用方传入固定种子的 random.Random；不使用负缩放；单文件 < 500 行。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import bmesh
import bpy
from mathutils import Matrix, Vector

import frontier_finish as ff
import frontier_kit as ft
import kit_architecture as kit
import wp_blender as wp
from frontier_kit import FACETED, UP, Piece

BOX_FACES = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))


# ---------------------------------------------------------------------------
# 材质、对象与收尾
# ---------------------------------------------------------------------------

def materials(asset: str, *specs) -> list[str]:
    """登记材质槽；每个 spec 为 (slot, surface, tint, uvMeters[, metallic[, extra dict]])。返回材质名列表（≤4）。"""
    names = []
    for spec in specs:
        slot, surface, tint, uv, *rest = spec
        metallic = rest[0] if rest else None
        extra = rest[1] if len(rest) > 1 else {}
        names.append(ft.bind(asset, slot, surface, tint, uv, metallic, **extra))
    return names


def new_piece(name: str, names: list[str]) -> Piece:
    """前三个槽映射到 wall/roof/trim，第四个（若有）作为附加槽。"""
    return Piece(name, names[0], names[1], names[2], glow=names[3] if len(names) > 3 else None)


DETAIL_NAME = "Detail"


def split_detail(obj, threshold: float):
    """把包围盒最大边 < threshold 的小连通块（瓦片、拱石、铆钉、灯具、杂物）分到子网格 Detail；玻璃块（遮罩 B）留在主体。
    引擎按画质给 Detail 设可见距离：近景完整，全城视角只画主体。返回 Detail 对象；没有可分的小块时返回 None。"""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    mask = bm.loops.layers.color.get(wp.MASK_ATTRIBUTE)
    seen: set[int] = set()
    small: set[int] = set()
    for face in bm.faces:
        if face.index in seen:
            continue
        stack, island = [face], []
        seen.add(face.index)
        while stack:
            f = stack.pop()
            island.append(f)
            for v in f.verts:
                for g in v.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        pts = [v.co for f in island for v in f.verts]
        size = max(max(q[i] for q in pts) - min(q[i] for q in pts) for i in range(3))
        glass = mask is not None and any(loop[mask][2] > 0.5 for f in island for loop in f.loops)
        if size < threshold and not glass:
            small.update(f.index for f in island)
    if not small or len(small) == len(bm.faces):
        bm.free()
        return None
    detail_mesh = mesh.copy()
    keep_body = [f for f in bm.faces if f.index in small]
    bmesh.ops.delete(bm, geom=keep_body, context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    bm = bmesh.new()
    bm.from_mesh(detail_mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in small], context="FACES")
    bm.to_mesh(detail_mesh)
    bm.free()
    detail_mesh.name = f"{obj.name}.detail"
    detail = bpy.data.objects.new(DETAIL_NAME, detail_mesh)
    wp.link(detail)
    detail.parent = obj
    return detail


def finish_hd(p: Piece, bevel: float = 0.015, ground_z: float = 0.0, rust_height: float = 1.8,
              soft_angle: float = 72.0, hard_angle: float = 32.0, detail_threshold: float | None = 0.9):
    """倒角（只倒硬表面基元的硬边）→ 分槽世界尺度 UV → 成因遮罩（含玻璃 B 通道）→ 分组平滑 → 挂点 → 拆出小细节子网格。
    返回 (对象, 附件)：附件含 socket.* 空物体与可选的 Detail 子网格（导出时一并选中）。"""
    layer = p.bm.faces.layers.int.get(kit.GLASS_LAYER)
    glass = [f.calc_center_median().copy() for f in p.bm.faces if layer is not None and f[layer] == 1]
    obj = p.builder.build(smooth_angle_deg=hard_angle)
    if bevel > 0 and ff._mark_bevel_edges(obj):
        modifier = obj.modifiers.new("bevel", "BEVEL")
        modifier.width = bevel
        modifier.segments = 1
        modifier.limit_method = "WEIGHT"
        modifier.use_clamp_overlap = True
        with bpy.context.temp_override(object=obj, active_object=obj):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    ff._box_uv(obj)
    kit.paint_building_masks(obj, glass, p.soot_points, ground_z, rust_height)
    ff._smooth(obj, soft_angle, hard_angle)
    mesh = obj.data
    for name in (ft.SOFT, ft.LOCKED, kit.GLASS_LAYER, "bevel_weight_edge"):
        attribute = mesh.attributes.get(name)
        if attribute is not None:
            mesh.attributes.remove(attribute)
    mask = mesh.color_attributes.get(wp.MASK_ATTRIBUTE)
    if mask is not None:
        mesh.color_attributes.active_color = mask
    sockets = []
    for name, location in p.sockets:
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = "SPHERE"
        empty.empty_display_size = 0.4
        empty.location = location
        wp.link(empty)
        empty.parent = obj
        sockets.append(empty)
    if detail_threshold:
        detail = split_detail(obj, detail_threshold)
        if detail is not None:
            sockets.append(detail)
    return obj, sockets


def faces_hexa(p: Piece, corners, slot: str, facet: bool = False) -> list:
    """任意角点六面体（角点顺序 x 最快、其次 y、再次 z），返回面以便标记玻璃。facet=True 时不倒角。"""
    verts = [p.bm.verts.new(Vector(c)) for c in corners]
    index = p.builder.slot(slot)
    out = []
    for f in BOX_FACES:
        face = p.bm.faces.new([verts[i] for i in f])
        face.material_index = index
        if facet:
            face[p.soft] = FACETED
        out.append(face)
    return out


def oblock(p: Piece, m: Matrix, center, size, slot: str, facet: bool = False) -> list:
    """局部坐标系 m 中以 center 为中心的长方体。"""
    sx, sy, sz = (s / 2 for s in size)
    c = Vector(center)
    return faces_hexa(p, [m @ (c + Vector((x, y, z))) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)], slot, facet)


def prism(p: Piece, m: Matrix, polygon, y0: float, y1: float, slot: str, facet: bool = True) -> list:
    """局部 XZ 平面多边形（可凹）沿局部 Y 从 y0 拉到 y1；返回全部面。"""
    a = [p.bm.verts.new(m @ Vector((x, y0, z))) for x, z in polygon]
    b = [p.bm.verts.new(m @ Vector((x, y1, z))) for x, z in polygon]
    out = []
    n = len(polygon)
    for i in range(n):
        j = (i + 1) % n
        out.append(ft._face(p, (a[i], a[j], b[j], b[i]), slot, False))
    out.append(ft._face(p, list(reversed(a)), slot, False))
    out.append(ft._face(p, b, slot, False))
    if not facet:
        for f in out:
            if f is not None:
                f[p.soft] = 0
    return [f for f in out if f is not None]


def wall_frame(start, end, z0: float = 0.0) -> Matrix:
    """墙段坐标系：原点在起点（z0 高），x 沿墙、y 为外法线（逆时针外轮廓时朝外）、z 向上。"""
    s, e = Vector((start[0], start[1], 0.0)), Vector((end[0], end[1], 0.0))
    along = (e - s).normalized()
    return kit._frame(s + Vector((0, 0, z0)), along, Vector((along.y, -along.x, 0.0)))


# ---------------------------------------------------------------------------
# 斜接线脚
# ---------------------------------------------------------------------------

def outline_rect(width: float, depth: float, origin=(0.0, 0.0)) -> list[tuple[float, float]]:
    ox, oy = origin
    return [(ox - width / 2, oy - depth / 2), (ox + width / 2, oy - depth / 2), (ox + width / 2, oy + depth / 2), (ox - width / 2, oy + depth / 2)]


def band(p: Piece, outline, profile, slot: str, closed: bool = True, z: float = 0.0):
    """沿平面折线 outline（逆时针 (x, y)）放样截面 profile [(外挑, 高度)]（闭合截面，首尾自动相连），转角斜接。
    用于勒脚、腰线、檐口、压顶与基座；外挑从墙面量起，负值嵌入墙内以保证闭合不露缝。"""
    pts = [Vector((x, y, 0.0)) for x, y in outline]
    n = len(pts)
    offsets = []
    for i in range(n):
        normals = []
        if closed or i > 0:
            e = (pts[i] - pts[i - 1]).normalized()
            normals.append(Vector((e.y, -e.x, 0.0)))
        if closed or i < n - 1:
            e = (pts[(i + 1) % n] - pts[i]).normalized()
            normals.append(Vector((e.y, -e.x, 0.0)))
        m = sum(normals, Vector()).normalized()
        offsets.append(m / max(0.25, m.dot(normals[0])))
    rings = [[p.bm.verts.new(pts[i] + offsets[i] * o + Vector((0.0, 0.0, z + h))) for i in range(n)] for o, h in profile]
    count = len(profile)
    spans = n if closed else n - 1
    for k in range(count):
        k2 = (k + 1) % count
        for i in range(spans):
            i2 = (i + 1) % n
            ft._face(p, (rings[k][i], rings[k][i2], rings[k2][i2], rings[k2][i]), slot, False)
    if not closed:
        ft._face(p, [rings[k][0] for k in range(count)], slot, False)
        ft._face(p, [rings[k][n - 1] for k in reversed(range(count))], slot, False)


def cornice_profile(height: float = 0.6, reach: float = 0.45) -> list[tuple[float, float]]:
    """古典檐口截面：嵌入段 → 束带 → 齿饰托 → 冠板滴水 → 反曲收顶。"""
    h, r = height, reach
    return [(-0.05, 0.0), (0.06, 0.0), (0.06, h * 0.18), (0.12, h * 0.22), (0.12, h * 0.42), (r * 0.55, h * 0.5),
            (r * 0.62, h * 0.62), (r, h * 0.66), (r, h * 0.82), (r * 0.82, h * 0.9), (r * 0.6, h), (-0.05, h)]


def plinth_profile(height: float = 0.9, reach: float = 0.18) -> list[tuple[float, float]]:
    """勒脚截面：底部外放、上口斜面泄水。"""
    return [(-0.05, 0.0), (reach, 0.0), (reach, height * 0.8), (reach * 0.35, height), (-0.05, height)]


def string_profile(height: float = 0.22, reach: float = 0.1) -> list[tuple[float, float]]:
    """腰线截面：带泄水斜面的窄挑檐。"""
    return [(-0.05, 0.0), (reach * 0.6, 0.0), (reach, height * 0.35), (reach, height * 0.7), (reach * 0.4, height), (-0.05, height)]


# ---------------------------------------------------------------------------
# 拱洞墙段
# ---------------------------------------------------------------------------

@dataclass
class Arch:
    """拱洞：offset 为洞口中心距墙段起点；spring 为起拱线距墙底；rise 缺省为半圆（宽的一半）。"""
    offset: float
    width: float
    sill: float
    spring: float
    kind: str = "window"  # 开口类型：window | door | blind | open
    rise: float | None = None
    mullions: int = 1
    voussoirs: int = 9


def _arc(cx: float, cz: float, half: float, rise: float, steps: int, start: float = 0.0, end: float = math.pi):
    """椭圆弧点（半圆或弓形近似）：返回 [(x, z)]。"""
    return [(cx + half * math.cos(start + (end - start) * k / steps), cz + rise * math.sin(start + (end - start) * k / steps))
            for k in range(steps + 1)]


def arched_wall(p: Piece, start, end, z0: float, height: float, thickness: float, arches, recess: float = 0.16,
                arch_steps: int = 12, dress: str | None = None, frame_slot: str | None = None) -> Matrix:
    """带拱洞的墙段：洞间墙垛、窗下墙、拱上三角墙（含拱腹），外侧拱券石与拱心石，洞内窗框、中梃、扇形亮子与玻璃。
    dress 为拱券石/窗台所用槽（缺省 wall，与墙同石）；frame_slot 为窗框槽（缺省 trim）。返回墙段坐标系。"""
    m = wall_frame(start, end, z0)
    length = (Vector((end[0], end[1])) - Vector((start[0], start[1]))).length
    t = thickness
    dress = dress or p.wall
    frame_slot = frame_slot or p.trim
    cursor = 0.0
    for a in sorted(arches, key=lambda o: o.offset):
        half = a.width / 2
        rise = half if a.rise is None else a.rise
        left, right = a.offset - half, a.offset + half
        zs = a.sill + a.spring
        if left > cursor + 1e-3:
            oblock(p, m, ((cursor + left) / 2, -t / 2, height / 2), (left - cursor, t, height), p.wall)
        if a.sill > 1e-3:
            oblock(p, m, (a.offset, -t / 2, a.sill / 2), (a.width, t, a.sill), p.wall)
        if zs + rise > height - 0.02:
            raise ValueError(f"arch crown {zs + rise:.2f} reaches wall top {height:.2f}")
        prism(p, m, [(left, height), (right, height)] + _arc(a.offset, zs, half, rise, arch_steps), -t, 0.0, p.wall)
        _arch_dress(p, m, a, zs, half, rise, dress)
        _arch_fill(p, m, a, zs, half, rise, recess, frame_slot, arch_steps)
        cursor = right
    if cursor < length - 1e-3:
        oblock(p, m, ((cursor + length) / 2, -t / 2, height / 2), (length - cursor, t, height), p.wall)
    return m


def _arch_dress(p: Piece, m: Matrix, a: Arch, zs: float, half: float, rise: float, slot: str):
    """拱券石一圈（略凸出墙面）+ 加高的拱心石 + 起拱墩；窗洞下加挑出窗台。"""
    n = a.voussoirs
    band_w = 0.34 if a.width > 1.4 else 0.26
    for k in range(n):
        t0, t1 = math.pi * k / n, math.pi * (k + 1) / n
        key = k == n // 2
        out = band_w * (1.35 if key else 1.0)
        lift = 0.06 if key else 0.04
        # 六面体角点：左右（最快）× 内外弧 × 墙面/外凸两层；石缝留 1 厘米。
        verts = []
        for y in (0.0, lift):
            for r_add in (0.0, out):
                for tt in (t0 + 0.01, t1 - 0.01):
                    x = a.offset + (half + r_add) * math.cos(tt)
                    z = zs + (rise + r_add) * math.sin(tt)
                    verts.append(m @ Vector((x, y, z)))
        faces_hexa(p, verts, slot)
    for side in (-1, 1):
        oblock(p, m, (a.offset + side * (half + band_w / 2), 0.03, zs - 0.09), (band_w + 0.06, 0.06, 0.18), slot)
    if a.kind in ("window", "blind"):
        oblock(p, m, (a.offset, 0.07, a.sill - 0.05), (a.width + 0.3, 0.18, 0.1), slot)
        for side in (-1, 1):
            oblock(p, m, (a.offset + side * (half - 0.05), 0.08, a.sill - 0.16), (0.12, 0.12, 0.14), slot)


def _arch_fill(p: Piece, m: Matrix, a: Arch, zs: float, half: float, rise: float, recess: float, slot: str, steps: int):
    """洞内：拱腹以内的窗框（沿拱扫掠）、竖中梃、横档、扇形亮子放射棂与玻璃；门洞为双开板门加亮子。"""
    y = -recess
    rail = 0.07
    if a.kind == "open":
        return
    if a.kind == "blind":
        prism(p, m, [(a.offset - half, a.sill), (a.offset + half, a.sill)] + _arc(a.offset, zs, half, rise, steps), y - 0.05, y, p.wall)
        return
    arc_path = [m @ Vector((x, y, z)) for x, z in _arc(a.offset, zs, half - rail / 2, rise - rail / 2, steps)]
    ft.sweep(p, arc_path, 1.0, slot, profile=[(-rail / 2, -0.05), (rail / 2, -0.05), (rail / 2, 0.05), (-rail / 2, 0.05)],
             soft=False, normal_hint=m.to_3x3() @ Vector((0, 1, 0)))
    bottom = 0.0 if a.kind == "door" else a.sill
    for side in (-1, 1):
        oblock(p, m, (a.offset + side * (half - rail / 2), y, (bottom + zs) / 2), (rail, 0.1, zs - bottom), slot)
    oblock(p, m, (a.offset, y, zs), (a.width, 0.1, rail), slot)
    fan = _arc(a.offset, zs, half - rail, rise - rail, steps)
    glass = prism(p, m, [(a.offset, zs)] + fan, y - 0.01, y + 0.01, slot)
    p.mark_glass(glass)
    for k in (1, 2, 3):
        tt = math.pi * k / 4
        q0 = m @ Vector((a.offset, y + 0.015, zs))
        q1 = m @ Vector((a.offset + (half - rail) * math.cos(tt), y + 0.015, zs + (rise - rail) * math.sin(tt)))
        ft.tube(p, q0, q1, 0.022, slot, 4, soft=False)
    if a.kind == "door":
        for side in (-1, 1):
            cx = a.offset + side * a.width / 4
            oblock(p, m, (cx, y - 0.03, zs / 2), (a.width / 2 - 0.03, 0.07, zs - 0.02), slot)
            for zz in (zs * 0.3, zs * 0.72):
                oblock(p, m, (cx, y + 0.02, zz), (a.width / 2 - 0.3, 0.04, zs * 0.3), slot)
            oblock(p, m, (a.offset + side * 0.08, y + 0.06, zs * 0.5), (0.04, 0.05, 0.28), slot)
        oblock(p, m, (a.offset, 0.2, -0.06), (a.width + 0.6, 0.5, 0.12), p.wall)
        return
    panes = max(1, a.mullions + 1)
    for k in range(1, panes):
        x = a.offset - half + a.width * k / panes
        oblock(p, m, (x, y, (a.sill + zs) / 2), (0.045, 0.08, zs - a.sill), slot)
    for zz in (a.sill + rail / 2, a.sill + (zs - a.sill) * 0.5):
        oblock(p, m, (a.offset, y, zz), (a.width, 0.08, 0.05 if zz > a.sill + 0.1 else rail), slot)
    pane = oblock(p, m, (a.offset, y - 0.02, (a.sill + zs) / 2), (a.width - 0.08, 0.02, zs - a.sill - 0.06), slot)
    p.mark_glass(pane)


# ---------------------------------------------------------------------------
# 柱、栏杆、台阶
# ---------------------------------------------------------------------------

def column(p: Piece, base, height: float, radius: float, slot: str, cap_slot: str | None = None, flutes: int = 0,
           segments: int = 16, plinth: bool = True):
    """托斯卡纳式圆柱：方柱础 + 圆环柱础 + 收分柱身（可带凹槽）+ 颈环 + 馒形柱帽 + 方顶板；base 为柱础底面中心。"""
    bx, by, bz = base
    r = radius
    cap_slot = cap_slot or slot
    z = bz
    if plinth:
        oblock(p, Matrix.Translation((bx, by, bz)), (0, 0, r * 0.22), (r * 2.7, r * 2.7, r * 0.44), slot)
        z = bz + r * 0.44
    cap_h = r * 0.9
    shaft_top = bz + height - cap_h
    prof = [(0.0, z), (r * 1.22, z), (r * 1.24, z + r * 0.12), (r * 1.15, z + r * 0.24), (r * 1.04, z + r * 0.3),
            (r, z + r * 0.42), (r * 0.99, z + (shaft_top - z) * 0.35), (r * 0.86, shaft_top - 0.02),
            (r * 0.93, shaft_top), (r * 0.93, shaft_top + r * 0.1), (r * 0.88, shaft_top + r * 0.16),
            (r * 1.18, shaft_top + r * 0.55), (r * 1.22, shaft_top + r * 0.6), (0.0, shaft_top + r * 0.6)]
    lo, hi = z + r * 0.45, shaft_top - 0.05

    def warp(a, i, rr, zz):
        if flutes and lo < zz < hi:
            return rr * (1.0 - 0.045 * max(0.0, math.cos(a * flutes)) ** 2), zz
        return rr, zz

    ft.lathe(p, prof, slot, segments, center=(bx, by, 0.0), soft=True, warp=warp if flutes else None)
    oblock(p, Matrix.Translation((bx, by, 0)), (0, 0, shaft_top + r * 0.6 + r * 0.15), (r * 2.6, r * 2.6, r * 0.3), cap_slot)
    return bz + height


def baluster(p: Piece, x: float, y: float, z: float, height: float, slot: str, segments: int = 8):
    h = height
    prof = [(0.0, 0.0), (0.07, 0.0), (0.07, 0.05), (0.05, 0.09), (0.085, h * 0.32), (0.06, h * 0.55), (0.035, h * 0.72),
            (0.05, h * 0.86), (0.07, h * 0.92), (0.07, h), (0.0, h)]
    ft.lathe(p, prof, slot, segments, center=(x, y, z), soft=True)


def balustrade(p: Piece, a, b, z: float, slot: str, rail_slot: str | None = None, height: float = 1.0, spacing: float = 0.3,
               end_posts: bool = True):
    """宝瓶栏杆：底座条 + 宝瓶柱 + 扶手压顶 + 端柱。"""
    rail_slot = rail_slot or slot
    a3, b3 = Vector((a[0], a[1], z)), Vector((b[0], b[1], z))
    d = b3 - a3
    yaw = math.atan2(d.y, d.x)
    mid = (a3 + b3) / 2
    mm = Matrix.Translation(mid) @ Matrix.Rotation(yaw, 4, "Z")
    oblock(p, mm, (0, 0, 0.08), (d.length, 0.32, 0.16), rail_slot)
    oblock(p, mm, (0, 0, height - 0.07), (d.length, 0.34, 0.14), rail_slot)
    oblock(p, mm, (0, 0, height - 0.16), (d.length, 0.26, 0.06), rail_slot)
    count = max(1, int((d.length - 0.6) / spacing))
    for i in range(count):
        q = a3.lerp(b3, (i + 0.5) / count * (d.length - 0.6) / d.length + 0.3 / d.length)
        baluster(p, q.x, q.y, z + 0.16, height - 0.3, slot)
    if end_posts:
        for q in (a3, b3):
            oblock(p, Matrix.Translation(q) @ Matrix.Rotation(yaw, 4, "Z"), (0, 0, (height + 0.1) / 2), (0.4, 0.4, height + 0.1), rail_slot)


def stairs(p: Piece, origin, yaw: float, width: float, steps: int, rise: float, run: float, slot: str,
           cheek_slot: str | None = None, cheeks: bool = True, nosing: float = 0.03):
    """直跑台阶：origin 为最低一级前缘中心（地面），沿 yaw 方向（局部 +Y）上升；带踏步前缘与两侧挡墙。返回顶面高度。"""
    m = Matrix.Translation(Vector(origin)) @ Matrix.Rotation(yaw, 4, "Z")
    for i in range(steps):
        depth = run * (steps - i)
        oblock(p, m, (0, run * i + depth / 2, rise * (i + 0.5)), (width, depth, rise), slot)
        oblock(p, m, (0, run * i - nosing / 2 + 0.005, rise * (i + 1) - 0.02), (width, nosing + 0.01, 0.04), slot)
    if cheeks:
        cs = cheek_slot or slot
        total_run, total_rise = run * steps, rise * steps
        for side in (-1, 1):
            x = side * (width / 2 + 0.2)
            poly = [(0.0, 0.0), (total_run, 0.0), (total_run, total_rise + 0.25), (0.0, rise + 0.25)]
            # 绕 Z 转 90°：截面局部 x 落到台阶前进方向（+Y），拉伸方向落到 −X，挡墙厚 0.4 米居中于 x。
            mm = m @ Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z")
            prism(p, mm, poly, -0.2, 0.2, cs, facet=False)
    return rise * steps
