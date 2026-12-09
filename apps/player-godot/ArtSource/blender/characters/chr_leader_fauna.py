"""巡裔最高决策者“追风”（迁徙向导）的物种解剖与领袖装束。

核心职责：在巡裔群众同一套物种解剖（chr_species_fauna：三节后掠长耳、角芽、短毛纹、趾行腿、爪形裹足、
          毛边披风、骨扣、结绳记路索）之上，给追风更“像巡裔、更像领袖”的造型——
          头：不戴发帽，整颗头是短毛色斑（额顶到后颈的深色脊线、浅色口鼻与下巴、宽深色鼻垫、内眼角泪纹、
          琥珀色深巩膜大眼）、口鼻微微前探、颧侧两簇向后的颊毛、脊鬃一路延到颈根、更长的后掠耳（左耳两枚骨环）
          与角芽；身：高瘦趾行，内着毛染长袖、外披及膝分衩长袍（浅色毛边下摆）、重毛披风（背心一道深色脊纹、
          右前缘锈红路标布）、胸前 X 形挽带与三枚骨扣、腰间结绳记路索与号角、皮护臂；
          手持向导旗杖：高过头顶的长杖，杖头横档垂下结绳与路标布条。
交互契约：`assemble(b, body)` 返回 sockets / bones（耳骨）/ hem_z / props（R 手杖底）；
          由 chr_roster_b 的 ROSTER_B 引用；BodySpec 需给 heel_raise / hock_back（趾行）。
约束与禁忌：不做兽头（只在人形脸上做色斑与 ≤1 cm 的口鼻前探）、不加尾巴；毛色只用顶点色；锈红只做小面积路标。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_body import Head, neck
from chr_clothing import band, coat, collar, shell, surface_at
from chr_crowd_kit import bracers, grip_point, neck_point, route_bag, sash
from chr_kit import arms, c, coat_overlap, hands, sockets, worn
from chr_mesh import box, ellipsoid, frame_matrix, gauss, lerp, mix, shade, smoothstep, tube
from chr_props import cylinder, torus
from chr_species_fauna import (bands, digi_legs, fur, fur_at, horn_buds, mantle, route_cords, route_staff,
                               toggle_loops)

HALF_PI = math.pi / 2
RUST = c("A44A34")
BONE = c("DED2B6")
CREAM = c("CABDA0")
SLATE = c("5E7A8A")
OCHRE = c("A08850")
LEATHER = c("3E2E22")
CLAW = c("2A221C")
SOLE = c("2A221C")
STAFF_TOP = 0.22


class FaunaHead(Head):
    """人形头面上的巡裔特征：口鼻区域微微前探（≤ muzzle·hs）、颧骨略宽、鼻梁更平。"""

    def __init__(self, body, muzzle: float = 0.009, **kw):
        super().__init__(body, **kw)
        self.muzzle = muzzle

    def local(self, theta: float, phi: float) -> Vector:
        p = super().local(theta, phi) / self.hs
        if p.y < 0.0:
            front = smoothstep(-0.02, -0.07, p.y)
            w = gauss(p.x, 0.03) * smoothstep(-0.122, -0.088, p.z) * smoothstep(-0.012, -0.05, p.z)
            p.y -= self.muzzle * w * front
            p.x *= 1.0 + 0.045 * gauss(p.z + 0.035, 0.025) * front
        return p * self.hs


def _face_marks(head, coat, dark, pale, nose_pad):
    """头面色斑（局部坐标 / hs）：脊线与鼻垫为硬边，其余（口鼻浅斑、眼周深毛、眉骨、颊侧浅毛）
    用随距离渐变的混色，避免低分辨率网格上出现“像素面具”。"""
    fc = fur(coat)
    deep = shade(coat, 0.86)
    face = lambda ctr: deep if math.sin(ctr.x * 310 + ctr.z * 47) * math.sin(ctr.y * 270 - ctr.z * 61) < 0.5 \
        else shade(deep, 0.94)

    def t(u, v, ctr):
        p = (ctr - head.c) / head.hs
        ax = abs(p.x)
        if (p.y > 0.015 or p.z > 0.05) and ax < 0.02 + 0.012 * smoothstep(0.07, 0.0, p.z) and p.z > -0.12:
            return dark
        front = p.y < -0.04
        if not front:
            return fc(u, v, ctr)
        col = face(ctr)
        # 口鼻与下巴：以嘴为中心的椭圆浅斑（鼻垫与嘴线另做几何，见 _muzzle_details）
        dm = math.hypot(ax / 0.042, (p.z + 0.088) / 0.034)
        col = mix(col, pale, smoothstep(1.3, 0.7, dm))
        # 鼻梁深毛：额顶脊线顺鼻梁一直到鼻垫
        col = mix(col, mix(coat, dark, 0.8), smoothstep(0.022, 0.01, ax) * smoothstep(-0.05, -0.02, p.z)
                  * smoothstep(0.07, 0.035, p.z))
        # 浅色眼圈与眉骨深毛
        de = math.hypot((ax - 0.031) / 0.024, (p.z + 0.007) / 0.018)
        col = mix(col, mix(coat, pale, 0.8), smoothstep(1.45, 1.0, de) * smoothstep(0.012, 0.02, ax))
        db = math.hypot((ax - 0.036) / 0.028, (p.z - 0.02) / 0.01)
        col = mix(col, mix(coat, dark, 0.7), 0.9 * smoothstep(1.3, 0.8, db))
        return col
    return t


def _muzzle_details(b, head, pad, line) -> None:
    """清晰的口鼻细节（不受面片分辨率影响）：鼻尖上一块微凸的倒梯形深色鼻垫与一条人形嘴线（两端只微微下收），
    都刚性跟随头骨。不画人中线与“人”字形口裂——那是兽嘴的读法，规格禁止兽头人身。"""
    hs = head.hs
    region = ("bone", "head")
    tip = head.lookup(0.0, -0.05)
    n = Vector((0, -1, 0.15)).normalized()
    # 鼻垫是贴在人形鼻尖上的一层薄壳（宽不超过鼻翼、几乎不凸出），读作“深色毛皮鼻头”，而不是兽类的圆鼻球。
    ellipsoid(b, tip - n * 0.0035 * hs + Vector((0, 0, 0.001 * hs)), (0.0135 * hs, 0.0065 * hs, 0.0075 * hs), "skin",
              pad, region, rings=5, segments=10, squash=lambda d: 1.0 - 0.3 * max(0.0, -d.z) * abs(d.x))
    lift = lambda p: p + (p - head.c).normalized() * 0.0012 * hs
    for sg in (1, -1):
        pts = [lift(head.lookup(sg * x, z)) for x, z in ((0.0, -0.086), (0.013, -0.0865), (0.024, -0.0885))]
        tube(b, pts, lambda t: 0.0017 * hs * (1.0 - 0.4 * t), "skin", line, region, segments=4, cap0=True,
             cap1=True)


def _ears(b, head, outer, inner, tip, length: float, width: float) -> list:
    """领袖长耳：叶尖形（最宽处在近根 1/3、尖端收成一点），自头侧高处向后、向外、向上斜掠；
    耳面朝外侧、内侧浅毛、外缘与耳尖深色；骨名同 chr_species_fauna.fauna_ears（三节）。"""
    bones = []
    for sg, side in ((1, "L"), (-1, "R")):
        root = head.point(-HALF_PI + sg * 1.66, 0.62, -0.008)
        d = Vector((sg * 0.58, 0.74, 0.36)).normalized()
        pts, dd = [root], d.copy()
        for i in range(3):
            dd = (dd + Vector((-sg * 0.03, 0.12, -0.055 * (1 + i)))).normalized()
            pts.append(pts[-1] + dd * length / 3)
        names = [f"ear_base.{side}", f"ear_mid.{side}", f"ear_tip.{side}"]
        region = ("chain", [root - d * 0.02, *pts], ["head", *names], [0.01, 0.02, 0.02])
        # 耳面法线在“朝上”与“朝外”之间（斜俯视与正面头像都能看到耳面，而不是一条边）
        normal = Vector((sg * 0.72, -0.15, 0.68)).normalized()

        def tnt(u, v, c, inner=inner):
            if u > 0.78:
                return tip
            cv = math.cos(2 * math.pi * v)
            if abs(math.sin(2 * math.pi * v)) > 0.8 and u > 0.25:
                return shade(outer, 0.72)
            return inner if cv > 0.3 else (shade(outer, 0.9) if cv < -0.3 else outer)

        def w(t):
            rise = 0.6 + 0.4 * math.sin(HALF_PI * min(1.0, t / 0.33))
            return width * 0.5 * rise * (1.0 - t ** 1.7) + 0.0018
        tube(b, pts, w, "skin", tnt, region, segments=10, samples=13, ellipse=(0.2, 1.0), up_hint=tuple(normal),
             cap0=True, cap1=True)
        for i in range(3):
            bones.append((names[i], pts[i], pts[i + 1], "head" if i == 0 else names[i - 1]))
    return bones


def _head(b, body, coat, dark, pale, mane, iris, horn):
    hs = body.hs
    head = FaunaHead(body, muzzle=0.009, nose=0.78, jaw=0.96, fem=False)
    start = len(b.faces)
    head.mesh(b, _face_marks(head, coat, dark, pale, c("2C221C")), cols=40, rows=30)
    b.mark_smooth(start)
    _muzzle_details(b, head, c("2A201A"), c("3A2A20"))
    head.eyes(b, c("5A4430"), iris, c("140F0C"), lid=shade(coat, 0.55), radius=0.0138, iris_frac=0.62)
    fc = fur(coat)
    start = len(b.faces)
    neck(b, body, lambda u, v, ctr: dark if (ctr.y > 0.055 and abs(ctr.x) < 0.024) else
         (mix(coat, pale, 0.6) if ctr.y < -0.03 and abs(ctr.x) < 0.03 else fc(u, v, ctr)))
    b.mark_smooth(start)
    _crest(b, body, head, dark, mane)
    for sg in (1, -1):
        # 颊毛：颧侧两片贴脸向后下方的扁平毛簇，让正面轮廓在下颌处变宽
        for i, (zz, a, ln) in enumerate(((-0.056, -0.15, 0.034), (-0.078, -0.5, 0.028))):
            root = head.lookup(sg * 0.064, zz, side="side", y_hint=-0.015)
            d = Vector((sg * 0.55, 0.8, a)).normalized()
            tip = root + d * ln * hs
            tint = mix(coat, pale, 0.3 + 0.25 * i)
            tube(b, [root - d * 0.01, root.lerp(tip, 0.5) + Vector((sg * 0.003, 0, 0)), tip],
                 lambda t: 0.017 * hs * (1.0 - 0.85 * t) + 0.0008, "hair", tint, ("bone", "head"),
                 segments=6, ellipse=(0.32, 1.0), up_hint=(sg, -0.3, 0), cap0=True, cap1=True)
    bones = _ears(b, head, coat, mix(coat, pale, 0.6), dark, 0.31, 0.092)
    p0 = bones[0][1].lerp(bones[0][2], 0.55)
    ax = (bones[0][2] - bones[0][1]).normalized()
    for i, col in enumerate((BONE, RUST)):
        torus(b, p0 + ax * 0.03 * i, ax, 0.016 + 0.003 * i, 0.0035, "gear", col, ("bone", "ear_base.L"),
              segments=8, sides=4)
    horn_buds(b, head, horn, length=0.062, r=0.0145)
    return head, bones


def _crest(b, body, head, dark, mane) -> None:
    """脊鬃：自额顶沿中线越过头顶、后脑直到颈根的一道锯齿状短鬃（深色芯、鬃尖略浅）。"""
    hs = head.hs
    pts = [head.point(-HALF_PI, a, 0.01 * hs) for a in (0.9, 1.15, 1.38)]
    pts += [head.point(HALF_PI, a, 0.012 * hs) for a in (1.35, 1.0, 0.65, 0.3, -0.05, -0.4)]
    for z in (head.c.z - 0.08 * hs, body.z_neck + 0.04, body.z_neck - 0.005):
        p, n = neck_point(body, z, math.pi)
        pts.append(p + n * 0.014)
    top = head.c.z - 0.06 * hs
    tint = lambda u, v, ctr: mane if math.cos(2 * math.pi * v) < -0.6 else dark
    tube(b, pts, lambda t: (0.013 * hs * (1.0 - 0.45 * t) + 0.003) * (1.0 + 0.35 * abs(math.sin(t * 19.0))),
         "hair", tint, lambda p: ("head",) if p.z > top else ("neck",), segments=6, samples=24,
         ellipse=(0.9, 1.35), up_hint=(1, 0, 0), cap0=True, cap1=True)


def _guide_standard(b, body, wood, cord_cols) -> Vector:
    """向导旗杖：路标杖加高到头顶以上，杖头下方一根横档，横档垂下几股结绳与一条锈红布；返回杖底。"""
    lo = route_staff(b, body, "R", wood, [RUST, CREAM, SLATE], r=0.017, carved=shade(wood, 0.72),
                     knob=c("B8A27A"), top_extra=STAFF_TOP, lean=(0.0, -0.07, 1.0))
    region = ("bone", "hand.R")
    grip = grip_point(body, "R")
    d = Vector((0.0, -0.07, 1.0)).normalized()
    hi = grip + d * ((body.spec.height + STAFF_TOP - grip.z) / d.z)
    bar_c = hi - d * 0.26
    side = Vector((1, 0, 0))
    a, e = bar_c - side * 0.17, bar_c + side * 0.17
    cylinder(b, a, e, 0.012, "gear", shade(wood, 0.85), region, segments=6)
    for p in (a, e):
        ellipsoid(b, p, (0.017, 0.017, 0.017), "gear", BONE, region, rings=4, segments=6)
    anchors = [a.lerp(e, 0.3 + 0.13 * i) - Vector((0, 0, 0.012)) for i in range(5)]
    route_cords(b, anchors, cord_cols, length=0.26, region=region, knots=3)
    # 外端一面锈红路标旗（远看是杖头的一块色标），内端一束浅色记路布条
    flag = a + side * 0.035 - Vector((0, 0, 0.012))
    box(b, frame_matrix(flag - Vector((0, 0, 0.16)), Vector((0, 0, 1)), side), (0.3, 0.085, 0.006), "gear", RUST,
        region)
    box(b, frame_matrix(flag - Vector((0, 0, 0.16)) + side * 0.045 + Vector((0, -0.004, 0)), Vector((0, 0, 1)), side),
        (0.3, 0.012, 0.007), "gear", CREAM, region)
    return lo


def assemble(b, body):
    coat_c, dark, pale = c("A07850"), c("33251A"), c("DDCDAA")
    head, bones = _head(b, body, coat_c, dark, pale, c("5A4030"), c("C88E2A"), c("BCA67E"))
    z_top = body.z_neck + 0.036
    knee = body.joints["knee.L"].z
    tunic_c = c("7A6248")
    shell(b, body, z_top, body.z_hipj - 0.1, 0.02, fur(worn(tunic_c), 0.9), drape=0.6)
    collar(b, body, "stand", shade(tunic_c, 0.8), gap=0.3, height=0.04)
    robe_c = c("5E4632")
    hem = knee - 0.07
    trim = fur(c("D2C29E"), 0.85)
    robe = lambda u, v, ctr: trim(u, v, ctr) if ctr.z < hem + 0.045 else worn(robe_c, 0.12)(u, v, ctr)
    coat(b, body, z_top - 0.004, hem, 0.036, robe, drape=0.72, flare=0.2,
         overlap=coat_overlap(body, v_open=0.04, closed=0.055, split=0.09, split_from=body.z_hipj + 0.03),
         lining=c("3A2C20"), cols=28, rows=22)
    sleeve_t = worn(c("5A4430"))
    arms(b, body, sleeve_t, 0.026, cuff=(fur(c("CDBD98")), 0.01), res=(12, 14))
    bracers(b, body, 0.026, c("4A3828"), CREAM)
    hide = fur(worn(c("7A6248")), 0.88)

    def mantle_t(u, v, ctr):
        if ctr.y > 0.03 and abs(ctr.x) < 0.06:
            return dark
        if ctr.x < -0.09 and ctr.y < -0.02 and ctr.z < body.z_chest + 0.02:
            return RUST
        return hide(u, v, ctr)
    mantle(b, body, body.z_neck + 0.078, 0.38, 0.5, 0.08, mantle_t, fur(c("CFBE9A")), shag=0.07, asym=0.24,
           front_gap=0.62, cols=36, rows=14, seed=5, hem_smooth=0.8, roundness=1.0, arm_follow=0.22)
    hsec = lambda z: body.garment(z, 0.05, 0.72)
    rope = lambda u, v, ctr: RUST if (u * 11) % 1.0 < 0.12 else (c("8A7448") if math.sin(u * 170) > 0.3
                                                                  else c("B09A6A"))
    sash(b, body, hsec, 1, body.z_waist - 0.04, rope, r=0.014, extra=0.016, flat=0.85)
    sash(b, body, hsec, -1, body.z_waist - 0.02, LEATHER, r=0.016, extra=0.012, flat=0.4)
    toggle_loops(b, body, lambda z: body.garment(z, 0.07, 0.72),
                 [(body.z_chest + dz, -HALF_PI - 0.3) for dz in (0.05, -0.05, -0.15)], BONE, LEATHER)
    bsec = lambda z: body.garment(z, 0.04, 0.72)
    band(b, body, bsec, body.z_hipj + 0.03, 0.055, 0.012, LEATHER, cols=26)
    band(b, body, bsec, body.z_hipj + 0.03, 0.016, 0.02, OCHRE, cols=26)
    route_bag(b, body, bsec, body.z_hipj - 0.02, -HALF_PI + 1.0, c("6E5440"), [CREAM, RUST, OCHRE])
    anchors = [surface_at(body, bsec, body.z_hipj + 0.0, -HALF_PI - 0.62 - 0.085 * i, 0.016)[0] for i in range(6)]
    route_cords(b, anchors, [RUST, CREAM, RUST, dark, SLATE, CREAM], length=0.26, knots=4)
    _horn(b, body, bsec)
    digi_legs(b, body, c("4E463A"), bands(c("7E705A"), c("6E604C"), 26.0, 6.0), coat_c, c("6A5A48"), SOLE, CLAW)
    claw = lambda idx, u: CLAW if u > 0.85 else None
    hp = hands(b, body, coat_c, curl=[0.35, 0.8], finger_tint=claw, back_tint=fur_at(coat_c), finger_res=(6, 6))
    lo = _guide_standard(b, body, c("6E5438"), [RUST, CREAM, SLATE, RUST, CREAM])
    return {"sockets": sockets(body, hp, 0.17), "bones": bones, "hem_z": hem,
            "props": {"R": {"kind": "staff", "anchor": lo}}}


def _horn(b, body, sec) -> None:
    """召集号角：左胯后侧挂一支弯牛角（角质色，口沿与吹嘴骨色），号绳系在腰带上。"""
    k = body.spec.height / 1.75
    p, n = surface_at(body, sec, body.z_hipj - 0.04, HALF_PI - 1.15, 0.03)
    region = ("bone", "hips")
    t = Vector((0, 0, 1)).cross(n).normalized()
    pts = [p + t * 0.07 * k - Vector((0, 0, 0.02)), p + t * 0.02 * k - Vector((0, 0, 0.05)),
           p - t * 0.04 * k - Vector((0, 0, 0.045)), p - t * 0.08 * k - Vector((0, 0, 0.01))]
    ring = lambda u, v, ctr: shade(c("8A7454"), 0.75) if (u * 6) % 1.0 < 0.18 else c("B8A27A")
    tube(b, pts, lambda u: lerp(0.026, 0.009, u), "gear", ring, region, segments=8, samples=8, cap0=True, cap1=True)
    cylinder(b, pts[0] - (pts[1] - pts[0]).normalized() * 0.004, pts[0] + (pts[1] - pts[0]).normalized() * 0.012,
             0.029, "gear", BONE, region, segments=8)
    tube(b, [pts[0] + Vector((0, 0, 0.02)), p + Vector((0, 0, 0.06)), pts[-1] + Vector((0, 0, 0.012))], 0.004,
         "gear", LEATHER, region, segments=4, cap0=False, cap1=False)
