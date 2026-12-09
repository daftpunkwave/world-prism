"""根庭深根井（flora-deep-well，重建）：冒白汽的地热竖井 + 护井根笼 + 奶白矿壳梯田温池 + 育幼荚。

核心职责：井口坐在一座奶白矿壳丘顶（钙华状，向前 −Y 拉长并层层跌落），竖井内径约 4.5 米、暗色井壁下探到 z −3.0，
          井口一圈三股编辫的愈合根箍，两架根梯贴井壁下到井底；五根巨根自丘脚抓地升起、螺旋着向内弯拢到约 13.5 米，
          像一只护住井口的手（指尖垂下细根探入井中），指间有下垂的蹼根，另有五根细指根；六个分瓣的矿壳温池沿丘坡
          阶梯跌落（池唇呈波状钙华坝，水面各在其高度），池中半浸着发微光的育幼荚并以细根系在池唇上；三股记账根管从
          根脚铺到池边；背阴的北侧（+Y）根上长层孔菌、丘上生小菌簇。
交互契约：deep_well() 返回 kit_hd.finish_hd 的 (对象 bld.flora-deep-well, 附件)；材质槽 bark / mineral / water / glow(bio-glow)；
          井口中心 socket.steam.0，池面 steam.1..2，发光荚 glow.0..1，守护者池边站位 work.0..3，幼体歇处 grub.0..2。
          地形在井内（r < 2.3）须压到 z −0.5 以下或隐藏，否则会封住井口。
约束与禁忌：占地 ≤ 26×26（z > −0.25）、埋深 ≤ 3.0、面数 ≤ 60000；无苔槽（北侧以菌与根表现背阴）；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_a_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

KEY = "flora-deep-well"
SHAFT_R = 2.25
TOP = 2.0
MOUTH_Z = TOP + 0.08
# 温池：(x, y, 半径, 水面 z, 波相)；自井口向前（−Y）四级跌落，两侧各一池。
POOLS = ((0.0, -4.4, 1.45, 1.62, 0.3), (-3.0, -6.6, 1.75, 1.1, 1.7), (3.2, -7.0, 1.8, 0.82, 2.9), (0.0, -10.0, 2.0, 0.32, 4.1),
         (6.8, -1.2, 1.6, 1.0, 5.3), (-6.5, -1.1, 1.4, 1.05, 0.9))
CAGE = (90.0, 28.0, 152.0, 228.0, 312.0)
SLENDER = (20.0, 59.0, 121.0, 160.0)


def stretch(a: float) -> float:
    return 1.0 + 0.15 * max(0.0, -math.sin(a)) - 0.05 * max(0.0, math.sin(a))


def lobe(a: float, ph: float) -> float:
    return 1.0 + 0.1 * math.sin(3 * a + ph) + 0.05 * math.sin(5 * a + 2 * ph)


def base_h(x: float, y: float) -> float:
    r = math.hypot(x, y)
    re = r / stretch(math.atan2(y, x))
    if re <= 3.0:
        h = TOP
    elif re <= 11.2:
        t = (re - 3.0) / 8.2
        h = TOP - (TOP + 0.25) * (1 - (1 - t) ** 1.6)
    else:
        h = -0.25 - 0.5 * (re - 11.2)
    return h + 0.05 * math.sin(1.7 * x + 0.3 * y) * math.cos(1.3 * y - 0.5 * x)


def mound_h(x: float, y: float) -> float:
    """矿壳丘高度：基础丘形 + 每个池子处挖出台阶（池内压到水面以下，池外以 0.9 的坡度回升成台坎）。"""
    h = base_h(x, y)
    for px, py, rad, w, ph in POOLS:
        d = math.hypot(x - px, y - py)
        edge = rad * lobe(math.atan2(y - py, x - px), ph)
        h = min(h, w - 0.25 + max(0.0, d - edge) * 0.9)
    return h


def on_mound(x: float, y: float, lift: float = 0.0) -> Vector:
    return Vector((x, y, mound_h(x, y) + lift))


def mound(p, mineral: str):
    rows = []
    for i in range(18):
        r = 12.2 - (12.2 - 2.4) * (i / 17) ** 0.9
        rows.append([on_mound(math.cos(2 * math.pi * c / 72) * r, math.sin(2 * math.pi * c / 72) * r) for c in range(72)])
    ft.panel(p, rows, 0.3, mineral, closed_u=True)


def shaft(p, bark: str, mineral: str, rng: random.Random):
    """竖井：暗色树皮井壁（内径 2.25、底 z −2.9）、矿壳井唇；井口三股根箍；两架贴壁根梯。"""
    prof = [(0.0, -2.98), (2.8, -2.98), (2.8, TOP - 0.4), (2.62, TOP), (2.42, MOUTH_Z), (SHAFT_R, TOP - 0.05), (2.2, 0.6), (2.12, -2.0),
            (1.9, -2.86), (0.0, -2.9)]
    slots = [bark, bark, mineral, mineral, mineral, bark, bark, bark, bark]
    ft.lathe(p, prof, slots, 40, warp=lambda a, i, r, z: (r * (1 + 0.015 * math.sin(7 * a + i)), z))
    fk.ring_braid(p, (0, 0, 0), 2.62, MOUTH_Z + 0.12, bark, 3, 0.22, 0.26, 9, 80, 7, phase=0.6, knot=0.3)
    for deg in (15.0, 70.0, 125.0, 175.0, -40.0, -140.0):
        a = math.radians(deg)
        pts = [fk.polar(a, 2.7, MOUTH_Z + 0.1)]
        for r, lift in ((3.4, 0.1), (4.1, -0.15), (4.6, -0.9)):
            q = fk.polar(a + 0.05 * r, r)
            pts.append(Vector((q.x, q.y, mound_h(q.x, q.y) + lift)))
        fk.flare(p, pts, 0.26, 0.12, bark, rng, 0.7, 3, 7)
    for a0 in (math.radians(300), math.radians(125)):
        for side in (-1, 1):
            a = a0 + side * 0.13
            path = [fk.polar(a + 0.02 * math.sin(z * 2), 2.02 - 0.03 * (1.6 - z) / 4.4, z) for z in (1.75, 1.0, 0.0, -1.0, -2.0, -2.85)]
            path[0] = fk.polar(a, 2.5, 1.75)
            ft.root(p, path, 0.08, 0.06, bark, 2, 5)
        for z in [1.1 - 0.42 * i for i in range(9)]:
            ft.tube(p, fk.polar(a0 - 0.14, 2.0, z), fk.polar(a0 + 0.14, 2.0, z + rng.uniform(-0.03, 0.03)), 0.04, bark, 5)


def cage(p, bark: str, mineral: str, rng: random.Random) -> list:
    """护井根笼：五根巨根抓地升起、螺旋内弯到约 13.5 米（指尖垂细根入井）；指间蹼根；五根细指根。返回各巨根中心线。"""
    paths = []
    prof = ((9.6, -0.8), (9.75, 2.6), (9.1, 6.4), (7.3, 10.0), (4.8, 12.5), (2.4, 13.45), (0.95, 13.1), (0.5, 12.2), (0.85, 11.4))
    for k, deg in enumerate(CAGE):
        a0 = math.radians(deg)
        ctrl = [fk.polar(a0 + 0.38 * (i / 8) ** 1.3, r, z) for i, (r, z) in enumerate(prof)]
        ft.braid(p, ctrl, bark, 2, lambda t: 0.58 - 0.45 * t, 0.44, 2.5, 4, 8, phase=k)
        center = ft.curve(ctrl, 4)
        paths.append(center)
        _, _, ns, bs = ft.frames(center)
        for j, (i0, i1) in enumerate(((2, 16), (9, 24))):
            twine = [center[i] + (ns[i] * math.cos(th) + bs[i] * math.sin(th)) * 0.62
                     for i, th in ((i, k + j * 2.5 + 1.8 * 2 * math.pi * (i - i0) / (i1 - i0)) for i in range(i0, i1 + 1))]
            ft.sweep(p, ft.curve(twine, 2), 0.075, bark, 5)
        foot = center[2]
        for da in (-0.3, -0.12, 0.12, 0.3):
            reach = rng.uniform(10.6, 11.9)
            end = fk.polar(a0 + da, reach, 0.0)
            if any(math.hypot(end.x - px, end.y - py) < rad * 1.2 + 0.7 for px, py, rad, _, _ in POOLS):
                continue
            mid = fk.polar(a0 + da * 0.6, (9.6 + reach) / 2, 0.0)
            ft.root(p, [foot + UP * 0.6, Vector((mid.x, mid.y, mound_h(mid.x, mid.y) + 0.2)),
                        Vector((end.x, end.y, mound_h(end.x, end.y) - 0.35)), Vector((end.x * 1.05, end.y * 1.05, mound_h(end.x, end.y) - 1.4))],
                    0.5, 0.1, bark, 3, 8, rng, 0.06, 0.9, flat=0.6)
        tip = center[-1]
        ft.root(p, [tip, tip + Vector((0.1, 0.05, -3.5)), Vector((tip.x * 0.8, tip.y * 0.8, 4.0)), Vector((tip.x * 0.9, tip.y * 0.9, -1.4))],
                0.06, 0.03, bark, 3, 4, rng, 0.1)
    # 指间蹼根：后侧与两侧三个指缝各一根深垂的连根（前方指缝留空，看得见井口与池）。
    for k, za in ((0, 7.4), (1, 9.0), (2, 8.2)):
        a, b = paths[CAGE.index((28.0, 90.0, 152.0)[k])], paths[CAGE.index((90.0, 152.0, 228.0)[k])]
        ia = min(range(len(a)), key=lambda i: abs(a[i].z - za))
        ib = min(range(len(b)), key=lambda i: abs(b[i].z - za - 1.2))
        mid = (a[ia] + b[ib]) / 2
        mid = Vector((mid.x * 0.97, mid.y * 0.97, mid.z - 1.8))
        knot = a[ia].lerp(mid, 0.55) + Vector((0, 0, -0.25))
        ft.root(p, [a[ia], knot, mid, b[ib].lerp(mid, 0.5) + Vector((0, 0, -0.1)), b[ib]], 0.17, 0.12, bark, 3, 6, rng, 0.08)
    for deg in SLENDER:
        a0 = math.radians(deg)
        base = fk.polar(a0, 5.2)
        ctrl = [Vector((base.x, base.y, mound_h(base.x, base.y) - 0.6)), fk.polar(a0 + 0.08, 5.0, TOP + 2.0), fk.polar(a0 + 0.18, 4.4, TOP + 4.8),
                fk.polar(a0 + 0.3, 3.4, TOP + 6.4), fk.polar(a0 + 0.4, 2.5, TOP + 6.5), fk.polar(a0 + 0.46, 2.2, TOP + 5.6)]
        ft.root(p, ctrl, 0.3, 0.07, bark, 4, 7, rng, 0.06)
    return paths


def basin(p, px: float, py: float, rad: float, w: float, ph: float, mineral: str, water: str):
    """分瓣矿壳池：外壁自丘内升起，波状钙华唇，内壁收到池底；水面盘略低于池唇。"""
    prof = [(0.0, w - 1.2), (1.3, w - 1.2), (1.18, w - 0.5), (1.1, w - 0.1), (1.06, w + 0.08), (1.02, w + 0.12), (0.97, w + 0.06),
            (0.93, w - 0.12), (0.7, w - 0.4), (0.0, w - 0.45)]

    def warp(a, i, r, z):
        return r * lobe(a, ph), z + (0.035 * math.sin(9 * a + ph) if 3 <= i <= 6 else 0.0)

    ft.lathe(p, [(r * rad, z) for r, z in prof], mineral, 36, (px, py, 0.0), warp=warp)
    ft.lathe(p, [(0.0, w - 0.05), (0.97 * rad, w - 0.05), (0.97 * rad, w), (0.0, w)], water, 36, (px, py, 0.0),
             warp=lambda a, i, r, z: (r * lobe(a, ph), z))


def rim_point(pool, ang: float, k: float = 1.0) -> Vector:
    px, py, rad, w, ph = pool
    r = rad * lobe(ang, ph) * k
    return Vector((px + math.cos(ang) * r, py + math.sin(ang) * r, w))


def spill(p, upper, target, water: str, mineral: str):
    """溢流：上池池唇的一道缺口流下的薄水舌，底下垫一条奶白流石舌；target 为下池或丘坡上的落点 (x, y, z)。"""
    ux, uy = upper[0], upper[1]
    if len(target) == 5:
        tx, ty = target[0], target[1]
        end = rim_point(target, math.atan2(uy - ty, ux - tx), 0.8)
        end.z = target[3] + 0.01
    else:
        end = Vector(target)
        tx, ty = end.x, end.y
    start = rim_point(upper, math.atan2(ty - uy, tx - ux), 0.98)
    start.z = upper[3] + 0.05
    pts = []
    for i in range(7):
        t = i / 6
        q = start.lerp(end, t)
        z = max(mound_h(q.x, q.y) + 0.06, end.z) if 0 < i < 6 else q.z
        pts.append(Vector((q.x, q.y, min(z, start.z))))
    rect = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    fk.psweep(p, pts, [(0.025, 0.32 + 0.1 * math.sin(math.pi * i / 6)) for i in range(7)], water, profile=rect)
    fk.psweep(p, [q - UP * 0.09 for q in pts], [(0.08, 0.5 + 0.12 * math.sin(math.pi * i / 6)) for i in range(7)], mineral, 6)


def pools(p, s, rng: random.Random) -> list[dict]:
    bark, mineral, water, glow = s
    out = []
    for upper, target in ((0, 1), (0, 2), (1, 3), (2, 3)):
        spill(p, POOLS[upper], POOLS[target], water, mineral)
    for upper, (dx, dy) in ((4, (3.0, -1.6)), (5, (-3.0, -1.4)), (3, (0.4, -2.6))):
        px, py = POOLS[upper][0] + dx, POOLS[upper][1] + dy
        spill(p, POOLS[upper], (px, py, mound_h(px, py) + 0.04), water, mineral)
    for idx, (px, py, rad, w, ph) in enumerate(POOLS):
        basin(p, px, py, rad, w, ph, mineral, water)
        pods = []
        for j in range(2 if rad > 1.7 else 1):
            a = rng.uniform(0, 2 * math.pi)
            d = rad * rng.uniform(0.25, 0.5)
            q = Vector((px + math.cos(a) * d, py + math.sin(a) * d, w + 0.04))
            radius = rng.uniform(0.26, 0.34)
            fk.bulb(p, q, radius, glow, 10, 1.3)
            rim_a = a + rng.uniform(-0.6, 0.6)
            rim = Vector((px + math.cos(rim_a) * rad * lobe(rim_a, ph) * 1.0, py + math.sin(rim_a) * rad * lobe(rim_a, ph) * 1.0, w + 0.1))
            start = q + (rim - q).normalized() * radius * 0.8
            ft.sweep(p, [start, start.lerp(rim, 0.5) + Vector((0, 0, -0.06)), rim], [0.03, 0.025, 0.03], bark, 4)
            pods.append(q)
        out.append({"center": Vector((px, py, w)), "pods": pods, "rad": rad, "w": w, "ph": ph})
    return out


def dressing(p, s, rng: random.Random, paths: list, pool_info: list):
    """钙华坎、记账根管（根脚→池边）、北侧背阴的层孔菌与小菌簇。"""
    bark, mineral, water, glow = s
    for re, a0, a1 in ((5.4, 0.25, 2.9), (8.6, -0.1, 3.25), (10.3, 0.5, 2.6)):
        n = 30
        path = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            r = re * stretch(a) * (1 + 0.03 * math.sin(7 * a))
            q = fk.polar(a, r)
            path.append(Vector((q.x, q.y, mound_h(q.x, q.y) + 0.02)))
        fk.psweep(p, path, (0.16, 0.32), mineral, 6)
    for k, target in ((3, 1), (4, 2), (1, 4), (2, 5)):
        foot = paths[k][3]
        info = pool_info[target]
        c = info["center"]
        toward = (Vector((foot.x, foot.y, 0)) - Vector((c.x, c.y, 0))).normalized()
        a = math.atan2(toward.y, toward.x)
        rim = Vector((c.x, c.y, 0)) + toward * info["rad"] * lobe(a, info["ph"]) * 1.05
        pts = []
        for i in range(6):
            q = Vector((foot.x, foot.y, 0)).lerp(rim, i / 5)
            side = Vector((-toward.y, toward.x, 0)) * 0.3 * math.sin(i * 1.1)
            q += side
            pts.append(Vector((q.x, q.y, max(mound_h(q.x, q.y), info["w"] + 0.1 if i == 5 else -9) + 0.08)))
        pts[0] = foot + UP * 0.2
        ft.braid(p, pts, bark, 3, 0.06, 0.07, 4.0, 3, 5, phase=k)
    # 背阴北侧：巨根与细指根上层层叠叠的层孔菌，丘上成簇的菌。
    for k in (0, 1, 2):
        path = paths[k]
        for i, t in enumerate((0.05, 0.09, 0.13, 0.17, 0.22, 0.28, 0.34)):
            if k and i % 2:
                continue
            q = path[int(t * (len(path) - 1))]
            face = math.atan2(q.y, q.x) + (0.8 if i % 2 else -0.8) + math.pi * 0.15
            fk.shelf(p, q + Vector((math.cos(face), math.sin(face), 0)) * 0.55, face, 0.75 + 0.1 * (i % 3), mineral, 0.22)
    for deg, count in ((70.0, 4), (104.0, 5), (128.0, 4), (45.0, 3)):
        a = math.radians(deg)
        c = fk.polar(a, rng.uniform(5.5, 8.0))
        for _ in range(count):
            q = on_mound(c.x + rng.uniform(-0.8, 0.8), c.y + rng.uniform(-0.8, 0.8), -0.03)
            fk.mushroom(p, q, rng.uniform(0.35, 0.9), rng.uniform(0.18, 0.42), mineral, (rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1)))


def deep_well():
    s = fk.slots(KEY, "bark", "mineral", "water", "glow")
    bark, mineral, water, glow = s
    p = fk.piece(KEY, s)
    rng = random.Random(9303)
    mound(p, mineral)
    shaft(p, bark, mineral, rng)
    paths = cage(p, bark, mineral, rng)
    info = pools(p, s, rng)
    dressing(p, s, rng, paths, info)
    p.socket("socket.steam.0", (0.0, 0.0, MOUTH_Z - 0.1))
    p.socket("socket.steam.1", info[0]["center"] + UP * 0.05)
    p.socket("socket.steam.2", info[4]["center"] + UP * 0.05)
    p.socket("socket.glow.0", info[0]["pods"][0])
    p.socket("socket.glow.1", info[3]["pods"][0])
    for i, idx in enumerate((1, 2, 3, 4)):
        c, rad, ph = info[idx]["center"], info[idx]["rad"], info[idx]["ph"]
        a = math.atan2(c.y, c.x) + (0.5 if i % 2 else -0.5)
        q = Vector((c.x + math.cos(a) * rad * lobe(a, ph) * 1.4, c.y + math.sin(a) * rad * lobe(a, ph) * 1.4, 0.0))
        p.socket(f"socket.work.{i}", on_mound(q.x, q.y))
    for i, idx in enumerate((3, 1, 2)):
        c, pods = info[idx]["center"], info[idx]["pods"]
        q = c.lerp(pods[-1], 0.4) if pods else c
        p.socket(f"socket.grub.{i}", Vector((q.x, q.y, info[idx]["w"])))
    return hd.finish_hd(p, bevel=0.0, ground_z=0.0, rust_height=1.2)
