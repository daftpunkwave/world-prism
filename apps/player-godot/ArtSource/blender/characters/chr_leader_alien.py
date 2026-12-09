"""泊星者最高决策者“洛”（观察使 / 工务派外勤）的物种解剖与领袖装束。

核心职责：在泊星者群众同一套物种解剖（chr_species_alien：后倾长颅、极小鼻梁、哑光蓝灰细颗粒皮肤、冷青虹膜环、
          四节长指、接缝等距如标尺的服装）之上，给洛“观察使 + 工务外勤”的领袖造型——
          头：更高分辨率的长颅与颅顶等距细纹、细颅环、右眼前一枚观测目镜（自右耳后伸出的细臂托着镜圈，
          镜圈内一圈冷青）；身：石墨色标尺接缝连体服 + 陶灰色及膝开襟外勤长衣（水平接缝等距 8 cm、
          竖缝等分，前襟自胸下敞开）、双层肩甲、硬质立领与领环（三枚冷青节点）、左胸读数仪、腰间仪器舱、
          左腕显、背后斜挎星图筒（陶白端盖、冷青状态点，胸前一道斜挎带）；
          右手持测距标尺杖：黑白相间每 10 cm 一格的细长标尺，杖头一枚带冷青环的测量头与短横规。
交互契约：`assemble(b, body)` 返回 sockets / hem_z / props（R 手杖底）；由 chr_roster_b 的 ROSTER_B 引用。
约束与禁忌：不做灰外星人；皮肤不发光——冷青 GLOW 只进 gear 槽（配件与眼部）；接缝只用顶点色细线。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_clothing import band, coat, collar, surface_at
from chr_crowd_kit import grip_point, sash
from chr_kit import c, hands, sockets
from chr_mesh import box, ellipsoid, frame_matrix, shade, tube
from chr_props import chest_device, cylinder, torus
from chr_props_alien import circlet, collar_device, shoulder_yoke, wrist_display
from chr_species_alien import GLOW, alien_head, grain, seamed_arms, seamed_legs, seamed_shell

HALF_PI = math.pi / 2
GRAPHITE, SEAM_LT = c("3A4048"), c("6E7A86")
SLATE = c("4E5864")
COAT_C = c("AAA89E")
CERAMIC = c("C6C6BE")
SOLE = c("1E2226")
METAL, JOINT = c("6E7884"), c("2E343C")


def _ruler_coat(base, seam, pitch: float = 12.5):
    """外勤长衣面料：水平接缝等距（每 1/pitch m）、竖缝 10 等分，接缝为深色细线，其余为哑光细颗粒。"""
    g = grain(base, 0.03)

    def t(u, v, ctr):
        if (ctr.z * pitch) % 1.0 < 0.08 or abs(math.sin(v * 31.4)) > 0.985:
            return seam
        return g(u, v, ctr)
    return t


def _ocular(b, head) -> None:
    """观测目镜：右耳后一枚小机匣，细臂沿太阳穴绕到右眼前上方，托着一枚镜圈（石墨外圈 + 冷青内圈）。"""
    hs = head.hs
    region = ("bone", "head")
    ear = head.lookup(-0.074, -0.01, side="side", y_hint=0.02)
    out = Vector((-1, 0.05, 0)).normalized()
    case = ear + out * 0.008 * hs
    ellipsoid(b, case, (0.012 * hs, 0.02 * hs, 0.016 * hs), "gear", JOINT, region, rings=4, segments=8)
    temple = head.lookup(-0.062, 0.012, side="side", y_hint=-0.045) + out * 0.006 * hs
    eye = head.lookup(-0.031, -0.006)
    lens = eye + Vector((0.0, -0.022 * hs, 0.002 * hs))
    arm = [case + Vector((0, -0.008, 0.006)) * hs, temple, temple.lerp(lens, 0.55) + Vector((-0.012, -0.01, 0.004)) * hs,
           lens + Vector((-0.016 * hs, 0.0, 0.004 * hs))]
    tube(b, arm, 0.0028 * hs, "gear", METAL, region, segments=5, samples=8, cap0=True, cap1=True)
    n = Vector((0.08, -1.0, 0.0)).normalized()
    torus(b, lens, n, 0.0135 * hs, 0.0032 * hs, "gear", JOINT, region, segments=12, sides=4)
    torus(b, lens - n * 0.0012 * hs, n, 0.0095 * hs, 0.0016 * hs, "gear", GLOW, region, segments=12, sides=4)


def _survey_rod(b, body, side: str = "R") -> Vector:
    """测距标尺杖：细长方截面标尺贯穿握点，每 10 cm 一格陶白 / 石墨相间；杖头测量头（短圆筒 + 冷青环）
    与一根短横规，杖底尖脚。返回杖底静止位置（离地 0.16 m）。"""
    region = ("bone", f"hand.{side}")
    grip = grip_point(body, side)
    d = Vector((0.0, -0.05, 1.0)).normalized()
    lo = grip - d * ((grip.z - 0.16) / d.z)
    hi = grip + d * ((body.spec.height + 0.12 - grip.z) / d.z)
    side_v = Vector((1, 0, 0))
    n = int(round((hi - lo).length / 0.1))
    step = (hi - lo) / n
    for i in range(n):
        a = lo + step * i
        box(b, frame_matrix(a + step * 0.5, d, side_v), (step.length * 0.999, 0.026, 0.018), "gear",
            CERAMIC if i % 2 else GRAPHITE, region)
    cylinder(b, lo, lo - d * 0.06, 0.009, "gear", METAL, region, segments=6, r_end=0.002)
    head_c = hi + d * 0.03
    cylinder(b, hi, hi + d * 0.06, 0.026, "gear", JOINT, region, segments=10)
    torus(b, head_c, d, 0.027, 0.004, "gear", GLOW, region, segments=12, sides=4)
    cylinder(b, hi + d * 0.06, hi + d * 0.075, 0.016, "gear", METAL, region, segments=8)
    bar = hi - d * 0.05
    box(b, frame_matrix(bar, side_v, d), (0.2, 0.014, 0.012), "gear", METAL, region)
    for sg in (1, -1):
        cylinder(b, bar + side_v * sg * 0.1, bar + side_v * sg * 0.106, 0.008, "gear", GLOW, region, segments=8)
    return lo


def _chart_tube(b, body, outer: float) -> None:
    """星图筒：背后自右腰斜到左肩后的长筒（石墨筒身、陶白端盖与箍、端盖一点冷青），胸前一道斜挎带。"""
    k = body.spec.height / 1.75
    region = ("bone", "chest")
    w, f, bk, cy = body.garment(body.z_chest, outer, 0.6)
    yb = cy + bk + 0.028
    a = Vector((-0.16 * k, yb, body.z_waist - 0.04 * k))
    e = Vector((0.16 * k, yb + 0.01, body.z_neck + 0.2 * k))
    ax = (e - a).normalized()
    cylinder(b, a, e, 0.04, "gear", grain(GRAPHITE, 0.03), region, segments=12)
    for p, r in ((a, 0.044), (e, 0.044)):
        cylinder(b, p - ax * 0.02, p + ax * 0.02, r, "gear", CERAMIC, region, segments=12)
    for t in (0.3, 0.7):
        torus(b, a.lerp(e, t), ax, 0.042, 0.004, "gear", METAL, region, segments=12, sides=4)
    cylinder(b, e + ax * 0.02, e + ax * 0.025, 0.012, "gear", GLOW, region, segments=8)
    sash(b, body, lambda z: body.garment(z, outer, 0.6), -1, body.z_waist - 0.02, JOINT, r=0.012, extra=0.008,
         flat=0.35)


def assemble(b, body):
    skin = c("7E8C9C")
    head = alien_head(b, body, skin, c("3A4658"), elong=0.3, ridges=True, res=(40, 30))
    circlet(b, head, c("A8B0B8"))
    _ocular(b, head)
    z_top = body.z_neck + 0.036
    suit = grain(GRAPHITE, 0.03)
    seamed_shell(b, body, z_top, body.z_hipj - 0.05, 0.018, suit, SEAM_LT, pitch=0.1, panels=8)
    knee = body.joints["knee.L"].z
    hem = knee - 0.06
    coat_t = _ruler_coat(COAT_C, shade(COAT_C, 0.62))
    sec = coat(b, body, z_top - 0.004, hem, 0.034, coat_t, drape=0.62, flare=0.12,
               overlap=lambda z: 0.03 - 0.12 * max(0.0, min(1.0, (body.z_chest - 0.04 - z) / 0.3)),
               lining=SLATE, cols=30, rows=24)
    collar(b, body, "stand", shade(COAT_C, 0.85), gap=0.16, height=0.075)
    collar_device(b, body, METAL, height=0.042, r_extra=0.034)
    seamed_arms(b, body, 0.032, grain(COAT_C, 0.03), shade(COAT_C, 0.62), cuff=GRAPHITE, pitch=0.08, taper=1.0)
    shoulder_yoke(b, body, grain(CERAMIC, 0.03), JOINT, outer=0.04, layers=2)
    p, n = surface_at(body, sec, body.z_chest + 0.03, -HALF_PI + 0.48, 0.006)
    chest_device(b, p, n, JOINT, GLOW)
    bsec = lambda z: body.garment(z, 0.04, 0.62)
    band(b, body, bsec, body.z_waist - 0.03, 0.045, 0.012, JOINT, cols=26)
    for th in (-HALF_PI - 0.75, -HALF_PI - 1.0, -HALF_PI - 1.25):
        q, _ = surface_at(body, bsec, body.z_waist - 0.07, th, 0.022)
        cylinder(b, q - Vector((0, 0, 0.07)), q + Vector((0, 0, 0.035)), 0.013, "gear", c("8A96A2"),
                 ("bone", "hips"), segments=6)
        cylinder(b, q + Vector((0, 0, 0.035)), q + Vector((0, 0, 0.039)), 0.007, "gear", GLOW, ("bone", "hips"),
                 segments=6)
    wrist_display(b, body, "L", JOINT, off=0.036)
    _chart_tube(b, body, 0.05)
    seamed_legs(b, body, 0.016, suit, SEAM_LT, JOINT, SOLE, boot_h=0.2, boot_r=0.05)
    hp = hands(b, body, skin, curl=[0.3, 0.8], scale=1.02, finger_res=(6, 6))
    lo = _survey_rod(b, body, "R")
    return {"sockets": sockets(body, hp, 0.2), "hem_z": hem, "props": {"R": {"kind": "staff", "anchor": lo}}}
