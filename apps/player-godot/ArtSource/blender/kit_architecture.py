"""灰港建筑模块化套件：墙段与洞口、门窗、勒脚、檐口与多种屋顶、烟囱、管道、梯栏、雨棚与晾衣绳。

核心职责：在 wp_blender.MeshBuilder 上按 1 米网格与规格尺寸（门 1×2.1、窗 1.2×1.4、层高 3/3.2/4 米、石基 0.3 米）拼装建筑构件；
          完成后统一倒角、世界尺度 UV、成因遮罩（R 烟熏 / G 锈流与水渍 / B 玻璃窗标记 / A 近似遮蔽）。
交互契约：每栋楼的材质槽固定为 wall、roof、trim 三个（规格上限 3）；玻璃面属于 trim 槽并以 B 通道标记，由引擎着色器做夜间窗光。
约束与禁忌：构件不整体放大做升级；雪、湿、锈不画进几何，由着色器参数驱动；禁止负缩放。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector

import wp_blender as wp

GLASS_LAYER = "glass"


@dataclass
class Opening:
    """墙段上的洞口：offset 为洞口中心距墙段起点的距离。"""
    offset: float
    width: float
    sill: float
    height: float
    kind: str = "window"  # 开口类型：window | door | shutter | vent


@dataclass
class Building:
    name: str
    wall: str
    roof: str
    trim: str
    builder: wp.MeshBuilder = field(init=False)
    soot_points: list = field(default_factory=list)

    def __post_init__(self):
        # 同一材质只占一个槽：重复槽会导出未使用的重复材质。
        self.builder = wp.MeshBuilder(self.name, list(dict.fromkeys([self.wall, self.roof, self.trim])))
        self.glass = self.builder.bm.faces.layers.int.new(GLASS_LAYER)

    def mark_glass(self, faces):
        for face in faces:
            face[self.glass] = 1


def _frame(origin: Vector, along: Vector, outward: Vector) -> Matrix:
    up = Vector((0, 0, 1))
    m = Matrix((
        (along.x, outward.x, up.x, origin.x),
        (along.y, outward.y, up.y, origin.y),
        (along.z, outward.z, up.z, origin.z),
        (0, 0, 0, 1),
    ))
    return m


def local_box(b: Building, frame: Matrix, center, size, slot: str):
    return b.builder.oriented_box(frame @ Matrix.Translation(Vector(center)), size, slot)


def wall_segment(b: Building, start, end, z0: float, height: float, thickness: float, openings: Sequence[Opening] = (),
                 frame_depth: float = 0.12, recess: float = 0.14):
    """一段带洞口的墙：洞口两侧墙垛 + 窗下墙 + 过梁上墙，洞口内凹装窗框、玻璃与窗台。"""
    start, end = Vector((*start, 0)), Vector((*end, 0))
    along = (end - start).normalized()
    outward = Vector((along.y, -along.x, 0))
    length = (end - start).length
    frame = _frame(start + Vector((0, 0, z0)), along, outward)
    cuts = sorted(openings, key=lambda o: o.offset)
    cursor = 0.0
    t = thickness
    for o in cuts:
        left, right = o.offset - o.width / 2, o.offset + o.width / 2
        if left > cursor + 1e-3:
            local_box(b, frame, ((cursor + left) / 2, -t / 2, height / 2), (left - cursor, t, height), b.wall)
        if o.sill > 1e-3:
            local_box(b, frame, (o.offset, -t / 2, o.sill / 2), (o.width, t, o.sill), b.wall)
        top = o.sill + o.height
        if top < height - 1e-3:
            local_box(b, frame, (o.offset, -t / 2, (top + height) / 2), (o.width, t, height - top), b.wall)
        opening_detail(b, frame, o, t, frame_depth, recess)
        cursor = right
    if cursor < length - 1e-3:
        local_box(b, frame, ((cursor + length) / 2, -t / 2, height / 2), (length - cursor, t, height), b.wall)
    return frame


def opening_detail(b: Building, frame: Matrix, o: Opening, t: float, frame_depth: float, recess: float):
    x, w, z0, h = o.offset, o.width, o.sill, o.height
    inset = -recess
    rail = 0.07
    # 洞口侧壁（形成可见的墙厚与阴影）。
    for sx in (x - w / 2 + 0.01, x + w / 2 - 0.01):
        local_box(b, frame, (sx, -recess / 2, z0 + h / 2), (0.02, recess, h), b.wall)
    local_box(b, frame, (x, -recess / 2, z0 + h - 0.01), (w, recess, 0.02), b.wall)
    if o.kind in ("window", "shutter"):
        for sx in (x - w / 2 + rail / 2, x + w / 2 - rail / 2):
            local_box(b, frame, (sx, inset, z0 + h / 2), (rail, frame_depth, h), b.trim)
        for sz in (z0 + rail / 2, z0 + h - rail / 2, z0 + h * 0.62):
            local_box(b, frame, (x, inset, sz), (w, frame_depth, rail), b.trim)
        local_box(b, frame, (x, inset, z0 + h / 2), (0.045, frame_depth * 0.8, h), b.trim)
        pane = local_box(b, frame, (x, inset - 0.02, z0 + h / 2), (w - 0.06, 0.02, h - 0.06), b.trim)
        b.mark_glass(pane)
        # 窗台外挑，承接雨雪；过梁略凸出墙面。
        local_box(b, frame, (x, 0.06, z0 - 0.04), (w + 0.2, 0.16, 0.08), b.trim)
        local_box(b, frame, (x, 0.02, z0 + h + 0.09), (w + 0.24, 0.06, 0.18), b.wall)
        if o.kind == "shutter":
            for side in (-1, 1):
                local_box(b, frame, (x + side * (w / 2 + w / 4 + 0.03), 0.04, z0 + h / 2), (w / 2, 0.04, h), b.trim)
    elif o.kind == "door":
        for sx in (x - w / 2 + 0.06, x + w / 2 - 0.06):
            local_box(b, frame, (sx, inset + 0.02, h / 2), (0.12, frame_depth, h), b.trim)
        local_box(b, frame, (x, inset + 0.02, h - 0.06), (w, frame_depth, 0.12), b.trim)
        local_box(b, frame, (x, inset - 0.04, (h - 0.12) / 2), (w - 0.2, 0.06, h - 0.12), b.trim)
        for sz in (0.5, h * 0.55):
            local_box(b, frame, (x, inset + 0.0, sz), (w - 0.24, 0.03, 0.08), b.trim)
        local_box(b, frame, (x, 0.18, -0.1), (w + 0.5, 0.5, 0.2), b.wall)
    elif o.kind == "vent":
        for i in range(4):
            local_box(b, frame, (x, inset, z0 + h * (i + 0.5) / 4), (w - 0.06, 0.03, 0.05), b.trim)


def shell(b: Building, width: float, depth: float, floors: int, floor_height: float, openings_by_side: dict,
          thickness: float = 0.3, plinth: float = 0.35, band: bool = True, origin=(0.0, 0.0)):
    """矩形外墙壳：四面墙段（逆时针，外法线向外）+ 石基勒脚 + 层间腰线 + 转角护角。"""
    ox, oy = origin
    hw, hd = width / 2, depth / 2
    corners = [(ox - hw, oy - hd), (ox + hw, oy - hd), (ox + hw, oy + hd), (ox - hw, oy + hd)]
    sides = ["south", "east", "north", "west"]
    for floor in range(floors):
        z0 = plinth + floor * floor_height
        for index, side in enumerate(sides):
            a, c = corners[index], corners[(index + 1) % 4]
            raw = openings_by_side.get(side, [])
            per_floor = raw[floor] if raw and isinstance(raw[0], list) else (raw if floor == 0 else [o for o in raw if o.kind != "door"])
            wall_segment(b, a, c, z0, floor_height, thickness, per_floor)
        if band and floor > 0:
            b.builder.box((ox, oy, z0), (width + 0.16, depth + 0.16, 0.16), b.trim)
    b.builder.box((ox, oy, plinth / 2), (width + 0.22, depth + 0.22, plinth), b.wall)
    top = plinth + floors * floor_height
    for cx, cy in corners:
        sx = 1 if cx > ox else -1
        sy = 1 if cy > oy else -1
        b.builder.box((cx + sx * 0.03, cy + sy * 0.03, top / 2 + plinth / 2), (0.36, 0.36, top - plinth), b.wall)
    return top


def gable_roof(b: Building, width: float, depth: float, z: float, pitch_deg: float, overhang: float = 0.45,
               thickness: float = 0.18, ridge_along_x: bool = True, origin=(0.0, 0.0)):
    """双坡屋顶：两片有厚度的坡面、檐口封檐板、山墙封檐板、屋脊压条与山墙三角。"""
    ox, oy = origin
    angle = math.radians(pitch_deg)
    half_span = (depth if ridge_along_x else width) / 2
    length = (width if ridge_along_x else depth) + overhang * 2
    rise = half_span * math.tan(angle)
    reach = half_span + overhang
    eave_z = z - overhang * math.tan(angle)
    slope_len = reach / math.cos(angle)
    axis = "X" if ridge_along_x else "Y"
    for sign in (-1, 1):
        across = sign * reach / 2
        mid_z = (eave_z + z + rise) / 2
        rotation = Matrix.Rotation(-sign * angle if ridge_along_x else sign * angle, 4, axis)
        normal = rotation @ Vector((0, 0, 1))
        center = Vector((ox, oy + across, mid_z)) if ridge_along_x else Vector((ox + across, oy, mid_z))
        size = (length, slope_len, thickness) if ridge_along_x else (slope_len, length, thickness)
        b.builder.oriented_box(Matrix.Translation(center + normal * thickness / 2) @ rotation, size, b.roof)
        if ridge_along_x:
            b.builder.box((ox, oy + sign * (reach - 0.04), eave_z + 0.02), (length, 0.08, 0.28), b.trim)
        else:
            b.builder.box((ox + sign * (reach - 0.04), oy, eave_z + 0.02), (0.08, length, 0.28), b.trim)
        # 山墙封檐板沿坡面边缘，两端各一。
        for end in (-1, 1):
            if ridge_along_x:
                rake_center = Vector((ox + end * (length / 2 - 0.04), oy + across, mid_z)) + normal * (thickness + 0.02)
                b.builder.oriented_box(Matrix.Translation(rake_center) @ rotation, (0.08, slope_len, 0.24), b.trim)
            else:
                rake_center = Vector((ox + across, oy + end * (length / 2 - 0.04), mid_z)) + normal * (thickness + 0.02)
                b.builder.oriented_box(Matrix.Translation(rake_center) @ rotation, (slope_len, 0.08, 0.24), b.trim)
    if ridge_along_x:
        b.builder.box((ox, oy, z + rise + thickness * 1.1), (length, 0.34, 0.16), b.trim)
        for end in (-1, 1):
            x = ox + end * (width / 2) - (0.28 if end > 0 else 0.0)
            _gable(b, [(x, oy - half_span, z), (x, oy + half_span, z), (x, oy, z + rise)], 0.28, axis="x")
    else:
        b.builder.box((ox, oy, z + rise + thickness * 1.1), (0.34, length, 0.16), b.trim)
        for end in (-1, 1):
            y = oy + end * (depth / 2) - (0.28 if end > 0 else 0.0)
            _gable(b, [(ox - half_span, y, z), (ox + half_span, y, z), (ox, y, z + rise)], 0.28, axis="y")
    return z + rise


def _gable(b: Building, tri, thickness: float, axis: str):
    bm = b.builder.bm
    offset = Vector((thickness, 0, 0)) if axis == "x" else Vector((0, thickness, 0))
    front = [bm.verts.new(p) for p in tri]
    back = [bm.verts.new(Vector(p) + offset) for p in tri]
    index = b.builder.slot(b.wall)
    bm.faces.new(front).material_index = index
    bm.faces.new(list(reversed(back))).material_index = index
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((front[i], front[j], back[j], back[i])).material_index = index


def hip_roof(b: Building, width: float, depth: float, z: float, pitch_deg: float, overhang: float = 0.5, origin=(0.0, 0.0)):
    """四坡顶（议事厅主屋顶的基础）：屋脊沿长边，四片坡面带檐口厚度。"""
    ox, oy = origin
    w2, d2 = width / 2 + overhang, depth / 2 + overhang
    rise = min(w2, d2) * math.tan(math.radians(pitch_deg))
    eave = z - overhang * math.tan(math.radians(pitch_deg))
    ridge_half = max(0.0, w2 - d2) if width >= depth else max(0.0, d2 - w2)
    bm = b.builder.bm
    index = b.builder.slot(b.roof)
    if width >= depth:
        r0 = bm.verts.new((ox - ridge_half, oy, z + rise))
        r1 = bm.verts.new((ox + ridge_half, oy, z + rise))
    else:
        r0 = bm.verts.new((ox, oy - ridge_half, z + rise))
        r1 = bm.verts.new((ox, oy + ridge_half, z + rise))
    e = [bm.verts.new((ox - w2, oy - d2, eave)), bm.verts.new((ox + w2, oy - d2, eave)),
         bm.verts.new((ox + w2, oy + d2, eave)), bm.verts.new((ox - w2, oy + d2, eave))]
    under = [bm.verts.new((v.co.x, v.co.y, v.co.z - 0.22)) for v in e]
    if width >= depth:
        faces = [(e[0], e[1], r1, r0), (e[1], e[2], r1), (e[2], e[3], r0, r1), (e[3], e[0], r0)]
    else:
        faces = [(e[0], e[1], r0), (e[1], e[2], r1, r0), (e[2], e[3], r1), (e[3], e[0], r0, r1)]
    for f in faces:
        bm.faces.new(f).material_index = index
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((under[i], under[j], e[j], e[i])).material_index = b.builder.slot(b.trim)
    bm.faces.new(list(reversed(under))).material_index = b.builder.slot(b.trim)
    b.builder.tube_between(r0.co + Vector((0, 0, 0.08)), r1.co + Vector((0, 0, 0.08)), 0.14, b.trim, 8)
    for corner in e:
        target = r0 if (corner.co - r0.co).length < (corner.co - r1.co).length else r1
        b.builder.tube_between(corner.co + Vector((0, 0, 0.06)), target.co + Vector((0, 0, 0.08)), 0.1, b.trim, 6)
    return z + rise


def shed_roof(b: Building, width: float, depth: float, z: float, rise: float, overhang: float = 0.35, origin=(0.0, 0.0)):
    ox, oy = origin
    angle = math.atan2(rise, depth)
    length = math.hypot(depth + overhang * 2, rise)
    m = Matrix.Translation((ox, oy, z + rise / 2 + 0.09)) @ Matrix.Rotation(angle, 4, "X")
    b.builder.oriented_box(m, (width + overhang * 2, length, 0.16), b.roof)
    b.builder.box((ox, oy - depth / 2 - overhang + 0.04, z - overhang * math.tan(angle) + 0.02), (width + overhang * 2, 0.08, 0.26), b.trim)
    return z + rise


def arched_roof(b: Building, width: float, depth: float, z: float, rise: float, segments: int = 14, origin=(0.0, 0.0)):
    """半圆拱铁皮顶（仓库的剪影记忆点）：沿 Y 方向的拱，两端山墙填充。"""
    ox, oy = origin
    half = width / 2 + 0.3
    pts = []
    for i in range(segments + 1):
        t = math.pi * i / segments
        pts.append((ox - math.cos(t) * half, z + math.sin(t) * rise))
    bm = b.builder.bm
    roof_index = b.builder.slot(b.roof)
    y0, y1 = oy - depth / 2 - 0.4, oy + depth / 2 + 0.4
    outer0 = [bm.verts.new((x, y0, h)) for x, h in pts]
    outer1 = [bm.verts.new((x, y1, h)) for x, h in pts]
    inner0 = [bm.verts.new((x * 0.985 + ox * 0.015, y0, h - 0.12)) for x, h in pts]
    inner1 = [bm.verts.new((x * 0.985 + ox * 0.015, y1, h - 0.12)) for x, h in pts]
    for i in range(segments):
        bm.faces.new((outer0[i], outer0[i + 1], outer1[i + 1], outer1[i])).material_index = roof_index
        bm.faces.new((inner1[i], inner1[i + 1], inner0[i + 1], inner0[i])).material_index = roof_index
        bm.faces.new((outer0[i + 1], outer0[i], inner0[i], inner0[i + 1])).material_index = roof_index
        bm.faces.new((outer1[i], outer1[i + 1], inner1[i + 1], inner1[i])).material_index = roof_index
    for gy in (oy - depth / 2, oy + depth / 2):
        poly = [(x, h) for x, h in pts]
        front = [bm.verts.new((x, gy, h)) for x, h in poly]
        bm.faces.new(front).material_index = b.builder.slot(b.wall)
    for i in range(0, segments + 1, 2):
        x, h = pts[i]
        b.builder.tube_between((x, y0 - 0.02, h + 0.02), (x, y1 + 0.02, h + 0.02), 0.035, b.trim, 6, caps=False)
    return z + rise


def flat_roof(b: Building, width: float, depth: float, z: float, parapet: float = 0.6, origin=(0.0, 0.0)):
    ox, oy = origin
    b.builder.box((ox, oy, z + 0.1), (width, depth, 0.2), b.roof)
    t = 0.25
    for sx in (-1, 1):
        b.builder.box((ox + sx * (width / 2 - t / 2), oy, z + parapet / 2), (t, depth, parapet), b.wall)
    for sy in (-1, 1):
        b.builder.box((ox, oy + sy * (depth / 2 - t / 2), z + parapet / 2), (width, t, parapet), b.wall)
    b.builder.box((ox, oy, z + parapet + 0.04), (width + 0.1, depth + 0.1, 0.08), b.trim)
    return z + parapet


def chimney(b: Building, x: float, y: float, base_z: float, top_z: float, size: float = 0.7, pots: int = 1):
    b.builder.box((x, y, (base_z + top_z) / 2), (size, size, top_z - base_z), b.wall)
    b.builder.box((x, y, top_z + 0.06), (size + 0.16, size + 0.16, 0.12), b.trim)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * size * 0.45
        b.builder.cylinder((px, y, top_z + 0.12), 0.13, 0.42, b.trim, 10, cap_top=False)
    b.soot_points.append((x, y, top_z + 0.4))


def pipe_run(b: Building, points: Sequence[tuple[float, float, float]], radius: float, flange_every: float = 2.5):
    pts = [Vector(p) for p in points]
    for a, c in zip(pts[:-1], pts[1:]):
        b.builder.tube_between(a, c, radius, b.trim, 12)
        length = (c - a).length
        steps = max(1, int(length / flange_every))
        for s in range(steps + 1):
            p = a.lerp(c, s / steps)
            d = (c - a).normalized()
            b.builder.tube_between(p - d * 0.04, p + d * 0.04, radius * 1.35, b.trim, 12)
    for p in pts[1:-1]:
        b.builder.cylinder((p.x, p.y, p.z - radius * 1.2), radius * 1.25, radius * 2.4, b.trim, 12)


def ladder(b: Building, base, height: float, facing: float = 0.0, width: float = 0.5):
    rot = Matrix.Rotation(facing, 4, "Z")
    base = Vector(base)
    for sx in (-width / 2, width / 2):
        a = base + rot @ Vector((sx, 0, 0))
        b.builder.tube_between(a, a + Vector((0, 0, height)), 0.03, b.trim, 6)
    rungs = int(height / 0.3)
    for i in range(1, rungs):
        a = base + rot @ Vector((-width / 2, 0, i * 0.3))
        c = base + rot @ Vector((width / 2, 0, i * 0.3))
        b.builder.tube_between(a, c, 0.018, b.trim, 6, caps=False)


def railing(b: Building, points: Sequence[tuple[float, float, float]], height: float = 1.05, post_every: float = 1.5):
    pts = [Vector(p) for p in points]
    for a, c in zip(pts[:-1], pts[1:]):
        top_a, top_c = a + Vector((0, 0, height)), c + Vector((0, 0, height))
        b.builder.tube_between(top_a, top_c, 0.03, b.trim, 6)
        b.builder.tube_between(a + Vector((0, 0, height * 0.5)), c + Vector((0, 0, height * 0.5)), 0.018, b.trim, 6)
        steps = max(1, int((c - a).length / post_every))
        for s in range(steps + 1):
            p = a.lerp(c, s / steps)
            b.builder.tube_between(p, p + Vector((0, 0, height)), 0.025, b.trim, 6)


def awning(b: Building, center, width: float, depth: float, z: float, facing: float, drop: float = 0.4):
    rot = Matrix.Rotation(facing, 4, "Z")
    c = Vector(center)
    m = Matrix.Translation(c + rot @ Vector((0, depth / 2, z - drop / 2))) @ rot @ Matrix.Rotation(-math.atan2(drop, depth), 4, "X")
    b.builder.oriented_box(m, (width, math.hypot(depth, drop), 0.06), b.roof)
    for sx in (-width / 2 + 0.1, width / 2 - 0.1):
        p0 = c + rot @ Vector((sx, 0, z))
        p1 = c + rot @ Vector((sx, depth, z - drop))
        b.builder.tube_between(p0 + Vector((0, 0, 0.3)), p1, 0.025, b.trim, 6)


def clothesline(b: Building, a, c, sag: float = 0.25, cloths: int = 4):
    a, c = Vector(a), Vector(c)
    mid = (a + c) / 2 - Vector((0, 0, sag))
    b.builder.tube_between(a, mid, 0.008, b.trim, 4, caps=False)
    b.builder.tube_between(mid, c, 0.008, b.trim, 4, caps=False)
    for i in range(cloths):
        t = (i + 1) / (cloths + 1)
        p = a.lerp(mid, t * 2) if t < 0.5 else mid.lerp(c, (t - 0.5) * 2)
        d = (c - a).normalized()
        w = 0.45 + 0.15 * (i % 2)
        h = 0.55 + 0.2 * ((i + 1) % 2)
        quad = [p - d * w / 2, p + d * w / 2, p + d * w / 2 - Vector((0, 0, h)), p - d * w / 2 - Vector((0, 0, h))]
        b.builder.quad([tuple(q) for q in quad], b.roof)


def vent_cap(b: Building, x: float, y: float, z: float, radius: float = 0.35, height: float = 0.9):
    b.builder.cylinder((x, y, z), radius * 0.55, height, b.trim, 12)
    b.builder.cylinder((x, y, z + height), radius, 0.12, b.trim, 12, radius_top=radius * 0.3)


def finalize(b: Building, uv_meters: float = 2.0, bevel_width: float = 0.015, ground_z: float = 0.0,
             rust_height: float = 1.8) -> bpy.types.Object:
    """统一收尾：倒角 → 世界尺度 UV → 成因遮罩（含玻璃标记）→ 平滑分组。"""
    bm = b.builder.bm
    glass_layer = bm.faces.layers.int.get(GLASS_LAYER)
    glass_centers = [f.calc_center_median().copy() for f in bm.faces if f[glass_layer] == 1]
    obj = b.builder.build(smooth_angle_deg=30.0)
    if bevel_width > 0:
        modifier = obj.modifiers.new("bevel", "BEVEL")
        modifier.width = bevel_width
        modifier.segments = 1
        modifier.limit_method = "ANGLE"
        # 只倒 90° 左右的硬边；细圆管的 60° 棱不倒角，避免面数翻倍。
        modifier.angle_limit = math.radians(65)
        modifier.use_clamp_overlap = True
        with bpy.context.temp_override(object=obj, active_object=obj):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    wp.box_uv(obj, uv_meters)
    paint_building_masks(obj, glass_centers, b.soot_points, ground_z, rust_height)
    wp.set_auto_smooth(obj, 30.0)
    return obj


def paint_building_masks(obj, glass_centers, soot_points, ground_z: float, rust_height: float):
    mesh = obj.data
    attribute = mesh.color_attributes.get(wp.MASK_ATTRIBUTE) or mesh.color_attributes.new(wp.MASK_ATTRIBUTE, "BYTE_COLOR", "CORNER")
    mesh.color_attributes.active_color = attribute
    from mathutils.kdtree import KDTree
    tree = KDTree(max(1, len(glass_centers)))
    for i, c in enumerate(glass_centers):
        tree.insert(c, i)
    tree.balance()
    heights = [v.co.z for v in mesh.vertices]
    top = max(heights) if heights else 1.0
    for polygon in mesh.polygons:
        center = polygon.center
        is_glass = bool(glass_centers) and tree.find(center)[2] < 0.03
        for loop_index in polygon.loop_indices:
            co = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            soot = 0.0
            for sx, sy, sz in soot_points:
                d = (Vector((sx, sy, sz)) - co).length
                soot = max(soot, max(0.0, 1.0 - d / 3.2) ** 1.6)
            rel = max(0.0, co.z - ground_z)
            grime = max(0.0, 1.0 - rel / rust_height) ** 1.3
            occlusion = 0.55 + 0.45 * min(1.0, rel / max(0.6, top * 0.3))
            if polygon.normal.z < -0.5:
                occlusion *= 0.7
            attribute.data[loop_index].color = (soot, grime, 1.0 if is_glass else 0.0, occlusion)
