"""根庭幼体池（flora-nursery-pool）：一口高出地面、被活根池缘托住的圆形温池，后半边罩着根拱苔棚。

核心职责：池身为苔覆的土缘（外坡入土），池唇是一圈三股编辫的活根并有板根外撑扎地；水面 z≈0.3 高出地面、远看即见；
          水上漂着带缺口的宽浮叶，半浸着发微光的种荚茧（细根丝系在池唇上），另有几只自根拱垂下的荚；
          后半边（+Y）一道三股编辫的主根拱跨过水面，四根扇肋自后池缘升起汇入拱顶，肋间铺苔、拱前垂苔帘与气根，
          拱顶托一盏发光根节；池缘后侧与两侧抽出蕨叶与卷芽；右前方池外一条守护者的根束凳。
交互契约：nursery_pool() 返回 kit_hd.finish_hd 的 (对象 bld.flora-nursery-pool, 附件)；材质槽 bark / moss / water / glow(bio-glow)；
          挂点 socket.steam.0（水面上）、work.0..2（前侧池外站位）、grub.0..2（浅水歇处，水面高度）、seat.0（凳面）。
约束与禁忌：占地 ≤ 14×12（z > −0.25）、埋深 ≤ 0.6、面数 ≤ 26000；前半边（−Y）敞开不遮挡；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_a_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

KEY = "flora-nursery-pool"
WATER_Z = 0.3
RIM_R = 5.15
ARCH_Y = 0.9


def arch_z(x: float) -> float:
    return 0.3 + 4.55 * max(0.0, 1 - (x / 5.0) ** 2) ** 0.62


def wobble(a: float) -> float:
    return 1.0 + 0.025 * math.sin(3 * a + 0.4) + 0.015 * math.sin(7 * a + 1.3)


def basin(p, bark: str, moss: str, water: str, rng: random.Random):
    """池身：苔覆土缘 + 编辫根唇 + 外撑板根；水面盘。"""
    prof = [(0.0, -0.55), (5.3, -0.55), (5.62, -0.25), (5.62, 0.1), (5.45, 0.42), (5.2, 0.55), (4.95, 0.46), (4.82, 0.2), (4.3, -0.25),
            (0.0, -0.38)]
    slots = [moss, moss, moss, moss, bark, bark, bark, moss, moss]
    ft.lathe(p, prof, slots, 48, warp=lambda a, i, r, z: (r * wobble(a), z))
    ft.lathe(p, [(0.0, WATER_Z - 0.05), (4.92, WATER_Z - 0.05), (4.92, WATER_Z), (0.0, WATER_Z)], water, 48,
             warp=lambda a, i, r, z: (r * wobble(a), z))
    fk.ring_braid(p, (0, 0, 0), lambda a: RIM_R * wobble(a), 0.56, bark, 3, 0.19, 0.22, 13, 88, 7, phase=0.3, knot=0.3)
    for k in range(11):
        a = 2 * math.pi * k / 11 + rng.uniform(-0.12, 0.12)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        side = Vector((-d.y, d.x, 0.0)) * rng.uniform(-0.35, 0.35)
        reach = min(6.4, 5.5 / max(0.2, abs(math.sin(a))))
        top = d * RIM_R * wobble(a) + UP * 0.42
        ft.root(p, [top, d * (RIM_R + 0.45) + UP * 0.1 + side * 0.4, d * reach + UP * -0.12 + side, d * (reach + 0.1) + UP * -0.42 + side],
                0.34, 0.13, bark, 3, 8, rng, 0.08, 0.9, flat=0.55)


def floaters(p, bark: str, moss: str, glow: str, rng: random.Random) -> list[Vector]:
    """浮叶（带缺口、边缘微翘）与半浸的发光种荚茧（细根丝系到池唇）。返回荚的位置。"""
    for x, y, r in ((-2.6, -1.8, 0.85), (-1.2, -3.3, 0.6), (1.9, -2.6, 0.75), (3.1, -0.6, 0.55), (-3.4, 0.6, 0.7), (0.4, -1.1, 0.5),
                    (2.2, 1.9, 0.65), (-1.0, 2.6, 0.6)):
        notch = rng.uniform(0, 2 * math.pi)

        def warp(a, i, rr, z, notch=notch):
            gap = abs(math.atan2(math.sin(a - notch), math.cos(a - notch)))
            return rr * (0.25 + 0.75 * min(1.0, gap / 0.35)), z + (0.03 * rr / r if i >= 2 else 0.0)

        ft.lathe(p, [(0.0, WATER_Z + 0.005), (r * 0.55, WATER_Z + 0.012), (r, WATER_Z + 0.02), (r * 0.98, WATER_Z + 0.045), (0.0, WATER_Z + 0.04)],
                 moss, 12, (x, y, 0.0), warp=warp)
    pods = []
    for x, y, rad in ((-1.4, -1.0, 0.36), (1.0, -2.0, 0.3), (2.6, 0.9, 0.34), (-2.2, 1.6, 0.28)):
        q = Vector((x, y, WATER_Z + 0.06))
        fk.bulb(p, q, rad, glow, 10, 1.35)
        a = math.atan2(y, x) + rng.uniform(-0.4, 0.4)
        rim = Vector((math.cos(a) * 4.98 * wobble(a), math.sin(a) * 4.98 * wobble(a), 0.5))
        start = q + (rim - q).normalized() * rad * 0.85
        side = Vector((-(rim - q).y, (rim - q).x, 0.0)).normalized() * rng.uniform(-0.3, 0.3)
        path = [start]
        for t in (0.25, 0.5, 0.75):
            m = start.lerp(rim, t) + side * math.sin(math.pi * t)
            path.append(Vector((m.x, m.y, WATER_Z + 0.015 if t < 0.8 else m.z)))
        path.append(rim)
        ft.sweep(p, ft.curve(path, 2), 0.028, bark, 4)
        pods.append(q)
    return pods


def canopy(p, bark: str, moss: str, glow: str, rng: random.Random) -> dict:
    """后半边根拱苔棚：三股主拱跨池、四根扇肋自后池缘升起汇入拱顶，肋间苔片，拱前苔帘与气根、垂荚，拱顶发光根节。"""
    ctrl = [Vector((x, ARCH_Y + 0.05 * abs(x), arch_z(x))) for x in (-5.05, -4.75, -3.7, -1.9, 0.0, 1.9, 3.7, 4.75, 5.05)]
    ctrl[0].z, ctrl[-1].z = -0.2, -0.2
    ft.braid(p, ctrl, bark, 3, lambda t: 0.26 - 0.08 * math.sin(math.pi * t), 0.24, 6.0, 4, 7, phase=0.7)
    arch_pts = ft.curve(ctrl, 4)
    ribs = []
    for deg in (38.0, 68.0, 112.0, 142.0):
        a = math.radians(deg)
        base = Vector((math.cos(a) * RIM_R * wobble(a), math.sin(a) * RIM_R * wobble(a), 0.35))
        xm = math.cos(a) * 3.3
        join = Vector((xm, ARCH_Y + 0.15, arch_z(xm) - 0.05))
        rib = [base, base * 0.97 + UP * 2.1, Vector((base.x * 0.86, base.y * 0.75, 3.7)), Vector((xm * 1.05, 2.4, arch_z(xm) + 0.35)), join]
        ft.braid(p, rib, bark, 2, lambda t: 0.19 - 0.05 * t, 0.16, 3.0, 4, 6, phase=deg)
        ribs.append(ft.curve(rib, 4))
        foot = Vector((base.x, base.y, 0.0)) * 1.05
        ft.root(p, [base + UP * 0.2, foot * 1.05 + UP * 0.05, foot * 1.08 + UP * -0.4], 0.28, 0.1, bark, 3, 6, rng, 0.05, 0.9, flat=0.65)
    # 苔：沿肋根与拱顶长成一串串苔垫，个别肋间搭一块不规则苔桥并垂下苔须（不是整片篷布）。
    for j, rib in enumerate(ribs):
        for i in range(5, len(rib) - 2, 3):
            q = rib[i]
            fk.cushion(p, q + UP * 0.2, rng.uniform(0.35, 0.6), rng.uniform(0.28, 0.4), 0.14, moss, rng, rng.uniform(0, 3), 12)
            if rng.random() < 0.4:
                fk.beard(p, q - UP * 0.15, rng.uniform(0.5, 1.2), moss, rng, rng.uniform(0.08, 0.14), (0.0, -0.2))
    for ra, rb, i in ((ribs[0], ribs[1], 9), (ribs[2], ribs[3], 11), (ribs[1], ribs[2], 14)):
        rows = []
        for di in (-1, 0, 1):
            row = []
            for c in range(4):
                u = 0.12 + 0.76 * c / 3
                q = ra[i + di].lerp(rb[i + di], u)
                row.append(q + UP * (0.22 + 0.12 * math.sin(math.pi * u) + 0.08 * math.sin(c * 2.3 + di)))
            rows.append(row)
        ft.panel(p, rows, 0.12, moss)
        mid = ra[i].lerp(rb[i], 0.5)
        for k in range(3):
            fk.beard(p, mid + Vector(((k - 1) * 0.3, 0, 0.05)), rng.uniform(0.5, 1.1), moss, rng, 0.1, (0.0, -0.2))
    for i in range(14):
        t = 0.14 + 0.72 * i / 13
        q = arch_pts[int(t * (len(arch_pts) - 1))]
        if i % 3 == 1:
            drop = q.z - WATER_Z
            ctrl = [q - UP * 0.15]
            for t in (0.25, 0.5, 0.75):
                ctrl.append(q - UP * drop * t + Vector((0.18 * math.sin(t * 9 + i), -0.1 - 0.15 * t, 0.0)))
            ctrl.append(Vector((q.x + rng.uniform(-0.2, 0.2), q.y - 0.3, WATER_Z - 0.05)))
            ft.root(p, ctrl, 0.055, 0.025, bark, 2, 4)
        else:
            fk.beard(p, q - UP * 0.2 + Vector((0, -0.05, 0)), rng.uniform(0.6, 1.6) * (1.2 if 0.3 < t < 0.7 else 0.8), moss, rng, rng.uniform(0.1, 0.18),
                     (0.0, -0.2))
    hanging = []
    for x in (-2.4, 1.4, 3.1):
        q = Vector((x, ARCH_Y + 0.05 * abs(x), arch_z(x) - 0.22))
        hanging.append(fk.pod(p, q, 0.6, 0.22, glow, bark, rng, rng.uniform(0.6, 1.1)))
    crest = Vector((0.0, ARCH_Y, arch_z(0.0) + 0.55))
    fk.bulb(p, crest, 0.3, glow, 10, 1.1)
    fk.cradle(p, crest, 0.3, bark, rng, 4, 0.55, 0.07)
    for x, side in ((-2.8, 1), (2.6, -1), (0.6, 1)):
        q = Vector((x, ARCH_Y + 0.2, arch_z(x) + 0.25))
        fk.cushion(p, q, 0.6, 0.45, 0.18, moss, rng, 0.2 * side)
    return {"lamp": crest, "hanging": hanging}


def greenery(p, bark: str, moss: str, rng: random.Random):
    """池缘后侧与两侧抽出的蕨叶与卷芽、苔垫、小菌。"""
    for deg in (20.0, 52.0, 88.0, 125.0, 160.0, 196.0, -12.0):
        a = math.radians(deg + rng.uniform(-6, 6))
        base = Vector((math.cos(a) * 5.45, math.sin(a) * 5.45, 0.35))
        out = Vector((math.cos(a), math.sin(a), 0.0))
        length = rng.uniform(2.2, 3.0)
        tip = base + out * 0.45 + UP * length * 0.6
        if abs(tip.y) > 5.6:
            tip.y = math.copysign(5.6, tip.y)
        mid = base.lerp(tip, 0.5) + UP * length * 0.25
        fk.frond(p, [base, mid, tip, tip + out * 0.08 + UP * -0.45], rng.uniform(0.8, 1.05), moss, bark, 3, 5, 0.04, 0.3, 0.22, 0.05)
    for deg in (35.0, 102.0, 175.0):
        a = math.radians(deg)
        fk.fiddlehead(p, Vector((math.cos(a) * 5.35, math.sin(a) * 5.35, 0.4)), a + math.pi, rng.uniform(1.0, 1.4), 0.22, moss, 0.06, 1.3, 0.15)
    for deg in (-60.0, -100.0, -140.0, 0.0, 200.0):
        a = math.radians(deg)
        fk.cushion(p, Vector((math.cos(a) * 5.3, math.sin(a) * 5.3, 0.58)), rng.uniform(0.35, 0.55), 0.3, 0.12, moss, rng, a)


def nursery_pool():
    s = fk.slots(KEY, "bark", "moss", "water", "glow")
    bark, moss, water, glow = s
    p = fk.piece(KEY, s)
    rng = random.Random(9404)
    basin(p, bark, moss, water, rng)
    pods = floaters(p, bark, moss, glow, rng)
    top = canopy(p, bark, moss, glow, rng)
    greenery(p, bark, moss, rng)
    seat = fk.root_bench(p, (3.75, -5.05, 0.0), (5.9, -3.05, 0.0), bark, moss, rng, bow=-0.25)
    p.socket("socket.seat.0", seat - UP * 0.01)
    p.socket("socket.steam.0", (0.0, -0.8, WATER_Z + 0.05))
    for i, deg in enumerate((-110.0, -72.0, -150.0)):
        a = math.radians(deg)
        p.socket(f"socket.work.{i}", (math.cos(a) * 6.0, math.sin(a) * 5.85, 0.0))
    for i, q in enumerate(pods[:3]):
        p.socket(f"socket.grub.{i}", (q.x + 0.55, q.y - 0.35, WATER_Z))
    return hd.finish_hd(p, bevel=0.0, ground_z=0.0, rust_height=0.8)
