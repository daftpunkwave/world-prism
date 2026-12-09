"""根庭 flora-a 组 HD 资产的共享有机构件（苔庭根厅、藤桥、深根井、幼体池共用）。

核心职责：登记根庭统一材质槽（活根树皮、苔、菌膜、矿壳、温水、菌光）；提供按投影法线扫掠的管体（闭合环无接缝扭转）、
          编辫根环与根弧、发光根节与托根指、垂挂种荚、层孔菌托架、苔垫与苔须、带锯齿边的蕨叶与卷芽、扎入土/水中的板根、
          根束凳与绑根箍。
交互契约：所有函数把几何写入同一 frontier_kit.Piece；坐标为 Blender 米制、Z 向上；随机数由调用方传入固定种子的
          random.Random。材质名为 mat.bld.<key>.<slot>，色调与 flora-b 组约定一致（树皮 0.62/0.44/0.30、
          苔 0.50/0.62/0.40、菌膜 0.85/0.78/0.62、矿壳 0.82/0.78/0.70）；水面槽 shader=water。
约束与禁忌：不建石砌、锯木、金属与直墙；发光槽只给发光的根节/种荚，不整块发光；不写可读文字；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_kit as ft
import kit_hd as hd
import wp_blender as wp
from frontier_kit import UP, Piece

BARK = (0.62, 0.44, 0.3)
MOSS = (0.5, 0.62, 0.4)
MEMBRANE = (0.85, 0.78, 0.62)
MINERAL = (0.82, 0.78, 0.7)
GLOW = (0.45, 0.95, 0.75)
WATER = (0.3, 0.4, 0.4)

SPECS = {
    "bark": ("trim.nature.bark", BARK, 1.5, {}),
    "moss": ("trim.nature.moss", MOSS, 2.0, {}),
    "membrane": ("trim.fabric.leather", MEMBRANE, 1.2, {}),
    "mineral": ("env.grayharbor.rock", MINERAL, 2.5, {}),
    "glow": ("trim.fabric.canvas", GLOW, 0.8, {"role": "bio-glow"}),
}


def slots(key: str, *names: str) -> list[str]:
    """按顺序登记材质槽并返回材质名；"water" 绑定引擎温水着色器。"""
    out = []
    for name in names:
        if name == "water":
            out.append(wp.bind_surface(f"mat.bld.{key}.water", "env.grayharbor.ice", WATER, 4.0, shader="water"))
            continue
        surface, tint, uv, extra = SPECS[name]
        out.append(ft.bind(key, name, surface, tint, uv, None, **extra))
    return out


def piece(key: str, names: list[str]) -> Piece:
    return hd.new_piece(f"bld.{key}", names)


def polar(a: float, r: float, z: float = 0.0, center=(0.0, 0.0)) -> Vector:
    return Vector((center[0] + math.cos(a) * r, center[1] + math.sin(a) * r, z))


# ---------------------------------------------------------------------------
# 投影法线扫掠与编辫根环
# ---------------------------------------------------------------------------

def psweep(p: Piece, path, radii, slot: str, segments: int = 7, hint=UP, closed: bool = False, profile=None, soft: bool = True):
    """沿路径扫掠，截面法线取 hint 在切面上的投影（闭合环首尾不扭）；radii 为单值或逐点列表，元素可为 (rx, ry)。"""
    pts = [Vector(q) for q in path]
    n = len(pts)
    if isinstance(radii, (int, float, tuple)):
        radii = [radii] * n
    prof = profile or ft.circle(segments)
    m = len(prof)
    h = Vector(hint)
    rings = []
    for i in range(n):
        a, b = (pts[(i - 1) % n], pts[(i + 1) % n]) if closed else (pts[max(i - 1, 0)], pts[min(i + 1, n - 1)])
        t = (b - a).normalized()
        nm = h - t * h.dot(t)
        if nm.length < 1e-5:
            nm = Vector((1.0, 0.0, 0.0)) - t * t.x
        nm.normalize()
        bn = t.cross(nm)
        r = radii[i]
        rx, ry = r if isinstance(r, tuple) else (r, r)
        rings.append([p.bm.verts.new(pts[i] + nm * (x * rx) + bn * (y * ry)) for x, y in prof])
    meters = ft.slot_meters(slot)
    mean_r = sum((r[0] + r[1]) / 2 if isinstance(r, tuple) else r for r in radii) / n
    u = [0.0]
    for j in range(m):
        q0, q1 = prof[j], prof[(j + 1) % m]
        u.append(u[-1] + math.hypot(q1[0] - q0[0], q1[1] - q0[1]) * mean_r / meters)
    v = [0.0]
    for i in range(1, n + (1 if closed else 0)):
        v.append(v[-1] + (pts[i % n] - pts[i - 1]).length / meters)
    for i in range(n if closed else n - 1):
        i2 = (i + 1) % n
        for j in range(m):
            j2 = (j + 1) % m
            ft._face(p, (rings[i][j], rings[i][j2], rings[i2][j2], rings[i2][j]), slot, soft,
                     [(u[j], v[i]), (u[j + 1], v[i]), (u[j + 1], v[i + 1]), (u[j], v[i + 1])])
    if not closed:
        ft._face(p, list(reversed(rings[0])), slot, False)
        ft._face(p, rings[-1], slot, False)
    return rings


def ring_braid(p: Piece, center, radius, z, slot: str, strands: int = 2, r_strand: float = 0.2, spread: float = 0.2,
               turns: int = 8, n: int = 80, segments: int = 7, a0: float = 0.0, a1: float = 2 * math.pi, phase: float = 0.0,
               taper: float = 0.0, knot: float = 0.0):
    """绕竖轴的编辫根环/根弧：radius、z 可为角度函数；整圈时 turns 须为整数以闭合；taper>0 时弧段两端收细；
    knot>0 时各股粗细与股距沿环起伏（根瘤感，避免缆绳般的规则）。"""
    closed = abs(a1 - a0 - 2 * math.pi) < 1e-6
    c = Vector(center)
    count = n if closed else n + 1
    for k in range(strands):
        path, radii = [], []
        for i in range(count):
            t = i / n
            a = a0 + (a1 - a0) * t
            rr = radius(a) if callable(radius) else radius
            zz = z(a) if callable(z) else z
            radial = Vector((math.cos(a), math.sin(a), 0.0))
            th = phase + 2 * math.pi * k / strands + turns * 2 * math.pi * t + knot * 2.0 * math.sin(6 * math.pi * t)
            end = 1.0 if closed or taper <= 0 else min(1.0, min(t, 1 - t) / taper) ** 0.5
            lump = 1.0 + knot * (0.6 * math.sin(5 * a + 1.7 * k) + 0.4 * math.sin(11 * a + 0.9 * k))
            sp = spread * (1.0 + 0.5 * knot * math.sin(3 * a + 2.3 * k))
            path.append(c + radial * rr + UP * zz + (radial * math.cos(th) + UP * math.sin(th)) * sp * (0.5 + 0.5 * end))
            radii.append(r_strand * lump * (0.45 + 0.55 * end))
        psweep(p, path, radii, slot, segments, closed=closed)


def collar(p: Piece, center, axis, radius: float, tube: float, slot: str, segments: int = 10):
    """绑根箍：绕任意轴的细根环（扎束根管的“账结”）。"""
    ax = Vector(axis).normalized()
    ref = UP if abs(ax.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    e1 = (ref - ax * ref.dot(ax)).normalized()
    e2 = ax.cross(e1)
    c = Vector(center)
    path = [c + (e1 * math.cos(2 * math.pi * i / segments) + e2 * math.sin(2 * math.pi * i / segments)) * radius for i in range(segments)]
    psweep(p, path, tube, slot, 4, hint=ax, closed=True)


# ---------------------------------------------------------------------------
# 根节、种荚、菌、苔
# ---------------------------------------------------------------------------

def bulb(p: Piece, center, radius: float, slot: str, segments: int = 10, stretch: float = 1.0):
    prof = [(0.0, -1.0), (0.6, -0.82), (0.95, -0.36), (1.0, 0.08), (0.84, 0.55), (0.48, 0.88), (0.0, 1.0)]
    ft.lathe(p, [(r * radius, z * radius * stretch) for r, z in prof], slot, segments, center)


def cradle(p: Piece, center, radius: float, slot: str, rng: random.Random, fingers: int = 4, reach: float = 0.9,
           thick: float = 0.08):
    """托根指：几根细根自下方伸来，贴着根节外缘向上弯拢。"""
    c = Vector(center)
    for k in range(fingers):
        a = 2 * math.pi * k / fingers + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        ctrl = [c - UP * (radius + reach) + d * radius * 0.2, c - UP * radius * 1.05 + d * radius * 0.75,
                c + d * radius * 1.06 + UP * radius * 0.15, c + d * radius * 0.7 + UP * radius * 0.8]
        ft.root(p, ctrl, thick, thick * 0.3, slot, 3, 5)


def pod(p: Piece, top, length: float, radius: float, slot: str, thread_slot: str, rng: random.Random, thread: float = 0.6,
        segments: int = 8):
    """垂挂种荚：一段细根丝自 top 垂下，下挂纺锤形荚体（顶端收口，底端圆钝）。返回荚体中心。"""
    top = Vector(top)
    sway = Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0.0))
    hang = top - UP * thread + sway
    ft.sweep(p, [top + UP * 0.05, top.lerp(hang, 0.5) + sway * 0.6, hang + UP * 0.02], [0.022, 0.018, 0.016], thread_slot, 4)
    prof = [(0.0, -length), (0.42 * radius, -0.94 * length), (0.86 * radius, -0.72 * length), (radius, -0.48 * length),
            (0.82 * radius, -0.22 * length), (0.38 * radius, -0.05 * length), (0.0, 0.0)]
    ft.lathe(p, prof, slot, segments, hang, warp=lambda a, i, r, z: (r * (1 + 0.07 * math.sin(4 * a)), z))
    return hang - UP * length * 0.5


def shelf(p: Piece, center, facing: float, radius: float, slot: str, thick: float = 0.2, segments: int = 12, tilt: float = 0.0):
    """层孔菌托架：扁回转体压成半月形朝 facing 伸出，边缘波状、上面微拱；中心放在宿主根表面。"""
    prof = [(0.0, -0.45), (0.55, -0.4), (0.93, -0.12), (1.0, 0.12), (0.82, 0.45), (0.42, 0.68), (0.0, 0.72)]

    def warp(a, i, r, z):
        k = 0.22 + 0.78 * max(0.0, math.cos(a - facing)) ** 0.55
        return r * k, z + 0.06 * math.sin(5 * a) * r - tilt * r * math.cos(a - facing)

    ft.lathe(p, [(r * radius, z * thick) for r, z in prof], slot, segments, center, warp=warp)


def mushroom(p: Piece, base, height: float, cap: float, slot: str, lean=(0.0, 0.0)):
    base = Vector(base)
    top = base + Vector((lean[0], lean[1], height))
    ft.sweep(p, [base - UP * 0.04, base.lerp(top, 0.5) + Vector((lean[0] * 0.2, lean[1] * 0.2, 0)), top],
             [cap * 0.3, cap * 0.22, cap * 0.2], slot, 5)
    prof = [(0.0, -0.02), (0.18, -0.02), (1.0, 0.06), (0.98, 0.18), (0.66, 0.45), (0.0, 0.58)]
    ft.lathe(p, [(r * cap, z * cap) for r, z in prof], slot, 9, top)


def cushion(p: Piece, center, rx: float, ry: float, rz: float, slot: str, rng: random.Random, yaw: float = 0.0, count: int = 16):
    ft.boulder(p, center, (rx, ry, rz), slot, rng, count, 0.14, yaw=yaw, soft=True)


def beard(p: Piece, top, length: float, slot: str, rng: random.Random, width: float = 0.22, wind=(0.3, 0.2)):
    ft.strip(p, top, length, width, slot, rng, wind, 0.03, 4)


# ---------------------------------------------------------------------------
# 叶、卷芽、根
# ---------------------------------------------------------------------------

def frond(p: Piece, ctrl, width: float, slot: str, rib_slot: str, samples: int = 3, cols: int = 5, thick: float = 0.06,
          serrate: float = 0.22, droop: float = 0.2, midrib: float = 0.12, peak: float = 0.45):
    """宽叶/蕨叶：沿中脉曲线展开的带厚度叶片，锯齿状羽裂边、两侧下垂；中脉为收细的根管。返回中脉点列与标架。"""
    path = ft.curve(ctrl, samples)
    pts, ts, ns, bs = ft.frames(path, UP)
    n = len(pts)
    grid = []
    for i in range(n):
        t = i / (n - 1)
        shape = math.sin(math.pi * min(1.0, t / (2 * peak) if t < peak else 0.5 + (t - peak) / (2 * (1 - peak))))
        w = width * max(0.05, shape) ** 0.75 * (1.0 - serrate * (i % 2) * (0.2 < t < 0.95))
        row = []
        for c in range(cols):
            s = -1.0 + 2.0 * c / (cols - 1)
            row.append(pts[i] + bs[i] * (s * w) - ns[i] * (droop * w * s * s))
        grid.append(row)
    ft.panel(p, grid, thick, slot)
    ft.sweep(p, [q - nm * 0.03 for q, nm in zip(pts, ns)], [midrib * (1 - 0.85 * i / (n - 1)) for i in range(n)], rib_slot, 5)
    return pts, ns, bs


def fiddlehead(p: Piece, base, yaw: float, height: float, coil: float, slot: str, r0: float = 0.14, turns: float = 1.5,
               lean: float = 0.4):
    """卷芽：直立的叶柄在顶端向外卷成渐缩螺旋（新叶未展开）。"""
    base = Vector(base)
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    path = [base + UP * height * t + d * lean * t * t for t in (i / 7 for i in range(8))]
    top = path[-1]
    tangent = (path[-1] - path[-2]).normalized()
    side = (d - tangent * d.dot(tangent)).normalized()
    c = top + side * coil
    steps = int(turns * 14)
    for s in range(1, steps + 1):
        phi = 2 * math.pi * turns * s / steps
        k = math.exp(-0.32 * phi)
        path.append(c + (-side * math.cos(phi) + tangent * math.sin(phi)) * coil * k)
    n = len(path)
    ft.sweep(p, path, [r0 * (1 - 0.7 * i / (n - 1)) for i in range(n)], slot, 6)


def flare(p: Piece, ctrl, r0: float, r1: float, slot: str, rng: random.Random, flat: float = 0.5, samples: int = 4,
          segments: int = 8, knot: float = 0.05):
    """板根/气根：竖高横窄的收细根（flat<1），常用于扎入土中或水中的根足。"""
    return ft.root(p, ctrl, r0, r1, slot, samples, segments, rng, knot, 0.8, flat=flat)


def root_bench(p: Piece, a, b, slot: str, moss: str | None, rng: random.Random, seat: float = 0.48, bow: float = 0.0):
    """根束凳：三股活根并成长凳（两股托底一股压顶），两端弯下扎入土中；可选苔垫。返回凳面中点。"""
    a, b = Vector(a), Vector(b)
    along = (b - a).normalized()
    side = Vector((-along.y, along.x, 0.0))
    length = (b - a).length

    def center(t):
        q = a.lerp(b, t) + side * bow * math.sin(math.pi * t)
        lift = min(1.0, min(t, 1 - t) * length / 0.45)
        return q + UP * (-0.25 + (seat - 0.12 + 0.25) * math.sin(lift * math.pi / 2))

    n = max(8, int(length / 0.3))
    mid = [center(i / n) for i in range(n + 1)]
    for off, dz, r in ((-0.16, -0.14, 0.17), (0.16, -0.14, 0.17), (0.0, 0.0, 0.15)):
        path = [q + side * off + UP * dz + Vector((0, 0, rng.uniform(-0.015, 0.015))) for q in mid]
        psweep(p, path, r, slot, 7)
    if moss:
        cushion(p, center(0.5) + UP * 0.12, length * 0.28, 0.24, 0.07, moss, rng, math.atan2(along.y, along.x))
    return center(0.5) + UP * 0.15
