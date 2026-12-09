"""根庭幼体的体型表、体表/甲片曲面函数、骨架布局与分节权重。

核心职责：以最终尺寸（不做映射，前向 −Y、左 +X）定义 8 段（头 + 7 体节）的分界、躯干截面表与节间收缩，
          提供体表点 `body_point` 与第 i 块背甲外表面点 `plate_point`（甲片、苔藓、叶芽共用）；
          给出 6 对根状短腿的髋/膝/足点、两条根须触角，以及 37 骨的骨架布局与“节心刚性、节间过渡”的权重。
交互契约：几何模块直接在此空间建模；`layout()` 返回 (骨名, 头, 尾, 父骨)；`seg_weights(y)` 按静止 y 给出
          体节骨权重；`BONE_Y[骨] = (头 y, 尾 y)` 供动画沿中心线摆放体节骨；腿名 `leg.<n>.<L|R>.<up|low>`。
约束与禁忌：总骨数 ≤ 40；足点严格在 z=0；中心骨链以 seg.4 为根向前后两端展开；不在此处生成网格或动作。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_mesh import KeyTable, hex_lin, smoothstep

C = hex_lin

# 头/体节分界（前→后）：head | seg.1 | ... | seg.7
BOUND = (-0.47, -0.30, -0.12, 0.06, 0.23, 0.39, 0.53)
HEAD_TIP, TAIL_TIP = -0.665, 0.73
SEGS = ("head", "seg.1", "seg.2", "seg.3", "seg.4", "seg.5", "seg.6", "seg.7")
SPAN = {"head": (HEAD_TIP, BOUND[0]), "seg.7": (BOUND[6], 0.68)}
for _i in range(1, 7):
    SPAN[f"seg.{_i}"] = (BOUND[_i - 1], BOUND[_i])
BLEND = 0.055  # 过渡带较宽：蜷缩时内侧连续压缩，不出现体节硬穿插
LEG_SEGS = (1, 2, 3, 4, 5, 6)

PAL = dict(
    belly=C("CDBCA6"), belly_fold=C("8E7C6C"), vein=C("A89AA0"), flank=C("A3937F"), flank_dark=C("85786A"),
    membrane=C("B7A592"),
    bark=C("4A4036"), bark_dark=C("2C2620"), bark_light=C("63574A"), bark_young=C("6B6650"),
    moss=C("3C4820"), moss_light=C("56632A"), bud=C("8C9C4C"), bud_tip=C("B8C084"), lichen=C("858B78"),
    root=C("4E4135"), root_tip=C("7A6A56"), lip=C("6A5250"), mouth=C("2A1A18"), pit=C("3A302C"),
    pore_rim=C("6A6250"),
)
GLOW = (0.25, 0.85, 0.5)

_PROFILE = KeyTable([  # (y, 中心 z, 半宽, 上半高, 下半高)
    (HEAD_TIP, 0.17, 0.075, 0.05, 0.05),
    (-0.645, 0.18, 0.125, 0.09, 0.085),
    (-0.60, 0.195, 0.158, 0.12, 0.1),
    (-0.53, 0.21, 0.17, 0.14, 0.12),
    (-0.47, 0.225, 0.172, 0.155, 0.13),
    (-0.38, 0.24, 0.215, 0.18, 0.15),
    (-0.21, 0.26, 0.245, 0.21, 0.165),
    (-0.03, 0.265, 0.255, 0.215, 0.17),
    (0.145, 0.257, 0.248, 0.20, 0.165),
    (0.31, 0.243, 0.228, 0.18, 0.155),
    (0.46, 0.225, 0.192, 0.15, 0.14),
    (0.60, 0.205, 0.148, 0.115, 0.112),
    (0.68, 0.195, 0.095, 0.085, 0.08),
    (TAIL_TIP, 0.18, 0.03, 0.03, 0.03),
])
POWER = 0.86


def profile(y: float) -> tuple:
    return _PROFILE(y)


def pinch(y: float) -> float:
    """节间收缩量（0..1）：分界处最大。"""
    return max(math.exp(-0.5 * ((y - b) / 0.022) ** 2) for b in BOUND)


def body_point(y: float, a: float, extra: float = 0.0, pinched: bool = True) -> tuple:
    """体表点与近似法线；a=0 为左侧 (+X)，π/2 为背脊，−π/2 为腹中线。下半身在节间收缩更明显。"""
    zc, w, ht, hb = profile(y)
    ca, sa = math.cos(a), math.sin(a)
    k = 1.0
    if pinched:
        k = 1.0 - pinch(y) * (0.035 + 0.07 * (1.0 - smoothstep(-0.2, 0.6, sa)))
    h = ht if sa >= 0 else hb
    cx = math.copysign(abs(ca) ** POWER, ca)
    sy = math.copysign(abs(sa) ** POWER, sa)
    p = Vector((cx * w * k, y, zc + sy * h * k))
    n = Vector((ca / w, 0.0, sa / h)).normalized()
    return p + n * extra, n


def plate_extent(i: int) -> tuple:
    """第 i 块背甲（0=头盔，1..7=体节）：(前缘 y, 后缘 y, 起始角, 终止角)。"""
    if i == 0:
        return -0.648, BOUND[0] - 0.01, 0.42, math.pi - 0.42
    y0, y1 = SPAN[SEGS[i]]
    a0 = (0.3, 0.26, 0.26, 0.32, 0.42, 0.6, 0.8)[i - 1]
    return y0 + 0.03, y1 - 0.008, a0, math.pi - a0


PLATE_K = (0.8, 1.0, 1.18, 1.12, 1.0, 0.86, 0.62, 0.45)  # 前段甲片最厚，后段新生甲片薄


def plate_offset(i: int, v: float, a: float) -> float:
    """背甲厚度：前缘薄、后缘翘起成鳞状台阶；背脊有一道龙骨；后段新生甲片更薄；甲片之间露出软膜。"""
    k = PLATE_K[i]
    base = (0.008 + 0.022 * v ** 1.5) * k
    keel = 0.02 * max(0.0, math.sin(a)) ** 10 * k
    _, _, a0, a1 = plate_extent(i)
    edge = smoothstep(0.0, 0.3, min(a - a0, a1 - a))
    return (base + keel) * (0.5 + 0.5 * edge)


def plate_point(i: int, v: float, a: float, extra: float = 0.0) -> tuple:
    y0, y1, _, _ = plate_extent(i)
    y = y0 + (y1 - y0) * v
    p, n = body_point(y, a, pinched=False)
    return p + n * (plate_offset(i, v, a) + extra), n


# ---------------------------------------------------------------------------
# 腿、触角与骨架
# ---------------------------------------------------------------------------

def seg_center(n: int) -> float:
    y0, y1 = SPAN[f"seg.{n}"]
    return 0.5 * (y0 + y1)


def leg_points(n: int, side: str) -> tuple:
    """(体内根部, 髋, 膝, 足)；膝高于髋向外拱起，足尖落在 z=0。"""
    sx = 1.0 if side == "L" else -1.0
    y = seg_center(n) - 0.01
    zc, w, _, hb = profile(y)
    k = 0.8 + 0.2 * (w / 0.255)
    hz = zc - 0.55 * hb
    hip = Vector((sx * 0.70 * w, y, hz))
    inner = Vector((sx * 0.50 * w, y, hz + 0.02))
    knee = Vector((sx * (0.70 * w + 0.135 * k), y - 0.005, hz + 0.028 * k))
    foot = Vector((sx * (0.70 * w + 0.205 * k), y - 0.02, 0.0))
    return inner, hip, knee, foot


def leg_name(n: int, side: str, part: str) -> str:
    return f"leg.{n}.{side}.{part}"


def feeler_points(side: str) -> tuple:
    sx = 1.0 if side == "L" else -1.0
    return (Vector((sx * 0.065, -0.62, 0.235)), Vector((sx * 0.13, -0.725, 0.2)),
            Vector((sx * 0.2, -0.82, 0.13)))


BONE_Y = {  # 体节骨：(头 y, 尾 y)，沿中心线摆放
    "seg.4": (0.145, BOUND[3]), "seg.3": (BOUND[3], BOUND[2]), "seg.2": (BOUND[2], BOUND[1]),
    "seg.1": (BOUND[1], BOUND[0]), "head": (BOUND[0], HEAD_TIP + 0.03),
    "seg.5": (BOUND[4], BOUND[5]), "seg.6": (BOUND[5], BOUND[6]), "seg.7": (BOUND[6], TAIL_TIP - 0.02),
}
BONE_PARENT = {"seg.4": "root", "seg.3": "seg.4", "seg.2": "seg.3", "seg.1": "seg.2", "head": "seg.1",
               "seg.5": "seg.4", "seg.6": "seg.5", "seg.7": "seg.6"}


def center(y: float) -> Vector:
    return Vector((0.0, y, profile(y)[0]))


def layout() -> list:
    out = [("root", Vector((0, 0, 0)), Vector((0, 0, 0.12)), None)]
    for name in ("seg.4", "seg.3", "seg.2", "seg.1", "head", "seg.5", "seg.6", "seg.7"):
        y0, y1 = BONE_Y[name]
        out.append((name, center(y0), center(y1), BONE_PARENT[name]))
    for side in ("L", "R"):
        b, m, t = feeler_points(side)
        out.append((f"feeler.{side}.1", b, m, "head"))
        out.append((f"feeler.{side}.2", m, t, f"feeler.{side}.1"))
        for n in LEG_SEGS:
            _, hip, knee, foot = leg_points(n, side)
            out.append((leg_name(n, side, "up"), hip, knee, f"seg.{n}"))
            out.append((leg_name(n, side, "low"), knee, foot, leg_name(n, side, "up")))
    return out


def seg_weights(y: float) -> dict:
    """节心刚性、分界 ±BLEND 内平滑过渡的体节权重。"""
    out = {}
    n = len(SEGS)
    for k, name in enumerate(SEGS):
        lo = 1.0 if k == 0 else smoothstep(BOUND[k - 1] - BLEND, BOUND[k - 1] + BLEND, y)
        hi = 1.0 if k == n - 1 else 1.0 - smoothstep(BOUND[k] - BLEND, BOUND[k] + BLEND, y)
        w = lo * hi
        if w > 1e-4:
            out[name] = w
    return out


def socket_points() -> dict:
    top = profile(-0.03)
    return {"socket.head": ("head", Vector((0, -0.60, 0.33))),
            "socket.spore": ("seg.3", Vector((0, -0.03, top[0] + top[2] + 0.08)))}
