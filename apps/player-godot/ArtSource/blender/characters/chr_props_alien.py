"""泊星者的配件：领环装置、颅环、数据板、重载外骨骼与背挂工具臂。

核心职责：生成泊星者族群语汇里的“精密器件”——颈根硬质领环（正面等距三枚冷青节点）、顺着后倾长颅的细颅环、
          手持数据板（冷青边条）、重载外骨骼（腿部双侧支杆 + 膝/髋作动器、背部动力箱与高出肩线的两根立柱、
          上臂/前臂支杆与肘作动器、脚踏板）、自背柱越过右肩伸到胸前的两节工具臂与夹爪。
交互契约：函数写入 chr_mesh.Builder；刚性件用 ("bone", 骨名)；冷青只用 chr_species_alien.GLOW，且只进 gear 槽
          （引擎按“纯冷青”判定发光）；颅环直接在 AlienHead 曲面上取点，跟随延长的后脑。
约束与禁忌：器件只做几何体块，不出现文字与标识；发光面只放在作动器端盖、节点、灯条，不整片发光。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_clothing import band
from chr_crowd_kit import BAND, grip_point, pack_straps
from chr_mesh import box, ellipsoid, frame_matrix, shade, tube
from chr_props import cylinder
from chr_species_alien import GLOW

HALF_PI = math.pi / 2


def collar_device(b, body, metal, glow=GLOW, height: float = 0.045, r_extra: float = 0.02, nodes: int = 3) -> None:
    """颈根硬质领环：略呈前低后高的扁环，正面一块窄护板，护板上等距 nodes 枚冷青节点，两侧各一枚。"""
    k = body.spec.height / 1.75
    base = Vector((0, 0.02, body.z_neck + 0.004))
    r = 0.058 * body.hs + r_extra
    region = ("bone", "chest")
    loop = []
    for i in range(26):
        a = 2 * math.pi * i / 24 - HALF_PI
        fr = 0.5 - 0.5 * math.sin(a)
        loop.append(Vector((math.cos(a) * r * 1.1, base.y + math.sin(a) * r, base.z + height * 0.5 - 0.02 * fr * k)))
    tube(b, loop, height * 0.5, "gear", metal, region, segments=5, cap0=False, cap1=False, ellipse=(0.3, 1.0),
         up_hint=(0, 0, 1))
    front = Vector((0, base.y - r - 0.006, base.z - 0.01 * k))
    m = frame_matrix(front, Vector((1, 0, 0)), Vector((0, -0.25, 1)))
    box(b, m, (0.1 * k, 0.05 * k, 0.012), "gear", shade(metal, 0.8), region)
    for i in range(nodes):
        x = (i - (nodes - 1) / 2) * 0.028 * k
        p = front + Vector((x, -0.007, 0.004))
        cylinder(b, p, p + Vector((0, -0.005, 0)), 0.0065, "gear", glow, region, segments=8)
    for sg in (1, -1):
        p = Vector((sg * r * 1.14, base.y + 0.01, base.z + height * 0.3))
        cylinder(b, p, p + Vector((sg * 0.006, 0, 0)), 0.008, "gear", glow, region, segments=8)


def shoulder_yoke(b, body, shell_t, edge, outer: float = 0.03, layers: int = 2) -> None:
    """肩甲：每侧 layers 片叠落的陶白穹形甲壳扣在肩头（下半埋进袖管），俯视时肩线变宽变亮；下缘一道深色边。"""
    j = body.joints
    k = body.spec.height / 1.75
    for s, sg in (("L", 1), ("R", -1)):
        sh = j[f"shoulder.{s}"]
        for i in range(layers):
            c = sh + Vector((sg * (0.012 + 0.03 * i) * k, 0.004, -0.035 * i * k))
            n = Vector((sg * (0.3 + 0.35 * i), 0.0, 1.0)).normalized()
            r = (0.056 + 0.5 * outer - 0.01 * i) * k
            arm = 0.4 + 0.3 * i
            region = ("mix", {"chest": 1.0 - arm, f"upper_arm.{s}": arm})
            t = lambda u, v, cc, c=c, n=n, r=r: edge if (cc - c).dot(n) < 0.3 * r else (
                shell_t(u, v, cc) if callable(shell_t) else shell_t)
            ellipsoid(b, c, (r * 1.08, r * 1.15, r * 0.8), "gear", t, region, rings=5, segments=12,
                      basis=n.to_track_quat("Z", "Y").to_matrix(), squash=lambda d: 1.0 - 0.3 * max(0.0, -d.z))


def wrist_display(b, body, side: str, case, glow=GLOW, off: float = 0.03) -> None:
    """腕显：前臂背侧一块扁平小屏，屏面一道冷青。"""
    j = body.joints
    kl = body.spec.height / 1.75 * body.spec.limb
    el, wr = j[f"elbow.{side}"], j[f"wrist.{side}"]
    d = (wr - el).normalized()
    n = (Vector((0, -1, 0.6)) - d * Vector((0, -1, 0.6)).dot(d)).normalized()
    c = el.lerp(wr, 0.66) + n * (0.035 * kl + off)
    region = ("bone", f"forearm.{side}")
    box(b, frame_matrix(c, d, n.cross(d)), (0.08 * kl, 0.05 * kl, 0.014), "gear", case, region)
    box(b, frame_matrix(c + n * 0.008, d, n.cross(d)), (0.055 * kl, 0.03 * kl, 0.003), "gear", glow, region)


def circlet(b, head, metal, glow=GLOW) -> None:
    """细颅环：自额前绕过两侧斜向后上方，顺着延长的后颅收在后脑；额心一枚冷青点。"""
    hs = head.hs
    head.patch(b, "gear", metal, ("head",), lambda th: 0.32 + 0.38 * (0.5 + 0.5 * math.sin(th)),
               lambda th: 0.39 + 0.38 * (0.5 + 0.5 * math.sin(th)), lambda th, s: 0.006 * hs, rows=1, cols=18,
               cap_top=False, solid=0.004 * hs)
    p = head.point(-HALF_PI, 0.36, 0.008 * hs)
    n = (p - head.c).normalized()
    cylinder(b, p - n * 0.002, p + n * 0.005, 0.008 * hs, "gear", glow, ("bone", "head"), segments=8)


def data_slate(b, body, side: str, case, glow=GLOW) -> None:
    """数据板：手里竖拿的薄板，朝外一面一道冷青边条。"""
    j = body.joints
    k = body.spec.height / 1.75
    region = ("bone", f"hand.{side}")
    g = grip_point(body, side)
    d = j[f"hand_dir.{side}"]
    n = j[f"palm.{side}"]
    c = g + n * 0.03 + d * 0.02
    m = frame_matrix(c, d, d.cross(n))
    box(b, m, (0.2 * k, 0.13 * k, 0.012), "gear", case, region)
    box(b, frame_matrix(c + n * 0.007 + d * 0.085 * k, d, d.cross(n)), (0.012, 0.11 * k, 0.003), "gear", glow, region)


def _strut(b, a: Vector, c: Vector, w: float, frame, region) -> None:
    """方截面支杆：两端点之间的长方体（宽 w、厚 0.7w）。"""
    d = (c - a)
    side = d.cross(Vector((0, 1, 0)))
    if side.length < 1e-6:
        side = d.cross(Vector((1, 0, 0)))
    box(b, frame_matrix((a + c) * 0.5, d, side), (d.length, w, w * 0.7), "gear", frame, region)


def _actuator(b, p: Vector, axis: Vector, r: float, joint, glow, region) -> None:
    ax = axis.normalized()
    cylinder(b, p - ax * 0.016, p + ax * 0.018, r, "gear", joint, region, segments=10)
    cylinder(b, p + ax * 0.018, p + ax * 0.023, r * 0.5, "gear", glow, region, segments=8)


def heavy_exo(b, body, outer: float, leg_off: float, frame, joint, glow=GLOW, arm_off: float = 0.03) -> None:
    """重载外骨骼：腿外侧双支杆 + 膝/髋作动器 + 大腿/小腿箍 + 脚踏板；背部动力箱与两根高出肩线的立柱；
    上臂/前臂外侧支杆与肘作动器。"""
    j = body.joints
    k = body.spec.height / 1.75
    kl = k * body.spec.limb
    for s, sg in (("L", 1), ("R", -1)):
        hip, knee, ank = j[f"hip.{s}"], j[f"knee.{s}"], j[f"ankle.{s}"]
        out = Vector((sg, 0, 0))
        top = hip + out * (0.1 * kl + leg_off + 0.03) + Vector((0, 0, -0.02))
        kn = knee + out * (0.07 * kl + leg_off + 0.02)
        an = ank + out * (0.062 * kl + 0.02) + Vector((0, 0, 0.06 * k))
        _strut(b, top, kn, 0.032, frame, ("bone", f"thigh.{s}"))
        _strut(b, kn, an, 0.03, frame, ("bone", f"shin.{s}"))
        _actuator(b, kn, out, 0.04, joint, glow, ("bone", f"shin.{s}"))
        _actuator(b, top + Vector((0, 0, 0.02)), out, 0.046, joint, glow, ("bone", f"thigh.{s}"))
        for bone, a, c2, r in ((f"thigh.{s}", hip, knee, 0.086), (f"shin.{s}", knee, ank, 0.068)):
            m, d = a.lerp(c2, 0.55), (c2 - a).normalized()
            tube(b, [m - d * 0.03, m + d * 0.03], r * kl + leg_off + 0.016, "gear", frame, ("bone", bone),
                 segments=10, cap0=False, cap1=False)
        ball = j[f"ball.{s}"]
        plate = Vector((ank.x, (ank.y + ball.y) / 2 + 0.02, 0.012))
        box(b, frame_matrix(plate, Vector((1, 0, 0)), Vector((0, 1, 0))), (0.11 * k, 0.2 * k, 0.018), "gear",
            shade(frame, 0.8), ("bone", f"foot.{s}"))
        cylinder(b, an, Vector((an.x, ank.y + 0.04, 0.03)), 0.012, "gear", joint, ("bone", f"foot.{s}"), segments=6)
        sh, el, wr = j[f"shoulder.{s}"], j[f"elbow.{s}"], j[f"wrist.{s}"]
        ua = (el - sh).normalized()
        o_up = (out - ua * out.dot(ua)).normalized()
        fa = (wr - el).normalized()
        o_fa = (out - fa * out.dot(fa)).normalized()
        e = el + o_up * (0.045 * kl + arm_off + 0.012)
        _strut(b, sh + o_up * (0.05 * kl + arm_off + 0.016) + ua * 0.05, e, 0.026, frame, ("bone", f"upper_arm.{s}"))
        _strut(b, e, wr + o_fa * (0.035 * kl + arm_off + 0.01) - fa * 0.03, 0.024, frame, ("bone", f"forearm.{s}"))
        _actuator(b, e, o_up, 0.03, joint, glow, ("bone", f"forearm.{s}"))
        _actuator(b, sh + o_up * (0.055 * kl + arm_off + 0.02) + Vector((0, 0, 0.02)), o_up, 0.042, joint, glow,
                  ("bone", f"upper_arm.{s}"))
    sec = lambda z: body.garment(z, outer, 0.6)
    w, f, bk, cy = sec(body.z_chest)
    region = ("bone", "chest")
    pc = Vector((0, cy + bk + 0.07, body.z_chest - 0.02))
    box(b, frame_matrix(pc, Vector((1, 0, 0)), Vector((0, 0, 1))), (0.3 * k, 0.36 * k, 0.12), "gear", frame, region)
    for dz in (-0.08, -0.03, 0.02):
        box(b, frame_matrix(pc + Vector((0, 0.061, dz * k)), Vector((1, 0, 0)), Vector((0, 0, 1))),
            (0.2 * k, 0.012, 0.004), "gear", glow, region)
    for sg in (1, -1):
        a = pc + Vector((sg * 0.12 * k, 0.03, -0.16 * k))
        e = Vector((sg * 0.13 * k, pc.y + 0.05, body.z_neck + 0.24 * k))
        _strut(b, a, e, 0.034, joint, region)
        cylinder(b, e, e + Vector((0, 0, 0.012)), 0.02, "gear", glow, region, segments=8)
    _strut(b, Vector((-0.13 * k, pc.y + 0.05, body.z_neck + 0.12 * k)),
           Vector((0.13 * k, pc.y + 0.05, body.z_neck + 0.12 * k)), 0.03, joint, region)
    zh = body.z_hipj + 0.04
    hw, hf, hb, hcy = sec(zh)
    band(b, body, sec, zh, 0.06, 0.016, frame, cols=BAND)
    cylinder(b, pc - Vector((0, 0.02, 0.18 * k)), Vector((0, hcy + hb + 0.02, zh)), 0.02, "gear", joint, ("body",),
             segments=6)
    pack_straps(b, body, pc, 0.15 * k, frame, spread=0.09)


def tool_arm(b, body, metal, joint, jaw, glow=GLOW, outer: float = 0.05) -> None:
    """背挂工具臂：自右立柱顶端出发，两节折臂越过右肩向前下方伸出，末端一对夹爪；刚性跟随胸骨。"""
    k = body.spec.height / 1.75
    region = ("bone", "chest")
    w, f, bk, cy = body.garment(body.z_chest, outer, 0.6)
    j0 = Vector((-0.13 * k, cy + bk + 0.12, body.z_neck + 0.2 * k))
    j1 = Vector((-0.26 * k, cy + 0.02, body.z_neck + 0.28 * k))
    j2 = Vector((-0.26 * k, cy - f - 0.2 * k, body.z_neck + 0.06 * k))
    for a, e, r in ((j0, j1, 0.022), (j1, j2, 0.018)):
        cylinder(b, a, e, r, "gear", metal, region, segments=8)
    for p, r in ((j0, 0.032), (j1, 0.03)):
        ellipsoid(b, p, (r, r, r), "gear", joint, region, rings=5, segments=8)
    d = (j2 - j1).normalized()
    cylinder(b, j2 - d * 0.01, j2 + d * 0.03, 0.028, "gear", joint, region, segments=10)
    cylinder(b, j2 + d * 0.03, j2 + d * 0.036, 0.014, "gear", glow, region, segments=8)
    side = d.cross(Vector((0, 0, 1))).normalized()
    for sg in (1, -1):
        base = j2 + d * 0.03 + side * sg * 0.02
        tip = base + d * 0.08 + side * sg * 0.015
        _strut(b, base, tip, 0.014, jaw, region)
        _strut(b, tip, tip + d * 0.03 - side * sg * 0.022, 0.012, jaw, region)
