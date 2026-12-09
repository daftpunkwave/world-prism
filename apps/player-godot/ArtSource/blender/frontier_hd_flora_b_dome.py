"""根庭半埋根室（flora-b 组）的穹体构件：拱根穹壳、扭转拱根与板根脚、膜窗、呼吸口、编根门廊与膜帘。

核心职责：Dome 描述一个半埋的椭圆根穹（壳底埋到 base、顶部呼吸口、拱根数量与扭转）；壳面在相邻拱根之间微微鼓起成苔垫，
          拱根贴壳自地下长出、成对相向扭转、汇入顶部根环；膜窗是绷在两根拱根之间的奶油色膜（上下缘有细根缝线）；
          门廊为三股编辫根拱 + 苔壳拱廊伸入穹体，廊内坡道降到下沉地坪，膜帘半拉并用根环束起。
交互契约：所有函数写入同一 Piece；角度为绕穹心的方位角（Blender，−Y 为正面 = −π/2）；t∈[0,1] 为自壳底到呼吸口的高度参数。
          porch() 返回门廊局部→世界函数与门挂点位置；shell() 的 skip 谓词接收格心世界坐标。
约束与禁忌：几何最低不低于 base−0.05（目录埋深 1.0）；拱根不画成网格经纬（不加水平环根）；发光只在呼吸口沿与少数根结。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from mathutils import Vector

import frontier_hd_flora_b_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

TAU = 2 * math.pi
# 门拱中心线（局部 x 横向、z 向上，单位米，scale=1）：底部略收、腰部最宽、顶部微尖的卵形。
ARCH = ((-1.18, -0.45), (-1.3, 0.5), (-1.3, 1.35), (-1.14, 2.15), (-0.74, 2.8), (0.0, 3.15), (0.74, 2.8), (1.14, 2.15),
        (1.3, 1.35), (1.3, 0.5), (1.18, -0.45))


@dataclass
class Dome:
    cx: float
    cy: float
    rx: float
    ry: float
    height: float
    base: float = -0.95
    vent: float = 0.8
    ribs: int = 8
    rib0: float = -math.pi / 2 + math.pi / 8
    twist: float = 0.28
    fullness: float = 1.0
    cushion: float = 0.14
    seed: float = 0.0
    lean: tuple = (0.0, 0.3)

    def __post_init__(self):
        mean = (self.rx + self.ry) / 2
        self.phi_top = math.acos(min(0.999, (self.vent / mean) ** (1 / self.fullness)))
        self.signs = [1 if k % 2 == 0 else -1 for k in range(self.ribs)]
        if self.ribs % 2:
            self.signs[-1] = -1

    def ellipse(self, a: float) -> float:
        return self.rx * self.ry / math.sqrt((self.ry * math.cos(a)) ** 2 + (self.rx * math.sin(a)) ** 2)

    def surf0(self, a: float, phi: float) -> Vector:
        c, s = max(0.0, math.cos(phi)), math.sin(phi)
        lump = 1 + 0.03 * math.sin(3 * a + 2.1 * phi + self.seed) + 0.018 * math.sin(7 * a - 3.0 * phi + 2 * self.seed)
        r = self.ellipse(a) * c ** self.fullness * lump
        return Vector((self.cx + r * math.cos(a) + self.lean[0] * s * s, self.cy + r * math.sin(a) + self.lean[1] * s * s,
                       self.base + (self.height - self.base) * s))

    def normal(self, a: float, phi: float) -> Vector:
        e = 1e-3
        du = self.surf0(a + e, phi) - self.surf0(a - e, phi)
        dv = self.surf0(a, phi + e) - self.surf0(a, phi - e)
        n = du.cross(dv)
        return n.normalized() if n.length > 1e-9 else UP.copy()

    def rib_angle(self, k: int, t: float) -> float:
        return self.rib0 + k * TAU / self.ribs + self.twist * self.signs[k] * (1 + 0.15 * math.sin(k * 2.3 + self.seed)) * t ** 0.9

    def gap(self, a: float, t: float):
        """方位 a 处所在的拱根间隙：返回 (左侧拱根序号, 间隙内比例, 间隙角宽)。"""
        rel = [((self.rib_angle(k, t) - a) % TAU, k) for k in range(self.ribs)]
        ahead = min(rel)[0]
        behind, k = max(rel)
        width = ahead + (TAU - behind)
        return k, (TAU - behind) / width, width

    def gap_center(self, k: int, t: float) -> float:
        a0 = self.rib_angle(k, t)
        a1 = self.rib_angle((k + 1) % self.ribs, t)
        return a0 + ((a1 - a0) % TAU) / 2

    def cushion_lift(self, a: float, phi: float) -> float:
        t = min(1.0, phi / self.phi_top)
        _, frac, _ = self.gap(a, t)
        return self.cushion * math.sin(math.pi * frac) ** 2 * (1 - t ** 1.5)

    def surf(self, a: float, phi: float, lift: float = 0.0, cushion: bool = True) -> Vector:
        off = lift + (self.cushion_lift(a, phi) if cushion else 0.0)
        return self.surf0(a, phi) + self.normal(a, phi) * off

    def at(self, a: float, t: float, lift: float = 0.0, cushion: bool = True) -> Vector:
        return self.surf(a, t * self.phi_top, lift, cushion)

    def top_center(self) -> Vector:
        s = math.sin(self.phi_top)
        return Vector((self.cx + self.lean[0] * s * s, self.cy + self.lean[1] * s * s, self.base + (self.height - self.base) * s))


# ---------------------------------------------------------------------------
# 壳、拱根、呼吸口、膜窗
# ---------------------------------------------------------------------------

def shell(p: Piece, d: Dome, slot: str, rows: int = 12, cols: int = 56, thick: float = 0.22, skip=None, start: float = 0.0):
    phis = [d.phi_top * (i / rows) ** 0.85 for i in range(rows + 1)]
    grid = [[d.surf(start + TAU * c / cols, phi) for c in range(cols)] for phi in phis]

    def cell_skip(r, c):
        if skip is None:
            return False
        q = (grid[r][c] + grid[r][(c + 1) % cols] + grid[r + 1][c] + grid[r + 1][(c + 1) % cols]) / 4
        return skip(q)

    ft.panel(p, grid, thick, slot, skip=cell_skip, closed_u=True)


def ribs(p: Piece, d: Dome, slot: str, rng: random.Random, r0: float = 0.48, r1: float = 0.24, segments: int = 9,
         flat: float = 0.6, feet: bool = True, reach=(1.0, 1.4), skip_feet=(), t_start: float = 0.08, crown: float = 0.75,
         samples: int = 3, companions=(0, 2, 5), double_feet: bool = True):
    """扭转拱根：宽扁的主根贴壳自地下长出（半埋），在顶部翻上呼吸口、向内勾成一圈根指（冠）；
    每根在 t≈0.22 处向两侧分出贴地板根；companions 中的拱根另有一股细根缠绕。返回各拱根中心路径。"""
    ts = [t_start, 0.16, 0.28, 0.4, 0.52, 0.64, 0.76, 0.87, 0.95]
    centre = d.top_center()
    paths = []
    for k in range(d.ribs):
        ctrl = [d.at(d.rib_angle(k, t), t, (r0 + (r1 - r0) * t) * flat * 0.45, cushion=False) for t in ts]
        a_top = d.rib_angle(k, 1.0) + 0.06 * d.signs[k]
        out = Vector((math.cos(a_top), math.sin(a_top), 0.0))
        lift = crown * (0.8 + 0.35 * math.sin(k * 1.9 + d.seed))
        ctrl += [centre + out * (d.vent + 0.5) + UP * lift * 0.45, centre + out * (d.vent + 0.32) + UP * lift * 0.92,
                 centre + out * (d.vent + 0.05) + UP * lift, centre + out * (d.vent - 0.2) + UP * lift * 0.62]
        path = ft.curve(ctrl, samples)
        n = len(path)
        body = (len(ts) - 1) * samples
        radii = []
        for i in range(n):
            if i <= body:
                swell = 1 + 0.13 * math.sin(i * 0.55 + k * 2.1) + rng.uniform(-0.04, 0.04)
                r = (r0 + (r1 - r0) * (i / body) ** 0.9) * swell
                f = flat + (1 - flat) * max(0.0, (i - body * 0.75) / (body * 0.25))
            else:
                r = r1 * (1 - 0.75 * ((i - body) / (n - 1 - body)) ** 1.5)
                f = 1.0
            radii.append((r * f, r))
        ft.sweep(p, path, radii, slot, segments, normal_hint=d.normal(d.rib_angle(k, ts[0]), ts[0] * d.phi_top))
        paths.append((path, radii, body))
        if k in companions:
            _companion(p, path[:body + 1], radii, slot, d, k)
        if feet and k not in skip_feet:
            a = d.rib_angle(k, 0.22)
            top = d.at(a, 0.22, r0 * 0.25, cushion=False)
            nrm = d.normal(a, 0.22 * d.phi_top)
            for s in ((-1, 1) if double_feet else (1 if k % 2 else -1,)):
                yaw = math.atan2(nrm.y, nrm.x) + s * rng.uniform(0.35, 0.55) * (1 if double_feet else 0.5)
                fk.buttress(p, top, (math.cos(yaw), math.sin(yaw)), slot, rng, rng.uniform(*reach), r0 * 0.75, 0.3, 0.75,
                            segments=5)
    return paths


def sleeve(p: Piece, d: Dome, rib, moss: str, rng: random.Random, s0: float = 0.12, s1: float = 0.6, strands: int = 5):
    """北侧拱根披苔：拱根 s0..s1 段外裹一层起伏的苔套，下段垂几缕苔须（细节层）。"""
    path, radii, body = rib
    i0, i1 = int(s0 * body), int(s1 * body)
    seg = path[i0:i1 + 1]
    rr = []
    for i in range(i0, i1 + 1):
        rx, ry = radii[i]
        fade = math.sin(math.pi * (i - i0) / (i1 - i0)) ** 0.4
        k = 1 + 0.12 * math.sin(i * 1.7) + 0.05
        rr.append(((rx * k + 0.07) * max(0.35, fade), (ry * k + 0.06) * max(0.35, fade)))
    q = seg[0]
    a = math.atan2(q.y - d.cy, q.x - d.cx)
    phi = math.asin(max(-1.0, min(1.0, (q.z - d.base) / (d.height - d.base))))
    rings = ft.sweep(p, seg, rr, moss, 8, normal_hint=d.normal(a, phi))
    for j in range(strands):
        i = int((0.1 + 0.6 * j / max(1, strands - 1)) * (len(rings) - 1))
        low = min(rings[i], key=lambda v: v.co.z).co.copy()
        ft.strip(p, low + Vector((0, 0, 0.03)), rng.uniform(0.5, 0.95), rng.uniform(0.08, 0.14), moss, rng, (0.0, 0.0), 0.02, 4)


def _companion(p: Piece, path, radii, slot: str, d: Dome, k: int, turns: float = 2.5):
    """缠绕主根的一股细根：在主根外半侧螺旋，转到内侧时没入主根。"""
    _, _, ns, bs = ft.frames(path, d.normal(d.rib_angle(k, 0.1), 0.1 * d.phi_top))
    n = len(path)
    pts, rr = [], []
    for i in range(int(n * 0.15), int(n * 0.85)):
        th = turns * TAU * i / n + k
        rx, ry = radii[i]
        pts.append(path[i] + ns[i] * (rx * 0.55 + rx * 0.6 * math.cos(th)) + bs[i] * ry * 1.02 * math.sin(th))
        rr.append(0.1 * (1 - 0.4 * i / n))
    ft.sweep(p, pts, rr, slot, 6)


def vent(p: Piece, d: Dome, bark: str, glow: str, rng: random.Random, collar: float = 0.2, count: int = 22):
    """呼吸口：根指冠之下的一圈细根环 + 喉口发光环 + 下陷的喉杯；返回孢子挂点。"""
    c = d.top_center()
    r = d.vent + 0.12
    ring = [c + Vector((math.cos(a) * r * (1 + 0.05 * math.sin(3 * a + d.seed)), math.sin(a) * r * (1 + 0.05 * math.sin(3 * a + d.seed)),
                        0.05 + 0.05 * math.sin(5 * a))) for a in (TAU * i / count for i in range(count))]
    ft.sweep(p, ring, [collar * (1 + 0.12 * math.sin(4 * i)) for i in range(count)], bark, 7, closed=True)
    rim_r = d.vent - 0.1
    rim = [c + Vector((math.cos(a) * rim_r, math.sin(a) * rim_r, 0.08 + 0.04 * math.sin(3 * a))) for a in
           (TAU * i / (count - 2) for i in range(count - 2))]
    ft.sweep(p, rim, 0.08 * min(1.0, collar / 0.2), glow, 6, closed=True)
    v = d.vent
    ft.lathe(p, [(0.0, -0.85), (v * 0.96, -0.85), (v * 0.96, 0.06), (v * 0.84, 0.06), (v * 0.84, -0.7), (0.0, -0.7)], bark,
             max(10, count - 6), center=c)
    return c + UP * 0.9


def membrane(p: Piece, d: Dome, slot: str, lip: str, k: int, t0: float, t1: float, rows: int = 6, cols: int = 4,
             fill: float = 0.6, bulge: float = 0.09, thick: float = 0.04):
    """膜窗：拱根 k 与 k+1 之间一片竖向种子形（两头尖）的奶油色膜，略鼓，四周一圈细根唇。"""
    grid = []
    for i in range(rows + 1):
        v = i / rows
        t = t0 + (t1 - t0) * v
        phi = t * d.phi_top
        a0 = d.rib_angle(k, t)
        width = (d.rib_angle((k + 1) % d.ribs, t) - a0) % TAU
        ac = a0 + width / 2
        half = width / 2 * fill * max(0.1, math.sin(math.pi * v) ** 0.75)
        grid.append([d.surf(ac + half * (2 * j / cols - 1), phi, 0.04 + bulge * math.sin(math.pi * j / cols) * math.sin(math.pi * v))
                     for j in range(cols + 1)])
    ft.panel(p, grid, thick, slot)
    loop = [row[0] for row in grid] + [row[-1] for row in reversed(grid)]
    ft.sweep(p, loop, 0.075, lip, 5, closed=True)


# ---------------------------------------------------------------------------
# 门廊
# ---------------------------------------------------------------------------

def _arch_z(x: float, scale: float) -> float:
    """门拱中心线在横向 x 处的上沿高度（只取上半段）。"""
    pts = [(ax * scale, az * scale) for ax, az in ARCH[2:9]]
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, z0), (x1, z1) in zip(pts[:-1], pts[1:]):
        if x0 <= x <= x1:
            return z0 + (z1 - z0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def porch(p: Piece, d: Dome, mats: dict, rng: random.Random, a_door: float = -math.pi / 2, scale: float = 1.0,
          curtain_side: int = -1, hood_ribs: int = 2, braid_samples: int = 3):
    """编根门廊：三股编辫根拱（门洞净宽≈1.8、净高≈2.8×scale）、苔壳拱廊伸入穹体、廊上横跨拱根、坡道与根阶、下沉地坪、半拉膜帘。
    返回 (W, skip, door)：W(x, y, z) 为门廊局部→世界（x 横向、y 向穹内、z 向上），skip 为穹壳门洞谓词，door 为门挂点。"""
    bark, moss, membrane_slot = mats["bark"], mats["moss"], mats["membrane"]
    out = Vector((math.cos(a_door), math.sin(a_door), 0.0))
    lat = Vector((-out.y, out.x, 0.0))
    front = d.ellipse(a_door) + 0.5
    origin = Vector((d.cx, d.cy, 0.0)) + out * front

    def W(x, y, z):
        return origin + lat * x - out * y + UP * z

    hood_top = ARCH[5][1] * scale * 1.07 + 0.3
    phi = 0.0
    while d.surf0(a_door, phi).z < hood_top + 0.35 and phi < d.phi_top:
        phi += 0.01
    q = d.surf0(a_door, phi)
    depth = front - math.hypot(q.x - d.cx, q.y - d.cy) + 0.3
    outline = ft.curve([(x * scale * 1.1, 0.0, z * scale * 1.06 + 0.04) for x, z in ARCH], 2)
    ys = [0.12 + (depth - 0.12) * i / 4 for i in range(5)]
    grid = [[W(o.x * (1 + 0.03 * math.sin(i * 1.3 + j)), y, o.z + 0.05 * math.sin(j * 0.9 + i)) for j, o in enumerate(outline)]
            for i, y in enumerate(ys)]
    ft.panel(p, grid, 0.24, moss)
    ctrl = [W(x * scale, 0.0, z * scale) for x, z in ARCH]
    ft.braid(p, ctrl, bark, 3, lambda s: 0.2 - 0.05 * math.sin(math.pi * s), 0.21, 3.2, braid_samples, 6)
    for side in (-1, 1):
        foot = W(side * 1.3 * scale, 0.0, 0.55)
        for k, (dx, dy) in enumerate(((side * 1.0, -0.45), (side * 0.35, -1.0))):
            fk.buttress(p, foot + UP * 0.1 * k, (lat * dx - out * dy), bark, rng, rng.uniform(0.8, 1.05), 0.26, 0.3, 0.75, 6)
    sill = [W(-1.25 * scale, 0.05, -0.12), W(-0.5, 0.18, 0.05), W(0.5, 0.12, 0.06), W(1.25 * scale, 0.02, -0.12)]
    ft.root(p, sill, 0.16, 0.15, bark, 3, 7, rng, 0.06)
    apex_z = ARCH[5][1] * scale * 1.06 + 0.3
    spine = ft.curve([W(0.0, -0.1, apex_z - 0.55), W(0.05, 0.3, apex_z - 0.05), W(0.15, depth * 0.45, apex_z),
                      W(-0.1, depth * 0.85, apex_z - 0.05), W(-0.15, depth + 0.6, apex_z - 0.6)], 3)
    n = len(spine)
    radii = []
    for i in range(n):
        s = i / (n - 1)
        radii.append(0.06 + 0.15 * math.sin(math.pi / 2 * s / 0.35) if s < 0.35 else 0.21 - 0.12 * (s - 0.35) / 0.65)
    ft.sweep(p, spine, radii, bark, 7)
    for i in range(hood_ribs):
        y = depth * (0.4 + 0.35 * i / max(1, hood_ribs - 1))
        pts = [W(o.x * 1.1, y, o.z * 1.04 + 0.12) for o in ft.curve([(x * scale * 1.12, 0.0, z * scale * 1.07) for x, z in ARCH[1:10]], 1)]
        pts = [W(-1.7 * scale, y - 0.2, -0.4)] + pts + [W(1.7 * scale, y + 0.2, -0.4)]
        n = len(pts)
        ft.sweep(p, ft.curve(pts, 2), [0.2 - 0.05 * math.sin(math.pi * i2 / (2 * n - 2)) for i2 in range(2 * n - 1)], bark, 7)
    # 坡道与根阶：门槛在地面，向穹内降到下沉地坪。
    floor = d.base + 0.13
    ramp_end = depth + 0.6
    corners = []
    for bottom in (True, False):
        for y, z in ((0.1, -0.04), (ramp_end, floor)):
            for x in (-1.1 * scale, 1.1 * scale):
                corners.append(W(x, y, max(z - 0.3, d.base + 0.02) if bottom else z))
    hd.faces_hexa(p, corners, bark, facet=True)
    rr = min(d.rx, d.ry) * 0.97
    ft.lathe(p, [(0.0, d.base), (rr, d.base), (rr, floor), (0.0, floor)], bark, 20, center=(d.cx, d.cy, 0.0), soft=False)
    _curtain(p, W, scale, curtain_side, membrane_slot, bark)

    def skip(q):
        rel = q - origin
        x, y = rel.dot(lat), -rel.dot(out)
        return -0.3 < y < depth + 1.0 and abs(x) < 1.25 * scale and q.z < _arch_z(x, scale)

    return W, skip, W(0.0, -0.7, 0.0)


def _curtain(p: Piece, W, scale: float, side: int, slot: str, tie: str):
    """膜帘：挂在门拱内沿，拉向 side 一侧，在 1.0 米高处被根环束起，下摆散开；纵向褶皱。"""
    inner = 1.3 * scale - 0.36
    rows, cols = 7, 6
    grid = []
    for i in range(rows + 1):
        v = i / rows  # 0 顶 → 1 底
        row = []
        for j in range(cols + 1):
            u = j / cols  # 0 贴边 → 1 自由边
            x_top = inner - 1.15 * inner * u
            x_tie = inner - 0.45 * inner * u
            x_bot = inner + 0.05 - 0.8 * inner * u
            z_top = _arch_z(side * x_top, scale) - 0.4
            z = z_top + (0.06 - z_top) * v
            if z > 1.0:
                w = (z - 1.0) / max(0.01, z_top - 1.0)
                x = x_tie + (x_top - x_tie) * w
            else:
                w = (1.0 - z) / 0.94
                x = x_tie + (x_bot - x_tie) * w
            gather = 1 - abs(z - 1.0) / 2.2
            y = 0.32 + (0.05 + 0.07 * gather) * math.sin(u * math.pi * 4.5)
            row.append(W(side * x, y, z))
        grid.append(row)
    ft.panel(p, grid, 0.03, slot)
    c = W(side * (inner * 0.82), 0.32, 1.0)
    ring = [c + Vector((math.cos(a) * 0.24, math.sin(a) * 0.14, 0.03 * math.sin(2 * a))) for a in (TAU * i / 12 for i in range(12))]
    ft.sweep(p, ring, 0.045, tie, 5, closed=True)
