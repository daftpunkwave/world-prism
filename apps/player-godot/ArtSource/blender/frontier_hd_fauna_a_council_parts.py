"""巡裔议事场构件：刻纹立石、三氏族标记杆、羽状断风条、长老毛皮石座。

核心职责：立石为自建闭合网格（超椭圆截面逐层收分、顶部斜圆、表面低频起伏），内侧面加密采样后按路线刻纹
          （蜿蜒主线、分岔、营地圆圈、计日刻痕）把顶点向内压出浅槽；氏族标记——灰角（角颅骨立杆）、长尾（编辫长绳）、
          断风（扇形羽状硬皮条，部分折断下垂）；长老石座为圆钝平石 + 垂边毛皮。
交互契约：所有函数写入同一 frontier_kit.Piece；standing_stone 的 base 为底面中心、yaw 使局部 −Y（刻纹面）朝向圆心；
          槽名由调用方传入（stone / hide / bone）。
约束与禁忌：刻纹不是文字，只是路线示意的抽象线；随机数由调用方传入；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_fauna_a_props as pr
import frontier_hd_fauna_a_rock as rk
import frontier_kit as ft
from frontier_kit import UP

FACE_HALF = 0.62  # 刻纹面在截面上占的半角（弧度），以 −Y 为中心


def _seg_dist(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(px - ax - dx * t, py - ay - dy * t)


def route_marks(rng: random.Random, w: float, h: float):
    """在刻纹面（米制 x∈[−w/2, w/2]、z∈[0, h]）上生成路线刻纹的折线集：蜿蜒主线、两条分岔、营地圈、计日短刻。"""
    lines = []
    ph = rng.uniform(0, 6.28)
    z0, z1 = 0.55, h - 0.55
    main = [(0.28 * w * math.sin(ph + 6.5 * (z - z0) / (z1 - z0)), z) for z in (z0 + (z1 - z0) * i / 10 for i in range(11))]
    lines.append(main)
    for k in range(2):
        i = rng.randrange(2, 9)
        x, z = main[i]
        side = rng.choice((-1, 1))
        lines.append([(x, z), (x + side * 0.2 * w, z + 0.18), (x + side * 0.36 * w, z + 0.12 + rng.uniform(0.1, 0.3))])
    for k in range(rng.randint(2, 3)):
        x, z = main[rng.randrange(1, 10)]
        r = rng.uniform(0.07, 0.1)
        lines.append([(x + r * math.cos(t), z + r * math.sin(t)) for t in (2 * math.pi * i / 8 for i in range(9))])
    for k in range(rng.randint(3, 5)):
        z = z0 + 0.1 + k * 0.13
        x = -0.36 * w
        lines.append([(x, z), (x + 0.09, z)])
    return lines


def standing_stone(p, slot: str, rng: random.Random, base, yaw: float, w: float, t: float, h: float, lean=(0.0, 0.0),
                   carve: bool = False, depth: float = 0.035, groove: float = 0.055):
    """立石：超椭圆截面（宽 w、厚 t）逐层收分、顶部斜圆；carve=True 时刻纹面加密并压出路线浅槽。返回局部→世界矩阵。"""
    m = (Matrix.Translation(Vector(base)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(lean[0], 4, "X")
         @ Matrix.Rotation(lean[1], 4, "Y"))
    n_exp = rng.uniform(2.2, 3.6)
    A, B = w / 2, t / 2
    ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    slant = rng.uniform(0.12, 0.4) * w * rng.choice((-1, 1))
    lines = route_marks(rng, w * 0.82, h) if carve else []
    face = [-math.pi / 2 + FACE_HALF * (2 * i / 13 - 1) for i in range(14)] if carve else []
    rest = [2 * math.pi * i / 12 - math.pi / 2 for i in range(12)]
    angles = sorted(set(round(a, 5) for a in face + [a for a in rest if not face or abs(a + math.pi / 2) > FACE_HALF + 0.05]))
    count = 20 if carve else 7
    levels = [-0.4] + [h * 0.9 * i / count for i in range(count + 1)] + [h * 0.96]
    taper = rng.uniform(0.62, 0.95)
    prof = [(0.0, 1.04), (0.25, 1.06), (0.55, 0.96), (0.9, taper), (0.96, taper * 0.82)]
    drift = [Vector((rng.uniform(-0.035, 0.035) * w, rng.uniform(-0.02, 0.02), 0.0)) for _ in levels]
    for i in range(1, len(drift)):
        drift[i] = drift[i - 1] * 0.7 + drift[i]
    vjit = {}

    def scale(z):
        f = max(0.0, z) / h
        for (f0, s0), (f1, s1) in zip(prof, prof[1:]):
            if f <= f1:
                return s0 + (s1 - s0) * (f - f0) / (f1 - f0)
        return prof[-1][1]

    def radius(a):
        return (abs(math.cos(a) / A) ** n_exp + abs(math.sin(a) / B) ** n_exp) ** (-1 / n_exp)

    rings = []
    for li, z in enumerate(levels):
        ring = []
        for a in angles:
            on_face = lines and abs(a + math.pi / 2) <= FACE_HALF + 1e-4
            if (li, a) not in vjit:
                vjit[(li, a)] = 0.0 if on_face else rng.uniform(-0.035, 0.035)
            rr = radius(a) * scale(z) * (1 + 0.07 * math.sin(3 * a + ph1) + 0.04 * math.sin(5 * a + 2 * z + ph2) + vjit[(li, a)])
            x, y = rr * math.cos(a), rr * math.sin(a)
            zz = z + slant * (x / A) * max(0.0, z / h) ** 4
            if on_face and 0.2 < z < h * 0.92:
                dist = min(_seg_dist(x, z, s0, s1) for ln in lines for s0, s1 in zip(ln, ln[1:]))
                if dist < groove:
                    k = 1 - (dist / groove) ** 2
                    y += depth * k
            ring.append(p.bm.verts.new(m @ (Vector((x, y, zz)) + drift[li])))
        rings.append(ring)
    n = len(angles)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            ft._face(p, (r0[i], r0[j], r1[j], r1[i]), slot, False)
    top = p.bm.verts.new(m @ (Vector((0.0, 0.0, h * 0.985 + slant * 0.25)) + drift[-1]))
    for i in range(n):
        ft._face(p, (rings[-1][i], rings[-1][(i + 1) % n], top), slot, False)
    ft._face(p, list(reversed(rings[0])), slot, False)
    return m


def elder_seat(p, stone: str, hide: str, rng: random.Random, center, facing: float):
    """长老石座：圆钝平石 + 披在上面四边下垂的毛皮。返回坐面高度。"""
    x, y = center
    rk.rock_block(p, (x, y, 0.18), (1.15, 0.85, 0.5), stone, rng, yaw=facing + math.pi / 2, rounding=(0.4, 0.7), top_round=1.0)
    ca, sa = math.cos(facing + math.pi / 2), math.sin(facing + math.pi / 2)
    grid = []
    for r in range(6):
        row = []
        for k in range(6):
            u, v = k / 5 - 0.5, r / 5 - 0.5
            edge = max(abs(u), abs(v)) * 2
            lx, ly = u * 1.45, v * 1.15
            z = 0.47 - 0.32 * max(0.0, edge - 0.62) / 0.38 + rng.uniform(-0.01, 0.015)
            row.append(Vector((x + lx * ca - ly * sa, y + lx * sa + ly * ca, z)))
        grid.append(row)
    ft.panel(p, grid, 0.035, hide)
    return 0.49


def grey_horn(p, bone: str, hide: str, rng: random.Random, base, facing, height: float = 2.6):
    """灰角氏族标记：立杆顶上一具灰角颅骨，杆身缠皮带、挂一串骨铃。"""
    base = Vector(base)
    top = base + Vector((0.0, 0.0, height))
    pr.pole(p, base - UP * 0.3, top, 0.07, 0.05, bone, rng, 0.015)
    ft.lashing(p, top - UP * 0.25, (0, 0, 1), 0.06, hide, 3, 0.035)
    pr.horn_skull(p, top + UP * 0.05, facing, bone, rng, 1.6)
    for k in range(3):
        pr.bell(p, top - UP * (0.35 + 0.05 * k) + Vector((0.05 * k - 0.05, 0.06, 0)), bone, hide, 0.07, 0.15 + 0.1 * k)


def long_tail(p, bone: str, hide: str, rng: random.Random, base, facing, height: float = 2.75):
    """长尾氏族标记：立杆 + 横担，垂下三条编辫长绳（末端散穗），近地处打结。"""
    base = Vector(base)
    f = Vector(facing).normalized()
    s = Vector((-f.y, f.x, 0.0))
    top = base + Vector((0.0, 0.0, height))
    pr.pole(p, base - UP * 0.3, top, 0.07, 0.05, bone, rng, 0.015)
    pr.pole(p, top - UP * 0.25 - s * 0.55, top - UP * 0.25 + s * 0.55, 0.04, 0.035, bone, rng, 0.01)
    ft.lashing(p, top - UP * 0.25, (0, 0, 1), 0.06, hide, 2, 0.035)
    for k, off in enumerate((-0.45, 0.0, 0.45)):
        q = top - UP * 0.28 + s * off
        ln = rng.uniform(1.6, 2.1)
        ft.braid(p, [q, q - UP * ln * 0.5 + Vector((0.08, 0.04, 0.0)), q - UP * ln + Vector((0.18, 0.08, 0.0))], hide, 3,
                 lambda u: 0.022 * (1 - 0.35 * u), 0.028, 4.0, 3, 4, phase=k)
        tip = q - UP * ln + Vector((0.18, 0.08, 0.0))
        pr.strips(p, tip, 3, hide, rng, (0.18, 0.3), (0.02, 0.035), 0.03)


def broken_wind(p, bone: str, hide: str, rng: random.Random, base, facing, height: float = 2.5):
    """断风氏族标记：立杆顶上扇形展开的羽状硬皮条（骨签撑开），两三根折断下垂。"""
    base = Vector(base)
    f = Vector(facing).normalized()
    s = Vector((-f.y, f.x, 0.0))
    top = base + Vector((0.0, 0.0, height))
    pr.pole(p, base - UP * 0.3, top, 0.07, 0.05, bone, rng, 0.015)
    ft.lashing(p, top, (0, 0, 1), 0.065, hide, 3, 0.035)
    for k in range(9):
        a = math.radians(-70 + 140 * k / 8)
        d = (s * math.sin(a) + UP * math.cos(a)).normalized()
        ln = rng.uniform(0.7, 0.95)
        broken = k in (2, 6) or rng.random() < 0.1
        mid = top + d * ln * 0.55
        end = top + d * ln if not broken else mid + (d * 0.3 - UP * 0.35 + f * 0.1)
        ft.tube(p, top, mid if broken else end, 0.012, bone, 4)
        path = [top + d * 0.12, mid, end]
        widths = [(0.006, 0.02), (0.006, 0.055), (0.005, 0.015)]
        ft.sweep(p, path, widths, hide, profile=[(-1, -1), (1, -1), (1, 1), (-1, 1)], normal_hint=f, soft=True)
