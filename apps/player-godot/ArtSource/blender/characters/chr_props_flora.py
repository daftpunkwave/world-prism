"""根庭园护的编织衣物与随身器物。

核心职责：生成根庭族群语汇里的“可种、可背、可扶”之物——斜披的编织长巾、交叉胸带、种荚挎囊（下缘吊着
          几颗种荚，其中一颗是发光种荚）、扭结根杖（杖头根结 + 三根短根爪 + 一颗发光种荚）、双手捧着的
          幼苗陶钵（含土面与三叶幼苗）。
交互契约：函数写入 chr_mesh.Builder；手持件刚性绑定到 ("bone", "hand.<侧>") 并返回静止姿态下的道具底部点，
          供 chr_anim_rest 的 staff / carry 规则落地；发光件 Tint 用 chr_species_flora.BIO_GLOW 且只进 gear 槽。
约束与禁忌：器物只做体块与顶点色编织纹，不出现文字与标识；根杖只做三根短根爪，不做藤蔓缠绕；
          幼苗叶片放 hair 槽，避免 gear 槽里出现会被误判为菌光的亮绿。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_clothing import surface_at
from chr_crowd_kit import _surface_x, grip_point
from chr_mesh import ellipsoid, lerp, shade, tube
from chr_props import cylinder, torus
from chr_species_flora import BIO_GLOW

HALF_PI = math.pi / 2


def stole(b, body, sec, sg: int, z_lo: float, tint, width: float = 0.09, extra: float = 0.014,
          slot: str = "cloth") -> None:
    """斜披长巾：自 sg 侧肩头斜过胸前到对侧髋，再沿后背回到肩头；宽而扁，贴着身体。"""
    k = body.spec.height / 1.75
    zn = body.z_neck
    w_lo, _, _, cy_lo = sec(z_lo)
    x_lo = -sg * w_lo * 0.86
    front, back = [], []
    for i in range(7):
        s = i / 6
        z = lerp(z_lo, zn - 0.035, s)
        x = lerp(x_lo, sg * 0.12 * k, s)
        front.append(_surface_x(body, sec, z, x, extra))
        back.append(_surface_x(body, sec, z, x, extra, back=True))
    side = Vector((-sg * (w_lo + extra), cy_lo, z_lo))
    top = sec(zn + 0.02)
    peak = Vector((sg * 0.12 * k, top[3], zn + 0.035 * k))
    tube(b, [side] + front + [peak] + back[::-1] + [side], width * 0.5 * k, slot, tint, ("body",), segments=6,
         samples=28, ellipse=(0.16, 1.0), up_hint=(0, -1, 0))


def seed_satchel(b, body, side: str, sec, bag, strap, pods, z: float | None = None) -> None:
    """种荚挎囊：圆鼓的编织囊在 side 侧胯前，背带过对侧肩；囊底吊几颗种荚（pods 为颜色列表，可含 BIO_GLOW）。"""
    k = body.spec.height / 1.75
    sg = 1 if side == "L" else -1
    zz = z if z is not None else body.z_hipj + 0.01
    p, n = surface_at(body, sec, zz, -HALF_PI + sg * 1.05, 0.0)
    c = p + n * 0.045 * k
    region = ("bone", "hips")
    ellipsoid(b, c, (0.075 * k, 0.05 * k, 0.085 * k), "gear", bag, region, rings=6, segments=10,
              squash=lambda d: 1.0 - 0.18 * max(0.0, d.z))
    flap = (lambda u, v, cc: shade(bag(u, v, cc), 0.82)) if callable(bag) else shade(bag, 0.82)
    ellipsoid(b, c + Vector((0, 0, 0.055 * k)) + n * 0.012, (0.07 * k, 0.04 * k, 0.03 * k), "gear", flap,
              region, rings=4, segments=8)
    for i, col in enumerate(pods):
        a = -0.5 + 0.5 * i
        t = Vector((math.cos(a + (0 if sg > 0 else math.pi)), math.sin(a) * 0.4, 0)) * 0.035 * k
        top = c + t - Vector((0, 0, 0.07 * k))
        bot = top - Vector((0, 0, 0.05 + 0.02 * (i % 2)))
        cylinder(b, top, bot, 0.003, "gear", strap, region, segments=4)
        ellipsoid(b, bot - Vector((0, 0, 0.026)), (0.016, 0.016, 0.03), "gear", col, region, rings=4, segments=6)
    osg = -sg
    zn = body.z_neck
    front, back = [], []
    for i in range(7):
        s = i / 6
        z2 = lerp(c.z + 0.06, zn - 0.02, s)
        x2 = lerp(c.x * 0.8, osg * 0.12 * k, s)
        front.append(_surface_x(body, sec, z2, x2, 0.012))
        back.append(_surface_x(body, sec, z2, x2, 0.012, back=True))
    top = sec(zn + 0.02)
    peak = Vector((osg * 0.12 * k, top[3], zn + 0.04 * k))
    tube(b, front + [peak] + back[::-1], 0.012 * k, "gear", strap, ("body",), segments=5, samples=22,
         ellipse=(0.35, 1.0), up_hint=(0, -1, 0))


def root_staff(b, body, side: str, wood, knot, pod=BIO_GLOW, r: float = 0.016, lean=(0.0, -0.1, 1.0),
               top_extra: float = 0.06, seed: int = 5) -> Vector:
    """扭结根杖：略弯的杖身贯穿握点，杖头一团根结、三根下弯的短根爪，根结下吊一颗发光种荚；
    返回杖底静止位置（离地 0.16 m）。"""
    region = ("bone", f"hand.{side}")
    grip = grip_point(body, side)
    d = Vector(lean).normalized()
    lo = grip - d * ((grip.z - 0.16) / d.z)
    hi = grip + d * ((body.spec.height + top_extra - grip.z) / d.z)
    side_v = d.cross(Vector((0, 1, 0))).normalized()
    pts = [lo]
    for i, t in enumerate((0.3, 0.55, 0.8)):
        q = lo.lerp(hi, t)
        if abs((q - grip).length) > 0.08:
            q = q + side_v * (0.012 * math.sin(i * 2.1 + seed))
        pts.append(q)
    pts.append(hi)
    rings = lambda u, v, c: shade(wood, 0.78) if ((c - lo).dot(d) * 9.0) % 1.0 < 0.14 else wood
    tube(b, pts, lambda t: r * (1.0 + 0.3 * t), "gear", rings, region, segments=7, samples=9)
    k_c = hi + d * 0.02
    ellipsoid(b, k_c, (r * 3.2, r * 2.8, r * 2.6), "gear", knot, region, rings=5, segments=8)
    for i in range(3):
        a = 2.1 * i + 0.4
        o = Vector((math.cos(a), math.sin(a), 0))
        root = [k_c + o * r * 2.2, k_c + o * 0.07 + Vector((0, 0, 0.015)), k_c + o * 0.1 - Vector((0, 0, 0.07))]
        tube(b, root, lambda t: r * 0.7 * (1 - 0.7 * t), "gear", shade(knot, 0.85), region, segments=5,
             samples=5)
    hang = k_c + side_v * 0.03 - Vector((0, 0, r * 2.2))
    cylinder(b, hang, hang - Vector((0, 0, 0.05)), 0.0025, "gear", shade(knot, 0.7), region, segments=4)
    ellipsoid(b, hang - Vector((0, 0, 0.075)), (0.017, 0.017, 0.028), "gear", pod, region, rings=4, segments=6)
    return lo


def seedling_pot(b, body, side: str, clay, soil, stem, leaf, bud=BIO_GLOW) -> Vector:
    """幼苗陶钵：刚性跟随 side 手，位于双手握点之间；钵口土面上一株三叶幼苗、苗心一点发光芽。
    返回钵底中心（静止姿态）。"""
    region = ("bone", f"hand.{side}")
    gl, gr = grip_point(body, "L"), grip_point(body, "R")
    mid = gl.lerp(gr, 0.5)
    half = max(0.06, (gl - gr).length * 0.5 - 0.02)
    k = body.spec.height / 1.75
    bot = mid - Vector((0, 0, 0.07 * k))
    top = mid + Vector((0, 0, 0.05 * k))
    band = lambda u, v, c: shade(clay, 0.8) if abs(c.z - mid.z) < 0.012 else clay
    cylinder(b, bot, top, half * 0.78, "gear", band, region, segments=12, r_end=half * 1.02)
    torus(b, top, Vector((0, 0, 1)), half * 1.02, 0.009, "gear", shade(clay, 0.88), region, segments=12, sides=4)
    cylinder(b, top - Vector((0, 0, 0.012)), top - Vector((0, 0, 0.004)), half * 0.98, "gear", soil, region,
             segments=12)
    s0 = top - Vector((0, 0, 0.006))
    s1 = s0 + Vector((0.004, -0.006, 0.1 * k))
    cylinder(b, s0, s1, 0.005, "hair", stem, region, segments=5, r_end=0.003)
    for i in range(3):
        a = 2.1 * i + 0.3
        o = Vector((math.cos(a), math.sin(a), 0))
        base = s0.lerp(s1, 0.55 + 0.18 * i)
        tip = base + o * 0.06 + Vector((0, 0, 0.025))
        mid_l = base.lerp(tip, 0.5) + Vector((0, 0, 0.012))
        tube(b, [base, mid_l, tip], lambda t: 0.018 * math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.7 + 0.001, "hair",
             leaf, region, segments=6, ellipse=(1.0, 0.15), up_hint=tuple(o.cross(Vector((0, 0, 1)))))
    ellipsoid(b, s1, (0.008, 0.008, 0.011), "gear", bud, region, rings=3, segments=6)
    return bot


def cross_straps(b, body, sec, tint, width: float = 0.03, z_lo: float | None = None) -> None:
    """交叉胸带：两条编织带在胸前交叉、越过两肩，背后也交叉。"""
    zl = z_lo if z_lo is not None else body.z_waist
    for sg in (1, -1):
        stole(b, body, sec, sg, zl, tint, width=width, extra=0.012, slot="cloth")
