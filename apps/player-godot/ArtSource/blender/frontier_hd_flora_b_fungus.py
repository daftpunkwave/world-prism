"""根庭苔庭菌棚（flora-fungus-canopy）：四种巨菌撑起的晾晒与采收场。

核心职责：一株约 9.5 米的大伞菌（奶油色盖、深色盖顶与鳞片、菌环、苞托、盖下 32 片发光菌褶）作为主棚顶；
          前左一株 6 米漏斗菌（盖面上翻成浅杯）压在大伞之下形成两层菌顶；右后一根活根干上层层叠叠的层架菌；
          右前一簇四根细长钟形菌（钟内有发光菌褶）；棚下为晾晒区：两副根拱晾架（横根上挂收下的菌盖）、
          一张压扁根作面的分拣台、几只根编篮盛着菌盖，几束半埋的编根把各株菌连成根网，地面散布苔垫。
交互契约：fungus_canopy() 返回 kit_hd.finish_hd 的 (对象, 附件)；对象 bld.flora-fungus-canopy；
          槽 bark=菌柄/活根干/根架（暖棕）、flesh=菌盖与收获物（奶油赭）、moss=苔、glow=菌褶与发光幼菌（role bio-glow）；
          挂点 socket.work.0..2（晾架、分拣台、层架菌采收）、socket.spore.0..1（大伞菌褶下、钟菌簇下）、socket.glow.0（大伞下）。
约束与禁忌：占地 ≤ 13×13，埋深 ≤ 0.5；巨菌之间不画随意乱缠的藤；发光只在菌褶与少量幼菌；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_b_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

TAU = 2 * math.pi
PARASOL_AT = Vector((-2.2, 1.7, 0.0))
FUNNEL_AT = Vector((-4.2, -1.5, 0.0))
TRUNK_AT = Vector((3.7, 2.7, 0.0))
BELLS_AT = Vector((3.4, -3.3, 0.0))


def volva(p: Piece, base, r: float, slot: str, seed: float):
    """苞托：柄基部撕裂状的杯。"""
    prof = [(0.0, -0.35), (r * 1.45, -0.35), (r * 1.7, 0.15), (r * 1.62, 0.55), (r * 1.42, 0.62), (r * 1.3, 0.3), (0.0, 0.2)]
    ft.lathe(p, prof, slot, 14, center=base, warp=lambda a, i, rr, zz: (rr * (1 + 0.06 * math.sin(4 * a + seed)),
                                                                        zz + (0.14 * math.sin(5 * a + seed) if i in (3, 4) else 0.0)))


def parasol(p: Piece, mats: dict, rng: random.Random):
    """大伞菌：弯柄、苞托、菌环、宽伞盖（深色盖顶与成圈鳞片）、盖下发光菌褶。返回盖下中心点。"""
    bark, flesh, glow = mats["bark"], mats["flesh"], mats["glow"]
    R = 3.6
    top = PARASOL_AT + Vector((0.55, -0.35, 8.6))
    path = fk.stem(p, PARASOL_AT, top, 0.52, 0.32, bark, rng, bend=(-0.35, 0.25), segments=12, bulb=1.25, sink=0.4)
    volva(p, PARASOL_AT + UP * 0.02, 0.55, flesh, 1.3)
    fk.annulus(p, path[int(len(path) * 0.72)], 0.36, flesh, 16, 0.4)
    origin = top + UP * R * 0.1
    m = fk.cap(p, origin, R, flesh, "parasol", 32, 0.05, 0.8, gill_slot=glow, gills=32, gill_depth=0.08, stem_r=0.34,
               gill_thick=0.035, droop=0.05)
    ft.lathe(p, [(0.0, 0.0), (0.75, 0.0), (0.68, 0.12), (0.4, 0.24), (0.0, 0.28)], bark, 14, matrix=m @ _lift(R * 0.27))
    for ring_r, count in ((1.25, 7), (1.9, 10), (2.55, 12)):
        for k in range(count):
            a = TAU * (k + rng.uniform(-0.2, 0.2)) / count + ring_r
            rr = ring_r / R
            z = _cap_top_z(rr) * R
            q = m @ Vector((math.cos(a) * ring_r * 1.0, math.sin(a) * ring_r, z - 0.02))
            s = rng.uniform(0.12, 0.2) * (1.2 - rr * 0.4)
            ft.boulder(p, q, (s * 1.4, s, s * 0.35), bark, rng, 8, 0.2, yaw=a, soft=True)
    return origin + UP * (-R * 0.13)


def _lift(z: float):
    from mathutils import Matrix
    return Matrix.Translation((0.0, 0.0, z))


def _cap_top_z(rr: float) -> float:
    """PARASOL 盖面高度（以盖半径为单位）随半径比的近似。"""
    pts = [(1.0, 0.0), (0.93, 0.08), (0.75, 0.15), (0.48, 0.21), (0.22, 0.27), (0.08, 0.33), (0.0, 0.34)]
    for (r0, z0), (r1, z1) in zip(pts[:-1], pts[1:]):
        if r1 <= rr <= r0:
            return z0 + (z1 - z0) * (r0 - rr) / (r0 - r1)
    return 0.0


def funnel(p: Piece, mats: dict, rng: random.Random):
    """漏斗菌：较矮的直柄，盖面上翻成浅杯，盖缘外卷，下有延生菌褶。"""
    R = 2.2
    top = FUNNEL_AT + Vector((0.1, -0.5, 5.4))
    fk.stem(p, FUNNEL_AT, top, 0.42, 0.3, mats["bark"], rng, bend=(-0.3, 0.1), segments=10, bulb=1.3, sink=0.35)
    fk.cap(p, top, R, mats["flesh"], "funnel", 24, 0.1, 2.4, tilt=(0.1, -0.08), gill_slot=mats["glow"], gills=20,
           gill_depth=0.06, stem_r=0.3, gill_thick=0.03, droop=-0.07)


def drying_mat(p: Piece, mats: dict, rng: random.Random, center, yaw: float, w: float = 2.6, d: float = 1.6):
    """晾晒席：贴地的椭圆根编席（编结起伏，周边一圈卷边细根），席上成圈摊开的菌片。"""
    from mathutils import Matrix
    bark, flesh = mats["bark"], mats["flesh"]
    m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(yaw, 4, "Z")
    hw, hd_ = w / 2, d / 2

    def ell(a):
        return hw * hd_ / math.sqrt((hd_ * math.cos(a)) ** 2 + (hw * math.sin(a)) ** 2)

    ft.lathe(p, [(0.0, -0.06), (1.0, -0.06), (1.0, 0.05), (0.6, 0.07), (0.0, 0.07)], bark, 20, matrix=m,
             warp=lambda a, i, r, z: (r * ell(a), z + (0.012 * math.sin(a * 10) if 0 < i < 4 else 0.0)))
    ring = [m @ Vector((math.cos(a) * ell(a), math.sin(a) * ell(a), 0.07)) for a in (TAU * i / 20 for i in range(20))]
    ft.sweep(p, ring, 0.06, bark, 5, closed=True)
    for ring_k, count in ((0.0, 1), (0.42, 6), (0.75, 9)):
        for k in range(count):
            a = TAU * k / count + ring_k
            q = m @ Vector((math.cos(a) * ell(a) * ring_k, math.sin(a) * ell(a) * ring_k, 0.07))
            r = rng.uniform(0.15, 0.21)
            ft.lathe(p, [(0.0, 0.0), (r, 0.0), (r * 0.92, r * 0.12), (0.0, r * 0.2)], flesh, 8, center=q)


def shelf_trunk(p: Piece, mats: dict, rng: random.Random):
    """活根干与层架菌：粗根干（两股缠合、根脚外撇），自下而上螺旋排布六层宽大的层架菌，顶端一丛小架。返回采收点。"""
    bark, flesh, moss = mats["bark"], mats["flesh"], mats["moss"]
    b = TRUNK_AT
    ctrl = [b - UP * 0.4, b + Vector((0.0, 0.0, 1.5)), b + Vector((-0.25, 0.15, 3.5)), b + Vector((0.1, 0.3, 5.5)),
            b + Vector((-0.15, 0.2, 7.3))]
    ft.braid(p, ctrl, bark, 2, lambda s: 0.42 - 0.2 * s, 0.24, 1.2, 4, 9)
    fk.feet(p, b, bark, rng, 4, (0.9, 1.4), 0.34, 1.0, 0.6, 0.3)
    path = ft.curve(ctrl, 4)
    tiers = ((0.24, 2.4, 1.25), (0.33, 2.0, 1.1), (0.45, 2.2, 1.15), (0.56, 1.7, 0.95), (0.68, 1.8, 0.95), (0.8, 1.3, 0.75),
             (0.9, 1.0, 0.6))
    for i, (s, w, dpt) in enumerate(tiers):
        q = path[int(s * (len(path) - 1))]
        yaw = 2.4 * i + 0.6
        out = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        fk.shelf(p, q + out * 0.3, yaw, w, dpt, 0.32, flesh, seed=i * 2.3, segments=12, embed=0.25, tilt=0.05,
                 crust=bark if w > 1.75 else None)
        if i in (1, 4):
            fk.shelf(p, q + out * 0.3 + UP * 0.32, yaw + 0.25, w * 0.6, dpt * 0.6, 0.24, flesh, seed=i, segments=10)
    tip = path[-1]
    for k in range(3):
        yaw = TAU * k / 3 + 0.4
        fk.shelf(p, tip + Vector((math.cos(yaw), math.sin(yaw), 0.0)) * 0.12 - UP * 0.15 * k, yaw, 0.8, 0.5, 0.2, flesh, seed=k,
                 segments=8)
    fk.cushion(p, b + Vector((0.6, -0.7, 0.0)), 0.9, 0.6, 0.35, moss, rng, 0.5)
    return b + Vector((-1.2, -1.2, 0.0))


def bells(p: Piece, mats: dict, rng: random.Random):
    """钟菌簇：四根细长柄自同一根团伸出、外倾，顶着钟形盖（盖内发光菌褶）。返回簇心（孢子挂点基准）。"""
    bark, flesh, glow = mats["bark"], mats["flesh"], mats["glow"]
    b = BELLS_AT
    fk.cushion(p, b, 0.9, 0.8, 0.45, mats["moss"], rng)
    tops = []
    for k, (a, h, r) in enumerate(((0.3, 6.4, 0.9), (2.0, 5.2, 0.75), (3.6, 4.4, 0.65), (5.0, 5.8, 0.8))):
        lean = Vector((math.cos(a), math.sin(a), 0.0)) * (0.6 + 0.25 * k)
        base = b + Vector((math.cos(a), math.sin(a), 0.0)) * 0.25
        top = base + lean + UP * h
        fk.stem(p, base, top, 0.17, 0.11, bark, rng, bend=(lean.x * 0.25, lean.y * 0.25), segments=7, samples=3, bulb=1.4,
                sink=0.3)
        tilt = (-lean.y * 0.12, lean.x * 0.12)
        fk.cap(p, top + UP * r * 0.05, r, flesh, "bell", 14, 0.06, k * 1.3, tilt=tilt, gill_slot=glow, gills=10, gill_depth=0.07,
               stem_r=0.12, gill_thick=0.03)
        tops.append(top)
    return sum(tops, Vector()) / len(tops)


def rack(p: Piece, mats: dict, rng: random.Random, center, yaw: float, length: float = 2.8, height: float = 2.0):
    """根拱晾架：两端各一道倒 U 形活根拱（脚分叉入土），三道横根，横根上以细根挂着收下的菌盖。"""
    bark, flesh = mats["bark"], mats["flesh"]
    c = Vector(center)
    t = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    n = Vector((-t.y, t.x, 0.0))
    for s in (-1, 1):
        e = c + t * s * length / 2
        ctrl = [e - n * 0.55 - UP * 0.3, e - n * 0.5 + UP * height * 0.6, e + UP * height, e + n * 0.5 + UP * height * 0.6,
                e + n * 0.55 - UP * 0.3]
        ft.root(p, ctrl, 0.12, 0.1, bark, 3, 7, rng, 0.08, 1.0)
    for z in (height * 0.5, height * 0.78, height * 0.995):
        off = n * (0.0 if z > height * 0.9 else (0.38 if z < height * 0.6 else -0.25))
        a = c - t * length / 2 + off + UP * z
        bb = c + t * length / 2 + off + UP * z
        ft.sweep(p, ft.curve([a, a.lerp(bb, 0.5) - UP * 0.06, bb], 3), 0.05, bark, 6)
        for k in range(6):
            q = a.lerp(bb, (k + 0.5) / 6) - UP * (0.06 * 4 * ((k + 0.5) / 6) * (1 - (k + 0.5) / 6))
            drop = rng.uniform(0.12, 0.3)
            r = rng.uniform(0.13, 0.2)
            ft.sweep(p, [q, q - UP * drop], 0.012, bark, 3)
            bottom = q - UP * (drop + r * 0.5)
            ft.lathe(p, [(0.0, -r * 0.12), (r * 0.9, -r * 0.05), (r, r * 0.1), (r * 0.65, r * 0.45), (0.0, r * 0.55)], flesh, 8,
                     center=bottom)


def table(p: Piece, mats: dict, rng: random.Random, center, yaw: float):
    """分拣台：两条并生、压扁的横根作台面（中段贴合、两端分开弯入土中作腿），台上摊着菌盖与一只篮。返回工作挂点。"""
    bark, flesh = mats["bark"], mats["flesh"]
    c = Vector(center)
    t = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    n = Vector((-t.y, t.x, 0.0))
    for side in (-1, 1):
        top = ft.curve([c - t * 1.35 + n * side * 0.3 + UP * 0.8, c - t * 0.5 + n * side * 0.17 + UP * 0.86,
                        c + t * 0.4 + n * side * 0.16 + UP * 0.85, c + t * 1.35 + n * side * 0.28 + UP * 0.79], 3)
        k = len(top)
        ft.sweep(p, top, [(0.08 * (1 + 0.15 * math.sin(i * 1.3 + side)), 0.2 * (0.7 + 0.3 * math.sin(math.pi * i / (k - 1))))
                          for i in range(k)], bark, 7, normal_hint=UP)
    for s in (-1, 1):
        e = c + t * s * 1.15 + UP * 0.78
        for side in (-1, 1):
            ft.root(p, [e + n * side * 0.2, e + n * side * 0.35 + t * s * 0.15 - UP * 0.4, e + n * side * 0.45 + t * s * 0.3 - UP * 1.05],
                    0.1, 0.07, bark, 3, 6, rng, 0.05)
    for k in range(5):
        q = c + t * (-0.9 + 0.38 * k) + n * rng.uniform(-0.18, 0.18) + UP * 0.92
        r = rng.uniform(0.14, 0.22)
        ft.lathe(p, [(0.0, -0.02), (r, 0.0), (r * 0.9, r * 0.18), (0.0, r * 0.3)], flesh, 8, center=q)
    fk.basket(p, c + t * 0.95 + UP * 0.9, 0.22, 0.26, bark, flesh, rng, 10, 3, 0.09)
    return c - n * 0.75


def conduit(p: Piece, bark: str, a, b, rng: random.Random, lift: float = 0.06):
    """半埋的编根导管：两股编根贴地连接两株巨菌的根脚。"""
    a, b = Vector(a), Vector(b)
    side = (b - a).cross(UP).normalized()
    ctrl = [a - UP * 0.25, a.lerp(b, 0.3) + side * rng.uniform(-0.3, 0.3) + UP * lift, a.lerp(b, 0.7) + side * rng.uniform(-0.3, 0.3)
            + UP * lift, b - UP * 0.25]
    ft.braid(p, ctrl, bark, 2, 0.1, 0.11, (b - a).length / 1.6, 3, 6)


def fungus_canopy():
    """菌棚：13×13 米，大伞菌约 9.5 米高。"""
    asset = "flora-fungus-canopy"
    mats = fk.materials(asset, "bark", "flesh", "moss", "glow")
    p = fk.piece(asset, mats)
    rng = random.Random(8131)
    st = {}
    under = parasol(p, mats, rng)
    fk.tally(p, "parasol", st)
    funnel(p, mats, rng)
    fk.tally(p, "funnel", st)
    harvest = shelf_trunk(p, mats, rng)
    fk.tally(p, "trunk", st)
    bell_c = bells(p, mats, rng)
    fk.tally(p, "bells", st)
    rack(p, mats, rng, (-1.2, -0.6, 0.0), 0.15)
    rack(p, mats, rng, (1.4, 0.9, 0.0), -0.9, 2.4, 1.85)
    fk.tally(p, "racks", st)
    work_table = table(p, mats, rng, (0.9, -2.4, 0.0), 0.35)
    drying_mat(p, mats, rng, (-1.6, -3.4, 0.0), -0.2)
    for q in ((-0.4, -2.2), (0.1, -3.6), (2.6, -0.9), (-2.7, 0.6)):
        fk.basket(p, (q[0], q[1], 0.0), rng.uniform(0.3, 0.38), rng.uniform(0.36, 0.46), mats["bark"], mats["flesh"], rng, 12, 5, 0.12)
    fk.tally(p, "table+baskets", st)
    conduit(p, mats["bark"], PARASOL_AT + Vector((0.9, -0.4, 0)), TRUNK_AT + Vector((-0.8, -0.6, 0)), rng, 0.0)
    conduit(p, mats["bark"], PARASOL_AT + Vector((-0.8, -0.6, 0)), FUNNEL_AT + Vector((0.5, 0.5, 0)), rng, 0.0)
    conduit(p, mats["bark"], TRUNK_AT + Vector((0.0, -1.0, 0)), BELLS_AT + Vector((0.3, 0.9, 0)), rng, 0.0)
    for q, rx, ry, h in (((-5.2, 1.6), 0.9, 0.6, 0.3), ((-0.2, 4.3), 1.1, 0.7, 0.35), ((5.0, -0.3), 0.7, 0.5, 0.3),
                         ((-5.0, -4.2), 0.6, 0.45, 0.25), ((1.4, -4.9), 0.8, 0.5, 0.25)):
        fk.cushion(p, (q[0], q[1], 0.0), rx, ry, h, mats["moss"], rng, yaw=rx * 3)
    for q in ((-4.4, 2.8), (4.9, 4.6)):
        fk.toadstools(p, (q[0], q[1], 0.0), mats["flesh"], rng, 3)
    for q in ((-3.6, -3.4), (2.2, 3.8), (-0.9, 3.4), (5.0, -2.0)):
        fk.toadstools(p, (q[0], q[1], 0.0), mats["bark"], rng, 4, 0.3, (0.08, 0.16), cap_slot=mats["glow"])
    for q in ((0.6, 3.4), (-3.3, -1.0)):
        fk.seedling(p, (q[0], q[1], 0.0), 0.5, mats["bark"], mats["glow"], rng)
    fk.tally(p, "ground", st)
    p.socket("socket.work.0", (-1.2 + 0.1, -0.6 - 0.95, 0.0))
    p.socket("socket.work.1", tuple(work_table))
    p.socket("socket.work.2", tuple(harvest))
    p.socket("socket.spore.0", tuple(under + Vector((0.9, -0.8, -0.2))))
    p.socket("socket.spore.1", tuple(bell_c + UP * 0.2))
    p.socket("socket.glow.0", tuple(under - UP * 0.6))
    return hd.finish_hd(p, ground_z=0.0, rust_height=1.0)
