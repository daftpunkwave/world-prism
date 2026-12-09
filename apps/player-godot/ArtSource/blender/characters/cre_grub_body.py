"""根庭幼体的网格：分节软躯干、树皮背甲、苔藓与叶芽、根状短腿、无眼钝头与根须、微光气孔。

核心职责：在 cre_grub_rig 的最终空间里放样低矮宽扁的 8 段躯干（腹面苍白柔软、节间收缩、淡色细脉），
          逐节盖上后缘翘起的树皮甲片（纵向沟脊、裂纹、后段新生甲片更浅更薄），在甲片台阶缝里铺苔藓、沿背脊
          冒出成对小叶芽；两侧 6 对膝部外拱的根状短腿；钝头前端是内凹的皱口，周围一圈细根须，两条长触角；
          侧腹 5 个微光气孔（gear 槽，青绿色调由引擎按夜色呼吸发光）。
交互契约：`build_body(b, rng)` 写入 chr_mesh.Builder 并返回 info；槽位：skin=软体/口，hair=甲片/腿/根须，
          cloth=苔藓/叶芽，gear=仅气孔发光面（色调 GLOW，绿通道明显高于红蓝）；权重为 {骨: 权} 字典。
约束与禁忌：不可爱化——无眼、无圆脸、头小于体宽；足尖与根须末端不低于地面；叶片双面建模（引擎背面剔除）；
          面数预算 6000。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_mesh import catmull, mix, resample, shade, smoothstep
from cre_core import TAU, cap, chain, faces, taper_tube, verts
from cre_grub_rig import (BOUND, GLOW, HEAD_TIP, LEG_SEGS, PAL, SPAN, TAIL_TIP, body_point, feeler_points, leg_name,
                          leg_points, pinch, plate_extent, plate_point, seg_weights)

N_AROUND = 18


def _noise(p: Vector, f: float = 11.0) -> float:
    return 0.5 + 0.5 * math.sin(p.x * f * 1.9 + math.sin(p.y * f * 1.3) * 2.3 + p.z * f * 1.1)


def _sw(p, *_):
    return seg_weights(Vector(p).y)


# ---------------------------------------------------------------------------
# 躯干
# ---------------------------------------------------------------------------

def _trunk_rows() -> list:
    ys = {0.715, 0.70, 0.68, 0.655, 0.62, -0.50, -0.535, -0.575, -0.61, -0.635, -0.652}
    for b in BOUND:
        ys.update((b - 0.03, b, b + 0.03))
    for k in range(len(BOUND) - 1):
        ys.add(0.5 * (BOUND[k] + BOUND[k + 1]))
    return sorted(ys, reverse=True)  # 尾 → 头，保证法线朝外


def _skin_tint(c: Vector, a: float) -> tuple:
    sa = math.sin(a)
    base = mix(PAL["belly"], PAL["flank"], smoothstep(-0.55, 0.15, sa))
    base = mix(base, PAL["flank_dark"], smoothstep(0.15, 0.45, sa))
    base = mix(base, PAL["membrane"], smoothstep(0.5, 0.9, sa) * pinch(c.y))  # 甲片间露出的软膜
    fold = pinch(c.y) * smoothstep(0.3, -0.3, sa)
    base = mix(base, PAL["belly_fold"], 0.8 * fold)
    if sa < 0.1 and abs(math.sin(31.0 * c.y + 2.6 * math.cos(3.0 * a))) < 0.13:
        base = mix(base, PAL["vein"], 0.55)  # 腹侧淡色细脉
    if c.y < BOUND[0] - 0.02:
        head = mix(PAL["flank_dark"], PAL["belly"], smoothstep(0.1, -0.6, sa) * 0.8)
        base = mix(base, head, smoothstep(BOUND[0] - 0.02, BOUND[0] - 0.08, c.y))
        for sx in (1, -1):  # 无眼：只有两对暗色感觉凹点
            for py, pz in ((-0.59, 0.27), (-0.555, 0.25)):
                if (c - Vector((sx * 0.105, py, pz))).length < 0.022:
                    base = PAL["pit"]
    return shade(base, 0.9 + 0.16 * _noise(c))


def trunk(b) -> dict:
    ys = _trunk_rows()
    angles = [TAU * k / N_AROUND - math.pi / 2 for k in range(N_AROUND)]
    rows = [[body_point(y, a)[0] for a in angles] for y in ys]
    idx = verts(b, rows, _sw)
    faces(b, idx, "skin", lambda i, j, c: _skin_tint(c, angles[j] + math.pi / N_AROUND), wrap=True)
    tail = Vector((0, TAIL_TIP, body_point(TAIL_TIP, 0.0)[0].z))
    cap(b, idx[0], tail, "skin", PAL["flank"], seg_weights(TAIL_TIP), True)
    # 前端内凹皱口：唇环 → 内唇 → 口腔
    mc = Vector((0, -0.655, 0.148))
    lip = [mc + (p - mc) * 0.5 + Vector((0, -0.01, 0)) for p in rows[-1]]
    inner = [mc + (p - mc) * 0.2 + Vector((0, 0.01, 0)) for p in rows[-1]]
    ring = verts(b, [lip, inner], {"head": 1.0})
    faces(b, [idx[-1], ring[0]], "skin", lambda i, j, c: shade(PAL["lip"], 0.9 + 0.2 * _noise(c, 30.0)), wrap=True)
    faces(b, [ring[0], ring[1]], "skin", PAL["mouth"], wrap=True)
    cap(b, ring[1], mc + Vector((0, 0.035, 0)), "skin", PAL["mouth"], {"head": 1.0}, False)
    return {"mouth": mc, "lip": lip}


# ---------------------------------------------------------------------------
# 背甲、苔藓、叶芽
# ---------------------------------------------------------------------------

def plates(b, rng) -> None:
    for i in range(8):
        y0, y1, a0, a1 = plate_extent(i)
        nc = 7 if i == 0 else 11
        vs = [1.0, 1.0, 0.75, 0.5, 0.25, 0.0, 0.0]  # 后 → 前
        As = [a0] + [a0 + (a1 - a0) * j / (nc - 1) for j in range(nc)] + [a1]
        jag = [rng.uniform(0.0, 0.14) for _ in As]  # 后缘参差
        amp = [rng.uniform(0.003, 0.008) if j % 2 == 0 else rng.uniform(-0.003, 0.0) for j in range(len(As))]
        rows = []
        for r, v in enumerate(vs):
            line = []
            for j, a in enumerate(As):
                ve = v - jag[j] if v >= 1.0 else v
                rim = r in (0, len(vs) - 1) or j in (0, len(As) - 1)
                if rim:
                    slope = 0.016 if r == 0 else 0.0  # 后缘台阶向后斜收，不是直立的墙
                    p, n = body_point(y0 + (y1 - y0) * ve + slope, a, pinched=False)
                    line.append(p - n * 0.004)
                else:
                    line.append(plate_point(i, ve, a, amp[j] + rng.uniform(-0.002, 0.002))[0])
            rows.append(line)
        idx = verts(b, rows, _sw)
        young = i >= 6
        crack = {(rng.randrange(1, 5), rng.randrange(1, len(As) - 2)) for _ in range(2)}

        def tint(r, j, c, young=young, crack=crack, nA=len(As)):
            if (r, j) in crack:
                return PAL["bark_dark"]
            base = PAL["bark_young"] if young else PAL["bark"]
            if r == 0 or j in (0, nA - 2):
                base = shade(base, 0.62)  # 甲缘侧面
            elif r == 1:
                base = mix(base, PAL["bark_light"], 0.4)  # 后缘新生轮
            elif j % 2 == 1:
                base = mix(base, PAL["bark_dark"], 0.45)  # 纵沟
            if r > 0 and _noise(c, 23.0) * _noise(c * 1.7, 9.0) > 0.86:
                base = mix(base, PAL["lichen"], 0.45)  # 地衣斑
            return shade(base, 0.86 + 0.26 * _noise(c, 17.0))

        faces(b, idx, "hair", tint)


def moss(b, rng) -> None:
    """苔藓贴片：多长在上一块甲片后缘台阶下的缝里与背脊两侧，左右不对称。"""
    spots = []
    for i in range(1, 7):
        for _ in range(2 if i in (2, 3, 4) else 1):
            spots.append((i, rng.uniform(0.2, 0.32), rng.uniform(0.9, 2.2), rng.uniform(0.32, 0.55)))
    spots.append((5, 0.55, 2.35, 0.4))
    spots.append((2, 0.6, 0.85, 0.35))
    for i, v0, ac, da in spots:
        nu, nv = 6, 5
        dv = 0.35 if v0 < 0.4 else 0.3
        rows = []
        for r in range(nv):
            line = []
            for k in range(nu):
                u, w = k / (nu - 1), r / (nv - 1)
                edge = min(u, 1 - u, w, 1 - w)
                h = 0.0 if edge < 1e-6 else (0.01 + 0.022 * rng.random()) * smoothstep(0.0, 0.3, edge) ** 0.5
                v = min(1.0, v0 + dv * (1 - w))
                _, _, a0, a1 = plate_extent(i)
                a = min(a1 - 0.05, max(a0 + 0.05, ac - da / 2 + da * u + 0.06 * math.sin(7 * w + i)))
                line.append(plate_point(i, v, a, h - 0.001)[0])
            rows.append(line)
        idx = verts(b, rows, _sw)
        faces(b, idx, "cloth", lambda r, k, c: shade(mix(PAL["moss"], PAL["moss_light"], _noise(c, 40.0)),
                                                      0.85 + 0.2 * rng.random()))


def _leaf(b, base: Vector, tip_dir: Vector, length: float, width: float, region) -> None:
    d = tip_dir.normalized()
    side = d.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
    up = side.cross(d).normalized()
    mid = base + d * (length * 0.45)
    pts = [base, mid + side * width + up * 0.004, base + d * length, mid - side * width + up * 0.004,
           mid + up * 0.008]
    ids = [b.v(p, region) for p in pts]
    tip = mix(PAL["bud"], PAL["bud_tip"], 0.5)
    for tri in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)):  # 正面（朝上，带中肋）
        b.f([ids[k] for k in tri], "cloth", PAL["bud"] if 0 in tri else tip)
    for tri in ((0, 3, 1), (1, 3, 2)):  # 背面
        b.f([ids[k] for k in tri], "cloth", shade(PAL["bud"], 0.7))


def buds(b, rng) -> None:
    for i in (2, 3, 4, 5, 6):
        for _ in range(1 if i in (3, 6) else 2):
            a = math.pi / 2 + rng.uniform(-0.45, 0.45)
            base, n = plate_point(i, rng.uniform(0.55, 0.9), a, -0.002)
            reg = seg_weights(base.y)
            h = rng.uniform(0.03, 0.05)
            top = base + (n + Vector((0, 0.15, 0.6))).normalized() * h
            taper_tube(b, [base, base.lerp(top, 0.5), top], lambda t: 0.006 - 0.003 * t, 3, "cloth",
                       PAL["bud"], reg, cap0=False, cap1=False)
            yaw = rng.uniform(0, TAU)
            for k in range(3 if rng.random() < 0.5 else 2):
                ang = yaw + k * TAU / 3
                d = Vector((math.cos(ang), math.sin(ang), 0.9))
                _leaf(b, top, d, rng.uniform(0.032, 0.048), rng.uniform(0.011, 0.016), reg)


# ---------------------------------------------------------------------------
# 腿、根须、触角、气孔
# ---------------------------------------------------------------------------

def _root_tint(n_rows: int, tip_from: float = 0.55):
    def tint(i, j, c):
        t = smoothstep(tip_from, 1.0, max(0, i) / max(1, n_rows - 2))
        return shade(mix(PAL["root"], PAL["root_tip"], t), 0.86 + 0.24 * _noise(c, 25.0))
    return tint


def legs(b) -> None:
    for n in LEG_SEGS:
        for side in ("L", "R"):
            inner, hip, knee, foot = leg_points(n, side)
            sx = 1.0 if side == "L" else -1.0
            seg, up, low = f"seg.{n}", leg_name(n, side, "up"), leg_name(n, side, "low")
            reg = chain([inner, hip, knee, foot], [seg, up, low], [0.02, 0.03])
            bow = Vector((sx * 0.03, 0, 0.012))
            path = [inner, hip, hip.lerp(knee, 0.55) + Vector((0, 0, 0.014)), knee,
                    knee.lerp(foot, 0.4) + bow, knee.lerp(foot, 0.75) + bow * 0.5, foot + Vector((0, 0, 0.016))]
            rr = (0.046, 0.042, 0.034, 0.04, 0.028, 0.022, 0.016)

            def radius(t, rr=rr):
                x = t * (len(rr) - 1)
                i = min(len(rr) - 2, int(x))
                return rr[i] + (rr[i + 1] - rr[i]) * (x - i)

            taper_tube(b, path, radius, 5, "hair", _root_tint(len(path), 0.8), lambda p, i, j, reg=reg: reg(p),
                       cap0=False, side_hint=Vector((0, 1, 0)),
                       wobble=lambda u, a, n=n: 0.006 * math.sin(5 * a + 11 * u + n) * (1 - u))
            # 足端分成三缕短根，贴地外撇（不是尖爪）
            base = foot + Vector((0, 0, 0.03))
            for k in (-1, 0, 1):
                end = foot + Vector((sx * (0.045 - 0.012 * abs(k)), 0.04 * k, 0.012))
                taper_tube(b, [base, base.lerp(end, 0.55) + Vector((0, 0, 0.006)), end],
                           lambda t: 0.012 - 0.007 * t, 4, "hair", mix(PAL["root"], PAL["root_tip"], 0.5), {low: 1.0},
                           cap0=False)


def feelers(b) -> None:
    for side in ("L", "R"):
        base, mid, tip = feeler_points(side)
        root = base + (base - mid).normalized() * 0.04
        sx = 1.0 if side == "L" else -1.0
        reg = chain([root, base, mid, tip], ["head", f"feeler.{side}.1", f"feeler.{side}.2"], [0.015, 0.035])
        kink = mid.lerp(tip, 0.55) + Vector((sx * 0.02, 0.0, -0.025))
        hook = tip + Vector((sx * 0.012, -0.02, 0.025))  # 梢端上挑，像在探
        path = resample(catmull([root, base, mid, kink, tip, hook], 3), 10)
        taper_tube(b, path, lambda t: 0.021 * (1 - t) ** 0.9 + 0.004, 6, "hair", _root_tint(10, 0.75),
                   lambda p, i, j, reg=reg: reg(p), cap0=False, side_hint=Vector((0, 0, 1)),
                   wobble=lambda u, a: 0.004 * math.sin(4 * a + 13 * u) * (1 - u))
        # 侧生细根：自触角中段向外下方分叉
        fork = base.lerp(mid, 0.7)
        twig = [fork, fork + Vector((sx * 0.05, -0.03, -0.03)), fork + Vector((sx * 0.08, -0.045, -0.08))]
        taper_tube(b, twig, lambda t: 0.008 * (1 - t) + 0.002, 4, "hair", PAL["root_tip"],
                   lambda p, i, j, reg=reg: reg(p), cap0=False)


def mouth_roots(b, info: dict, rng) -> None:
    """皱口外一圈短根须，向下外卷，像根胡而不是触手。"""
    mc = info["mouth"]
    lip = info["lip"]
    for k in range(7):
        p = lip[(k * 5 + 2) % len(lip)]
        out = (p - mc)
        out.y = 0.0
        out = out.normalized() if out.length > 1e-4 else Vector((0, 0, -1))
        if out.z > 0.6:
            continue
        L = rng.uniform(0.05, 0.08)
        pts = [p + Vector((0, 0.01, 0)), p + out * L * 0.4 + Vector((0, -0.025, -0.01)),
               p + out * L * 0.8 + Vector((0, -0.035, -0.035)), p + out * L + Vector((0, -0.025, -0.06))]
        for q in pts:
            q.z = max(q.z, 0.06)
        taper_tube(b, resample(catmull(pts, 3), 5), lambda t: 0.009 * (1 - t) + 0.002, 4, "hair",
                   _root_tint(5, 0.3), {"head": 1.0}, cap0=False)


def tail_roots(b, rng) -> None:
    """尾端两缕短根向下垂到近地，从上方看不出尖刺。"""
    for k in (-1, 1):
        p = body_point(0.685, -0.9)[0]
        p.x = 0.03 * k
        end = Vector((0.06 * k, TAIL_TIP + rng.uniform(0.0, 0.02), 0.04))
        pts = [p, p.lerp(end, 0.5) + Vector((0.015 * k, 0.015, -0.005)), end]
        taper_tube(b, resample(catmull(pts, 3), 5), lambda t: 0.014 * (1 - t) + 0.003, 4, "hair",
                   PAL["root"], {"seg.7": 1.0}, cap0=False)


PORES = ((2, 1, 0.02), (3, -1, -0.04), (3, 1, -0.3), (4, 1, -0.07), (5, -1, 0.0), (6, 1, -0.12))


def pores(b) -> None:
    """侧腹气孔：暗色隆起孔缘 + 内壁与孔心发光（gear 槽 GLOW 色调）。"""
    for n, sx, a in PORES:
        y0, y1 = SPAN[f"seg.{n}"]
        y = 0.5 * (y0 + y1) + 0.01
        ang = a if sx > 0 else math.pi - a
        p, nrm = body_point(y, ang)
        t1 = Vector((0, 1, 0))
        t2 = nrm.cross(t1).normalized()
        t1 = t2.cross(nrm).normalized()
        reg = seg_weights(y)
        rings = []
        for r, h in ((0.024, -0.005), (0.017, 0.008), (0.01, 0.003)):
            rings.append([p + nrm * h + (t1 * math.cos(TAU * k / 8) + t2 * math.sin(TAU * k / 8)) * r
                          for k in range(8)])
        idx = verts(b, rings, reg)
        flip = (b.co[idx[0][1]] - b.co[idx[0][0]]).cross(b.co[idx[1][0]] - b.co[idx[0][0]]).dot(nrm) < 0
        faces(b, [idx[0], idx[1]], "skin", PAL["pore_rim"], wrap=True, flip=flip)
        faces(b, [idx[1], idx[2]], "gear", GLOW, wrap=True, flip=flip)
        cap(b, idx[2], p + nrm * 0.001, "gear", GLOW, reg, flip)


def build_body(b, rng) -> dict:
    info = trunk(b)
    plates(b, rng)
    moss(b, rng)
    buds(b, rng)
    legs(b)
    feelers(b)
    mouth_roots(b, info, rng)
    tail_roots(b, rng)
    pores(b)
    return info
