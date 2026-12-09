"""暖谷（根庭）植被的网格构建工具。

核心职责：在单个 bmesh 中累积植被几何——扫掠管（茎、根、枝）、单面带状叶（芦苇、蕨羽片）、四三角阔叶、
          回转体（菌盖、香蒲穗、苔垫）、噪声扰动的椭球团（树冠叶团芯），最后生成带材质槽的单一网格对象。
交互契约：由 build_vegetation_warmvale.py 与 veg_warmvale_*.py 调用；材质名先经 wp.bind_surface 登记再传入 Veg；
          叶片是单面几何（引擎植被着色器 cull_disabled，背面自动翻转法线），闭合体按构造顺序法线朝外，不做全局重算。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；不使用负缩放；没有 alpha 贴图，叶形全部是真实几何；
          只用 Blender 内置模块。
"""

from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

import wp_blender as wp
from frontier_kit import curve, frames

UP = Vector((0.0, 0.0, 1.0))

# 暖谷植被调色板：key -> (表面, 色调, uvMeters, role)。色调乘在贴图上（苔贴图均值约 0.29/0.40/0.10，树皮约 0.48/0.40/0.32），
# 以 "plant" 开头的材质走引擎植被着色器（风摆、不积雪），名字含 reed/fern 的摆幅更大；
# 其余（只有菌光菌盖）走标准 PBR 着色器，role=bio-glow 夜间发青绿光。
PALETTE = {
    "plant-rootbark": ("trim.nature.bark", (0.86, 0.84, 0.8), 1.2, None),
    "plant-canopy": ("trim.nature.moss", (0.66, 0.92, 1.25), 1.0, None),
    "plant-canopy-dark": ("trim.nature.moss", (0.44, 0.66, 1.05), 1.0, None),
    "plant-reed": ("trim.nature.moss", (0.95, 1.0, 1.1), 1.0, None),
    "plant-reed-straw": ("trim.nature.bark", (0.98, 0.95, 0.62), 1.0, None),
    "plant-reed-head": ("trim.nature.bark", (0.6, 0.4, 0.3), 1.0, None),
    "plant-lily": ("trim.nature.moss", (0.6, 0.92, 1.2), 1.0, None),
    "plant-lily-bud": ("trim.fabric.canvas", (1.0, 0.86, 0.86), 1.0, None),
    "plant-fern": ("trim.nature.moss", (0.85, 1.0, 0.95), 1.0, None),
    "plant-fern-dark": ("trim.nature.moss", (0.55, 0.75, 0.9), 1.0, None),
    "plant-fern-trunk": ("trim.nature.bark", (0.55, 0.45, 0.38), 1.0, None),
    "plant-fern-dry": ("trim.nature.bark", (0.88, 0.62, 0.4), 1.0, None),
    "plant-moss": ("trim.nature.moss", (0.82, 1.0, 0.8), 1.0, None),
    "plant-moss-bloom": ("trim.fabric.canvas", (0.98, 0.62, 0.5), 1.0, None),
    "plant-stump": ("trim.nature.bark", (0.7, 0.62, 0.55), 1.0, None),
    "plant-algae": ("trim.nature.moss", (0.5, 0.62, 0.55), 1.0, None),
    "glowcap": ("trim.fabric.canvas", (0.62, 0.95, 0.86), 0.5, "bio-glow"),
}


def mat(key: str) -> str:
    """登记并返回 mat.env.warmvale.<key>。"""
    surface, tint, meters, role = PALETTE[key]
    params = {"role": role} if role else {}
    return wp.bind_surface(f"mat.env.warmvale.{key}", surface, tint, meters, **params)


def vec(x) -> Vector:
    return Vector(x) if not isinstance(x, Vector) else x.copy()


def horizontal(angle: float) -> Vector:
    return Vector((math.cos(angle), math.sin(angle), 0.0))


def perpendicular(d: Vector, hint: Vector = UP) -> Vector:
    """与 d 垂直、尽量贴近 hint 的单位向量。"""
    n = hint - d * hint.dot(d)
    if n.length < 1e-5:
        alt = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))
        n = alt - d * alt.dot(d)
    return n.normalized()


class Veg:
    """植被网格累积器：每个面带材质槽索引；triangles 属性随时给出当前三角面数。"""

    def __init__(self, name: str, slots):
        self.name = name
        self.slots = list(slots)
        self.bm = bmesh.new()

    # ------------------------------------------------------------------ 基础
    @property
    def triangles(self) -> int:
        return sum(len(f.verts) - 2 for f in self.bm.faces)

    def v(self, co) -> bmesh.types.BMVert:
        return self.bm.verts.new(vec(co))

    def face(self, verts, slot: str):
        unique = list(dict.fromkeys(verts))
        if len(unique) < 3:
            return None
        f = self.bm.faces.new(unique)
        f.material_index = self.slots.index(slot)
        return f

    # ------------------------------------------------------------------ 扫掠管
    def tube(self, path, radii, slot: str, segs: int = 6, start: str = "open", end: str = "cap",
             normal_hint=None, profile=None, phase: float = 0.0):
        """沿路径扫掠圆截面；radii 为单值或逐点列表（元素可为 (rx, ry)）；start/end ∈ open|cap|point。
        profile(a, i) -> 半径系数，用于沟槽、瘤结。返回各环顶点。"""
        pts, _, ns, bs = frames([vec(p) for p in path], normal_hint)
        n = len(pts)
        if isinstance(radii, (int, float, tuple)):
            radii = [radii] * n
        rings = []
        for i in range(n):
            r = radii[i]
            rx, ry = r if isinstance(r, tuple) else (r, r)
            if (i == n - 1 and end == "point") or (i == 0 and start == "point"):
                rings.append([self.v(pts[i])] * segs)
                continue
            ring = []
            for j in range(segs):
                a = phase + 2 * math.pi * j / segs
                k = profile(a, i) if profile else 1.0
                ring.append(self.v(pts[i] + ns[i] * (math.cos(a) * rx * k) + bs[i] * (math.sin(a) * ry * k)))
            rings.append(ring)
        for i in range(n - 1):
            for j in range(segs):
                j2 = (j + 1) % segs
                self.face((rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]), slot)
        if start == "cap":
            self.face(list(reversed(rings[0])), slot)
        if end == "cap":
            self.face(rings[-1], slot)
        return rings

    def branch(self, ctrl, r0: float, r1: float, slot: str, samples: int = 3, segs: int = 6, power: float = 0.9,
               start: str = "open", end: str = "cap", knot: float = 0.0, rng=None, normal_hint=None):
        """锥化的枝/根：Catmull-Rom 控制点插值，半径自 r0 渐变到 r1；knot>0 时逐环随机胀缩成瘤节。"""
        path = curve([vec(c) for c in ctrl], samples)
        n = len(path)
        radii = []
        for i in range(n):
            t = (i / (n - 1)) ** power
            k = 1.0 + (rng.uniform(-knot, knot) if (rng and knot and 0 < i < n - 1) else 0.0)
            radii.append(max(0.004, (r0 + (r1 - r0) * t) * k))
        self.tube(path, radii, slot, segs, start, end, normal_hint)
        return path

    # ------------------------------------------------------------------ 叶
    def blade(self, path, widths, slot: str, up=UP, fold: float = 0.0):
        """单面带状叶：path 各点沿 t×up 方向展开宽度，正面朝 up；宽度为 0 的点收成单点（叶尖）。
        fold>0 时加一列中脉顶点，叶缘相对中脉抬起成浅 V 形，远看有体积。"""
        pts, ts, _, _ = frames([vec(p) for p in path])
        n = len(pts)
        ups = up if isinstance(up, list) else [vec(up)] * n
        cols = []
        for i in range(n):
            t = ts[i]
            side = t.cross(ups[i])
            side = side.normalized() if side.length > 1e-6 else perpendicular(t, Vector((1, 0, 0)))
            nrm = side.cross(t).normalized()
            w = widths[i]
            if w <= 1e-5:
                tip = self.v(pts[i])
                cols.append([tip, tip, tip] if fold else [tip, tip])
                continue
            left = pts[i] - side * w / 2 + nrm * fold * w
            right = pts[i] + side * w / 2 + nrm * fold * w
            cols.append([self.v(left), self.v(pts[i]), self.v(right)] if fold else [self.v(left), self.v(right)])
        for i in range(n - 1):
            a, b = cols[i], cols[i + 1]
            for k in range(len(a) - 1):
                self.face((a[k], a[k + 1], b[k + 1], b[k]), slot)

    def leaf(self, base, direction, up, length: float, width: float, slot: str, droop: float = 0.0,
             cup: float = 0.12, twist: float = 0.0):
        """四三角阔叶：叶基—两侧最宽点—叶尖，沿中脉对折（cup 为叶缘抬起比例），droop 让叶尖下垂。"""
        b = vec(base)
        d = vec(direction).normalized()
        s = d.cross(vec(up))
        s = s.normalized() if s.length > 1e-6 else perpendicular(d, Vector((1, 0, 0)))
        n = s.cross(d).normalized()
        if twist:
            s = (s * math.cos(twist) + n * math.sin(twist)).normalized()
            n = s.cross(d).normalized()

        def at(t: float, w: float) -> Vector:
            return b + d * (length * t) - n * (droop * length * t * t) + s * w + n * (cup * abs(w))

        tip = self.v(at(1.0, 0.0))
        base_v = self.v(b)
        l1, l2 = self.v(at(0.32, -width / 2)), self.v(at(0.7, -width * 0.36))
        r1, r2 = self.v(at(0.32, width / 2)), self.v(at(0.7, width * 0.36))
        self.face((base_v, r1, r2, tip), slot)
        self.face((base_v, tip, l2, l1), slot)

    def pinnate(self, path, pinna_len, slot: str, up=UP, angle: float = 1.0, width_ratio: float = 0.32,
                droop: float = 0.25, start: int = 1, stalk: float = 0.0, fill: float = 0.92):
        """羽状复叶：沿叶轴每个采样点左右各生一片两三角带状羽片（基部占满 fill 倍的节距，相邻羽片几乎相接，
        远看是一整片锯齿缘的叶，近看是羽片）；pinna_len(t) 给出 t∈[0,1] 处的羽片长度；
        stalk>0 时把无羽片的叶柄段做成窄带。angle 越大羽片越垂直于叶轴。"""
        pts, ts, _, _ = frames([vec(p) for p in path])
        n = len(pts)
        ups = up if isinstance(up, list) else [vec(up)] * n
        first = next((i for i in range(start, n - 1) if pinna_len(i / (n - 1)) > 0.01), n - 1)
        if stalk > 0 and first > 0:
            self.blade(pts[:first + 1], [stalk] * (first + 1), slot, ups[:first + 1])
        for i in range(start, n - 1):
            length = pinna_len(i / (n - 1))
            if length <= 0.01:
                continue
            t = ts[i]
            side = t.cross(ups[i])
            if side.length < 1e-6:
                continue
            side.normalize()
            nrm = side.cross(t).normalized()
            seg = (pts[i + 1] - pts[i]).length
            w = min(seg * fill, length * width_ratio * 2.0)
            for sgn in (-1, 1):
                out = (side * sgn * math.sin(angle) + t * math.cos(angle)).normalized()
                sag = nrm * droop * length
                a0 = pts[i]
                a1 = pts[i] + t * w
                # 披针形羽片：基部占满节距，前缘在中段收窄，末端尖；相邻羽片基部相接、尖端分开成细锯齿。
                front = a0 + t * (w * 0.8) + out * length * 0.55 - sag * 0.4
                tip = a0 + out * length + t * (w * 0.2) - sag
                verts = [self.v(a0), self.v(a1), self.v(front), self.v(tip)]
                if sgn > 0:
                    self.face((verts[0], verts[3], verts[2], verts[1]), slot)
                else:
                    self.face((verts[0], verts[1], verts[2], verts[3]), slot)
        tip_len = max(pinna_len(1.0), (pts[-1] - pts[-2]).length * 1.3)
        self.leaf(pts[-2], ts[-1], ups[-1], tip_len, tip_len * 0.32, slot, droop=0.2, cup=0.05)

    # ------------------------------------------------------------------ 体块
    def lathe(self, profile, slot, segs: int = 8, matrix: Matrix | None = None, warp=None):
        """绕局部 Z 的回转体：profile 自下而上 (r, z)，r≈0 处收为单点；slot 可为逐段列表；
        warp(a, i, r, z) -> (r, z) 用于起伏。"""
        mtx = matrix or Matrix()
        slots = [slot] * (len(profile) - 1) if isinstance(slot, str) else list(slot)
        rings = []
        for i, (r, z) in enumerate(profile):
            if r < 1e-4:
                rings.append([self.v(mtx @ Vector((0, 0, z)))] * segs)
                continue
            ring = []
            for j in range(segs):
                a = 2 * math.pi * j / segs
                rr, zz = warp(a, i, r, z) if warp else (r, z)
                ring.append(self.v(mtx @ Vector((rr * math.cos(a), rr * math.sin(a), zz))))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for j in range(segs):
                j2 = (j + 1) % segs
                self.face((rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]), slots[i])
        return rings

    def blob(self, center, radii, slot: str, seed: float, subdiv: int = 1, roughness: float = 0.14,
             flat_bottom: float = 1.0, matrix: Matrix | None = None):
        """噪声扰动的椭球（二十面体细分）；flat_bottom<1 时下半球压扁，作树冠叶团芯或苔团。"""
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=1.0)
        c = vec(center)
        mtx = matrix or Matrix()
        offset = Vector((seed * 3.17, seed * 1.31, seed * 2.03))
        mapping = {}
        for vert in tmp.verts:
            d = vert.co.normalized()
            k = 1.0 + roughness * noise.noise(d * 1.7 + offset) * 2.0
            p = Vector((d.x * radii[0] * k, d.y * radii[1] * k, d.z * radii[2] * k))
            if p.z < 0:
                p.z *= flat_bottom
            mapping[vert] = self.v(c + mtx.to_3x3() @ p)
        for f in tmp.faces:
            self.face([mapping[v] for v in f.verts], slot)
        tmp.free()

    def recenter_xy(self) -> None:
        """把水平包围盒中心移到原点（漂浮簇的轴心取簇中心）。"""
        xs = [v.co.x for v in self.bm.verts]
        ys = [v.co.y for v in self.bm.verts]
        shift = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0.0))
        bmesh.ops.translate(self.bm, vec=shift, verts=self.bm.verts[:])

    # ------------------------------------------------------------------ 输出
    def build(self, smooth_deg: float = 60.0, uv_meters: float = 1.0) -> bpy.types.Object:
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, mesh)
        wp.link(obj)
        for slot in self.slots:
            mesh.materials.append(wp.material(slot))
        wp.set_auto_smooth(obj, smooth_deg)
        wp.box_uv(obj, uv_meters)
        return obj


def arc(a, b, lift: float, samples: int = 4, sag_axis=UP):
    """a→b 的抛物线弧，中点沿 sag_axis 抬起 lift（负值为下垂）。"""
    a, b = vec(a), vec(b)
    return [a.lerp(b, i / samples) + vec(sag_axis) * (lift * 4 * (i / samples) * (1 - i / samples)) for i in range(samples + 1)]


def frond_ups(path, yaw: float, roll: float = 0.0):
    """叶轴各点的叶面法线：叶面含切线与水平侧向（绕前进方向再滚转 roll），正面朝上/朝株心。"""
    heading = horizontal(yaw)
    side = Vector((-heading.y, heading.x, 0.0))
    side = (side * math.cos(roll) + UP * math.sin(roll)).normalized()
    _, ts, _, _ = frames([vec(p) for p in path])
    out = []
    for t in ts:
        n = t.cross(side)
        out.append(n.normalized() if n.length > 1e-6 else UP.copy())
    return out


def arch_frond(base, yaw: float, rise: float, length: float, droop: float, samples: int = 8, tilt: float = 0.0):
    """拱形叶轴：自 base 以仰角 rise 伸出，沿长度逐渐下弯（droop 为末端额外下垂弧度）。"""
    pts = [vec(base)]
    step = length / samples
    heading = horizontal(yaw)
    for i in range(samples):
        t = (i + 0.5) / samples
        elev = rise - droop * t ** 1.4
        side = Vector((-heading.y, heading.x, 0)) * math.sin(tilt * t) * 0.3
        d = (heading * math.cos(elev) + UP * math.sin(elev) + side).normalized()
        pts.append(pts[-1] + d * step)
    return pts
