"""根庭最高决策者“青枝”（园护）的物种解剖与领袖装束。

核心职责：在根庭群众同一套物种解剖（chr_species_flora：8.5 头身细长体、绿褐斑驳的裸肩裸臂、无眼白、四片大叶冠、
          肘膝外侧树皮板、肩头与后颈的苔、锁骨/前臂孢子囊、细长裸腿配纤维裹腿）之上，给青枝更高、更完整的造型——
          头：平滑渐变的斑驳面皮（不出现逐面方块）、满虹膜的深绿眼、纤维头皮、四片更大的叶冠（每片一根骨）
          与冠心卷芽旁两片新叶；身：长及小腿的麦秆色编织内袍 + 灰绿植物染的开襟外袍（及膝、前襟敞开、深色镶边）、
          宽苔绿腰巾在左前打结垂两条巾尾、右胯水葫芦（她记“水账”）、左前胯一串刻痕木牍（水账签）、
          左后胯种荚囊（吊一颗菌光种荚）；手持园护灯杖：细长杖身顶端弯成钩，钩下吊一只编织笼，笼里一颗菌光种荚，
          钩下另抽两片新叶。
交互契约：`assemble(b, body)` 返回 sockets / bones（叶骨 leaf_0..3）/ hem_z / props（R 手杖底）；
          由 chr_roster_b 的 ROSTER_B 引用。发光只用 chr_species_flora.BIO_GLOW 且只在 gear 槽的孢子囊与种荚上。
约束与禁忌：不做树人、不做藤蔓乱缠；苔只在肩头与后颈；无眼白；gear 槽内除发光件外不用亮绿（避免被引擎误判为菌光），
          新叶与叶冠放 hair 槽。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

from chr_body import Head, neck
from chr_clothing import band, coat, hair_cap, hairline, surface_at
from chr_crowd_kit import grip_point
from chr_kit import c, hands, sockets, worn
from chr_mesh import box, ellipsoid, frame_matrix, lerp, mix, shade, smoothstep, tube
from chr_props import cylinder, torus
from chr_props_flora import seed_satchel
from chr_species_flora import (BIO_GLOW, bare_arms, bare_legs, bark, collar_sacs, fiber, leaf_crown, moss, mottle,
                               neck_skin, wraps)

HALF_PI = math.pi / 2
MOSS, MOSS_D = c("6A8A34"), c("445E28")
BARK, BARK_R = c("5E4A36"), c("3A2E22")
LEAF, RIB = c("3E7A3A"), c("9CC46C")
SASH = c("4F8E7A")
SOLE = c("2E2A22")
CORD = c("5A4A34")
WOOD = c("5E4A34")


def _sprout(b, base: Vector, d: Vector, length: float, width: float, leaf, region) -> None:
    """一片新叶：细窄叶片沿 d 伸出、叶尖微垂（hair 槽，刚性）。"""
    d = d.normalized()
    side = d.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
    tip = base + d * length - Vector((0, 0, 0.18 * length))
    mid = base.lerp(tip, 0.5) + Vector((0, 0, 0.08 * length))
    tube(b, [base, mid, tip], lambda t: width * 0.5 * math.sin(math.pi * (0.08 + 0.92 * t)) ** 0.7 + 0.001, "hair",
         leaf, region, segments=6, ellipse=(1.0, 0.14), up_hint=tuple(d.cross(side)))


def _head(b, body, skin, dark, light, iris, scalp, streak):
    """头颈：平滑斑驳面皮、满虹膜的眼、深色细眉、纤维头皮、四片大叶冠与冠心两片新叶；返回 (head, 叶骨)。"""
    head = Head(body, nose=0.72, jaw=0.94, fem=True)
    hs = head.hs
    # 面皮斑驳比群众更强、斑块更大（平滑着色后成为柔和的地衣斑，而不是逐面方块）
    mt = mottle(skin, shade(dark, 0.85), mix(light, c("C8C49A"), 0.5), 1.25, 0.95)
    lip = shade(dark, 0.8)
    rnd = random.Random(5)
    patches = []
    while len(patches) < 16:
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 0.6), rnd.uniform(-0.6, 1))).normalized()
        if d.y < -0.6 and abs(d.x) < 0.3 and d.z < 0.3:
            continue  # 眼、鼻、口所在的正脸中央保持干净，斑块落在额角、颧侧、下颌与头皮边缘
        col = (c("42542A"), c("B8B68A"), c("5E5034"))[len(patches) % 3]
        patches.append((d, rnd.uniform(0.24, 0.4), col))

    def tint(u, v, ctr):
        p = (ctr - head.c) / hs
        if p.y < -0.05 and abs(p.x) < 0.02 and -0.096 < p.z < -0.08:
            return lip
        col = mt(u, v, ctr)
        n = p.normalized()
        for d, r, pc in patches:
            ang = math.acos(max(-1.0, min(1.0, n.dot(d))))
            col = mix(col, pc, smoothstep(r, r * 0.6, ang))
        # 眼窝与眉弓深色（满虹膜的眼更深邃）
        de = math.hypot((abs(p.x) - 0.031) / 0.026, (p.z + 0.002) / 0.02)
        if p.y < -0.03:
            col = mix(col, shade(dark, 0.7), 0.55 * smoothstep(1.3, 0.8, de))
        return col
    start = len(b.faces)
    head.mesh(b, tint, cols=40, rows=30)
    b.mark_smooth(start)
    head.eyes(b, iris, iris, c("141A10"), all_iris=True, lid=shade(skin, 0.6), radius=0.0132)
    head.brows(b, shade(dark, 0.75), thick=0.75)
    start = len(b.faces)
    neck(b, body, mottle(skin, dark, light, 1.6, 0.65))
    b.mark_smooth(start)
    tex = lambda u, v, ctr: streak if math.sin((ctr.x - head.c.x) * 330 + ctr.y * 25) > 0.3 else scalp
    start = len(b.faces)
    hair_cap(b, head, tex, hairline(0.62, 0.22, -0.62), base=0.008, volume=0.009, back=0.006, rows=8, cols=40)
    b.mark_smooth(start)
    bones = leaf_crown(b, head, LEAF, RIB, 0.36, 0.15, seed=9, res=(8, 10))
    top = head.point(0.0, HALF_PI, 0.0)
    for sg in (1, -1):
        _sprout(b, top + Vector((sg * 0.006, 0.004, 0.03 * hs)), Vector((sg * 0.35, -0.2, 1.0)), 0.075, 0.03,
                mix(LEAF, RIB, 0.45), ("bone", "head"))
    return head, bones


def _gourd(b, body, sec) -> None:
    """水葫芦：右胯侧挂一只双肚葫芦（赭色、深色箍、木塞），系绳绕到腰巾。"""
    p, n = surface_at(body, sec, body.z_hipj - 0.03, -HALF_PI - 1.15, 0.0)
    region = ("bone", "hips")
    c0 = p + n * 0.06 - Vector((0, 0, 0.04))
    gourd = c("A0743E")
    ellipsoid(b, c0 - Vector((0, 0, 0.05)), (0.055, 0.055, 0.06), "gear", gourd, region, rings=6, segments=10)
    ellipsoid(b, c0 + Vector((0, 0, 0.035)), (0.035, 0.035, 0.04), "gear", shade(gourd, 0.92), region, rings=5,
              segments=9)
    torus(b, c0 + Vector((0, 0, 0.0)), Vector((0, 0, 1)), 0.03, 0.005, "gear", CORD, region, segments=9, sides=4)
    cylinder(b, c0 + Vector((0, 0, 0.068)), c0 + Vector((0, 0, 0.09)), 0.012, "gear", c("6A5438"), region, segments=6)
    tube(b, [c0 + Vector((0, 0, 0.075)), p.lerp(c0, 0.4) + Vector((0, 0, 0.1)), p + Vector((0, 0, 0.06))], 0.0035,
         "gear", CORD, region, segments=4, cap0=False, cap1=False)


def _ledger(b, body, sec) -> None:
    """水账签：左前胯一根短绳串着四片刻痕木牍（逐片长短不一，刻痕为深色细纹），挂在腰巾下缘。"""
    p, n = surface_at(body, sec, body.z_hipj - 0.02, -HALF_PI + 0.55, 0.018)
    region = ("bone", "hips")
    t = Vector((0, 0, 1)).cross(n).normalized()
    tube(b, [p - t * 0.045, p + n * 0.006 - Vector((0, 0, 0.02)), p + t * 0.045], 0.003, "gear", CORD, region,
         segments=4, cap0=False, cap1=False)
    for i in range(4):
        x = (i - 1.5) * 0.026
        top = p + t * x + n * 0.008 - Vector((0, 0, 0.022 + 0.004 * abs(i - 1.5)))
        L = 0.11 - 0.014 * (i % 3)
        ctr = top - Vector((0, 0, L / 2))
        m = frame_matrix(ctr, t, Vector((0, 0, 1)))
        box(b, m, (0.02, L, 0.006), "gear", c("B49A6E") if i % 2 else c("A08660"), region)
        for q in range(2 + i % 2):
            zz = top - Vector((0, 0, 0.025 + 0.028 * q))
            box(b, frame_matrix(zz + n * 0.0035, t, Vector((0, 0, 1))), (0.014, 0.004, 0.002), "gear",
                c("3A2C1E"), region)


def _lantern_staff(b, body, side: str = "R") -> Vector:
    """园护灯杖：细长杖身贯穿握点，顶端向前弯成钩；钩下吊一只编织小笼（四根笼条 + 上下箍），
    笼中一颗菌光种荚；钩根抽出两片新叶。返回杖底静止位置（离地 0.16 m）。"""
    region = ("bone", f"hand.{side}")
    grip = grip_point(body, side)
    d = Vector((0.0, -0.06, 1.0)).normalized()
    lo = grip - d * ((grip.z - 0.16) / d.z)
    hi = grip + d * ((body.spec.height + 0.08 - grip.z) / d.z)
    rings = lambda u, v, cc: shade(WOOD, 0.78) if ((cc - lo).dot(d) * 8.0) % 1.0 < 0.12 else WOOD
    hook = [hi + Vector((0, -0.02, 0.06)), hi + Vector((0, -0.08, 0.1)), hi + Vector((0, -0.15, 0.07)),
            hi + Vector((0, -0.17, 0.02))]
    tube(b, [lo, lo.lerp(hi, 0.5) + Vector((0.008, 0, 0)), hi] + hook, lambda t: 0.016 * (1.0 - 0.45 * t ** 2),
         "gear", rings, region, segments=7, samples=16)
    hang = hook[-1] - Vector((0, 0, 0.012))
    cylinder(b, hang, hang - Vector((0, 0, 0.05)), 0.0025, "gear", CORD, region, segments=4)
    cage_top, cage_bot = hang - Vector((0, 0, 0.05)), hang - Vector((0, 0, 0.16))
    torus(b, cage_top, Vector((0, 0, 1)), 0.026, 0.004, "gear", c("7A6444"), region, segments=8, sides=4)
    torus(b, cage_bot, Vector((0, 0, 1)), 0.02, 0.004, "gear", c("7A6444"), region, segments=8, sides=4)
    for i in range(4):
        a = HALF_PI * i + 0.4
        o = Vector((math.cos(a), math.sin(a), 0))
        tube(b, [cage_top + o * 0.026, cage_top.lerp(cage_bot, 0.5) + o * 0.04, cage_bot + o * 0.02], 0.0028, "gear",
             c("7A6444"), region, segments=4, cap0=False, cap1=False)
    ellipsoid(b, cage_top.lerp(cage_bot, 0.55), (0.022, 0.022, 0.036), "gear", BIO_GLOW, region, rings=5,
              segments=8)
    for sg in (1, -1):
        _sprout(b, hi + Vector((sg * 0.01, -0.01, 0.07)), Vector((sg * 0.8, 0.3, 0.5)), 0.08, 0.032,
                mix(LEAF, RIB, 0.3), region)
    return lo


def assemble(b, body):
    rnd = random.Random(19)
    skin, dark, light = c("7A8256"), c("526638"), c("A4A27A")
    mt = mottle(skin, dark, light, 1.0, 0.7)
    _, bones = _head(b, body, skin, dark, light, c("2E5A2A"), c("34402C"), c("56643C"))
    start = len(b.faces)
    neck_skin(b, body, mt)
    b.mark_smooth(start)
    moss(b, body, rnd, 9, 8, MOSS, MOSS_D, size=1.15)
    collar_sacs(b, body, 0.0095)
    bt = bark(BARK, BARK_R)
    bare_arms(b, body, mt, bt, BARK_R, rnd, sac_count=4, plates=5, plate_size=1.05)
    knee = body.joints["knee.L"].z
    ankle = body.joints["ankle.L"].z
    under_c = c("B4A47A")
    hem_in = ankle + 0.15
    coat(b, body, body.z_armpit - 0.04, hem_in, 0.02, fiber(worn(under_c, 0.12)), drape=0.7, flare=0.2,
         overlap=_wrap(body, 0.06, 0.02, knee + 0.05), lining=c("6A5E40"), cols=24, rows=18)
    over_c = c("56644C")
    hem_out = ankle + 0.3
    trim = shade(over_c, 0.6)
    over_f = fiber(worn(over_c), 0.86)
    over = lambda u, v, ctr: trim if (ctr.z < hem_out + 0.035 or v < 0.025 or v > 0.975) else over_f(u, v, ctr)
    osec = coat(b, body, body.z_armpit - 0.02, hem_out, 0.034, over, drape=0.75, flare=0.26,
                overlap=lambda z: 0.05 - 0.17 * smoothstep(body.z_waist - 0.04, body.z_hipj - 0.25, z),
                lining=c("3A4232"), cols=26, rows=20)
    band(b, body, osec, body.z_waist - 0.02, 0.07, 0.016, fiber(SASH, 0.86), slot="cloth", cols=26)
    _sash_knot(b, body, osec)
    _gourd(b, body, osec)
    _ledger(b, body, osec)
    seed_satchel(b, body, "L", osec, fiber(c("8A6E48")), CORD, [c("6A5434"), BIO_GLOW, c("7A6040")],
                 z=body.z_hipj - 0.04)
    bare_legs(b, body, mt, bt, BARK_R, wraps(c("A89A72"), c("8A7C58")), fiber(c("7A6A4A")), SOLE, rnd,
              wrap_top=0.4, plates=4, plate_size=1.05)
    hp = hands(b, body, skin, curl=[0.3, 0.8], back_tint=lambda p: mt(0, 0, p), finger_res=(6, 6))
    lo = _lantern_staff(b, body, "R")
    return {"sockets": sockets(body, hp, 0.16), "bones": bones, "hem_z": hem_in,
            "props": {"R": {"kind": "staff", "anchor": lo}}}


def _wrap(body, closed, split, split_from):
    """裹袍叠门：腰以上 closed 叠门，split_from 以下逐渐分开（行走时露出裹腿）。"""
    def ov(z):
        if z < split_from:
            t = min(1.0, (split_from - z) / 0.3)
            return closed - (closed + split) * (t * t * (3 - 2 * t))
        return closed
    return ov


def _sash_knot(b, body, sec) -> None:
    """腰巾结：左前一枚扁结 + 两条垂到大腿中部的巾尾（宽扁、末端略散）。"""
    k = body.spec.height / 1.75
    z = body.z_waist - 0.02
    p, n = surface_at(body, sec, z, -HALF_PI + 0.42, 0.026)
    region = ("body",)
    ellipsoid(b, p + n * 0.012, (0.04, 0.022, 0.032), "cloth", shade(SASH, 0.85), region, rings=4, segments=8,
              basis=n.to_track_quat("Y", "Z").to_matrix())
    for i, (dx, L) in enumerate(((-0.02, 0.3), (0.025, 0.24))):
        t = Vector((0, 0, 1)).cross(n).normalized()
        top = p + n * 0.016 + t * dx
        pts = [top]
        for s in (0.33, 0.66, 1.0):
            zz = z - L * k * s
            q, qn = surface_at(body, sec, max(zz, body.z_crotch - 0.25), -HALF_PI + 0.42 + dx * 2, 0.03 + 0.01 * s)
            pts.append(Vector((q.x + t.x * dx, q.y, zz)))
        tube(b, pts, lambda tt: lerp(0.026, 0.032, tt), "cloth", fiber(shade(SASH, 0.95 - 0.08 * i), 0.86), region,
             segments=6, samples=8, ellipse=(1.0, 0.2), up_hint=tuple(n))
