"""巡裔驮兽的长毛壳层：背脊披毛（颈—肩峰—臀）、体侧长裙毛（外层 + 错位内层）、胸前垂毛、颌下须、
球节蹄毛、额发与尾穗。

核心职责：用 cre_core.lock_curtain 生成成绺下垂的毛帘（绺心外鼓、绺间缺口、发梢回折出厚度、半侧压暗出
          棱），贴着躯干轮廓垂落；颜色自发根深色渐变到发梢浅色并带少量霜白，每绺明暗随机；内层裙毛错开半绺、
          更短更暗，填住外层缺口形成纵深；权重自挂点的脊柱骨过渡到裙毛骨，贴近四肢的长毛跟随腿骨。
交互契约：`build_coat(b, spec, rng)` 在 A 空间写入 Builder（hair 槽）；毛长随 spec.coat_len 缩放；负重兽背脊
          披毛只覆盖颈肩与臀部（中段由毡垫覆盖），幼兽覆盖全背。
约束与禁忌：毛帘顶行埋入躯干表面以下，不留缝；胸前垂毛只在两前腿之间、颌下须避开颈铃；不生成躯干本体。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_mesh import KeyTable, mix, resample, shade
from cre_beast_rig import J, body_top, drape_x, head_axes, head_point, leg_bone, leg_follow, leg_points, profile, trunk_w
from cre_core import TAU, blend, chain, lerp, lock_curtain, smoothstep

SIDE_OUTLINE = [(0.30, -0.80), (0.38, -0.65), (0.41, -0.45), (0.42, -0.2), (0.42, 0.1), (0.41, 0.35), (0.39, 0.6),
                (0.35, 0.80), (0.27, 0.95), (0.15, 1.04), (0.02, 1.08)]
SIDE_ATTACH = KeyTable([(0.0, 1.36), (0.15, 1.42), (0.35, 1.36), (0.6, 1.30), (0.8, 1.28), (0.9, 1.25), (1.0, 1.22)])
SIDE_HEM = KeyTable([(0.0, 0.62), (0.15, 0.56), (0.35, 0.50), (0.6, 0.53), (0.8, 0.60), (0.9, 0.66), (1.0, 0.72)])


def palette_fn(spec, rng, nlocks: int, dark: float = 1.0):
    pal = spec.palette
    shades = [rng.uniform(0.72, 1.22) for _ in range(nlocks + 2)]
    warm = [rng.uniform(0.0, 1.0) for _ in range(nlocks + 2)]

    def tint(lock, v):
        c = mix(pal["root"], pal["mid"], smoothstep(0.0, 0.5, v))
        c = mix(c, pal["tip"], smoothstep(0.45, 1.0, v) * (0.45 + 0.55 * warm[lock % len(warm)]))
        c = mix(c, pal["frost"], smoothstep(0.86, 1.0, v) * 0.4)
        return shade(c, shades[lock % len(shades)] * dark)

    return tint


def _hang(len_scale: float, attach: float, hem: float) -> float:
    return attach - (attach - hem) * len_scale


def side_skirt(b, spec, rng, sx: int, inner: bool = False) -> None:
    n = 46
    pts = resample([Vector((x * sx, y, 0)) for x, y in SIDE_OUTLINE], n + 1)
    pts = [pts[i].lerp(pts[i + 1], 0.5 if inner else 0.0) for i in range(n)]
    outs = []
    for i in range(n):
        t = pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]
        outs.append(Vector((t.y, -t.x, 0)).normalized() * sx)
    side = "L" if sx > 0 else "R"
    length = spec.coat_len * (0.86 if inner else 1.0)
    depth = 0.03 if inner else 0.0

    def place(j, v):
        u = j / (n - 1)
        top = SIDE_ATTACH(u)[0] - (0.06 if inner else 0.0)
        hem = _hang(length, top, SIDE_HEM(u)[0])
        z = lerp(top, hem, v)
        p = pts[j]
        w = profile(p.y)[1]
        inset = w - drape_x(p.y, max(z, 0.0), top) + 0.02 + depth - 0.06 * min(1.0, v * 3)
        q = p - outs[j] * inset
        return Vector((q.x, q.y, z)), outs[j]

    def region(p, v):
        base = trunk_w(Vector((0, p.y, 1.2)))
        f = smoothstep(0.25, -0.25, p.y)
        sk = {f"skirt.F.{side}": f, f"skirt.B.{side}": 1 - f}
        out = blend(base, sk, 0.8 * min(1.0, v * 1.3) ** 1.2)
        return leg_follow(p, v, out)

    lock_curtain(b, n, place, 5 if inner else 7, "hair", palette_fn(spec, rng, n // 2, 0.72 if inner else 1.0),
                 region, rng, ripple=0.03, flare=0.035, notch=0.22, jitter=0.1, fold=0.015 if inner else 0.035)


def cape(b, spec, rng, sx: int, y0: float, y1: float, ncol: int) -> None:
    """背脊披毛：自背脊顶线两侧垂下；颈部垂过颈底，肩与臀部盖住体侧裙毛的挂线。"""
    ys = [lerp(y0, y1, i / (ncol - 1)) for i in range(ncol)]
    side = "L" if sx > 0 else "R"

    def place(j, v):
        y = ys[j]
        top = body_top(y) - 0.01
        zc, w, ht, hb = profile(y)
        neck = smoothstep(-0.88, -1.02, y)
        hem_full = lerp(1.08 + 0.05 * abs(y + 0.24) * (1 if y < -0.24 else 0.0) + (0.04 if y > 0.3 else 0.0),
                        zc - hb - 0.08, neck)
        hem = _hang(spec.coat_len, top, hem_full)
        z = lerp(top, hem, v)
        x = drape_x(y, z, top) - 0.01 + 0.07 * min(1.0, v * 2.5)
        th = math.radians(90.0) * (1.0 - smoothstep(0.0, 0.45, v))
        return Vector((x * sx, y, z)), Vector((math.cos(th) * sx, 0, math.sin(th)))

    def region(p, v):
        base = trunk_w(Vector((0, p.y, 1.25)))
        part = "F" if p.y < 0 else "B"
        f = smoothstep(-0.95, -0.75, p.y) * smoothstep(0.3, 0.9, v) * 0.4
        return leg_follow(p, v * 0.6, blend(base, {f"skirt.{part}.{side}": 1.0}, f))

    lock_curtain(b, ncol, place, 6, "hair", palette_fn(spec, rng, ncol // 2, 0.92), region, rng, ripple=0.045,
                 flare=0.02, notch=0.26, jitter=0.12)


def beard(b, spec, rng, sx: int) -> None:
    """颌下与喉部须毛：左右两片向中线收拢的毛帘，止于颈铃之前。"""
    ys = [lerp(-1.52, -1.14, i / 9) for i in range(10)]

    def place(j, v):
        y = ys[j]
        zc, w, ht, hb = profile(y)
        top = zc - hb + 0.05
        hem = top - (0.30 + 0.05 * math.sin(j * 1.7)) * spec.coat_len
        return Vector(((0.08 - 0.065 * v) * sx, y, lerp(top, hem, v))), Vector((sx, 0, 0))

    lock_curtain(b, 10, place, 5, "hair", palette_fn(spec, rng, 5, 0.85),
                 lambda p, v: trunk_w(Vector((0, p.y, 1.2))), rng, ripple=0.025, notch=0.25, jitter=0.12)


def bib(b, spec, rng) -> None:
    xs = [lerp(-0.17, 0.17, i / 9) for i in range(10)]

    def place(j, v):
        x = xs[j]
        top, hem = 1.18, _hang(spec.coat_len, 1.18, 0.64)
        y = -0.95 + 0.14 * (x / 0.17) ** 2 - 0.03 * v
        return Vector((x, y, lerp(top, hem, v))), Vector((x * 0.8, -1.0, 0)).normalized()

    region = lambda p, v: leg_follow(p, v, blend({"chest": 1.0}, {"neck.1": 1.0}, 0.2))
    lock_curtain(b, 10, place, 6, "hair", palette_fn(spec, rng, 5), region, rng, ripple=0.03, notch=0.22, jitter=0.1)


def feathers(b, spec, rng) -> None:
    for fh in ("F", "H"):
        for side in ("L", "R"):
            S, E, K, F, T = leg_points(fh, side)
            c = Vector((F.x, F.y + 0.01, 0))
            cn, hf = leg_bone(fh, side, "cannon"), leg_bone(fh, side, "hoof")

            def place(j, v, c=c, F=F):
                a = TAU * j / 14
                d = Vector((math.cos(a), math.sin(a), 0))
                return c + d * (0.08 + 0.04 * v) + Vector((0, 0, lerp(F.z + 0.1, 0.045, v))), d

            lock_curtain(b, 14, place, 3, "hair", palette_fn(spec, rng, 7, 0.95),
                         lambda p, v, cn=cn, hf=hf: blend({cn: 1.0}, {hf: 1.0}, smoothstep(0.2, 0.9, v)), rng,
                         ripple=0.015, notch=0.25, fold=0.02, jitter=0.08, wrap=True)


def forelock(b, spec, rng) -> None:
    a, s, u = head_axes()
    hk = spec.head
    xs = [lerp(-0.135, 0.135, i / 9) for i in range(10)]

    def place(j, v):
        sa = lerp(-0.05, 0.25, v) * hk
        x = xs[j] * (1.0 - 0.15 * v) * hk
        w, ht = 0.165 * hk, 0.15 * hk
        uo = ht * math.sqrt(max(0.0, 1.0 - (x / w) ** 2)) + 0.012 + 0.03 * v
        return head_point(sa, x, uo), u + s * (x * 3.0)

    lock_curtain(b, 10, place, 4, "hair", palette_fn(spec, rng, 5, 0.85), {"head": 1.0}, rng, ripple=0.018,
                 notch=0.3, fold=0.02, jitter=0.14, up=-a)
    for sx in (1, -1):  # 颊毛
        def cheek(j, v, sx=sx):
            sa = lerp(0.0, 0.2, j / 5) * hk
            uo = lerp(0.05, -0.12, v) * hk
            return head_point(sa, (0.165 + 0.03 * v) * sx * hk, uo), s * sx + a * 0.3

        lock_curtain(b, 6, cheek, 3, "hair", palette_fn(spec, rng, 3, 0.85), {"head": 1.0}, rng, ripple=0.015,
                     notch=0.3, fold=0.015, jitter=0.1, up=u)


def tassel(b, spec, rng) -> None:
    c = J["tail.2"] + Vector((0, 0.01, 0.0))
    reg = chain([J["tail.1"], J["tail.2"], J["tail.end"]], ["tail.1", "tail.2"], [0.05])

    def place(j, v):
        ang = TAU * j / 10
        d = Vector((math.cos(ang), math.sin(ang) * 0.8, 0))
        z = lerp(c.z + 0.04, c.z - 0.62 * spec.coat_len, v)
        return c + d * (0.05 + 0.045 * v) + Vector((0, 0.04 * v, z - c.z)), d

    lock_curtain(b, 10, place, 6, "hair", palette_fn(spec, rng, 5, 0.85), lambda p, v: reg(p), rng, ripple=0.015,
                 notch=0.25, fold=0.02, jitter=0.12, wrap=True)


def build_coat(b, spec, rng) -> None:
    for sx in (1, -1):
        side_skirt(b, spec, rng, sx, inner=True)
        side_skirt(b, spec, rng, sx)
        if spec.loaded:
            cape(b, spec, rng, sx, -1.50, -0.30, 28)
            cape(b, spec, rng, sx, 0.46, 0.98, 12)
        else:
            cape(b, spec, rng, sx, -1.50, 0.98, 52)
        beard(b, spec, rng, sx)
    bib(b, spec, rng)
    feathers(b, spec, rng)
    forelock(b, spec, rng)
    tassel(b, spec, rng)
