"""根庭（地球植物谱系后裔）的物种解剖。

核心职责：生成根庭在 30–60 m 斜俯视下可辨认的物种特征——绿褐斑驳皮肤与裸露的上胸/肩/臂、无眼白（虹膜占满）、
          纤维状头皮、四片 25–35 cm 的大叶冠（每片一根 leaf_<i> 骨，可干枯卷曲）、肘与膝外侧加粗 20 % 的
          树皮板（顶点色纹 + 微凸板块）、只长在肩头与后颈背光面的苔、锁骨与前臂上的小孢子囊（发光 gear 色）、
          细长裸腿配纤维裹腿与编织软鞋。
交互契约：函数写入 chr_mesh.Builder；区域元组同 chr_rig；颜色为线性 RGB 或 tint(u, v, 中心点) 函数；
          `flora_head` 返回 (head, 叶骨列表)；孢子囊与发光种荚统一用 BIO_GLOW（引擎按“绿明显高于红蓝”判定发光）。
约束与禁忌：不做树人/树人脸，不做藤蔓缠绕；苔只在肩头与后颈；无眼白；gear 槽里除发光件外不得出现亮绿色
          （线性 G ≥ 0.55 且明显高于 R/B 会被引擎当成菌光）。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

from chr_clothing import arc_profile, hairline, shell, sleeve, surface_at
from chr_crowd_kit import ARM_RES, low_figure, low_hair, neck_point
from chr_mesh import catmull, ellipsoid, lerp, mix, resample, shade, smoothstep, tube

HALF_PI = math.pi / 2
BIO_GLOW = (0.25, 0.85, 0.5)


def _base(t, u, v, c):
    return t(u, v, c) if callable(t) else t


# ---------------------------------------------------------------------------
# 表面纹理
# ---------------------------------------------------------------------------

def mottle(base, dark, light, freq: float = 1.0, amount: float = 1.0):
    """绿褐斑驳：低频深浅色块连续过渡（像树皮上的地衣斑），按世界位置稳定；amount 控制反差。"""
    def t(u, v, c):
        n = math.sin(c.x * 31 * freq + c.z * 17 * freq) * math.sin(c.y * 29 * freq - c.z * 23 * freq) \
            + 0.45 * math.sin(c.z * 47 * freq + c.x * 13 * freq + c.y * 7)
        if n > 0.0:
            return mix(base, dark, amount * smoothstep(0.15, 0.85, n))
        return mix(base, light, amount * smoothstep(-0.3, -0.95, n))
    return t


def bark(base, ridge):
    """树皮纹：近竖向的裂纹条带。"""
    def t(u, v, c):
        w = c.z * 70 + 0.35 * math.sin(c.x * 140 + c.y * 90)
        return ridge if (w % 1.0) < 0.38 else base
    return t


def _hash(c) -> float:
    x = math.sin(c.x * 12.9898 + c.y * 78.233 + c.z * 37.719) * 43758.5453
    return x - math.floor(x)


def fiber(base, dark: float = 0.84, strips: int = 18):
    """编织纤维：逐面轻微深浅起伏的粗纤维，外加绕身体等角分布的深色经线（编织条带感），不做棋盘格。"""
    def t(u, v, c):
        col = _base(base, u, v, c)
        k = 0.93 + 0.1 * _hash(c)
        if strips and ((math.atan2(c.y, c.x) / (2 * math.pi)) * strips) % 1.0 < 0.2:
            k *= dark
        return shade(col, k)
    return t


def wraps(a, b_col, freq: float = 26.0):
    """裹腿/裹臂：斜绕的纤维带。"""
    return lambda u, v, c: a if ((c.z * freq + c.x * 8 + c.y * 5) % 1.0) < 0.55 else b_col


# ---------------------------------------------------------------------------
# 头部与叶冠
# ---------------------------------------------------------------------------

def flora_head(b, body, skin, dark, light, iris, scalp, streak, leaf, rib, leaf_len: float = 0.3,
               leaf_w: float = 0.1, dry=None, curl: float = 0.0, seed: int = 3):
    """头颈：斑驳面皮（无腮红）、虹膜占满的眼、深色眉弓、纤维状头皮与四片大叶；返回 (head, 叶骨)。"""
    mt = mottle(skin, dark, light, 1.6, 0.55)
    hc = body.head_center
    hs = body.hs

    def marks(p):
        if p.y < -0.05 and abs(p.x) < 0.021 and -0.097 < p.z < -0.077:
            return None
        return mt(0, 0, hc + p * hs)
    head = low_figure(b, body, skin, iris, shade(dark, 0.8), lip=shade(dark, 0.85), marks=marks, ears=False,
                      nose=0.72, all_iris=True, neck_tint=mottle(skin, dark, light, 1.6, 0.7), eye_radius=0.0128)
    tex = lambda u, v, c: streak if math.sin((c.x - head.c.x) * 260 + c.y * 25) > 0.45 else scalp
    low_hair(b, head, tex, hairline(0.62, 0.22, -0.62), base=0.008, volume=0.008, back=0.006)
    bones = leaf_crown(b, head, leaf, rib, leaf_len, leaf_w, dry=dry, curl=curl, seed=seed)
    return head, bones


def leaf_crown(b, head, leaf, rib, length: float = 0.3, width: float = 0.1, dry=None, curl: float = 0.0,
               seed: int = 3, res=(6, 8)) -> list:
    """四片大叶围着头顶一枚卷芽呈 X 形展开：先斜向上再向外拱平、叶尖下垂，俯视是一朵宽叶冠；
    后两片略长，前两片向两侧让出脸部。dry 给出枯色时，奇数叶自叶尖起枯黄并更强卷曲（curl）。
    返回 (骨名, 头, 尾, 父骨)。"""
    rnd = random.Random(seed)
    bones = []
    up = Vector((0, 0, 1))
    hs = head.hs
    top = head.point(0.0, HALF_PI, 0.0)
    tube(b, [top - up * 0.01, top + up * 0.03 * hs, top + Vector((0, 0.008, 0.06)) * hs],
         lambda t: 0.017 * hs * (1.0 - 0.85 * t) + 0.001, "hair", lambda u, v, c: rib if u > 0.6 else leaf,
         ("bone", "head"), segments=6, cap0=True, cap1=True)
    for i, (th, fl, lift) in enumerate(((-HALF_PI - 1.05, 0.94, 0.5), (-HALF_PI + 1.05, 0.94, 0.5),
                                        (HALF_PI + 0.85, 1.0, 0.62), (HALF_PI - 0.85, 1.0, 0.62))):
        base = head.point(th, 1.15, -0.004)
        out = Vector((math.cos(th), math.sin(th), 0.0))
        side = out.cross(up).normalized()
        L = length * fl * rnd.uniform(0.95, 1.05)
        withered = dry is not None and i % 2 == 1
        cu = curl * (1.6 if withered else 0.6)
        d = (out * 0.55 + up * lift).normalized()
        pts = [base]
        for s in range(1, 7):
            d = (d + out * 0.08 - up * (0.11 + 0.06 * cu * s)).normalized()
            pts.append(pts[-1] + d * L / 6)
        name = f"leaf_{i}"
        region = ("chain", [base - (pts[1] - base).normalized() * 0.03, base, pts[-1]], ["head", name], [0.02])

        def tnt(u, v, c, withered=withered):
            col = rib if abs(math.sin(2 * math.pi * v)) > 0.93 else leaf
            if dry is not None:
                k = smoothstep(0.75 if not withered else 0.35, 1.0, u)
                col = mix(col, dry, k if not withered else min(1.0, k * 1.2 + 0.25))
            return col
        wl = width * (0.82 if withered else 1.0)
        tube(b, pts, lambda t, wl=wl: wl * 0.5 * math.sin(math.pi * (0.06 + 0.94 * t)) ** 0.7 * (1.0 - 0.25 * t)
             + 0.003, "hair", tnt, region, segments=res[0], samples=res[1], ellipse=(1.0, 0.12),
             up_hint=tuple(side), cap0=True, cap1=True)
        bones.append((name, base, pts[-1], "head"))
    return bones


# ---------------------------------------------------------------------------
# 躯干皮肤、苔与孢子囊
# ---------------------------------------------------------------------------

def skin_sec(body, off: float = 0.003):
    return lambda z: body.garment(z, off, 0.4)


def moss(b, body, rnd, count_sh: int, count_nape: int, tint, dark, size: float = 1.0) -> None:
    """苔：肩头（偏后）与后颈的低矮团块，越靠后越密；不上胸前。"""
    j = body.joints
    k = body.spec.height / 1.75
    sec = skin_sec(body, 0.004)
    for s, sg in (("L", 1), ("R", -1)):
        sh = j[f"shoulder.{s}"]
        for i in range(count_sh):
            t = rnd.uniform(0.15, 1.0)
            x = lerp(0.07 * k, abs(sh.x) * 0.98, t) * sg
            z = lerp(body.z_neck - 0.005, body.z_sh + 0.02, t ** 0.8)
            w, f, bk, cy = sec(z)
            p = Vector((x, cy + bk * rnd.uniform(0.2, 0.7), z + 0.02 * k + 0.012 * (1 - t)))
            n = Vector((sg * 0.25, 0.45, 0.85)).normalized()
            r = rnd.uniform(0.02, 0.032) * size
            col = tint if i % 3 else dark
            arm = smoothstep(0.55, 1.0, t)
            region = ("mix", {"chest": 1.0 - 0.6 * arm, f"shoulder.{s}": 0.6 * arm})
            ellipsoid(b, p, (r, r * 0.9, r * 0.42), "hair", col, region, rings=3, segments=6,
                      basis=n.to_track_quat("Z", "Y").to_matrix())
    for i in range(count_nape):
        z = body.z_neck + rnd.uniform(-0.02, 0.07)
        p, n = neck_point(body, z, math.pi + rnd.uniform(-0.75, 0.75))
        r = rnd.uniform(0.013, 0.02) * size
        ellipsoid(b, p + n * 0.004, (r, r, r * 0.45), "hair", tint if i % 2 else dark, ("neck",), rings=3,
                  segments=6, basis=n.to_track_quat("Z", "Y").to_matrix())


def sacs(b, at: Vector, normal: Vector, region, size: float = 0.009, count: int = 4, tint=BIO_GLOW) -> None:
    """孢子囊：半埋在皮肤里的几颗小囊泡（gear 槽菌光色），近处才看得清。"""
    n = normal.normalized()
    t1 = n.orthogonal().normalized()
    t2 = n.cross(t1)
    for i in range(count):
        a = i * 2.4
        r = size * (0.7 + 0.3 * math.sin(i * 1.7 + 0.5))
        p = at + (t1 * math.cos(a) + t2 * math.sin(a)) * size * 1.8 * min(1, i) + n * r * 0.3
        ellipsoid(b, p, (r, r, r * 0.8), "gear", tint, region, rings=3, segments=6)


def collar_sacs(b, body, size: float = 0.009) -> None:
    sec = skin_sec(body)
    for sg in (1, -1):
        p, n = surface_at(body, sec, body.z_neck - 0.04, -HALF_PI + sg * 0.5, 0.0)
        sacs(b, p, n + Vector((0, 0, 0.4)), ("bone", "chest"), size, 3)


# ---------------------------------------------------------------------------
# 树皮关节、裸臂与裸腿
# ---------------------------------------------------------------------------

def bark_plates(b, center: Vector, axis: Vector, ext: Vector, r: float, region, tint, ridge, rnd,
                count: int = 4, size: float = 1.0) -> None:
    """关节外侧的树皮板：沿外侧法线贴在关节表面、彼此错开的扁平板块。"""
    ax = axis.normalized()
    e = (ext - ax * ext.dot(ax)).normalized()
    side = ax.cross(e)
    for i in range(count):
        a = rnd.uniform(-0.75, 0.75)
        along = rnd.uniform(-0.04, 0.04) * size
        n = (e * math.cos(a) + side * math.sin(a)).normalized()
        p = center + ax * along + n * (r + 0.002)
        rr = rnd.uniform(0.017, 0.026) * size
        basis = n.to_track_quat("Z", "Y").to_matrix()
        ellipsoid(b, p, (rr, rr * 1.35, 0.008 * size), "hair", ridge if i % 2 else tint, region, rings=3,
                  segments=6, basis=basis)


def bare_arms(b, body, skin, bark_t, ridge, rnd, sac_count: int = 4, plates: int = 4, plate_size: float = 1.0):
    """裸臂（skin 槽）：肘外侧（伸肌侧）一片树皮顶点纹 + 树皮板，前臂内侧一簇孢子囊。"""
    j = body.joints
    k = body.spec.height / 1.75 * body.spec.limb
    jt = body.spec.joint_thick
    for s, sg in (("L", 1), ("R", -1)):
        sh, el, wr = j[f"shoulder.{s}"], j[f"elbow.{s}"], j[f"wrist.{s}"]
        ext = Vector((sg * 0.55, 0.85, 0.0))
        ax = (wr - sh).normalized()

        def tint(u, v, c, el=el, ext=ext, ax=ax):
            o = c - el
            radial = o - ax * o.dot(ax)
            if abs(o.dot(ax)) < 0.075 and radial.length > 1e-6 and radial.normalized().dot(ext.normalized()) > 0.25:
                return bark_t(u, v, c)
            return _base(skin, u, v, c)
        sleeve(b, body, s, 0.0, tint, end_extra=0.008, segments=ARM_RES[0], samples=ARM_RES[1], slot="skin")
        bark_plates(b, el, ax, ext, 0.041 * jt * k, ("arm", s), bark_t(0, 0, el), ridge, rnd, plates, plate_size)
        fa = (wr - el).normalized()
        front = Vector((0, -1, 0))
        front = (front - fa * front.dot(fa)).normalized()
        if sac_count:
            p = el.lerp(wr, 0.6)
            sacs(b, p + front * 0.034 * k, front, ("bone", f"forearm.{s}"), 0.0085, sac_count)


def bare_legs(b, body, skin, bark_t, ridge, wrap_t, shoe, sole, rnd, wrap_top: float = 0.22, plates: int = 4,
              plate_size: float = 1.0) -> None:
    """细长裸腿（skin 槽）：膝外侧树皮纹与树皮板（关节粗 20 %），小腿纤维裹腿，编织软鞋。"""
    j = body.joints
    k = body.spec.height / 1.75
    kl = k * body.spec.limb
    jt = body.spec.joint_thick
    for s, sg in (("L", 1), ("R", -1)):
        hip, knee, ank = j[f"hip.{s}"], j[f"knee.{s}"], j[f"ankle.{s}"]
        region = ("leg", s)
        top = hip + Vector((-sg * 0.03, 0.005, 0.11))
        ctrl = [top, hip, hip.lerp(knee, 0.5), knee, knee.lerp(ank, 0.45), ank + Vector((0, 0, 0.03))]
        prof = [0.1, 0.092, 0.074, 0.06 * jt, 0.052, 0.04]
        ext = Vector((sg * 0.5, -0.86, 0.0))
        ax = (ank - hip).normalized()

        def tint(u, v, c, knee=knee, ext=ext, ax=ax):
            o = c - knee
            radial = o - ax * o.dot(ax)
            if abs(o.dot(ax)) < 0.08 and radial.length > 1e-6 and radial.normalized().dot(ext.normalized()) > 0.2:
                return bark_t(u, v, c)
            return _base(skin, u, v, c)
        pf = arc_profile(ctrl, prof)
        tube(b, resample(catmull(ctrl, 6), 12), lambda t: pf(t) * kl, "skin", tint, region, segments=9, cap0=True,
             cap1=True, ellipse=(1.0, 1.06), up_hint=(1, 0, 0))
        bark_plates(b, knee, ax, ext, 0.06 * jt * kl, region, bark_t(0, 0, knee), ridge, rnd, plates, plate_size)
        w0 = knee.lerp(ank, wrap_top)
        wc = [w0, knee.lerp(ank, 0.55), ank + Vector((0, 0, 0.035))]
        wp = arc_profile(wc, [0.056, 0.05, 0.043])
        tube(b, resample(catmull(wc, 5), 7), lambda t: wp(t) * kl + 0.006, "cloth", wrap_t, region, segments=9,
             cap0=False, cap1=False, ellipse=(1.0, 1.06), up_hint=(1, 0, 0))
        fiber_foot(b, body, s, shoe, sole)


def fiber_foot(b, body, side: str, shoe, sole) -> None:
    """编织软鞋：窄长的包脚体块（比人类靴瘦一圈），平底贴地，鞋面斜绕纤维纹。"""
    j = body.joints
    k = body.spec.height / 1.75
    ank, toe = j[f"ankle.{side}"], j[f"toe.{side}"]
    y0, y1 = ank.y + 0.05 * k, toe.y - 0.012 * k
    ctr = Vector((lerp(ank.x, toe.x, 0.5), (y0 + y1) / 2, 0.036 * k))

    def tint(u, v, c):
        if c.z < 0.012:
            return sole
        return shade(_base(shoe, u, v, c), 0.8) if ((c.y * 30 + c.z * 18) % 1.0) < 0.25 else _base(shoe, u, v, c)
    ellipsoid(b, ctr, (0.04 * k, (y0 - y1) / 2, 0.036 * k), "gear", tint, ("leg", side), rings=6, segments=10,
              squash=lambda d: 1.0 - 0.15 * max(0.0, d.z) - 0.02 * max(0.0, -d.z))
    ellipsoid(b, Vector((ank.x, ank.y + 0.012, ank.z - 0.005)), (0.042 * k, 0.048 * k, 0.05 * k), "gear", tint,
              ("leg", side), rings=5, segments=9)


def neck_skin(b, body, skin) -> None:
    """裸露上胸 + 肩背的皮肤壳（服装从腋下开始时用），顶端收进颈根。"""
    shell(b, body, body.z_neck + 0.036, body.z_waist - 0.04, 0.003, skin, drape=0.4, cols=18, rows=9,
          slot="skin")
