"""根庭菌棚：三株巨菌在暖谷围出一片避风的棚下空间。

核心职责：菌柄为带纵沟的扫掠体（基部膨大、顶部外撇）并带撕裂的菌托与菌环；菌盖为回转体，边缘内卷且波状起伏，
          盖面散布奶白鳞疣，盖下为放射排列的菌褶片；棚下有编根挡风篱、叉杆晾架与挂晒菌片；地表发光细根自柄基向外蔓延。
交互契约：返回 (对象, extra)。材质槽 wall=菌柄与编根（trim.nature.bark 浅色）、roof=菌盖（trim.fabric.leather 锈褐）、
          trim=菌褶/菌环/鳞疣（trim.fabric.canvas 奶白）、glow=发光细根（role radiator）。
约束与禁忌：菌盖之间留出间隙不互穿；菌光只在细根槽；不做卡通伞菇比例（柄粗、盖厚、边缘内卷）。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_kit as ft
from frontier_finish import finish
from frontier_flora import GLOW, vein
from frontier_kit import UP, Piece

STALK = (0.76, 0.72, 0.64)
CAP = (0.6, 0.42, 0.3)
GILL = (0.84, 0.78, 0.66)


def _stalk_radius(s: float) -> float:
    for (s0, r0), (s1, r1) in zip(((0.0, 1.15), (0.08, 0.85), (0.5, 0.55), (0.85, 0.5)), ((0.08, 0.85), (0.5, 0.55), (0.85, 0.5), (1.0, 0.66))):
        if s <= s1:
            return r0 + (r1 - r0) * (s - s0) / (s1 - s0)
    return 0.66


def giant(p: Piece, base, origin, tilt_dir, tilt: float, radius: float, k: float, gills: int, warts: int,
          stalk: str, cap: str, gill: str, glow: str, rng: random.Random, annulus: bool = False):
    """一株巨菌：菌托、带纵沟菌柄、可选菌环、内卷波边菌盖、菌褶、鳞疣与柄基发光细根。"""
    axis = Vector((-tilt_dir[1], tilt_dir[0], 0.0))
    m = Matrix.Translation(Vector(origin)) @ Matrix.Rotation(tilt, 4, axis)
    up = m.to_3x3() @ UP
    o = Vector(origin)
    b = Vector((base[0], base[1], -0.3))
    sway = Vector((-tilt_dir[1], tilt_dir[0], 0)) * 0.25 * k
    path = ft.curve([b, b + Vector((0, 0, 0.55 * k)), b.lerp(o, 0.45) + sway, o - up * 1.0, o + up * 0.1], 3)
    n = len(path)
    radii = [_stalk_radius(i / (n - 1)) * k for i in range(n)]
    ft.sweep(p, path, radii, stalk, profile=ft.circle(14, wobble=lambda a: 1 + 0.06 * math.cos(7 * a)))
    volva = []
    tops = [(rng.uniform(-0.18, 0.12) * k, rng.uniform(0.95, 1.08)) for _ in range(18)]
    for r, (rr, zz) in enumerate(((1.3, -0.25), (1.25, 0.25 * k), (1.13, 0.7 * k))):
        volva.append([Vector((b.x + math.cos(2 * math.pi * c / 18) * rr * k * (tops[c][1] if r == 2 else 1.0),
                              b.y + math.sin(2 * math.pi * c / 18) * rr * k * (tops[c][1] if r == 2 else 1.0),
                              zz + (tops[c][0] if r == 2 else 0.0))) for c in range(18)])
    ft.panel(p, volva, 0.05, cap, closed_u=True)
    if annulus:
        i = int(0.62 * (n - 1))
        pts, ts, ns, bs = ft.frames(path)
        rows = []
        for r, (grow, drop) in enumerate(((0.0, 0.0), (0.3, 0.15), (0.55, 0.42))):
            row = []
            for c in range(20):
                a = 2 * math.pi * c / 20
                jitter = rng.uniform(-0.06, 0.06) * k if r == 2 else 0.0
                rad = radii[i] * 0.98 + (grow * k + jitter)
                row.append(pts[i] + (ns[i] * math.cos(a) + bs[i] * math.sin(a)) * rad - ts[i] * (drop * k + jitter))
            rows.append(row)
        ft.panel(p, rows, 0.03, gill, closed_u=True)
    rs = radii[-1] * 0.95
    rr = radius
    prof = [(0.0, 0.0), (rs, 0.0), (0.35 * rr, 0.06 * rr), (0.7 * rr, 0.1 * rr), (0.92 * rr, 0.07 * rr), (0.99 * rr, 0.03 * rr),
            (1.03 * rr, 0.1 * rr), (1.0 * rr, 0.2 * rr), (0.94 * rr, 0.28 * rr), (0.86 * rr, 0.35 * rr), (0.75 * rr, 0.42 * rr),
            (0.62 * rr, 0.48 * rr), (0.48 * rr, 0.53 * rr), (0.33 * rr, 0.57 * rr), (0.18 * rr, 0.6 * rr), (0.07 * rr, 0.61 * rr),
            (0.0, 0.61 * rr)]
    phase = rng.uniform(0, 6.28)

    def warp(a, i, r, z):
        if 5 <= i <= 8:
            r *= 1 + 0.035 * math.sin(5 * a + phase) + 0.02 * math.sin(11 * a + 2 * phase)
            z += (0.045 if i <= 7 else 0.02) * rr * math.sin(3 * a + phase)
        return r, z

    ft.lathe(p, prof, [gill] * 5 + [cap] * 11, max(28, int(rr * 12)), matrix=m, warp=warp)

    def under(r):
        for (r0, z0), (r1, z1) in zip(prof[1:5], prof[2:6]):
            if r <= r1:
                return z0 + (z1 - z0) * (r - r0) / (r1 - r0)
        return prof[5][1]

    r0, r1 = rs + 0.12, 0.9 * rr
    for g in range(gills):
        a = 2 * math.pi * (g + rng.uniform(-0.2, 0.2)) / gills
        bottom, top = [], []
        for j in range(6):
            t = j / 5
            r = r0 + (r1 - r0) * t
            depth = 0.13 * rr * math.sin(math.pi * t) ** 0.6 + 0.015
            z = under(r)
            top.append(m @ Vector((r * math.cos(a), r * math.sin(a), z + 0.03)))
            bottom.append(m @ Vector((r * math.cos(a), r * math.sin(a), z - depth)))
        ft.panel(p, [bottom, top], 0.03, gill)
    wart = [(0.0, -0.02), (0.06, -0.01), (0.07, 0.02), (0.04, 0.05), (0.0, 0.06)]
    for _ in range(warts):
        i = rng.randrange(9, 15)
        t = rng.uniform(0, 1)
        (ra, za), (rb, zb) = prof[i], prof[i + 1]
        r, z = ra + (rb - ra) * t, za + (zb - za) * t
        nr, nz = zb - za, -(rb - ra)
        length = math.hypot(nr, nz)
        a = rng.uniform(0, 2 * math.pi)
        normal = m.to_3x3() @ Vector((nr / length * math.cos(a), nr / length * math.sin(a), nz / length))
        where = m @ Vector((r * math.cos(a), r * math.sin(a), z))
        s = rr / 3 * rng.uniform(0.7, 1.4)
        ft.lathe(p, [(wr * s, wz * s) for wr, wz in wart], gill, 6,
                 matrix=Matrix.Translation(where) @ UP.rotation_difference(normal).to_matrix().to_4x4())
    for v in range(7):
        a0 = 2 * math.pi * v / 7 + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(a0), math.sin(a0), 0))
        side = Vector((-d.y, d.x, 0))
        reach = rng.uniform(1.8, 3.4) * k / 0.85
        seed = rng.uniform(0, 6)
        path = [b + d * (1.1 * k + reach * t) + side * 0.25 * math.sin(t * 6 + seed) * t + Vector((0, 0, 0.36 - 0.1 * t))
                for t in (i / 10 for i in range(11))]
        vein(p, path, glow)
        q = path[5]
        vein(p, [q + (d * 0.4 + side * 0.5) * t * 1.4 + Vector((0, 0, -0.04 * t)) for t in (i / 4 for i in range(5))], glow, 0.022, 0.008)


def fungus_canopy():
    """菌棚：三株巨菌（约 9.9 / 7.2 / 4.5 米）错落围出棚下空间；北侧编根挡风篱、棚下叉杆晾架与菌片。"""
    asset = "flora-fungus-canopy"
    stalk = ft.bind(asset, "wall", "trim.nature.bark", STALK, 1.5)
    cap = ft.bind(asset, "roof", "trim.fabric.leather", CAP, 1.2)
    gill = ft.bind(asset, "trim", "trim.fabric.canvas", GILL, 0.8)
    glow = ft.bind(asset, "glow", "trim.nature.bark", GLOW, 0.8, role="radiator")
    p = Piece(f"bld.{asset}.lod0", stalk, cap, gill, glow=glow)
    rng = random.Random(8202)
    giant(p, (-1.25, 0.75), (-1.6, 1.0, 7.4), (-0.7, 0.7), math.radians(6), 4.0, 0.85, 60, 26, stalk, cap, gill, glow, rng, True)
    giant(p, (2.15, 0.25), (2.5, 0.5, 5.4), (1.0, 0.0), math.radians(7), 3.0, 0.65, 46, 16, stalk, cap, gill, glow, rng)
    giant(p, (0.3, -2.35), (0.1, -2.7, 3.3), (0.0, -1.0), math.radians(8), 2.0, 0.45, 32, 10, stalk, cap, gill, glow, rng)
    line = ft.curve([(-3.6, 3.2, 0), (-1.0, 4.0, 0), (1.6, 3.9, 0), (3.8, 2.6, 0)], 6)
    stakes = [line[int(i * (len(line) - 1) / 7)] for i in range(8)]
    for q in stakes:
        ft.tube(p, q + Vector((0, 0, -0.3)), q + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 1.4 + rng.uniform(0, 0.2))),
                0.05, stalk, 6, radius_end=0.04)
    for j in range(5):
        z = 0.22 + 0.26 * j
        pts = []
        for i, q in enumerate(stakes):
            nxt = stakes[min(i + 1, 7)] - stakes[max(i - 1, 0)]
            perp = Vector((-nxt.y, nxt.x, 0)).normalized()
            pts.append(q + perp * 0.07 * (-1) ** (i + j) + Vector((0, 0, z + rng.uniform(-0.03, 0.03))))
        ft.sweep(p, ft.curve(pts, 3), 0.028, stalk, 5)
    rack = [Vector((-0.6, -0.6, 0)), Vector((1.5, -0.2, 0))]
    for q in rack:
        ft.tube(p, q + Vector((0, 0, -0.3)), q + Vector((0, 0, 1.35)), 0.05, stalk, 6)
        for s in (-1, 1):
            ft.tube(p, q + Vector((0, 0, 1.3)), q + Vector((s * 0.13, 0, 1.65)), 0.035, stalk, 6)
    ft.tube(p, rack[0] + Vector((0, 0, 1.55)), rack[1] + Vector((0, 0, 1.55)), 0.04, stalk, 6)
    slice_prof = [(0.0, -0.02), (0.16, -0.015), (0.18, 0.0), (0.15, 0.02), (0.0, 0.02)]
    for i in range(5):
        q = rack[0].lerp(rack[1], 0.15 + 0.7 * i / 4) + Vector((0, 0, 1.55))
        drop = rng.uniform(0.18, 0.3)
        ft.sweep(p, [q, q - Vector((0, 0, drop))], 0.008, gill, 4)
        s = rng.uniform(0.8, 1.2)
        ft.lathe(p, [(r * s, z * s) for r, z in slice_prof], cap, 10,
                 matrix=Matrix.Translation(q - Vector((0, 0, drop + 0.17 * s))) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    p.socket("socket.light", (0.4, 0.2, 2.6))
    obj, sockets = finish(p, ground_z=-0.3, rust_height=1.2)
    return obj, {"sockets": sockets, "collision": "mesh", "notes": "sheltered area under the caps is open; windbreak on the -Z (north) side"}
