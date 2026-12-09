"""根庭苔庭中枢「大根厅」（flora-great-root）：根网枢纽与园护会议厅的 HD 主体。

核心职责：整座厅是一枚从根盘上长出的巨大鳞茎——16 根活根肋（主肋双股编辫、次肋单根）自地下升起、外鼓后收成颈口，
          颈口为三股编辫的开敞眼孔，顶上抽出一圈带羽裂边的宽叶与三支卷芽（约 24 米）；肋间绷着奶白菌膜（北侧下层为苔），
          三道编辫腰根箍住厅身，颈部为斜交根格；下层每格一根分叉的格根。外围构件（门廊、板根入水、记账根管、
          厅内根心、层孔菌阶、北侧苔堤）见 frontier_hd_flora_a_hall_parts。
交互契约：great_root() 返回 kit_hd.finish_hd 的 (对象 bld.flora-great-root, 附件)；材质槽 bark / moss / membrane / glow(bio-glow)；
          入口朝 −Y（门洞尖拱约 5.7 米高、净宽约 3.6 米）；岛台半径约 14 米（z=0），外圈为水（水面 z≈−0.9）；
          挂点 socket.door、glow.0..3、spore.0..3、seat.0..5、work.0..2。
约束与禁忌：占地 ≤ 40×40、埋深 ≤ 2.2 米、面数 ≤ 115000；发光只在根节、账珠与少数种荚；不做树人脸与乱缠藤；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_a_hall_parts as hp
import frontier_hd_flora_a_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_hd_flora_a_hall_parts import N_RIBS, PROFILE_CTRL, bay_angles, is_main, rib_angle, surf
from frontier_kit import UP

KEY = "flora-great-root"
GIRDLE_LOW, GIRDLE_HIGH = 9.0, 15.0
NORTH_BAYS = (5, 6, 7, 8, 9)
DOOR_BAY = N_RIBS - 1


def membrane(p, k: int, z0: float, z1: float, slot: str, rows: int = 9, cols: int = 5, bulge: float = 0.18):
    """肋间菌膜：边缘压在两侧肋根与上下腰根之下，中部外鼓。"""
    grid = []
    for i in range(rows):
        v = i / (rows - 1)
        z = z0 + (z1 - z0) * v
        a0, a1 = bay_angles(k, z)
        row = []
        for c in range(cols):
            u = c / (cols - 1)
            off = -0.06 + bulge * math.sin(math.pi * u) * math.sin(math.pi * v) ** 0.7
            row.append(surf(a0 + (a1 - a0) * u, z, off))
        grid.append(row)
    ft.panel(p, grid, 0.07, slot)


def rib(p, k: int, slot: str, main: bool):
    """肋根：宽扁的活根主干（切向宽、径向薄，贴着厅身）外缠两股（次肋一股）螺旋细根，上细下粗。"""
    ctrl = [surf(rib_angle(k, z), z, 0.32) for _, z in PROFILE_CTRL]
    path = ft.curve(ctrl, 4)
    a0 = rib_angle(k, 0.0)
    pts, _, ns, bs = ft.frames(path, (math.cos(a0), math.sin(a0), 0.0))
    n = len(pts)
    deep, wide, strands = (0.52, 1.05, 2) if main else (0.42, 0.78, 1)
    radii = []
    for i in range(n):
        t = (i / (n - 1)) ** 0.8
        radii.append((deep * (1 - 0.5 * t), wide * (1 - 0.62 * t)))
    ft.sweep(p, path, radii, slot, 10 if main else 8, normal_hint=(math.cos(a0), math.sin(a0), 0.0))
    for j in range(strands):
        strand, sr = [], []
        for i in range(n):
            th = k * 0.9 + math.pi * j + 3.2 * 2 * math.pi * i / (n - 1)
            rx, ry = radii[i]
            strand.append(pts[i] + ns[i] * math.cos(th) * rx * 0.9 + bs[i] * math.sin(th) * ry * 0.9)
            sr.append(0.27 * (1 - 0.5 * (i / (n - 1))) if main else 0.22 * (1 - 0.45 * (i / (n - 1))))
        ft.sweep(p, strand, sr, slot, 6)


def shell(p, s, rng: random.Random):
    bark, moss, skin, glow = s
    for k in range(N_RIBS):
        rib(p, k, bark, is_main(k))
    # 下层为愈合的根壁（树皮色衬底，北侧为苔），上层为奶白菌膜“灯笼”。
    for k in range(N_RIBS):
        if k != DOOR_BAY:
            membrane(p, k, -0.5, GIRDLE_LOW, moss if k in NORTH_BAYS else bark, 9, 5, 0.1)
        membrane(p, k, GIRDLE_LOW + 0.05, GIRDLE_HIGH - 0.05, skin, 9)
    # 腰根：下层一道粗编辫（门洞处断开、两端插进门侧肋根）、颈下一道细编辫；根盘处一道开口根弧。
    door_gap = 0.2
    fk.ring_braid(p, (0, 0, 0), lambda a: hp.radius(a, GIRDLE_LOW, 0.5), GIRDLE_LOW, bark, 2, 0.28, 0.26, 20, 96, 6,
                  hp.DOOR + door_gap, hp.DOOR + 2 * math.pi - door_gap, 0.4, 0.03, 0.25)
    fk.ring_braid(p, (0, 0, 0), lambda a: hp.radius(a, GIRDLE_HIGH, 0.4), GIRDLE_HIGH, bark, 2, 0.18, 0.17, 11, 64, 6, phase=1.1,
                  knot=0.25)
    # 灯笼层的不规则连根：相邻肋根之间斜向愈合的横根，高低错落（不是规则编篮）。
    for k in range(N_RIBS):
        za = rng.uniform(9.9, 13.2)
        for extra in range(1 if k % 3 else 2):
            zb = min(GIRDLE_HIGH - 0.6, max(GIRDLE_LOW + 0.6, za + rng.choice((-1, 1)) * rng.uniform(0.7, 1.7)))
            ctrl = []
            for i in range(5):
                t = i / 4
                z = za + (zb - za) * t
                a0, a1 = bay_angles(k, z)
                ctrl.append(surf(a0 + (a1 - a0) * (0.03 + 0.94 * t), z, 0.14 + 0.12 * math.sin(math.pi * t)))
            ft.root(p, ctrl, 0.19, 0.14, bark, 3, 6, rng, 0.06)
            za = rng.uniform(9.9, 13.2)
    fk.ring_braid(p, (0, 0, 0), lambda a: hp.radius(a, 20.0, 0.12), 20.0, bark, 3, 0.2, 0.22, 7, 60, 7, phase=0.5, knot=0.25)
    # 颈部斜交根格（开敞，透出厅内暗部）。
    for k in range(N_RIBS):
        z0, z1 = GIRDLE_HIGH + 0.1, 19.6
        rev = k % 2
        ctrl = []
        for i in range(5):
            t = i / 4
            z = z0 + (z1 - z0) * t
            a0, a1 = bay_angles(k, z)
            u = 1 - t if rev else t
            ctrl.append(surf(a0 + (a1 - a0) * (0.08 + 0.84 * u), z, 0.14))
        ft.root(p, ctrl, 0.13, 0.09, bark, 3, 5)
    # 根壁汇根：每格四根自地下分开升起、斜向汇入两侧肋根（外侧两根低处汇入，内侧两根高处汇入），肋根脚下呈树干根张。
    for k in range(N_RIBS):
        if k == DOOR_BAY:
            continue

        def at(z, u, off=0.18):
            a0, a1 = bay_angles(k, z)
            return surf(a0 + (a1 - a0) * u, z, off)

        for u0, u1, lo, hi, r0 in ((0.2, 0.03, 3.4, 5.0, 0.4), (0.41, 0.04, 6.0, 8.2, 0.32), (0.59, 0.96, 6.0, 8.2, 0.32),
                                   (0.8, 0.97, 3.4, 5.0, 0.4)):
            top = rng.uniform(lo, hi)
            u0 += rng.uniform(-0.04, 0.04)
            ft.root(p, [at(-0.5, u0, 0.75), at(top * 0.3, u0 + (u1 - u0) * 0.2, 0.3), at(top * 0.68, u0 + (u1 - u0) * 0.66),
                        at(top, u1, 0.26)], r0 * 1.15, r0 * 0.5, bark, 3, 7, rng, 0.06)
    for k in (2, 6, 10, 14):
        q = surf(rib_angle(k, GIRDLE_LOW), GIRDLE_LOW, 1.1)
        fk.bulb(p, q, 0.4, glow, 10, 1.1)
        fk.cradle(p, q, 0.4, bark, rng, 4, 0.7, 0.09)


def crown(p, s, rng: random.Random) -> dict:
    """颈口冠：七片宽叶自眼孔根环抽出、向外拱垂；三支卷芽；叶下垂挂种荚（两只发光）。"""
    bark, moss, skin, glow = s
    pods = []
    tips = []
    for j in range(7):
        b = 2 * math.pi * j / 7 + 0.2
        f = (0.8, 1.08, 0.92, 1.12, 0.84, 1.0, 0.95)[j]
        curl = rng.uniform(-0.16, 0.16)
        ctrl = []
        for i, (r, z) in enumerate(((2.3, 19.8), (3.0, 21.1), (4.2, 22.55), (5.8, 23.35), (7.4, 23.1), (8.7, 22.0), (9.6, 20.5))):
            t = i / 6
            ctrl.append(fk.polar(b + curl * t * t, 2.3 + (r - 2.3) * f, 19.8 + (z - 19.8) * f))
        pts, ns, _ = fk.frond(p, ctrl, 3.0 * f, moss, bark, 3, 5, 0.07, 0.08, 0.3, 0.16, 0.5)
        tips.append(pts[int(len(pts) * 0.55)])
        if j != 4:
            i = int(len(pts) * rng.uniform(0.62, 0.74))
            top = pts[i] - ns[i] * 0.1
            slot = glow if j in (2, 5) else skin
            pods.append((fk.pod(p, top, rng.uniform(1.3, 1.6), rng.uniform(0.42, 0.5), slot, bark, rng, rng.uniform(0.8, 1.6)), slot))
    for j in range(4):
        b = 2 * math.pi * (j + 0.3) / 4 + 0.45
        f = (0.9, 1.0, 0.85, 0.95)[j]
        ctrl = [fk.polar(b + 0.05 * i, 2.0 + (r - 2.0) * f, z) for i, (r, z) in
                enumerate(((2.0, 19.9), (2.35, 21.1), (2.9, 22.3), (3.7, 23.15), (4.7, 23.55), (5.5, 23.25)))]
        fk.frond(p, ctrl, 1.8 * f, moss, bark, 3, 5, 0.06, 0.08, 0.25, 0.12, 0.5)
    for j in range(3):
        b = 2 * math.pi * (j + 0.5) / 3 + 0.5
        fk.fiddlehead(p, fk.polar(b, 2.25, 19.7), b, rng.uniform(2.3, 2.7), 0.52, moss, 0.15, 1.4, 0.5)
    return {"pods": pods, "tips": tips}


def great_root():
    s = fk.slots(KEY, "bark", "moss", "membrane", "glow")
    p = fk.piece(KEY, s)
    rng = random.Random(9101)
    shell(p, s, rng)
    top = crown(p, s, rng)
    porch = hp.porch(p, s, rng)
    paths = hp.buttresses(p, s, rng)
    nodes = hp.conduits(p, s, rng)
    heart = hp.interior(p, s, rng)
    extra = hp.dressing(p, s, rng, paths)
    p.socket("socket.door", (0.0, -10.0, 0.0))
    glow_pods = [c for c, slot in top["pods"] if slot == s[3]]
    p.socket("socket.glow.0", heart)
    p.socket("socket.glow.1", porch["lantern"])
    p.socket("socket.glow.2", nodes[0]["node"])
    p.socket("socket.glow.3", nodes[1]["node"])
    p.socket("socket.spore.0", top["tips"][1] + UP * 0.6)
    p.socket("socket.spore.1", extra["stair_top"] + UP * 0.4)
    p.socket("socket.spore.2", fk.polar(math.radians(90), 11.0, 1.0))
    p.socket("socket.spore.3", glow_pods[0] if glow_pods else Vector((0.0, 0.0, 20.6)))
    for i, q in enumerate(porch["seats"]):
        p.socket(f"socket.seat.{i}", q)
    for i, (a, b) in enumerate((((-4.3, -12.85, 0), (-6.2, -11.6, 0)), ((4.3, -12.85, 0), (6.2, -11.6, 0)))):
        q = fk.root_bench(p, a, b, s[0], s[1], rng, bow=0.2 if i == 0 else -0.2)
        p.socket(f"socket.seat.{4 + i}", q - UP * 0.01)
    for i in range(3):
        p.socket(f"socket.work.{i}", nodes[i]["work"])
    return hd.finish_hd(p, bevel=0.0, ground_z=0.0, rust_height=1.4)
