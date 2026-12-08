"""泊星者维护无人机的网格与骨架：倒角浅色机身、三涵道风扇、传感眼、折叠机械臂、扫描光束。

核心职责：以最终尺寸建模（前向 −Y，机身中心离地 1.8 m，根骨在地面）：12 边倒角截面放样的苍白机身，
          沿机身每 0.15 m 一道等距暗色接缝（顶点色线，“如标尺”），两侧蓝灰哑光带、背脊三段等距冷青灯条；
          左前/右前/后方三个涵道（外壳等距竖缝、进气唇冷青灯环、内壁深色、五叶转子与三根导流支架），
          前涵道由侧轴、后涵道由叉架连到机身，可绕 X 轴俯仰；机头八分之一球形传感眼（冷青虹膜环 + 深色镜片）；
          腹下转塔 + 三节折叠机械臂（上臂与前臂左右错开折叠）+ 双爪工具头，工具头内藏可缩放的扇形扫描光线。
交互契约：`build_body(b, rng)` 写入 chr_mesh.Builder；`layout()` 返回 (骨名, 头, 尾, 父骨)；`socket_points()`
          给出眼与工具挂点；槽位：cloth=浅色外壳与接缝，gear=金属件与冷青灯（仅 CYAN 色调发光），skin=镜片。
约束与禁忌：每个刚性部件只绑一根骨；冷青只用 CYAN（线性 0.21, 0.81, 1.0），其它 gear 面蓝通道 < 0.6 以免误发光；
          面数预算 4500；不在此处写动作。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_mesh import KeyTable, hex_lin, shade
from cre_core import TAU, faces, taper_tube, verts

C = hex_lin
CYAN = (0.21, 0.81, 1.0)
PAL = {"shell": C("CDD1D3"), "shell_b": C("C3C8CB"), "seam": C("2E3338"), "band": C("5C6A78"), "alloy": C("2A2D31"),
       "metal": C("6A7078"), "lens": C("0D1418"), "rim": C("3A4048")}
HULL_Z = 1.8
DUCT_Z = 1.84
DUCTS = {"F.L": Vector((0.585, -0.22, DUCT_Z)), "F.R": Vector((-0.585, -0.22, DUCT_Z)), "B": Vector((0.0, 0.74, DUCT_Z))}
R_OUT = 0.2
EYE_C = Vector((0.0, -0.47, HULL_Z - 0.038))
S_ = Vector((0.0, -0.17, 1.575))
E_ = Vector((0.0, 0.25, 1.575))
W_ = Vector((0.0, -0.07, 1.53))
T_ = Vector((0.0, -0.225, 1.515))
SEAMS = (-0.3, -0.15, 0.0, 0.15, 0.3)


def lathe(b, origin, axis, e1, profile: list, segs: int, tint, slot, region, cols=None) -> None:
    """绕轴旋转剖面 [(r, h)]；按剖面法线 (dh, −dr) 自动定绕序；r=0 的端点收成扇形。
    tint/slot 可为 f(band, col)；cols 为自定义列角（弧度）。"""
    axis, e1 = Vector(axis).normalized(), Vector(e1).normalized()
    e2 = axis.cross(e1)
    angs = cols or [TAU * k / segs for k in range(segs)]
    n = len(angs)
    rings = []
    for r, h in profile:
        if r < 1e-6:
            rings.append([b.v(origin + axis * h, region)] * n)
        else:
            rings.append([b.v(origin + axis * h + (e1 * math.cos(a) + e2 * math.sin(a)) * r, region) for a in angs])
    for k in range(len(profile) - 1):
        (r0, h0), (r1, h1) = profile[k], profile[k + 1]
        for j in range(n):
            j1 = (j + 1) % n
            am = 0.5 * (angs[j] + (angs[j1] if j1 else angs[j1] + TAU))
            want = (e1 * math.cos(am) + e2 * math.sin(am)) * (h1 - h0) - axis * (r1 - r0)
            q = [rings[k][j], rings[k][j1], rings[k + 1][j1], rings[k + 1][j]]
            q = [q[i] for i in range(4) if i == 0 or q[i] != q[i - 1]]
            if len(q) > 3 and q[-1] == q[0]:
                q.pop()
            if len(q) < 3:
                continue
            p = [b.co[i] for i in q]
            if (p[1] - p[0]).cross(p[2] - p[0]).dot(want) < 0:
                q = q[::-1]
            b.f(q, slot(k, j) if callable(slot) else slot, tint(k, j) if callable(tint) else tint)


# ---------------------------------------------------------------------------
# 机身
# ---------------------------------------------------------------------------

_HULL = KeyTable([  # (y, 半宽, 上半高, 下半高, 中心偏移 z)：机头下斜成面罩，机尾拉长收细（呼应长颅）
    (-0.47, 0.17, 0.075, 0.105, -0.03),
    (-0.40, 0.235, 0.13, 0.145, -0.02),
    (-0.25, 0.285, 0.19, 0.168, 0.0),
    (-0.05, 0.29, 0.2, 0.17, 0.0),
    (0.15, 0.272, 0.188, 0.158, 0.005),
    (0.33, 0.215, 0.152, 0.122, 0.015),
    (0.47, 0.145, 0.1, 0.08, 0.022),
])


def _hull_dims(y: float) -> tuple:
    return _HULL(y)


def _section(y: float, scale: float = 1.0, brow: float = 0.0) -> list:
    W, Ht, Hb, zc = _hull_dims(y)
    W, Ht, Hb = W * scale, Ht * scale, Hb * scale
    c = 0.36 * min(W, Ht)
    q = 0.3 * c
    pts = [(W, -Hb + c), (W, Ht - c), (W - q, Ht - q), (W - c, Ht), (-(W - c), Ht), (-(W - q), Ht - q),
           (-W, Ht - c), (-W, -Hb + c), (-(W - q), -Hb + q), (-(W - c), -Hb), (W - c, -Hb), (W - q, -Hb + q)]
    return [Vector((x, y - brow * max(0.0, z) / max(1e-6, Ht), HULL_Z + zc + z)) for x, z in pts]


def hull(b) -> None:
    ys = [0.45]
    for s in reversed(SEAMS):
        ys += [s + 0.007, s - 0.007]
    ys += [-0.38, -0.45]
    ys = sorted(set(ys), reverse=True)  # 尾 → 头
    rows = [_section(y) for y in ys]
    rows.insert(0, _section(0.468, 0.84))
    rows.append(_section(-0.466, 0.86, brow=0.035))  # 上缘前探成眉檐，传感眼缩在檐下
    ys = [0.468] + ys + [-0.468]
    idx = verts(b, rows, {"hull": 1.0})

    def tint(i, j, c):
        ya, yb = ys[i], ys[i + 1]
        if any(abs(0.5 * (ya + yb) - s) < 0.008 for s in SEAMS) or i in (0, len(ys) - 2):
            return PAL["seam"] if i not in (0, len(ys) - 2) else PAL["shell_b"]
        panel = sum(1 for s in SEAMS if c.y > s)
        if j in (0, 6) and 0 < panel < 5:
            return PAL["band"]  # 两侧蓝灰哑光带
        if j == 9:
            return shade(PAL["band"], 0.85)  # 腹板
        return PAL["shell"] if panel % 2 == 0 else PAL["shell_b"]

    faces(b, idx, "cloth", tint, wrap=True)
    caps = ((idx[0], Vector((0, 0.47, HULL_Z + _hull_dims(0.47)[3])), True),
            (idx[-1], Vector((0, -0.472, HULL_Z + _hull_dims(-0.47)[3])), False))
    for ring, ctr, start in caps:
        ci = b.v(ctr, {"hull": 1.0})
        for j in range(12):
            j1 = (j + 1) % 12
            tri = [ci, ring[j1], ring[j]] if start else [ci, ring[j], ring[j1]]
            b.f(tri, "cloth", PAL["band"] if start else PAL["shell_b"])
    # 背脊三段等距冷青灯条（标尺刻度）、两侧航行灯
    for y in (-0.225, -0.075, 0.075):
        W, Ht, _, zc = _hull_dims(y)
        _box(b, Vector((0, y, HULL_Z + zc + Ht + 0.003)), (0.028, 0.07, 0.012), "gear", CYAN, {"hull": 1.0})
    for sx in (1, -1):
        y = -0.33
        W, _, _, zc = _hull_dims(y)
        _box(b, Vector((sx * (W + 0.003), y, HULL_Z + zc + 0.02)), (0.012, 0.05, 0.018), "gear", CYAN, {"hull": 1.0})
    # 天线
    top = HULL_Z + _hull_dims(0.24)[1] + _hull_dims(0.24)[3]
    taper_tube(b, [Vector((0.06, 0.24, top - 0.01)), Vector((0.06, 0.25, top + 0.1)), Vector((0.06, 0.255, top + 0.16))],
               lambda t: 0.012 - 0.007 * t, 5, "gear", PAL["metal"], {"hull": 1.0}, cap0=False)
    _box(b, Vector((0.06, 0.255, top + 0.165)), (0.016, 0.016, 0.016), "gear", CYAN, {"hull": 1.0})


def _box(b, c: Vector, size, slot, tint, region) -> None:
    sx, sy, sz = (s / 2 for s in size)
    ids = [b.v(c + Vector((x, y, z)), region) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        b.f([ids[i] for i in f], slot, tint)


def eye(b) -> None:
    prof = [(0.072, -0.006), (0.072, 0.026), (0.066, 0.038), (0.055, 0.042), (0.053, 0.038), (0.04, 0.038),
            (0.039, 0.041), (0.022, 0.052), (0.0, 0.055)]
    tints = [PAL["rim"], PAL["rim"], PAL["alloy"], PAL["alloy"], CYAN, PAL["alloy"], PAL["lens"], PAL["lens"]]
    slots = ["gear"] * 6 + ["skin", "skin"]
    lathe(b, EYE_C, (0, -1, 0), (1, 0, 0), prof, 16, lambda k, j: tints[k], lambda k, j: slots[k], {"eye": 1.0})


# ---------------------------------------------------------------------------
# 涵道与转子
# ---------------------------------------------------------------------------

DUCT_PROFILE = [(R_OUT, -0.055), (R_OUT + 0.005, 0.04), (R_OUT - 0.002, 0.062), (R_OUT - 0.017, 0.07),
                (R_OUT - 0.032, 0.058), (R_OUT - 0.035, 0.035), (R_OUT - 0.035, -0.055), (R_OUT, -0.055)]
DUCT_COLS = sorted({(k * 45 + d) % 360 for k in range(8) for d in (-1.4, 1.4, 15.0, 30.0)})


def duct(b, key: str) -> None:
    c = DUCTS[key]
    cols = [math.radians(a) for a in DUCT_COLS]
    reg = {f"duct.{key}": 1.0}

    def tint(k, j):
        if k == 3:
            return CYAN  # 进气唇灯环
        if k <= 2:
            a = DUCT_COLS[j]
            seam = any(abs(((a - s + 180) % 360) - 180) < 2.0 for s in range(-1, 360, 45))
            return PAL["seam"] if seam and k == 0 else (PAL["shell"] if k == 0 else PAL["shell_b"])
        return PAL["alloy"] if k >= 4 else PAL["rim"]

    lathe(b, c, (0, 0, 1), (1, 0, 0), DUCT_PROFILE, 0, tint, lambda k, j: "cloth" if k <= 2 else "gear", reg,
          cols=cols)
    # 三根导流支架（转子下方），连到内壁
    for k in range(3):
        a = TAU * k / 3 + 0.5
        d = Vector((math.cos(a), math.sin(a), 0))
        _strut(b, c + Vector((0, 0, -0.035)) + d * 0.03, c + d * (R_OUT - 0.03) + Vector((0, 0, -0.035)), reg)
    # 转子：轮毂 + 五叶
    rot = {f"fan.{key}": 1.0}
    lathe(b, c, (0, 0, 1), (1, 0, 0), [(0.0, -0.03), (0.04, -0.03), (0.046, 0.0), (0.038, 0.03), (0.0, 0.035)],
          10, PAL["metal"], "gear", rot)
    for k in range(5):
        _blade(b, c, TAU * k / 5, rot)


def _strut(b, a: Vector, z: Vector, reg) -> None:
    d = (z - a).normalized()
    s = d.cross(Vector((0, 0, 1))).normalized() * 0.008
    u = Vector((0, 0, 0.014))
    ids = [b.v(p, reg) for p in (a - s - u, a + s - u, a + s + u, a - s + u, z - s - u, z + s - u, z + s + u,
                                  z - s + u)]
    for f in ((0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        b.f([ids[i] for i in f], "gear", PAL["alloy"])


def _blade(b, c: Vector, a0: float, reg) -> None:
    secs = []
    for r, chord, pitch in ((0.04, 0.055, 0.5), (0.1, 0.048, 0.34), (0.158, 0.034, 0.2)):
        d = Vector((math.cos(a0), math.sin(a0), 0))
        t = Vector((-math.sin(a0), math.cos(a0), 0))
        lead = t * math.cos(pitch) * chord / 2 + Vector((0, 0, math.sin(pitch) * chord / 2))
        thick = Vector((0, 0, 0.004))
        p = c + d * r + Vector((0, 0, 0.005))
        secs.append([p + lead + thick, p - lead + thick, p - lead - thick, p + lead - thick])
    idx = verts(b, secs, reg)
    for i in range(2):
        for j in range(4):
            j1 = (j + 1) % 4
            q = [idx[i][j], idx[i][j1], idx[i + 1][j1], idx[i + 1][j]]
            b.f(q, "gear", PAL["metal"] if j != 0 else shade(PAL["metal"], 1.2))
    b.f(idx[-1], "gear", PAL["metal"])


def mounts(b) -> None:
    """前涵道侧轴（机身 → 涵道内侧，轴线过涵道中心）、后涵道叉架；轴承环为冷青灯。"""
    for key in ("F.L", "F.R"):
        c = DUCTS[key]
        sx = 1.0 if c.x > 0 else -1.0
        x0 = _hull_dims(c.y)[0] - 0.03
        taper_tube(b, [Vector((sx * x0, c.y, c.z)), Vector((sx * (x0 + 0.05), c.y, c.z)),
                       Vector((c.x - sx * (R_OUT - 0.005), c.y, c.z))], lambda t: 0.045 - 0.015 * t, 8, "cloth",
                   PAL["shell_b"], {"hull": 1.0}, cap0=False, side_hint=Vector((0, 1, 0)))
        lathe(b, c - Vector((sx * (R_OUT + 0.004), 0, 0)), (sx, 0, 0), (0, 0, 1),
              [(0.0, -0.012), (0.036, -0.012), (0.036, 0.0), (0.022, 0.006), (0.0, 0.006)], 10,
              lambda k, j: CYAN if k == 2 else PAL["alloy"], "gear", {f"duct.{key}": 1.0})
    c = DUCTS["B"]
    for sx in (1, -1):
        p0 = Vector((sx * 0.1, 0.42, HULL_Z + 0.02))
        p1 = Vector((sx * (R_OUT + 0.035), c.y - 0.12, c.z))
        p2 = Vector((sx * (R_OUT + 0.035), c.y, c.z))
        taper_tube(b, [p0, p0.lerp(p1, 0.5) + Vector((sx * 0.02, 0, 0.02)), p1, p2], lambda t: 0.026 - 0.006 * t, 6,
                   "cloth", PAL["shell_b"], {"hull": 1.0}, cap0=False, side_hint=Vector((0, 0, 1)))
        lathe(b, Vector((sx * (R_OUT + 0.005), c.y, c.z)), (sx, 0, 0), (0, 0, 1),
              [(0.0, -0.01), (0.03, -0.01), (0.03, 0.012), (0.018, 0.018), (0.0, 0.018)], 10,
              lambda k, j: CYAN if k == 2 else PAL["alloy"], "gear", {"duct.B": 1.0})


# ---------------------------------------------------------------------------
# 机械臂
# ---------------------------------------------------------------------------

def _joint(b, c: Vector, r: float, half: float, bone: str) -> None:
    lathe(b, c, (1, 0, 0), (0, 0, 1),
          [(0.0, -half), (r * 0.5, -half), (r, -half + 0.008), (r, half - 0.008), (r * 0.5, half), (0.0, half)], 10,
          lambda k, j: CYAN if k in (0, 4) else PAL["alloy"], "gear", {bone: 1.0})


def arm(b) -> None:
    lathe(b, Vector((0, S_.y, 1.64)), (0, 0, -1), (1, 0, 0),
          [(0.08, -0.01), (0.078, 0.04), (0.062, 0.055), (0.0, 0.055)], 12,
          lambda k, j: PAL["band"] if k < 1 else PAL["alloy"], lambda k, j: "cloth" if k < 1 else "gear",
          {"hull": 1.0})
    _joint(b, S_, 0.042, 0.06, "arm.1")
    a1 = Vector((-0.03, 0, 0))
    taper_tube(b, [S_ + a1 + Vector((0, 0.03, 0)), S_.lerp(E_, 0.5) + a1 + Vector((0, 0, 0.004)), E_ + a1],
               lambda t: 0.03 - 0.006 * t, 6, "cloth", lambda i, j, c: PAL["seam"] if i == 1 and j % 3 == 0
               else PAL["shell_b"], {"arm.1": 1.0}, ellipse=(0.9, 1.1), side_hint=Vector((1, 0, 0)))
    _joint(b, E_, 0.036, 0.065, "arm.2")
    a2 = Vector((0.035, 0, 0))
    taper_tube(b, [E_ + a2, E_.lerp(W_, 0.3) + a2, W_ + a2], lambda t: 0.024 - 0.005 * t, 6, "gear",
               lambda i, j, c: PAL["band"] if i == 0 else PAL["metal"], {"arm.2": 1.0}, side_hint=Vector((1, 0, 0)))
    _joint(b, W_ + Vector((0.035, 0, 0)), 0.028, 0.035, "arm.3")
    tool_axis = (T_ - W_).normalized()
    head0 = W_ + a2 + tool_axis * 0.02
    taper_tube(b, [head0, head0 + tool_axis * 0.08, T_ + a2 - tool_axis * 0.012],
               lambda t: 0.036 - 0.01 * t, 6, "cloth", PAL["shell"], {"arm.3": 1.0}, side_hint=Vector((1, 0, 0)))
    lathe(b, T_ + a2 - tool_axis * 0.014, tool_axis, (1, 0, 0),
          [(0.026, 0.0), (0.024, 0.01), (0.016, 0.012), (0.0, 0.006)], 10,
          lambda k, j: CYAN if k >= 1 else PAL["alloy"], "gear", {"arm.3": 1.0})
    for side, sx in (("L", 1.0), ("R", -1.0)):
        base = T_ + a2 + Vector((sx * 0.03, 0, 0)) - tool_axis * 0.02
        pts = [base, base + tool_axis * 0.04 + Vector((sx * 0.012, 0, -0.004)), base + tool_axis * 0.075]
        taper_tube(b, pts, lambda t: 0.009 - 0.004 * t, 4, "gear", PAL["alloy"], {f"claw.{side}": 1.0}, cap0=False)
    scan(b, T_ + a2, tool_axis)


def scan(b, apex: Vector, axis: Vector) -> None:
    """扇形扫描光线：七条细光线 + 底边横线，双面；静止时由 scan 骨缩到工具头内。"""
    side = Vector((1, 0, 0))
    reg = {"scan": 1.0}
    L = 0.37
    tips = [apex + axis * L + side * (0.27 * (k - 3) / 3) for k in range(7)]
    a = b.v(apex - axis * 0.004, reg)
    up = axis.cross(side).normalized()
    for t in tips:
        w = (t - apex).cross(up).normalized() * 0.02  # 梳齿状光楔：远看是一片扫描光面
        ids = [a, b.v(t + w, reg), b.v(t - w, reg)]
        b.f(ids, "gear", CYAN)
        b.f(ids[::-1], "gear", CYAN)
    l0, l1 = tips[0] - side * 0.03, tips[-1] + side * 0.03
    q = [b.v(l0 - axis * 0.012, reg), b.v(l1 - axis * 0.012, reg), b.v(l1 + axis * 0.004, reg),
         b.v(l0 + axis * 0.004, reg)]
    b.f(q, "gear", CYAN)
    b.f(q[::-1], "gear", CYAN)


# ---------------------------------------------------------------------------
# 骨架
# ---------------------------------------------------------------------------

def layout() -> list:
    out = [("root", Vector((0, 0, 0)), Vector((0, 0, 0.2)), None),
           ("hull", Vector((0, 0, HULL_Z)), Vector((0, -0.3, HULL_Z)), "root"),
           ("eye", EYE_C, EYE_C + Vector((0, -0.08, 0)), "hull")]
    for key, c in DUCTS.items():
        out.append((f"duct.{key}", c, c + Vector((0, 0, 0.15)), "hull"))
        out.append((f"fan.{key}", c + Vector((0, 0, 0.001)), c + Vector((0, 0, 0.12)), f"duct.{key}"))
    a2 = Vector((0.035, 0, 0))
    out += [("arm.1", S_, E_, "hull"), ("arm.2", E_, W_, "arm.1"), ("arm.3", W_, T_, "arm.2"),
            ("claw.L", T_ + a2 + Vector((0.03, 0, 0)), T_ + a2 + Vector((0.03, -0.06, -0.01)), "arm.3"),
            ("claw.R", T_ + a2 + Vector((-0.03, 0, 0)), T_ + a2 + Vector((-0.03, -0.06, -0.01)), "arm.3"),
            ("scan", T_ + a2, T_ + a2 + (T_ - W_).normalized() * 0.1, "arm.3")]
    return out


def socket_points() -> dict:
    return {"socket.eye": ("eye", EYE_C + Vector((0, -0.07, 0))),
            "socket.tool": ("arm.3", T_ + Vector((0.035, 0, 0)))}


def build_body(b, rng) -> dict:
    hull(b)
    eye(b)
    for key in DUCTS:
        duct(b, key)
    mounts(b)
    arm(b)
    return {}


__all__ = ["build_body", "layout", "socket_points", "CYAN", "PAL"]
