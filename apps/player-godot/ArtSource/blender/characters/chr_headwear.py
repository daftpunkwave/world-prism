"""帽类与面部毛发：毛线帽、鸭舌帽、军便帽、宽檐帽、医用帽、头巾、胡须、唇髭、发辫、发髻。

核心职责：基于 Head 曲面贴片与帽檐基元生成俯视可辨识的头部轮廓件，并提供胡须/发辫等毛发体块。
交互契约：所有函数写入 chr_mesh.Builder，区域统一绑定 head 骨（帽檐为刚性 ("bone","head")）；
          帽冠贴片底边位于发际线之下并向内收，避免露出头皮缝隙；颜色为线性 RGB 或 tint 函数。
约束与禁忌：只做体块，不做织物纹样以外的图案；帽子要比发型更外一层，偏移须大于发片厚度。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_clothing import brim, hairline
from chr_mesh import Builder, ellipsoid, grid, lerp, smoothstep, tube

HALF_PI = math.pi / 2


def beanie(b: Builder, head, tint, cuff_tint=None, line=(0.42, 0.1, -0.28), height: float = 0.012,
           cols: int = 32, rows: int = 9) -> None:
    hl = hairline(*line)

    def thick(th, s):
        return (0.017 + height * s * s + 0.004 * s) * head.hs
    head.patch(b, "cloth", tint, ("head",), hl, lambda th: HALF_PI - 0.03, thick, rows=rows, cols=cols)
    cuff = cuff_tint if cuff_tint is not None else tint
    head.patch(b, "cloth", cuff, ("head",), lambda th: hl(th) - 0.04, lambda th: hl(th) + 0.3,
               lambda th, s: 0.026 * head.hs, rows=2, cols=cols, cap_top=False, solid=0.016 * head.hs)


def flat_cap(b: Builder, head, tint, band=None) -> None:
    hl = hairline(0.38, 0.2, -0.08)
    hs = head.hs
    zc = 0.118 * hs

    def thick(th, s):
        return (0.012 + 0.008 * s) * hs

    def warp(p):
        # 软呢鸭舌帽：帽顶压成略前倾的平面并向两侧、前方外扩，前沿压在帽檐上
        loc = p - head.c
        lift = smoothstep(0.035 * hs, zc, loc.z)
        loc.x *= 1.0 + 0.13 * lift
        loc.y = loc.y * (1.0 + 0.06 * lift) - 0.038 * hs * lift
        if loc.z > zc:
            loc.z = zc + (loc.z - zc) * 0.25
        loc.z -= 0.01 * hs * lift * max(0.0, -loc.y) / (0.12 * hs)
        return head.c + loc
    head.patch(b, "cloth", tint, ("head",), hl, lambda th: HALF_PI - 0.03, thick, rows=9, cols=32, warp=warp)
    brim(b, head, tint, 0.088, 0.14, 0.04, theta_range=(-HALF_PI - 0.95, -HALF_PI + 0.95), droop=0.018,
         tilt=-0.012, cols=16, y_shift=-0.004)


def field_cap(b: Builder, head, tint, band) -> None:
    """软军便帽：直筒帽墙、平顶微前倾、短硬帽舌。"""
    hl = hairline(0.36, 0.16, -0.12)
    hs = head.hs
    zc = 0.128 * hs

    def thick(th, s):
        return (0.014 + 0.008 * s) * hs

    def warp(p):
        loc = p - head.c
        lift = smoothstep(0.02 * hs, zc, loc.z)
        loc.x *= 1.0 + 0.07 * lift
        loc.y = loc.y * (1.0 + 0.05 * lift) - 0.012 * hs * lift
        if loc.z > zc - 0.01 * hs:
            loc.z = zc - 0.01 * hs + (loc.z - zc + 0.01 * hs) * 0.2
        loc.z += 0.008 * hs * lift * max(0.0, -loc.y) / (0.1 * hs)
        return head.c + loc
    head.patch(b, "cloth", tint, ("head",), hl, lambda th: HALF_PI - 0.03, thick, rows=9, cols=32, warp=warp)
    head.patch(b, "cloth", band, ("head",), lambda th: hl(th) - 0.03, lambda th: hl(th) + 0.14,
               lambda th, s: 0.018 * hs, rows=1, cols=32, cap_top=False, solid=0.012 * hs)
    brim(b, head, band, 0.088, 0.135, 0.03, theta_range=(-HALF_PI - 0.8, -HALF_PI + 0.8), droop=0.016,
         tilt=-0.012, cols=14, y_shift=-0.006, slot="gear")


def wide_hat(b: Builder, head, felt, band) -> None:
    hs = head.hs
    base_z = head.c.z + 0.03 * hs
    ring = lambda z, s: [head.c + Vector((math.cos(a) * 0.091 * hs * s, math.sin(a) * 0.104 * hs * s + 0.004, z - head.c.z))
                         for a in (2 * math.pi * i / 24 - HALF_PI for i in range(24))]
    rows = [ring(base_z - 0.01 * hs, 1.0), ring(base_z + 0.04 * hs, 1.0), ring(base_z + 0.09 * hs, 0.97),
            ring(base_z + 0.115 * hs, 0.88)]
    top = head.c + Vector((0, 0.004, base_z + 0.1 * hs - head.c.z))
    grid(b, rows, "cloth", felt, ("bone", "head"), wrap=True, cap1=top)
    band_rows = [ring(base_z, 1.03), ring(base_z + 0.028 * hs, 1.03)]
    grid(b, band_rows, "cloth", band, ("bone", "head"), wrap=True, solid=0.006 * hs)
    brim(b, head, felt, 0.085, 0.21, 0.032, droop=0.028, cols=32, y_shift=0.004, solid=0.007)


def surgical_cap(b: Builder, head, tint, band=None) -> None:
    hl = hairline(0.5, 0.12, -0.5)

    def thick(th, s):
        bk = max(0.0, math.sin(th))
        return (0.014 + 0.012 * s + 0.03 * bk * math.sin(math.pi * min(1.0, s * 1.6))) * head.hs
    head.patch(b, "cloth", tint, ("head",), hl, lambda th: HALF_PI - 0.03, thick, rows=10, cols=32)
    head.patch(b, "cloth", band or tint, ("head",), lambda th: hl(th) - 0.03, lambda th: hl(th) + 0.1,
               lambda th, s: 0.017 * head.hs, rows=1, cols=32, cap_top=False, solid=0.01 * head.hs)


def headscarf(b: Builder, head, tint, knot_tint=None, cols: int = 32, rows: int = 11) -> None:
    hl = hairline(0.52, -0.22, -0.82)

    def thick(th, s):
        return (0.015 + 0.007 * s + 0.006 * max(0.0, math.sin(th))) * head.hs
    head.patch(b, "cloth", tint, ("head",), hl, lambda th: HALF_PI - 0.03, thick, rows=rows, cols=cols)
    hs = head.hs
    knot = head.point(HALF_PI, -0.55, 0.02 * hs)
    kt = knot_tint or tint
    ellipsoid(b, knot, (0.022 * hs, 0.018 * hs, 0.02 * hs), "cloth", kt, ("bone", "head"), rings=6, segments=10)
    for sg in (1, -1):
        p0 = knot + Vector((sg * 0.012, 0.006, -0.008)) * hs
        tube(b, [p0, p0 + Vector((sg * 0.03, 0.02, -0.05)) * hs, p0 + Vector((sg * 0.04, 0.03, -0.1)) * hs],
             lambda t: 0.013 * hs * (1 - 0.4 * t), "cloth", kt, ("neck",), segments=8, ellipse=(1.4, 0.45),
             up_hint=(0, 1, 0))


def beard(b: Builder, head, tint, length: float = 1.0) -> None:
    span = 1.18
    th0, th1 = -HALF_PI - span, -HALF_PI + span

    def hi(th):
        d = abs(th + HALF_PI) / span
        return lerp(-0.86, -0.08, d ** 1.6)

    def thick(th, s):
        edge = smoothstep(0.0, 0.18, min(th - th0, th1 - th) / span)
        top = smoothstep(1.0, 0.72, s)
        chin = 1.0 + 0.6 * length * math.exp(-((th + HALF_PI) / 0.5) ** 2) * (1 - s)
        return (0.0075 * edge * top * chin - 0.0016) * head.hs
    head.patch(b, "hair", tint, ("head",), lambda th: -1.45, hi, thick, th0=th0, th1=th1, rows=8, cols=22)


def mustache(b: Builder, head, tint) -> None:
    pts = []
    for x, z in ((-0.026, -0.08), (-0.013, -0.0725), (0.0, -0.0715), (0.013, -0.0725), (0.026, -0.08)):
        p = head.lookup(x, z)
        pts.append(p + Vector((0, -0.0035 * head.hs, 0)))
    tube(b, pts, lambda t: 0.0042 * head.hs * (0.6 + 0.4 * math.sin(math.pi * t)), "hair", tint, ("bone", "head"),
         segments=6, samples=9, ellipse=(1.0, 0.6), up_hint=(0, 0, 1))


def braid(b: Builder, head, tint, length: float = 0.3, start_phi: float = -0.2, tie=None) -> None:
    hs = head.hs
    p0 = head.point(HALF_PI, start_phi, 0.008 * hs)
    pts = [p0]
    for i in range(1, 7):
        s = i / 6
        pts.append(p0 + Vector((0.01 * math.sin(s * 3), 0.025 * s + 0.01, -length * s)))

    def t(u, v, c):
        return tint if math.sin(u * 40) > -0.4 else tuple(x * 0.75 for x in tint)
    tube(b, pts, lambda s: 0.016 * hs * (1 - 0.35 * s), "hair", t, ("chain", [p0 + Vector((0, 0, 0.05)), p0, pts[-1]],
                                                                      ["head", "neck"], [0.05]),
         segments=8, samples=16)
    if tie is not None:
        tube(b, [pts[-2], pts[-2] + (pts[-1] - pts[-2]) * 0.4], 0.013 * hs, "hair", tie, ("bone", "neck"), segments=8)


def bun(b: Builder, head, tint, phi: float = 0.1, size: float = 1.0) -> None:
    hs = head.hs
    p = head.point(HALF_PI, phi, 0.018 * hs)
    ellipsoid(b, p, (0.032 * hs * size, 0.026 * hs * size, 0.028 * hs * size), "hair", tint, ("bone", "head"),
              rings=7, segments=12)


def ponytail(b: Builder, head, tint, length: float = 0.22, tie=None) -> None:
    hs = head.hs
    p0 = head.point(HALF_PI, -0.25, 0.01 * hs)
    pts = [p0, p0 + Vector((0, 0.03, -0.04)) * hs, p0 + Vector((0.005, 0.045, -length * 0.5)),
           p0 + Vector((0.0, 0.04, -length))]
    tube(b, pts, lambda s: 0.02 * hs * (1.1 - 0.7 * s), "hair", tint,
         ("chain", [p0 + Vector((0, 0, 0.05)), p0, pts[-1]], ["head", "neck"], [0.05]), segments=9, samples=12)
    if tie is not None:
        tube(b, [pts[0] + Vector((0, 0.008, -0.01)), pts[0] + Vector((0, 0.018, -0.025))], 0.014 * hs, "hair", tie,
             ("bone", "head"), segments=8)
