"""外域据点（巡裔、根庭、泊星者）共享的有机与硬表面构件工具。

核心职责：在 kit_architecture.Building 之上提供乱石（凸包碎石）、扫掠管（根、绳、杆、型材）、旋转体（菌盖、皮囊、绞盘）、
          带厚度曲面片（兽皮、苔壳、撕裂钢板）、编辫根束与挂点；扫掠与旋转体在建造时写入沿长度展开的 UV 并锁定。
交互契约：Piece 继承 Building，可选第四个 glow 槽；所有构件写入 Piece.builder 的同一 bmesh，面层 soft/uv_locked
          供 frontier_finish.finish() 收尾（倒角、分槽 UV、成因遮罩、分组平滑与挂点导出）。
约束与禁忌：随机数一律由调用方传入固定种子的 random.Random，保证可复现；B 通道是引擎的玻璃标记，外域资产不写 1；
          不使用负缩放；全部构件为闭合体，不留单面片。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable

import bmesh
from mathutils import Matrix, Vector

import wp_blender as wp
from kit_architecture import Building

SOFT = "soft"
# 面标记：0=MeshBuilder 硬表面基元（倒角）、1=有机软面（大角度平滑、不倒角）、2=自带削角的硬面（毛石、端盖，不再倒角）。
SOFT_FACE = 1
FACETED = 2
LOCKED = "uv_locked"
UV_NAME = "UVMap"
UP = Vector((0.0, 0.0, 1.0))


def bind(asset: str, slot: str, surface: str, tint, uv_meters: float, metallic: float | None = None, **params) -> str:
    return wp.bind_surface(f"mat.bld.{asset}.{slot}", surface, tint, uv_meters, metallic, **params)


def slot_meters(name: str) -> float:
    return float(wp.MATERIAL_BINDINGS.get(name, {}).get("uvMeters", 2.0))


@dataclass
class Piece(Building):
    glow: str | None = None
    sockets: list = field(default_factory=list)

    def __post_init__(self):
        super().__post_init__()
        if self.glow is not None:
            self.builder.slots.append(self.glow)
        bm = self.builder.bm
        self.soft = bm.faces.layers.int.new(SOFT)
        self.locked = bm.faces.layers.int.new(LOCKED)
        self.uv = bm.loops.layers.uv.new(UV_NAME)

    @property
    def bm(self) -> bmesh.types.BMesh:
        return self.builder.bm

    def socket(self, name: str, location) -> None:
        self.sockets.append((name, Vector(location)))

    def transform(self, matrix: Matrix) -> None:
        """整体变换已建几何（斜插残骸等）；只允许旋转与平移。"""
        bmesh.ops.transform(self.bm, matrix=matrix, verts=self.bm.verts[:])
        self.soot_points = [tuple(matrix @ Vector(s)) for s in self.soot_points]
        self.sockets = [(n, matrix @ loc) for n, loc in self.sockets]


def _face(p: Piece, verts, slot: str, soft: bool, uvs=None):
    unique = list(dict.fromkeys(verts))
    if len(unique) < 3:
        return None
    face = p.bm.faces.new(unique)
    face.material_index = p.builder.slot(slot)
    face[p.soft] = SOFT_FACE if soft else FACETED
    if uvs is not None and len(unique) == len(verts):
        face[p.locked] = 1
        for loop, uv in zip(face.loops, uvs):
            loop[p.uv].uv = uv
    return face


# ---------------------------------------------------------------------------
# 曲线与标架
# ---------------------------------------------------------------------------

def curve(ctrl, samples: int = 5) -> list[Vector]:
    """Catmull-Rom 样条：控制点之间各插 samples 段。"""
    pts = [Vector(c) for c in ctrl]
    if len(pts) < 3:
        return [pts[0].lerp(pts[-1], i / samples) for i in range(samples + 1)]
    out = []
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[0] * 2 - pts[1]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2 * 2 - p1
        for s in range(samples):
            t = s / samples
            out.append(0.5 * (p1 * 2 + (p2 - p0) * t + (p0 * 2 - p1 * 5 + p2 * 4 - p3) * t * t + (p1 * 3 - p0 - p2 * 3 + p3) * t ** 3))
    out.append(pts[-1])
    return out


def frames(path, normal_hint=None, closed: bool = False):
    """平行移动标架：返回点、切线、法线、副法线。"""
    pts = [Vector(q) for q in path]
    n = len(pts)
    tangents = []
    for i in range(n):
        if closed:
            a, b = pts[(i - 1) % n], pts[(i + 1) % n]
        else:
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        t = b - a
        tangents.append(t.normalized() if t.length > 1e-9 else Vector((0, 0, 1)))
    hint = Vector(normal_hint) if normal_hint is not None else UP
    normal = hint - tangents[0] * hint.dot(tangents[0])
    if normal.length < 1e-5:
        alt = Vector((1, 0, 0)) if abs(tangents[0].x) < 0.9 else Vector((0, 1, 0))
        normal = alt - tangents[0] * alt.dot(tangents[0])
    normals = [normal.normalized()]
    for i in range(1, n):
        q = tangents[i - 1].rotation_difference(tangents[i])
        nm = q @ normals[-1]
        nm = nm - tangents[i] * nm.dot(tangents[i])
        normals.append(nm.normalized())
    binormals = [t.cross(nm) for t, nm in zip(tangents, normals)]
    return pts, tangents, normals, binormals


def circle(segments: int, start: float = 0.0, wobble: Callable[[float], float] | None = None):
    out = []
    for i in range(segments):
        a = start + 2 * math.pi * i / segments
        k = wobble(a) if wobble else 1.0
        out.append((math.cos(a) * k, math.sin(a) * k))
    return out


# ---------------------------------------------------------------------------
# 扫掠、旋转体、曲面片
# ---------------------------------------------------------------------------

def sweep(p: Piece, path, radii, slot: str, segments: int = 8, profile=None, soft: bool = True, caps=(True, True),
          normal_hint=None, twist: float = 0.0, closed: bool = False):
    """沿路径扫掠截面（默认圆）；radii 为单值、逐点列表，元素可为 (rx, ry)。返回各环顶点。"""
    pts, ts, ns, bs = frames(path, normal_hint, closed)
    count = len(pts)
    if isinstance(radii, (int, float, tuple)):
        radii = [radii] * count
    prof = profile or circle(segments)
    m = len(prof)
    meters = slot_meters(slot)
    rings = []
    for i in range(count):
        r = radii[i]
        rx, ry = r if isinstance(r, tuple) else (r, r)
        rx, ry = max(rx, 0.004), max(ry, 0.004)
        ca, sa = math.cos(twist * i), math.sin(twist * i)
        ring = []
        for x, y in prof:
            xr, yr = x * ca - y * sa, x * sa + y * ca
            ring.append(p.bm.verts.new(pts[i] + ns[i] * (xr * rx) + bs[i] * (yr * ry)))
        rings.append(ring)
    mean_r = sum((r[0] + r[1]) / 2 if isinstance(r, tuple) else r for r in radii) / count
    u = [0.0]
    for j in range(m):
        a, b = prof[j], prof[(j + 1) % m]
        u.append(u[-1] + math.hypot(b[0] - a[0], b[1] - a[1]) * mean_r / meters)
    v = [0.0]
    for i in range(1, count + (1 if closed else 0)):
        v.append(v[-1] + (pts[i % count] - pts[i - 1]).length / meters)
    spans = count if closed else count - 1
    for i in range(spans):
        i2 = (i + 1) % count
        for j in range(m):
            j2 = (j + 1) % m
            _face(p, (rings[i][j], rings[i][j2], rings[i2][j2], rings[i2][j]), slot, soft,
                  [(u[j], v[i]), (u[j + 1], v[i]), (u[j + 1], v[i + 1]), (u[j], v[i + 1])])
    if not closed:
        if caps[0]:
            _face(p, list(reversed(rings[0])), slot, False)
        if caps[1]:
            _face(p, rings[-1], slot, False)
    return rings


def tube(p: Piece, a, b, radius: float, slot: str, segments: int = 8, soft: bool = True, radius_end: float | None = None):
    r1 = radius if radius_end is None else radius_end
    return sweep(p, [Vector(a), Vector(b)], [radius, r1], slot, segments, soft=soft)


def lathe(p: Piece, profile, slots, segments: int = 24, center=(0, 0, 0), soft: bool = True, warp=None,
          matrix: Matrix | None = None, loop: bool = False):
    """绕 Z 旋转的回转体；profile 为自下而上的 (r, z)，法线朝外。slots 为单槽名或逐段列表。
    warp(a, i, r, z) -> (r, z) 用于有机起伏；loop=True 时首尾轮廓相连（环形截面，如舷窗框）。"""
    c = Vector(center)
    mtx = matrix or Matrix()
    if loop:
        profile = list(profile) + [profile[0]]
    slot_list = [slots] * (len(profile) - 1) if isinstance(slots, str) else list(slots)
    rings = []
    for i, (r, z) in enumerate(profile[:-1] if loop else profile):
        if r < 1e-4:
            rings.append([p.bm.verts.new(mtx @ (c + Vector((0, 0, z))))] * segments)
            continue
        ring = []
        for j in range(segments):
            a = 2 * math.pi * j / segments
            rr, zz = warp(a, i, r, z) if warp else (r, z)
            ring.append(p.bm.verts.new(mtx @ (c + Vector((rr * math.cos(a), rr * math.sin(a), zz)))))
        rings.append(ring)
    if loop:
        rings.append(rings[0])
    max_r = max(r for r, _ in profile)
    v = [0.0]
    for (r0, z0), (r1, z1) in zip(profile[:-1], profile[1:]):
        v.append(v[-1] + math.hypot(r1 - r0, z1 - z0))
    for i in range(len(profile) - 1):
        meters = slot_meters(slot_list[i])
        for j in range(segments):
            j2 = (j + 1) % segments
            u0 = 2 * math.pi * max_r * j / segments / meters
            u1 = 2 * math.pi * max_r * (j + 1) / segments / meters
            verts = (rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j])
            uvs = [(u0, v[i] / meters), (u1, v[i] / meters), (u1, v[i + 1] / meters), (u0, v[i + 1] / meters)]
            _face(p, verts, slot_list[i], soft, uvs)
    return rings


def panel(p: Piece, grid, thickness: float, slot: str, soft: bool = True, skip=None, closed_u: bool = False):
    """带厚度的曲面片：grid[row][col]，外法线为 du×dv；skip(r, c) 跳过单元，边界自动收口。"""
    rows, cols = len(grid), len(grid[0])
    pts = [[Vector(q) for q in row] for row in grid]

    def at(r, c):
        return pts[min(max(r, 0), rows - 1)][c % cols if closed_u else min(max(c, 0), cols - 1)]

    outer, inner = [], []
    for r in range(rows):
        orow, irow = [], []
        for c in range(cols):
            du = at(r, c + 1) - at(r, c - 1)
            dv = at(r + 1, c) - at(r - 1, c)
            n = du.cross(dv)
            n = n.normalized() if n.length > 1e-9 else UP
            orow.append(p.bm.verts.new(pts[r][c]))
            irow.append(p.bm.verts.new(pts[r][c] - n * thickness))
        outer.append(orow)
        inner.append(irow)
    meters = slot_meters(slot)
    u = [[0.0] * (cols + 1) for _ in range(rows)]
    for r in range(rows):
        for c in range(1, cols + 1):
            u[r][c] = u[r][c - 1] + (pts[r][c % cols] - pts[r][c - 1]).length / meters
    v = [[0.0] * cols for _ in range(rows)]
    for r in range(1, rows):
        for c in range(cols):
            v[r][c] = v[r - 1][c] + (pts[r][c] - pts[r - 1][c]).length / meters
    edges = {}
    span = cols if closed_u else cols - 1
    for r in range(rows - 1):
        for c in range(span):
            if skip is not None and skip(r, c):
                continue
            c2 = (c + 1) % cols
            quad = [(r, c), (r, c2), (r + 1, c2), (r + 1, c)]
            uvs = [(u[r][c], v[r][c]), (u[r][c + 1], v[r][c2]), (u[r + 1][c + 1], v[r + 1][c2]), (u[r + 1][c], v[r + 1][c])]
            _face(p, [outer[a][b] for a, b in quad], slot, soft, uvs)
            _face(p, [inner[a][b] for a, b in reversed(quad)], slot, soft, list(reversed(uvs)))
            for k in range(4):
                a, b = quad[k], quad[(k + 1) % 4]
                key = (min(a, b), max(a, b))
                edges[key] = None if key in edges else (a, b)
    for directed in edges.values():
        if directed is None:
            continue
        a, b = directed
        _face(p, (outer[b[0]][b[1]], outer[a[0]][a[1]], inner[a[0]][a[1]], inner[b[0]][b[1]]), slot, soft)
    unused = [v for row in outer + inner for v in row if not v.link_faces]
    if unused:
        bmesh.ops.delete(p.bm, geom=unused, context="VERTS")
    return outer


# ---------------------------------------------------------------------------
# 乱石、根、绳
# ---------------------------------------------------------------------------

def _merge(p: Piece, src: bmesh.types.BMesh, matrix: Matrix, slot: str, soft: bool):
    mapping = {v: p.bm.verts.new(matrix @ v.co) for v in src.verts}
    faces = [_face(p, [mapping[v] for v in f.verts], slot, soft) for f in src.faces]
    src.free()
    return faces


def hull(p: Piece, points, slot: str, matrix: Matrix | None = None, soft: bool = False):
    src = bmesh.new()
    verts = [src.verts.new(q) for q in points]
    result = bmesh.ops.convex_hull(src, input=verts)
    junk = list(dict.fromkeys(g for g in result["geom_interior"] + result["geom_unused"]
                              if isinstance(g, bmesh.types.BMVert) and not g.link_faces))
    if junk:
        bmesh.ops.delete(src, geom=junk, context="VERTS")
    bmesh.ops.recalc_face_normals(src, faces=src.faces[:])
    return _merge(p, src, matrix or Matrix(), slot, soft)


def stone_points(size, rng: random.Random, chamfer: float = 0.35, jitter: float = 0.04, taper: float = 0.0):
    """削角石块的点云：每个角沿三轴各内收一点，再加微扰，凸包后呈敲打过的毛石。"""
    sx, sy, sz = size
    pts = []
    for cx in (-1, 1):
        for cy in (-1, 1):
            for cz in (-1, 1):
                signs = (cx, cy, cz)
                corner = Vector((cx * sx / 2, cy * sy / 2, cz * sz / 2))
                for axis in range(3):
                    q = corner.copy()
                    q[axis] -= signs[axis] * size[axis] / 2 * chamfer * rng.uniform(0.45, 1.35)
                    q += Vector((rng.uniform(-jitter, jitter) * sx, rng.uniform(-jitter, jitter) * sy,
                                 rng.uniform(-jitter, jitter) * sz))
                    shrink = 1.0 - taper * (q.z / sz + 0.5)
                    q.x *= shrink
                    q.y *= shrink
                    pts.append(q)
    return pts


def place(center, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0) -> Matrix:
    return (Matrix.Translation(Vector(center)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "Y")
            @ Matrix.Rotation(roll, 4, "X"))


def stone(p: Piece, center, size, slot: str, rng: random.Random, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0,
          chamfer: float = 0.35, jitter: float = 0.04, taper: float = 0.0):
    return hull(p, stone_points(size, rng, chamfer, jitter, taper), slot, place(center, yaw, pitch, roll))


def monolith(p: Piece, center, width: float, thickness: float, height: float, slot: str, rng: random.Random,
             yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0):
    """风化立石：自下而上六层不规则截面收分，顶部圆钝；center 为体块中心。"""
    pts = []
    for level, (t, k) in enumerate(((0.0, 1.0), (0.22, 1.04), (0.5, 0.97), (0.76, 0.86), (0.92, 0.62), (1.0, 0.3))):
        phase = rng.uniform(0, 1)
        for i in range(8):
            a = 2 * math.pi * (i + phase * 0.5) / 8
            jitter = 1 + rng.uniform(-0.12, 0.12)
            ex, ey = abs(math.cos(a)) ** 0.6 * math.copysign(1, math.cos(a)), abs(math.sin(a)) ** 0.6 * math.copysign(1, math.sin(a))
            pts.append(Vector((ex * width / 2 * k * jitter, ey * thickness / 2 * k * jitter,
                               (t - 0.5) * height + rng.uniform(-0.03, 0.03) * height * (0 < level < 5))))
    return hull(p, pts, slot, place(center, yaw, pitch, roll))


def boulder(p: Piece, center, radii, slot: str, rng: random.Random, count: int = 20, noise: float = 0.16,
            yaw: float = 0.0, soft: bool = False):
    pts = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        r = math.sqrt(1 - z * z)
        a = golden * i + rng.uniform(-0.2, 0.2)
        k = 1 + rng.uniform(-noise, noise)
        pts.append(Vector((math.cos(a) * r * radii[0] * k, math.sin(a) * r * radii[1] * k, z * radii[2] * k)))
    return hull(p, pts, slot, place(center, yaw), soft)


def root(p: Piece, ctrl, r0: float, r1: float, slot: str, samples: int = 4, segments: int = 7, rng=None,
         knot: float = 0.0, power: float = 0.8, normal_hint=None, flat: float | None = None):
    """锥化的根/枝；flat 提供时截面竖高横窄，竖直方向取 normal_hint（默认向上）。"""
    path = curve(ctrl, samples)
    n = len(path)
    radii = []
    for i in range(n):
        t = (i / (n - 1)) ** power
        k = 1 + (rng.uniform(-knot, knot) if rng else 0.0)
        r = max(0.006, (r0 + (r1 - r0) * t) * k)
        radii.append((r, r * flat) if flat is not None else r)
    sweep(p, path, radii, slot, segments, normal_hint=normal_hint or (UP if flat is not None else None))
    return path


def braid(p: Piece, ctrl, slot: str, strands: int = 3, radius=0.2, spread: float = 0.22, turns: float = 2.0,
          samples: int = 5, segments: int = 7, phase: float = 0.0, normal_hint=None):
    """编辫根束：多股绕中心线螺旋；radius 可为 s∈[0,1] 的函数。返回各股路径。"""
    center = curve(ctrl, samples)
    pts, _, ns, bs = frames(center, normal_hint)
    n = len(pts)
    base = radius(0.0) if callable(radius) else radius
    paths = []
    for k in range(strands):
        path, radii = [], []
        for i in range(n):
            s = i / (n - 1)
            th = phase + 2 * math.pi * k / strands + turns * 2 * math.pi * s
            r = radius(s) if callable(radius) else radius
            # 股距随股径收放，细处仍保持缠绕而不分离。
            path.append(pts[i] + (ns[i] * math.cos(th) + bs[i] * math.sin(th)) * spread * (r / max(1e-4, base)))
            radii.append(r)
        sweep(p, path, radii, slot, segments)
        paths.append(path)
    return paths


def rope(p: Piece, a, b, slot: str, radius: float = 0.02, sag: float = 0.08, steps: int = 8, segments: int = 5):
    a, b = Vector(a), Vector(b)
    path = [a.lerp(b, i / steps) - UP * sag * 4 * (i / steps) * (1 - i / steps) for i in range(steps + 1)]
    sweep(p, path, radius, slot, segments)
    return path


def lashing(p: Piece, center, axis, radius: float, slot: str, bands: int = 3, width: float = 0.035, gap: float = 0.012,
            segments: int = 10):
    """绳绑：沿杆轴的几道并排绳圈。"""
    axis = Vector(axis).normalized()
    c = Vector(center)
    total = bands * width + (bands - 1) * gap
    for k in range(bands):
        o = -total / 2 + k * (width + gap)
        sweep(p, [c + axis * o, c + axis * (o + width)], radius, slot, segments)


def strip(p: Piece, top, length: float, width: float, slot: str, rng: random.Random, wind=(1.0, 0.0), thickness: float = 0.012,
          steps: int = 5):
    """垂挂布条/皮条：自挂点下垂并顺风偏摆。"""
    top = Vector(top)
    w = Vector((wind[0], wind[1], 0.0))
    side = Vector((-w.y, w.x, 0.0)).normalized() if w.length > 1e-6 else Vector((1, 0, 0))
    path = []
    for i in range(steps + 1):
        t = i / steps
        drift = w * (0.35 * length * t ** 1.4) + side * (0.06 * length * math.sin(t * 5 + rng.uniform(0, 3)))
        path.append(top + drift - UP * length * t * (1 - 0.25 * t))
    radii = [((1.0 - 0.35 * i / steps), 1.0) for i in range(steps + 1)]
    prof = [(-thickness / 2, -width / 2), (thickness / 2, -width / 2), (thickness / 2, width / 2), (-thickness / 2, width / 2)]
    sweep(p, path, radii, slot, profile=prof, normal_hint=w if w.length > 1e-6 else Vector((1, 0, 0)))
    return path
