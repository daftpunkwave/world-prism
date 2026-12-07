"""巡裔驮兽的躯干、头颈、四肢与宽蹄网格。

核心职责：在 A 空间放样连续的躯干—颈部被毛主体（肩峰高耸、颈低前伸），建造罗马鼻重头、后掠短角、
          横耳、小眼、深色口鼻垫，四肢为肌肉粗管（前臂/胫部粗、管骨细），蹄为左右分趾的宽圆偶蹄加悬蹄。
交互契约：`build_body(b, spec, rng)` 写入 chr_mesh.Builder；顶点权重区域为 {骨: 权} 字典或回调（A 空间）；
          毛色取 spec.palette；hair 槽=被毛与角，skin 槽=口鼻垫/鼻孔/眼/耳内/蹄。
约束与禁忌：不生成长毛帘（见 cre_beast_coat）与装具（见 cre_beast_gear）；蹄底严格位于 z=0 平面，
          不低于地面；头颈截面不得在颌下露出颈部断口。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

from chr_mesh import catmull, ellipsoid, mix, resample, shade
from cre_beast_rig import (J, LEG_BONES, LEG_PARENT, body_x, head_axes, head_point, leg_bone, leg_chain, leg_points,
                           profile, trunk_w)
from cre_core import TAU, bone, cap, chain, faces, frames_along, section, smoothstep, taper_tube, verts

TRUNK_Y = (1.06, 1.0, 0.92, 0.82, 0.7, 0.55, 0.4, 0.25, 0.1, -0.05, -0.2, -0.35, -0.5, -0.62, -0.74, -0.84,
           -0.92, -0.98, -1.06, -1.18, -1.30, -1.42, -1.52, -1.58)
HEAD_ST = (  # (沿头轴距离, 面向偏移, 半宽, 上半高, 下半高)
    (-0.10, -0.03, 0.13, 0.14, 0.15),
    (0.00, -0.01, 0.16, 0.16, 0.15),
    (0.10, 0.00, 0.165, 0.15, 0.15),
    (0.20, -0.01, 0.14, 0.13, 0.14),
    (0.30, -0.01, 0.12, 0.125, 0.125),
    (0.39, 0.005, 0.12, 0.135, 0.12),
    (0.47, -0.005, 0.125, 0.115, 0.105),
    (0.53, -0.02, 0.105, 0.085, 0.08),
)


def _noise(p: Vector, f: float = 9.0) -> float:
    return 0.5 + 0.5 * math.sin(p.x * f * 1.7 + math.sin(p.y * f) * 2.1 + p.z * f * 1.3)


def trunk(b, pal: dict) -> None:
    """躯干到颈部的一体放样；背脊深色、腹侧偏暗、毛束明暗噪声。"""
    centers = [Vector((0, y, profile(y)[0])) for y in TRUNK_Y]
    fr = frames_along(centers)
    rows = []
    for y, c, (t, s, u) in zip(TRUNK_Y, centers, fr):
        _, w, ht, hb = profile(y)
        rows.append(section(c, s, u, w, ht, hb, 20, power=0.92))
    idx = verts(b, rows, lambda p, i, j: trunk_w(p))

    def tint(i, j, c):
        top = smoothstep(0.55, 0.95, (c.z - 1.0) / 0.6) * smoothstep(0.16, 0.04, abs(c.x))
        base = mix(pal["body"], pal["belly"], smoothstep(1.1, 0.9, c.z))
        base = mix(base, pal["back"], top)
        return shade(base, 0.88 + 0.24 * _noise(c))

    faces(b, idx, "hair", tint, wrap=True)
    cap(b, idx[0], centers[0] + Vector((0, 0.04, 0)), "hair", pal["body"], trunk_w(centers[0]), True)


def head(b, spec, pal: dict) -> dict:
    """罗马鼻重头：颅顶宽、口鼻宽而下垂；口鼻末端两环为裸皮（skin 槽）。"""
    a, s, u = head_axes()
    hk = spec.head
    rows = []
    for sa, uo, w, ht, hb in HEAD_ST:
        c = J["head"] + a * (sa * hk) + u * (uo * hk)
        rows.append(section(c, s, u, w * hk, ht * hk, hb * hk, 16, power=0.9))

    def region(p, i, j):
        rel = p - J["head"]
        sa, uo = rel.dot(a), rel.dot(u)
        base = blend_head(p, sa)
        jaw = smoothstep(0.16, 0.30, sa) * smoothstep(-0.02, -0.07, uo)
        return {k: v * (1 - jaw) for k, v in base.items()} | ({"jaw": jaw} if jaw > 0 else {})

    idx = verts(b, rows, region)
    n = len(rows)

    def tint(i, j, c):
        return shade(pal["face"], 0.9 + 0.2 * _noise(c, 14.0))

    for i in range(n - 1):
        sub = [idx[i], idx[i + 1]]
        if i >= n - 3:
            faces(b, sub, "skin", lambda ii, jj, c: shade(pal["muzzle"], 0.95 + 0.1 * _noise(c, 20.0)), wrap=True)
        else:
            faces(b, sub, "hair", tint, wrap=True)
    tip = J["head"] + a * (0.565 * hk) + u * (-0.02 * hk)
    cap(b, idx[-1], tip, "skin", pal["muzzle"], region(tip, 0, 0), False)
    cap(b, idx[0], None, "hair", pal["face"], region(rows[0][0], 0, 0), True)
    # 鼻孔、眼
    for sx in (1, -1):
        nose = head_point(0.535 * hk, 0.045 * sx * hk, 0.02 * hk)
        ellipsoid(b, nose, (0.022, 0.03, 0.012), "skin", pal["nose"], bone("head"), rings=3, segments=6,
                  basis=Matrix((s, u, a)).transposed())
        eye = head_point(0.13 * hk, 0.152 * sx * hk, 0.035 * hk)
        ellipsoid(b, eye, (0.02, 0.024, 0.018), "skin", pal["eye"], bone("head"), rings=3, segments=6)
        brow = head_point(0.11 * hk, 0.14 * sx * hk, 0.075 * hk)
        ellipsoid(b, brow, (0.045, 0.025, 0.05), "hair", shade(pal["face"], 0.8), bone("head"), rings=3,
                  segments=6, basis=Matrix((s, u, a)).transposed())
    horns(b, spec, pal)
    ears(b, spec, pal)
    return {"muzzle": tip}


def blend_head(p: Vector, sa: float) -> dict:
    if sa > 0.02:
        return {"head": 1.0}
    t = smoothstep(-0.12, 0.02, sa)
    return {"head": 0.4 + 0.6 * t, "neck.2": 0.6 * (1 - t)}


def horns(b, spec, pal: dict) -> None:
    """短而粗的后掠角：自颅顶两侧外伸、向后、梢端下压，带年轮棱。"""
    if spec.horn <= 0:
        return
    hk = spec.head
    for sx in (1, -1):
        base = head_point(0.02 * hk, 0.085 * sx * hk, 0.125 * hk)
        pts = [base, base + Vector((0.11 * sx, 0.01, 0.05)), base + Vector((0.20 * sx, 0.08, 0.06)),
               base + Vector((0.25 * sx, 0.18, 0.01))]
        h = spec.horn
        pts = [base + (q - base) * h for q in pts]
        n = 9 if h > 0.6 else 4
        path = resample(catmull(pts, 6), n)

        def tint(i, j, c, n=n):
            return mix(pal["horn"], pal["horn_tip"], (max(0, i) / (n - 1)) ** 1.6)

        taper_tube(b, path, lambda t: (0.052 - 0.04 * t) * (1.0 + 0.08 * math.cos(t * 9 * math.pi)) * min(1.0, h + 0.3),
                   8, "hair", tint, bone("head"), cap0=False)


def ears(b, spec, pal: dict) -> None:
    hk = spec.head * spec.ear
    for sx, side in ((1, "L"), (-1, "R")):
        root = Vector((0.13 * sx, -1.55, 1.17))
        tipv = Vector((0.19 * sx, 0.05, -0.05)) * hk
        ax = tipv.normalized()
        wdir = Vector((0, 0.25, 1.0))
        wdir = (wdir - ax * wdir.dot(ax)).normalized()
        m = Matrix((ax.cross(wdir), ax, wdir)).transposed()
        centre = root + tipv * 0.55

        def tint(i, j, c, centre=centre):
            return pal["ear_in"] if (c - centre).dot(Vector((0, -1, -0.3))) > 0.004 else pal["face"]

        ellipsoid(b, centre, (0.026, 0.115 * hk, 0.055 * hk), "hair", tint, bone(f"ear.{side}"), rings=4, segments=8,
                  basis=m)


def legs(b, pal: dict) -> None:
    for side in ("L", "R"):
        for fh, rr in (("F", (0.13, 0.12, 0.105, 0.095, 0.088, 0.075, 0.074, 0.062, 0.074, 0.066)),
                       ("H", (0.15, 0.15, 0.13, 0.11, 0.095, 0.076, 0.07, 0.062, 0.074, 0.066))):
            S, E, K, F, T = leg_points(fh, side)
            coronet = F.lerp(T, 0.55) + Vector((0, 0.02, 0.02))
            path = [S + Vector((0, 0, 0.16)), S, S.lerp(E, 0.5), E, E.lerp(K, 0.3), E.lerp(K, 0.75), K,
                    K.lerp(F, 0.5), F, coronet]
            n = len(path)

            def radius(t, rr=rr, n=n):
                x = t * (n - 1)
                i = min(n - 2, int(x))
                return rr[i] + (rr[i + 1] - rr[i]) * (x - i)

            def tint(i, j, c):
                return shade(mix(pal["body"], pal["face"], smoothstep(0.9, 0.4, c.z)), 0.9 + 0.2 * _noise(c, 16.0))

            reg = leg_chain(fh, side)
            taper_tube(b, path, radius, 10, "hair", tint, lambda p, i, j, reg=reg: reg(p), cap0=False,
                       side_hint=Vector((0, -1, 0)), ellipse=(1.14 if fh == "H" else 1.06, 1.0))
            if fh == "H":  # 跗关节后突
                ellipsoid(b, K + Vector((0, 0.06, 0.04)), (0.04, 0.05, 0.06), "hair", pal["body"],
                          {leg_bone(fh, side, "lower"): 0.6, leg_bone(fh, side, "cannon"): 0.4}, rings=3, segments=6)
            hoof(b, fh, side, pal)


def hoof(b, fh: str, side: str, pal: dict) -> None:
    """宽圆偶蹄：两趾外撇、蹄底平贴地面，后上方一对悬蹄。"""
    S, E, K, F, T = leg_points(fh, side)
    hb = leg_bone(fh, side, "hoof")
    c0 = Vector((T.x, T.y + 0.1, 0.0))
    for toe in (1, -1):
        cx = c0.x + toe * 0.066
        splay = toe * 0.14
        rot = Matrix.Rotation(splay, 3, "Z")
        rows = []
        for zf, sc in ((0.0, 1.0), (0.03, 0.97), (0.07, 0.76), (0.1, 0.4)):
            ring = []
            for k in range(8):
                a = TAU * k / 8
                x = math.cos(a) * 0.062
                y = math.sin(a) * 0.1
                if y < 0:  # 前缘收尖
                    x *= 1.0 - 0.3 * (-y / 0.1) ** 2
                q = rot @ Vector((x * sc, y * sc + (1 - sc) * 0.03, 0))
                ring.append(Vector((cx + q.x, c0.y + q.y, zf + 0.002)))
            rows.append(ring)
        idx = verts(b, rows, bone(hb))
        tint = lambda i, j, c: shade(pal["hoof"], 0.85 + 0.3 * (c.z / 0.1))
        faces(b, idx, "skin", tint, wrap=True)
        cap(b, idx[0], None, "skin", shade(pal["hoof"], 0.6), bone(hb), True)
        cap(b, idx[-1], None, "skin", pal["hoof"], bone(hb), False)
        ellipsoid(b, F + Vector((toe * 0.04, 0.07, -0.06)), (0.022, 0.03, 0.02), "skin", pal["hoof"],
                  bone(leg_bone(fh, side, "cannon")), rings=3, segments=5)


def tail_stub(b, pal: dict) -> None:
    path = [J["tail.1"] + Vector((0, -0.05, 0.02)), J["tail.1"], J["tail.2"], J["tail.end"] + Vector((0, 0, 0.1))]
    reg = chain([J["tail.1"] + Vector((0, -0.1, 0)), J["tail.1"], J["tail.2"], J["tail.end"]],
                ["pelvis", "tail.1", "tail.2"], [0.05, 0.06])
    taper_tube(b, path, lambda t: 0.07 - 0.03 * t, 8, "hair", pal["back"], lambda p, i, j: reg(p), cap0=False,
               side_hint=Vector((0, -1, 0)))


def build_body(b, spec, rng) -> dict:
    pal = spec.palette
    trunk(b, pal)
    info = head(b, spec, pal)
    legs(b, pal)
    tail_stub(b, pal)
    return info


__all__ = ["build_body", "LEG_BONES", "LEG_PARENT", "body_x"]
