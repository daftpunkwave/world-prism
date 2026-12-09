"""大根厅（flora-great-root）的几何基准与外围构件：鳞茎轮廓、肋根角度、根拱门廊、板根与气根、记账根管与根节桩、厅内根心。

核心职责：定义鳞茎形厅身的轮廓 r(z)、16 根肋根的方位（门两侧肋根下部外撇、6 米以上整体缓慢扭转）与表面取点；
          建入口根拱门廊（三道交叉尖拱、脊根、侧根、菌膜拱顶、两条根束凳与悬挂发光荚灯）；板根自肋根下部外撑、
          越过岛缘扎入水中（含侧枝与红树式拱形气根）；四条三股记账根管沿地面通向根节桩并没入水中，桩顶发光根节、
          管上串着发光“账珠”；厅内根心（根丘、托根指与大发光根节）、放射地根与议席环。
交互契约：供 frontier_hd_flora_a_hall 调用；函数把几何写入传入的 Piece，并返回需要的挂点位置。坐标 Blender 米制，入口 −Y。
约束与禁忌：岛台半径约 14 米（z=0），根足越过岛缘后下探，最低不低于 z −2.2；z > −0.25 的几何保持在 ±19.9 米内；
          门廊净宽 ≥ 3.6 米、尖拱 ≥ 4.4 米高；不建直墙与石木构件；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_a_kit as fk
import frontier_kit as ft
from frontier_kit import UP

DOOR = -math.pi / 2
N_RIBS = 16
TWIST = 0.16
# 鳞茎轮廓 (r, z)：底部内收坐在根盘上，腰部外鼓，向上收成颈口（眼孔）并略外翻。
PROFILE_CTRL = [(9.95, -0.9), (9.75, 0.4), (9.95, 2.2), (10.25, 4.4), (10.1, 6.6), (9.2, 9.0), (7.6, 11.3), (5.5, 13.4),
                (3.7, 15.3), (2.75, 17.1), (2.35, 18.9), (2.5, 20.2)]
PROF = [(q.x, q.y) for q in ft.curve([(r, z, 0.0) for r, z in PROFILE_CTRL], 4)]
# 门洞尖拱（贴厅身）与门廊外拱 (y, 拱顶高, 半宽)；门洞拱 y 仅用于拱顶插值，实体沿厅身曲面。
ARCHES = ((-10.3, 8.4, 2.3), (-13.3, 7.1, 3.0))
SPRING = 3.0
SPLAY = 0.17
LEAN = 1.0
CONDUITS = (math.radians(-22.5), math.radians(-157.5), math.radians(45.0), math.radians(135.0))


def r_at(z: float) -> float:
    if z <= PROF[0][1]:
        return PROF[0][0]
    for (r0, z0), (r1, z1) in zip(PROF, PROF[1:]):
        if z <= z1:
            return r0 + (r1 - r0) * (z - z0) / max(1e-6, z1 - z0)
    return PROF[-1][0]


def twist(z: float) -> float:
    return TWIST * max(0.0, z - 6.0) / 14.0


def is_main(k: int) -> bool:
    return k % 2 == 0 or k == N_RIBS - 1


def rib_angle(k: int, z: float) -> float:
    a = DOOR + math.pi / N_RIBS + k * 2 * math.pi / N_RIBS + twist(z)
    if k in (0, N_RIBS - 1) and z < 10.0:
        a += (SPLAY if k == 0 else -SPLAY) * (1 - max(z, 0.0) / 10.0) ** 1.2
    return a


def bay_angles(k: int, z: float) -> tuple[float, float]:
    a0, a1 = rib_angle(k, z), rib_angle((k + 1) % N_RIBS, z)
    if a1 < a0:
        a1 += 2 * math.pi
    return a0, a1


def lobe(a: float) -> float:
    """厅身平面上的轻微不对称起伏（长出来的，不是旋出来的）。"""
    return 1.0 + 0.035 * math.sin(3 * a + 0.7) + 0.02 * math.sin(5 * a + 2.0)


def radius(a: float, z: float, off: float = 0.0) -> float:
    return r_at(z) * lobe(a) + off


def surf(a: float, z: float, off: float = 0.0) -> Vector:
    return fk.polar(a, radius(a, z, off), z)


# ---------------------------------------------------------------------------
# 门廊
# ---------------------------------------------------------------------------

def arch_pt(theta: float, side: int, hw: float, h: float, y: float, lean: float = 0.0) -> Vector:
    """尖拱曲线：theta 0=起拱点（竖直切线）→ 1=拱顶（约 35° 尖角）；lean 让拱顶向 −Y 前探（佛焰苞罩口）。"""
    return Vector((side * hw * (1 - theta ** 1.4), y - lean * theta ** 1.2, SPRING + (h - SPRING) * theta ** 0.7))


def arch_dims(y: float) -> tuple[float, float]:
    """门廊沿 y 的拱高与半宽（门洞拱与外拱之间线性插值、两端外推）。"""
    (y1, h1, w1), (y2, h2, w2) = ARCHES
    t = (y - y2) / (y1 - y2)
    return h2 + (h1 - h2) * t, w2 + (w1 - w2) * t


def on_bulb(q: Vector, off: float = 0.4) -> Vector:
    """把门洞拱上的点投到厅身前表面（随鳞茎外鼓前倾）。"""
    r = radius(DOOR, q.z, off)
    return Vector((q.x, -math.sqrt(max(0.01, r * r - q.x * q.x)), q.z))


def porch(p, s, rng: random.Random) -> dict:
    """门洞尖拱（三股编辫、贴厅身）+ 佛焰苞式菌膜罩（由厅身向前张开、渐宽渐低）+ 罩口三股外拱（尖顶交叉、拱脚板根入土）；
    脊根与两侧边根、罩顶苔垫、罩下两条根束凳与悬挂荚灯。"""
    bark, moss, membrane, glow = s
    for idx, (y, h, hw) in enumerate(ARCHES):
        portal = idx == 0
        lean = 0.0 if portal else LEAN
        for side in (-1, 1):
            ctrl = [Vector((side * (hw + 0.12), y, -0.5)), Vector((side * hw, y, 1.2))]
            ctrl += [arch_pt(t, side, hw, h, y, lean) for t in (0.0, 0.3, 0.58, 0.82, 1.0)]
            ctrl.append(arch_pt(1.0, side, hw, h, y, lean) + Vector((-side * 0.6, -0.1, -0.45)))
            if portal:
                ctrl = [on_bulb(q) for q in ctrl]
            ft.braid(p, ctrl, bark, 3, lambda t: 0.27 - 0.08 * t, 0.24, 3.0, 3, 6, phase=idx * 2 + side)
            if portal:
                continue
            foot = Vector((side * hw, y, 0.3))
            for da, reach in ((0.0, 1.4), (-0.9, 1.1)):
                out = Vector((side * math.cos(da), math.sin(da), 0.0))
                fk.flare(p, [foot + UP * 0.8, foot + out * reach * 0.45 + Vector((0, 0, 0.05)),
                             foot + out * reach + Vector((0, 0, -0.6))], 0.36, 0.1, bark, rng, 0.6, 3, 7)
    # 菌膜罩：截面为尖拱（拱腰以上），由门洞向外拱渐宽渐低，中段外鼓；后端插入厅身。
    ys = (-9.95, -10.65, -11.35, -12.05, -12.75, -13.4)
    rows = []
    for v, y in enumerate(ys):
        h, hw = arch_dims(y)
        d = 0.3 + 0.32 * math.sin(math.pi * v / (len(ys) - 1))
        lean = LEAN * (v / (len(ys) - 1)) ** 1.5
        low = 0.06 + 0.3 * (v / (len(ys) - 1)) ** 1.3
        thetas = [low + (0.95 - low) * s for s in (0.0, 0.24, 0.47, 0.67, 0.84, 1.0)]
        row = [arch_pt(t, -1, hw + d, h + d, y, lean) for t in thetas] + [arch_pt(1.0, 1, hw + d, h + d + 0.02, y, lean)]
        row += [arch_pt(t, 1, hw + d, h + d, y, lean) for t in reversed(thetas)]
        inner = 0 < v < len(ys) - 1
        rows.append([q + Vector((0, 0, 0.05 * math.sin(i * 1.7 + y) * inner * (0 < i < len(row) - 1))) for i, q in enumerate(row)])
    ft.panel(p, rows, 0.1, membrane)
    ridge = [rows[-1][6] + Vector((0, -0.35, 0.05))] + [r[6] + UP * 0.14 for r in rows[1:-1][::-1]] + [Vector((0.0, -8.7, 9.9))]
    ft.root(p, ridge, 0.2, 0.26, bark, 3, 7, rng, 0.04)
    for side in (-1, 1):
        c0 = 0 if side < 0 else len(rows[0]) - 1
        edge = [r[c0] + UP * 0.05 for r in rows[::-1]]
        ft.root(p, [edge[0] + Vector((0, -0.25, -0.15))] + edge + [Vector((side * 2.3, -9.5, 4.4))], 0.17, 0.21, bark, 3, 6, rng, 0.05)
    for y, side, t in ((-12.3, -1, 0.7), (-11.3, 1, 0.55), (-12.6, 1, 0.84), (-10.9, -1, 0.88)):
        h, hw = arch_dims(y)
        fk.cushion(p, arch_pt(t, side, hw + 0.62, h + 0.66, y), 0.7, 0.55, 0.2, moss, rng, rng.uniform(0, 3))
    seats = []
    for side in (-1, 1):
        fk.root_bench(p, (side * 1.95, -11.0, 0.0), (side * 1.95, -13.1, 0.0), bark, moss, rng, bow=side * 0.1)
        seats += [Vector((side * 1.97, -11.5, 0.5)), Vector((side * 1.97, -12.55, 0.5))]
    h, _ = arch_dims(-11.6)
    lantern = fk.pod(p, Vector((0.0, -11.6, h + 0.6)), 0.85, 0.32, glow, bark, rng, 1.5)
    return {"seats": seats, "lantern": lantern}


# ---------------------------------------------------------------------------
# 板根、气根
# ---------------------------------------------------------------------------

def buttresses(p, s, rng: random.Random) -> dict:
    """主肋根下部外撑成板根越过岛缘入水（带侧枝与拱形气根）；细肋根只伸出短根足；门两侧根足向外偏开门廊。"""
    bark, moss, membrane, glow = s
    paths = {}
    for k in range(N_RIBS):
        a = rib_angle(k, 0.0)
        wob = rng.uniform(0, 6)
        if k in (0, N_RIBS - 1):
            drift = 0.28 if k == 0 else -0.28
            ctrl = [(radius(a, 1.2, -0.7), 1.2), (10.6, 0.6), (11.5, 0.05), (12.1, -0.4)]
            pts = [fk.polar(a + drift * i / 3, r, z) for i, (r, z) in enumerate(ctrl)]
            fk.flare(p, pts, 0.75, 0.16, bark, rng, 0.5, 4, 8)
            continue
        if not is_main(k):
            ctrl = [(radius(a, 1.6, -0.7), 1.6), (11.0, 0.8), (12.0, 0.15), (12.9, -0.4)]
            pts = [fk.polar(a + 0.06 * math.sin(wob + i), r, z) for i, (r, z) in enumerate(ctrl)]
            fk.flare(p, pts, 0.62, 0.14, bark, rng, 0.55, 4, 8)
            continue
        ctrl = [(radius(a, 3.6, -1.0), 3.6), (11.3, 2.6), (12.5, 1.3), (13.7, 0.4), (15.0, -0.4), (16.6, -1.15), (18.0, -1.7),
                (19.1, -1.95)]
        pts = [fk.polar(a + 0.07 * math.sin(wob + i * 0.8) * (i / 7), r, z) for i, (r, z) in enumerate(ctrl)]
        path = fk.flare(p, pts, 1.0, 0.2, bark, rng, 0.6, 4, 12, 0.06)
        paths[k] = path
        side = 1 if k % 4 == 0 else -1
        b0 = path[int(len(path) * 0.36)]
        fk.flare(p, [b0 + UP * 0.3, fk.polar(a + side * 0.12, 14.0, 0.4), fk.polar(a + side * 0.2, 15.8, -0.7),
                     fk.polar(a + side * 0.24, 17.3, -1.95)], 0.5, 0.13, bark, rng, 0.55, 4, 7)
        da = -side * rng.uniform(0.08, 0.12)
        top = path[int(len(path) * 0.2)]
        stilt = [top - UP * 0.2, fk.polar(a + da * 0.5, 13.1, 3.5), fk.polar(a + da, 14.7, 2.8), fk.polar(a + da * 1.2, 15.8, 1.0),
                 fk.polar(a + da * 1.3, 16.4, -0.8), fk.polar(a + da * 1.35, 16.6, -1.95)]
        ft.root(p, stilt, 0.4, 0.2, bark, 3, 7, rng, 0.08)
    return paths


# ---------------------------------------------------------------------------
# 记账根管与根节桩
# ---------------------------------------------------------------------------

def conduits(p, s, rng: random.Random) -> list[dict]:
    """三股编扎的根管自厅壁下出、沿地面 S 形通向岛缘根节桩，再顺岸坡没入水中；桩前一串发光账珠，沿途绑根箍。"""
    bark, moss, membrane, glow = s
    out = []
    for idx, c in enumerate(CONDUITS):
        prof = [(8.75, 1.5), (9.5, 0.5), (10.4, 0.16), (11.4, 0.14), (12.6, 0.16), (13.5, 0.1), (14.4, -0.25), (15.4, -0.95),
                (16.4, -1.75)]
        ctrl = [fk.polar(c + 0.05 * math.sin(r * 0.9 + idx), r, z) for r, z in prof]
        ft.braid(p, ctrl, bark, 3, 0.085, 0.1, 6.0, 3, 5, phase=idx)
        center = ft.curve(ctrl, 3)
        for r_c in (10.0, 13.9):
            i = min(range(len(center)), key=lambda j: abs(center[j].xy.length - r_c))
            fk.collar(p, center[i], center[min(i + 1, len(center) - 1)] - center[max(i - 1, 0)], 0.25, 0.05, bark)
        for r_b in (11.05, 11.4, 11.75, 12.1):
            q = fk.polar(c + 0.05 * math.sin(r_b * 0.9 + idx), r_b, 0.36)
            fk.bulb(p, q, 0.1, glow, 6)
        post = fk.polar(c + 0.05 * math.sin(12.6 * 0.9 + idx), 12.6, 0.0)
        for j in range(3):
            a = 2 * math.pi * j / 3 + idx
            d = Vector((math.cos(a), math.sin(a), 0.0))
            ft.root(p, [post + d * 0.55 + UP * -0.2, post + d * 0.3 + UP * 0.35, post + d * 0.14 + UP * 0.9 + Vector((-d.y, d.x, 0)) * 0.1,
                        post + UP * 1.35 + Vector((-d.y, d.x, 0)) * 0.12], 0.13, 0.07, bark, 3, 6)
        node = post + UP * 1.68
        fk.bulb(p, node, 0.3, glow, 10, 1.1)
        fk.cradle(p, node, 0.3, bark, rng, 3, 0.5, 0.06)
        tangent = Vector((-math.sin(c), math.cos(c), 0.0))
        out.append({"node": node, "work": fk.polar(c, 12.0, 0.0) + tangent * 0.95})
    return out


# ---------------------------------------------------------------------------
# 厅内
# ---------------------------------------------------------------------------

def interior(p, s, rng: random.Random) -> Vector:
    """厅内：苔地、根丘上的托根指与大发光根节（根网的“心”）、放射到厅壁的地根、议席环（门口留缺）。"""
    bark, moss, membrane, glow = s
    ft.lathe(p, [(0.0, -0.1), (9.7, -0.1), (9.7, 0.06), (0.0, 0.08)], moss, 32)
    ft.lathe(p, [(2.7, -0.2), (2.45, 0.3), (1.75, 0.75), (1.0, 1.05), (0.5, 1.18), (0.0, 1.22)], bark, 24,
             warp=lambda a, i, r, z: (r * (1 + 0.12 * math.sin(6 * a)), z))
    heart = Vector((0.0, 0.0, 2.15))
    fk.bulb(p, heart, 0.8, glow, 14, 1.15)
    for j in range(6):
        a = 2 * math.pi * j / 6 + 0.3
        ft.root(p, [fk.polar(a, 2.0, 0.6), fk.polar(a + 0.1, 1.5, 1.6), fk.polar(a + 0.2, 1.05, 2.5), fk.polar(a + 0.35, 0.55, 3.15)],
                0.24, 0.07, bark, 3, 6, rng, 0.05)
    for j in range(8):
        a = 2 * math.pi * j / 8 + 0.2
        ft.root(p, [fk.polar(a, 2.2, 0.35), fk.polar(a + 0.08, 4.8, 0.12), fk.polar(a - 0.05, 7.6, 0.12), fk.polar(a, 9.9, 0.6)],
                0.26, 0.2, bark, 3, 6, rng, 0.06)
    gap = 0.42
    n = 56
    path = [fk.polar(DOOR + gap + (2 * math.pi - 2 * gap) * i / n, 5.4, 0.28) for i in range(n + 1)]
    fk.psweep(p, path, (0.22, 0.32), bark, 8)
    return heart


# ---------------------------------------------------------------------------
# 层孔菌阶、北侧苔、菌簇
# ---------------------------------------------------------------------------

def dressing(p, s, rng: random.Random, paths: dict) -> dict:
    bark, moss, membrane, glow = s
    stair_k = 4
    path = paths[stair_k]
    a = rib_angle(stair_k, 0.0)
    face = a - math.pi / 2
    side = Vector((math.cos(face), math.sin(face), 0.0))
    stair_top = None
    for i, t in enumerate((0.6, 0.5, 0.41, 0.33, 0.25, 0.17, 0.09)):
        q = path[int(t * (len(path) - 1))]
        fk.shelf(p, q + side * 0.42 + UP * (0.3 + 0.06 * i), face, 0.9 + 0.06 * i, membrane, 0.26)
    for i, z in enumerate((5.0, 6.1, 7.2, 8.6, 9.8)):
        q = surf(rib_angle(stair_k, z) - 0.06 - 0.02 * i, z, 0.4)
        fk.shelf(p, q, rib_angle(stair_k, z) - 0.35, 1.25 - 0.08 * i, membrane, 0.24)
        stair_top = q
    for k in (6, 8, 10):
        path = paths[k]
        for t in (0.12, 0.3, 0.48):
            q = path[int(t * (len(path) - 1))]
            fk.cushion(p, q + UP * (0.95 - t * 0.9), 0.7, 0.5, 0.22, moss, rng, rib_angle(k, 0.0))
    for j in range(10):
        a = math.radians(25 + 13 * j) + rng.uniform(-0.05, 0.05)
        fk.beard(p, surf(a, 8.0, 0.6), rng.uniform(1.5, 3.0), moss, rng, rng.uniform(0.2, 0.34))
    # 北侧苔堤：沿厅脚堆起的厚苔，外缘没入地面。
    a0, a1 = math.radians(22), math.radians(158)
    cols = 26
    rows = []
    for r, z in ((12.9, -0.25), (11.7, 0.3), (10.6, 0.68), (9.75, 1.15)):
        row = []
        for c in range(cols):
            u = c / (cols - 1)
            end = min(1.0, min(u, 1 - u) / 0.12)
            lump = 0.12 * math.sin(c * 1.3 + r) * end
            row.append(fk.polar(a0 + (a1 - a0) * u, r + 0.2 * math.sin(c * 0.7), (z + lump) * end - 0.3 * (1 - end)))
        rows.append(row)
    ft.panel(p, rows, 0.16, moss)
    for base, count in ((fk.polar(-2.3, 10.9, 0.0), 4), (fk.polar(-0.95, 10.6, 0.0), 3), (fk.polar(2.55, 11.4, 0.0), 3)):
        for _ in range(count):
            q = base + Vector((rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), 0.0))
            fk.mushroom(p, q, rng.uniform(0.25, 0.55), rng.uniform(0.14, 0.28), membrane, (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)))
    return {"stair_top": stair_top}
