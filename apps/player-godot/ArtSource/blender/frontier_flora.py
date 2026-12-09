"""根庭（苔庭与深根井）据点资产：半埋根室、根拱、深根井；菌棚见 frontier_flora_fungus.py。

核心职责：建筑是“活的”——粗根编辫成肋、横根经纬交织、苔壳起伏覆盖、板根扎入土中；细根沿苔面与井壁蜿蜒并发暖光，
          健康根网的暖色由引擎 radiator 角色按热读数点亮；深根井是石与根环抱的竖井，木绞架悬桶，井口为蒸汽挂点。
交互契约：返回 (对象, extra)。材质槽 wall=根（trim.nature.bark 暖色）、roof=苔（trim.nature.moss）或石、trim=菌/木，
          glow=发光细根（role radiator）。深根井 extra 写入 steamAnchor（glTF 局部坐标）并导出 socket.steam 空物体。
约束与禁忌：根网不画成树人或人脸；发光只在细根槽，不让整块苔壳自发光；入口朝南（Blender -Y）。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_kit as ft
from frontier_fauna import ring_course
from frontier_finish import finish
from frontier_kit import Piece

ROOT = (0.62, 0.46, 0.34)
MOSS = (0.42, 0.54, 0.36)
FUNGUS = (0.74, 0.62, 0.46)
GLOW = (0.95, 0.6, 0.32)
DOOR = -math.pi / 2


def flora_slots(asset: str, roof=("trim.nature.moss", MOSS, 2.0), trim=("trim.fabric.leather", FUNGUS, 0.8)):
    bark = ft.bind(asset, "wall", "trim.nature.bark", ROOT, 1.5)
    second = ft.bind(asset, "roof", *roof)
    third = ft.bind(asset, "trim", *trim)
    glow = ft.bind(asset, "glow", "trim.nature.bark", GLOW, 0.8, role="radiator")
    return bark, second, third, glow


def vein(p: Piece, path, slot: str, r0: float = 0.034, r1: float = 0.012):
    n = len(path)
    ft.sweep(p, path, [r0 + (r1 - r0) * i / (n - 1) for i in range(n)], slot, 4)


def mushroom(p: Piece, base, height: float, cap: float, slot: str, lean=(0.0, 0.0)):
    base = Vector(base)
    top = base + Vector((lean[0], lean[1], height))
    ft.sweep(p, [base, base.lerp(top, 0.5) + Vector((lean[0] * 0.2, lean[1] * 0.2, 0)), top], [cap * 0.28, cap * 0.22, cap * 0.2],
             slot, 6)
    prof = [(0.0, -0.02), (0.15, -0.02), (1.0, 0.05), (1.02, 0.15), (0.75, 0.42), (0.35, 0.58), (0.0, 0.62)]
    ft.lathe(p, [(r * cap, z * cap) for r, z in prof], slot, 10, top)


def bracket(p: Piece, center, scale: float, slot: str):
    prof = [(0.0, -0.05), (0.35, -0.02), (0.42, 0.03), (0.3, 0.07), (0.0, 0.09)]
    ft.lathe(p, [(r * scale, z * scale) for r, z in prof], slot, 12, center,
             warp=lambda a, i, r, z: (r * (1 + 0.06 * math.sin(3 * a)), z))


def root_chamber():
    """苔庭根室：约 10 米、半埋穹顶；十根编辫肋、两道经纬横根、起伏苔壳、天窗根环、板根、编根拱门与短廊、
    门内垂发光细根、苔面发光根脉与菌簇。"""
    asset = "flora-root-chamber"
    bark, moss, fungus, glow = flora_slots(asset)
    p = Piece(f"bld.{asset}.lod0", bark, moss, fungus, glow=glow)
    rng = random.Random(8101)
    a_ax, b_ax, zc = 5.0, 4.3, -0.6

    def lump(a, phi):
        return 0.06 * math.sin(3 * a + 2.1 * phi) + 0.04 * math.sin(7 * a - 3.3 * phi + 1.3) + 0.03 * math.sin(13 * a + 5 * phi)

    def surf(a, phi, lift=0.0):
        nr, nz = math.cos(phi) / a_ax, math.sin(phi) / b_ax
        length = math.hypot(nr, nz)
        off = lift + lump(a, phi)
        r = a_ax * math.cos(phi) + nr / length * off
        return Vector((r * math.cos(a), r * math.sin(a), zc + b_ax * math.sin(phi) + nz / length * off))

    phis = [math.radians(d) for d in (-5, 5, 15, 25, 34, 43, 52, 61, 69, 76)]
    cols = 32
    grid = [[surf(DOOR + 2 * math.pi * c / cols, phi) for c in range(cols)] for phi in phis]
    ft.panel(p, grid, 0.2, moss, skip=lambda r, c: c in (0, cols - 1) and phis[r + 1] <= math.radians(43.5), closed_u=True)
    ft.lathe(p, [(0.0, -0.5), (4.9, -0.5), (4.9, -0.45), (0.0, -0.45)], moss, 24)
    ribs = [DOOR + (k + 0.5) * 2 * math.pi / 10 for k in range(10)]
    for k, a in enumerate(ribs):
        ctrl = [surf(a, math.radians(d), 0.22) for d in (-6, 8, 22, 36, 50, 62, 72)]
        ctrl.append(Vector((math.cos(a) * 1.12, math.sin(a) * 1.12, 3.76)))
        ft.braid(p, ctrl, bark, 2, lambda s: 0.21 - 0.08 * s, 0.17, 1.5, 3, 6, phase=k * 0.7)
        side = 0.08 * (1 if k % 2 else -1)
        ft.root(p, [surf(a, math.radians(14), 0.2), Vector((math.cos(a + side) * 5.5, math.sin(a + side) * 5.5, 0.05)),
                    Vector((math.cos(a + side * 1.5) * 6.0, math.sin(a + side * 1.5) * 6.0, -0.45)),
                    Vector((math.cos(a + side * 2) * 6.4, math.sin(a + side * 2) * 6.4, -1.1))], 0.42, 0.15, bark, 3, 8, rng, 0.06, 1.6,
                flat=0.55)
        if k % 3 == 1:
            for phi in (16, 34):
                bracket(p, surf(a + 0.06, math.radians(phi), 0.38), rng.uniform(0.9, 1.3), fungus)
    ft.sweep(p, [Vector((math.cos(t) * 1.12, math.sin(t) * 1.12, 3.76)) for t in (2 * math.pi * i / 28 for i in range(28))],
             0.24, bark, 7, closed=True)
    for phi, closed in ((math.radians(18), False), (math.radians(47), True)):
        start, end = (DOOR + 0.32, DOOR + 2 * math.pi - 0.32) if not closed else (0.0, 2 * math.pi)
        count = 56 if not closed else 60
        path, radii = [], []
        for i in range(count + (0 if closed else 1)):
            a = start + (end - start) * i / count
            path.append(surf(a, phi, 0.18 + 0.12 * math.cos(5 * (a - ribs[0]))))
            radii.append(0.12 if closed or 3 < i < count - 3 else 0.07)
        ft.sweep(p, path, radii, bark, 6, closed=closed)
    arch = [(-1.55, -5.75, -0.3), (-1.5, -5.62, 1.2), (-1.08, -5.52, 2.35), (0.0, -5.48, 2.9), (1.08, -5.52, 2.35), (1.5, -5.62, 1.2),
            (1.55, -5.75, -0.3)]
    ft.braid(p, arch, bark, 3, 0.19, 0.2, 3.5, 4, 7)
    vault = []
    for r in range(3):
        y = -5.45 + 2.0 * r / 2
        vault.append([Vector((1.42 * math.cos(math.pi * c / 8), y, -0.4 + 3.0 * math.sin(math.pi * c / 8)
                              + 0.05 * math.sin(c * 1.7 + r))) for c in range(9)])
    ft.panel(p, list(reversed(vault)), 0.22, moss)
    center = ft.curve(arch, 4)
    for i in range(9):
        q = center[10 + i] - Vector((0, 0, 0.18))
        length = rng.uniform(0.5, 1.4)
        vein(p, ft.curve([q, q + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.08, 0.08), -length * 0.5)),
                          q + Vector((rng.uniform(-0.15, 0.15), 0.0, -length))], 2), glow, 0.022, 0.006)
    for g in range(10):
        if g == 9:
            continue
        for s in (-0.08, 0.08):
            a0 = ribs[g] + math.pi / 10 + s
            top = rng.uniform(52, 64)
            seed = rng.uniform(0, 6)
            path = [surf(a0 + 0.07 * math.sin(math.radians(d) * 9 + seed), math.radians(d), 0.05) for d in
                    [3 + (top - 3) * i / 13 for i in range(14)]]
            vein(p, path, glow)
            mid = path[6]
            branch_a = a0 + 0.07 * math.sin(math.radians(3 + (top - 3) * 6 / 13) * 9 + seed)
            vein(p, [mid] + [surf(branch_a + s * 2.5 * t, math.radians(3 + (top - 3) * 6 / 13 + 14 * t), 0.05) for t in (0.33, 0.66, 1.0)],
                 glow, 0.022, 0.008)
    for k in (1, 3, 6, 8):
        a = ribs[k] + 0.18
        for j in range(3):
            q = surf(a + j * 0.05, math.radians(9), 0.1) + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 0))
            mushroom(p, q, rng.uniform(0.18, 0.4), rng.uniform(0.1, 0.2), fungus, (rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06)))
    p.socket("socket.light", (0.0, -2.0, 0.8))
    obj, sockets = finish(p, ground_z=-0.5, rust_height=1.4)
    return obj, {"sockets": sockets, "collision": "mesh",
                 "notes": "entrance arch faces +Z; oculus open to the sky; socket.light for a warm interior light"}


def root_arch():
    """根拱：三股编辫主根跨 6 米、两脚板根四散入土；螺旋次根、垂落发光须根、顶部苔垫、腿部层孔菌、缠绕主根的发光根脉。"""
    asset = "flora-root-arch"
    bark, moss, fungus, glow = flora_slots(asset)
    p = Piece(f"bld.{asset}.lod0", bark, moss, fungus, glow=glow)
    rng = random.Random(8303)
    ctrl = [(-3.2, 0.3, -0.5), (-2.9, 0.1, 1.6), (-2.2, -0.1, 3.6), (-1.0, 0.0, 4.7), (0.3, 0.1, 4.95), (1.5, 0.0, 4.5),
            (2.5, -0.15, 3.2), (3.0, 0.0, 1.4), (3.25, 0.25, -0.5)]
    strands = ft.braid(p, ctrl, bark, 3, lambda s: 0.3 * (0.78 + 0.3 * abs(2 * s - 1)), 0.3, 3.5, 5, 8)
    center = ft.curve(ctrl, 5)
    for foot, sign in ((center[2], -1), (center[-3], 1)):
        for k in range(4):
            a = rng.uniform(0, 2 * math.pi) if k else (math.pi if sign < 0 else 0.0)
            d = Vector((math.cos(a), math.sin(a), 0))
            reach = rng.uniform(1.0, 1.7)
            ft.root(p, [foot + Vector((0, 0, 1.1)), foot + d * reach * 0.4 + Vector((0, 0, 0.3)), foot + d * reach * 0.75 - Vector((0, 0, 0.15)),
                        foot + d * reach - Vector((0, 0, 0.8))], 0.42, 0.14, bark, 3, 8, rng, 0.08, 1.3, flat=0.5)
    _, ts, ns, bs = ft.frames(center)
    for s0, s1, phase in ((0.05, 0.6, 0.0), (0.4, 0.95, 2.0), (0.15, 0.5, 4.0)):
        i0, i1 = int(s0 * (len(center) - 1)), int(s1 * (len(center) - 1))
        path = []
        for i in range(i0, i1 + 1):
            t = (i - i0) / (i1 - i0)
            th = phase + 1.6 * 2 * math.pi * t
            path.append(center[i] + (ns[i] * math.cos(th) + bs[i] * math.sin(th)) * 0.55)
        ft.sweep(p, path, [0.12 - 0.06 * abs(2 * (i / (len(path) - 1)) - 1) for i in range(len(path))], bark, 6)
    apex = center[len(center) // 2]
    ft.root(p, [apex + Vector((0.2, -0.3, -0.2)), apex + Vector((0.6, -1.2, -1.2)), apex + Vector((0.8, -1.6, -3.0)),
                Vector((apex.x + 0.9, apex.y - 1.7, -0.35))], 0.13, 0.05, bark, 4, 6, rng, 0.05)
    for i in range(7):
        q = center[int((0.33 + 0.05 * i) * (len(center) - 1))] - Vector((0, 0, 0.32))
        length = rng.uniform(0.8, 2.0)
        vein(p, ft.curve([q, q + Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), -length * 0.55)),
                          q + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.2, 0.2), -length))], 2), glow, 0.024, 0.006)
    for i in range(8):
        s = 0.28 + 0.44 * i / 7
        q = center[int(s * (len(center) - 1))]
        ft.boulder(p, q + Vector((0, 0, 0.3 + rng.uniform(-0.04, 0.04))), (rng.uniform(0.35, 0.5), 0.32, 0.14), moss, rng, 18, 0.2,
                   yaw=math.atan2(ts[int(s * (len(center) - 1))].y, ts[int(s * (len(center) - 1))].x), soft=True)
    for foot in (center[3], center[-4]):
        ft.boulder(p, foot + Vector((0.0, 0.4, 0.2)), (0.5, 0.35, 0.18), moss, rng, 18, 0.2, soft=True)
    for s in (0.12, 0.2, 0.8, 0.86, 0.9):
        i = int(s * (len(center) - 1))
        bracket(p, center[i] + ns[i] * 0.0 - bs[i] * 0.45, rng.uniform(0.8, 1.2), fungus)
    for strand in strands:
        _, sts, sns, sbs = ft.frames(strand)
        n = len(strand)
        for i0, i1 in ((2, n // 2 - 4), (n // 2 + 4, n - 3)):
            path = []
            for i in range(i0, i1 + 1):
                th = 6 * 2 * math.pi * (i - i0) / n
                path.append(strand[i] + (sns[i] * math.cos(th) + sbs[i] * math.sin(th)) * 0.27)
            vein(p, ft.curve(path, 2), glow, 0.03, 0.014)
    for foot in (center[2], center[-3]):
        for _ in range(3):
            a = rng.uniform(0, 2 * math.pi)
            d = Vector((math.cos(a), math.sin(a), 0))
            vein(p, [foot + d * (0.5 + 0.6 * t) + Vector((0, 0, 0.06 - 0.12 * t)) + Vector((-d.y, d.x, 0)) * 0.15 * math.sin(t * 7)
                     for t in (i / 9 for i in range(10))], glow)
    obj, sockets = finish(p, ground_z=-0.5, rust_height=1.2)
    return obj, {"sockets": sockets, "collision": "mesh (walk-through arch)", "notes": "passage axis runs along Z; span along X"}


def deep_well():
    """深根井：内径 6 米竖井（井壁下探 8 米）、三层干砌井圈与压顶石、翻越井圈垂入井中的粗根、双人字木绞架与辘轳、
    手轮、吊桶、南侧木台；井壁上的发光细根向下延伸。井口为蒸汽挂点。"""
    asset = "flora-deep-well"
    rock = ft.bind(asset, "wall", "env.grayharbor.rock", (0.56, 0.56, 0.54), 2.0)
    bark = ft.bind(asset, "roof", "trim.nature.bark", ROOT, 1.5)
    wood = ft.bind(asset, "trim", "trim.wood.planks", (0.56, 0.5, 0.42), 1.0)
    glow = ft.bind(asset, "glow", "trim.nature.bark", GLOW, 0.8, role="radiator")
    p = Piece(f"bld.{asset}.lod0", rock, bark, wood, glow=glow)
    rng = random.Random(8404)
    ft.lathe(p, [(0.0, -8.3), (3.3, -8.3), (3.3, 0.55), (3.0, 0.6), (3.0, -1.0), (2.95, -3.0), (2.85, -6.0), (2.7, -8.0), (0.0, -8.0)],
             rock, 32,
             warp=lambda a, i, r, z: (r * (1 + 0.012 * math.sin(7 * a + i)), z))
    z = -0.3
    for course, h in enumerate((0.4, 0.36, 0.32)):
        ring_course(p, rock, rng, 3.5 - course * 0.03, z, h, 0.95, course * 0.17, course * 0.17 + 2 * math.pi, (0.8, 1.1))
        z += h * 0.98
    a = 0.0
    while a < 2 * math.pi - 0.05:
        step = min(rng.uniform(0.65, 0.85) / 3.45, 2 * math.pi - a)
        mid = a + step / 2
        ft.stone(p, (math.cos(mid) * 3.42, math.sin(mid) * 3.42, z + 0.09), (step * 3.45 - 0.03, 1.1, 0.18), rock, rng,
                 yaw=mid + math.pi / 2, roll=rng.uniform(-0.04, 0.04), chamfer=0.3)
        a += step
    top = z + 0.18
    root_angles = [0.4, 1.3, 2.05, 2.9, 3.7, 4.5, 5.6]
    for k, a in enumerate(root_angles):
        out = Vector((math.cos(a), math.sin(a), 0))
        ctrl = [out * 7.6 + Vector((0, 0, -1.3)), out * 6.0 + Vector((0, 0, -0.15)), out * 4.7 + Vector((0, 0, 0.55)),
                out * 3.9 + Vector((0, 0, top + 0.26)), out * 3.25 + Vector((0, 0, top + 0.24)), out * 2.78 + Vector((0, 0, top - 0.35)),
                out * 2.62 + Vector((0, 0, -1.5)), out * 2.78 + Vector((0, 0, -4.0))]
        if k % 3 == 0:
            ft.braid(p, ctrl, bark, 2, lambda s: 0.24 - 0.16 * s, 0.2, 2.0, 4, 7, phase=k)
        else:
            ft.root(p, ctrl, 0.3, 0.07, bark, 4, 7, rng, 0.06, 1.2)
        if k % 2 == 0:
            for j in range(2):
                b = a + 0.12 * (j * 2 - 1)
                path = []
                for i in range(16):
                    t = i / 15
                    zz = top - 0.1 - 6.4 * t
                    rr = 2.97 - 0.2 * t if zz > -3.0 else 2.88 - 0.15 * t
                    ang = b + 0.07 * math.sin(t * 11 + k + j)
                    path.append(Vector((math.cos(ang) * rr, math.sin(ang) * rr, zz)))
                vein(p, path, glow, 0.04, 0.014)
    for k in range(6):
        a = k * math.pi / 3 + 0.2
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-out.y, out.x, 0))
        vein(p, [out * (4.0 + 2.2 * t) + side * 0.2 * math.sin(t * 6 + k) + Vector((0, 0, 0.05 - 0.15 * t)) for t in
                 (i / 9 for i in range(10))], glow)
    # 双人字木绞架、辘轳、手轮与吊桶。
    for x in (-4.4, 4.4):
        apex = Vector((x, 0.0, 3.85))
        for y in (-1.45, 1.45):
            ft.tube(p, (x + (0.15 if x > 0 else -0.15), y, -0.3), apex + Vector((0, y * 0.05, 0.2)), 0.13, bark, 8, radius_end=0.1)
        ft.tube(p, (x, -1.0, 1.4), (x, 1.0, 1.45), 0.08, bark, 7)
        ft.lashing(p, apex + Vector((0, 0, 0.1)), (0, 1, 0), 0.2, wood, 3, 0.05)
    axle_z = 3.7
    ft.tube(p, (-4.95, 0.0, axle_z), (4.95, 0.0, axle_z), 0.2, bark, 10)
    ft.lashing(p, (0.0, 0.0, axle_z), (1, 0, 0), 0.23, wood, 9, 0.06, 0.01)
    hub = Vector((5.2, 0.0, axle_z))
    ft.sweep(p, [hub + Vector((0, math.cos(t) * 0.85, math.sin(t) * 0.85)) for t in (2 * math.pi * i / 24 for i in range(24))],
             0.06, wood, 6, closed=True)
    for k in range(8):
        t = 2 * math.pi * k / 8
        d = Vector((0, math.cos(t), math.sin(t)))
        ft.tube(p, hub, hub + d * 0.82, 0.035, wood, 6)
        if k % 2 == 0:
            ft.tube(p, hub + d * 0.85, hub + d * 0.85 + Vector((0.3, 0, 0)), 0.03, wood, 6)
    ft.tube(p, hub - Vector((0.14, 0, 0)), hub + Vector((0.14, 0, 0)), 0.16, wood, 12)
    ft.rope(p, (0.0, -0.22, axle_z - 0.1), (0.0, -0.3, 1.1), wood, 0.025, 0.0, 6)
    bucket = [(0.0, 0.5), (0.33, 0.5), (0.36, 0.56), (0.42, 1.0), (0.39, 1.02), (0.35, 0.62), (0.0, 0.6)]
    ft.lathe(p, bucket, wood, 14, (0.0, -0.3, -0.05))
    for zb in (0.62, 0.88):
        ft.sweep(p, [Vector((math.cos(t) * (0.37 + 0.06 * (zb - 0.62) / 0.26), -0.3 + math.sin(t) * (0.37 + 0.06 * (zb - 0.62) / 0.26), zb))
                     for t in (2 * math.pi * i / 14 for i in range(14))], 0.018, bark, 4, closed=True)
    ft.sweep(p, ft.curve([(-0.41, -0.3, 0.95), (0.0, -0.3, 1.15), (0.41, -0.3, 0.95)], 3), 0.015, bark, 4)
    # 南侧木台：两根托梁上铺板，悬挑到井口上方。
    for x in (-0.8, 0.8):
        ft.tube(p, (x, -4.6, top + 0.08), (x, -2.55, top + 0.08), 0.09, bark, 7)
    for i in range(7):
        y = -4.45 + i * 0.29
        p.builder.oriented_box(ft.place((rng.uniform(-0.05, 0.05), y, top + 0.2), rng.uniform(-0.03, 0.03)), (2.0, 0.26, 0.06), wood)
    steam = (0.0, 0.0, top - 0.2)
    p.socket("socket.steam", steam)
    obj, sockets = finish(p, ground_z=-0.3, rust_height=1.6)
    return obj, {"sockets": sockets, "collision": "mesh (open shaft)",
                 "terrainCutout": {"shape": "circle", "radius": 3.0,
                                   "note": "terrain inside the ring must be lowered (>= 3 m) or hidden, otherwise it caps the shaft at ground level"},
                 "steamAnchor": [round(steam[0], 3) + 0.0, round(steam[2], 3) + 0.0, round(-steam[1], 3) + 0.0],
                 "notes": "shaft inner radius 3.0 m, depth 8 m below ground; steamAnchor = socket.steam at the shaft mouth (glTF local, Y up)"}
