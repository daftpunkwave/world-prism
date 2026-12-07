"""根庭苔庭粮仓（flora-root-granary）：一簇被根篮兜住的膨大贮藏块茎。

核心职责：四只瓶形贮藏块茎（7.8 / 6.2 / 5.4 / 5.0 米）挤在一起，奶油赭色表皮鼓成纵棱瓣，活根顺着瓣间沟槽自地面爬上
          瓶颈、在颈部收成双道根箍，腰间再勒一道绞根带，块茎之间以拱根互相牵连；最大块茎正面有一只褶皱封膜舱口
          （编根唇口 + 放射褶膜 + 发光封结），舱口下一片巨大的层孔菌作平台，一条压扁并生的双根坡道自前方弯上平台，
          坡面横着防滑细根、外侧有根扶手；左侧块茎贴地开一只小封膜舱口；其余瓶颈顶上抽出叶芽；
          前方地面是收获区：根编篮里盛着块茎与发光种荚，一堆刚挖出的块茎；各块茎根脚围着苔垫。
交互契约：root_granary() 返回 kit_hd.finish_hd 的 (对象, 附件)；对象 bld.flora-root-granary；
          槽 bark=根篮/坡道/篮、flesh=块茎表皮/封膜/层孔菌/收获物、moss=苔与叶芽、glow=封结/根结/种荚（role bio-glow）；
          挂点 socket.door（坡道脚）、socket.work.0（收获篮之间）、socket.work.1（左块茎贴地舱口前）。
约束与禁忌：占地 ≤ 13×11、埋深 ≤ 0.6；不做石砌、锯木、金属、直墙；发光只在封结、根结与种荚；随机数固定种子；单文件 < 500 行。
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
FRONT = -math.pi / 2
# 瓶形轮廓：(高度比 u, 半径比 k)，自地下到瓶口。
PROFILE = ((-0.05, 1.0), (0.0, 0.97), (0.05, 0.95), (0.14, 0.98), (0.24, 1.0), (0.33, 0.98), (0.42, 0.9), (0.51, 0.76),
           (0.6, 0.57), (0.69, 0.4), (0.77, 0.29), (0.86, 0.24), (0.93, 0.26), (0.975, 0.21), (1.0, 0.0))


class Tuber:
    """贮藏块茎：竖直瓶形回转体，纵棱瓣在瓶颈处渐平；at() 给出表面（外偏 off）上的点。"""

    def __init__(self, c, h: float, r: float, lobes: int, phase: float, amp: float = 0.07, seed: float = 0.0, lean=(0.0, 0.0)):
        self.c, self.h, self.r, self.lobes, self.phase, self.amp, self.seed = Vector(c), h, r, lobes, phase, amp, seed
        self.lean = Vector((lean[0], lean[1], 0.0))

    def shear(self, z: float) -> Vector:
        return self.lean * (max(0.0, z) / self.h) ** 2

    @staticmethod
    def k(u: float) -> float:
        for (u0, k0), (u1, k1) in zip(PROFILE[:-1], PROFILE[1:]):
            if u0 <= u <= u1:
                return k0 + (k1 - k0) * (u - u0) / (u1 - u0)
        return PROFILE[0][1] if u < 0 else 0.0

    def factor(self, a: float, z: float) -> float:
        u = z / self.h
        fade = min(1.0, max(0.0, (0.74 - u) / 0.3))
        return (1 + self.amp * fade * math.cos(self.lobes * (a - self.phase)) + 0.03 * math.sin(3 * a + self.seed)
                + 0.05 * math.sin(2 * a + self.seed * 1.7) * math.sin(math.pi * min(1.0, max(0.0, u / 0.7))))

    def radius(self, a: float, z: float) -> float:
        return self.r * self.k(z / self.h) * self.factor(a, z)

    def at(self, a: float, z: float, off: float = 0.0) -> Vector:
        rr = self.radius(a, z) + off
        return self.c + self.shear(z) + Vector((math.cos(a) * rr, math.sin(a) * rr, z))

    def axis(self, z: float) -> Vector:
        return self.c + self.shear(z) + Vector((0.0, 0.0, z))

    def groove(self, k: int) -> float:
        return self.phase + (k + 0.5) * TAU / self.lobes

    def body(self, p: Piece, slot: str, segments: int):
        z0 = PROFILE[0][0] * self.h
        prof = [(0.0, z0)] + [(self.r * k, u * self.h) for u, k in PROFILE]
        rings = ft.lathe(p, prof, slot, segments, center=self.c, warp=lambda a, i, rr, zz: (rr * self.factor(a, zz), zz))
        for v in {v for ring in rings for v in ring}:
            v.co += self.shear(v.co.z)


def basket_roots(p: Piece, t: Tuber, mats: dict, rng: random.Random, rib_r: float, bands=(), skip=(), keep_clear=None):
    """根篮：瓣沟里的纵根（脚部外撇成板根入土），隔一根越过瓶口、在顶上外卷成爪；相邻纵根之间斜搭的网根。
    keep_clear(k, z0, z1) 为 True 的网根段省去（舱口处）。返回 [(块茎, 槽角, 高度)] 网根交点供根结定位。"""
    bark = mats["bark"]
    for k in range(t.lobes):
        if k in skip:
            continue
        a = t.groove(k)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        ctrl = [t.at(a, -0.22, 0.5 + 0.2 * t.r), t.at(a, 0.0, 0.22 + 0.06 * t.r), t.at(a, 0.07 * t.h, rib_r * 1.0)]
        claw = k % 2 == 0
        us = (0.16, 0.27, 0.39, 0.51, 0.62, 0.72, 0.8, 0.88, 0.95) if claw else (0.16, 0.27, 0.39, 0.51, 0.62, 0.72, 0.8)
        for u in us:
            w = a + 0.06 * math.sin(u * 9 + k * 1.3)
            ctrl.append(t.at(w, u * t.h, rib_r * (0.9 - 0.45 * u) - (0.0 if claw or u < 0.8 else rib_r * 0.6)))
        if claw:
            top = t.axis(t.h)
            ctrl += [top + d * t.r * 0.24 + UP * 0.22, top + d * t.r * 0.38 + UP * 0.3, top + d * t.r * 0.44 + UP * 0.1]
        ft.root(p, ctrl, rib_r * 1.6, rib_r * (0.55 if claw else 0.4), bark, 2, 6, rng, 0.06, 0.6)
    crossings = []
    for bi, u in enumerate(bands):
        for k in range(t.lobes):
            if k in skip or (k + 1) % t.lobes in skip:
                continue
            a0, a1 = t.groove(k), t.groove(k + 1)
            z0 = (u + (0.06 if (k + bi) % 2 else -0.04)) * t.h
            z1 = z0 + (0.1 if (k + bi) % 2 == 0 else -0.1) * t.h
            if keep_clear and keep_clear(k, min(z0, z1), max(z0, z1)):
                continue
            pts = [t.at(a0 + (a1 - a0) * s, z0 + (z1 - z0) * s, rib_r * 0.55 + 0.03 * math.sin(math.pi * s)) for s in
                   (0.0, 0.25, 0.5, 0.75, 1.0)]
            ft.root(p, pts, rib_r * 0.55, rib_r * 0.45, bark, 1, 5)
            crossings.append((t, a1, z1))
    return crossings


def hatch(p: Piece, t: Tuber, mats: dict, a_h: float, z_h: float, w: float, h: float, bulge: float = 0.12):
    """封膜舱口：沿块茎表面的椭圆编根唇口，内为向外鼓起、带放射褶的封膜，中心一颗发光封结。返回舱口外侧地面方向点。"""
    bark, flesh, glow = mats["bark"], mats["flesh"], mats["glow"]
    rad = t.radius(a_h, z_h)

    def spot(rho: float, th: float, off: float) -> Vector:
        return t.at(a_h + rho * (w / 2) * math.cos(th) / rad, z_h + rho * (h / 2) * math.sin(th), off)

    lip = [spot(1.0, TAU * i / 18, 0.05) for i in range(18)]
    ft.sweep(p, lip, 0.1, bark, 6, closed=True)
    lip2 = [spot(1.08, TAU * i / 18 + 0.17, 0.02 + 0.04 * math.sin(i * 2.1)) for i in range(18)]
    ft.sweep(p, lip2, 0.05, bark, 5, closed=True)
    grid = []
    for rho in (0.14, 0.42, 0.72, 0.98):
        row = []
        for j in range(16):
            th = TAU * j / 16
            off = 0.02 + bulge * (1 - rho * rho) + 0.06 * math.cos(8 * th) * math.sin(math.pi * rho)
            row.append(spot(rho, th, off))
        grid.append(row)
    ft.panel(p, grid, 0.03, flesh, closed_u=True)
    n = Vector((math.cos(a_h), math.sin(a_h), 0.0))
    fk.node(p, spot(0.0, 0.0, 0.02 + bulge), n, 0.15, glow, 8)
    return n


def ramp(p: Piece, mats: dict, rng: random.Random, top: Vector, rail_end: Vector):
    """坡道：主块茎前伸的一条巨大板根——顶面压平可走、自平台下弯向前方钻入地下；两侧各一条细根绕着它起伏缠生，
    中段一根撑根落地；一侧有自地面长起、分叉搭回坡面的根扶手。top 为坡顶面中心。返回坡脚。"""
    bark = mats["bark"]
    th = 0.3
    ctrl = [Vector((3.75, -4.9, -0.3)), Vector((3.2, -4.25, 0.0)), Vector((2.2, -3.25, 0.42)), Vector((1.2, -2.45, 0.76)),
            top - UP * th, top - UP * th + Vector((0.0, 0.9, 0.05))]
    path = ft.curve(ctrl, 3)
    n = len(path)
    pts, ts, ns, bs = ft.frames(path, UP)
    ft.sweep(p, pts, [(th * (0.75 + 0.25 * min(1.0, i / 4)), 0.56 * (0.78 + 0.22 * min(1.0, i / 4)) * (1 + 0.05 * math.sin(i * 1.3)))
                      for i in range(n)], bark, 10, normal_hint=UP)
    for side in (-1, 1):
        lane = [q + bs[i] * side * 0.52 + ns[i] * (0.12 * math.sin(i * 0.75 + side)) for i, q in enumerate(pts)]
        ft.sweep(p, lane, [0.13 - 0.04 * i / (n - 1) for i in range(n)], bark, 6)
    i = int(n * 0.6)
    q = pts[i] - ns[i] * 0.2
    ft.root(p, [q, q + bs[i] * 0.3 - UP * q.z * 0.5, Vector((q.x, q.y, -0.3)) + bs[i] * 0.75], 0.2, 0.09, bark, 3, 7, rng, 0.06)
    side = -1
    rail = [pts[1] + bs[1] * side * 1.0 - UP * 0.3, pts[3] + bs[3] * side * 0.74 + UP * 1.05,
            pts[n // 2] + bs[n // 2] * side * 0.68 + UP * 1.25, pts[-5] + bs[-5] * side * 0.7 + UP * 1.3, rail_end]
    rail_path = ft.root(p, rail, 0.1, 0.06, bark, 3, 6, rng, 0.06)
    for i in (len(rail_path) // 3,):
        q = rail_path[i]
        j = min(range(n), key=lambda m: (pts[m] - q).length)
        ft.root(p, [q, q.lerp(pts[j] + bs[j] * side * 0.45 + ns[j] * 0.2, 0.5) + ts[j] * 0.25,
                    pts[j] + bs[j] * side * 0.45 + ns[j] * 0.15 + ts[j] * 0.45], 0.05, 0.035, bark, 2, 5)
    return Vector((pts[0].x, pts[0].y, 0.0))


def produce(p: Piece, mats: dict, rng: random.Random):
    """收获区：根编篮（块茎、发光种荚）与一堆刚挖出的块茎。返回工作挂点。"""
    bark, flesh, glow = mats["bark"], mats["flesh"], mats["glow"]
    for (x, y), r, h, fill in (((-0.4, -3.0), 0.42, 0.5, flesh), ((0.45, -3.75), 0.36, 0.42, flesh), ((-1.3, -3.75), 0.4, 0.46, glow),
                               ((-0.45, -4.45), 0.48, 0.66, flesh), ((-2.15, -4.25), 0.33, 0.4, flesh)):
        fk.basket(p, (x, y, 0.0), r, h, bark, fill, rng, 12, 5 if r > 0.38 else 4, r * 0.3)
    c = Vector((-1.4, -2.55, 0.0))
    for k in range(8):
        a = rng.uniform(0, TAU)
        d = 0.5 * math.sqrt(rng.random())
        s = rng.uniform(0.13, 0.19)
        z = s * 0.6 + (0.16 if d < 0.25 and k > 4 else 0.0)
        ft.boulder(p, c + Vector((math.cos(a) * d, math.sin(a) * d, z)), (s * 1.7, s, s * 0.85), flesh, rng, 12, 0.12,
                   yaw=rng.uniform(0, math.pi), soft=True)
    return Vector((-0.95, -3.1, 0.0))


def link(p: Piece, a: Tuber, b: Tuber, za: float, zb: float, slot: str, rng: random.Random, r: float = 0.13):
    """块茎之间的拱根：自一只的肩部拱起、搭到另一只的肩上。"""
    d = b.c - a.c
    aa, ab = math.atan2(d.y, d.x), math.atan2(-d.y, -d.x)
    q0, q1 = a.at(aa, za, 0.05), b.at(ab, zb, 0.05)
    mid = q0.lerp(q1, 0.5) + UP * 0.7 + Vector((0.0, -0.25, 0.0))
    ft.root(p, [q0 - (q1 - q0).normalized() * 0.3, q0, mid, q1, q1 + (q1 - q0).normalized() * 0.3], r, r * 0.7, slot, 3, 6, rng, 0.06)


def root_granary():
    """粮仓：占地约 12.6 × 10.6 米，主块茎约 7.8 米高。"""
    asset = "flora-root-granary"
    mats = fk.materials(asset, "bark", "flesh", "moss", "glow")
    bark, flesh, moss, glow = mats["bark"], mats["flesh"], mats["moss"], mats["glow"]
    p = fk.piece(asset, mats)
    rng = random.Random(9907)
    st = {}
    t0 = Tuber((0.45, 1.4, 0.0), 7.8, 2.45, 7, FRONT, 0.08, 0.4, (0.0, 0.3))
    t1 = Tuber((-3.6, 0.2, 0.0), 6.2, 1.8, 6, FRONT + 0.3, 0.09, 1.9, (-0.4, -0.1))
    t2 = Tuber((4.2, 1.9, 0.0), 5.4, 1.5, 6, 0.4, 0.09, 3.1, (0.35, 0.1))
    t3 = Tuber((-2.6, 3.6, 0.0), 5.0, 1.25, 5, 1.0, 0.1, 4.4, (-0.2, 0.3))
    for t, seg in ((t0, 28), (t1, 24), (t2, 22), (t3, 20)):
        t.body(p, flesh, seg)
    fk.tally(p, "tubers", st)
    nodes = basket_roots(p, t0, mats, rng, 0.18, (0.12, 0.3, 0.47), keep_clear=lambda k, z0, z1: k == 6 and z0 < 3.3)
    nodes += basket_roots(p, t1, mats, rng, 0.15, (0.15, 0.4), keep_clear=lambda k, z0, z1: k == 5 and z0 < 1.8)
    nodes += basket_roots(p, t2, mats, rng, 0.14, (0.2, 0.45))
    basket_roots(p, t3, mats, rng, 0.13, (0.3,), skip=(2,))
    link(p, t1, t0, 3.0, 3.7, bark, rng)
    link(p, t0, t2, 3.3, 2.6, bark, rng)
    link(p, t3, t0, 2.8, 3.9, bark, rng, 0.11)
    fk.tally(p, "basket roots", st)
    for t, a, z in nodes[1::4]:
        fk.node(p, t.at(a, z, 0.18), (math.cos(a), math.sin(a), 0.1), 0.1, glow, 8)
    # 主舱口 + 层孔菌平台 + 坡道；左块茎贴地小舱口
    hatch(p, t0, mats, FRONT, 2.2, 1.35, 1.95, 0.2)
    land = t0.at(FRONT, 1.0, -0.12)
    fk.shelf(p, land, FRONT, 2.3, 1.45, 0.36, flesh, seed=0.7, segments=14, embed=0.22, crust=bark)
    foot = ramp(p, mats, rng, Vector((0.45, -1.75, 1.12)), t0.at(t0.groove(6), 1.9, 0.18))
    a1 = FRONT + 0.3
    hatch(p, t1, mats, a1, 1.05, 0.95, 1.2, 0.09)
    fk.tally(p, "hatches+ramp", st)
    # 瓶口：主块茎封口与发光封结，其余抽叶芽
    top0 = t0.axis(t0.h - 0.05)
    fk.node(p, top0, (0.0, 0.0, 1.0), 0.2, glow, 8)
    for t in (t1, t2, t3):
        fk.rosette(p, t.axis(t.h * 0.975), 0.6 * t.r, moss, rng, leaves=5, lift=1.0, width=0.24, thick=0.03)
    fk.rosette(p, top0 + UP * 0.05, 0.95, moss, rng, leaves=4, lift=0.9, width=0.26, thick=0.03)
    for t, angles in ((t0, (1.2, 2.3, -0.3)), (t1, (2.4, 1.3)), (t2, (0.2, 1.4)), (t3, (2.2,))):
        for a in angles:
            q = t.at(a, 0.0, 0.05 * t.r)
            fk.cushion(p, q, 0.45 * t.r, 0.3 * t.r, 0.22 * t.r, moss, rng, yaw=a + math.pi / 2, segments=9)
    work0 = produce(p, mats, rng)
    fk.tally(p, "produce", st)
    for (x, y), rx, ry, h in (((-5.3, -1.2), 0.8, 0.55, 0.3), ((5.5, 0.1), 0.7, 0.5, 0.28), ((-0.6, 4.3), 1.0, 0.6, 0.32),
                              ((2.6, 4.0), 0.8, 0.5, 0.28), ((2.4, -1.4), 0.6, 0.4, 0.22)):
        fk.cushion(p, (x, y, 0.0), rx, ry, h, moss, rng, yaw=x * 0.7, segments=10)
    fk.toadstools(p, (1.9, -1.0, 0.0), bark, rng, 4, 0.3, (0.08, 0.15), cap_slot=glow)
    fk.toadstools(p, (-5.0, 1.8, 0.0), flesh, rng, 3, 0.3, (0.12, 0.22))
    fk.tally(p, "ground", st)
    p.socket("socket.door", tuple(foot))
    p.socket("socket.work.0", tuple(work0))
    w1 = t1.at(a1, 0.0, 0.75)
    p.socket("socket.work.1", (w1.x, w1.y, 0.0))
    return hd.finish_hd(p, ground_z=0.0, rust_height=1.0)
