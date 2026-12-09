"""根庭（flora-b 组）高精度资产的共享有机构件：材质槽、板根、菌柄与菌伞（带放射菌褶）、层孔菌、垂挂发光荚、根篮、叶丛、苔垫、苔舌。

核心职责：把“长出来而不是盖起来”的造型语言收成可复用函数——板根竖高横窄扎入土中、菌伞内侧有真实菌褶（薄片，可入发光槽）、
          层孔菌为半扁透镜贴在干上、发光荚由叶罩兜着下垂、根篮为编结纹回转体并盛放收获物、叶丛为放射叶片、苔垫与苔舌贴地/贴壳。
交互契约：所有函数把几何写入同一 frontier_kit.Piece（由 piece() 创建，对象名 bld.<key>）；材质名由 materials() 登记为
          mat.bld.<key>.<kind>（kind ∈ bark/moss/membrane/flesh/glow，glow 为 role=bio-glow）；随机数由调用方传入固定种子的 Random。
约束与禁忌：不做石砌、锯木、金属、直墙、树人脸；发光只给真正发光的小面（菌褶、荚、呼吸口沿），不整块自发光；不使用负缩放；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

BARK = (0.62, 0.44, 0.3)
MOSS = (0.5, 0.62, 0.4)
FLESH = (0.85, 0.78, 0.62)
GLOW = (0.62, 0.95, 0.8)

SPECS = {
    "bark": ("trim.nature.bark", BARK, 1.6),
    "moss": ("trim.nature.moss", MOSS, 2.0),
    "membrane": ("trim.fabric.leather", FLESH, 1.2),
    "flesh": ("trim.fabric.leather", FLESH, 1.2),
    "glow": ("trim.fabric.canvas", GLOW, 1.0, None, {"role": "bio-glow"}),
}

# 菌盖轮廓（以盖半径为单位，自下而上：内侧菌褶面 → 盖缘 → 盖面 → 顶）；UNDER 为盖缘点下标。
PARASOL = ((0.0, -0.1), (0.14, -0.1), (0.55, -0.13), (0.88, -0.1), (0.99, -0.05), (1.0, 0.0), (0.93, 0.08), (0.75, 0.15),
           (0.48, 0.21), (0.22, 0.27), (0.08, 0.33), (0.0, 0.34))
BELL = ((0.0, 0.32), (0.2, 0.27), (0.6, -0.05), (0.94, -0.42), (1.0, -0.46), (1.02, -0.4), (0.88, -0.12), (0.7, 0.26),
        (0.45, 0.6), (0.2, 0.82), (0.0, 0.88))
FUNNEL = ((0.0, 0.05), (0.2, 0.0), (0.55, 0.15), (0.9, 0.42), (1.0, 0.56), (0.99, 0.64), (0.86, 0.52), (0.55, 0.3),
          (0.25, 0.14), (0.0, 0.1))
UNDER = {"parasol": 4, "bell": 4, "funnel": 4}
SHAPES = {"parasol": PARASOL, "bell": BELL, "funnel": FUNNEL}


# ---------------------------------------------------------------------------
# 材质与对象
# ---------------------------------------------------------------------------

def materials(asset: str, *kinds, tints: dict | None = None) -> dict:
    """按 kind 顺序登记材质槽，返回 {kind: 材质名}；tints 可覆盖个别槽的色调。"""
    specs = []
    for kind in kinds:
        surface, tint, uv, *rest = SPECS[kind]
        if tints and kind in tints:
            tint = tints[kind]
        specs.append((kind, surface, tint, uv, *rest))
    return dict(zip(kinds, hd.materials(asset, *specs)))


def piece(asset: str, mats: dict) -> Piece:
    glow = mats.get("glow")
    plain = [n for n in mats.values() if n != glow]
    while len(plain) < 3:
        plain.append(plain[-1])
    return Piece(f"bld.{asset}", plain[0], plain[1], plain[2], glow=glow)


def tally(p: Piece, label: str, state: dict) -> None:
    """调试：WP_TALLY=1 时打印自上次调用以来新增的三角面数（收尾倒角前）。"""
    import os
    total = sum(len(f.verts) - 2 for f in p.bm.faces)
    if os.environ.get("WP_TALLY"):
        print(f"tally {label}: +{total - state.get('n', 0)} = {total}")
    state["n"] = total


def horiz(v) -> Vector:
    v = Vector((v[0], v[1], 0.0))
    return v.normalized() if v.length > 1e-6 else Vector((1.0, 0.0, 0.0))


# ---------------------------------------------------------------------------
# 根
# ---------------------------------------------------------------------------

def buttress(p: Piece, top, out, slot: str, rng: random.Random, reach: float = 1.5, r0: float = 0.4, drop: float = 0.5,
             flat: float = 0.5, segments: int = 7):
    """板根：自 top 沿水平 out 外撇、贴地蜿蜒后下扎入土（末端在 z=-drop）；截面竖高横窄，近干处粗。"""
    t = Vector(top)
    d = horiz(out)
    side = Vector((-d.y, d.x, 0.0)) * rng.uniform(-0.2, 0.2)
    g = Vector((t.x, t.y, 0.0))
    ctrl = [t, t + d * reach * 0.3 + side * 0.25 - UP * (t.z * 0.5), g + d * reach * 0.68 + side * 0.7 + UP * 0.08,
            g + d * reach + side - UP * drop]
    return ft.root(p, ctrl, r0, r0 * 0.4, slot, 3, segments, rng, 0.05, 1.0, flat=flat)


def feet(p: Piece, base, slot: str, rng: random.Random, count: int = 4, reach=(0.8, 1.4), r0: float = 0.3, height: float = 0.9,
         start: float = 0.0, drop: float = 0.45):
    """一根立柱脚下四散的板根。"""
    b = Vector(base)
    for k in range(count):
        a = start + 2 * math.pi * k / count + rng.uniform(-0.3, 0.3)
        buttress(p, b + Vector((0.0, 0.0, height * rng.uniform(0.8, 1.1))), (math.cos(a), math.sin(a)), slot, rng,
                 rng.uniform(*reach), r0 * rng.uniform(0.8, 1.1), drop)


def node(p: Piece, at, normal, radius: float, slot: str, segments: int = 8):
    """根节上的发光结/瘤：扁透镜，一半嵌入根内。"""
    m = dk.axis(at, normal)
    prof = [(0.0, -radius * 0.5), (radius * 0.85, -radius * 0.35), (radius, 0.0), (radius * 0.75, radius * 0.35), (0.0, radius * 0.5)]
    ft.lathe(p, prof, slot, segments, matrix=m)


# ---------------------------------------------------------------------------
# 菌
# ---------------------------------------------------------------------------

def _under_z(prof, rim: int, r: float) -> float:
    pts = prof[:rim + 1]
    for (r0, z0), (r1, z1) in zip(pts[:-1], pts[1:]):
        if r0 <= r <= r1 and r1 > r0:
            return z0 + (z1 - z0) * (r - r0) / (r1 - r0)
    return pts[-1][1] if r > pts[-1][0] else pts[0][1]


def cap(p: Piece, top, radius: float, slot: str, kind: str = "parasol", segments: int = 24, wobble: float = 0.05, seed: float = 0.0,
        tilt=(0.0, 0.0), gill_slot: str | None = None, gills: int = 0, gill_depth: float = 0.1, stem_r: float = 0.2,
        gill_thick: float = 0.03, droop: float = 0.0):
    """菌盖：回转体 + 盖缘起伏；gills > 0 时在内侧加放射薄片菌褶（自柄到盖缘内侧）。tilt=(绕 x, 绕 y) 倾斜。返回局部→世界矩阵。"""
    base = SHAPES[kind]
    rim = UNDER[kind]
    prof = [(r * radius, z * radius) for r, z in base]
    m = Matrix.Translation(Vector(top)) @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Rotation(tilt[0], 4, "X")

    def k_of(a):
        return 1 + wobble * (math.sin(3 * a + seed) * 0.6 + math.sin(5 * a + seed * 1.7) * 0.4)

    def warp(a, i, r, z):
        edge = (r / radius) ** 3
        return r * k_of(a), z - droop * radius * edge * (0.5 + 0.5 * math.sin(4 * a + seed))

    ft.lathe(p, prof, slot, segments, matrix=m, warp=warp)
    if gills and gill_slot:
        under = [(r, z) for r, z in base]
        r_in = stem_r / radius * 1.15
        for g in range(gills):
            a = 2 * math.pi * (g + 0.5) / gills
            k = k_of(a)
            r_out = 0.9
            mid = (r_in + r_out) * 0.5
            c, s = math.cos(a), math.sin(a)
            side = Vector((-s, c, 0.0)) * gill_thick / 2
            pts = []
            for rr, dz in ((r_in, 0.0), (r_out, 0.0), (mid, -gill_depth)):
                z = _under_z(under, rim, rr) * radius + 0.035 + dz * radius
                edge = rr ** 3
                z -= droop * radius * edge * (0.5 + 0.5 * math.sin(4 * a + seed))
                q = Vector((c * rr * radius * k, s * rr * radius * k, z))
                pts += [q + side, q - side]
            ft.hull(p, pts, gill_slot, m)
    return m


def stem(p: Piece, base, top, r0: float, r1: float, slot: str, rng: random.Random, bend=(0.0, 0.0), segments: int = 10,
         samples: int = 4, bulb: float = 1.35, sink: float = 0.35):
    """菌柄：自地下 sink 处起、基部膨大、中段可弯；返回柄中心路径。"""
    b, t = Vector(base), Vector(top)
    mid = b.lerp(t, 0.5) + Vector((bend[0], bend[1], 0.0))
    ctrl = [b - UP * sink, b + UP * 0.25, b.lerp(mid, 0.6), mid, mid.lerp(t, 0.6), t]
    path = ft.curve(ctrl, samples)
    n = len(path)
    radii = []
    for i in range(n):
        s = i / (n - 1)
        swell = 1 + (bulb - 1) * max(0.0, 1 - s / 0.22) ** 2
        radii.append((r0 + (r1 - r0) * s ** 0.8) * swell * (1 + rng.uniform(-0.03, 0.03)))
    ft.sweep(p, path, radii, slot, segments)
    return path


def annulus(p: Piece, at, radius: float, slot: str, segments: int = 14, drop: float = 0.25):
    """菌环：柄上下垂的裙边。"""
    c = Vector(at)
    prof = [(radius * 0.9, -drop), (radius * 1.55, -drop * 0.9), (radius * 1.5, -drop * 0.7), (radius * 1.05, 0.05), (radius * 0.9, 0.06)]
    ft.lathe(p, prof, slot, segments, center=c, loop=True)


def shelf(p: Piece, at, yaw: float, width: float, depth: float, thick: float, slot: str, seed: float = 0.0, segments: int = 12,
          tilt: float = 0.0, embed: float = 0.25, crust: str | None = None):
    """层孔菌：半扁透镜，at 为贴附点（干表面），yaw 为外伸方向；背面半圈收进干内（embed 为嵌入比例）。顶面有同心生长纹。
    crust 给定时顶上再盖一层略小的深色硬壳（灵芝式：深色盖面 + 奶油色生长边）。"""
    prof = [(r, z * thick) for r, z in ((0.0, -0.3), (0.45, -0.34), (0.8, -0.2), (0.97, -0.03), (1.0, 0.04), (0.9, 0.13),
                                        (0.72, 0.2), (0.6, 0.33), (0.42, 0.42), (0.28, 0.56), (0.0, 0.62))]
    hw = width / 2

    def warp(a, i, r, z):
        e = depth * hw / math.sqrt((hw * math.cos(a)) ** 2 + (depth * math.sin(a)) ** 2) * (1 + 0.09 * math.sin(3 * a + seed))
        return r * e, z + 0.1 * thick * math.sin(5 * a + seed) * r - 0.3 * thick * r ** 3

    m = (Matrix.Translation(Vector(at) + Vector((math.cos(yaw), math.sin(yaw), 0.0)) * depth * (0.5 - embed))
         @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(-tilt, 4, "Y"))
    ft.lathe(p, prof, slot, segments, matrix=m, warp=warp)
    if crust:
        top = [(r * 0.84, z * thick + 0.025) for r, z in ((0.0, 0.08), (0.97, 0.08), (0.95, 0.17), (0.72, 0.24), (0.6, 0.36),
                                                          (0.42, 0.45), (0.28, 0.58), (0.0, 0.64))]
        ft.lathe(p, top, crust, segments, matrix=m, warp=warp)


def toadstools(p: Piece, center, slot: str, rng: random.Random, count: int = 4, spread: float = 0.35, size=(0.12, 0.28),
               z: float = 0.0, cap_slot: str | None = None):
    """一簇小菌（细节层）；cap_slot 给定时菌盖用该槽（如发光小菌）。"""
    c = Vector(center)
    for _ in range(count):
        a, d = rng.uniform(0, 2 * math.pi), spread * math.sqrt(rng.random())
        s = rng.uniform(*size)
        b = c + Vector((math.cos(a) * d, math.sin(a) * d, z))
        top = b + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), s * 1.6))
        ft.sweep(p, [b - UP * 0.05, b.lerp(top, 0.5), top], [s * 0.2, s * 0.16, s * 0.14], slot, 5)
        prof = [(0.0, -0.02), (s * 0.9, 0.0), (s, s * 0.12), (s * 0.7, s * 0.45), (0.0, s * 0.6)]
        ft.lathe(p, prof, cap_slot or slot, 8, center=top)


# ---------------------------------------------------------------------------
# 发光荚、篮、叶、苔
# ---------------------------------------------------------------------------

def pod(p: Piece, attach, drop: float, length: float, radius: float, glow: str, hood: str, stalk: str, rng: random.Random,
        lobes: int = 3, segments: int = 10, hood_scale: float = 1.5):
    """垂挂发光荚：自 attach 垂下细柄（drop），叶罩兜住荚顶，荚为下垂水滴形。返回荚中心（灯光挂点）。"""
    a = Vector(attach)
    top = a - UP * drop + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 0.0))
    if drop > 0.05:
        path = ft.curve([a, a.lerp(top, 0.5) + Vector((0.03, -0.02, 0.0)), top], 2)
        ft.sweep(p, path, [0.035 - 0.011 * i / (len(path) - 1) for i in range(len(path))], stalk, 5)
    L, r = length, radius
    body = [(0.0, -L), (r * 0.4, -L * 0.92), (r * 0.85, -L * 0.68), (r, -L * 0.45), (r * 0.86, -L * 0.22), (r * 0.5, -L * 0.07),
            (0.0, -L * 0.02)]
    ft.lathe(p, body, glow, segments, center=top)
    rh = r * hood_scale
    hood_prof = [(0.0, -L * 0.08), (rh * 0.55, -L * 0.18), (rh, -L * 0.4), (rh * 1.04, -L * 0.36), (rh * 0.72, -L * 0.12),
                 (rh * 0.3, L * 0.04), (0.0, L * 0.08)]
    phase = rng.uniform(0, math.pi)

    def warp(ang, i, rr, zz):
        lobe = max(0.0, math.cos(lobes * ang + phase))
        return rr * (0.8 + 0.45 * lobe), zz - L * 0.22 * lobe ** 2 * (rr / rh)

    ft.lathe(p, hood_prof, hood, lobes * 4, center=top, warp=warp)
    return top - UP * L * 0.45


def basket(p: Piece, base, radius: float, height: float, slot: str, fill: str | None, rng: random.Random, segments: int = 12,
           items: int = 5, item_size: float = 0.13):
    """根编篮：回转体篮身（编结起伏）+ 卷口；fill 槽给定时上面堆收获物（菌盖或块茎）。"""
    b = Vector(base)
    r, h = radius, height
    prof = [(0.0, 0.0), (r * 0.72, 0.0), (r * 0.92, h * 0.2), (r * 1.02, h * 0.55), (r * 1.08, h * 0.92), (r * 1.12, h),
            (r * 0.98, h * 1.02), (0.0, h * 0.86)]

    def warp(a, i, rr, zz):
        return rr * (1 + 0.035 * math.sin(a * segments / 2 + zz * 18)), zz

    ft.lathe(p, prof, slot, segments, center=b, warp=warp)
    if fill:
        for k in range(items):
            a = 2 * math.pi * k / items + rng.uniform(-0.3, 0.3)
            d = r * 0.5 * (0.3 if k == 0 else 1.0)
            s = item_size * rng.uniform(0.8, 1.2)
            q = b + Vector((math.cos(a) * d, math.sin(a) * d, h * 0.9 + s * 0.4))
            ft.boulder(p, q, (s * 1.2, s, s * 0.7), fill, rng, 12, 0.12, yaw=rng.uniform(0, math.pi), soft=True)


def rosette(p: Piece, center, radius: float, slot: str, rng: random.Random, leaves: int = 5, lift: float = 0.45,
            width: float = 0.32, thick: float = 0.02):
    """叶丛：放射状尖叶（每片为扁菱形凸包），叶尖上扬。"""
    c = Vector(center)
    phase = rng.uniform(0, 2 * math.pi)
    for k in range(leaves):
        a = phase + 2 * math.pi * k / leaves + rng.uniform(-0.15, 0.15)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        s = Vector((-d.y, d.x, 0.0))
        L = radius * rng.uniform(0.8, 1.1)
        pts = []
        for q in (c + UP * 0.02, c + d * L * 0.45 + s * L * width + UP * L * lift * 0.45, c + d * L * 0.45 - s * L * width
                  + UP * L * lift * 0.45, c + d * L + UP * L * lift):
            pts += [q, q + UP * thick]
        ft.hull(p, pts, slot)


def cushion(p: Piece, center, rx: float, ry: float, height: float, slot: str, rng: random.Random, yaw: float = 0.0,
            segments: int = 10, lumps: float = 0.12, sink: float = 0.05):
    """苔垫：椭圆丘，底面埋入 sink（MOUND 轮廓自带 −0.25 高度的下沉，这里抬回）。"""
    c = Vector(center)
    dk.mound(p, (c.x, c.y, c.z + height * 0.25 - sink), rx, ry, height, slot, rng, yaw, lumps, segments)


def tongue(p: Piece, path, w0: float, w1: float, thick: float, slot: str, normal_hint=None, segments: int = 6):
    """苔舌：沿贴壳路径的扁带（宽度 w0→w1），法向取 normal_hint 起始方向。"""
    n = len(path)
    radii = [(thick, (w0 + (w1 - w0) * i / (n - 1)) / 2) for i in range(n)]
    ft.sweep(p, path, radii, slot, segments, normal_hint=normal_hint)


def seedling(p: Piece, base, height: float, stalk: str, bud: str, rng: random.Random):
    """发光幼苗：细茎 + 两片子叶 + 顶端发光芽苞。"""
    b = Vector(base)
    top = b + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), height))
    ft.sweep(p, [b - UP * 0.03, b.lerp(top, 0.5) + Vector((0.02, 0.0, 0.0)), top], [0.018, 0.014, 0.011], stalk, 4)
    a = rng.uniform(0, 2 * math.pi)
    for sgn in (-1, 1):
        d = Vector((math.cos(a), math.sin(a), 0.0)) * sgn
        q = b.lerp(top, 0.6)
        ft.hull(p, [q, q + UP * 0.01, q + d * height * 0.45 + UP * height * 0.2, q + d * height * 0.45 + UP * height * 0.21,
                    q + d * height * 0.25 + Vector((-d.y, d.x, 0)) * height * 0.12 + UP * height * 0.1,
                    q + d * height * 0.25 - Vector((-d.y, d.x, 0)) * height * 0.12 + UP * height * 0.1], stalk)
    ft.lathe(p, [(0.0, -0.01), (height * 0.09, height * 0.04), (height * 0.08, height * 0.12), (0.0, height * 0.17)], bud, 6,
             center=top)
