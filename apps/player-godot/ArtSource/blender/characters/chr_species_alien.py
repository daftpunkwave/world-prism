"""泊星者（地外来客）的物种解剖与标尺接缝服装。

核心职责：生成泊星者在 30–60 m 斜俯视下可辨认的物种特征——向后上方延长的颅骨（侧影一眼可读）、极小鼻梁、
          哑光蓝灰细颗粒皮肤（颅顶等距细纹）、深色虹膜外一圈冷青（gear 槽，眼部微光）、小而贴头的耳；
          以及“接缝等距如标尺刻度”的服装：躯干壳与四肢管在固定间距处插入窄接缝行/列，四肢外侧再加一道
          竖向标尺线，形成刻度感（顶点色细线，不加几何凸起）。
交互契约：函数写入 chr_mesh.Builder；区域元组同 chr_rig；颜色为线性 RGB 或 tint(u, v, 中心点) 函数；
          `alien_head` 返回 AlienHead（Head 子类，曲面查询 lookup/point 已包含延长），可直接给头饰函数使用。
约束与禁忌：不做灰外星人（大黑眼、巨颅、细颈）；皮肤不发光——冷青 GLOW 只进 gear 槽（配件与眼部虹膜环）；
          接缝只用顶点色细线表达。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_body import Head, neck
from chr_clothing import arc_profile, section_fn, shell
from chr_mesh import catmull, ellipsoid, grid, lerp, mix, resample, shade, smoothstep, tube

HALF_PI = math.pi / 2
GLOW = (0.212, 0.807, 1.0)


def _base(t, u, v, c):
    return t(u, v, c) if callable(t) else t


def _hash(c) -> float:
    x = math.sin(c.x * 12.9898 + c.y * 78.233 + c.z * 37.719) * 43758.5453
    return x - math.floor(x)


def grain(base, amount: float = 0.05):
    """哑光细颗粒：逐面极小的明暗抖动。"""
    return lambda u, v, c: shade(_base(base, u, v, c), 1.0 - amount + 2 * amount * _hash(c))


# ---------------------------------------------------------------------------
# 头部
# ---------------------------------------------------------------------------

class AlienHead(Head):
    """后脑向后上方延长的头部曲面：只拉伸后半颅（y>0）的上部，并顺势抬高，侧面呈后倾长卵形。"""

    def __init__(self, body, elong: float = 0.25, **kw):
        super().__init__(body, **kw)
        self.elong = elong

    def local(self, theta: float, phi: float) -> Vector:
        p = super().local(theta, phi) / self.hs
        if p.y > 0.0:
            f = smoothstep(-0.07, 0.05, p.z)
            p.y += p.y * self.elong * 1.6 * f
            p.z += p.y * self.elong * 0.55 * f
            p.x *= 1.0 - 0.07 * f * smoothstep(0.0, 0.12, p.y)
        return p * self.hs


def ring_eyes(b, head, sclera, iris, ring, pupil, radius: float = 0.0128, lid=None) -> None:
    """同心圆眼片：瞳孔 / 深色虹膜 / 冷青虹膜环 / 浅蓝灰巩膜，前凸贴在眼窝里，整只眼在 gear 槽。"""
    hs = head.hs
    r = radius * hs
    order = (sclera, sclera, ring, iris, pupil)
    for sg in (1, -1):
        surf = head.lookup(sg * 0.031, -0.006)
        gaze = Vector((sg * 0.12, -1.0, 0.0)).normalized()
        side = Vector((0, 0, 1)).cross(gaze).normalized()
        up = gaze.cross(side).normalized()
        c = surf + gaze * (-0.22 * r)
        ring_pts = lambda rho, z: [c + gaze * z + (side * math.cos(a) * 1.15 + up * math.sin(a)) * rho * r
                                   for a in (2 * math.pi * i / 10 for i in range(10))]
        rows = [ring_pts(0.9, -0.35 * r)]
        for rho in (1.0, 0.8, 0.62, 0.34):
            rows.append(ring_pts(rho, math.sqrt(max(0.0, 1.0 - rho * rho)) * 0.42 * r))

        def tint(u, v, ctr, c=c, up=up):
            i = min(len(order) - 1, int(u * 4))
            if lid is not None and i < 2 and (ctr - c).dot(up) > 0.55 * r:
                return lid
            return order[i]
        grid(b, rows, "gear", tint, ("bone", "head"), wrap=True, cap1=c + gaze * 0.42 * r)


def alien_head(b, body, skin, iris, sclera=(0.42, 0.46, 0.5), elong: float = 0.25, ridges: bool = True,
               ears: bool = True, res=(30, 24), crown=None) -> AlienHead:
    """泊星者头颈：后倾长颅（颅顶向后渐深的 crown 色强调延长方向）、极小鼻梁、无腮红的细颗粒蓝灰皮肤、
    颅顶等距纵向细纹、冷青虹膜环、小耳、细窄的深色眉线（hair 槽，保证四个材质槽齐全）。"""
    head = AlienHead(body, elong=elong, nose=0.32, jaw=0.9, fem=body.spec.sex == "f")
    hs = head.hs
    lip = shade(skin, 0.8)
    deep = crown if crown is not None else shade(skin, 0.66)

    def tint(u, v, ctr):
        p = (ctr - head.c) / hs
        if p.y < -0.05 and abs(p.x) < 0.019 and -0.095 < p.z < -0.08:
            return lip
        col = mix(skin, deep, smoothstep(-0.01, 0.13, p.y) * smoothstep(-0.03, 0.07, p.z))
        if ridges and p.z > 0.035 and abs(p.x) < 0.065 and ((p.x / 0.021 + 10.5) % 1.0) < 0.24:
            col = shade(col, 0.78)
        return shade(col, 0.96 + 0.08 * _hash(ctr))
    head.mesh(b, tint, cols=res[0], rows=res[1])
    ring_eyes(b, head, sclera, iris, GLOW, (0.04, 0.05, 0.06), lid=shade(skin, 0.7))
    if ears:
        head.ears(b, shade(skin, 0.94), size=0.72)
    head.brows(b, shade(skin, 0.55), slot="hair", thick=0.7)
    neck(b, body, grain(skin, 0.03), radius=0.06)
    return head


def sleek_boot(b, body, side: str, tint, sole, shaft_h: float = 0.16, shaft_r: float = 0.05) -> None:
    """窄长贴脚靴（gear 槽）：比人类靴瘦一圈、鞋头略尖，靴筒贴小腿。"""
    j = body.joints
    k = body.spec.height / 1.75
    ank, toe = j[f"ankle.{side}"], j[f"toe.{side}"]
    region = ("leg", side)
    top = Vector((ank.x, ank.y + 0.004, ank.z + shaft_h * k))
    tube(b, [top, ank + Vector((0, 0.01, 0.0))], lambda t: shaft_r * k * body.spec.limb * (1.04 - 0.08 * t), "gear",
         tint, region, segments=10, cap0=False, cap1=True, up_hint=(1, 0, 0))
    y0, y1 = ank.y + 0.05 * k, toe.y - 0.02 * k
    ctr = Vector((lerp(ank.x, toe.x, 0.5), (y0 + y1) / 2, 0.04 * k))
    t = lambda u, v, c: sole if c.z < 0.011 else _base(tint, u, v, c)
    ellipsoid(b, ctr, (0.042 * k, (y0 - y1) / 2, 0.04 * k), "gear", t, region, rings=6, segments=10,
              squash=lambda d: 1.0 - 0.1 * max(0.0, d.z) - 0.02 * max(0.0, -d.z))
    ellipsoid(b, Vector((ank.x, ank.y + 0.014, ank.z - 0.008)), (0.044 * k, 0.05 * k, 0.052 * k), "gear", t,
              region, rings=5, segments=10)


# ---------------------------------------------------------------------------
# 标尺接缝服装
# ---------------------------------------------------------------------------

def _ruler_stops(total: float, pitch: float, seam: float, sub: int = 1) -> tuple:
    """返回 (弧长位置列表, 每段是否为接缝)：每个刻度间距 = 一条窄接缝 + sub 段面料。"""
    n = max(1, round(total / pitch))
    p = total / n
    stops, kinds = [0.0], []
    for i in range(n):
        s0 = i * p
        stops.append(min(total, s0 + seam))
        kinds.append(True)
        for q in range(1, sub + 1):
            stops.append(min(total, s0 + seam + (p - seam) * q / sub))
            kinds.append(False)
    return stops, kinds


def seamed_shell(b, body, z_top: float, z_bottom: float, off: float, base, seam, pitch: float = 0.1,
                 panels: int = 8, seam_w: float = 0.008, drape: float = 0.5, flare: float = 0.06,
                 slot: str = "cloth", cap_top: bool = True, sub: int = 2, z_ref=None, rsub: int = 1,
                 hem=None, region=("body",)):
    """接缝躯干壳：水平接缝按 pitch 等距（每格 rsub 行）、竖向接缝把一周等分为 panels 片（每片 sub 列）；
    hem 给颜色时最下一格整圈为下摆镶边。返回截面函数。"""
    sec = section_fn(body, off, drape, flare, z_ref)
    stops, kinds = _ruler_stops(z_top - z_bottom, pitch, seam_w, rsub)
    zs = [z_bottom + s for s in stops]
    ang, akinds = [], []
    step = 2 * math.pi / panels
    for j in range(panels):
        a0 = -HALF_PI + step * j
        ang.append(a0)
        akinds.append(True)
        for q in range(sub):
            ang.append(a0 + seam_w / 0.16 + (step - seam_w / 0.16) * q / sub)
            akinds.append(False)
    rows = []
    w, f, bk, cy = sec(z_bottom)
    rows.append([Vector((*body.section_point((w - 0.01, f - 0.01, bk - 0.01, cy), a), z_bottom + 0.02)) for a in ang])
    for z in zs:
        w, f, bk, cy = sec(z)
        rows.append([Vector((*body.section_point((w, f, bk, cy), a), z)) for a in ang])
    nr, nc = len(rows), len(ang)

    def tint(u, v, ctr):
        i = int(round(u * (nr - 1) - 0.5)) - 1
        j = int(round(v * nc - 0.5)) % nc
        if (0 <= i < len(kinds) and kinds[i]) or akinds[j]:
            return _base(seam, u, v, ctr)
        if hem is not None and i <= rsub:
            return _base(hem, u, v, ctr)
        return _base(base, u, v, ctr)
    grid(b, rows, slot, tint, region, wrap=True, cap1=cap_top)
    return sec


def seamed_tube(b, ctrl: list, values: list, scale: float, off: float, base, seam, region, pitch: float = 0.07,
                seam_w: float = 0.006, segments: int = 10, up_hint=(1, 0, 0), stripe: bool = True,
                cap0: bool = True, cap1: bool = False, slot: str = "cloth") -> list:
    """接缝四肢管：沿弧长等距的环向细缝 + 外侧（up_hint 方向）一道竖向标尺线；返回行点阵。"""
    dense = resample(catmull(ctrl, 8), 60)
    acc = [0.0]
    for a, c in zip(dense, dense[1:]):
        acc.append(acc[-1] + (c - a).length)
    total = acc[-1]
    stops, kinds = _ruler_stops(total, pitch, seam_w)
    pts, k = [], 0
    for s in stops:
        while k < len(acc) - 2 and acc[k + 1] < s:
            k += 1
        seg = acc[k + 1] - acc[k] or 1.0
        pts.append(dense[k].lerp(dense[k + 1], (s - acc[k]) / seg))
    prof = arc_profile(ctrl, values)
    fr = [s / total for s in stops]
    n = len(pts)

    def radius(t):
        return prof(fr[min(n - 1, int(round(t * (n - 1))))]) * scale + off

    def tint(u, v, ctr):
        i = int(round(u * (n - 1) - 0.5))
        j = int(round(v * segments - 0.5)) % segments
        if not stripe:
            return _base(seam if (0 <= i < len(kinds) and kinds[i]) else base, u, v, ctr)
        # 外侧标尺：一道竖线（第 0 列）+ 每个刻度一条横向刻痕，逢双数刻度加长
        d = min(j, segments - 1 - j + 1)
        if j == 0 or (0 <= i < len(kinds) and kinds[i] and d <= (2 if (i // 2) % 2 == 0 else 1)):
            return _base(seam, u, v, ctr)
        return _base(base, u, v, ctr)
    rows, _ = tube(b, pts, radius, slot, tint, region, segments=segments, cap0=cap0, cap1=cap1, up_hint=up_hint)
    return rows


def seamed_arms(b, body, off: float, base, seam, cuff=None, pitch: float = 0.07, taper: float = 0.92) -> None:
    j = body.joints
    k = body.spec.height / 1.75 * body.spec.limb
    for s, sg in (("L", 1), ("R", -1)):
        sh, el, wr = j[f"shoulder.{s}"], j[f"elbow.{s}"], j[f"wrist.{s}"]
        end = wr + j[f"hand_dir.{s}"] * 0.01
        ctrl = [sh + Vector((-sg * 0.012, 0.0, 0.04)), sh, sh.lerp(el, 0.5), el, el.lerp(wr, 0.5), wr, end]
        vals = [0.026, 0.05, 0.045, 0.041, 0.037, 0.032 * taper, 0.032 * taper]
        rows = seamed_tube(b, ctrl, vals, k, off, base, seam, ("arm", s), pitch=pitch, segments=12,
                           up_hint=(sg, 0.3, 0))
        last = rows[-1]
        c = sum(last, Vector()) / len(last)
        grid(b, [last, [c + (p - c) * 0.84 for p in last]], "cloth", cuff or base, ("arm", s), wrap=True)


def seamed_legs(b, body, off: float, base, seam, boots, sole, boot_h: float = 0.17, boot_r: float = 0.056,
                pitch: float = 0.08, crotch=None) -> None:
    """接缝裤腿 + 裤裆 + 窄靴（靴为 gear 槽）。"""
    j = body.joints
    k = body.spec.height / 1.75
    kl = k * body.spec.limb
    for s, sg in (("L", 1), ("R", -1)):
        hip, knee, ank = j[f"hip.{s}"], j[f"knee.{s}"], j[f"ankle.{s}"]
        zb = ank.z + boot_h * k - 0.03
        bottom = ank + Vector((0, 0, zb - ank.z))
        ctrl = [hip + Vector((-sg * 0.03, 0.005, 0.11)), hip, hip.lerp(knee, 0.5), knee, knee.lerp(ank, 0.45), bottom]
        vals = [0.104, 0.096, 0.082, 0.066, 0.062, boot_r * 0.94]
        seamed_tube(b, ctrl, vals, kl, off, base, seam, ("leg", s), pitch=pitch, segments=12, up_hint=(sg, 0, 0))
        sleek_boot(b, body, s, boots, sole, shaft_h=boot_h, shaft_r=boot_r)
    shell(b, body, body.z_waist + 0.02, body.z_crotch - 0.035, off + 0.004, crotch or base, drape=0.3, fold=0,
          cap_top=False, rows=6, cols=16)
