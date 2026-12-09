"""暖谷水缘植被：香蒲/芦苇丛、睡莲浮叶簇、浅水根膝。

核心职责：生成 env.warmvale.gc-reeds.a/.b（潟湖岸边的香蒲与芦苇丛，带褐色蒲棒与芦花）、gc-lily.a（贴水面的圆叶簇，
          含一片翻边王莲叶与几枚淡粉闭合花苞）、gc-root-knee.a（从泥水里冒出的瘤状根膝与铅笔状呼吸根，水线一圈藻绿）。
交互契约：每个函数返回单一网格对象（名字即资产 id）；芦苇与根膝的轴心在泥面中心，睡莲的轴心在水面；
          水下/泥下裙边不超过 0.15 米；材质名取自 veg_warmvale_kit.PALETTE。
约束与禁忌：固定种子；叶片为单面真实几何（无 alpha）；三角面预算由驱动检查，这里只按设计控制数量。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector, noise

from veg_warmvale_kit import UP, Veg, arch_frond, horizontal, mat

SKIRT = -0.12


def _blade_widths(n: int, w0: float, w_mid: float) -> list[float]:
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(0.0 if i == n - 1 else w0 + (w_mid - w0) * min(1.0, t * 1.6) * (1.0 - 0.45 * t))
    return out


def _cattail(v: Veg, rng: random.Random, base: Vector, height: float, lean: Vector, green: str, head: str) -> None:
    """香蒲：直立绿茎 + 顶部褐色蒲棒 + 细尖；蒲棒按游戏尺度略加粗以便远看。"""
    top = base + Vector((lean.x * height, lean.y * height, height))
    axis = (top - base).normalized()
    head_len = rng.uniform(0.24, 0.32)
    head_base = top - axis * (head_len + 0.16)
    v.tube([base, base.lerp(head_base, 0.5) + Vector((lean.y, -lean.x, 0)) * 0.03, head_base], [0.014, 0.012, 0.011],
           green, segs=4, start="open", end="open")
    m = Matrix.Translation(head_base) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
    r = rng.uniform(0.032, 0.04)
    v.lathe([(0.011, -0.01), (r * 0.8, 0.02), (r, head_len * 0.3), (r * 0.95, head_len * 0.75), (r * 0.6, head_len),
             (0.0, head_len + 0.02)], head, segs=6, matrix=m)
    v.tube([head_base + axis * (head_len + 0.01), top], [0.006, 0.003], green, segs=3, start="open", end="point")


def reeds(name: str, seed: int, variant: str):
    """a：密实的香蒲丛（1.2–1.9 米，五根蒲棒）；b：稀疏高挑的芦苇（1.6–2.3 米，顶生芦花，三根蒲棒）。"""
    rng = random.Random(seed)
    green, straw, head = mat("plant-reed"), mat("plant-reed-straw"), mat("plant-reed-head")
    v = Veg(name, [green, straw, head])
    dense = variant == "a"
    clump_r = 0.42 if dense else 0.95
    # 基部叶：自丛心向外扇开，叶尖越长越外弯；两成是干黄老叶。
    for i in range(54 if dense else 26):
        rho = clump_r * math.sqrt(rng.random())
        a = rng.uniform(0, 2 * math.pi)
        base = Vector((math.cos(a) * rho, math.sin(a) * rho * (0.8 if dense else 0.7), SKIRT))
        yaw = a + rng.uniform(-0.7, 0.7)
        length = rng.uniform(1.05, 1.85) if dense else rng.uniform(0.7, 1.3)
        rise = rng.uniform(1.32, 1.52)
        bend = rng.uniform(0.35, 1.3) * (length / 1.5)
        path = arch_frond(base, yaw, rise, length, bend, samples=4)
        slot = straw if rng.random() < 0.2 else green
        v.blade(path, _blade_widths(5, 0.07, 0.055), slot, up=horizontal(yaw))
    if not dense:
        # 芦苇秆：节间三段、互生四片斜出的叶、顶端一束偏向下风的芦花。
        for i in range(13):
            rho = clump_r * math.sqrt(rng.random()) * 0.9
            a = rng.uniform(0, 2 * math.pi)
            base = Vector((math.cos(a) * rho, math.sin(a) * rho * 0.7, SKIRT))
            h = rng.uniform(1.7, 2.3)
            lean = Vector((rng.uniform(-0.05, 0.08), rng.uniform(-0.05, 0.05), 0))
            pts = [base + Vector((lean.x * h * t * t, lean.y * h * t * t, h * t)) for t in (0.0, 0.35, 0.7, 1.0)]
            v.tube(pts, [0.016, 0.014, 0.011, 0.008], straw if rng.random() < 0.5 else green, segs=4, end="point")
            for k in range(4):
                t = 0.3 + k * 0.15
                p = base + Vector((lean.x * h * t * t, lean.y * h * t * t, h * t))
                ly = rng.uniform(0, 2 * math.pi)
                leaf_path = arch_frond(p, ly, rng.uniform(0.5, 0.9), rng.uniform(0.35, 0.5), rng.uniform(0.6, 1.2), samples=3)
                v.blade(leaf_path, [0.045, 0.04, 0.03, 0.0], green, up=horizontal(ly + math.pi / 2))
            plume_base = pts[-1] - Vector((0, 0, 0.05))
            for k in range(5):
                py = rng.uniform(-0.6, 0.6)
                plume = arch_frond(plume_base, py, rng.uniform(0.7, 1.2), rng.uniform(0.26, 0.36), rng.uniform(0.9, 1.6), samples=2)
                v.blade(plume, [0.03, 0.075, 0.0], straw, up=horizontal(py + math.pi / 2))
    count = 5 if dense else 3
    for i in range(count):
        a = 2 * math.pi * i / count + rng.uniform(-0.4, 0.4)
        rho = clump_r * rng.uniform(0.15, 0.55)
        base = Vector((math.cos(a) * rho, math.sin(a) * rho * 0.8, SKIRT))
        lean = Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(0.02, 0.08)
        _cattail(v, rng, base, rng.uniform(1.55, 2.0) if dense else rng.uniform(1.8, 2.25), lean, green, head)
    return v


def _pad(v: Veg, center: Vector, radius: float, notch_yaw: float, slot: str, rng: random.Random, segs: int = 11) -> None:
    """浮叶：带 V 形缺口的圆盘，扇形三角；叶缘有轻微起伏，中心略高于叶缘。"""
    notch = 0.32
    hub = v.v(center + Vector((0, 0, 0.012)))
    rim = []
    for j in range(segs + 1):
        a = notch_yaw + notch / 2 + (2 * math.pi - notch) * j / segs
        wav = 0.006 * math.sin(a * 3 + rng.uniform(0, 6))
        rim.append(v.v(center + Vector((math.cos(a) * radius, math.sin(a) * radius, wav))))
    for j in range(segs):
        v.face((hub, rim[j], rim[j + 1]), slot)


def _victoria(v: Veg, center: Vector, radius: float, slot: str, segs: int = 16) -> None:
    """王莲式巨叶：平展圆盘 + 一圈外翻的立边，远看是水面上清晰的圆环。"""
    hub = v.v(center + Vector((0, 0, 0.01)))
    inner = [v.v(center + Vector((math.cos(a) * radius, math.sin(a) * radius, 0.012)))
             for a in (2 * math.pi * j / segs for j in range(segs))]
    outer = [v.v(center + Vector((math.cos(a) * radius * 1.06, math.sin(a) * radius * 1.06, 0.09 + 0.012 * math.sin(a * 2))))
             for a in (2 * math.pi * j / segs for j in range(segs))]
    for j in range(segs):
        j2 = (j + 1) % segs
        v.face((hub, inner[j], inner[j2]), slot)
        v.face((inner[j], outer[j], outer[j2], inner[j2]), slot)


def _bud(v: Veg, rng: random.Random, base: Vector, height: float, size: float, opening: float, pad: str, bud: str) -> None:
    """闭合花苞：出水短梗 + 尖桃形花苞 + 四片绿萼；opening>0 时花瓣尖略分开。"""
    top = base + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), height))
    v.tube([base + Vector((0, 0, -0.14)), base, top], [0.012, 0.012, 0.012], pad, segs=4, end="open")
    m = Matrix.Translation(top)
    s = size
    v.lathe([(0.0, -0.005), (s * 0.55, s * 0.18), (s * 0.62, s * 0.5), (s * 0.45, s * 0.95), (s * 0.18, s * 1.35),
             (0.0, s * 1.6)], bud, segs=6, matrix=m)
    for k in range(4):
        yaw = k * math.pi / 2 + rng.uniform(-0.2, 0.2)
        d = (horizontal(yaw) * 0.55 + UP).normalized()
        v.leaf(top + Vector((0, 0, 0.01)), d, -horizontal(yaw), s * 1.1, s * 0.6, pad, droop=-0.1, cup=0.1)
    for k in range(5 if opening > 0 else 0):
        yaw = k * 2 * math.pi / 5 + 0.3
        d = (horizontal(yaw) * opening + UP).normalized()
        v.leaf(top + Vector((0, 0, s * 0.3)), d, -horizontal(yaw), s * 1.45, s * 0.75, bud, droop=-0.08, cup=0.15)


def lily(name: str, seed: int):
    """睡莲簇：一片翻边巨叶 + 十余片大小不一的缺口圆叶互相半叠 + 两枚闭合花苞（一枚微启）。"""
    rng = random.Random(seed)
    pad, bud = mat("plant-lily"), mat("plant-lily-bud")
    v = Veg(name, [pad, bud])
    _victoria(v, Vector((-0.35, 0.2, 0.0)), 0.58, pad)
    placed = [(Vector((-0.35, 0.2, 0)), 0.64)]
    attempts = 0
    while len(placed) < 22 and attempts < 1200:
        attempts += 1
        r = rng.uniform(0.13, 0.32)
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(0.25, 1.5)
        c = Vector((0.35 + math.cos(a) * d * 0.9, math.sin(a) * d * 0.7, 0))
        # 允许相邻浮叶轻微相叠（约 20%），但不让小叶压在大叶上。
        if any((c - p).length < (r + pr) * 0.8 for p, pr in placed):
            continue
        c.z = (0.004 * len(placed)) % 0.02
        _pad(v, c, r, rng.uniform(0, 2 * math.pi), pad, rng)
        placed.append((c, r))
    # 花苞只从浮叶之间的水面空隙里伸出。
    buds = 0
    for _ in range(400):
        if buds == 2:
            break
        pos = Vector((rng.uniform(-0.2, 1.2), rng.uniform(-0.7, 0.7), 0))
        if any((pos - p).length < pr + 0.05 for p, pr in placed):
            continue
        _bud(v, rng, pos, rng.uniform(0.14, 0.22), 0.1, 0.35 * buds, pad, bud)
        placed.append((pos, 0.12))
        buds += 1
    v.recenter_xy()
    return v


def root_knee(name: str, seed: int):
    """浅水根膝：四条半埋的匍匐根自中心放射、拱出泥面，其上立起瘤状根膝与细长呼吸根；水线以下一圈藻绿。"""
    rng = random.Random(seed)
    bark, algae = mat("plant-rootbark"), mat("plant-algae")
    v = Veg(name, [bark, algae])
    spots = []
    for k in range(4):
        yaw = k * math.pi / 2 + rng.uniform(-0.4, 0.4)
        length = rng.uniform(1.0, 1.35)
        pts, radii = [], []
        for i in range(7):
            t = i / 6
            side = Vector((-math.sin(yaw), math.cos(yaw), 0)) * 0.18 * math.sin(t * 5 + k)
            # 截面竖扁横宽（贴泥匍匐）：拱起处露出泥面，低处整段没入泥里，最深不超过裙边。
            rv, rh = 0.075 - 0.04 * t, 0.12 - 0.07 * t
            z = max(-0.145 + rv, 0.06 * math.sin(t * math.pi * 2.2 + k) - 0.02 - 0.05 * t)
            pts.append(Vector((math.cos(yaw) * length * t, math.sin(yaw) * length * t, z)) + side)
            radii.append((rv, rh))
        v.tube(pts, radii, algae, segs=5, start="open", end="point")
        spots.extend(pts[2:6:1])
    v.lathe([(0.24, SKIRT), (0.26, 0.0), (0.2, 0.12), (0.0, 0.2)], algae, segs=8)
    # 瘤状根膝：下段（水线）藻绿，上段树皮；顶部圆钝带疙瘩。
    knees = [Vector((0, 0, 0))] + rng.sample(spots, 4)
    for i, p in enumerate(knees):
        h = rng.uniform(0.6, 0.9) if i < 3 else rng.uniform(0.3, 0.5)
        r0 = rng.uniform(0.12, 0.16) if i < 3 else rng.uniform(0.09, 0.12)
        off = rng.uniform(0, 10)
        m = (Matrix.Translation(Vector((p.x, p.y, 0))) @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z")
             @ Matrix.Rotation(rng.uniform(-0.12, 0.12), 4, "X"))

        def warp(a, j, r, z, off=off):
            # 不对称的瘤状膝：截面椭圆、侧面起伏，顶上鼓成歪斜的疙瘩——像从泥里拱出的木瘤，而不是车床车出来的柱子。
            k = 1 + 0.34 * noise.noise(Vector((math.cos(a) * 1.4, math.sin(a) * 1.4, z * 4 + off)))
            return r * k * (1.0 + 0.25 * math.cos(a * 2 + off)), z + (0.06 * h * math.cos(a + off) if j >= 4 else 0.0)

        line = min(0.2, h * 0.4)
        v.lathe([(r0 * 1.7, -0.07), (r0 * 1.4, 0.0), (r0 * 1.0, line), (r0 * 0.72, h * 0.66), (r0 * 0.78, h * 0.86),
                 (r0 * 0.45, h * 1.0), (0.0, h * 1.05)],
                [algae, algae, bark, bark, bark, bark], segs=7, matrix=m, warp=warp)
    # 膝根环：一段根从泥里拱起成半圆再扎回去，弯顶鼓出木瘤——远看一眼就是“根”。
    for k in range(4):
        c = rng.choice(spots)
        d = horizontal(rng.uniform(0, 6.28))
        rr, hh = rng.uniform(0.28, 0.45), rng.uniform(0.3, 0.48)
        arc_pts = [Vector((c.x, c.y, -0.1)) + d * (rr * math.cos(th)) + UP * ((hh + 0.1) * math.sin(th))
                   for th in (math.pi * s / 6 for s in range(7))]
        v.tube(arc_pts, [0.045, 0.048, 0.055, 0.068, 0.055, 0.048, 0.045], bark, segs=6, start="open", end="open")
    # 呼吸根：铅笔状细根（短圆锥尖），成片簇生在匍匐根两侧。
    for p in rng.sample(spots, 12):
        base = Vector((p.x + rng.uniform(-0.18, 0.18), p.y + rng.uniform(-0.18, 0.18), SKIRT))
        h = rng.uniform(0.2, 0.45)
        tip = base + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), h - SKIRT))
        v.tube([base, base.lerp(tip, 0.6), base.lerp(tip, 0.88), tip], [0.036, 0.03, 0.022, 0.0], bark, segs=3, end="point")
    return v
