"""巡裔驮兽的装具：负重兽的毡垫、侧板、骨/木交叉鞍架、帐杆束、皮卷、皮囊、路绳与颈铃；幼兽的绳笼头。

核心职责：按躯干轮廓把毡垫贴在背毛上，在其上架两块侧板与前（兽骨）后（木）两副 X 形鞍架，交叉口托住
          三根前后伸出的帐杆；两侧各挂一捆卷起的毛皮（端面同心卷纹）、皮囊与水囊；左前侧垂下三条带结珠
          与骨签的路绳；颈部皮项圈下挂铜铃。幼兽只有绳笼头与垂下的牵绳。
交互契约：`build_gear(b, spec, rng)` 在 A 空间写入 Builder；槽位 cloth=毡垫与皮货，gear=木/骨架、生皮绑绳、
          项圈、铃、路绳与珠；权重：鞍架与帐杆随 pack，皮卷与囊随 load.L/R，路绳随 cord，铃随 bell，
          牵绳随 lead；返回挂点位置字典（A 空间）。
约束与禁忌：所有装具压在毛面之外或由绑绳吊挂，不得悬空；侧挂件内侧不得插入体侧长毛超过 2 cm；
          帐杆前端不越过头部上方、后端不低于臀高，避免与颈部动画相交。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

from chr_mesh import box, ellipsoid, frame_matrix, hex_lin, mix, shade
from cre_beast_rig import J, body_top, body_x, head_axes, head_point, profile, trunk_w
from cre_core import TAU, blend, bone, cap, faces, lerp, smoothstep, taper_tube, verts

C = hex_lin
FELT, FELT_STRIPE, FELT_DARK = C("6E3A2A"), C("B48C4C"), C("2E3C3A")
WOOD, BONE, RAWHIDE, LEATHER = C("5E4632"), C("CDBFA2"), C("A58866"), C("3A2C22")
HIDE_A, HIDE_B, HIDE_IN = C("6E5844"), C("4E3E30"), C("B8A47E")
BRONZE, ROPE = C("8A6A3A"), C("9E8A64")
BEADS = (C("C08A3A"), C("8E3A2A"), C("3E7A72"), C("D8D0BC"))


def surface(y: float, x: float, lift: float) -> Vector:
    """躯干表面上横向坐标 x 处的点沿截面法线抬高 lift。"""
    zc, w, ht, hb = profile(y)
    xr = min(abs(x), w * 0.999)
    z = zc + ht * math.sqrt(max(0.0, 1.0 - (xr / w) ** 2))
    n = Vector((math.copysign(xr / (w * w), x), 0.0, (z - zc) / (ht * ht))).normalized()
    return Vector((math.copysign(xr, x), y, z)) + n * lift


def blanket(b) -> None:
    ys = [lerp(-0.36, 0.44, i / 8) for i in range(9)]
    rows = []
    for y in ys:
        zc, w, ht, hb = profile(y)
        line = []
        for c in range(13):
            f = lerp(-1.0, 1.0, c / 12)
            ang = (1.0 - abs(f)) * math.pi / 2 * 1.0 + abs(f) * math.radians(8)
            x = math.copysign(w * math.cos(ang), f)
            line.append(surface(y, x, 0.04 + 0.01 * abs(f)))
        rows.append(line)
    idx = verts(b, rows, lambda p, i, j: trunk_w(Vector((0, p.y, 1.3))))

    def tint(i, j, c):
        f = abs(j - 5.5) / 6.0
        if f > 0.82:
            return FELT_STRIPE if j % 2 == 0 else FELT_DARK
        if i in (0, 7):
            return FELT_STRIPE
        return shade(FELT, 0.9 + 0.15 * ((i + j) % 2))

    faces(b, idx, "cloth", tint)


def stick(b, a: Vector, z: Vector, r: float, tint, region, segs: int = 6, n: int = 4) -> None:
    path = [a.lerp(z, i / (n - 1)) for i in range(n)]
    taper_tube(b, path, lambda t: r * (1.0 - 0.15 * t), segs, "gear", tint, region)


def lash(b, centre: Vector, axis: Vector, r: float, region, tint=RAWHIDE) -> None:
    """生皮绑扎：绕轴的扁环。"""
    ax = axis.normalized()
    s = ax.orthogonal().normalized()
    u = ax.cross(s)
    pts = [centre + (s * math.cos(TAU * k / 8) + u * math.sin(TAU * k / 8)) * r for k in range(9)]
    taper_tube(b, pts, 0.012, 4, "gear", tint, region, cap0=False, cap1=False, side_hint=ax)


def frame(b) -> dict:
    pack = bone("pack")
    boards = {}
    for sx in (1, -1):
        f = surface(-0.42, 0.27 * sx, 0.07)
        r = surface(0.50, 0.27 * sx, 0.07)
        mid = (f + r) / 2
        across = surface(0.04, 0.32 * sx, 0.07) - surface(0.04, 0.20 * sx, 0.07)
        m = frame_matrix(mid, r - f, across * sx)
        box(b, m, ((r - f).length, 0.15, 0.03), "gear", WOOD, pack)
        boards[sx] = (f, r)
    crotch = {}
    for y0, tint in ((-0.24, BONE), (0.32, WOOD)):
        top = body_top(y0)
        for sx in (1, -1):
            foot = surface(y0, 0.22 * sx, 0.09)
            tip = Vector((-0.11 * sx, y0, top + 0.36))
            stick(b, foot, tip, 0.03, lambda i, j, c, t=tint: shade(t, 0.9 + 0.1 * (j % 2)), pack)
        foot = surface(y0, 0.22, 0.09)
        crotch[y0] = foot.lerp(Vector((-0.11, y0, top + 0.36)), 0.22 / 0.33)
        lash(b, crotch[y0], Vector((0, 1, 0)), 0.045, pack)
    # 帐杆：三根搁在两个交叉口上，前后伸出
    fy, ry = -0.24, 0.32
    a, z = crotch[fy] + Vector((0, 0, 0.05)), crotch[ry] + Vector((0, 0, 0.05))
    d = (z - a).normalized()
    for k, (ox, oz) in enumerate(((0.0, 0.0), (0.045, 0.035), (-0.045, 0.035))):
        o = Vector((ox, 0, oz))
        p0 = a + o - d * (0.70 - 0.05 * k)
        p1 = z + o + d * (0.85 + 0.06 * k)
        stick(b, p0, p1, 0.022, lambda i, j, c: shade(WOOD, 1.1), pack, segs=5, n=3)
    for c in (crotch[fy], crotch[ry]):
        lash(b, c + Vector((0, 0, 0.07)), Vector((0, 1, 0)), 0.075, pack)
    return {"crotch": crotch, "boards": boards}


def hide_stack(b) -> None:
    y0 = 0.04
    top = body_top(y0)
    ellipsoid(b, Vector((0, y0, top + 0.07)), (0.30, 0.24, 0.07), "cloth", HIDE_A, bone("pack"), rings=4, segments=10)
    ellipsoid(b, Vector((0.02, y0 + 0.02, top + 0.15)), (0.26, 0.2, 0.06), "cloth", HIDE_IN, bone("pack"), rings=4,
              segments=10)
    for dy in (-0.1, 0.12):
        pts = [surface(y0 + dy, 0.28, 0.1), Vector((0.2, y0 + dy, top + 0.17)), Vector((0.0, y0 + dy, top + 0.215)),
               Vector((-0.2, y0 + dy, top + 0.17)), surface(y0 + dy, -0.28, 0.1)]
        taper_tube(b, pts, 0.012, 4, "gear", RAWHIDE, bone("pack"))


def roll(b, sx: int) -> None:
    """一捆卷起的毛皮：圆柱沿 Y，端面以三圈同心环交替毛面与皮面表现卷纹。"""
    load = bone(f"load.{'L' if sx > 0 else 'R'}")
    c = Vector((0.635 * sx, 0.04, 1.21))
    L, r = 0.74, 0.165
    rows = []
    for yy in (-L / 2, -L / 2 + 0.03, 0.0, L / 2 - 0.03, L / 2):
        rr = r * (0.94 if abs(yy) > L / 2 - 0.01 else 1.0)
        rows.append([c + Vector((math.cos(TAU * k / 12) * rr, yy, math.sin(TAU * k / 12) * rr)) for k in range(12)])
    idx = verts(b, rows, load)
    faces(b, idx, "cloth", lambda i, j, cc: shade(HIDE_A, 0.85 + 0.25 * ((j * 7) % 3) / 2), wrap=True, flip=True)
    for end, ring in ((-1, idx[0]), (1, idx[-1])):
        prev = ring
        for k, (fr, t) in enumerate(((0.66, HIDE_IN), (0.36, HIDE_B))):
            pts = [c + Vector((math.cos(TAU * q / 12) * r * fr, end * (L / 2 - 0.005 * (k + 1)),
                               math.sin(TAU * q / 12) * r * fr)) for q in range(12)]
            cur = [b.v(p, load) for p in pts]
            faces(b, [prev, cur], "cloth", t, wrap=True, flip=end > 0)
            prev = cur
        cap(b, prev, None, "cloth", HIDE_IN, load, end > 0)
    for yy in (-0.22, 0.22):
        lash(b, c + Vector((0, yy, 0)), Vector((0, 1, 0)), r + 0.012, load)
        hang = surface(c.y + yy, 0.33 * sx, 0.08)
        stick(b, hang, c + Vector((0, yy, r)) + Vector((-0.02 * sx, 0, 0)), 0.012,
              lambda i, j, cc: RAWHIDE, {"pack": 0.5, load_name(sx): 0.5}, segs=4, n=3)


def load_name(sx: int) -> str:
    return f"load.{'L' if sx > 0 else 'R'}"


def bags(b, sx: int) -> None:
    load = bone(load_name(sx))
    sack = Vector((0.585 * sx, 0.50, 0.96))
    squash = lambda d: 1.0 - 0.18 * max(0.0, d.z) ** 2 + 0.06 * max(0.0, -d.z)
    ellipsoid(b, sack, (0.085, 0.17, 0.2), "cloth", HIDE_B, load, rings=5, segments=8, squash=squash)
    taper_tube(b, [sack + Vector((0, 0, 0.14)), sack + Vector((0, 0, 0.22))], lambda t: 0.05 - 0.025 * t, 6,
               "cloth", HIDE_B, load)
    lash(b, sack + Vector((0, 0, 0.165)), Vector((0, 0, 1)), 0.045, load)
    stick(b, sack + Vector((0, 0, 0.2)), surface(0.48, 0.33 * sx, 0.08), 0.011, lambda i, j, c: RAWHIDE, load,
          segs=4, n=3)
    skin = Vector((0.57 * sx, -0.37, 1.04))
    ellipsoid(b, skin, (0.075, 0.13, 0.16), "cloth", LEATHER, load, rings=4, segments=8, squash=squash)
    stick(b, skin + Vector((0, 0, 0.13)), surface(-0.40, 0.33 * sx, 0.08), 0.011, lambda i, j, c: RAWHIDE, load,
          segs=4, n=3)


def route_cords(b, rng) -> None:
    """路绳：三条打结的皮绳，串赭/红/青色结珠，末端挂骨签。"""
    anchor = surface(-0.42, 0.34, 0.08)
    for k in range(3):
        dy = -0.035 + 0.035 * k
        length = 0.40 + 0.08 * k
        pts = [anchor + Vector((0, dy, 0)), Vector((0.47, -0.42 + dy, 1.25)), Vector((0.505, -0.43 + dy, 1.05)),
               Vector((0.515, -0.44 + dy, 1.42 - length - 0.1))]
        reg = lambda p, i, j: blend({"pack": 1.0}, {"cord": 1.0}, smoothstep(1.4, 1.05, p.z))
        taper_tube(b, pts, 0.008, 4, "gear", RAWHIDE, reg, cap0=False)
        for q in range(3):
            t = 0.35 + 0.22 * q
            p = pts[1].lerp(pts[3], t)
            ellipsoid(b, p, (0.018, 0.018, 0.022), "gear", BEADS[(k + q) % 3], reg(p, 0, 0), rings=3, segments=5)
        tag = pts[3] - Vector((0, 0, 0.035))
        box(b, frame_matrix(tag, (0, 1, 0), (1, 0, 0)), (0.05, 0.012, 0.07), "gear", BEADS[3], reg(tag, 0, 0))


def collar_bell(b) -> None:
    y0 = -1.0
    zc, w, ht, hb = profile(y0)
    pts = []
    for k in range(17):
        a = TAU * k / 16
        pts.append(Vector((math.cos(a) * (w + 0.075), y0 - 0.02 * math.sin(a), zc + math.sin(a) *
                           ((ht + 0.05) if math.sin(a) > 0 else (hb + 0.055)))))
    taper_tube(b, pts, 0.026, 4, "gear", LEATHER, {"neck.1": 0.8, "chest": 0.2}, cap0=False, cap1=False,
               ellipse=(1.0, 0.35), side_hint=Vector((0, 1, 0)))
    top = Vector((0, -1.04, zc - hb - 0.04))
    rows = []
    for h, r in ((0.0, 0.025), (-0.03, 0.045), (-0.09, 0.055), (-0.15, 0.075), (-0.165, 0.08)):
        rows.append([top + Vector((math.cos(TAU * k / 10) * r, math.sin(TAU * k / 10) * r, h)) for k in range(10)])
    idx = verts(b, rows, bone("bell"))
    faces(b, idx, "gear", lambda i, j, c: shade(BRONZE, 0.8 + 0.12 * i), wrap=True, flip=True)
    cap(b, idx[0], top + Vector((0, 0, 0.01)), "gear", BRONZE, bone("bell"), False)
    cap(b, idx[-1], top + Vector((0, 0, -0.12)), "gear", shade(BRONZE, 0.25), bone("bell"), True)
    ellipsoid(b, top + Vector((0, 0, -0.16)), (0.02, 0.02, 0.025), "gear", shade(BRONZE, 0.5), bone("bell"), rings=3,
              segments=5)
    stick(b, top + Vector((0, 0, 0.06)), top, 0.012, lambda i, j, c: LEATHER, {"neck.1": 0.5, "bell": 0.5}, segs=4,
          n=2)


def girth(b, sx: int) -> None:
    side = "L" if sx > 0 else "R"
    pts = [surface(0.06, 0.30 * sx, 0.07), Vector((0.47 * sx, 0.06, 1.28)), Vector((0.505 * sx, 0.06, 1.0)),
           Vector((0.525 * sx, 0.06, 0.80)), Vector((0.49 * sx, 0.06, 0.70))]
    reg = lambda p, i, j: blend({"pack": 1.0}, {f"skirt.F.{side}": 0.5, f"skirt.B.{side}": 0.5},
                                0.7 * smoothstep(1.3, 0.8, p.z))
    taper_tube(b, pts, 0.03, 4, "gear", RAWHIDE, reg, cap0=False, ellipse=(0.35, 1.0))


def halter(b, spec, rng) -> None:
    """幼兽绳笼头：鼻环、额后头绳、颊绳与颌下环，牵绳垂到膝高并散开绳头。"""
    a, s, u = head_axes()
    hk = spec.head
    reg = bone("head")
    for sa, grow in ((0.36, 0.022), (0.02, 0.03)):
        pts = []
        for k in range(13):
            ang = TAU * k / 12
            w, ht, hb = (0.12, 0.13, 0.125) if sa > 0.2 else (0.16, 0.16, 0.15)
            pts.append(head_point(sa * hk, math.cos(ang) * (w + grow) * hk,
                                  math.sin(ang) * ((ht if math.sin(ang) > 0 else hb) + grow) * hk))
        taper_tube(b, pts, 0.011, 4, "gear", ROPE, reg, cap0=False, cap1=False)
    for sx in (1, -1):
        p0 = head_point(0.36 * hk, 0.11 * sx * hk, -0.06 * hk)
        p1 = head_point(0.02 * hk, 0.15 * sx * hk, -0.08 * hk)
        taper_tube(b, [p0, p1], 0.01, 4, "gear", ROPE, reg)
    ring = head_point(0.34 * hk, 0.0, -0.15 * hk)
    lash(b, ring, a, 0.025, reg, tint=C("5A5048"))
    lead = [ring, ring + Vector((0.01, 0.03, -0.12)), ring + Vector((0.02, 0.07, -0.26)),
            Vector((ring.x + 0.02, ring.y + 0.08, 0.40))]
    taper_tube(b, lead, 0.012, 4, "gear", ROPE, lambda p, i, j: blend({"head": 1.0}, {"lead": 1.0},
                                                                      smoothstep(ring.z, ring.z - 0.15, p.z)))
    tag = head_point(0.02 * hk, 0.17 * hk, -0.1 * hk)
    box(b, frame_matrix(tag, a, s), (0.05, 0.01, 0.04), "gear", BEADS[0], reg)


def build_gear(b, spec, rng) -> dict:
    if not spec.loaded:
        halter(b, spec, rng)
        return {"lead": head_point(0.34 * spec.head, 0.0, -0.15 * spec.head)}
    blanket(b)
    info = frame(b)
    hide_stack(b)
    for sx in (1, -1):
        roll(b, sx)
        bags(b, sx)
        girth(b, sx)
    route_cords(b, rng)
    collar_bell(b)
    return {"back": info["crotch"][-0.24] + Vector((0, 0.28, 0.1)), "lead": Vector((0, -1.04, 0.8))}
