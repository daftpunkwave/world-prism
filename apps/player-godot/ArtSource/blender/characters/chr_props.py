"""角色身份道具与配件几何。

核心职责：生成识别角色身份的小件（账册卷轴、耳机、笔、钥匙环、护目镜、卷尺、工具、汤勺、眼镜、
          挎包与文件夹、护喉甲、木夹板、种子袋、胸前装置与领环、臂章、号牌、骨扣、背负电台、
          角芽、叶冠、长耳、苔藓簇），并返回需要追加的物种骨骼定义。
交互契约：所有函数写入 chr_mesh.Builder；位置取自 Body 关节点、服装截面函数或 Head 曲面；
          刚性件用 ("bone", 骨名) 区域，长耳与叶片返回 (骨名, 头, 尾, 父骨) 列表供骨架追加。
约束与禁忌：道具不得出现可读文字或标识图形；发光只用于泊星者配件（gear 槽纯亮青色）。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

from chr_mesh import Builder, box, ellipsoid, frame_matrix, grid, lerp, ring_points, smoothstep, tube, shade

HALF_PI = math.pi / 2


def _rigid(bone: str) -> tuple:
    return ("bone", bone)


def cylinder(b: Builder, a: Vector, c: Vector, r: float, slot: str, tint, region, segments: int = 12,
             r_end: float | None = None) -> None:
    re = r if r_end is None else r_end
    tube(b, [a, c], lambda t: lerp(r, re, t), slot, tint, region, segments=segments, cap0=True, cap1=True)


def torus(b: Builder, center: Vector, normal: Vector, R: float, r: float, slot: str, tint, region,
          segments: int = 16, sides: int = 6) -> None:
    n = Vector(normal).normalized()
    x = n.orthogonal().normalized()
    y = n.cross(x)
    loop = [center + (x * math.cos(a) + y * math.sin(a)) * R for a in (2 * math.pi * i / segments for i in range(segments + 2))]
    tube(b, loop, r, slot, tint, region, segments=sides, cap0=False, cap1=False, up_hint=tuple(n))


def ledger_scroll(b: Builder, body, side: str, paper, cover, tie) -> None:
    j = body.joints
    el, wr = j[f"elbow.{side}"], j[f"wrist.{side}"]
    sg = 1 if side == "L" else -1
    mid = el.lerp(wr, 0.55)
    axis = Vector((sg * 0.35, 0.12, 1.0)).normalized()
    c = mid + Vector((0, 0.045, 0.07))
    k = body.spec.height / 1.75
    L, r = 0.34 * k, 0.042 * k
    a, e = c - axis * L * 0.45, c + axis * L * 0.55
    region = _rigid(f"forearm.{side}")

    def t(u, v, cc):
        s = (cc - a).dot(axis) / L
        return cover if (s < 0.06 or s > 0.94) else (tie if abs(s - 0.5) < 0.03 else paper)
    tube(b, [a, a.lerp(e, 0.5), e], r, "gear", t, region, segments=14, cap0=True, cap1=True, up_hint=(1, 0, 0))
    tube(b, [e - axis * 0.004, e + axis * 0.012], r * 0.55, "gear", shade(paper, 0.75), region, segments=10)


def headphones(b: Builder, body, cup, band) -> None:
    k = body.spec.height / 1.75
    z = body.z_neck + 0.05
    region = _rigid("chest")
    for sg in (1, -1):
        c = Vector((sg * 0.1 * k, -0.025 * k, z))
        n = Vector((sg * 0.55, -0.35, 0.75)).normalized()
        cylinder(b, c - n * 0.012, c + n * 0.014, 0.036 * k, "gear", cup, region, segments=14)
        cylinder(b, c + n * 0.014, c + n * 0.02, 0.028 * k, "gear", shade(cup, 0.6), region, segments=14)
    pts = []
    for i in range(9):
        a = math.pi * i / 8
        pts.append(Vector((math.cos(a) * 0.105 * k, -0.01 + math.sin(a) * 0.1 * k, z + 0.02 * math.sin(a) * k)))
    tube(b, pts, 0.008 * k, "gear", band, region, segments=8, samples=12, ellipse=(1.0, 0.6), up_hint=(0, 0, 1))


def pens(b: Builder, body, side: str, colors) -> None:
    j = body.joints
    el, wr = j[f"elbow.{side}"], j[f"wrist.{side}"]
    d = (wr - el).normalized()
    sg = 1 if side == "L" else -1
    out = Vector((sg, 0, 0))
    out = (out - d * out.dot(d)).normalized()
    fwd = d.cross(out).normalized()
    r_sleeve = 0.05 * body.spec.height / 1.75
    for i, col in enumerate(colors):
        base = el.lerp(wr, 0.62) + out * (r_sleeve + 0.003) + fwd * (-0.014 + 0.014 * i)
        cylinder(b, base, base + d * 0.12, 0.0042, "gear", col, _rigid(f"forearm.{side}"), segments=6)
        box(b, frame_matrix(base + d * 0.02 + out * 0.004, d, fwd), (0.03, 0.004, 0.002), "gear", (0.45, 0.42, 0.38),
            _rigid(f"forearm.{side}"))


def key_ring(b: Builder, at: Vector, metal, region=("bone", "hips")) -> None:
    torus(b, at, Vector((1, 0.2, 0)), 0.022, 0.0028, "gear", metal, region, segments=14, sides=5)
    for i in range(4):
        a = -0.9 + 0.55 * i
        top = at + Vector((0.0, math.sin(a) * 0.022, -abs(math.cos(a)) * 0.022 - 0.004))
        d = Vector((0.08 * (i - 1.5), math.sin(a) * 0.5, -1)).normalized()
        box(b, frame_matrix(top + d * 0.024, d, Vector((1, 0, 0))), (0.05, 0.012, 0.003), "gear",
            shade(metal, 0.8 + 0.1 * i), region)


def tape_measure(b: Builder, at: Vector, normal: Vector, case, tape) -> None:
    n = normal.normalized()
    cylinder(b, at, at + n * 0.026, 0.03, "gear", case, ("bone", "hips"), segments=16)
    box(b, frame_matrix(at + n * 0.013 + Vector((0, 0, -0.03)), Vector((0, 0, 1)), n), (0.012, 0.022, 0.016), "gear",
        tape, ("bone", "hips"))


def hammer(b: Builder, at: Vector, metal, wood) -> None:
    cylinder(b, at, at + Vector((0.0, 0.01, -0.24)), 0.011, "gear", wood, ("bone", "hips"), segments=8)
    box(b, frame_matrix(at + Vector((0, 0, 0.012)), Vector((0, 1, 0)), Vector((1, 0, 0))), (0.1, 0.026, 0.026), "gear",
        metal, ("bone", "hips"))


def wrench(b: Builder, at: Vector, metal) -> None:
    box(b, frame_matrix(at + Vector((0, 0, -0.09)), Vector((0, 0, 1)), Vector((1, 0, 0))), (0.2, 0.018, 0.007), "gear",
        metal, ("bone", "hips"))
    torus(b, at + Vector((0, 0, 0.012)), Vector((1, 0, 0)), 0.016, 0.006, "gear", metal, ("bone", "hips"), 12, 5)


def pouch(b: Builder, at: Vector, normal: Vector, size, tint, flap=None, region=("bone", "hips")) -> None:
    n = normal.normalized()
    m = frame_matrix(at + n * size[1] * 0.5, Vector((0, 0, 1)).cross(n), n)
    box(b, m, size, "gear", tint, region)
    if flap is not None:
        m2 = frame_matrix(at + n * (size[1] + 0.002) + Vector((0, 0, size[2] * 0.32)), Vector((0, 0, 1)).cross(n), n)
        box(b, m2, (size[0] * 1.04, 0.006, size[2] * 0.4), "gear", flap, region)


def ladle(b: Builder, body, metal) -> None:
    k = body.spec.height / 1.75
    z = body.z_hipj
    sec_y = body.garment(z, 0.06, 0.6)[2] + 0.012
    base = Vector((-0.07 * k, sec_y + 0.01, z - 0.05))
    top = base + Vector((-0.04, 0.05, 0.3)) * k
    cylinder(b, base, top, 0.008, "gear", metal, ("bone", "hips"), segments=8)
    torus(b, top + Vector((0, 0.012, 0.01)), Vector((1, 0, 0)), 0.014, 0.004, "gear", metal, ("bone", "hips"), 10, 5)
    ellipsoid(b, base + Vector((0, 0.012, -0.03)), (0.05, 0.03, 0.035), "gear", metal, ("bone", "hips"), rings=6,
              segments=10)


def glasses(b: Builder, head, frame, lens, double: bool = False, thread=None) -> None:
    hs = head.hs
    region = ("bone", "head")
    for sg in (1, -1):
        p = head.lookup(sg * 0.031, -0.005) + Vector((0, -0.012 * hs, 0))
        torus(b, p, Vector((0, 1, 0)), 0.0165 * hs, 0.0018 * hs, "gear", frame, region, segments=14, sides=5)
        ellipsoid(b, p + Vector((0, 0.001, 0)), (0.016 * hs, 0.0012 * hs, 0.016 * hs), "gear", lens, region, rings=4,
                  segments=12)
        if double:
            q = p + Vector((0, -0.006 * hs, 0.026 * hs))
            torus(b, q, Vector((0, 0.8, -0.6)), 0.013 * hs, 0.0016 * hs, "gear", frame, region, segments=12, sides=5)
            ellipsoid(b, q, (0.0125 * hs, 0.0012 * hs, 0.0125 * hs), "gear", shade(lens, 0.8), region, rings=4,
                      segments=10, basis=Matrix.Rotation(-0.65, 3, "X"))
        ear = head.lookup(sg * 0.07, -0.012, side="side", y_hint=0.0)
        start = p + Vector((sg * 0.0165 * hs, 0, 0.002))
        temple = [start, start.lerp(ear, 0.5) + Vector((sg * 0.004, 0, 0.002)), ear + Vector((sg * 0.002, 0.012, -0.004))]
        tint = thread if (thread is not None and sg == -1) else frame
        tube(b, temple, 0.0017 * hs, "gear", tint, region, segments=5, cap0=True, cap1=True)
        if thread is not None and sg == -1:
            mid = start.lerp(ear, 0.45)
            tube(b, [mid - Vector((0, 0.008, 0)), mid + Vector((0, 0.008, 0))], 0.0038 * hs, "gear", thread, region,
                 segments=6)
    a = head.lookup(0.0145, -0.002) + Vector((0, -0.012 * hs, 0))
    tube(b, [a, Vector((0, a.y - 0.004, a.z + 0.003)), Vector((-a.x, a.y, a.z))], 0.0017 * hs, "gear", frame,
         region, segments=5)


def satchel(b: Builder, body, side: str, bag, strap, folders=(), sec=None) -> None:
    """侧挎包：包体在 side 一侧胯部，背带斜跨到另一侧肩。"""
    k = body.spec.height / 1.75
    sg = 1 if side == "L" else -1
    z = body.z_hipj + 0.02
    w = (sec(z)[0] if sec else body.garment(z, 0.05)[0])
    c = Vector((sg * (w + 0.035), -0.01, z))
    m = frame_matrix(c, Vector((0, -1, 0)), Vector((0, 0, 1)))
    box(b, m, (0.27 * k, 0.24 * k, 0.07 * k), "gear", bag, ("bone", "hips"))
    m2 = frame_matrix(c + Vector((sg * 0.037 * k, 0, 0.05 * k)), Vector((0, -1, 0)), Vector((0, 0, 1)))
    box(b, m2, (0.275 * k, 0.15 * k, 0.008), "gear", shade(bag, 0.85), ("bone", "hips"))
    for i, col in enumerate(folders):
        mf = frame_matrix(c + Vector((sg * (0.012 - 0.012 * i), -0.05 + 0.045 * i, 0.12 * k + 0.012 * i)),
                          Vector((0, -1, 0)), Vector((0, 0, 1)))
        box(b, mf, (0.2 * k, 0.1 * k, 0.008), "gear", col, ("bone", "hips"))
    osg = -sg
    zn = body.z_neck
    front, back = [], []
    for i in range(8):
        s = i / 7
        z2 = lerp(c.z + 0.1, zn - 0.02, s)
        x2 = lerp(c.x, osg * 0.13 * k, s)
        sec_v = sec(z2) if sec else body.garment(z2, 0.05)
        front.append(Vector((x2, sec_v[3] - sec_v[1] * lerp(0.82, 0.92, s) - 0.012, z2)))
        back.append(Vector((x2, sec_v[3] + sec_v[2] * lerp(0.85, 0.95, s) + 0.012, z2)))
    top_sec = sec(zn + 0.02) if sec else body.garment(zn + 0.02, 0.05)
    peak = Vector((osg * 0.125 * k, top_sec[3], zn + 0.045 * k))
    strap_pts = front + [peak] + back[::-1]
    tube(b, strap_pts, 0.012 * k, "gear", strap, ("body",), segments=6, samples=26, ellipse=(1.0, 0.3),
         up_hint=(0, -1, 0))


def gorget(b: Builder, body, metal, edge) -> None:
    k = body.spec.height / 1.75
    base = Vector((0, 0.02, body.z_neck))
    r = 0.056 * body.hs
    pts = []
    for dz, rr in ((0.045, r + 0.016), (0.02, r + 0.02), (-0.02, r + 0.05), (-0.055, r + 0.085)):
        line = []
        for c in range(17):
            th = lerp(-HALF_PI - 1.05, -HALF_PI + 1.05, c / 16)
            line.append(Vector((math.cos(th) * rr * 1.1, base.y + math.sin(th) * rr, base.z + dz * k)))
        pts.append(line)
    t = lambda u, v, c: edge if (u < 0.2 or u > 0.85 or v < 0.07 or v > 0.93) else metal
    grid(b, pts[::-1], "gear", t, ("neck",), wrap=False, solid=0.005)


def clipboard(b: Builder, body, side: str, wood, paper, clip) -> None:
    """木夹板立在环抱的前臂上、靠住胸口，刚性跟随前臂。"""
    j = body.joints
    el, wr = j[f"elbow.{side}"], j[f"wrist.{side}"]
    k = body.spec.height / 1.75
    sg = 1 if side == "L" else -1
    c = el.lerp(wr, 0.45) + Vector((-sg * 0.02, 0.04, 0.09 * k))
    m = frame_matrix(c, Vector((1, 0, 0)), Vector((0, 0.38, 1)))
    region = _rigid(f"forearm.{side}")
    box(b, m, (0.22 * k, 0.29 * k, 0.009), "gear", wood, region)
    box(b, m @ Matrix.Translation((0.0, -0.01, 0.0055)), (0.19 * k, 0.24 * k, 0.003), "gear", paper, region)
    box(b, m @ Matrix.Translation((0.0, 0.13 * k, 0.009)), (0.07, 0.025, 0.01), "gear", clip, region)


def folder(b: Builder, body, side: str, tint, band) -> None:
    sg = 1 if side == "L" else -1
    k = body.spec.height / 1.75
    z = body.z_chest - 0.04
    w = body.garment(z, body.spec.bulk, 0.6)[0]
    c = Vector((sg * (w + 0.016), -0.02, z))
    m = frame_matrix(c, Vector((0, -1, 0.2)), Vector((0, 0.2, 1)))
    box(b, m, (0.33 * k, 0.24 * k, 0.026), "gear", tint, _rigid("chest"))
    box(b, m @ Matrix.Translation((0.05, 0, 0)), (0.025, 0.245 * k, 0.03), "gear", band, _rigid("chest"))


def seed_pouch(b: Builder, at: Vector, tint, tie) -> None:
    ellipsoid(b, at, (0.042, 0.03, 0.05), "gear", tint, ("bone", "hips"), rings=7, segments=10,
              squash=lambda d: 1.0 - 0.25 * max(0.0, d.z) ** 2)
    torus(b, at + Vector((0, 0, 0.038)), Vector((0, 0, 1)), 0.018, 0.004, "gear", tie, ("bone", "hips"), 12, 5)
    cylinder(b, at + Vector((0, 0, 0.04)), at + Vector((0.006, 0, 0.065)), 0.009, "gear", tint, ("bone", "hips"),
             segments=8, r_end=0.014)


def chest_device(b: Builder, at: Vector, normal: Vector, casing, glow) -> None:
    n = normal.normalized()
    m = frame_matrix(at + n * 0.01, Vector((1, 0, 0)), Vector((0, 0, 1)))
    box(b, m, (0.06, 0.05, 0.02), "gear", casing, ("bone", "chest"))
    cylinder(b, at + n * 0.019, at + n * 0.024, 0.016, "gear", glow, ("bone", "chest"), segments=14)
    for dx in (-0.022, 0.022):
        box(b, frame_matrix(at + n * 0.021 + Vector((dx, 0, -0.018)), Vector((1, 0, 0)), Vector((0, 0, 1))),
            (0.008, 0.006, 0.004), "gear", glow, ("bone", "chest"))


def collar_band(b: Builder, body, metal, glow, z_off: float = 0.03, r_extra: float = 0.006) -> None:
    base = Vector((0, 0.02, body.z_neck + z_off))
    r = 0.058 * body.hs + r_extra
    loop = [Vector((math.cos(a) * r * 1.04, base.y + math.sin(a) * r * 0.94, base.z - 0.006 * (0.5 - 0.5 * math.sin(a))))
            for a in (2 * math.pi * i / 24 - HALF_PI for i in range(26))]

    def t(u, v, c):
        ang = math.atan2(c.y - base.y, c.x)
        return glow if (math.sin(ang * 4) > 0.75 and c.y < base.y) else metal
    tube(b, loop, 0.007, "gear", t, ("neck",), segments=6, cap0=False, cap1=False, ellipse=(0.6, 1.4),
         up_hint=(0, 0, 1))


def armband(b: Builder, body, side: str, tint, r_sleeve: float, t: float = 0.32) -> None:
    j = body.joints
    sh, el = j[f"shoulder.{side}"], j[f"elbow.{side}"]
    a, c = sh.lerp(el, t), sh.lerp(el, t + 0.17)
    tube(b, [a, c], r_sleeve + 0.005, "gear", tint, ("arm", side), segments=14, cap0=False, cap1=False)


def tag_plate(b: Builder, at: Vector, normal: Vector, metal, mark) -> None:
    n = normal.normalized()
    side = Vector((0, 0, 1)).cross(n).normalized()
    m = frame_matrix(at + n * 0.003, side, Vector((0, 0, 1)))
    box(b, m, (0.055, 0.036, 0.004), "gear", metal, ("bone", "chest"))
    for i in range(3):
        box(b, m @ Matrix.Translation((-0.015 + 0.015 * i, -0.002, 0.0025)), (0.008, 0.016, 0.0015), "gear", mark,
            ("bone", "chest"))
    cylinder(b, m @ Vector((0, 0.02, 0.001)), m @ Vector((0, 0.03, 0.001)), 0.0035, "gear", metal, ("bone", "chest"),
             segments=6)


def buttons(b: Builder, pts_normals, tint, r: float = 0.009, region=("body",)) -> None:
    for p, n in pts_normals:
        cylinder(b, p, p + n.normalized() * 0.006, r, "gear", tint, region, segments=8)


def radio_pack(b: Builder, body, case, strap, antenna) -> None:
    k = body.spec.height / 1.75
    z = body.z_chest + 0.01
    back = body.garment(z, body.spec.bulk, 0.6)[2] + 0.01
    c = Vector((0.0, back + 0.045, z))
    m = frame_matrix(c, Vector((1, 0, 0)), Vector((0, 0, 1)))
    box(b, m, (0.24 * k, 0.3 * k, 0.085), "gear", case, ("bone", "chest"))
    box(b, m @ Matrix.Translation((0, -0.1 * k, 0.045)), (0.2 * k, 0.05, 0.01), "gear", shade(case, 0.7), ("bone", "chest"))
    top = c + Vector((0.08 * k, 0.02, 0.15 * k))
    cylinder(b, top, top + Vector((0.03, 0.04, 0.32)) * k, 0.006, "gear", antenna, ("bone", "chest"), segments=6,
             r_end=0.003)
    for sg in (1, -1):
        pts = [c + Vector((sg * 0.07 * k, -0.04, 0.14 * k)), Vector((sg * 0.11 * k, 0.04, body.z_neck + 0.01)),
               Vector((sg * 0.12 * k, -0.07 * k, body.z_neck - 0.03)), Vector((sg * 0.11 * k, -0.13 * k, body.z_chest))]
        tube(b, pts, 0.011 * k, "gear", strap, ("body",), segments=6, samples=10, ellipse=(1.0, 0.35), up_hint=(sg, 0, 0))


def horn_buds(b: Builder, head, tint) -> None:
    for sg in (1, -1):
        p = head.point(-HALF_PI + sg * 0.45, 0.95)
        n = (p - head.c).normalized()
        d = (n + Vector((0, 0.5, 0.3))).normalized()
        cylinder(b, p - d * 0.005, p + d * 0.028 * head.hs, 0.011 * head.hs, "hair", tint, ("bone", "head"),
                 segments=8, r_end=0.002)


def long_ears(b: Builder, head, tint, inner, length: float = 0.2, res=(10, 12), sweep: float = 0.0) -> list:
    """长耳：沿后掠曲线放样的叶形截面，每侧三节骨（ear_base/ear_mid/ear_tip）。
    res 为 (环向段数, 轴向采样数)；sweep>0 让耳尖更向后下方后掠。"""
    bones = []
    hs = head.hs
    for sg, side in ((1, "L"), (-1, "R")):
        root = head.point(-HALF_PI + sg * 1.5, 0.42, -0.004)
        d = Vector((sg * 0.45, 0.8, 0.32 - sweep)).normalized()
        pts = [root]
        for i in range(1, 4):
            dd = (d + Vector((sg * -0.04 * i, 0.12 * i, -0.06 * i))).normalized()
            pts.append(pts[-1] + dd * length * hs / 3)
        names = [f"ear_base.{side}", f"ear_mid.{side}", f"ear_tip.{side}"]
        chain = [root - d * 0.02, *pts]
        region = ("chain", chain, ["head", *names], [0.012, 0.02, 0.02])
        side_n = Vector((sg, -0.2, 0.25)).normalized()

        def tnt(u, v, c, side_n=side_n, pts=pts):
            return inner if math.cos(2 * math.pi * v) < -0.3 else tint
        tube(b, pts, lambda t: 0.026 * hs * math.sin(math.pi * (0.18 + 0.82 * t)) ** 0.8 + 0.002, "skin", tnt, region,
             segments=res[0], samples=res[1], ellipse=(0.28, 1.0), up_hint=tuple(side_n), cap0=True, cap1=True)
        for i in range(3):
            bones.append((names[i], pts[i], pts[i + 1], "head" if i == 0 else names[i - 1]))
    return bones


def leaf_crown(b: Builder, head, tint, rib, res=(10, 10), scale: float = 1.0) -> list:
    """四片叶状冠，每片一根 leaf_<i> 骨；res 为 (环向段数, 轴向采样数)，scale 缩放叶长。"""
    bones = []
    hs = head.hs
    for i in range(4):
        th = -HALF_PI + (i - 1.5) * 0.78
        base = head.point(th, 1.0, 0.004)
        out = Vector((math.cos(th), math.sin(th), 0)).normalized()
        d = (out * 0.55 + Vector((0, 0.15, 1.0))).normalized()
        L = (0.105 + 0.02 * (1 - abs(i - 1.5) / 1.5)) * hs * scale
        d = (out * 0.55 + Vector((0, 0.12, 0.85))).normalized()
        pts = [base]
        for s in range(1, 5):
            dd = (d + out * 0.13 * s - Vector((0, 0, 0.05 * s))).normalized()
            pts.append(pts[-1] + dd * L / 4)
        name = f"leaf_{i}"
        region = ("chain", [base - d * 0.02, base, pts[-1]], ["head", name], [0.012])
        up = out.cross(d).normalized()
        tnt = lambda u, v, c: rib if abs(math.sin(2 * math.pi * v)) > 0.92 else tint
        tube(b, pts, lambda t: 0.034 * hs * math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.6 + 0.0015, "hair", tnt, region,
             segments=res[0], samples=res[1], ellipse=(1.0, 0.2), up_hint=tuple(up), cap0=True, cap1=True)
        bones.append((name, base, pts[-1], "head"))
    return bones


def moss(b: Builder, anchors, tint, dark) -> None:
    for i, (p, n, region) in enumerate(anchors):
        for kidx in range(4):
            a = kidx * 2.1 + i
            off = Vector((math.cos(a), math.sin(a), 0.4 * math.sin(a * 1.7))) * 0.018
            r = 0.016 + 0.006 * math.sin(a * 3)
            ellipsoid(b, p + off + n * 0.004, (r, r, r * 0.45), "hair", tint if kidx % 2 else dark, region, rings=4,
                      segments=8, basis=n.to_track_quat("Z", "Y").to_matrix())
