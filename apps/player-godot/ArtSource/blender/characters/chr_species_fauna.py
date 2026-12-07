"""巡裔（地球动物谱系后裔）的物种解剖与迁徙装备。

核心职责：生成巡裔可在 30–60 m 斜俯视下辨认的物种特征——三节后掠长耳、角质小角芽、短毛纹理、头顶到后颈的
          深色脊线与短鬃、趾行下肢（抬起的跗关节、可见的跟点、宽爪形裹足），以及为迁徙而设的单手可系装备：
          毛边斗篷与重毛披风、骨扣绳环、背架与捆卷、结绳记路索、路标杖与长老雕杖。
交互契约：函数写入 chr_mesh.Builder；区域元组同 chr_rig（刚性件 ("bone", 骨名)）；颜色为线性 RGB 或
          tint(u, v, 中心点) 函数；`fauna_head` 与 `fauna_ears` 返回追加骨骼 (名, 头, 尾, 父)；
          `route_staff` 返回杖底静止位置，供 chr_anim_rest 的持物规则使用；趾行腿需 BodySpec 的 heel_raise/hock_back。
约束与禁忌：不做兽头吻部、不加尾巴（设定没有）；毛色只用顶点色斑纹，不做毛发片；装备只做体块，不出现文字与标识。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

from chr_clothing import arc_profile, hairline, shell, surface_at
from chr_crowd_kit import grip_point, low_hair, neck_point, pack_straps
from chr_kit import figure
from chr_mesh import box, catmull, ellipsoid, frame_matrix, grid, lerp, mix, resample, shade, smoothstep, tube
from chr_props import cylinder, satchel, torus

HALF_PI = math.pi / 2


def _base(t, u, v, c):
    return t(u, v, c) if callable(t) else t


def fur(base, streak: float = 0.86):
    """短毛：沿身体纵向的细碎深浅斑纹。"""
    def t(u, v, c):
        col = _base(base, u, v, c)
        n = math.sin(c.x * 310 + c.z * 47) * math.sin(c.y * 270 - c.z * 61 + c.x * 13)
        return shade(col, streak) if n > 0.35 else (shade(col, 1.06) if n < -0.55 else col)
    return t


def fur_at(base):
    """单参数版本（手背 back_tint 只传位置）。"""
    f = fur(base)
    return lambda p: f(0.0, 0.0, p)


def bands(a, b_col, freq: float = 30.0, slant: float = 9.0):
    """绑腿/裹布：斜向交错的布条。"""
    return lambda u, v, c: a if ((c.z * freq + c.x * slant) % 1.0) < 0.5 else b_col


# ---------------------------------------------------------------------------
# 头部
# ---------------------------------------------------------------------------

def fauna_head(b, body, coat, dark, pale, mane, iris, horn, ear=(0.25, 0.08), ear_lift=0.2, ear_droop=0.08,
               muzzle=None, inner=None, tip=None):
    """巡裔头颈：短毛脸（浅色口鼻下巴、深色鼻垫）、脊线短鬃、三节后掠长耳与角芽；返回 (head, 耳骨)。"""
    muzzle = muzzle or mix(coat, pale, 0.7)
    fc = fur(coat)

    def marks(p):
        ax = abs(p.x)
        if (p.y > 0.02 or p.z > 0.05) and ax < 0.024 and p.z > -0.12:
            return dark
        if p.y < -0.078 and ax < 0.014 and -0.064 < p.z < -0.042:
            return dark
        if p.y < -0.045 and p.z < -0.042 and ax < 0.042 - 0.1 * max(0.0, -0.06 - p.z):
            return None if (ax < 0.021 and -0.097 < p.z < -0.077) else muzzle
        if p.y < -0.04 and ax < 0.06 and -0.1 < p.z < 0.03:
            return None
        return fc(0, 0, p) if p.y > -0.04 else None

    def neck_t(u, v, ctr):
        return dark if (ctr.y > 0.055 and abs(ctr.x) < 0.026) else fc(u, v, ctr)
    head = figure(b, body, coat, iris, dark, lip=shade(coat, 0.62), marks=marks, ears=False, nose=0.82,
                  neck_tint=neck_t, jaw=0.95, eye_radius=0.0132, head_res=(30, 22))
    hs = head.hs
    stripe = lambda u, v, ctr: dark if abs(ctr.x - head.c.x) < 0.024 * hs else mane
    low_hair(b, head, stripe, hairline(0.6, 0.5, -0.95), base=0.009, volume=0.01, back=0.01)
    _crest(b, body, head, dark)
    bones = fauna_ears(b, head, coat, inner or mix(coat, pale, 0.5), tip or dark, ear[0], ear[1], ear_lift,
                       ear_droop)
    horn_buds(b, head, horn)
    return head, bones


def _crest(b, body, head, tint) -> None:
    """短鬃：自额顶沿中线越过头顶、后脑直到后颈根部的一道低矮毛脊。"""
    hs = head.hs
    pts = [head.point(-HALF_PI, a, 0.012 * hs) for a in (0.95, 1.25)]
    pts += [head.point(HALF_PI, a, 0.012 * hs) for a in (1.3, 0.9, 0.45, 0.0, -0.4)]
    for z in (head.c.z - 0.07 * hs, body.z_neck + 0.02):
        p, n = neck_point(body, z, math.pi)
        pts.append(p + n * 0.012)
    top = head.c.z - 0.06 * hs
    tube(b, pts, lambda t: 0.012 * hs * (1.0 - 0.5 * t) + 0.003, "hair", tint,
         lambda p: ("head",) if p.z > top else ("neck",), segments=5, samples=14, ellipse=(1.5, 0.75),
         up_hint=(1, 0, 0), cap0=True, cap1=True)


def fauna_ears(b, head, outer, inner, tip, length: float = 0.25, width: float = 0.08, lift: float = 0.2,
               droop: float = 0.08, res=(8, 10)) -> list:
    """三节后掠长耳（米制长度/宽度）：叶形扁截面，沿头侧向后上方平展，耳面朝上外侧，内侧浅毛、耳尖深色；
    骨名与 chr_props.long_ears 一致（ear_base/mid/tip），动画的耳抖逻辑通用。"""
    bones = []
    for sg, side in ((1, "L"), (-1, "R")):
        root = head.point(-HALF_PI + sg * 1.62, 0.55, -0.008)
        d = Vector((sg * 0.4, 0.85, lift)).normalized()
        pts, dd = [root], d.copy()
        for i in range(3):
            dd = (dd + Vector((-sg * 0.04, 0.08, -droop * (1 + i)))).normalized()
            pts.append(pts[-1] + dd * length / 3)
        names = [f"ear_base.{side}", f"ear_mid.{side}", f"ear_tip.{side}"]
        region = ("chain", [root - d * 0.02, *pts], ["head", *names], [0.01, 0.02, 0.02])
        normal = Vector((sg * 0.6, -0.12, 0.8)).normalized()

        def tnt(u, v, c, inner=inner):
            if u > 0.8:
                return tip
            cv = math.cos(2 * math.pi * v)
            return inner if cv > 0.35 else (shade(outer, 0.9) if cv < -0.35 else outer)
        tube(b, pts, lambda t: width * 0.5 * math.sin(math.pi * (0.12 + 0.86 * t)) ** 0.75 + 0.003, "skin", tnt,
             region, segments=res[0], samples=res[1], ellipse=(0.22, 1.0), up_hint=tuple(normal), cap0=True,
             cap1=True)
        for i in range(3):
            bones.append((names[i], pts[i], pts[i + 1], "head" if i == 0 else names[i - 1]))
    return bones


def horn_buds(b, head, tint, length: float = 0.055, r: float = 0.013) -> None:
    """角质小角芽：额顶两侧向后上方弯的短锥，带一圈圈生长纹。"""
    ring = lambda u, v, c: shade(tint, 0.8) if (u * 5) % 1.0 < 0.3 else tint
    for sg in (1, -1):
        p = head.point(-HALF_PI + sg * 0.45, 0.98, -0.004)
        n = (p - head.c).normalized()
        d = (n + Vector((sg * 0.12, 0.6, 0.1))).normalized()
        pts = [p - d * 0.006, p + d * length * 0.45, p + d * length * 0.8 + Vector((0, 0.01, -0.004)),
               p + d * length + Vector((0, 0.022, -0.012))]
        tube(b, pts, lambda t: r * (1.0 - 0.82 * t), "hair", ring, ("bone", "head"), segments=7, samples=5,
             cap0=True, cap1=True)


# ---------------------------------------------------------------------------
# 趾行下肢
# ---------------------------------------------------------------------------

def digi_legs(b, body, trousers, wraps, coat, paw, sole, claw, off: float = 0.014, hock_fur=None) -> None:
    """趾行腿：马裤到膝下、小腿裹绑腿到跗关节，跗关节后凸跟点与跖部为短毛，脚为宽爪形裹足（三趾+爪尖）。"""
    k = body.spec.height / 1.75
    kl = k * body.spec.limb
    jt = body.spec.joint_thick
    fc = fur(coat)
    for s, sg in (("L", 1), ("R", -1)):
        j = body.joints
        hip, knee, ank, ball, toe = (j[f"{n}.{s}"] for n in ("hip", "knee", "ankle", "ball", "toe"))
        region = ("leg", s)
        top = hip + Vector((-sg * 0.03, 0.005, 0.11))
        ctrl = [top, hip, hip.lerp(knee, 0.5), knee, knee.lerp(ank, 0.22)]
        prof = arc_profile(ctrl, [0.104, 0.098, 0.084, 0.066 * jt, 0.06])
        pts = resample(catmull(ctrl, 6), 11)
        tube(b, pts, lambda t: prof(t) * kl + off, "cloth", trousers, region, segments=10, cap0=True, cap1=False,
             ellipse=(1.0, 1.08), up_hint=(1, 0, 0))
        ctrl = [knee.lerp(ank, 0.14), knee.lerp(ank, 0.4), knee.lerp(ank, 0.75), ank + Vector((0, -0.004, 0.026))]
        prof = arc_profile(ctrl, [0.062, 0.06, 0.05, 0.044])
        tube(b, resample(catmull(ctrl, 5), 8), lambda t: prof(t) * kl + off + 0.004, "cloth", wraps, region,
             segments=9, cap0=True, cap1=True, ellipse=(1.0, 1.08), up_hint=(1, 0, 0))
        heel = ank + Vector((0, 0.03 * k, 0.004))
        ellipsoid(b, heel, (0.03 * kl, 0.034 * kl, 0.036 * kl), "skin", hock_fur or fc, region, rings=4, segments=7)
        ctrl = [ank + Vector((0, 0.0, 0.01)), ank.lerp(ball, 0.5), ball + Vector((0, 0.012, 0.018))]
        tube(b, ctrl, lambda t: lerp(0.04, 0.032, t) * kl, "skin", fc, region, segments=8, samples=5, cap0=True,
             cap1=False, up_hint=(1, 0, 0))
        _paw(b, body, s, ball, toe, paw, sole, claw, fc, k)
    shell(b, body, body.z_waist + 0.02, body.z_crotch - 0.035, off + 0.004, trousers, drape=0.3, fold=0,
          cap_top=False, rows=6, cols=12)


def _paw(b, body, s, ball, toe, wrap, sole, claw, fc, k) -> None:
    hr = 0.034 * k
    c = Vector((ball.x, lerp(ball.y, toe.y, 0.2) + 0.01, hr + 0.002))
    lace = shade(wrap, 0.7)

    def pt(u, v, cc):
        if cc.z < 0.012:
            return sole
        return lace if ((cc.y - c.y) * 26) % 1.0 < 0.22 else wrap
    ellipsoid(b, c, (0.06 * k, 0.088 * k, hr), "gear", pt, ("leg", s), rings=6, segments=12,
              squash=lambda d: 1.0 - 0.12 * max(0.0, d.z))
    for i, dx in enumerate((-0.034, 0.0, 0.034)):
        p = Vector((ball.x + dx * k, toe.y - 0.012 * k + abs(dx) * 0.35, 0.022 * k))
        ellipsoid(b, p, (0.017 * k, 0.03 * k, 0.019 * k), "skin",
                  lambda u, v, cc, p=p: claw if cc.y < p.y - 0.018 * k else fc(u, v, cc), ("bone", f"toe.{s}"),
                  rings=4, segments=6)


# ---------------------------------------------------------------------------
# 迁徙装备
# ---------------------------------------------------------------------------

def mantle(b, body, z_top: float, len_front: float, len_back: float, extra: float, hide, trim, shag: float = 0.05,
           asym: float = 0.0, front_gap: float = 0.25, cols: int = 22, rows: int = 9, seed: int = 7,
           ruff: float = 0.0, ruff_tint=None, hem_smooth: float = 0.0, roundness: float = 0.8,
           arm_follow: float = 0.55) -> None:
    """毛边披风：hem_smooth 平滑相邻毛边尖峰、roundness 控制截面圆顺度、arm_follow 为袖骨跟随比；默认保持原型输出。"""
    rnd = random.Random(seed)
    j = body.joints
    shx = abs(j["shoulder.L"].x)
    k = body.spec.height / 1.75
    jag = [rnd.uniform(-1.0, 1.0) for _ in range(cols + 1)]
    if hem_smooth:
        # 重披风保留不规则毛边，但相邻样本不形成孤立长尖角；前襟两端不跨开口互相平均。
        edge = [jag[0], *jag, jag[-1]]
        jag = [lerp(v, 0.25 * edge[i] + 0.5 * v + 0.25 * edge[i + 2], hem_smooth) for i, v in enumerate(jag)]
    pts = []
    for i in range(rows + 1):
        s = i / rows
        line = []
        for cc in range(cols + 1):
            th = -HALF_PI + front_gap + (2 * math.pi - 2 * front_gap) * cc / cols
            back = 0.5 + 0.5 * math.sin(th)
            side = math.cos(th)
            length = lerp(len_front, len_back, back ** 0.8) * (1 + asym * side) + shag * jag[cc] * s ** 3
            z = z_top - length * s
            r = lerp(0.075 * k + extra, shx + 0.07 * k + extra, smoothstep(0.0, 0.35, s)) + 0.035 * k * s
            depth = lerp(0.075 * k + extra, 0.15 * k + extra, smoothstep(0.0, 0.4, s)) + 0.025 * s
            line.append(Vector((r * math.copysign(abs(side) ** roundness, side),
                                0.02 + depth * math.copysign(abs(math.sin(th)) ** roundness, math.sin(th)), z)))
        pts.append(line)
    pts.reverse()

    def reg(p):
        ax = abs(p.x)
        arm = arm_follow * smoothstep(shx - 0.02, shx + 0.06, ax) * smoothstep(z_top - 0.05, z_top - 0.2, p.z)
        return ("mix", {"chest": 1 - arm, f"upper_arm.{'L' if p.x > 0 else 'R'}": arm})
    tint = lambda u, v, c: _base(trim, u, v, c) if u < 0.18 else _base(hide, u, v, c)
    grid(b, pts, "cloth", tint, reg, wrap=False, solid=0.008)
    if ruff:
        loop = []
        for i in range(20):
            a = 2 * math.pi * i / 18 - HALF_PI
            loop.append(Vector((math.cos(a) * (0.085 * k + extra) * 1.05, 0.02 + math.sin(a) * (0.08 * k + extra),
                                z_top - 0.01 - 0.02 * (0.5 - 0.5 * math.sin(a)))))
        tube(b, loop, ruff, "cloth", ruff_tint or trim, ("bone", "chest"), segments=7, cap0=False, cap1=False,
             ellipse=(1.0, 0.8), up_hint=(0, 0, 1))


def toggle_loops(b, body, sec, pts, bone_tint, cord) -> None:
    """骨扣：横置短棒扣 + 绕过它的绳环，单手即可扣上。"""
    for z, th in pts:
        p, n = surface_at(body, sec, z, th, 0.01)
        t = Vector((0, 0, 1)).cross(n).normalized()
        cylinder(b, p - t * 0.024, p + t * 0.024, 0.007, "gear", bone_tint, ("body",), segments=6)
        torus(b, p - t * 0.03 + n * 0.002, n, 0.012, 0.003, "gear", cord, ("body",), segments=8, sides=4)


def route_cords(b, anchors, colors, length: float = 0.2, region=("bone", "hips"), knots: int = 3) -> None:
    """结绳记路索：腰间垂下的几股彩绳，每股打几个结（结的位置记路程）。"""
    for i, (p, col) in enumerate(zip(anchors, colors)):
        end = p + Vector((0.006 * math.sin(i * 1.7), 0.004 * i, -length * (0.8 + 0.1 * (i % 3))))
        tube(b, [p, p.lerp(end, 0.5) + Vector((0.004, 0, 0)), end], 0.0045, "gear", col, region, segments=4,
             cap0=False, cap1=True)
        for kk in range(knots):
            q = p.lerp(end, 0.3 + 0.22 * kk + 0.05 * (i % 2))
            ellipsoid(b, q, (0.009, 0.009, 0.011), "gear", shade(col, 0.82), region, rings=3, segments=5)


def route_staff(b, body, side: str, wood, ties, r: float = 0.015, carved=None, knob=None, top_extra: float = 0.1,
                lean=(0.0, -0.08, 1.0)) -> Vector:
    """路标杖 / 长老雕杖：贯穿握点的长杆，杖头系路标布条；carved 给出雕纹色时杖身刻环、杖头雕成球结。
    返回杖底在静止姿态下的位置（离地 0.16 m）。"""
    region = ("bone", f"hand.{side}")
    grip = grip_point(body, side)
    d = Vector(lean).normalized()
    lo = grip - d * ((grip.z - 0.16) / d.z)
    hi = grip + d * ((body.spec.height + top_extra - grip.z) / d.z)
    if carved is not None:
        tint = lambda u, v, c: carved if ((c - lo).dot(d) * 7.0) % 1.0 < 0.18 else wood
    else:
        tint = wood
    cylinder(b, lo, hi, r, "gear", tint, region, segments=7, r_end=r * 1.25)
    ellipsoid(b, hi, (r * 1.9, r * 1.9, r * 2.3), "gear", knob or shade(wood, 0.8), region, rings=4, segments=7)
    for i, col in enumerate(ties):
        p = hi - d * (0.09 + 0.065 * i)
        cylinder(b, p - d * 0.014, p + d * 0.014, r * 1.55, "gear", col, region, segments=7)
        o = Vector((math.cos(1.3 * i + 0.4), math.sin(1.3 * i + 0.4), 0))
        box(b, frame_matrix(p + o * 0.026 - Vector((0, 0, 0.11)), Vector((0, 0, 1)), o.cross(Vector((0, 0, 1)))),
            (0.22, 0.038, 0.005), "gear", col, region)
    return lo


def pack_frame(b, body, outer: float, wood, lash, rolls, strap, height: float = 0.5) -> None:
    """迁徙背架：两根略向上收拢的立杆 + 三道横档，捆着两卷皮卷，立杆越过头顶，远看是背上的“梯形”剪影。"""
    k = body.spec.height / 1.75
    region = ("bone", "chest")
    z = body.z_chest - 0.02
    w, f, bk, cy = body.garment(z, outer, 0.6)
    y0 = cy + bk + 0.04
    z_lo, z_hi = body.z_waist - 0.12 * k, body.z_neck + height * k
    for sg in (1, -1):
        a = Vector((sg * 0.15 * k, y0 + 0.01, z_lo))
        e = Vector((sg * 0.1 * k, y0 + 0.07, z_hi))
        cylinder(b, a, e, 0.014, "gear", wood, region, segments=6)
    for t in (0.08, 0.55, 0.96):
        zz = lerp(z_lo, z_hi, t)
        xx = lerp(0.15, 0.1, t) * k
        yy = y0 + 0.01 + 0.06 * t
        cylinder(b, Vector((-xx - 0.02, yy, zz)), Vector((xx + 0.02, yy, zz)), 0.011, "gear", shade(wood, 0.85),
                 region, segments=6)
    for i, (t, col) in enumerate(zip((0.26, 0.45), rolls)):
        zz = lerp(z_lo, z_hi, t)
        yy = y0 + 0.07 + 0.06 * t
        r = 0.075 * k - 0.012 * i
        cylinder(b, Vector((-0.2 * k, yy, zz)), Vector((0.2 * k, yy, zz)), r, "gear",
                 lambda u, v, c, col=col: shade(col, 0.82) if abs(c.x) % 0.12 < 0.018 else col, region, segments=9)
        for sg in (1, -1):
            torus(b, Vector((sg * 0.1 * k, yy, zz)), Vector((1, 0, 0)), r + 0.004, 0.005, "gear", lash, region,
                  segments=10, sides=4)
    pack_straps(b, body, Vector((0, y0 - 0.01, body.z_chest)), 0.1 * k, strap)


def short_sleeves(b, body, tint, cuff, coat, off: float = 0.02) -> None:
    """及肘短袖 + 露出的短毛前臂（少年与轻装）。"""
    k = body.spec.height / 1.75 * body.spec.limb
    fc = fur(coat)
    for s in ("L", "R"):
        j = body.joints
        sh, el, wr = j[f"shoulder.{s}"], j[f"elbow.{s}"], j[f"wrist.{s}"]
        path = [sh + Vector((-math.copysign(0.012, sh.x), 0.0, 0.04)), sh, sh.lerp(el, 0.5), sh.lerp(el, 0.86)]
        prof = arc_profile(path, [0.026, 0.05, 0.046, 0.045])
        tube(b, resample(catmull(path, 6), 8), lambda t: prof(t) * k + off * (0.5 + 0.5 * smoothstep(0.0, 0.06, t)),
             "cloth", tint, ("arm", s), segments=10, cap0=True, cap1=False)
        d = (el - sh).normalized()
        torus(b, sh.lerp(el, 0.84), d, 0.045 * k + off + 0.003, 0.009, "cloth", cuff, ("arm", s), segments=10,
              sides=4)
        end = wr + j[f"hand_dir.{s}"] * 0.012
        tube(b, [sh.lerp(el, 0.7), el, el.lerp(end, 0.5), end], lambda t: lerp(0.042, 0.03, t) * k, "skin", fc,
             ("arm", s), segments=8, samples=7, cap0=False, cap1=True)


def sling_bag(b, body, side: str, hide, strap, flap, z: float | None = None) -> None:
    """斜挎小皮囊：囊身在 side 一侧胯部前方，背带越过对侧肩。"""
    k = body.spec.height / 1.75
    satchel(b, body, side, hide, strap, sec=lambda zz: body.garment(zz, 0.035, 0.6))
    sg = 1 if side == "L" else -1
    zz = z if z is not None else body.z_hipj + 0.02
    w = body.garment(zz, 0.035, 0.6)[0]
    torus(b, Vector((sg * (w + 0.035), -0.01, zz + 0.09 * k)), Vector((sg, 0, 0)), 0.014, 0.004, "gear", flap,
          ("bone", "hips"), segments=8, sides=4)
