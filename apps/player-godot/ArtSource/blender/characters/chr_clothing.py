"""服装壳体：外套/毛衣/罩衫、衣袖、裤腿与裤裆、靴、领口、围巾、披肩、围裙、发型与帽子。

核心职责：基于 Body 截面与 Head 曲面生成分层服装（基础层/中间层/外层/配件），开襟外套用“叠门”环形
          （左襟压右襟、下摆可开衩、领口可开 V 露出内层），开口件加厚封边，闭合件下摆向内回折。
交互契约：各函数把几何写入 Builder 并返回需要复用的点阵；tint 可为线性 RGB 或 f(u, v, 中心点)；
          区域元组决定蒙皮骨链（躯干件 ("body",)、袖 ("arm",S)、裤/靴 ("leg",S)、头饰 ("head",)）。
约束与禁忌：只做冬季磨旧的低饱和服装体块，禁止可读文字与霓虹色；外层不得在静止姿态穿出内层或身体。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

from chr_mesh import Builder, grid, lerp, resample, catmull, smoothstep, tube, ellipsoid, clamp, mix

HALF_PI = math.pi / 2


# ---------------------------------------------------------------------------
# 躯干件
# ---------------------------------------------------------------------------

def section_fn(body, off: float, drape: float = 0.5, flare: float = 0.15, z_ref: float | None = None):
    """返回 z -> 截面；髋关节以下转为覆盖双腿的下摆（按 flare 外扩）。"""
    zh = body.z_hipj
    zr = z_ref if z_ref is not None else body.joints["knee.L"].z
    k = body.spec.height / 1.75
    limb = body.spec.limb

    def sec(z: float):
        if z >= zh:
            return body.garment(z, off, drape)
        w0, f0, b0, cy = body.garment(zh, off, drape)
        t = (zh - z) / max(0.05, zh - zr)
        leg_x = abs(body.joints["hip.L"].x) * lerp(1.0, 0.92, clamp(t))
        need = leg_x + (0.085 - 0.02 * clamp(t)) * k * limb + off + 0.015
        w = max(w0 * (1 + flare * t), need)
        return w, f0 * (1 + flare * 1.25 * t) + 0.01 * t, b0 * (1 + flare * 1.1 * t), cy
    return sec


def sample_z(sec, z0: float, z1: float, count: int) -> list:
    pts = []
    for i in range(201):
        z = lerp(z0, z1, i / 200)
        w, f, b, _ = sec(z)
        pts.append(Vector((w, (f + b) * 0.5, z)))
    acc = [0.0]
    for a, c in zip(pts, pts[1:]):
        acc.append(acc[-1] + (c - a).length)
    out, k = [], 0
    for i in range(count):
        s = acc[-1] * i / (count - 1)
        while k < 199 and acc[k + 1] < s:
            k += 1
        f = (s - acc[k]) / max(1e-9, acc[k + 1] - acc[k])
        out.append(lerp(pts[k].z, pts[k + 1].z, f))
    return out


def surface_at(body, sec, z: float, theta: float, extra: float = 0.0) -> tuple:
    w, f, b, cy = sec(z)
    x, y = body.section_point((w + extra, f + extra, b + extra, cy), theta)
    p = Vector((x, y, z))
    x2, y2 = body.section_point((w + extra, f + extra, b + extra, cy), theta + 0.01)
    t = Vector((x2 - x, y2 - y, 0)).normalized()
    n = t.cross(Vector((0, 0, 1))).normalized()
    return p, n


def coat(b: Builder, body, z_top: float, z_hem: float, off: float, tint, drape: float = 0.6,
         flare: float = 0.15, overlap=0.03, cols: int = 30, rows: int = 24, solid: float = 0.006,
         region=("body",), lining=None, z_ref=None, p: float = 0.82) -> callable:
    """开襟外套壳：overlap(z)>0 为叠门（左襟在上），<0 为开口；返回截面函数供配件贴合。"""
    sec = section_fn(body, off, drape, flare, z_ref)
    zs = sample_z(sec, z_hem, z_top, rows)
    ov = overlap if callable(overlap) else (lambda z, v=overlap: v)
    pts = []
    for z in zs:
        w, f, bk, cy = sec(z)
        o = ov(z)
        ext = o / max(0.05, f)
        th0, th1 = -HALF_PI - ext, 3 * HALF_PI + ext
        line = []
        for j in range(cols + 1):
            th = lerp(th0, th1, j / cols)
            under = 0.0
            if o > 0:
                under = smoothstep(3 * HALF_PI - ext, 3 * HALF_PI + ext * 0.2, th) * 0.008 / max(0.05, f)
            x, y = body.section_point((w, f, bk, cy), th, p, under)
            line.append(Vector((x, y, z)))
        pts.append(line)
    grid(b, pts, "cloth", tint, region, wrap=False, solid=solid, inner_tint=lining)
    return sec


def shell(b: Builder, body, z_top: float, z_bottom: float, off: float, tint, drape: float = 0.4,
          flare: float = 0.08, cols: int = 26, rows: int = 16, region=("body",), fold: float = 0.025,
          cap_top: bool = True, z_ref=None, slot: str = "cloth") -> callable:
    """闭合躯干壳（衬衫/毛衣/马甲/裤裆）：下摆向内回折，顶部封口。"""
    sec = section_fn(body, off, drape, flare, z_ref)
    zs = sample_z(sec, z_bottom, z_top, rows)
    pts = []
    if fold:
        for z, inset in ((z_bottom + fold, 0.012), (z_bottom, 0.006)):
            w, f, bk, cy = sec(z_bottom)
            pts.append([Vector((*body.section_point((w - inset, f - inset, bk - inset, cy), -HALF_PI + 2 * math.pi * j / cols), z))
                        for j in range(cols)])
    for z in zs:
        w, f, bk, cy = sec(z)
        pts.append([Vector((*body.section_point((w, f, bk, cy), -HALF_PI + 2 * math.pi * j / cols), z))
                    for j in range(cols)])
    grid(b, pts, slot, tint, region, wrap=True, cap0=not fold, cap1=cap_top)
    return sec


def band(b: Builder, body, sec, z: float, height: float, extra: float, tint, slot: str = "gear",
         cols: int = 28, region=("body",), solid: float = 0.0) -> None:
    """环绕躯干截面的带子（腰带、臂章以外的环带）。"""
    pts = []
    for zz in (z - height / 2, z, z + height / 2):
        w, f, bk, cy = sec(zz)
        bulge = extra + (0.002 if zz == z else 0.0)
        pts.append([Vector((*body.section_point((w + bulge, f + bulge, bk + bulge, cy), -HALF_PI + 2 * math.pi * j / cols), zz))
                    for j in range(cols)])
    grid(b, pts, slot, tint, region, wrap=True, solid=solid)


def front_panel(b: Builder, body, sec, z_top: float, z_bottom: float, half_angle, tint, extra: float = 0.008,
                rows: int = 14, cols: int = 10, solid: float = 0.005, region=("body",), slot: str = "cloth",
                bulge=None, center: float = -HALF_PI) -> list:
    """贴合躯干正面的面板（围裙、护胸、口袋）；half_angle(z) 给出半宽角，bulge(u,v) 给出额外外鼓。"""
    ha = half_angle if callable(half_angle) else (lambda z, v=half_angle: v)
    pts = []
    for i in range(rows + 1):
        z = lerp(z_bottom, z_top, i / rows)
        a = ha(z)
        line = []
        for j in range(cols + 1):
            th = center - a + 2 * a * j / cols
            e = extra + (bulge(i / rows, j / cols) if bulge else 0.0)
            w, f, bk, cy = sec(z)
            line.append(Vector((*body.section_point((w + e, f + e, bk + e, cy), th), z)))
        pts.append(line)
    grid(b, pts, slot, tint, region, wrap=False, solid=solid)
    return pts


def cape(b: Builder, body, z_top: float, length_front: float, length_back: float, extra: float, tint,
         cols: int = 30, rows: int = 12, solid: float = 0.007, region=None, slot: str = "cloth",
         asym: float = 0.0, front_gap: float = 0.02) -> None:
    """披肩/斗篷：从颈根向外张开的锥面，覆盖肩与上臂；下缘前短后长，可左右不对称（单侧系结）。"""
    j = body.joints
    shx = abs(j["shoulder.L"].x)
    k = body.spec.height / 1.75
    pts = []
    for i in range(rows + 1):
        s = i / rows
        line = []
        for c in range(cols + 1):
            th = -HALF_PI + front_gap + (2 * math.pi - 2 * front_gap) * c / cols
            back = 0.5 + 0.5 * math.sin(th)
            side = math.cos(th)
            length = lerp(length_front, length_back, back ** 0.8) * (1 + asym * side)
            z = z_top - length * s
            r_top = 0.075 * k + extra
            r_sh = shx + 0.07 * k + extra
            r = lerp(r_top, r_sh, smoothstep(0.0, 0.35, s)) + 0.03 * k * s
            depth = lerp(0.075 * k + extra, 0.15 * k + extra, smoothstep(0.0, 0.4, s)) + 0.02 * s
            x = r * math.copysign(abs(side) ** 0.8, side)
            y = 0.02 + depth * math.copysign(abs(math.sin(th)) ** 0.8, math.sin(th))
            line.append(Vector((x, y, z)))
        pts.append(line)
    pts.reverse()

    def reg(p):
        if region:
            return region
        ax = abs(p.x)
        side = "L" if p.x > 0 else "R"
        arm = 0.55 * smoothstep(shx - 0.02, shx + 0.06, ax) * smoothstep(z_top - 0.05, z_top - 0.2, p.z)
        return ("mix", {"chest": 1 - arm, f"upper_arm.{side}": arm})
    grid(b, pts, slot, tint, reg, wrap=False, solid=solid)


# ---------------------------------------------------------------------------
# 四肢件
# ---------------------------------------------------------------------------

def arc_profile(path: list, values: list):
    """按控制点弧长位置分段线性插值的半径剖面，避免短段把整条剖面拉偏。"""
    acc = [0.0]
    for a, c in zip(path, path[1:]):
        acc.append(acc[-1] + (Vector(c) - Vector(a)).length)
    knots = [x / acc[-1] for x in acc]

    def fn(t: float) -> float:
        for i in range(len(knots) - 1):
            if t <= knots[i + 1] or i == len(knots) - 2:
                f = (t - knots[i]) / max(1e-9, knots[i + 1] - knots[i])
                return lerp(values[i], values[i + 1], max(0.0, min(1.0, f)))
        return values[-1]
    return fn


def sleeve(b: Builder, body, side: str, off: float, tint, end_extra: float = 0.012, cuff=None,
           segments: int = 14, samples: int = 16, slot: str = "cloth", taper: float = 1.0) -> list:
    j = body.joints
    k = body.spec.height / 1.75 * body.spec.limb
    sh, el, wr = j[f"shoulder.{side}"], j[f"elbow.{side}"], j[f"wrist.{side}"]
    hd = j[f"hand_dir.{side}"]
    start = sh + Vector((-math.copysign(0.012, sh.x), 0.0, 0.04))
    end = wr + hd * end_extra
    jt = body.spec.joint_thick
    path = [start, sh, sh.lerp(el, 0.5), el, el.lerp(wr, 0.5), wr, end]
    prof = arc_profile(path, [0.026, 0.05, 0.045, 0.041 * jt, 0.038, 0.033 * taper, 0.033 * taper])

    def radius(t):
        return prof(t) * k + off * (0.5 + 0.5 * smoothstep(0.0, 0.06, t))
    pts = catmull(path, 6)
    pts = resample(pts, samples)
    rows, frames = tube(b, pts, radius, slot, tint, ("arm", side), segments=segments, cap0=True, cap1=False)
    last, prev = rows[-1], rows[-2]
    c = sum(last, Vector()) / len(last)
    inner = [c + (p - c) * 0.82 - hd * 0.02 for p in last]
    grid(b, [last, [c + (p - c) * 0.9 for p in last], inner], slot, tint, ("arm", side), wrap=True)
    if cuff:
        crow = []
        for rr in rows[-4:]:
            cc = sum(rr, Vector()) / len(rr)
            crow.append([cc + (p - cc) * (1 + cuff[1] / max(0.02, (p - cc).length)) for p in rr])
        grid(b, crow, slot, cuff[0], ("arm", side), wrap=True, solid=0.004)
    return rows


def trouser_leg(b: Builder, body, side: str, off: float, tint, z_bottom: float | None = None,
                flare: float = 0.0, segments: int = 14, samples: int = 18, fold: bool = True,
                end_r: float | None = None) -> list:
    j = body.joints
    k = body.spec.height / 1.75 * body.spec.limb
    hip, knee, ank = j[f"hip.{side}"], j[f"knee.{side}"], j[f"ankle.{side}"]
    top = hip + Vector((-math.copysign(0.03, hip.x), 0.005, 0.11))
    zb = z_bottom if z_bottom is not None else ank.z + 0.04
    bottom = ank + Vector((0, 0, zb - ank.z))
    ctrl = [top, hip, hip.lerp(knee, 0.5), knee, knee.lerp(ank, 0.45), bottom]
    path = catmull(ctrl, 6)
    jt = body.spec.joint_thick
    prof = arc_profile(ctrl, [0.104, 0.098, 0.084, 0.068 * jt, 0.065, 0.058 + flare])

    def radius(t):
        r = prof(t) * k + off
        if end_r is not None:
            # 塞进靴筒的裤脚在靴口以下收窄到靴筒内径，靴口以上保留蓬松
            r = lerp(r, min(r, end_r), smoothstep(0.82, 0.97, t))
        return r
    pts = resample(path, samples)
    rows, _ = tube(b, pts, radius, "cloth", tint, ("leg", side), segments=segments, cap0=True, cap1=False,
                   ellipse=(1.0, 1.08), up_hint=(1, 0, 0))
    if fold:
        last = rows[-1]
        c = sum(last, Vector()) / len(last)
        grid(b, [last, [c + (p - c) * 0.88 + Vector((0, 0, 0.002)) for p in last],
                 [c + (p - c) * 0.84 + Vector((0, 0, 0.03)) for p in last]], "cloth", tint, ("leg", side), wrap=True)
    return rows


def ring_patch(b: Builder, rows: list, i0: int, i1: int, j0: int, j1: int, extra: float, tint,
               region, slot: str = "cloth", solid: float = 0.003) -> None:
    """在管状点阵的子区域上外推一块补丁（护膝、肘补、袖口污渍块）。"""
    out = []
    n = len(rows[0])
    for i in range(i0, i1 + 1):
        ring = rows[i]
        c = sum(ring, Vector()) / len(ring)
        out.append([c + (ring[j % n] - c) * (1 + extra / max(0.01, (ring[j % n] - c).length)) for j in range(j0, j1 + 1)])
    grid(b, out, slot, tint, region, wrap=False, solid=solid)


def boot(b: Builder, body, side: str, tint, sole, shaft_h: float = 0.14, shaft_r: float = 0.052,
         slot: str = "gear", wraps=None, toe_round: float = 1.0, ring: int = 16) -> None:
    """靴筒 + 鞋体；ring 为鞋体截面环段数（靴筒取 ring-2），群众版本传入更低的值。"""
    j = body.joints
    k = body.spec.height / 1.75
    ank, ball, toe = j[f"ankle.{side}"], j[f"ball.{side}"], j[f"toe.{side}"]
    hr = body.spec.heel_raise
    region = ("leg", side)
    shaft_top = Vector((ank.x, ank.y + 0.004, ank.z + shaft_h * k))
    shaft_bot = Vector((ank.x, ank.y + 0.012, max(0.04, ank.z - 0.03)))
    tint_fn = wraps if wraps else tint
    tube(b, [shaft_top, shaft_top.lerp(shaft_bot, 0.5), shaft_bot],
         lambda t: (shaft_r * (1.06 - 0.12 * t)) * k * body.spec.limb, slot, tint_fn, region, segments=ring - 2,
         cap0=False, cap1=True, up_hint=(1, 0, 0))
    tube(b, [shaft_top + Vector((0, 0, -0.012)), shaft_top + Vector((0, 0, 0.004))],
         shaft_r * 1.1 * k * body.spec.limb, slot, tint_fn, region, segments=ring - 2, cap0=False, cap1=False)
    heel_y = ank.y + 0.06 * k
    toe_y = toe.y - 0.014 * k
    prof = [(0.0, 0.034, 0.075), (0.06, 0.047, 0.11), (0.3, 0.051, 0.104), (0.55, 0.055, 0.084), (0.72, 0.058, 0.068),
            (0.88, 0.055, 0.058), (0.96, 0.046, 0.05), (1.0, 0.033 * toe_round, 0.038)]
    alpha = math.atan2(hr, heel_y - ball.y) if hr > 0 else 0.0
    rows = []
    for s, w, top in prof:
        y = lerp(heel_y, toe_y, s)
        hz = top * k / 2
        pts = []
        for c in range(ring):
            a = 2 * math.pi * c / ring
            ca, sa = math.cos(a), math.sin(a)
            x = ank.x + w * k * math.copysign(abs(ca) ** 0.55, ca)
            z = hz + hz * math.copysign(abs(sa) ** 0.6, sa)
            p = Vector((x, y, z))
            if alpha:
                behind = smoothstep(ball.y - 0.02, ball.y + 0.03, y)
                rel = p - Vector((p.x, ball.y, 0.0))
                p = Vector((p.x, ball.y, 0.0)) + Matrix.Rotation(alpha * behind, 3, "X") @ rel
            pts.append(p)
        rows.append(pts)

    def ftint(u, v, c):
        if c.z < 0.018 * k + (hr * smoothstep(ball.y, heel_y, c.y) if hr else 0.0):
            return sole
        return tint_fn(u, v, c) if callable(tint_fn) else tint_fn
    grid(b, rows, slot, ftint, region, wrap=True, cap0=True, cap1=True)


# ---------------------------------------------------------------------------
# 领口与围巾
# ---------------------------------------------------------------------------

def neck_frame(body):
    hc = body.head_center
    return Vector((0, 0.02, body.z_neck)), 0.056 * body.hs * (0.93 if body.spec.sex == "f" else 1.0), hc


def collar(b: Builder, body, kind: str, tint, gap: float = 0.25, height: float = 0.06, spread: float = 0.05,
           cols: int = 26, region=("neck",), slot: str = "cloth") -> None:
    """kind: stand 立领 / fold 翻领 / turtle 高领 / roll 大翻领；gap 为前开口半角（弧度）。"""
    base, r, _ = neck_frame(body)
    k = body.spec.height / 1.75
    if kind == "stand":
        prof = [(r + 0.016, -0.02), (r + 0.014, height * 0.5), (r + 0.018, height)]
    elif kind == "turtle":
        prof = [(r + 0.022, -0.02), (r + 0.012, height * 0.4), (r + 0.015, height * 0.8), (r + 0.024, height),
                (r + 0.03, height * 0.8)]
    elif kind == "fold":
        prof = [(r + 0.014, -0.015), (r + 0.012, height * 0.6), (r + 0.02, height), (r + 0.03, height * 0.85),
                (r + spread * 0.7, height * 0.2), (r + spread, -0.03)]
    else:
        prof = [(r + 0.02, -0.02), (r + 0.02, height * 0.6), (r + 0.035, height), (r + 0.06, height * 0.9),
                (r + spread * 0.85, height * 0.3), (r + spread * 1.1, -0.045)]
    wrap = gap <= 0
    n = cols if wrap else cols + 1
    pts = []
    for rad, dz in prof:
        line = []
        for c in range(n):
            th = (-HALF_PI + 2 * math.pi * c / cols) if wrap else lerp(-HALF_PI + gap, 3 * HALF_PI - gap, c / cols)
            fr = 0.5 - 0.5 * math.sin(th)
            zz = base.z + dz * k - 0.012 * fr
            line.append(Vector((math.cos(th) * rad * 1.08, base.y + math.sin(th) * rad - 0.006 * fr, zz)))
        pts.append(line)
    grid(b, pts, slot, tint, region, wrap=wrap, solid=0.005)


def scarf(b: Builder, body, tint, thick: float = 0.026, tails=((1, 0.32),), loose: float = 0.03,
          region=("neck",), outer: float = 0.05, res=(24, 10, 8, 10)) -> None:
    """围巾：颈圈 + 垂尾；res = (颈圈点数, 颈圈环段数, 垂尾环段数, 垂尾采样数)。"""
    loop_n, loop_seg, tail_seg, tail_samples = res
    base, r, _ = neck_frame(body)
    k = body.spec.height / 1.75
    loop = []
    for i in range(loop_n):
        a = 2 * math.pi * i / loop_n - HALF_PI
        fr = 0.5 - 0.5 * math.sin(a)
        loop.append(Vector((math.cos(a) * (r + thick + loose) * 1.12, base.y + math.sin(a) * (r + thick + loose * 0.8),
                            base.z + 0.015 * k - 0.03 * fr * k)))
    loop.append(loop[0].copy())
    loop.append(loop[1].copy())
    rows, _ = tube(b, loop, thick, "cloth", tint, region, segments=loop_seg, cap0=False, cap1=False,
                   ellipse=(1.0, 1.25), up_hint=(0, 0, 1))
    for side, length in tails:
        start = Vector((side * 0.05 * k, base.y - r - thick * 0.6, base.z - 0.01 * k))
        path = [start]
        for s in (0.25, 0.5, 0.75, 1.0):
            z = start.z - length * s
            sec = body.garment(max(body.z_waist, z), outer, 0.5)
            path.append(Vector((side * (0.05 + 0.02 * s) * k, sec[3] - sec[1] - 0.01 - 0.004 * s, z)))
        tube(b, path, lambda t: thick * (0.95 - 0.1 * t), "cloth", tint, ("body",), segments=tail_seg,
             samples=tail_samples, ellipse=(1.6, 0.42), up_hint=(1, 0, 0))


# ---------------------------------------------------------------------------
# 头发与帽子
# ---------------------------------------------------------------------------

def hairline(front: float, side: float, back: float):
    def fn(th):
        c = -math.sin(th)
        if c >= 0:
            return lerp(side, front, c ** 1.4)
        return lerp(side, back, (-c) ** 1.2)
    return fn


def hair_cap(b: Builder, head, tint, line, base: float = 0.011, volume: float = 0.008, back: float = 0.004,
             slot: str = "hair", rows: int = 10, cols: int = 32, region=("head",), part: float = 0.0,
             edge_tint=None, ramp: float = 0.4) -> None:
    hair_t = tint
    if edge_tint is not None and not callable(tint):
        # 发际线附近向肤色过渡，避免“泳帽”式硬边
        def hair_t(u, v, c):
            return mix(edge_tint, tint, smoothstep(0.0, 0.4, u) ** 0.7)

    def thick(th, s):
        bk = 0.5 + 0.5 * math.sin(th)
        t = base + volume * s * s + back * bk * (1 - s)
        if part:
            t -= part * math.exp(-((th - (-HALF_PI + 0.35)) / 0.08) ** 2) * s
        return lerp(-0.0025, t, smoothstep(0.0, ramp, s)) * head.hs
    head.patch(b, slot, hair_t, region, line, lambda th: HALF_PI - 0.03, thick, rows=rows, cols=cols)


def bob(b: Builder, head, tint, length: float = 0.1, face_half: float = 0.95, phi_top: float = 0.2,
        thick: float = 0.016, cols: int = 22, rows: int = 6) -> None:
    """齐耳短发帘：自头侧向下垂并逐渐外鼓，前缘略长（A 字），发梢向内收。"""
    th0, th1 = -HALF_PI + face_half, 3 * HALF_PI - face_half
    pts = []
    for i in range(rows + 1):
        s = i / rows
        line = []
        for c in range(cols + 1):
            th = lerp(th0, th1, c / cols)
            top = head.point(th, phi_top, thick * head.hs)
            edge = min(c, cols - c) / cols
            drop = length * head.hs * (1.12 - 0.5 * smoothstep(0.0, 0.5, edge))
            ctr = Vector((head.c.x, head.c.y + 0.01, top.z))
            p = ctr + (top - ctr) * (1.0 + 0.22 * math.sin(0.5 * math.pi * s) - 0.08 * s ** 3)
            p.z = top.z - drop * s
            line.append(p)
        pts.append(line)
    pts.reverse()
    grid(b, pts, "hair", tint, ("head",), wrap=False, solid=0.01 * head.hs)


def brim(b: Builder, head, tint, r_in: float, r_out: float, z_local: float, theta_range=None, droop: float = 0.01,
         tilt: float = 0.0, cols: int = 30, slot: str = "cloth", y_shift: float = 0.0, solid: float = 0.006) -> None:
    """帽檐：环形或前部扇形薄片，可下垂/前倾；行从外向内排列使上表面朝上。"""
    hs = head.hs
    full = theta_range is None
    th0, th1 = theta_range if not full else (-HALF_PI, 3 * HALF_PI)
    n = cols if full else cols + 1
    pts = []
    for i in range(4):
        s = 1 - i / 3
        line = []
        for c in range(n):
            th = lerp(th0, th1, c / cols)
            rr = lerp(r_in, r_out, s) * hs
            fr = -math.sin(th)
            x = head.c.x + math.cos(th) * rr * 0.93
            y = head.c.y + y_shift * hs + math.sin(th) * rr
            z = head.c.z + z_local * hs - droop * hs * s * s + tilt * hs * fr * s
            line.append(Vector((x, y, z)))
        pts.append(line)
    grid(b, pts, slot, tint, ("bone", "head"), wrap=full, solid=solid * hs)
