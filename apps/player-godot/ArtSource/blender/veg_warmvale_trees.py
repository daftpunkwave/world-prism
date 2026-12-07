"""暖谷乔木：树蕨与根柱树（榕/红树式支柱根大树）。

核心职责：生成 env.warmvale.tree-fern.a（纤维质微弯树干、伞形拱垂的长羽叶冠、枯叶裙与中心卷芽）、
          env.warmvale.root-tree.a / .b（多股绞合的板根树干分出平展大枝；自树干拱出、扎进泥水的支柱根笼；
          自大枝垂下的柱根与气生根帘、垂苔；树冠由带叶缘的实体叶团组成，宽于树高）。
交互契约：每个函数返回 Veg（驱动 build 为单一网格，名字即资产 id）；轴心在树干底部中心，z=0 为地面，
          支柱根脚最深 -0.15 米；三个材质槽：树皮 / 亮叶 / 暗叶芯（垂苔用亮叶槽），全部走植被着色器。
约束与禁忌：固定种子；叶为单面真实几何；任何部件都要连到树干/枝/根或插进叶团，不得悬空。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector, noise

from frontier_kit import curve
from veg_warmvale_kit import UP, Veg, arch_frond, frond_ups, horizontal, mat


# ----------------------------------------------------------------------------- 树蕨

def tree_fern(name: str, seed: int):
    rng = random.Random(seed)
    trunk, frond, dry = mat("plant-fern-trunk"), mat("plant-fern"), mat("plant-fern-dry")
    v = Veg(name, [trunk, frond, dry])
    top = Vector((0.28, 0.12, 4.35))
    ctrl = [Vector((0, 0, -0.12)), Vector((0.06, 0.02, 1.2)), Vector((0.2, 0.06, 2.6)), Vector((0.27, 0.1, 3.8)), top]
    path = curve(ctrl, 3)
    n = len(path)
    radii = [0.27 - 0.08 * min(1.0, i / (n * 0.35)) + 0.03 * (i / (n - 1)) ** 4 for i in range(n)]

    def fibre(a, i):
        # 纤维质树干：叶痕瘤节按螺旋错开，远看是粗糙的毛茸茸树干而不是光滑柱子。
        return 1.0 + 0.13 * noise.noise(Vector((math.cos(a) * 1.8, math.sin(a) * 1.8, i * 1.3 + 4.0)))

    v.tube(path, radii, trunk, segs=8, start="open", end="open", profile=fibre)
    # 根团：树干脚下一团疙瘩状的气生根垫，七条短粗根爬出、扎进土里。
    v.lathe([(0.48, -0.12), (0.44, 0.06), (0.34, 0.3), (0.26, 0.6)], trunk, segs=10,
            warp=lambda a, i, r, z: (r * (1 + 0.22 * noise.noise(Vector((math.cos(a) * 2.2, math.sin(a) * 2.2, z * 3 + 1.0)))), z))
    for k in range(7):
        yaw = k * 2 * math.pi / 7 + rng.uniform(-0.25, 0.25)
        d = horizontal(yaw)
        v.branch([d * 0.15 + Vector((0, 0, 0.55)), d * 0.36 + Vector((0, 0, 0.2)), d * 0.6 + Vector((0, 0, -0.1))],
                 0.11, 0.035, trunk, samples=2, segs=5, end="point")
    v.lathe([(0.2, top.z - 0.3), (0.27, top.z), (0.22, top.z + 0.14), (0.1, top.z + 0.24), (0.0, top.z + 0.27)], trunk, segs=8,
            matrix=Matrix.Translation((top.x, top.y, 0)))
    crown = top + Vector((0, 0, 0.12))
    count = 18
    phase = rng.uniform(0, 1)
    for i in range(count):
        yaw = 2 * math.pi * (i + phase) / count + rng.uniform(-0.12, 0.12)
        inner = i % 3 == 0
        base = crown + horizontal(yaw) * 0.12
        # 伞形冠：叶自冠顶近水平伸出（内圈略高），外半段逐渐下垂，叶面层层平铺而不是棕榈式上翘。
        length = rng.uniform(2.4, 2.8) if inner else rng.uniform(2.9, 3.3)
        rise = rng.uniform(0.55, 0.75) if inner else rng.uniform(0.25, 0.45)
        droop = rng.uniform(1.2, 1.5) if inner else rng.uniform(1.3, 1.7)
        fpath = arch_frond(base, yaw, rise, length, droop, samples=17)

        def pinna(t: float) -> float:
            if t < 0.08:
                return 0.0
            return 0.55 * (0.45 + 0.55 * min(1.0, (t - 0.08) / 0.3) if t < 0.38 else 1.0 - (t - 0.38) / 0.62 * 0.75) ** 0.7

        v.pinnate(fpath, pinna, frond, up=frond_ups(fpath, yaw, rng.uniform(-0.2, 0.2)), angle=1.2, droop=0.24, start=1,
                  stalk=0.045)
    # 枯叶裙：上一季的老叶褐黄，贴着树干垂下，是树蕨最好认的轮廓之一。
    for i in range(10):
        yaw = 2 * math.pi * i / 10 + rng.uniform(-0.2, 0.2)
        base = top + horizontal(yaw) * 0.2 + Vector((0, 0, -0.06 - 0.12 * (i % 2)))
        fpath = arch_frond(base, yaw, rng.uniform(-1.32, -1.15), rng.uniform(1.6, 2.1), rng.uniform(0.05, 0.2), samples=7)
        v.pinnate(fpath, lambda t: 0.0 if t < 0.1 else 0.3 * (1 - t * 0.5), dry, up=frond_ups(fpath, yaw), angle=0.8,
                  droop=0.55, start=1, stalk=0.04)
    for k in range(3):
        a = k * 2.1 + 0.4
        base = crown + horizontal(a) * 0.07
        heading = horizontal(a + math.pi)
        pts = [base, base + UP * 0.22]
        r = 0.07
        center = base + UP * 0.3 + heading * r
        for j in range(7):
            ang = math.pi + j * 0.8
            rr = r * (1 - j * 0.09)
            pts.append(center + heading * (math.cos(ang) * rr) - UP * (math.sin(ang) * rr))
        v.tube(pts, [0.03] * 3 + [0.03 - 0.003 * j for j in range(6)], frond, segs=5, end="cap")
    return v


# ----------------------------------------------------------------------------- 根柱树

def _sweep_ctrl(v: Veg, ctrl, ctrl_radii, slot: str, samples: int = 2, segs: int = 8, end: str = "cap", start: str = "open"):
    """控制点扫掠：半径在控制点之间线性插值（元素可为 (r竖, r横)）；返回插值后的路径。"""
    path = curve(ctrl, samples)
    radii = []
    for i in range(len(path)):
        f = min(i / samples, len(ctrl_radii) - 1.0001)
        k = int(f)
        t = f - k
        a, b = ctrl_radii[k], ctrl_radii[k + 1]
        if isinstance(a, tuple) or isinstance(b, tuple):
            a2 = a if isinstance(a, tuple) else (a, a)
            b2 = b if isinstance(b, tuple) else (b, b)
            radii.append((a2[0] + (b2[0] - a2[0]) * t, a2[1] + (b2[1] - a2[1]) * t))
        else:
            radii.append(a + (b - a) * t)
    v.tube(path, radii, slot, segs=segs, start=start, end=end)
    return path


def _leaf_clump(v: Veg, rng: random.Random, c: Vector, radius: float, leaf: str, core: str, leaves: int, seed: float) -> None:
    """叶团：压扁的噪声椭球作实心芯（填补空隙），外面层层斜出的大叶片覆盖芯的上半球并打碎轮廓。"""
    k = rng.uniform(0.85, 1.1)
    rz = radius * rng.uniform(0.55, 0.66)
    v.blob(c, (radius * 0.78, radius * 0.78 * k, rz * 0.85), core, seed, subdiv=1, roughness=0.2, flat_bottom=0.55)
    golden = math.pi * (3 - math.sqrt(5))
    spin = rng.uniform(0, 6.28)
    for i in range(leaves):
        z = 1.0 - 1.4 * (i + 0.5) / leaves
        rr = math.sqrt(max(0.0, 1 - z * z))
        a = spin + golden * i + rng.uniform(-0.25, 0.25)
        d = Vector((math.cos(a) * rr, math.sin(a) * rr, z))
        zf = z if z > 0 else z * 0.55
        p = c + Vector((d.x * radius * 0.62, d.y * radius * k * 0.62, zf * rz * 0.78))
        nrm = Vector((d.x / radius, d.y / (radius * k), zf / rz)).normalized()
        out = Vector((d.x, d.y, 0.0))
        out = out.normalized() if out.length > 0.05 else horizontal(rng.uniform(0, 6.28))
        if z > 0.6:
            # 顶面叶片从对侧越过中心平铺，盖住叶团顶部，避免俯视时露出一圈放射状“花心”。
            p = p - out * radius * rng.uniform(0.2, 0.35)
        direction = (out * (1.0 - 0.3 * abs(z)) + nrm * (0.18 if z > 0.6 else 0.42) + UP * 0.12).normalized()
        direction = Matrix.Rotation(rng.uniform(-0.6, 0.6), 3, nrm) @ direction
        length = radius * rng.uniform(0.5, 0.68)
        v.leaf(p, direction, nrm, length, length * 0.56, leaf, droop=0.3, cup=0.16, twist=rng.uniform(-0.35, 0.35))


def _moss_strand(v: Veg, rng: random.Random, top: Vector, length: float, slot: str) -> None:
    sway = horizontal(rng.uniform(0, 6.28)) * length * 0.12
    pts = [top + Vector((0, 0, 0.05)), top + sway * 0.3 - UP * length * 0.35, top + sway * 0.8 - UP * length * 0.7,
           top + sway - UP * length]
    v.blade(pts, [0.16, 0.12, 0.08, 0.0], slot, up=horizontal(rng.uniform(0, 6.28)))


def _hanging_roots(v: Veg, rng: random.Random, top: Vector, length: float, slot: str, count: int) -> None:
    """气生根帘：两三根细根并排自枝下垂，末端悬空（只挂在枝上）。"""
    for k in range(count):
        p = top + Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), 0.05))
        ln = length * rng.uniform(0.7, 1.0)
        drift = horizontal(rng.uniform(0, 6.28)) * 0.08
        v.tube([p, p + drift - UP * ln * 0.5, p + drift * 1.5 - UP * ln], [0.032, 0.026, 0.012], slot, segs=4, end="point")


def root_tree(name: str, seed: int, scale: float, limbs: int, cage: int, pillars: int, curtains: int, top_clumps: int):
    """榕/红树式根柱树：轮廓 = 宽伞冠 + 冠下垂根帘 + 根部拱形支柱根笼。scale=1 时约 12 米高、冠幅约 15 米。"""
    rng = random.Random(seed)
    bark, leaf, core = mat("plant-rootbark"), mat("plant-canopy"), mat("plant-canopy-dark")
    v = Veg(name, [bark, leaf, core])
    S = scale
    phase = rng.uniform(0, 2 * math.pi)

    def polar(angle: float, radius: float, z: float) -> Vector:
        return Vector((math.cos(angle) * radius, math.sin(angle) * radius, z))

    # 树干中心的喇叭形基座，填满各股板根之间的空隙。
    v.lathe([(0.95 * S, -0.14), (0.78 * S, 0.25 * S), (0.5 * S, 1.2 * S), (0.36 * S, 2.6 * S), (0.3 * S, 3.4 * S)], bark, segs=10,
            warp=lambda a, i, r, z: (r * (1 + 0.16 * math.sin(a * limbs + phase)), z))
    limb_paths, clump_specs = [], []
    for k in range(limbs):
        psi = phase + 2 * math.pi * k / limbs + rng.uniform(-0.25, 0.25)
        d = horizontal(psi)
        side = Vector((-d.y, d.x, 0))
        reach = rng.uniform(5.2, 6.3) * S
        limb_z = rng.uniform(7.0, 8.0) * S
        ctrl = [polar(psi - 0.1, 1.75 * S, -0.06), polar(psi - 0.05, 1.05 * S, 0.33 * S), polar(psi + 0.25, 0.42 * S, 1.4 * S),
                polar(psi + 0.55, 0.3 * S, 3.0 * S), polar(psi + 0.6, 0.62 * S, 4.6 * S),
                d * reach * 0.5 + Vector((0, 0, limb_z - 0.8 * S)), d * reach + Vector((0, 0, limb_z))]
        radii = [0.06, (0.42 * S, 0.22 * S), 0.38 * S, 0.34 * S, 0.29 * S, 0.19 * S, 0.1 * S]
        path = _sweep_ctrl(v, ctrl, radii, bark, samples=2, segs=8)
        limb_paths.append(path)
        tail = path[8:]
        end = path[-1]
        clump_specs.append((None, end + Vector((0, 0, 0.45 * S)), rng.uniform(1.6, 1.9) * S))
        flip = 1 if k % 2 else -1
        for frac, offset, rad in ((0.35, d * 0.3 * S + UP * 2.2 * S, 1.65), (0.7, side * 1.9 * S + UP * 1.1 * S, 1.5),
                                  (0.75, -side * 1.9 * S + UP * 1.2 * S, 1.5), (0.45, side * flip * 1.7 * S + UP * 0.5 * S, 1.3)):
            p = tail[int(frac * (len(tail) - 1))]
            clump_specs.append((p, p + offset, rng.uniform(rad * 0.9, rad * 1.08) * S))
    # 中央主干直通冠顶，顶上再顶几团叶，让树冠中央隆起。
    leader_top = Vector((0.25 * S, 0.15 * S, 9.7 * S))
    _sweep_ctrl(v, [Vector((0, 0, 2.0 * S)), Vector((0.15 * S, 0.05 * S, 5.5 * S)), leader_top], [0.34 * S, 0.24 * S, 0.11 * S],
                bark, samples=3, segs=7)
    clump_specs.append((None, leader_top + Vector((0, 0, 0.5 * S)), 1.9 * S))
    for k in range(top_clumps):
        a = phase + 2 * math.pi * (k + 0.5) / max(1, top_clumps)
        start = Vector((0.18 * S, 0.1 * S, 7.6 * S))
        clump_specs.append((start, leader_top + horizontal(a) * 2.2 * S - Vector((0, 0, 0.6 * S)), rng.uniform(1.6, 1.85) * S))
    for index, (start, center, rad) in enumerate(clump_specs):
        if start is not None:
            mid = start.lerp(center, 0.5) + UP * 0.4 * S
            _sweep_ctrl(v, [start, mid, center - Vector((0, 0, 0.25 * rad))], [0.13 * S, 0.09 * S, 0.05 * S], bark, samples=2, segs=6)
        # 冠顶几团的芯用亮叶色（向阳），其余用暗叶色（背阴），冠面有明暗层次。
        sunlit = center.z > 9.0 * S
        _leaf_clump(v, rng, center, rad, leaf, leaf if sunlit else core, 22, rng.uniform(0, 50))
    # 支柱根笼：自树干 1.3–3.4 米处拱出，先略上扬再弯下扎进泥水，围成一圈可以从下面看穿的根笼。
    for k in range(cage):
        a = phase + 2 * math.pi * (k + 0.5) / cage + rng.uniform(-0.2, 0.2)
        z0 = rng.uniform(1.3, 3.4) * S
        far = rng.uniform(3.0, 4.6) * S
        ctrl = [polar(a, 0.3 * S, z0), polar(a, 1.1 * S, z0 + 0.35 * S), polar(a, far * 0.72, z0 * 0.62 + 0.3),
                polar(a + 0.04, far * 0.97, 0.35 * S), polar(a + 0.05, far, -0.12)]
        _sweep_ctrl(v, ctrl, [0.15 * S, 0.12 * S, 0.1 * S, 0.1 * S, 0.075], bark, samples=2, segs=6, end="cap")
    # 柱根：自大枝中段竖直落地，下粗上细，是榕树“独木成林”的标志。
    for k in range(pillars):
        path = limb_paths[k % limbs]
        p = path[rng.randint(9, 11)]
        wob = horizontal(rng.uniform(0, 6.28)) * 0.2 * S
        foot = Vector((p.x, p.y, 0.0)) + wob * 0.6
        ctrl = [p - Vector((0, 0, 0.05)), Vector((p.x, p.y, p.z * 0.6)) + wob, Vector((p.x, p.y, p.z * 0.25)) + wob * 0.3,
                foot + Vector((0, 0, 0.3)), foot + Vector((0, 0, -0.12))]
        _sweep_ctrl(v, ctrl, [0.1 * S, 0.12 * S, 0.15 * S, 0.19 * S, 0.21 * S], bark, samples=2, segs=7, end="cap")
        # 柱根落地处分出三条短根脚，像一棵小树干站在泥里。
        for j in range(3):
            d = horizontal(rng.uniform(0, 6.28) + j * 2.1)
            v.branch([foot + Vector((0, 0, 0.35 * S)), foot + d * 0.35 * S + Vector((0, 0, 0.05)), foot + d * 0.6 * S + Vector((0, 0, -0.1))],
                     0.1 * S, 0.035, bark, samples=1, segs=5, end="point")
    for k in range(curtains):
        path = limb_paths[k % limbs]
        p = path[rng.randint(10, len(path) - 2)]
        _hanging_roots(v, rng, p, rng.uniform(1.8, 3.4) * S, bark, rng.choice((2, 3)))
    # 垂苔：自外圈叶团底面与大枝垂下，冠缘一圈浅绿的“帘子”是远看的辨识点之一。
    rim = sorted(clump_specs, key=lambda spec: -(spec[1].x ** 2 + spec[1].y ** 2))[:max(4, len(clump_specs) // 2)]
    for start, center, rad in rim:
        for j in range(3):
            a = rng.uniform(0, 6.28)
            p = center + Vector((math.cos(a) * rad * 0.45, math.sin(a) * rad * 0.45, -rad * 0.16))
            _moss_strand(v, rng, p, rng.uniform(1.2, 2.4) * S, leaf)
    for k in range(4):
        path = limb_paths[(k + 1) % limbs]
        _moss_strand(v, rng, path[rng.randint(9, len(path) - 1)], rng.uniform(1.0, 2.0) * S, leaf)
    return v
