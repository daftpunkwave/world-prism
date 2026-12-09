"""根庭苔庭园圃（flora-garden-bed）：活根围出的弧形抬高苗床，三级台地向后升高。

核心职责：三条同心弧形苗床（前低后高 0.4 / 0.65 / 0.9 米，两端收尖），床身为深色湿土，前沿是两股缠生的活根、
          后沿一条单根，根沿在床端汇合后扎入地下，前沿每隔一段垂下一道根膝扎进地里；床间两条深色湿润的灌渠
          自左端一根活根导水口（带发光根结）引出、顺弧流向右端；前床种叶丛菜、中床种直立带状叶的块根苗、
          后床一行发光幼苗一行小叶丛；右端一张守园人的根凳，凳旁两只盛着菜头的根篮，渠岸与床端散布苔垫。
交互契约：garden_bed() 返回 kit_hd.finish_hd 的 (对象, 附件)；对象 bld.flora-garden-bed；
          槽 bark=根沿/根膝/导水根/根凳/篮、soil=苗床与灌渠湿土（env.grayharbor.mud）、moss=苗叶与苔、glow=幼苗芽苞与根结；
          挂点 socket.work.0（前床前）、socket.work.1（前渠中）、socket.work.2（后渠中）、socket.work.3（后床后）、
          socket.seat.0（根凳座面）。
约束与禁忌：占地 ≤ 14×8、埋深 ≤ 0.4；渠内不做水面几何；不做石砌、锯木、金属、直墙；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_b_chamber as ch
import frontier_hd_flora_b_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

ARC_C = Vector((0.0, 16.0, 0.0))
# 苗床截面（x=竖向、y=横向，单位为半高/半宽），按角度逆时针。
BED_PROFILE = ((1.0, 0.0), (0.97, 0.55), (0.86, 0.9), (0.55, 1.0), (-0.3, 1.18), (-1.0, 1.32), (-1.0, -1.32), (-0.3, -1.18),
               (0.55, -1.0), (0.86, -0.9), (0.97, -0.55))
BASE = -0.25


class Bed:
    """以 ARC_C 为圆心的弧形苗床；s∈[-1,1] 沿弧，f∈[-1,1] 横向（正为前，即半径增大一侧）。"""

    def __init__(self, radius: float, half_len: float, half_w: float, height: float):
        self.R, self.L, self.W, self.h = radius, half_len, half_w, height

    @staticmethod
    def _cap(s: float) -> float:
        """床端圆头：|s| 超出 1 后在 0.12 内按椭圆收到 0。"""
        e = (abs(s) - 1) / 0.12
        return math.sqrt(max(0.0, 1 - e * e)) if e > 0 else 1.0

    def width(self, s: float) -> float:
        return max(0.6 * self.W, self.W * (1 - min(1.0, abs(s)) ** 4) ** 0.5) * (0.25 + 0.75 * self._cap(s))

    def top(self, s: float) -> float:
        return self.h * (1 - 0.5 * min(1.0, abs(s)) ** 3) * self._cap(s)

    def at(self, s: float, f: float = 0.0, z: float = 0.0, extra: float = 0.0) -> Vector:
        phi = s * self.L / self.R
        r = self.R + f * self.width(s) + extra
        return ARC_C + Vector((math.sin(phi) * r, -math.cos(phi) * r, z))

    def surface(self, s: float, f: float) -> Vector:
        """床面上一点（横向 |f| ≤ 0.6 时近似平顶）。"""
        return self.at(s, f, self.top(s) * (1 - 0.03 * (f / 0.55) ** 2) - 0.01)


def bed_body(p: Piece, b: Bed, soil: str, n: int = 15):
    ss = [-1.115, -1.07] + [-1 + 2 * i / (n - 1) for i in range(n)] + [1.07, 1.115]
    path = [b.at(s, 0.0, (max(b.top(s), 0.02) + BASE) / 2) for s in ss]
    radii = [((max(b.top(s), 0.02) - BASE) / 2, b.width(s)) for s in ss]
    ft.sweep(p, path, radii, soil, profile=list(BED_PROFILE), normal_hint=UP)


def rims(p: Piece, b: Bed, mats: dict, rng: random.Random, knees: int = 5, r_front: float = 0.11):
    """根沿：前沿两股缠根、后沿单根，床端汇合后扎入地下；前沿垂下根膝。"""
    bark = mats["bark"]

    def rim_ctrl(f: float):
        pts = [b.at(-1.06, f * 1.25, -0.12), b.at(-1.02, f * 0.92, b.top(1.0) * 0.75)]
        for s in (-0.9, -0.6, -0.3, 0.0, 0.3, 0.6, 0.9):
            hz = (b.top(s) + BASE) / 2 + (b.top(s) - BASE) / 2 * 0.84
            pts.append(b.at(s, f * 0.94, hz))
        return pts + [b.at(1.02, f * 0.92, b.top(1.0) * 0.75), b.at(1.06, f * 1.25, -0.12)]

    ft.braid(p, rim_ctrl(1.0), bark, 2, r_front, r_front * 0.85, b.L / 0.9, 3, 6, phase=b.R)
    ft.root(p, rim_ctrl(-1.0), r_front * 1.05, r_front * 0.9, bark, 3, 6, rng, 0.08, 1.0)
    for k in range(knees):
        s = -0.75 + 1.5 * (k + 0.5) / knees + rng.uniform(-0.06, 0.06)
        zc, rx = (b.top(s) + BASE) / 2, (b.top(s) - BASE) / 2
        ds = 0.25 / b.L * (1 if k % 2 else -1)
        ft.root(p, [b.at(s, 0.92, zc + rx * 0.8), b.at(s + ds * 0.3, 1.1, zc + rx * 0.1), b.at(s + ds * 0.7, 1.24, 0.03),
                    b.at(s + ds, 1.3, -0.12, 0.22)], 0.09, 0.05, bark, 2, 5, rng, 0.08)


def runnel(p: Piece, soil: str, pts):
    """灌渠：贴地的深色湿土扁带（无水面），两端略收窄。"""
    path = ft.curve(pts, 2)
    n = len(path)
    ft.sweep(p, path, [(0.035, 0.2 * (0.7 + 0.3 * math.sin(math.pi * i / (n - 1)))) for i in range(n)], soil, 6,
             normal_hint=UP)


def arc_pts(radius: float, x0: float, x1: float, count: int, z: float = 0.0):
    out = []
    for i in range(count):
        x = x0 + (x1 - x0) * i / (count - 1)
        phi = math.asin(x / radius)
        out.append(ARC_C + Vector((math.sin(phi) * radius, -math.cos(phi) * radius, z)))
    return out


def spout(p: Piece, mats: dict, rng: random.Random, mouth: Vector):
    """导水口：两股编根自地下拱起、弯下成口，口沿一圈外翻的根唇，拱背一颗发光根结。"""
    bark, glow = mats["bark"], mats["glow"]
    base = mouth + Vector((-0.7, 0.5, 0.0))
    ctrl = [base - UP * 0.22, base + UP * 0.55, base.lerp(mouth, 0.5) + UP * 0.95, mouth + UP * 0.65 + Vector((0.1, -0.05, 0.0)),
            mouth + UP * 0.32]
    ft.braid(p, ctrl, bark, 2, lambda s: 0.15 - 0.04 * s, 0.11, 1.4, 3, 7)
    ft.lathe(p, [(0.12, 0.08), (0.22, 0.02), (0.28, -0.06), (0.24, -0.1), (0.16, -0.02)], bark, 10, center=mouth + UP * 0.25,
             loop=True)
    fk.feet(p, base, bark, rng, 3, (0.32, 0.42), 0.12, 0.5, 0.6, 0.2)
    top = base.lerp(mouth, 0.5) + UP * 1.05
    fk.node(p, top, (0.0, -0.3, 1.0), 0.12, glow, 8)


def crops(p: Piece, beds, mats: dict, rng: random.Random):
    """作物：前床叶丛菜两行、中床带状叶块根苗两行（夹几株发光苗）、后床一行发光幼苗一行小叶丛。"""
    moss, bark, glow = mats["moss"], mats["bark"], mats["glow"]
    b0, b1, b2 = beds
    for f in (-0.42, 0.42):
        for k in range(15):
            s = -0.82 + 1.64 * (k + 0.5 * (f > 0)) / 15
            if abs(s) > 0.84:
                continue
            fk.rosette(p, b0.surface(s, f), rng.uniform(0.24, 0.32), moss, rng, leaves=4, lift=0.55, width=0.36, thick=0.025)
    for f in (-0.4, 0.4):
        for k in range(12):
            s = -0.8 + 1.6 * (k + 0.5 * (f > 0)) / 12
            if abs(s) > 0.82:
                continue
            q = b1.surface(s, f)
            if (k + (f > 0)) % 5 == 2:
                fk.seedling(p, q, 0.45, bark, glow, rng)
            else:
                fk.rosette(p, q, rng.uniform(0.38, 0.5), moss, rng, leaves=3, lift=1.7, width=0.17, thick=0.025)
    for k in range(13):
        s = -0.78 + 1.56 * k / 12
        fk.seedling(p, b2.surface(s, 0.4), rng.uniform(0.5, 0.62), bark, glow, rng)
        if k % 2 == 0:
            fk.rosette(p, b2.surface(s + 0.05, -0.4), rng.uniform(0.18, 0.24), moss, rng, leaves=3, lift=0.6, width=0.34,
                       thick=0.02)


def garden_bed():
    """园圃：占地约 13.6 × 7.6 米。"""
    asset = "flora-garden-bed"
    specs = (("bark",) + fk.SPECS["bark"], ("soil", "env.grayharbor.mud", (0.46, 0.38, 0.32), 2.0),
             ("moss",) + fk.SPECS["moss"], ("glow",) + fk.SPECS["glow"])
    names = hd.materials(asset, *specs)
    mats = dict(zip(("bark", "soil", "moss", "glow"), names))
    p = fk.piece(asset, mats)
    rng = random.Random(4417)
    st = {}
    beds = (Bed(18.5, 5.6, 0.9, 0.4), Bed(16.2, 5.2, 0.85, 0.65), Bed(13.9, 4.6, 0.8, 0.9))
    for b in beds:
        bed_body(p, b, mats["soil"])
    fk.tally(p, "beds", st)
    for b, knees, rf in zip(beds, (6, 5, 4), (0.12, 0.11, 0.1)):
        rims(p, b, mats, rng, knees, rf)
    fk.tally(p, "rims", st)
    mouth = Vector((-5.95, 0.55, 0.0))
    spout(p, mats, rng, mouth)
    for radius, x1, start in ((17.33, 5.6, Vector((-5.0, -0.585, 0.0))), (15.0, 4.9, Vector((-5.0, 1.86, 0.0)))):
        head = [mouth + Vector((0.1, 0.0, 0.0)), mouth.lerp(start, 0.5) + Vector((0.0, 0.0, 0.0))]
        runnel(p, mats["soil"], head + arc_pts(radius, -5.0, x1, 9))
    fk.tally(p, "runnels+spout", st)
    crops(p, beds, mats, rng)
    fk.tally(p, "crops", st)
    seat = ch.bench(p, (6.25, 0.25, 0.06), -math.pi / 2, mats["bark"], mats["moss"], rng, 1.6)
    for q, r in (((6.1, -1.45), 0.34), ((5.55, 1.75), 0.28)):
        fk.basket(p, (q[0], q[1], 0.0), r, r * 1.15, mats["bark"], mats["moss"], rng, 12, 5, r * 0.32)
    fk.tally(p, "bench", st)
    for (x, y), rx, ry, h in (((-6.3, -1.0), 0.55, 0.4, 0.22), ((-4.2, 3.2), 0.7, 0.4, 0.22), ((4.6, 3.1), 0.6, 0.4, 0.2),
                              ((5.7, -2.6), 0.55, 0.35, 0.18), ((-5.3, -2.4), 0.5, 0.35, 0.18), ((0.4, -3.75), 0.55, 0.22, 0.14)):
        fk.cushion(p, (x, y, 0.0), rx, ry, h, mats["moss"], rng, yaw=x * 0.4, segments=9)
    fk.toadstools(p, (-6.2, 1.9, 0.0), mats["bark"], rng, 3, 0.25, (0.08, 0.14), cap_slot=mats["glow"])
    fk.tally(p, "ground", st)
    b0, b1, b2 = beds
    for name, q in (("socket.work.0", b0.at(-0.35, 1.0, 0.0, 0.55)), ("socket.work.1", arc_pts(17.33, 2.5, 2.6, 2)[0]),
                    ("socket.work.2", arc_pts(15.0, -2.5, -2.4, 2)[0]), ("socket.work.3", b2.at(0.3, -1.0, 0.0, -0.5))):
        p.socket(name, (q.x, q.y, 0.0))
    p.socket("socket.seat.0", tuple(seat))
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.6)
