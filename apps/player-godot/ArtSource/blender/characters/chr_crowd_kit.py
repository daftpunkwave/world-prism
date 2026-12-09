"""群众原型的低面数装配参数、专用头饰与身份道具。

核心职责：为群众原型统一给出低分辨率装配参数（头面、手指、袖、裤、靴、外套壳、发片、围巾），提供群众专用
          面料纹理（针织、绗缝、编织、标尺接缝）、头饰（护目镜工帽、护耳棉帽、额带）与道具（斜挎带、工具带、
          水桶、背负长枪、牧杖、路标袋、骨扣、背囊、背篓、修枝剪、孢子囊、卷袖前臂、外骨骼、护臂、工具背架）。
交互契约：函数写入 chr_mesh.Builder；区域元组规则同 chr_rig（刚性件用 ("bone", 骨名)）；颜色为线性 RGB 或
          tint 函数；手持件以关节点推出的握点为锚；泊星者发光件只进 gear 槽且 Tint 为纯亮青。
约束与禁忌：只为群众降低分段数，不改具名角色的默认分辨率；道具只做体块，长枪不做写实枪械结构；
          不出现可读文字或标识图形。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_clothing import arc_profile, band, brim, hair_cap, hairline, surface_at
from chr_kit import arms, figure, hands, legs
from chr_mesh import box, catmull, ellipsoid, frame_matrix, lerp, resample, shade, smoothstep, tube
from chr_props import cylinder, hammer, pouch, torus, wrench

HALF_PI = math.pi / 2
HEAD_RES = (26, 20)
FINGER_RES = (5, 5)
ARM_RES = (10, 12)
LEG_RES = (10, 13, 12, 16, 6)
COAT = dict(cols=22, rows=15)
SHELL = dict(cols=18, rows=9)
CAPE = dict(cols=24, rows=10)
SCARF = (16, 7, 6, 7)
COLLAR = 16
BAND = 18


# ---------------------------------------------------------------------------
# 低面数套件与面料
# ---------------------------------------------------------------------------

def low_figure(b, body, skin, iris, brow, **kw):
    return figure(b, body, skin, iris, brow, head_res=HEAD_RES, **kw)


def low_hands(b, body, skin, **kw) -> dict:
    return hands(b, body, skin, finger_res=FINGER_RES, **kw)


def low_legs(b, body, trousers, boots, sole, **kw) -> dict:
    return legs(b, body, trousers, boots, sole, res=LEG_RES, **kw)


def low_arms(b, body, tint, off, **kw) -> dict:
    return arms(b, body, tint, off, res=ARM_RES, **kw)


def low_hair(b, head, tint, line, **kw) -> None:
    hair_cap(b, head, tint, line, rows=6, cols=22, **kw)


def _base(t, u, v, ctr):
    return t(u, v, ctr) if callable(t) else t


def knit(base, rib: float = 0.86):
    return lambda u, v, ctr: shade(_base(base, u, v, ctr), rib) if math.sin(ctr.x * 260 + ctr.y * 90) > 0.55 \
        else _base(base, u, v, ctr)


def quilt(base, step: float = 14.0, dark: float = 0.8):
    return lambda u, v, ctr: shade(_base(base, u, v, ctr), dark) if (ctr.z * step) % 1.0 < 0.14 \
        else _base(base, u, v, ctr)


def weave(base, dark: float = 0.84):
    """编织面料：经纬交错的细格。"""
    return lambda u, v, ctr: shade(_base(base, u, v, ctr), dark) \
        if math.sin(ctr.z * 170) * math.sin((ctr.x - ctr.y) * 170) > 0.2 else _base(base, u, v, ctr)


def ruler_seams(base, dark: float = 0.72, pitch: float = 12.5):
    """泊星者工装：水平与纵向接缝等距如标尺。"""
    return lambda u, v, ctr: shade(base, dark) if ((ctr.z * pitch) % 1.0 < 0.07 or abs(math.sin(v * 31.4)) > 0.985) \
        else base


# ---------------------------------------------------------------------------
# 头饰
# ---------------------------------------------------------------------------

def goggle_cap(b, head, cloth, strap, rim, lens) -> None:
    """短檐工帽：帽墙箍一副护目镜，两只镜筒朝前上方，斜俯视可辨。"""
    hs = head.hs
    hl = hairline(0.36, 0.16, -0.14)
    head.patch(b, "cloth", cloth, ("head",), hl, lambda th: HALF_PI - 0.03, lambda th, s: (0.014 + 0.012 * s) * hs,
               rows=6, cols=20)
    brim(b, head, cloth, 0.088, 0.14, 0.03, theta_range=(-HALF_PI - 0.8, -HALF_PI + 0.8), droop=0.016, tilt=-0.012,
         cols=10, y_shift=-0.006)
    head.patch(b, "gear", strap, ("head",), lambda th: hl(th) + 0.2, lambda th: hl(th) + 0.34,
               lambda th, s: 0.03 * hs, rows=1, cols=20, cap_top=False, solid=0.006 * hs)
    for sg in (1, -1):
        p = head.point(-HALF_PI + sg * 0.3, 0.64, 0.036 * hs)
        n = ((p - head.c).normalized() + Vector((0, 0, 0.3))).normalized()
        cylinder(b, p - n * 0.008 * hs, p + n * 0.02 * hs, 0.024 * hs, "gear", rim, ("bone", "head"), segments=10)
        cylinder(b, p + n * 0.02 * hs, p + n * 0.024 * hs, 0.018 * hs, "gear", lens, ("bone", "head"), segments=10)


def ushanka(b, head, crown, fur) -> None:
    """护耳棉帽：布面帽冠、上翻的前毛檐、两侧下垂护耳与后帘，轮廓比颅顶宽一圈。"""
    hs = head.hs
    hl = hairline(0.34, -0.1, -0.4)
    zc = 0.118 * hs

    def warp(p):
        # 帽顶压平、两侧略鼓，避免读成圆顶钢盔
        loc = p - head.c
        if loc.z > zc:
            loc.z = zc + (loc.z - zc) * 0.3
        return head.c + Vector((loc.x * 1.06, loc.y * 1.04, loc.z))
    panels = lambda u, v, ctr: shade(_base(crown, u, v, ctr), 0.8) if abs(math.sin(v * 3 * math.pi)) < 0.12 \
        else _base(crown, u, v, ctr)
    head.patch(b, "cloth", panels, ("head",), hl, lambda th: HALF_PI - 0.03, lambda th, s: (0.034 + 0.02 * s) * hs,
               rows=6, cols=20, warp=warp)
    pile = lambda u, v, ctr: shade(fur, 0.8) if math.sin(ctr.x * 400 + ctr.z * 260) > 0.3 else fur
    head.patch(b, "cloth", pile, ("head",), lambda th: hl(th) - 0.05, lambda th: hl(th) + 0.46,
               lambda th, s: (0.066 + 0.012 * math.sin(math.pi * s)) * hs, rows=3, cols=12, cap_top=False,
               solid=0.03 * hs, th0=-HALF_PI - 1.2, th1=-HALF_PI + 1.2, warp=warp)
    head.patch(b, "cloth", pile, ("head",), lambda th: -0.62, lambda th: hl(th) + 0.08,
               lambda th, s: (0.036 + 0.014 * math.sin(math.pi * s)) * hs, rows=2, cols=10, cap_top=False,
               solid=0.02 * hs, th0=HALF_PI - 1.1, th1=HALF_PI + 1.1)
    for sg in (1, -1):
        p = head.point(-HALF_PI + sg * (HALF_PI + 0.12), -0.3, 0.048 * hs)
        ellipsoid(b, p, (0.02 * hs, 0.05 * hs, 0.076 * hs), "cloth", pile, ("bone", "head"), rings=5, segments=10)


def headband(b, head, tint, glow) -> None:
    """额带：前额一圈窄带，两侧太阳穴各一枚亮青指示点。"""
    hs = head.hs
    head.patch(b, "gear", tint, ("head",), lambda th: 0.4, lambda th: 0.5, lambda th, s: 0.012 * hs, rows=1, cols=14,
               cap_top=False, solid=0.006 * hs, th0=-HALF_PI - 1.45, th1=-HALF_PI + 1.45)
    for sg in (1, -1):
        p = head.point(-HALF_PI + sg * 1.2, 0.45, 0.018 * hs)
        n = (p - head.c).normalized()
        cylinder(b, p - n * 0.004, p + n * 0.004, 0.009 * hs, "gear", glow, ("bone", "head"), segments=8)


def earpiece(b, head, side: str, case, glow) -> None:
    hs = head.hs
    sg = 1 if side == "L" else -1
    p = head.lookup(sg * 0.07, -0.03, side="side", y_hint=0.008)
    n = Vector((sg, 0.1, 0)).normalized()
    cylinder(b, p, p + n * 0.02 * hs, 0.02 * hs, "gear", case, ("bone", "head"), segments=10)
    cylinder(b, p + n * 0.02 * hs, p + n * 0.024 * hs, 0.01 * hs, "gear", glow, ("bone", "head"), segments=8)
    tip = head.lookup(sg * 0.05, -0.07) + Vector((sg * 0.012, -0.012, 0)) * hs
    tube(b, [p + n * 0.012 * hs + Vector((0, -0.01, -0.01)) * hs, tip], 0.0035 * hs, "gear", case, ("bone", "head"),
         segments=5)


# ---------------------------------------------------------------------------
# 背带与腰带
# ---------------------------------------------------------------------------

def _surface_x(body, sec, z: float, x: float, extra: float, back: bool = False) -> Vector:
    best = None
    for i in range(41):
        th = (HALF_PI if back else -HALF_PI) + math.pi * 0.96 * (i / 40 - 0.5)
        p, _ = surface_at(body, sec, z, th, extra)
        if best is None or abs(p.x - x) < abs(best.x - x):
            best = p
    return best


def sash(b, body, sec, sg: int, z_lo: float, tint, r: float = 0.012, extra: float = 0.012, flat: float = 0.3,
         slot: str = "gear") -> None:
    """斜挎带：自 sg 侧肩头越过胸前斜到对侧髋部，绕过体侧再沿后背回到肩头，闭合成环。"""
    k = body.spec.height / 1.75
    zn = body.z_neck
    w_lo, _, _, cy_lo = sec(z_lo)
    x_lo = -sg * w_lo * 0.88
    front, back = [], []
    for i in range(7):
        s = i / 6
        z = lerp(z_lo, zn - 0.03, s)
        x = lerp(x_lo, sg * 0.13 * k, s)
        front.append(_surface_x(body, sec, z, x, extra + r * 0.3))
        back.append(_surface_x(body, sec, z, x, extra + r * 0.3, back=True))
    side = Vector((-sg * (w_lo + extra + r * 0.3), cy_lo, z_lo))
    top = sec(zn + 0.02)
    peak = Vector((sg * 0.125 * k, top[3], zn + 0.05 * k))
    tube(b, [side] + front + [peak] + back[::-1] + [side], r * k, slot, tint, ("body",), segments=5, samples=26,
         ellipse=(1.0, flat), up_hint=(0, -1, 0))


def tool_belt(b, body, sec, z: float, leather, bag, metal, wood) -> None:
    band(b, body, sec, z, 0.055, 0.014, leather, cols=BAND)
    for th, size in ((-HALF_PI + 0.75, (0.1, 0.05, 0.11)), (-HALF_PI - 0.9, (0.09, 0.05, 0.12))):
        p, n = surface_at(body, sec, z - 0.05, th, 0.018)
        pouch(b, p, n, size, bag, flap=leather)
    w, _, bk, cy = sec(z)
    hammer(b, Vector((w + 0.022, cy + 0.02, z + 0.01)), metal, wood)
    wrench(b, Vector((-w * 0.35, cy + bk + 0.014, z - 0.01)), metal)


def neck_point(body, z: float, ang: float) -> tuple:
    """颈部圆管表面点与法线：ang 为绕颈角（0 为正前，正值偏向左侧 +X），尺寸与 chr_body.neck 一致。"""
    z0, z1 = body.z_neck - 0.05, body.head_center.z - 0.05 * body.hs
    t = (z - z0) / (z1 - z0)
    r = 0.058 * body.hs * (0.93 if body.spec.sex == "f" else 1.0) * (1.06 - 0.08 * t)
    n = Vector((math.sin(ang) * 0.94, -math.cos(ang) * 1.04, 0)).normalized()
    return Vector((math.sin(ang) * r * 1.04, lerp(0.024, 0.016, t) - math.cos(ang) * r * 0.94, z)), n


def bracers(b, body, off: float, tint, lace) -> None:
    """皮护臂：前臂中段一节绑带皮套，三道系绳，刚性跟随前臂。"""
    j = body.joints
    kl = body.spec.height / 1.75 * body.spec.limb
    for s in ("L", "R"):
        el, wr = j[f"elbow.{s}"], j[f"wrist.{s}"]
        r = 0.036 * kl + off + 0.008
        t = lambda u, v, c, el=el, wr=wr: lace if ((c - el).dot((wr - el).normalized()) * 30) % 1.0 < 0.18 else tint
        tube(b, [el.lerp(wr, 0.38), el.lerp(wr, 0.66), el.lerp(wr, 0.9)], lambda u: r * (1 - 0.1 * u), "gear", t,
             ("bone", f"forearm.{s}"), segments=9, cap0=False, cap1=False)


def toggles(b, body, sec, pts, tint) -> None:
    """骨扣：横置的短棒扣，单手即可穿过绳环系上。"""
    for z, th in pts:
        p, n = surface_at(body, sec, z, th, 0.008)
        t = Vector((0, 0, 1)).cross(n).normalized()
        cylinder(b, p - t * 0.02, p + t * 0.02, 0.0065, "gear", tint, ("body",), segments=6)


# ---------------------------------------------------------------------------
# 手持与背负
# ---------------------------------------------------------------------------

def grip_point(body, side: str) -> Vector:
    j = body.joints
    return j[f"wrist.{side}"].lerp(j[f"hand_end.{side}"], 0.55)


def bucket(b, body, side: str, metal, rim, contents) -> None:
    """提桶：桶身垂在握点正下方，提梁前后向穿过手心，桶口是煤块。"""
    region = ("bone", f"hand.{side}")
    grip = grip_point(body, side)
    top = grip - Vector((0, 0, 0.12))
    bot = top - Vector((0, 0, 0.22))
    cylinder(b, bot, top, 0.082, "gear", lambda u, v, c: contents if c.z > top.z - 0.002 else metal, region,
             segments=12, r_end=0.1)
    torus(b, top, Vector((0, 0, 1)), 0.1, 0.007, "gear", rim, region, segments=12, sides=4)
    handle = [top + Vector((0, 0.098, 0.004)), grip + Vector((0, 0.05, 0.025)), grip + Vector((0, 0, 0.008)),
              grip + Vector((0, -0.05, 0.025)), top + Vector((0, -0.098, 0.004))]
    tube(b, handle, 0.005, "gear", rim, region, segments=5, samples=10)


def slung_rifle(b, body, sec, wood, metal, wrap) -> None:
    """背负长枪：枪托在右下、枪口越过左肩，斜贴后背；只做枪托/机匣/护木/枪管体块与布条修补。"""
    k = body.spec.height / 1.75
    region = ("bone", "chest")
    ch = sec(body.z_chest)
    yb = ch[3] + ch[2] + 0.045
    a = Vector((-0.17 * k, yb, body.z_waist - 0.1 * k))
    e = Vector((0.21 * k, yb - 0.02, body.z_neck + 0.3 * k))
    ax = (e - a).normalized()
    side = Vector((0, 1, 0)).cross(ax).normalized()
    L = (e - a).length

    def seg(s0, s1, h, w, tint, slot="gear", lift=0.0):
        c = a + ax * (L * (s0 + s1) / 2) + side * lift
        box(b, frame_matrix(c, ax, side), (L * (s1 - s0), h, w), slot, tint, region)
    seg(0.0, 0.3, 0.11, 0.042, wood, lift=-0.014)
    seg(0.3, 0.46, 0.062, 0.046, metal)
    seg(0.46, 0.72, 0.05, 0.04, wood)
    cylinder(b, a + ax * L * 0.46, e, 0.011, "gear", metal, region, segments=8)
    seg(0.12, 0.17, 0.124, 0.054, wrap, "cloth", lift=-0.014)
    seg(0.58, 0.63, 0.062, 0.052, wrap, "cloth")


def staff(b, body, side: str, wood, ties) -> None:
    """牧杖：握点上下贯通的长杆，杖头系几条路标布条；杖脚离地，动画中不触地。"""
    region = ("bone", f"hand.{side}")
    grip = grip_point(body, side)
    d = Vector((0, -0.08, 1)).normalized()
    lo = grip - d * (grip.z - 0.16)
    hi = grip + d * (body.spec.height + 0.1 - grip.z)
    cylinder(b, lo, hi, 0.015, "gear", wood, region, segments=7, r_end=0.019)
    ellipsoid(b, hi, (0.026, 0.026, 0.032), "gear", shade(wood, 0.78), region, rings=4, segments=7)
    for i, col in enumerate(ties):
        p = hi - d * (0.08 + 0.06 * i)
        cylinder(b, p - d * 0.014, p + d * 0.014, 0.024, "gear", col, region, segments=7)
        o = Vector((math.cos(1.3 * i + 0.4), math.sin(1.3 * i + 0.4), 0))
        box(b, frame_matrix(p + o * 0.026 - Vector((0, 0, 0.1)), Vector((0, 0, 1)), o.cross(Vector((0, 0, 1)))),
            (0.2, 0.036, 0.005), "gear", col, region)


def route_bag(b, body, sec, z: float, th: float, hide, tags) -> None:
    """路标袋：腰侧皮囊，下缘挂几根记路用的刻痕木签。"""
    p, n = surface_at(body, sec, z, th, 0.016)
    pouch(b, p, n, (0.09, 0.05, 0.11), hide, flap=shade(hide, 0.78))
    t = Vector((0, 0, 1)).cross(n).normalized()
    for i, col in enumerate(tags):
        q = p + n * 0.03 + t * (-0.025 + 0.025 * i) - Vector((0, 0, 0.055))
        cylinder(b, q, q - Vector((0.004 * i, 0, 0.08 - 0.012 * i)), 0.0055, "gear", col, ("bone", "hips"), segments=5)


def pack_straps(b, body, c: Vector, top: float, strap, spread: float = 0.07) -> None:
    k = body.spec.height / 1.75
    for sg in (1, -1):
        pts = [c + Vector((sg * spread * k, -0.03, top)), Vector((sg * 0.11 * k, 0.04, body.z_neck + 0.012)),
               Vector((sg * 0.12 * k, -0.07 * k, body.z_neck - 0.03)), Vector((sg * 0.11 * k, -0.135 * k, body.z_chest))]
        tube(b, pts, 0.011 * k, "gear", strap, ("body",), segments=5, samples=9, ellipse=(1.0, 0.35), up_hint=(sg, 0, 0))


def back_bag(b, body, outer: float, hide, flap, strap, sticks) -> None:
    """背囊：后背皮囊加翻盖，左肩后插几根带色头的路标杆，越过肩线可辨。"""
    k = body.spec.height / 1.75
    z = body.z_chest - 0.02
    w, f, bk, cy = body.garment(z, outer, 0.6)
    c = Vector((0, cy + bk + 0.05, z))
    m = frame_matrix(c, Vector((1, 0, 0)), Vector((0, 0, 1)))
    box(b, m, (0.26 * k, 0.3 * k, 0.09), "gear", hide, ("bone", "chest"))
    box(b, frame_matrix(c + Vector((0, 0.01, 0.1 * k)), Vector((1, 0, 0)), Vector((0, 0, 1))), (0.27 * k, 0.12 * k, 0.1),
        "gear", flap, ("bone", "chest"))
    for i, col in enumerate(sticks):
        base = c + Vector((0.07 * k + 0.025 * i, 0.012 * i, 0.05 * k))
        tip = base + Vector((0.03 + 0.02 * i, 0.03, 0.5 * k - 0.05 * i))
        cylinder(b, base, tip, 0.007, "gear", shade(hide, 1.25), ("bone", "chest"), segments=5)
        cylinder(b, tip, tip + (tip - base).normalized() * 0.06, 0.011, "gear", col, ("bone", "chest"), segments=5)
    pack_straps(b, body, c, 0.14 * k, strap)


def back_basket(b, body, outer: float, wicker, rim, soil, sprout, strap) -> None:
    """背篓：编织圆篓，口沿一圈藤箍，篓口露出几株幼苗。"""
    k = body.spec.height / 1.75
    region = ("bone", "chest")
    z = body.z_chest - 0.04
    w, f, bk, cy = body.garment(z, outer, 0.6)
    r1 = 0.15 * k
    c = Vector((0, cy + bk + r1 + 0.012, z))
    lo, hi = c - Vector((0, 0.01, 0.2 * k)), c + Vector((0, 0.03, 0.17 * k))
    weave_t = lambda u, v, cc: soil if cc.z > hi.z - 0.003 else (
        shade(wicker, 0.78) if math.sin(cc.z * 150) * math.sin(v * 60) > 0 else wicker)
    cylinder(b, lo, hi, 0.12 * k, "gear", weave_t, region, segments=12, r_end=r1)
    torus(b, hi, (hi - lo).normalized(), r1, 0.011, "gear", rim, region, segments=12, sides=4)
    for i in range(3):
        a = 2.1 * i + 0.5
        root = hi + Vector((math.cos(a) * 0.06, math.sin(a) * 0.05, 0))
        stem = root + Vector((0.01 * math.cos(a), 0.01, 0.09 + 0.02 * i))
        cylinder(b, root, stem, 0.004, "gear", shade(sprout, 0.7), region, segments=4)
        for sg in (1, -1):
            leaf = stem + Vector((sg * 0.025, 0, 0.008))
            ellipsoid(b, leaf, (0.028, 0.012, 0.004), "gear", sprout, region, rings=3, segments=6)
    pack_straps(b, body, c - Vector((0, r1 - 0.02, 0)), 0.13 * k, strap)


def shears(b, at: Vector, metal, grip) -> None:
    """修枝剪：挂在腰侧，两片刃朝上、两支手柄朝下。"""
    region = ("bone", "hips")
    for sg in (1, -1):
        u = Vector((-sg * 0.18, 0, 1)).normalized()
        box(b, frame_matrix(at + u * 0.045, u, Vector((1, 0, 0))), (0.085, 0.018, 0.004), "gear", metal, region)
        cylinder(b, at, at + Vector((sg * 0.035, 0, -0.11)), 0.009, "gear", grip, region, segments=6)
    cylinder(b, at - Vector((0, 0.006, 0)), at + Vector((0, 0.006, 0)), 0.012, "gear", shade(metal, 0.7), region,
             segments=8)


def spore_sacs(b, at: Vector, normal: Vector, tint, region, size: float = 0.009, count: int = 4) -> None:
    """孢子囊：皮肤上几颗半埋的小囊泡，只在近处可读。"""
    n = normal.normalized()
    t1 = n.orthogonal().normalized()
    t2 = n.cross(t1)
    for i in range(count):
        a = i * 2.4
        r = size * (0.7 + 0.3 * math.sin(i * 1.7 + 0.5))
        p = at + (t1 * math.cos(a) + t2 * math.sin(a)) * size * 1.7 * min(1, i) + n * r * 0.35
        ellipsoid(b, p, (r, r, r), "skin", tint, region, rings=3, segments=6)


def rolled_sleeve(b, body, side: str, off: float, tint, roll, skin, bark, sacs) -> None:
    """卷到肘下的衣袖与裸露前臂：前臂外侧近肘处为树皮纹，前臂内侧一簇孢子囊。"""
    j = body.joints
    k = body.spec.height / 1.75 * body.spec.limb
    jt = body.spec.joint_thick
    sg = 1 if side == "L" else -1
    sh, el, wr = j[f"shoulder.{side}"], j[f"elbow.{side}"], j[f"wrist.{side}"]
    fa = (wr - el).normalized()
    start = sh + Vector((-math.copysign(0.012, sh.x), 0.0, 0.04))
    cut = el + fa * 0.035
    path = [start, sh, sh.lerp(el, 0.5), el, cut]
    prof = arc_profile(path, [0.026, 0.05, 0.045, 0.043 * jt, 0.043 * jt])
    pts = resample(catmull(path, 6), 10)
    tube(b, pts, lambda t: prof(t) * k + off * (0.5 + 0.5 * smoothstep(0.0, 0.06, t)), "cloth", tint, ("arm", side),
         segments=ARM_RES[0], cap0=True, cap1=False)
    torus(b, cut - fa * 0.008, fa, 0.043 * jt * k + off + 0.004, 0.013, "cloth", roll, ("arm", side), segments=10,
          sides=5)
    end = wr + j[f"hand_dir.{side}"] * 0.012
    bare = [el - fa * 0.04, el.lerp(end, 0.5), end]

    def skin_t(u, v, c):
        o = c - bare[0].lerp(end, u)
        if u < 0.62 and o.x * sg > 0.55 * o.length and math.sin(c.z * 260 + c.y * 90) > -0.3:
            return bark
        return skin
    tube(b, bare, lambda t: lerp(0.041 * jt, 0.03, t) * k, "skin", skin_t, ("arm", side), segments=8, samples=7,
         cap0=False, cap1=True)
    front = Vector((0, -1, 0))
    front = (front - fa * front.dot(fa)).normalized()
    spore_sacs(b, el.lerp(wr, 0.55) + front * lerp(0.041 * jt, 0.03, 0.55) * k, front, sacs,
               ("bone", f"forearm.{side}"))


# ---------------------------------------------------------------------------
# 泊星者配件
# ---------------------------------------------------------------------------

def exo_frame(b, body, outer: float, leg_off: float, frame, joint, glow) -> None:
    """外骨骼：后背板 + 脊杆 + 髋带 + 双腿外侧支杆与膝轴；亮青只在膝轴盖与背板灯条。"""
    j = body.joints
    k = body.spec.height / 1.75
    kl = k * body.spec.limb
    for s, sg in (("L", 1), ("R", -1)):
        hip, knee, ank = j[f"hip.{s}"], j[f"knee.{s}"], j[f"ankle.{s}"]
        out = Vector((sg, 0, 0))
        top = hip + out * (0.1 * kl + leg_off + 0.02) + Vector((0, 0, -0.05))
        kn = knee + out * (0.068 * kl + leg_off + 0.014)
        an = ank + out * (0.066 * kl + 0.012) + Vector((0, 0, 0.08 * k))
        cylinder(b, top, kn, 0.013, "gear", frame, ("bone", f"thigh.{s}"), segments=6)
        cylinder(b, kn, an, 0.012, "gear", frame, ("bone", f"shin.{s}"), segments=6)
        cylinder(b, kn - out * 0.012, kn + out * 0.014, 0.03, "gear", joint, ("bone", f"shin.{s}"), segments=10)
        cylinder(b, kn + out * 0.014, kn + out * 0.019, 0.015, "gear", glow, ("bone", f"shin.{s}"), segments=8)
        for bone, a, c2, r in ((f"thigh.{s}", hip, knee, 0.084), (f"shin.{s}", knee, ank, 0.066)):
            m, d = a.lerp(c2, 0.5), (c2 - a).normalized()
            tube(b, [m - d * 0.022, m + d * 0.022], r * kl + leg_off + 0.012, "gear", frame, ("bone", bone),
                 segments=10, cap0=False, cap1=False)
    sec = lambda z: body.garment(z, outer, 0.6)
    w, f, bk, cy = sec(body.z_chest)
    pc = Vector((0, cy + bk + 0.02, body.z_chest + 0.03))
    m = frame_matrix(pc, Vector((1, 0, 0)), Vector((0, 0, 1)))
    box(b, m, (0.2 * k, 0.26 * k, 0.032), "gear", frame, ("bone", "chest"))
    box(b, frame_matrix(pc + Vector((0, 0.017, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))), (0.014, 0.2 * k, 0.004),
        "gear", glow, ("bone", "chest"))
    zh = body.z_hipj + 0.04
    hw, hf, hb, hcy = sec(zh)
    cylinder(b, pc - Vector((0, 0.004, 0.13 * k)), Vector((0, hcy + hb + 0.016, zh)), 0.014, "gear", joint, ("body",),
             segments=6)
    band(b, body, sec, zh, 0.045, 0.014, frame, cols=BAND)
    for sg in (1, -1):
        box(b, frame_matrix(Vector((sg * (hw + 0.03), hcy, zh - 0.01)), Vector((0, 1, 0)), Vector((0, 0, 1))),
            (0.07, 0.09, 0.03), "gear", joint, ("bone", "hips"))
    pack_straps(b, body, pc, 0.12 * k, frame, spread=0.08)


def gauntlet(b, body, side: str, off: float, shell_t, glow) -> None:
    """护臂：前臂刚性护壳，外侧一道亮青灯线，腕口一圈亮环。"""
    j = body.joints
    kl = body.spec.height / 1.75 * body.spec.limb
    sg = 1 if side == "L" else -1
    el, wr = j[f"elbow.{side}"], j[f"wrist.{side}"]
    r = 0.037 * kl + off + 0.012
    t = lambda u, v, c: glow if (v < 0.1 or v > 0.9) else shell_t
    tube(b, [el.lerp(wr, 0.25), el.lerp(wr, 0.6), el.lerp(wr, 0.94)], lambda u: r * (1 - 0.12 * u), "gear", t,
         ("bone", f"forearm.{side}"), segments=10, up_hint=(sg, 0, 0))
    d = (wr - el).normalized()
    torus(b, el.lerp(wr, 0.96), d, r * 0.9, 0.005, "gear", glow, ("bone", f"forearm.{side}"), segments=10, sides=4)


def tool_rig(b, body, outer: float, case, strap, metal, glow, straps: bool = True) -> None:
    """工具背架：方形背箱、两侧气瓶、右肩上方一支折臂工具，臂端一点亮青；外挂 X 形挽具时可省去肩带。"""
    k = body.spec.height / 1.75
    region = ("bone", "chest")
    z = body.z_chest - 0.01
    w, f, bk, cy = body.garment(z, outer, 0.6)
    c = Vector((0, cy + bk + 0.055, z))
    box(b, frame_matrix(c, Vector((1, 0, 0)), Vector((0, 0, 1))), (0.24 * k, 0.32 * k, 0.1), "gear", case, region)
    for sg in (1, -1):
        p = c + Vector((sg * 0.145 * k, 0.005, -0.02))
        cylinder(b, p - Vector((0, 0, 0.13 * k)), p + Vector((0, 0, 0.12 * k)), 0.032, "gear", metal, region,
                 segments=8)
    j0 = c + Vector((-0.09 * k, 0.02, 0.17 * k))
    j1 = j0 + Vector((-0.04, -0.02, 0.2 * k))
    j2 = j1 + Vector((-0.02, -0.16 * k, 0.03))
    for a, e in ((j0, j1), (j1, j2)):
        cylinder(b, a, e, 0.011, "gear", metal, region, segments=6)
    ellipsoid(b, j1, (0.02, 0.02, 0.02), "gear", case, region, rings=4, segments=6)
    cylinder(b, j2, j2 + (j2 - j1).normalized() * 0.03, 0.013, "gear", glow, region, segments=8)
    if straps:
        pack_straps(b, body, c, 0.14 * k, strap)
