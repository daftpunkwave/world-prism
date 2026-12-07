"""中继炉（HD 地标）的分部构件：八角台基与四向台阶、炉座鼓楼、天线桅与天线环、输热干管。

核心职责：台基（两级八角石座、四向台阶、系链石墩）；炉座（八面石墙、转角阶梯扶壁、南面炉口格栅、三面检修门、
          斜面仪表盘与通风格）；三腿格构天线桅（两道天线环、垂挂偶极子、馈线、顶灯）；
          四束输热干管（出墙法兰、管架、伸缩弯、落地阀井）。
交互契约：由 buildings_hd_relay.relay_furnace() 调用；Blender 局部坐标（−Y 为南、炉口方向）；槽位 wall（石）、trim（铜）、
          rad（散热片，发热光）、ant（天线，随信号闪烁）由调用方传入；ant 槽只放天线本体与顶灯。
约束与禁忌：保持舞台布局依赖的锚点（蒸汽口半径 3.6 米、高 30.4 米；顶灯 49 米；炉口朝南）；无文字；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from frontier_kit import UP, Piece

OCT = math.pi / 8  # 八角形旋转 22.5°，使平面朝向 ±X/±Y


def octagon(apothem: float) -> list[tuple[float, float]]:
    """平面朝向 ±X/±Y 与四个斜向的正八边形顶点（逆时针）；apothem 为边心距。"""
    r = apothem / math.cos(OCT)
    return [(math.cos(OCT + k * math.pi / 4 - math.pi / 4) * r, math.sin(OCT + k * math.pi / 4 - math.pi / 4) * r) for k in range(8)]


def face_normal_angle(k: int) -> float:
    """octagon() 第 k 条边（顶点 k→k+1）的外法线方位角。"""
    return k * math.pi / 4


def plinth(p: Piece, z1: float, z2: float, r1: float, r2: float, rng: random.Random):
    """两级八角台基 + 勒脚与压檐 + 四向台阶 + 外沿系链石墩。返回顶面高度。"""
    wall, trim = p.wall, p.trim
    for apothem, za, zb in ((r1, 0.0, z1), (r2, z1, z2)):
        outline = octagon(apothem)
        p.builder.prism(outline, za, zb, wall, cap_top=True, cap_bottom=False)
        hd.band(p, outline, [(-0.05, 0.0), (0.14, 0.0), (0.14, 0.1), (0.22, 0.14), (0.22, 0.24), (-0.05, 0.24)], wall, z=zb - 0.24)
        hd.band(p, outline, hd.plinth_profile(0.22, 0.12), wall, z=za)
    steps = 6
    rise = z2 / steps
    for k in range(4):
        yaw = k * math.pi / 2
        out = Vector((math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2), 0))
        origin = out * (r2 + steps * 0.42)
        hd.stairs(p, tuple(origin), yaw, 5.2 if k == 0 else 3.4, steps, rise, 0.42, wall)
    # 外沿系链石墩：16 个，两墩之间垂一段铜链（广场与炉区的分界）。
    posts = []
    for k in range(16):
        a = 2 * math.pi * (k + 0.5) / 16
        if any(abs(((a - s + math.pi) % (2 * math.pi)) - math.pi) < 0.32 for s in (-math.pi / 2, 0.0, math.pi / 2, math.pi)):
            posts.append(None)
            continue
        q = Vector((math.cos(a) * (r1 - 0.45), math.sin(a) * (r1 - 0.45), z1))
        ft.lathe(p, [(0.0, 0.0), (0.24, 0.0), (0.22, 0.55), (0.26, 0.62), (0.16, 0.78), (0.0, 0.82)], wall, 8, center=tuple(q), soft=True)
        posts.append(q + Vector((0, 0, 0.6)))
    for a, b in zip(posts, posts[1:] + posts[:1]):
        if a is not None and b is not None:
            ft.rope(p, a, b, trim, 0.025, 0.22, 8, 4)
    return z2


def drum(p: Piece, z0: float, height: float, apothem: float, rad: str, rng: random.Random):
    """炉座：八面石墙（南炉口、东西北检修门、斜面盲窗与仪表）、阶梯扶壁、檐口。返回顶面高度。"""
    wall, trim = p.wall, p.trim
    pts = octagon(apothem)
    side = (Vector(pts[1]) - Vector(pts[0])).length
    for k in range(8):
        a, b = pts[k], pts[(k + 1) % 8]
        ang = face_normal_angle(k)
        if k == 6:
            arches = [hd.Arch(side / 2, 3.4, 0.0, 3.0, kind="open", voussoirs=13)]
        elif k in (0, 2, 4):
            arches = [hd.Arch(side / 2, 1.5, 0.0, 2.3, kind="door", voussoirs=9)]
        else:
            arches = [hd.Arch(side / 2, 1.6, 2.2, 2.4, kind="blind", voussoirs=9)]
        m = hd.arched_wall(p, a, b, z0, height, 0.9, arches)
        if k == 6:
            _furnace_mouth(p, m, side, rad)
        elif k in (1, 3, 5, 7):
            _gauge(p, m @ Matrix.Translation((side / 2, 0.0, 3.4)), 0.62, trim, rng)
            fx.louver(p, m @ Matrix.Translation((0, 0.02, 0)), side / 2, 1.2, 1.4, 0.7, rad)
        else:
            fx.wall_lamp(p, m, side / 2 + 1.25, 2.9, trim)
        _ = ang
    # 转角阶梯扶壁：三级收分，顶面泄水斜坡。
    r = apothem / math.cos(OCT)
    for k in range(8):
        a = OCT + k * math.pi / 4 - math.pi / 4
        rot = Matrix.Rotation(a, 4, "Z")
        for i, (h, out, w) in enumerate(((height * 0.95, 0.55, 1.2), (height * 0.62, 1.05, 1.05), (height * 0.3, 1.5, 0.9))):
            c = Vector((math.cos(a) * (r + out / 2 - 0.2), math.sin(a) * (r + out / 2 - 0.2), z0 + h / 2))
            hd.oblock(p, Matrix.Translation(c) @ rot, (0, 0, 0), (out + 0.4, w, h), wall)
            hd.oblock(p, Matrix.Translation(c + Vector((0, 0, h / 2))) @ rot @ Matrix.Rotation(0.35, 4, "Y"), (0, 0, 0), (out + 0.5, w + 0.1, 0.16), wall)
    top = z0 + height
    hd.band(p, pts, hd.string_profile(0.26, 0.14), wall, z=z0 + 4.9)
    hd.band(p, pts, hd.cornice_profile(0.7, 0.5), wall, z=top - 0.7)
    return top


def _furnace_mouth(p: Piece, m: Matrix, side: float, rad: str):
    """南面炉口：拱洞内退的发热炉门（散热片槽）+ 铜格栅 + 两侧铜铰与锁杆 + 门前铁砧板。"""
    x = side / 2
    hd.oblock(p, m, (x, -0.75, 2.2), (3.3, 0.1, 4.4), rad)
    hd.prism(p, m, [(x - 1.7, 3.0), (x + 1.7, 3.0)] + [(x + 1.7 * math.cos(t), 3.0 + 1.7 * math.sin(t)) for t in
                                                     (math.pi * k / 12 for k in range(13))], -0.8, -0.7, rad)
    for k in range(9):
        xx = x - 1.5 + k * 0.375
        top = 3.0 + math.sqrt(max(0.0, 1.7 ** 2 - (xx - x) ** 2)) - 0.08
        hd.oblock(p, m, (xx, -0.42, top / 2), (0.08, 0.1, top), p.trim)
    for z in (0.8, 1.8, 2.8):
        hd.oblock(p, m, (x, -0.42, z), (3.3, 0.12, 0.1), p.trim)
    for sx in (-1, 1):
        for z in (0.9, 2.6):
            hd.oblock(p, m, (x + sx * 1.75, -0.2, z), (0.5, 0.35, 0.22), p.trim)
    hd.oblock(p, m, (x, 0.9, 0.04), (4.4, 1.6, 0.08), p.trim)


def _gauge(p: Piece, m: Matrix, radius: float, slot: str, rng: random.Random):
    """墙面大表盘（墙面坐标系，原点在表心）：石托 + 铜表壳 + 刻度 + 指针 + 玻璃罩。"""
    fm = m @ Matrix.Rotation(-math.pi / 2, 4, "X")
    ft.lathe(p, [(0.0, 0.0), (radius + 0.12, 0.0), (radius + 0.12, 0.14), (radius, 0.18), (0.0, 0.16)], slot, 24, matrix=fm, soft=True)
    for k in range(11):
        a = math.radians(-135 + 27 * k)
        hd.oblock(p, fm @ Matrix.Rotation(a, 4, "Z"), (0, radius * 0.78, 0.19), (0.04, 0.14, 0.03), slot, facet=True)
    a = math.radians(rng.uniform(-100, 60))
    hd.oblock(p, fm @ Matrix.Rotation(a, 4, "Z"), (0, radius * 0.35, 0.21), (0.05, radius * 0.75, 0.03), slot, facet=True)
    before = set(p.bm.faces)
    ft.lathe(p, [(0.0, 0.2), (radius * 0.95, 0.2), (0.0, 0.26)], slot, 16, matrix=fm, soft=True)
    p.mark_glass([f for f in p.bm.faces if f not in before])


def antenna(p: Piece, z0: float, z1: float, top: float, ant: str, trim: str, rng: random.Random):
    """三腿格构天线桅 + 两道天线环（辐条、垂挂偶极子与瓷瓶）+ 馈线 + 顶杆与顶灯。返回天线环高度。"""
    levels = fx.lattice(p, (0, 0), z0, z1, 2.6, 0.5, ant, legs=3, panels=5, leg_radius=0.16, brace_radius=0.06, phase=math.pi / 2)
    for z, rr in levels[1:-1]:
        hd.oblock(p, Matrix.Translation((0, 0, z)), (0, 0, 0), (rr * 0.9, rr * 0.9, 0.06), ant, facet=True)
    ft.tube(p, (0, 0, z1), (0, 0, top - 0.4), 0.14, ant, 8, soft=True, radius_end=0.08)
    ft.lathe(p, [(0.0, top - 0.5), (0.22, top - 0.45), (0.24, top - 0.2), (0.16, top), (0.0, top + 0.1)], ant, 12, soft=True)
    rings = []
    for z, radius, drops, tube_r in ((33.0, 6.5, 20, 0.22), (40.5, 3.2, 10, 0.14)):
        dk.ring(p, (0, 0, z), (0, 0, 1), radius, tube_r, ant, 48 if radius > 5 else 32, 8)
        r_in = 2.6 + (0.5 - 2.6) * (z - z0) / (z1 - z0)
        for c in range(6):
            a = 2 * math.pi * c / 6
            ft.tube(p, (math.cos(a) * r_in, math.sin(a) * r_in, z), (math.cos(a) * radius, math.sin(a) * radius, z), 0.08, ant, 6, soft=False)
            ft.tube(p, (math.cos(a) * r_in, math.sin(a) * r_in, z + 2.2), (math.cos(a) * radius * 0.92, math.sin(a) * radius * 0.92, z + 0.1),
                    0.03, ant, 4, soft=False)
        for d in range(drops):
            a = 2 * math.pi * (d + 0.5) / drops
            q = Vector((math.cos(a) * radius, math.sin(a) * radius, z - tube_r))
            ft.lathe(p, [(0.0, -0.02), (0.07, -0.02), (0.09, -0.12), (0.06, -0.2), (0.09, -0.28), (0.0, -0.36)], trim, 6, center=tuple(q), soft=True)
            ft.tube(p, q - Vector((0, 0, 0.36)), q - Vector((0, 0, 1.8 if radius > 5 else 1.2)), 0.03, ant, 4, soft=False)
        rings.append(z)
    # 馈线：自大环沿桅腿下到炉顶。
    for c in range(3):
        a = 2 * math.pi * c / 3 + math.pi / 2 + 0.25
        path = [Vector((math.cos(a) * 6.3, math.sin(a) * 6.3, 33.0)), Vector((math.cos(a) * 3.0, math.sin(a) * 3.0, 31.0)),
                Vector((math.cos(a) * 2.3, math.sin(a) * 2.3, z0 + 0.3))]
        ft.sweep(p, ft.curve(path, 4), 0.045, trim, 5, soft=True)
    return rings


def heat_main(p: Piece, angle: float, z_out: float, r_wall: float, slot: str, wall: str, rng: random.Random):
    """一束输热干管（三根）：出墙法兰 → 架空段（门形管架）→ 伸缩弯 → 落地 → 阀井。"""
    out = Vector((math.cos(angle), math.sin(angle), 0))
    side = Vector((-out.y, out.x, 0))
    for lane in (-0.75, 0.0, 0.75):
        lift = 0.0 if lane else 0.25
        pts = [out * (r_wall - 0.2) + side * lane + Vector((0, 0, z_out + lift)),
               out * 12.2 + side * lane + Vector((0, 0, z_out + lift)),
               out * 13.2 + side * (lane + 1.2) + Vector((0, 0, z_out + lift)),
               out * 14.6 + side * (lane + 1.2) + Vector((0, 0, z_out + lift)),
               out * 15.6 + side * lane + Vector((0, 0, z_out + lift)),
               out * 16.6 + side * lane + Vector((0, 0, 0.55)),
               out * 19.6 + side * lane + Vector((0, 0, 0.55))]
        fx.pipe(p, pts, 0.3, slot, bend=0.7, flange_every=2.6, segments=12)
    for r, shift in ((10.8, 0.0), (13.9, 1.2)):
        c = out * r + side * shift
        for sx in (-1, 1):
            q = c + side * (sx * 1.55)
            hd.oblock(p, Matrix.Translation((q.x, q.y, (z_out - 0.35) / 2)) @ Matrix.Rotation(angle, 4, "Z"), (0, 0, 0),
                      (0.32, 0.32, z_out - 0.35), wall)
        hd.oblock(p, Matrix.Translation((c.x, c.y, z_out - 0.42)) @ Matrix.Rotation(angle, 4, "Z"), (0, 0, 0), (0.5, 3.6, 0.28), wall)
    pit = out * 20.0
    hd.oblock(p, Matrix.Translation((pit.x, pit.y, 0.3)) @ Matrix.Rotation(angle, 4, "Z"), (0, 0, 0), (1.4, 3.0, 0.6), wall)
    fx.valve(p, pit + Vector((0, 0, 0.75)) + side * 0.0, (0, 0, 1), 0.22, slot)
