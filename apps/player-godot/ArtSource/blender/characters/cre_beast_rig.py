"""巡裔驮兽的参数、比例空间、骨架布局与身体轮廓。

核心职责：定义 BeastSpec（体型缩放、腿长、负重、毛色与毛长）；以成年负重兽（A 空间，肩高 1.70 m）书写
          全部关节点与躯干/颈部截面表，经 spec.map 换算到具体个体；给出 37 根以内的骨架布局与躯干权重链。
交互契约：几何模块在 A 空间建模并以 A 空间点计算权重，构建完成后由驱动统一调用 spec.map 变换顶点；
          `layout(spec)` 返回 (骨名, 头, 尾, 父骨) 列表（已映射）；`profile(y)` 返回 (中心 z, 半宽, 上半高, 下半高)；
          `body_x(y, z)` 返回躯干在该高度的外表面半宽，供毛帘贴体垂落。
约束与禁忌：前向 −Y、左侧 +X；脊柱 6 骨（pelvis/spine.1/spine.2/chest/neck.1/neck.2）+ 头/颌 + 四肢各 4 骨 +
          耳/尾，负重兽另有背架、货包、路绳与铃骨；骨架总数 ≤ 40；不在此处生成网格。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from mathutils import Vector

from chr_mesh import KeyTable, hex_lin
from cre_core import blend, chain

C = hex_lin


@dataclass
class BeastSpec:
    cid: str
    display: str
    k: float = 1.0          # 整体缩放（A=1.0）
    legf: float = 1.0       # 腿长系数（膝下 z 拉伸）
    wf: float = 1.0         # 体宽系数
    loaded: bool = True
    coat_len: float = 1.0   # 长毛垂落长度系数
    horn: float = 1.0
    ear: float = 1.0
    head: float = 1.0       # 头部相对缩放（幼兽略大）
    period: float = 1.05    # 行走周期（秒）
    stride: float = 1.25    # 无负重时 A 空间步幅（米/周期）
    seed: int = 11
    palette: dict = field(default_factory=dict)

    def map(self, p) -> Vector:
        p = Vector(p)
        z = p.z * self.k
        z0 = 0.95 * self.k
        z = z * self.legf if z < z0 else z + z0 * (self.legf - 1.0)
        return Vector((p.x * self.k * self.wf, p.y * self.k, z))

    @property
    def stride_m(self) -> float:
        """实际步幅：A 空间步幅 × 体型 × 腿长；负重时缩短 10 %。"""
        return self.stride * self.k * self.legf * (0.9 if self.loaded else 1.0)

    @property
    def speed(self) -> float:
        return self.stride_m / self.period


PAL_A = dict(
    root=C("2B2018"), mid=C("4A3727"), tip=C("7C6248"), frost=C("9C907E"), back=C("33271E"), body=C("43332A"),
    belly=C("3A2C22"), face=C("3C2F26"), muzzle=C("221D1A"), nose=C("141110"), horn=C("4A4036"), horn_tip=C("B4A58A"),
    hoof=C("221C18"), eye=C("0C0A09"), ear_in=C("5C4036"),
)
PAL_B = dict(
    root=C("7C6852"), mid=C("A48E6C"), tip=C("D2C29E"), frost=C("E0D8C4"), back=C("8C765C"), body=C("9C8666"),
    belly=C("8A765E"), face=C("94806A"), muzzle=C("4C4038"), nose=C("2A2420"), horn=C("6E6456"), horn_tip=C("B8AC94"),
    hoof=C("3A322C"), eye=C("0C0A09"), ear_in=C("8A6A5C"),
)

# ---------------------------------------------------------------------------
# A 空间关节（成年负重兽，肩高 1.70 m）
# ---------------------------------------------------------------------------

J = {
    "pelvis": Vector((0, 0.66, 1.40)), "spine.1": Vector((0, 0.28, 1.43)), "spine.2": Vector((0, -0.10, 1.47)),
    "chest": Vector((0, -0.44, 1.50)), "neck.1": Vector((0, -0.80, 1.38)), "neck.2": Vector((0, -1.18, 1.27)),
    "head": Vector((0, -1.54, 1.16)), "muzzle": Vector((0, -1.86, 0.78)),
    "jaw": Vector((0, -1.515, 1.005)), "chin": Vector((0, -1.78, 0.735)),
    "tail.1": Vector((0, 0.99, 1.36)), "tail.2": Vector((0, 1.10, 1.17)), "tail.end": Vector((0, 1.14, 0.93)),
}
LEG = {
    # 前腿：肩、肘、腕、球节、蹄尖（落地）
    "F": (Vector((0.24, -0.72, 1.14)), Vector((0.23, -0.52, 0.86)), Vector((0.22, -0.58, 0.47)),
          Vector((0.22, -0.61, 0.17)), Vector((0.22, -0.74, 0.0))),
    # 后腿：髋、膝、跗、球节、蹄尖
    "H": (Vector((0.21, 0.62, 1.20)), Vector((0.23, 0.40, 0.92)), Vector((0.21, 0.66, 0.50)),
          Vector((0.21, 0.62, 0.17)), Vector((0.21, 0.50, 0.0))),
}
LEG_BONES = ("upper", "lower", "cannon", "hoof")
LEG_PARENT = {"F": "chest", "H": "pelvis"}


def leg_points(fh: str, side: str) -> tuple:
    sx = 1.0 if side == "L" else -1.0
    return tuple(Vector((p.x * sx, p.y, p.z)) for p in LEG[fh])


def leg_bone(fh: str, side: str, part: str) -> str:
    return f"{part}.{fh}.{side}"


def head_axes() -> tuple:
    """头骨轴 a（指向口鼻）、侧向 s=+X、面向 u（额面朝前上），满足 s × u = a。"""
    a = (J["muzzle"] - J["head"]).normalized()
    s = Vector((1, 0, 0))
    return a, s, a.cross(s)


def head_point(sa: float, x: float, uo: float) -> Vector:
    a, s, u = head_axes()
    return J["head"] + a * sa + s * x + u * uo


# ---------------------------------------------------------------------------
# 躯干与颈部截面
# ---------------------------------------------------------------------------

_PROFILE = KeyTable([
    (-1.58, 1.09, 0.13, 0.13, 0.14),
    (-1.40, 1.15, 0.145, 0.15, 0.16),
    (-1.18, 1.20, 0.165, 0.17, 0.20),
    (-0.98, 1.21, 0.21, 0.23, 0.24),
    (-0.84, 1.18, 0.31, 0.34, 0.31),
    (-0.62, 1.20, 0.38, 0.47, 0.33),
    (-0.38, 1.19, 0.41, 0.43, 0.32),
    (-0.05, 1.16, 0.42, 0.33, 0.31),
    (0.30, 1.15, 0.41, 0.29, 0.31),
    (0.70, 1.18, 0.37, 0.26, 0.33),
    (0.95, 1.20, 0.29, 0.23, 0.29),
    (1.06, 1.21, 0.15, 0.13, 0.15),
])


def profile(y: float) -> tuple:
    return _PROFILE(y)


def body_x(y: float, z: float) -> float:
    zc, w, ht, hb = profile(y)
    h = ht if z >= zc else hb
    r = (z - zc) / h
    return w * math.sqrt(max(0.0, 1.0 - r * r))


def drape_x(y: float, z: float, top: float) -> float:
    """毛发自 top 垂落到 z 时贴体的最外半宽：取 [z, top] 区间内躯干最宽处。"""
    best = 0.0
    for i in range(7):
        zz = z + (top - z) * i / 6
        best = max(best, body_x(y, zz))
    return best


def body_top(y: float) -> float:
    zc, _, ht, _ = profile(y)
    return zc + ht


# ---------------------------------------------------------------------------
# 骨架与权重
# ---------------------------------------------------------------------------

def layout(spec: BeastSpec) -> list:
    m = spec.map
    out = [
        ("root", m((0, 0, 0)), m((0, 0, 0.2)), None),
        ("pelvis", m(J["pelvis"]), m(J["spine.1"]), "root"),
        ("spine.1", m(J["spine.1"]), m(J["spine.2"]), "pelvis"),
        ("spine.2", m(J["spine.2"]), m(J["chest"]), "spine.1"),
        ("chest", m(J["chest"]), m(J["neck.1"]), "spine.2"),
        ("neck.1", m(J["neck.1"]), m(J["neck.2"]), "chest"),
        ("neck.2", m(J["neck.2"]), m(J["head"]), "neck.1"),
        ("head", m(J["head"]), m(J["muzzle"]), "neck.2"),
        ("jaw", m(J["jaw"]), m(J["chin"]), "head"),
        ("tail.1", m(J["tail.1"]), m(J["tail.2"]), "pelvis"),
        ("tail.2", m(J["tail.2"]), m(J["tail.end"]), "tail.1"),
    ]
    for side, sx in (("L", 1), ("R", -1)):
        out.append((f"ear.{side}", m((0.13 * sx, -1.55, 1.17)), m((0.32 * sx, -1.50, 1.12)), "head"))
        for fh in ("F", "H"):
            pts = leg_points(fh, side)
            parent = LEG_PARENT[fh]
            for i, part in enumerate(LEG_BONES):
                out.append((leg_bone(fh, side, part), m(pts[i]), m(pts[i + 1]), parent))
                parent = leg_bone(fh, side, part)
        out.append((f"skirt.F.{side}", m((0.38 * sx, -0.50, 1.34)), m((0.46 * sx, -0.50, 0.62)), "chest"))
        out.append((f"skirt.B.{side}", m((0.38 * sx, 0.45, 1.28)), m((0.44 * sx, 0.45, 0.62)), "spine.1"))
    if spec.loaded:
        out += [
            ("bell", m((0, -1.04, 0.97)), m((0, -1.05, 0.83)), "neck.1"),
            ("pack", m((0, -0.05, 1.62)), m((0, -0.05, 1.92)), "spine.2"),
            ("load.L", m((0.50, -0.05, 1.42)), m((0.58, -0.05, 1.02)), "pack"),
            ("load.R", m((-0.50, -0.05, 1.42)), m((-0.58, -0.05, 1.02)), "pack"),
            ("cord", m((0.44, -0.44, 1.42)), m((0.47, -0.44, 1.06)), "pack"),
        ]
    else:
        out.append(("lead", m((0, -1.80, 0.80)), m((0.02, -1.74, 0.42)), "head"))
    return out


TRUNK_PTS = [Vector(p) for p in ((0, 1.15, 1.2), (0, 0.66, 1.18), (0, 0.28, 1.16), (0, -0.10, 1.17),
                                  (0, -0.44, 1.22), (0, -0.84, 1.2), (0, -1.18, 1.2), (0, -1.54, 1.12),
                                  (0, -1.9, 0.8))]
TRUNK_BONES = ["pelvis", "pelvis", "spine.1", "spine.2", "chest", "neck.1", "neck.2", "head"]
trunk_w = chain(TRUNK_PTS, TRUNK_BONES, [0.1, 0.14, 0.14, 0.14, 0.12, 0.09, 0.06])


def leg_chain(fh: str, side: str):
    pts = leg_points(fh, side)
    top = pts[0] + Vector((0, 0, 0.18))
    bones = [LEG_PARENT[fh]] + [leg_bone(fh, side, p) for p in LEG_BONES]
    return chain([top, *pts], bones, [0.09, 0.07, 0.05, 0.035])


def leg_follow(p: Vector, v: float, base: dict) -> dict:
    """贴近腿部的长毛随腿摆动：按平面距离把权重分给近处腿的上/下段骨。"""
    out = base
    for fh in ("F", "H"):
        for side in ("L", "R"):
            pts = leg_points(fh, side)
            z = max(pts[2].z, min(pts[0].z, p.z))
            t = (pts[0].z - z) / (pts[0].z - pts[2].z)
            q = pts[0].lerp(pts[1], min(1.0, t * 2)) if t < 0.5 else pts[1].lerp(pts[2], (t - 0.5) * 2)
            d = math.hypot(p.x - q.x, p.y - q.y)
            k = max(0.0, 1.0 - d / 0.3) ** 1.5 * min(1.0, v * 1.4) * 0.7
            if k > 0.01:
                part = "upper" if t < 0.5 else "lower"
                out = blend(out, {leg_bone(fh, side, part): 1.0}, k)
    return out
