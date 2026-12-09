"""角色网格累积器与参数化曲面基元。

核心职责：以纯 Python 列表累积角色几何（顶点、面、材质槽、面色调、顶点蒙皮区域），提供网格面片、
          加厚、沿路径圆管、椭球等基元，并一次性生成带 `Tint` 顶点色与顶点组的 Blender 网格对象。
交互契约：由 characters 目录下的身体/服装/道具模块调用；颜色一律为线性 RGB 三元组（由 `hex_lin` 从 sRGB
          十六进制转换）；`Tint` 属性为 BYTE_COLOR + CORNER 域，RGB=面色调，A=射线近似环境遮蔽。
约束与禁忌：只依赖 Blender 内置模块；面片绕序由构造保证朝外（行沿管轴、列绕轴逆时针），不做事后翻转；
          禁止产生退化面以外的拓扑修补，材质槽固定为 skin/cloth/gear/hair 四个。
"""

from __future__ import annotations

import math
from typing import Callable, Sequence

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SLOTS = ("skin", "cloth", "gear", "hair")
SLOT_INDEX = {name: i for i, name in enumerate(SLOTS)}


# ---------------------------------------------------------------------------
# 数学工具
# ---------------------------------------------------------------------------

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e0 == e1:
        return 1.0 if x >= e1 else 0.0
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def gauss(d: float, sigma: float) -> float:
    return math.exp(-0.5 * (d / sigma) ** 2)


def hex_lin(code: str) -> tuple:
    code = code.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(code[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def mix(a: Sequence[float], b: Sequence[float], t: float) -> tuple:
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def shade(c: Sequence[float], k: float) -> tuple:
    return tuple(min(1.0, x * k) for x in c)


class KeyTable:
    """按键插值的分段三次曲线；局部极值处切线归零以避免轮廓过冲鼓包。"""

    def __init__(self, keys: Sequence[tuple]):
        self.keys = sorted(keys, key=lambda k: k[0])
        self.xs = [k[0] for k in self.keys]
        self.vs = [tuple(k[1:]) for k in self.keys]
        n, dims = len(self.xs), len(self.vs[0])
        self.ms = []
        for i in range(n):
            m = []
            for d in range(dims):
                if i == 0 or i == n - 1:
                    m.append(0.0)
                    continue
                s0 = (self.vs[i][d] - self.vs[i - 1][d]) / (self.xs[i] - self.xs[i - 1])
                s1 = (self.vs[i + 1][d] - self.vs[i][d]) / (self.xs[i + 1] - self.xs[i])
                m.append(0.0 if s0 * s1 <= 0 else (s0 + s1) * 0.5)
            self.ms.append(m)

    def __call__(self, x: float) -> tuple:
        xs = self.xs
        if x <= xs[0]:
            return self.vs[0]
        if x >= xs[-1]:
            return self.vs[-1]
        i = 0
        while xs[i + 1] < x:
            i += 1
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return tuple(h00 * a + h10 * h * ma + h01 * b + h11 * h * mb
                     for a, b, ma, mb in zip(self.vs[i], self.vs[i + 1], self.ms[i], self.ms[i + 1]))


# ---------------------------------------------------------------------------
# 路径与标架
# ---------------------------------------------------------------------------

def catmull(points: Sequence, per_segment: int = 6) -> list:
    pts = [Vector(p) for p in points]
    if len(pts) < 3:
        return [pts[0].lerp(pts[-1], i / per_segment) for i in range(per_segment + 1)]
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(per_segment):
            t = s / per_segment
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1].copy())
    return out


def resample(points: Sequence, count: int) -> list:
    """按弧长等距重采样折线，返回 count 个点。"""
    pts = [Vector(p) for p in points]
    acc = [0.0]
    for a, b in zip(pts, pts[1:]):
        acc.append(acc[-1] + (b - a).length)
    total = acc[-1] or 1.0
    out, k = [], 0
    for i in range(count):
        s = total * i / (count - 1)
        while k < len(acc) - 2 and acc[k + 1] < s:
            k += 1
        seg = acc[k + 1] - acc[k] or 1.0
        out.append(pts[k].lerp(pts[k + 1], (s - acc[k]) / seg))
    return out


def path_frames(points: Sequence[Vector], up_hint=(0.0, -1.0, 0.0)) -> list:
    """平行传输标架：返回 (切线 t, x 轴, y 轴)，满足 x × y = t，保证环向逆时针即法线朝外。"""
    n = len(points)
    tangents = []
    for i in range(n):
        a = points[max(0, i - 1)]
        b = points[min(n - 1, i + 1)]
        tangents.append((b - a).normalized())
    hint = Vector(up_hint)
    x = (hint - tangents[0] * hint.dot(tangents[0]))
    if x.length < 1e-6:
        x = tangents[0].orthogonal()
    x.normalize()
    frames = []
    for i, t in enumerate(tangents):
        if i > 0:
            x = x - t * x.dot(t)
            if x.length < 1e-6:
                x = t.orthogonal()
            x.normalize()
        frames.append((t, x, t.cross(x)))
    return frames


# ---------------------------------------------------------------------------
# 累积器
# ---------------------------------------------------------------------------

class Builder:
    def __init__(self):
        self.co: list[Vector] = []
        self.region: list = []
        self.faces: list[tuple] = []
        self.fslot: list[int] = []
        self.ftint: list[tuple] = []
        self.smooth_ranges: list[tuple] = []

    def mark_smooth(self, start: int, end: int | None = None) -> None:
        """把面区间 [start, end) 标为“平滑着色”：导出时这些面的角色按共享顶点平均相邻面色（色斑渐变，
        不出现逐面的方块）；默认不标记，旧角色输出不变。"""
        self.smooth_ranges.append((start, len(self.faces) if end is None else end))

    def v(self, p, region) -> int:
        p = Vector(p)
        self.co.append(p)
        self.region.append(region(p) if callable(region) else region)
        return len(self.co) - 1

    def f(self, idx: Sequence[int], slot: str, tint) -> None:
        self.faces.append(tuple(idx))
        self.fslot.append(SLOT_INDEX[slot])
        self.ftint.append(tuple(tint[:3]))

    def triangles(self) -> int:
        return sum(len(f) - 2 for f in self.faces)


def _tint_at(tint, u: float, v: float, center: Vector):
    return tint(u, v, center) if callable(tint) else tint


def grid(b: Builder, rows: Sequence[Sequence], slot: str, tint, region, wrap: bool = True,
         cap0=False, cap1=False, solid: float = 0.0, inner_tint=None, flip: bool = False) -> list:
    """把点阵行（沿轴）× 列（绕轴逆时针）连成四边面；cap 可为 True 或指定中心点；solid>0 时向内加厚并封边。"""
    nr, nc = len(rows), len(rows[0])
    idx = [[b.v(p, region) for p in row] for row in rows]
    cols = nc if wrap else nc - 1
    quads = []
    for i in range(nr - 1):
        for j in range(cols):
            j1 = (j + 1) % nc
            q = [idx[i][j], idx[i][j1], idx[i + 1][j1], idx[i + 1][j]]
            c = sum((b.co[k] for k in q), Vector()) / 4
            quads.append((q, _tint_at(tint, (i + 0.5) / max(1, nr - 1), (j + 0.5) / max(1, cols), c)))
    for q, t in quads:
        b.f(q[::-1] if flip else q, slot, t)
    for cap, ring, u in ((cap0, 0, 0.0), (cap1, nr - 1, 1.0)):
        if cap is False or cap is None:
            continue
        ring_pts = [b.co[k] for k in idx[ring]]
        center = Vector(cap) if not isinstance(cap, bool) else sum(ring_pts, Vector()) / len(ring_pts)
        ci = b.v(center, region)
        t = _tint_at(tint, u, 0.5, center)
        for j in range(cols):
            j1 = (j + 1) % nc
            tri = [ci, idx[ring][j1], idx[ring][j]] if ring == 0 else [ci, idx[ring][j], idx[ring][j1]]
            b.f(tri[::-1] if flip else tri, slot, t)
    if solid > 0.0:
        _solidify(b, rows, idx, wrap, solid, slot, tint, inner_tint, flip, region)
    return idx


def _solidify(b, rows, idx, wrap, solid, slot, tint, inner_tint, flip, region):
    nr, nc = len(rows), len(rows[0])
    sign = -1.0 if flip else 1.0
    inner = []
    for i in range(nr):
        line = []
        for j in range(nc):
            pa, pb = Vector(rows[min(nr - 1, i + 1)][j]), Vector(rows[max(0, i - 1)][j])
            if wrap:
                qa, qb = Vector(rows[i][(j + 1) % nc]), Vector(rows[i][(j - 1) % nc])
            else:
                qa, qb = Vector(rows[i][min(nc - 1, j + 1)]), Vector(rows[i][max(0, j - 1)])
            n = (qa - qb).cross(pa - pb)
            n = n.normalized() * sign if n.length > 1e-9 else Vector((0, 0, 0))
            line.append(b.v(Vector(rows[i][j]) - n * solid, region))
        inner.append(line)
    lining = inner_tint if inner_tint is not None else (shade(tint, 0.6) if not callable(tint) else (0.12, 0.11, 0.1))
    cols = nc if wrap else nc - 1
    faces = []
    for i in range(nr - 1):
        for j in range(cols):
            j1 = (j + 1) % nc
            faces.append(([inner[i][j], inner[i + 1][j], inner[i + 1][j1], inner[i][j1]], lining))
    rim_t = tint if not callable(tint) else lining
    for j in range(cols):
        j1 = (j + 1) % nc
        faces.append(([idx[0][j1], idx[0][j], inner[0][j], inner[0][j1]], rim_t))
        e = nr - 1
        faces.append(([idx[e][j], idx[e][j1], inner[e][j1], inner[e][j]], rim_t))
    if not wrap:
        for i in range(nr - 1):
            faces.append(([idx[i][0], idx[i + 1][0], inner[i + 1][0], inner[i][0]], rim_t))
            last = nc - 1
            faces.append(([idx[i + 1][last], idx[i][last], inner[i][last], inner[i + 1][last]], rim_t))
    for q, t in faces:
        b.f(q[::-1] if flip else q, slot, t)


def ring_points(center: Vector, x: Vector, y: Vector, rx: float, ry: float, segments: int,
                start: float = 0.0, profile: Callable | None = None) -> list:
    out = []
    for k in range(segments):
        a = start + 2 * math.pi * k / segments
        r = profile(a) if profile else 1.0
        out.append(center + x * (math.cos(a) * rx * r) + y * (math.sin(a) * ry * r))
    return out


def tube(b: Builder, path: Sequence, radius, slot: str, tint, region, segments: int = 10,
         cap0=True, cap1=True, ellipse=(1.0, 1.0), up_hint=(0.0, -1.0, 0.0), samples: int | None = None,
         profile: Callable | None = None, solid: float = 0.0):
    """沿路径的圆管；radius 可为常数或 f(t∈[0,1])；返回 (行点阵, 标架) 供贴片复用。"""
    pts = [Vector(p) for p in path]
    if samples:
        pts = resample(catmull(pts, 8) if len(pts) > 2 else pts, samples)
    frames = path_frames(pts, up_hint)
    rows = []
    n = len(pts)
    for i, (p, (t, x, y)) in enumerate(zip(pts, frames)):
        u = i / (n - 1)
        r = radius(u) if callable(radius) else radius
        rows.append(ring_points(p, x, y, r * ellipse[0], r * ellipse[1], segments, profile=profile))
    grid(b, rows, slot, tint, region, wrap=True, cap0=cap0, cap1=cap1, solid=solid)
    return rows, frames


def ellipsoid(b: Builder, center, radii, slot: str, tint, region, rings: int = 6, segments: int = 10,
              basis: Matrix | None = None, squash: Callable | None = None):
    """沿局部 Z 轴分层的椭球；basis 为 3x3 朝向矩阵；squash(dir)->缩放 用于做出扁平或凹面。"""
    m = basis or Matrix.Identity(3)
    c = Vector(center)
    rows = []
    for i in range(1, rings):
        phi = -math.pi / 2 + math.pi * i / rings
        row = []
        for k in range(segments):
            a = 2 * math.pi * k / segments
            d = Vector((math.cos(phi) * math.cos(a), math.cos(phi) * math.sin(a), math.sin(phi)))
            s = squash(d) if squash else 1.0
            row.append(c + m @ Vector((d.x * radii[0] * s, d.y * radii[1] * s, d.z * radii[2] * s)))
        rows.append(row)
    south = c + m @ Vector((0, 0, -radii[2] * (squash(Vector((0, 0, -1))) if squash else 1.0)))
    north = c + m @ Vector((0, 0, radii[2] * (squash(Vector((0, 0, 1))) if squash else 1.0)))
    return grid(b, rows, slot, tint, region, wrap=True, cap0=south, cap1=north)


def box(b: Builder, matrix: Matrix, size, slot: str, tint, region) -> None:
    sx, sy, sz = (s / 2 for s in size)
    corners = [matrix @ Vector((x, y, z)) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
    ids = [b.v(c, region) for c in corners]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        b.f([ids[i] for i in f], slot, tint)


def frame_matrix(origin, x_axis, y_axis) -> Matrix:
    """由原点和两轴（自动正交化）构造 4x4 变换；z = x × y。"""
    x = Vector(x_axis).normalized()
    y = Vector(y_axis)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


# ---------------------------------------------------------------------------
# 生成 Blender 对象
# ---------------------------------------------------------------------------

_AO_DIRS = None


def _ao_dirs(count: int = 14) -> list:
    global _AO_DIRS
    if _AO_DIRS is None:
        golden = math.pi * (3 - math.sqrt(5))
        dirs = []
        for i in range(count):
            z = 1 - (i + 0.5) / count
            r = math.sqrt(max(0.0, 1 - z * z))
            dirs.append(Vector((math.cos(golden * i) * r, math.sin(golden * i) * r, z)))
        _AO_DIRS = dirs
    return _AO_DIRS


def compute_ao(obj: bpy.types.Object, distance: float = 0.28, floor: float = 0.55) -> list:
    """射线近似环境遮蔽：沿顶点法线半球发射固定方向射线，命中比例映射到 [floor, 1]。"""
    mesh = obj.data
    verts = [v.co.copy() for v in mesh.vertices]
    polys = [tuple(p.vertices) for p in mesh.polygons]
    tree = BVHTree.FromPolygons(verts, polys, all_triangles=False, epsilon=0.0)
    dirs = _ao_dirs()
    out = []
    for v in mesh.vertices:
        n = v.normal
        if n.length < 0.5:
            out.append(1.0)
            continue
        rot = n.to_track_quat("Z", "Y")
        origin = v.co + n * 0.003
        hits = 0.0
        for d in dirs:
            w = rot @ d
            loc, _, _, dist = tree.ray_cast(origin, w, distance)
            if loc is not None:
                hits += 1.0 - 0.5 * (dist / distance)
        occ = hits / len(dirs)
        ao = 1.0 - (1.0 - floor) * min(1.0, occ * 1.25)
        if v.co.z < 0.25:
            ao *= 0.9 + 0.1 * v.co.z / 0.25
        out.append(max(floor * 0.92, ao))
    return out


def _smooth_vertex_tints(mesh, groups: list, face_t) -> dict:
    """平滑组内每个顶点取相邻面（同一组）色的平均；groups 为逐面组号（0 = 不平滑）。
    返回 {面索引: {顶点索引: 颜色}}。在 validate 之后按网格拓扑计算，删掉退化面也不会错位。"""
    acc = {}
    for poly in mesh.polygons:
        g = groups[poly.index]
        if not g:
            continue
        t = face_t.data[poly.index].color
        table = acc.setdefault(g, {})
        for vi in poly.vertices:
            s = table.setdefault(vi, [0.0, 0.0, 0.0, 0])
            s[0] += t[0]
            s[1] += t[1]
            s[2] += t[2]
            s[3] += 1
    avg = {g: {vi: (s[0] / s[3], s[1] / s[3], s[2] / s[3]) for vi, s in table.items()} for g, table in acc.items()}
    return {poly.index: avg[groups[poly.index]] for poly in mesh.polygons if groups[poly.index]}


def to_object(b: Builder, name: str, materials: Sequence[bpy.types.Material], weights: Sequence[dict]) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(c) for c in b.co], [], [list(f) for f in b.faces])
    for m in materials:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", b.fslot)
    ftint = mesh.attributes.new("_ftint", "FLOAT_COLOR", "FACE")
    flat = []
    for t in b.ftint:
        flat.extend((t[0], t[1], t[2], 1.0))
    ftint.data.foreach_set("color", flat)
    ranges = getattr(b, "smooth_ranges", ())
    if ranges:
        fgroup = [0] * len(b.faces)
        for gi, (start, end) in enumerate(ranges):
            for fi in range(start, end):
                fgroup[fi] = gi + 1
        mesh.attributes.new("_fsmooth", "INT", "FACE").data.foreach_set("value", fgroup)
    mesh.validate(clean_customdata=False)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    groups = {}
    for vi, wmap in enumerate(weights):
        for bone, w in wmap.items():
            if w <= 1e-4:
                continue
            g = groups.get(bone)
            if g is None:
                g = groups[bone] = obj.vertex_groups.new(name=bone)
            g.add([vi], w, "REPLACE")
    ao = compute_ao(obj)
    tint = mesh.color_attributes.new("Tint", "BYTE_COLOR", "CORNER")
    face_t = mesh.attributes["_ftint"]
    smooth = {}
    if "_fsmooth" in mesh.attributes:
        groups = [0] * len(mesh.polygons)
        mesh.attributes["_fsmooth"].data.foreach_get("value", groups)
        smooth = _smooth_vertex_tints(mesh, groups, face_t)
        mesh.attributes.remove(mesh.attributes["_fsmooth"])
    colors = []
    for poly in mesh.polygons:
        c = face_t.data[poly.index].color
        group = smooth.get(poly.index)
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            a = ao[vi]
            cc = group[vi] if group is not None else c
            colors.extend((cc[0], cc[1], cc[2], a))
    tint.data.foreach_set("color", colors)
    mesh.attributes.remove(mesh.attributes["_ftint"])
    mesh.color_attributes.active_color = tint
    mesh.color_attributes.render_color_index = mesh.color_attributes.find("Tint")
    return obj
