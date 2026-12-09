"""巡裔灰角渡口（fauna-c 组）器物：骨木框蒙皮舟、浮木支架、绳渡三脚架（鹿角冠、灰角头骨）、绞皮拖缆、绳盘、
冰上路标桩、拴畜杆、召渡号角、码砌石堆、过冰骨橇。

核心职责：皮舟——兽皮蒙在骨木框上，肋骨间皮面内陷成一道道棱（翻扣时外看也有肋纹），舷缘骨杆在首尾收成翘起的艏柱，
          正放时可见舱内肋骨、龙骨与横撑；支架——横杆 + 两端 A 形斜腿；三脚架——两根浮木腿 + 一根弯巨肋腿、顶部交叉
          出头粗皮绳缠扎、鹿角冠、悬挂的灰角头骨与骨串、顶部挂缆骨环；拖缆——双瓣截面缓扭的粗皮缆；路标桩——冻在冰里的
          浮木桩、脚下压石、顶端经幡；拴畜杆——叉顶浮木柱 + 一根连续横杆 + 垂下的皮缰。
交互契约：所有函数写入同一 frontier_kit.Piece；槽名由调用方传入（stone / hide / bone）；Blender 坐标（Z 上、−Y 为河心）；
          皮舟在局部坐标（+X 为艏、Z 上、龙骨中点为原点）算点后经矩阵 m（只含旋转与平移）放置，翻扣用绕长轴转 π。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；无锯材、无钉、无金属；构件均为闭合体；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_hd_fauna_a_props as fa
import frontier_hd_fauna_b_kit as fk
import frontier_kit as ft
from frontier_kit import UP


# ---------------------------------------------------------------------------
# 皮舟
# ---------------------------------------------------------------------------

class Hull:
    """皮舟外形：u∈[0,1] 自艉到艏，th∈[−π/2, π/2] 自左舷经龙骨到右舷；平底、外飘舷、首尾起翘。"""

    def __init__(self, length: float, beam: float, depth: float):
        self.L, self.B, self.D = length, beam, depth

    def sheer(self, u: float) -> float:
        return self.D + 0.26 * abs(2 * u - 1) ** 3

    def rocker(self, u: float) -> float:
        return 0.07 * (2 * u - 1) ** 2

    def half(self, u: float) -> float:
        return max(0.03, self.B / 2 * max(0.0, 1 - abs(2 * u - 1) ** 2.3) ** 0.5)

    def at(self, u: float, th: float, inset: float = 0.0, sag: float = 1.0) -> Vector:
        b = max(0.01, self.half(u) - inset)
        zb, zg = self.rocker(u) + inset, self.sheer(u)
        s = math.sin(th)
        y = math.copysign(abs(s) ** 0.7, s) * b * sag
        z = zb + (zg - zb) * (1 - math.cos(th)) ** 1.15
        z += (1 - sag) * 0.5 * (zg - z)
        return Vector(((u - 0.5) * self.L, y, z))


def umiak(p, m: Matrix, hide: str, bone: str, rng: random.Random, length: float = 5.2, beam: float = 1.45,
          depth: float = 0.58, inside: bool = True, paddles: bool = False) -> Hull:
    """骨木框蒙皮舟：皮面（肋间内陷）、两道舷缘骨杆收成艏艉翘头、艏艉柱、横撑；inside=True 时加舱内肋骨与龙骨，
    paddles=True 时两支桨斜搁在横撑上。m 为放置矩阵（局部 +X 艏、龙骨中点在原点）。"""
    h = Hull(length, beam, depth)
    nu, nv = 16, 8
    us = [0.015 + 0.97 * i / nu for i in range(nu + 1)]
    ths = [-math.pi / 2 + math.pi * j / nv for j in range(nv + 1)]
    grid = [[m @ h.at(u, th, 0.0, 1.0 if i % 2 == 0 else 0.95) for th in ths] for i, u in enumerate(us)]
    ft.panel(p, grid, 0.025, hide)
    if not inside:
        ft.sweep(p, [m @ (h.at(u, 0.0) - Vector((0, 0, 0.015))) for u in us[1:-1:2]], 0.035, bone, 5)
    # 舷缘：每隔一行取点，首尾延出收成翘头。
    for side in (-1, 1):
        pts = [m @ Vector((-h.L / 2 - 0.2, 0.0, h.sheer(0.0) + 0.12))]
        pts += [m @ (h.at(u, side * math.pi / 2) + Vector((0, side * 0.02, 0.01))) for u in us[1:-1:2]]
        pts.append(m @ Vector((h.L / 2 + 0.2, 0.0, h.sheer(1.0) + 0.12)))
        ft.sweep(p, pts, 0.042, bone, 6)
    for e in (-1, 1):
        x = e * h.L / 2
        fk.curved(p, [m @ Vector((x * 0.975, 0, h.rocker(0.0) - 0.01)), m @ Vector((x * 1.02, 0, h.sheer(0.0) * 0.55)),
                      m @ Vector((x * 1.045, 0, h.sheer(0.0) + 0.2))], bone, 0.05, 0.035, 2, 6)
    for u in (0.3, 0.52, 0.72):
        w = h.half(u) - 0.05
        ft.tube(p, m @ Vector(((u - 0.5) * h.L, -w, h.sheer(u) - 0.07)), m @ Vector(((u - 0.5) * h.L, w, h.sheer(u) - 0.07)),
                0.035, bone, 6)
    if inside:
        for i in range(2, nu - 1, 2):
            path = [m @ h.at(us[i], th * 0.97, 0.035) for th in ths[::2]]
            ft.sweep(p, ft.curve(path, 2), 0.024, bone, 4)
        ft.sweep(p, [m @ Vector(((u - 0.5) * h.L, 0, h.rocker(u) + 0.05)) for u in (0.08, 0.3, 0.5, 0.7, 0.92)], 0.035, bone, 6)
    if paddles:
        for k, (u0, u1, y0, y1) in enumerate(((0.25, 0.62, -0.45, 0.3), (0.38, 0.8, 0.4, -0.2))):
            a = Vector(((u0 - 0.5) * h.L, y0, h.sheer(u0) - 0.02 + 0.04 * k))
            b = Vector(((u1 - 0.5) * h.L, y1, h.sheer(u1) - 0.02 + 0.04 * k))
            d = (b - a).normalized()
            ft.tube(p, m @ a, m @ (b - d * 0.4), 0.022, bone, 5)
            c = b - d * 0.12
            ft.hull(p, ft.stone_points((0.5, 0.15, 0.03), rng, 0.3, 0.02), bone,
                    m @ ft.place(c, math.atan2(d.y, d.x), -math.asin(max(-1.0, min(1.0, d.z))), 0.0))
    return h


def trestle(p, a, b, ground, height: float, hide: str, bone: str, rng: random.Random, splay: float = 0.42):
    """浮木支架：横杆 a→b（两端略出头）搁在两端 A 形斜腿的交叉口上，交叉处皮绳绑扎；ground(y) 给地面高。"""
    a, b = Vector((a[0], a[1], 0.0)), Vector((b[0], b[1], 0.0))
    d = (b - a).normalized()
    s = Vector((-d.y, d.x, 0.0))
    ta = a + UP * (ground(a.y) + height)
    tb = b + UP * (ground(b.y) + height)
    fk.pole(p, ta - d * 0.22, tb + d * 0.22, bone, 0.075, 0.062, bow=0.02)
    for end in (ta + d * 0.1, tb - d * 0.1):
        for k in (-1, 1):
            foot = end + s * k * splay
            foot.z = ground(foot.y) - 0.28
            fa.pole(p, foot, end + UP * 0.16 - s * k * 0.05, 0.055, 0.04, bone, rng, 0.02, segments=5, samples=2)
        ft.lashing(p, end + UP * 0.03, d, 0.1, hide, 2, 0.03, 0.012, 6)


# ---------------------------------------------------------------------------
# 绳渡三脚架、拖缆、绳盘
# ---------------------------------------------------------------------------

def ferry_tripod(p, feet, apex, stone: str, hide: str, bone: str, rng: random.Random) -> Vector:
    """绳渡三脚架：feet[0..1] 浮木腿、feet[2] 弯巨肋腿，顶端交叉出头并粗皮绳缠扎；鹿角冠、垂挂灰角头骨（面朝 −Y）、
    骨串与铃、顶部经幡；每只脚下一圈楔石。返回挂缆骨环中心。"""
    apex = Vector(apex)
    river = Vector((0.0, -1.0, 0.0))
    for i, f in enumerate(feet):
        f = Vector(f)
        d = (apex - f).normalized()
        foot = f - d * 0.4
        tip = apex + d * (0.95 if i == 2 else rng.uniform(0.6, 0.8))
        if i == 2:
            side = d.cross(UP).normalized()
            fa.tusk(p, foot, tip, side * 0.38 + river * 0.15, 0.17, 0.075, bone, samples=4, segments=8)
        else:
            fa.pole(p, foot, tip, 0.15, 0.085, bone, rng, 0.022, segments=7, samples=3)
        for k in range(4):
            a = 2 * math.pi * k / 4 + rng.uniform(-0.3, 0.3)
            fk.cobble(p, f + Vector((math.cos(a) * 0.27, math.sin(a) * 0.27, 0.05)), (0.34, 0.26, 0.24), stone, rng, a)
    ft.lashing(p, apex + UP * 0.05, UP, 0.27, hide, 4, 0.055, 0.02, 10)
    for k in (-1, 1):
        fa.antler(p, apex + UP * 0.55 + Vector((k * 0.12, 0.0, 0.0)), (k, -0.15, 0.25), (0.0, -0.35, 0.0), 1.35, 0.075, bone, rng, 4)
    ft.lashing(p, apex + UP * 0.5, UP, 0.16, hide, 2, 0.04, 0.015, 8)
    skull = apex + river * 0.3 - UP * 1.15
    ft.sweep(p, [apex + river * 0.2 - UP * 0.05, skull + UP * 0.15], 0.018, hide, 4)
    fa.horn_skull(p, skull, river, bone, rng, 1.5)
    fa.bone_string(p, apex + Vector((0.3, -0.15, -0.1)), 5, bone, hide, rng)
    fa.bell(p, apex + Vector((-0.28, -0.12, -0.08)), bone, hide, 0.11, 0.3)
    fa.strips(p, apex + UP * 0.3, 5, hide, rng, (0.8, 1.35), (0.09, 0.14), 0.15)
    ring = apex + river * 0.24 - UP * 0.3
    dk.ring(p, ring, (1, 0, 0), 0.11, 0.03, bone, 10, 5)
    ft.sweep(p, [apex + UP * 0.02, ring + UP * 0.1], 0.02, hide, 4)
    return ring


def twisted_rope(p, pts, slot: str, radius: float = 0.035, step: float = 0.2, twist: float = 0.5):
    """绞皮缆：折线按 step 重采样，双瓣截面逐环缓扭（远看是粗缆，近看有绞纹）。"""
    pts = [Vector(q) for q in pts]
    path = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, round((b - a).length / step))
        path += [a.lerp(b, i / n) for i in range(1, n + 1)]
    prof = [(math.cos(t) * (1 + 0.3 * math.cos(2 * t)), math.sin(t) * (1 + 0.3 * math.cos(2 * t)))
            for t in (2 * math.pi * k / 6 for k in range(6))]
    ft.sweep(p, path, radius, slot, profile=prof, twist=twist)
    return path


def catenary(a, b, sag: float, steps: int = 10) -> list:
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / steps) - UP * sag * 4 * (i / steps) * (1 - i / steps) for i in range(steps + 1)]


def coil(p, center, slot: str, rng: random.Random, r_out: float = 0.34, r_in: float = 0.15, turns: float = 3.2,
         radius: float = 0.024, tail=None):
    """盘起的皮绳：平铺的螺旋（内圈略高），tail 给出甩出的绳头终点。"""
    c = Vector(center)
    n = int(turns * 7)
    phase = rng.uniform(0, 6.28)
    pts = []
    for i in range(n + 1):
        t = i / n
        a = phase + 2 * math.pi * turns * t
        r = r_out + (r_in - r_out) * t
        pts.append(c + Vector((math.cos(a) * r, math.sin(a) * r, radius + 0.035 * t)))
    if tail is not None:
        pts = [Vector(tail), pts[0].lerp(Vector(tail), 0.5) + UP * 0.01] + pts
    ft.sweep(p, pts, radius, slot, 4)


# ---------------------------------------------------------------------------
# 冰上路标桩、拴畜杆、号角
# ---------------------------------------------------------------------------

def marker_stake(p, foot, height: float, stone: str, hide: str, bone: str, rng: random.Random, lean=(0.07, 0.03)) -> Vector:
    """冰上路标桩：冻进冰里的浮木桩（略斜），脚下三块压石，顶端绑扎处挂一束经幡。返回 1 米高处的系绳点。"""
    f = Vector(foot)
    top = f + Vector((lean[0], lean[1], height))
    fa.pole(p, f - UP * 0.4, top, 0.065, 0.042, bone, rng, 0.03, segments=6, samples=2)
    for k in range(3):
        a = 2 * math.pi * k / 3 + rng.uniform(-0.4, 0.4)
        fk.cobble(p, f + Vector((math.cos(a) * 0.2, math.sin(a) * 0.2, 0.06)), (0.3, 0.24, 0.2), stone, rng, a)
    ft.lashing(p, top - UP * 0.15, top - f, 0.055, hide, 2, 0.03, 0.01, 6)
    fa.strips(p, top - UP * 0.12, 2, hide, rng, (0.55, 0.9), (0.08, 0.12), 0.04)
    return f.lerp(top, 1.0 / height)


def hitching_rail(p, posts, ground, height: float, stone: str, hide: str, bone: str, rng: random.Random, leads=()):
    """拴畜杆：叉顶浮木柱（脚下楔石）+ 一根连续横杆搁在叉口、皮绳绑扎；leads 为横杆上垂下皮缰的 y 坐标。"""
    tops = []
    for x, y in posts:
        g = ground(y)
        top = Vector((x + rng.uniform(-0.04, 0.04), y, g + height + 0.22))
        fa.pole(p, Vector((x, y, g - 0.45)), top, 0.1, 0.075, bone, rng, 0.02, segments=6, samples=2)
        fk.curved(p, [top - UP * 0.3, top + Vector((0.12, 0.03, 0.0)), top + Vector((0.2, 0.05, 0.2))], bone, 0.045, 0.02, 2, 5)
        for k in range(2):
            a = rng.uniform(0, 6.28)
            fk.cobble(p, Vector((x + math.cos(a) * 0.2, y + math.sin(a) * 0.2, g + 0.04)), (0.3, 0.24, 0.2), stone, rng, a)
        tops.append(Vector((x + 0.04, y, g + height + 0.07)))
    d0 = (tops[0] - tops[1]).normalized()
    d1 = (tops[-1] - tops[-2]).normalized()
    rail = fk.curved(p, [tops[0] + d0 * 0.3] + tops + [tops[-1] + d1 * 0.3], bone, 0.065, 0.055, 2, 6)
    for q in tops:
        ft.lashing(p, q, (0, 1, 0), 0.085, hide, 2, 0.03, 0.01, 6)
    for y in leads:
        q = min(rail, key=lambda v: abs(v.y - y))
        ft.sweep(p, [q - UP * 0.03, q + Vector((0.04, -0.06, -0.38)), q + Vector((0.1, -0.03, -0.72))], 0.014, hide, 4)
        dk.ring(p, q + Vector((0.11, -0.03, -0.8)), (0, 1, 0), 0.07, 0.016, hide, 8, 4)


def signal_horn(p, hang, bone: str, hide: str):
    """召渡号角：一只弯长角用皮绳吊在挂点下，口朝下斜。"""
    hang = Vector(hang)
    base = hang + Vector((0.05, -0.08, -0.42))
    fa.tusk(p, base, base + Vector((0.55, -0.1, -0.12)), Vector((0.0, -0.08, 0.18)), 0.075, 0.02, bone, 4, 6)
    ft.sweep(p, [hang, base + Vector((0.12, 0.0, 0.05))], 0.012, hide, 4)
    ft.sweep(p, [hang, base + Vector((0.42, -0.08, 0.06))], 0.012, hide, 4)


def stacked_cairn(p, center, radius: float, height: float, stone: str, rng: random.Random, course: float = 0.3,
                  lean=(0.1, 0.06)) -> Vector:
    """码砌石堆：低面数芯体 + 逐圈收小的扁平野石（一圈一层、错缝、石块大小与外凸参差，整体略斜），顶上一块压顶石，
    脚下几块滚落石。center 带底面 z；返回顶面中心。"""
    x, y, z0 = center
    ft.lathe(p, [(0.0, z0 - 0.35), (radius * 0.9, z0 - 0.35), (radius * 0.86, z0 + height * 0.3), (radius * 0.5, z0 + height * 0.85),
                 (0.0, z0 + height * 0.9)], stone, 8, center=(x + lean[0] * 0.4, y + lean[1] * 0.4, 0.0), soft=False)
    n = max(2, round(height / course))
    for k in range(n):
        t = k / n
        r = radius * (1.0 - 0.62 * t)
        cx, cy = x + lean[0] * t * t, y + lean[1] * t * t
        z = z0 - 0.05 + k * height / n
        count = max(3, round(2 * math.pi * r / 0.68))
        phase = rng.uniform(0, 6.28)
        for i in range(count):
            a = phase + 2 * math.pi * (i + rng.uniform(-0.15, 0.15)) / count
            ln = 2 * math.pi * r / count * rng.uniform(0.85, 1.25)
            rr = r - 0.12 + rng.uniform(-0.05, 0.07)
            fk.pillow(p, (cx + math.cos(a) * rr, cy + math.sin(a) * rr, z + course * 0.55 + rng.uniform(-0.03, 0.03)),
                      (ln, rng.uniform(0.34, 0.5), course * rng.uniform(1.0, 1.4)), stone, rng, a + math.pi / 2 + rng.uniform(-0.15, 0.15),
                      rng.uniform(-0.1, 0.1), rng.uniform(-0.16, 0.0), soft=rng.random() < 0.45)
    top = Vector((x + lean[0], y + lean[1], z0 + height))
    fk.pillow(p, top + UP * 0.06, (radius * 0.75, radius * 0.6, 0.2), stone, rng, rng.uniform(0, 3), 0.04, 0.03)
    for k in range(4):
        a = rng.uniform(0, 6.28)
        s = rng.uniform(0.3, 0.45)
        fk.cobble(p, (x + math.cos(a) * (radius + 0.25), y + math.sin(a) * (radius + 0.25), z0 + s * 0.2), (s * 1.3, s, s * 0.6), stone, rng, a)
    return top + UP * 0.1


def sled(p, m: Matrix, length: float, width: float, hide: str, bone: str, rng: random.Random):
    """骨橇（冬季过冰驮货）：两根前端上翘的骨滑板、短立柱、绑扎横杆与边杆，载皮卷与皮囊、盖皮压绳。m 为放置矩阵（局部 +X 前）。"""
    L, w = length, width / 2
    for side in (-1, 1):
        y = side * w
        fk.curved(p, [m @ Vector((-L / 2, y, 0.05)), m @ Vector((0.0, y, 0.045)), m @ Vector((L / 2 - 0.25, y, 0.06)),
                      m @ Vector((L / 2 + 0.05, y, 0.34))], bone, 0.05, 0.035, 2, 5)
        ft.sweep(p, [m @ Vector((-L / 2 + 0.05, y * 0.96, 0.33)), m @ Vector((L / 2 - 0.1, y * 0.96, 0.34))], 0.032, bone, 5)
        for x in (-L / 2 + 0.2, 0.0, L / 2 - 0.35):
            ft.tube(p, m @ Vector((x, y, 0.06)), m @ Vector((x, y * 0.97, 0.33)), 0.03, bone, 5)
    for x in (-L / 2 + 0.2, -L / 6, L / 6, L / 2 - 0.35):
        ft.tube(p, m @ Vector((x, -w - 0.06, 0.36)), m @ Vector((x, w + 0.06, 0.36)), 0.03, bone, 5)
    fk.bundle(p, m @ Vector((-L / 2 + 0.25, -w * 0.45, 0.58)), m @ Vector((L / 2 - 0.45, -w * 0.45, 0.58)), 0.2, hide, hide, rng)
    fk.bundle(p, m @ Vector((-L / 2 + 0.3, w * 0.45, 0.57)), m @ Vector((L / 2 - 0.6, w * 0.45, 0.57)), 0.19, hide, hide, rng)
    fk.bundle(p, m @ Vector((-L / 2 + 0.4, 0.0, 0.88)), m @ Vector((0.25, 0.02, 0.86)), 0.15, hide, hide, rng)
    for x in (-L / 4, L / 6):
        ft.rope(p, m @ Vector((x, -w - 0.06, 0.37)), m @ Vector((x + 0.08, w + 0.06, 0.37)), hide, 0.014, -0.7, 6, 4)
