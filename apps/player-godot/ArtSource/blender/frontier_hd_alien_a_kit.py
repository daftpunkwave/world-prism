"""泊星者（alien-a 组：议会、主工坊、观测塔）高精度资产共用构件。

核心职责：统一四个材质槽（浅色复合壳 / 深色合金 / 细格栅 / 冷青锚光）；提供带等距径向 V 形接缝的回转体、
          按弧长等距刻环缝的二维剖面、带环缝与内侧凹槽灯线的收分刀形塔柱、按弧长重采样的路径、六角体块与锚光灯柱；
          这些是“标尺般等距接缝、凹入灯线、细支撑托起体量”这一泊星者造型语言的基础件。
交互契约：所有函数把几何写入同一 frontier_kit.Piece（槽名取自 slots() 返回的 Slots）；剖面一律为自下而上的 (r, z)，
          外法线 = (dz, -dr)；路径扫掠的截面 x 沿 normal_hint 方向、y 沿副法线；由 kit_hd.finish_hd 统一收尾。
约束与禁忌：锚光槽只给灯线、灯环、端口，不铺满墙面；不做铆钉、锈蚀、波纹板与木构；随机数由调用方传入固定种子；
          单文件 < 500 行。
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass

from mathutils import Matrix, Vector

import frontier_kit as ft
import kit_hd as hd
from frontier_kit import FACETED, UP, Piece

SHELL_TINT = (0.78, 0.80, 0.82)
ALLOY_TINT = (0.24, 0.26, 0.29)
GRATE_TINT = (0.45, 0.47, 0.50)
LIGHT_TINT = (0.50, 0.90, 1.00)


@dataclass(frozen=True)
class Slots:
    shell: str
    alloy: str
    grate: str
    light: str

    @property
    def names(self) -> list[str]:
        return [self.shell, self.alloy, self.grate, self.light]


def slots(asset: str) -> Slots:
    """四槽：shell=哑光浅色复合材料（trim.metal.composite，洁净的浅色缎面金属）、alloy=深色合金、grate=细格栅、light=冷青锚光（role anchor-light）。"""
    names = hd.materials(asset,
                         ("shell", "trim.metal.composite", SHELL_TINT, 2.0, 0.25),
                         ("alloy", "trim.metal.dark-plates", ALLOY_TINT, 2.0, 0.85),
                         ("grate", "trim.metal.walkway", GRATE_TINT, 1.0, 0.6),
                         ("light", "trim.metal.composite", LIGHT_TINT, 1.0, 0.0, {"role": "anchor-light"}))
    return Slots(*names)


def piece(name: str, s: Slots) -> Piece:
    return hd.new_piece(name, s.names)


# ---------------------------------------------------------------------------
# 小体块
# ---------------------------------------------------------------------------

def blk(p: Piece, center, size, slot: str, yaw: float = 0.0, facet: bool = True, m: Matrix | None = None):
    """方块；yaw 绕 Z；m 为外层坐标系。facet=True 不倒角（小件省面）。"""
    mm = (m or Matrix()) @ Matrix.Translation(Vector(center)) @ Matrix.Rotation(yaw, 4, "Z")
    return hd.oblock(p, mm, (0, 0, 0), size, slot, facet)


def hexagon(r: float, start: float = 0.0, center=(0.0, 0.0)) -> list[tuple[float, float]]:
    """正六边形（逆时针）；start=0 时角点朝 ±X，边心朝 ±Y。"""
    return [(center[0] + r * math.cos(start + k * math.pi / 3), center[1] + r * math.sin(start + k * math.pi / 3)) for k in range(6)]


def hex_prism(p: Piece, center, r: float, z0: float, z1: float, slot: str, start: float = 0.0, chamfer: float = 0.0):
    """六角柱；chamfer>0 时顶部收一圈斜面（再加一层薄柱）。"""
    cx, cy = center[0], center[1]
    top = z1 - chamfer
    p.builder.prism(hexagon(r, start, (cx, cy)), z0, top, slot, cap_top=chamfer <= 0, cap_bottom=True)
    if chamfer > 0:
        ft.lathe(p, [(r, top), (r - chamfer, z1), (0.0, z1)], slot, 6, soft=False,
                 matrix=Matrix.Translation((cx, cy, 0.0)) @ Matrix.Rotation(start, 4, "Z"))


# ---------------------------------------------------------------------------
# 剖面：按弧长重采样并刻环缝
# ---------------------------------------------------------------------------

def _cum(poly) -> list[float]:
    out = [0.0]
    for a, b in zip(poly, poly[1:]):
        out.append(out[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return out


def _at(poly, lengths, s: float):
    s = min(max(s, 0.0), lengths[-1])
    i = min(max(bisect.bisect_right(lengths, s) - 1, 0), len(poly) - 2)
    t = (s - lengths[i]) / max(lengths[i + 1] - lengths[i], 1e-9)
    a, b = poly[i], poly[i + 1]
    dr, dz = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dr, dz) or 1.0
    return (a[0] + dr * t, a[1] + dz * t), (dz / length, -dr / length)


def grooved(poly, pitch: float, step: float = 1.2, width: float = 0.08, depth: float = 0.035, margin: float | None = None):
    """二维折线 (r, z) 按弧长重采样，每 pitch 米刻一道 V 形环缝（沿外法线内陷 depth）；返回新的 (r, z) 列表。"""
    lengths = _cum(poly)
    total = lengths[-1]
    margin = pitch / 2 if margin is None else margin
    grooves = []
    s = margin
    while s < total - margin + 1e-6:
        grooves.append(s)
        s += pitch
    count = max(1, round(total / step))
    marks = [(total * i / count, 0) for i in range(count + 1)]
    marks = [(s, k) for s, k in marks if all(abs(s - g) > width for g in grooves)]
    for g in grooves:
        marks += [(g - width / 2, 0), (g, 1), (g + width / 2, 0)]
    out = []
    for s, kind in sorted(marks):
        (r, z), (nr, nz) = _at(poly, lengths, s)
        if kind:
            r, z = r - nr * depth, z - nz * depth
        out.append((max(r, 0.0), z))
    return out


class Profile:
    """回转剖面累加器：每段（点 i → i+1）记材质槽与是否刻径向缝。"""

    def __init__(self):
        self.pts: list[tuple[float, float]] = []
        self.slots: list[str] = []
        self.seam: list[bool] = []

    def add(self, pts, slot: str, seam: bool = False) -> "Profile":
        for q in pts:
            if self.pts and math.dist(self.pts[-1], q) < 1e-4:
                self.slots[-1] = slot
                self.seam[-1] = self.seam[-1] and seam
                continue
            self.pts.append((float(q[0]), float(q[1])))
            self.slots.append(slot)
            self.seam.append(seam)
        return self


def _normals(profile):
    out = []
    n = len(profile)
    for i in range(n):
        a, b = profile[max(i - 1, 0)], profile[min(i + 1, n - 1)]
        dr, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dr, dz) or 1.0
        out.append((dz / length, -dr / length))
    return out


def seamed_lathe(p: Piece, prof: Profile, panels: int = 32, sub: int = 2, gap: float = 0.07, depth: float = 0.035,
                 center=(0.0, 0.0, 0.0), start: float = 0.0, soft: bool = False):
    """绕 Z 的回转体，带 panels 道等距径向 V 形接缝（只刻在 seam=True 的剖面点上，半径小处渐浅）。返回各环顶点。"""
    c = Vector(center)
    pts = prof.pts
    rmax = max(r for r, _ in pts)
    half = gap / 2 / max(rmax, 0.5)
    step = 2 * math.pi / panels
    angles = []
    for k in range(panels):
        a0 = start + k * step
        angles.append((a0, True))
        angles.append((a0 + half, False))
        for j in range(1, sub):
            angles.append((a0 + half + (step - 2 * half) * j / sub, False))
        angles.append((a0 + step - half, False))
    normals = _normals(pts)
    rings = []
    for i, (r, z) in enumerate(pts):
        if r < 1e-4:
            v = p.bm.verts.new(c + Vector((0.0, 0.0, z)))
            rings.append([v] * len(angles))
            continue
        d = depth * min(1.0, r / 2.5) if prof.seam[i] else 0.0
        ring = []
        for a, groove in angles:
            rr, zz = (r - d * normals[i][0], z - d * normals[i][1]) if groove and d > 0 else (r, z)
            ring.append(p.bm.verts.new(c + Vector((rr * math.cos(a), rr * math.sin(a), zz))))
        rings.append(ring)
    m = len(angles)
    for i in range(len(pts) - 1):
        for j in range(m):
            j2 = (j + 1) % m
            ft._face(p, (rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]), prof.slots[i], soft)
    return rings


def ring(p: Piece, profile, slots, z: float = 0.0, segments: int = 32, center=(0.0, 0.0), soft: bool = False):
    """环形截面回转体（loop），profile 为相对 (r, dz)；slots 为单槽或逐段（含收口段）列表。"""
    prof = [(r, z + dz) for r, dz in profile]
    ft.lathe(p, prof, slots, segments, center=(center[0], center[1], 0.0), soft=soft, loop=True)


# ---------------------------------------------------------------------------
# 路径：弧长重采样与环缝站点
# ---------------------------------------------------------------------------

def resample(path, s_values) -> list[Vector]:
    pts = [Vector(q) for q in path]
    lengths = [0.0]
    for a, b in zip(pts, pts[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    out = []
    for s in s_values:
        s = min(max(s, 0.0), lengths[-1])
        i = min(max(bisect.bisect_right(lengths, s) - 1, 0), len(pts) - 2)
        t = (s - lengths[i]) / max(lengths[i + 1] - lengths[i], 1e-9)
        out.append(pts[i].lerp(pts[i + 1], t))
    return out


def path_length(path) -> float:
    pts = [Vector(q) for q in path]
    return sum((b - a).length for a, b in zip(pts, pts[1:]))


def stations(total: float, step: float, pitch: float | None, width: float = 0.06, margin: float = 0.3):
    """沿长度的采样站点 [(s, seam)]：每 step 一个普通站，每 pitch 一道环缝（缝两侧各一站、缝心 seam=True）。"""
    count = max(1, round(total / step))
    marks = [(total * i / count, False) for i in range(count + 1)]
    if pitch:
        grooves = []
        s = margin
        while s < total - margin + 1e-6:
            grooves.append(s)
            s += pitch
        marks = [(s, k) for s, k in marks if all(abs(s - g) > width for g in grooves)]
        for g in grooves:
            marks += [(g - width / 2, False), (g, True), (g + width / 2, False)]
    return sorted(marks)


# ---------------------------------------------------------------------------
# 收分刀形塔柱（议会托柱、观测塔三足、工坊吊轨支腿）
# ---------------------------------------------------------------------------

# 截面（x 沿 normal_hint 外侧，y 沿副法线）；内侧 x=-1 处有一道凹槽放灯线。
BLADE = [(1.0, 0.0), (0.62, 0.8), (-0.62, 0.8), (-1.0, 0.26), (-0.84, 0.13), (-0.84, -0.13), (-1.0, -0.26),
         (-0.62, -0.8), (0.62, -0.8)]


def blade(p: Piece, ctrl, size0, size1, slot: str, hint, light: str | None = None, pitch: float = 0.6,
          groove: float = 0.035, samples: int = 6, light_span=(0.06, 0.94), power: float = 1.0):
    """沿控制点曲线扫掠的收分刀形柱：size=(径向半厚, 切向半宽) 自 size0 收到 size1；每 pitch 米一道环缝；
    light 给定时在内侧凹槽里放一条凹入的灯线。返回 (路径点, 各点 (rx, ry))。"""
    path = ft.curve(ctrl, samples)
    total = path_length(path)
    marks = stations(total, 0.7, pitch, 0.07)
    pts = resample(path, [s for s, _ in marks])
    radii = []
    for s, seam in marks:
        t = (s / total) ** power
        rx = size0[0] + (size1[0] - size0[0]) * t
        ry = size0[1] + (size1[1] - size0[1]) * t
        radii.append((rx - groove, ry - groove) if seam else (rx, ry))
    ft.sweep(p, pts, radii, slot, profile=BLADE, soft=False, normal_hint=hint)
    if light:
        _, _, ns, _ = ft.frames(pts, hint)
        lo, hi = light_span
        idx = [i for i, (s, _) in enumerate(marks) if lo <= s / total <= hi]
        lpath = [pts[i] - ns[i] * (0.84 * max(radii[i][0], 0.05) + 0.012) for i in idx]
        ft.sweep(p, lpath, (1.0, 1.0), light, profile=[(-0.035, -0.07), (0.035, -0.07), (0.035, 0.07), (-0.035, 0.07)],
                 soft=False, normal_hint=hint)
    return pts, radii


# ---------------------------------------------------------------------------
# 锚光灯柱、长凳
# ---------------------------------------------------------------------------

def bollard(p: Piece, s: Slots, x: float, y: float, z: float = 0.0, height: float = 1.15, yaw: float = 0.0):
    """收分六角灯柱：合金底座 + 浅色柱身 + 顶部凹入一圈锚光 + 斜切顶帽。"""
    h = height
    prof = [(0.0, z - 0.12), (0.22, z - 0.12), (0.22, z + 0.06), (0.16, z + 0.12), (0.13, z + h - 0.3),
            (0.105, z + h - 0.27), (0.105, z + h - 0.1), (0.13, z + h - 0.07), (0.09, z + h), (0.0, z + h)]
    sl = [s.alloy, s.alloy, s.alloy, s.shell, s.shell, s.light, s.shell, s.shell, s.shell]
    ft.lathe(p, prof, sl, 6, soft=False, matrix=Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(yaw, 4, "Z"))


def hex_bench(p: Piece, s: Slots, x: float, y: float, z: float = 0.0, r: float = 0.75, yaw: float = 0.0):
    """低矮六角凳：合金基座内收 + 浅色坐面 + 侧面一道凹缝。"""
    m = Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(yaw, 4, "Z")
    prof = [(0.0, z - 0.1), (r * 0.7, z - 0.1), (r * 0.7, z + 0.22), (r, z + 0.26), (r, z + 0.31), (r - 0.03, z + 0.33),
            (r, z + 0.35), (r, z + 0.44), (r - 0.06, z + 0.47), (0.0, z + 0.47)]
    ft.lathe(p, prof, [s.alloy, s.alloy, s.alloy, s.shell, s.shell, s.shell, s.shell, s.shell, s.shell], 6, soft=False, matrix=m)


def facet_small(p: Piece, area: float = 0.08) -> None:
    """收尾前：面积很小的硬表面面不再倒角（小件省面）。"""
    for f in p.bm.faces:
        if f[p.soft] == 0 and f.calc_area() < area:
            f[p.soft] = FACETED


def polar(r: float, a: float, z: float = 0.0) -> Vector:
    return Vector((r * math.cos(a), r * math.sin(a), z))


def axis_frame(origin, direction) -> Matrix:
    return Matrix.Translation(Vector(origin)) @ UP.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()
