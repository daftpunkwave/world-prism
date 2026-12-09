"""暖谷地被：蕨丛、苔垫、菌光树桩。

核心职责：生成 env.warmvale.gc-fern.a（低而开展的拱形蕨丛）、gc-fern.b（羽毛球状直立的荚果蕨，中心有深色孢子叶）、
          gc-moss.a（轮廓不规则的苔垫，带珊瑚色孢蒴细梗）、gc-glowcap.a（长满苔的断桩与根节上簇生的发光小菌）。
交互契约：每个函数返回 Veg（由驱动 build 成单一网格，名字即资产 id）；轴心在底面中心，泥下裙边不超过 0.15 米；
          菌盖使用唯一的 bio-glow 标准材质，其余全部为 plant 植被材质（不积雪）。
约束与禁忌：固定种子；叶片与羽片为单面真实几何；发光只放在菌盖上。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector, noise

from veg_warmvale_kit import UP, Veg, arch_frond, frond_ups, horizontal, mat

SKIRT = -0.1


def _frond(v: Veg, base: Vector, yaw: float, rise: float, length: float, droop: float, max_pinna: float, slot: str,
           samples: int = 12, roll: float = 0.0, peak: float = 0.4, stipe: float = 0.14) -> None:
    path = arch_frond(base, yaw, rise, length, droop, samples=samples)

    def pinna(t: float) -> float:
        if t < stipe:
            return 0.0
        k = 0.35 + 0.65 * (t - stipe) / (peak - stipe) if t < peak else 1.0 - (t - peak) / (1.0 - peak) * 0.8
        return max_pinna * k ** 0.8

    v.pinnate(path, pinna, slot, up=frond_ups(path, yaw, roll), angle=1.15, droop=0.22, start=1, stalk=0.026)


def _crozier(v: Veg, base: Vector, yaw: float, height: float, slot: str) -> None:
    """卷曲的幼叶（蕨菜头）：直立短梗顶端向内卷成一圈半。"""
    heading = horizontal(yaw)
    pts = [base, base + UP * height * 0.6]
    r = height * 0.16
    center = base + UP * (height * 0.8) + heading * r
    for k in range(7):
        a = math.pi + k * 0.75
        rr = r * (1 - k * 0.09)
        pts.append(center + heading * (math.cos(a) * rr) + UP * (math.sin(a) * -rr))
    v.tube(pts, [0.016] * 3 + [0.016 - 0.0015 * k for k in range(6)], slot, segs=4, end="cap")


def fern(name: str, seed: int, variant: str):
    """a：开展的拱形蕨丛，叶从低角度伸出、叶尖贴地；b：荚果蕨式漏斗形直立叶丛，中心几枚深色孢子叶。"""
    rng = random.Random(seed)
    fresh, dark = mat("plant-fern"), mat("plant-fern-dark")
    v = Veg(name, [fresh, dark])
    v.lathe([(0.1, SKIRT), (0.11, 0.02), (0.05, 0.08), (0.0, 0.1)], dark, segs=6)
    if variant == "a":
        count = 12
        for i in range(count):
            yaw = 2 * math.pi * i / count + rng.uniform(-0.2, 0.2)
            inner = i % 3 == 0
            length = rng.uniform(0.95, 1.15) if inner else rng.uniform(1.05, 1.35)
            rise = rng.uniform(1.2, 1.35) if inner else rng.uniform(0.85, 1.1)
            droop = rng.uniform(1.2, 1.5) if inner else rng.uniform(1.5, 1.9)
            base = Vector((math.cos(yaw) * 0.05, math.sin(yaw) * 0.05, 0.05))
            _frond(v, base, yaw, rise, length, droop, rng.uniform(0.19, 0.24), dark if (not inner and rng.random() < 0.35) else fresh,
                   roll=rng.uniform(-0.25, 0.25))
        for k in range(2):
            _crozier(v, Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0.06)), rng.uniform(0, 6.28),
                     rng.uniform(0.2, 0.3), fresh)
    else:
        count = 11
        for i in range(count):
            yaw = 2 * math.pi * i / count + rng.uniform(-0.15, 0.15)
            length = rng.uniform(1.2, 1.45)
            base = Vector((math.cos(yaw) * 0.08, math.sin(yaw) * 0.08, 0.05))
            _frond(v, base, yaw, rng.uniform(1.22, 1.36), length, rng.uniform(0.6, 0.95), rng.uniform(0.17, 0.21), fresh,
                   samples=12, roll=rng.uniform(-0.2, 0.2), peak=0.62, stipe=0.18)
        # 中心孢子叶：短而硬挺、深褐绿、羽片紧贴叶轴。
        for k in range(4):
            yaw = rng.uniform(0, 2 * math.pi)
            path = arch_frond(Vector((0, 0, 0.05)), yaw, rng.uniform(1.42, 1.52), rng.uniform(0.55, 0.7), 0.1, samples=6)
            v.pinnate(path, lambda t: 0.07 if t > 0.3 else 0.0, dark, up=frond_ups(path, yaw), angle=0.55,
                      droop=0.0, start=1, stalk=0.03)
    return v


def _mound_height(x: float, y: float, cx: float, cy: float, radius: float, height: float, seed: float) -> float:
    d = math.hypot(x - cx, y - cy) / radius
    if d >= 1.0:
        return 0.0
    bump = 1.0 + 0.25 * noise.noise(Vector((x * 2.2 + seed, y * 2.2, seed)))
    return height * (1.0 - d * d) ** 0.6 * bump


def _cushion(v: Veg, cx: float, cy: float, radius: float, height: float, seed: float, slot: str,
             segs: int, rings) -> list:
    """轮廓不规则的苔垫：极坐标网格，外缘裙边压入地面以下；返回内圈网格顶点坐标（供孢蒴梗落脚）。"""
    outline = []
    for j in range(segs):
        a = 2 * math.pi * j / segs
        k = 1.0 + 0.34 * noise.noise(Vector((math.cos(a) * 1.8 + seed, math.sin(a) * 1.8, seed * 0.5)))
        outline.append((a, radius * k))
    grid = [[v.v((cx, cy, height * (1.0 + 0.1 * noise.noise(Vector((seed, 0, 0))))))] * segs]
    for rho in rings:
        ring = []
        for a, r in outline:
            x, y = cx + math.cos(a) * r * rho, cy + math.sin(a) * r * rho
            # 两个倍频的起伏：大的是一个个苔丘，小的是丘面的颗粒感。
            lump = 1.0 + 0.45 * noise.noise(Vector((x * 2.6, y * 2.6, seed))) + 0.18 * noise.noise(Vector((x * 7.0, y * 7.0, seed + 3)))
            z = height * math.cos(rho * math.pi / 2) ** 0.8 * max(0.35, lump) + 0.01
            ring.append(v.v((x, y, z)))
        grid.append(ring)
    grid.append([v.v((cx + math.cos(a) * r * 1.06, cy + math.sin(a) * r * 1.06, SKIRT * 0.8)) for a, r in outline])
    for i in range(len(grid) - 1):
        for j in range(segs):
            j2 = (j + 1) % segs
            v.face((grid[i][j], grid[i + 1][j], grid[i + 1][j2], grid[i][j2]), slot)
    return [vert.co.copy() for ring in grid[1:-2] for vert in ring] + [grid[0][0].co.copy()]


def moss(name: str, seed: int):
    """苔垫：一团互相挤叠的圆丘（中央大丘约 1.5 米宽、0.25 米高，周围七个小丘半压在它边上），
    整体约 2.6 米宽、轮廓起伏不规则；表面立着十几根珊瑚色孢蒴细梗。"""
    rng = random.Random(seed)
    green, bloom = mat("plant-moss"), mat("plant-moss-bloom")
    v = Veg(name, [green, bloom])
    pads = [(0.0, 0.0, 0.78, 0.25, 12, (0.45, 0.8))]
    for k in range(7):
        a = k * 2 * math.pi / 7 + rng.uniform(-0.3, 0.3)
        r = rng.uniform(0.32, 0.55)
        d = 0.78 + r * rng.uniform(0.05, 0.45)
        pads.append((math.cos(a) * d, math.sin(a) * d * 0.85, r, r * rng.uniform(0.3, 0.45), 9, (0.6,)))
    spots = [_cushion(v, cx, cy, r, h, seed * 0.1 + idx * 7.3, green, segs, rings)
             for idx, (cx, cy, r, h, segs, rings) in enumerate(pads)]
    for k in range(12):
        # 梗脚直接落在苔面网格顶点上（再下沉 2 厘米），保证贴合起伏、绝不悬空。
        pool = spots[0] if k < 6 else spots[1 + k % 7]
        base = rng.choice(pool) - Vector((0, 0, 0.02))
        tall = rng.uniform(0.11, 0.2)
        top = base + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), tall))
        v.tube([base, top], [0.009, 0.007], bloom, segs=3, start="open", end="open")
        v.lathe([(0.008, 0.0), (0.026, 0.022), (0.0, 0.06)], bloom, segs=3, matrix=Matrix.Translation(top))
    return v


def glowcap(name: str, seed: int):
    """菌光树桩：板根外张的矮断桩（顶面参差、凹心），三条拱出地面的根节，桩顶与根脚披苔；
    十余朵小菌簇生在桩顶、桩侧与根脚，菌盖为唯一发光面。"""
    rng = random.Random(seed)
    wood, green, glow = mat("plant-stump"), mat("plant-moss"), mat("glowcap")
    v = Veg(name, [wood, green, glow])
    h = 0.62
    lobes = 5

    def stump_warp(a, i, r, z):
        flare = max(0.0, math.cos(lobes * a)) ** 2 * max(0.0, 1.0 - z / (h * 0.7)) ** 2
        jag = 0.1 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, 3.0))) if i >= 4 else 0.0
        bark_grain = 1.0 + 0.08 * noise.noise(Vector((math.cos(a) * 3.0, math.sin(a) * 3.0, z * 2.0)))
        return r * (1.0 + 0.55 * flare) * bark_grain, z + jag

    v.lathe([(0.42, -0.12), (0.4, 0.0), (0.33, 0.12), (0.29, 0.3), (0.28, h), (0.2, h - 0.04), (0.0, h - 0.1)],
            [wood, wood, wood, wood, wood, green], segs=12, warp=stump_warp)
    roots = []
    for k in range(3):
        yaw = k * 2 * math.pi / 3 + 0.4 + rng.uniform(-0.2, 0.2)
        d = horizontal(yaw)
        pts = [d * 0.3 + Vector((0, 0, 0.18)), d * 0.62 + Vector((0, 0, 0.16)), d * 0.95 + Vector((0, 0, 0.04)),
               d * 1.15 + Vector((0, 0, -0.1))]
        v.branch(pts, 0.13, 0.05, wood, samples=2, segs=6, end="point")
        roots.append((d, yaw))
    v.blob((0.02, 0.0, h - 0.04), (0.27, 0.26, 0.08), green, seed=seed * 0.01, subdiv=1, roughness=0.18, flat_bottom=0.4)
    v.lathe([(0.62, -0.08), (0.56, 0.03), (0.4, 0.09), (0.33, 0.06)], green, segs=12,
            warp=lambda a, i, r, z: (r * (1 + 0.18 * math.sin(a * 3 + 1)), z))
    caps = []
    for k in range(4):
        a = rng.uniform(0, 2 * math.pi)
        caps.append((Vector((math.cos(a) * 0.12, math.sin(a) * 0.12, h - 0.02)), UP, rng.uniform(0.09, 0.15), rng.uniform(0.07, 0.11)))
    for k in range(3):
        a = k * 2 * math.pi / 3 + 1.2
        out = horizontal(a)
        caps.append((out * 0.3 + Vector((0, 0, 0.28 + 0.1 * k)), (out * 0.8 + UP).normalized(), rng.uniform(0.05, 0.09),
                     rng.uniform(0.06, 0.08)))
    for d, yaw in roots:
        for k in range(2):
            side = Vector((-d.y, d.x, 0)) * rng.choice((-1, 1)) * 0.16
            base = d * rng.uniform(0.55, 0.95) + side
            caps.append((Vector((base.x, base.y, 0.02)), (UP + side * 0.8).normalized(), rng.uniform(0.12, 0.22), rng.uniform(0.07, 0.12)))
    for base, axis, stem_h, cap_r in caps:
        top = base + axis * stem_h
        v.tube([base - axis * 0.03, base.lerp(top, 0.5) + Vector((rng.uniform(-0.01, 0.01), 0, 0)), top],
               [0.018, 0.015, 0.013], wood, segs=4, start="open", end="open")
        m = Matrix.Translation(top) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        v.lathe([(0.012, -0.004), (cap_r, 0.0), (cap_r * 0.82, cap_r * 0.42), (0.0, cap_r * 0.7)], glow, segs=7, matrix=m)
    return v
