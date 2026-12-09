"""泊星者群众四原型：技工甲、技工乙、观察使、重载外骨骼工。

核心职责：为泊星者定义一个一眼可辨的“族群”：同一套物种解剖（8 头身、后倾长颅、极小鼻梁、哑光蓝灰细颗粒皮肤、
          冷青虹膜环、四节长指）与同一族群语汇（石墨/陶白/板岩三色、等距如标尺的接缝、外骨骼构件、只在配件
          端盖与节点上的冷青光），再以职业拉开剪影——技工甲贴身接缝服 + 轻型外骨骼与背板、技工乙陶白接缝夹克 +
          工具背架与护臂、观察使及踝陶白长袍（等距竖缝）+ 硬质领环与颅环、重载工粗壮的腿/背/臂外骨骼 +
          越肩工具臂。
交互契约：导出 `ROSTER_ALIEN: list[Character]`（species="alien"），由 chr_roster_c 汇入 ROSTER_C；
          装配返回 sockets / hem_z；观察使用 style work_mode="stand"（长袍不跪地）。
约束与禁忌：不做灰外星人；皮肤不发光，冷青只在 gear 槽配件与眼部；动作精确克制（style 中 scan/低摆臂/无弹跳）。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_body import BodySpec
from chr_clothing import band, collar, front_panel, hairline, surface_at
from chr_crowd_kit import BAND, COLLAR, earpiece, exo_frame, gauntlet, headband, low_hair, low_hands, tool_rig
from chr_kit import c, crowd, sockets
from chr_mesh import shade
from chr_props import chest_device, cylinder
from chr_props_alien import circlet, collar_device, data_slate, heavy_exo, shoulder_yoke, tool_arm, wrist_display
from chr_species_alien import GLOW, alien_head, grain, seamed_arms, seamed_legs, seamed_shell

HALF_PI = math.pi / 2
GRAPHITE, SEAM_LT = c("3A4048"), c("6E7A86")
SLATE = c("4E5864")
CERAMIC = c("C2C2BA")
SOLE = c("1E2226")
METAL, JOINT = c("6E7884"), c("2E343C")
ALIEN = dict(walk_period=1.06, walk_stance=0.6, stride=1.02, arm_swing=0.1, head_amp=0.3, bounce=0.0, sway=0.5,
             idle_amp=0.45, scan=0.35, gesture_lift=0.75, chest_pitch=-0.015)


def _hands(b, body, skin, curl, glove=None):
    return low_hands(b, body, skin, curl=curl, glove=glove, glove_thick=0.003, scale=1.02)


def _tech_a(b, body):
    skin = c("7A8898")
    head = alien_head(b, body, skin, c("3A4A5A"))
    earpiece(b, head, "R", JOINT, GLOW)
    z_top = body.z_neck + 0.036
    suit = grain(GRAPHITE, 0.03)
    sec = seamed_shell(b, body, z_top, body.z_hipj - 0.05, 0.02, suit, SEAM_LT, pitch=0.1, panels=8)
    collar(b, body, "stand", shade(GRAPHITE, 0.85), gap=0.18, height=0.045, cols=COLLAR)
    seamed_arms(b, body, 0.022, suit, SEAM_LT, cuff=shade(GRAPHITE, 0.7))
    seamed_legs(b, body, 0.016, suit, SEAM_LT, JOINT, SOLE, boot_h=0.18, boot_r=0.05)
    exo_frame(b, body, 0.05, 0.016, METAL, JOINT, GLOW)
    shoulder_yoke(b, body, grain(CERAMIC, 0.03), JOINT, outer=0.03)
    zb = body.z_waist - 0.03
    for th in (-HALF_PI + 0.8, -HALF_PI + 1.05, -HALF_PI + 1.3):
        p, _ = surface_at(body, sec, zb - 0.03, th, 0.022)
        cylinder(b, p - Vector((0, 0, 0.08)), p + Vector((0, 0, 0.04)), 0.013, "gear", c("8A96A2"),
                 ("bone", "hips"), segments=6)
    p, n = surface_at(body, sec, body.z_chest + 0.02, -HALF_PI - 0.5, 0.01)
    chest_device(b, p, n, JOINT, GLOW)
    wrist_display(b, body, "L", JOINT, off=0.026)
    hp = _hands(b, body, skin, [0.3, 0.35])
    return {"sockets": sockets(body, hp, 0.2)}


def _tech_b(b, body):
    skin = c("8694A2")
    head = alien_head(b, body, skin, c("4A3E5A"), elong=0.24)
    low_hair(b, head, c("2A3038"), hairline(0.78, 0.3, -0.45), base=0.006, volume=0.004, back=0.004)
    headband(b, head, JOINT, GLOW)
    z_top = body.z_neck + 0.036
    under = grain(SLATE, 0.03)
    seamed_shell(b, body, z_top, body.z_chest - 0.08, 0.012, under, shade(SLATE, 0.7), pitch=0.1, panels=8)
    jacket = grain(CERAMIC, 0.03)
    sec = seamed_shell(b, body, z_top - 0.006, body.z_hipj - 0.08, 0.032, jacket, shade(CERAMIC, 0.62), pitch=0.13,
                       panels=6, sub=2, flare=0.08, rsub=2)
    collar(b, body, "stand", shade(CERAMIC, 0.8), gap=0.14, height=0.06, cols=COLLAR)
    seamed_arms(b, body, 0.03, jacket, shade(CERAMIC, 0.62), cuff=SLATE)
    band(b, body, sec, body.z_waist - 0.02, 0.04, 0.012, JOINT, cols=BAND)
    gauntlet(b, body, "R", 0.03, JOINT, GLOW)
    wrist_display(b, body, "L", JOINT, off=0.034)
    tool_rig(b, body, 0.05, SLATE, JOINT, METAL, GLOW, straps=True)
    seamed_legs(b, body, 0.014, under, shade(SLATE, 0.7), JOINT, SOLE, boot_h=0.16, boot_r=0.048)
    hp = _hands(b, body, skin, [0.28, 0.32], glove=[None, c("3A4048")])
    return {"sockets": sockets(body, hp, 0.24)}


def _envoy_c(b, body):
    skin = c("8290A0")
    head = alien_head(b, body, skin, c("3A4658"), elong=0.28, ridges=True)
    circlet(b, head, c("A8B0B8"))
    z_top = body.z_neck + 0.036
    robe_c = c("CCCAC0")
    robe = grain(robe_c, 0.025)
    hem = body.joints["knee.L"].z - 0.2
    follow = ("body", 1.1)
    sec = seamed_shell(b, body, z_top, hem, 0.03, robe, shade(robe_c, 0.66), pitch=0.26, panels=12, sub=2,
                       seam_w=0.007, drape=0.8, flare=0.22, rsub=3, hem=shade(robe_c, 0.8), region=follow)
    front_panel(b, body, sec, body.z_neck - 0.02, hem + 0.004, 0.075, grain(SLATE, 0.03), extra=0.005, rows=12,
                cols=2, region=follow)
    collar(b, body, "stand", shade(robe_c, 0.9), gap=0.0, height=0.075, cols=COLLAR)
    collar_device(b, body, METAL, height=0.04, r_extra=0.03)
    seamed_arms(b, body, 0.036, robe, shade(robe_c, 0.66), cuff=SLATE, pitch=0.12, taper=1.1)
    band(b, body, sec, body.z_waist, 0.035, 0.008, SLATE, cols=BAND)
    p, n = surface_at(body, sec, body.z_waist - 0.06, -HALF_PI - 0.45, 0.012)
    cylinder(b, p, p + n * 0.012, 0.016, "gear", JOINT, ("bone", "hips"), segments=10)
    cylinder(b, p + n * 0.012, p + n * 0.016, 0.008, "gear", GLOW, ("bone", "hips"), segments=8)
    seamed_legs(b, body, 0.012, SLATE, shade(SLATE, 0.7), JOINT, SOLE, boot_h=0.12, boot_r=0.05)
    hp = _hands(b, body, skin, [0.45, 0.3])
    data_slate(b, body, "L", JOINT)
    return {"sockets": sockets(body, hp, 0.16), "hem_z": hem}


def _exo_d(b, body):
    skin = c("74828E")
    head = alien_head(b, body, skin, c("34424E"), elong=0.24)
    earpiece(b, head, "L", JOINT, GLOW)
    z_top = body.z_neck + 0.036
    suit = grain(SLATE, 0.03)
    seam = c("9AA6B0")
    sec = seamed_shell(b, body, z_top, body.z_hipj - 0.05, 0.026, suit, seam, pitch=0.1, panels=8)
    collar(b, body, "stand", JOINT, gap=0.16, height=0.05, cols=COLLAR)
    seamed_arms(b, body, 0.028, suit, seam, cuff=JOINT, taper=1.05)
    seamed_legs(b, body, 0.022, suit, seam, JOINT, SOLE, boot_h=0.22, boot_r=0.06)
    frame = c("B6B8B0")
    heavy_exo(b, body, 0.06, 0.022, frame, JOINT, GLOW, arm_off=0.03)
    tool_arm(b, body, frame, JOINT, c("8A929A"))
    shoulder_yoke(b, body, frame, JOINT, outer=0.045, layers=1)
    band(b, body, sec, body.z_waist - 0.03, 0.05, 0.014, JOINT, cols=BAND)
    hp = _hands(b, body, skin, [0.45, 0.45], glove=c("2E343C"))
    return {"sockets": sockets(body, hp, 0.28)}


ROSTER_ALIEN = [
    crowd("crowd-alien-tech-a", "泊星者技工·甲", "泊星者", "technician",
          BodySpec(height=1.9, heads=8.0, girth=0.9, depth=0.88, limb=0.86, shoulder=1.04, finger_len=1.26,
                   finger_joints=4, nose=0.35, bulk=0.03), _tech_a, "alien", **ALIEN),
    crowd("crowd-alien-tech-b", "泊星者技工·乙", "泊星者", "technician",
          BodySpec(height=1.82, heads=8.0, sex="f", girth=0.86, depth=0.86, limb=0.84, finger_len=1.26,
                   finger_joints=4, nose=0.35, bulk=0.034), _tech_b, "alien", **ALIEN),
    crowd("crowd-alien-envoy-c", "泊星者观察使", "泊星者", "observer",
          BodySpec(height=1.95, heads=8.0, girth=0.86, depth=0.86, limb=0.84, shoulder=0.98, finger_len=1.28,
                   finger_joints=4, nose=0.35, bulk=0.036,
                   arm_pose={"L": dict(abduct=9.0, forward=24.0, elbow=62.0, yaw=26.0, wrist=4.0)}),
          _envoy_c, "alien", **{**ALIEN, "gesture_arm": "R", "prop_arm": "L", "walk_period": 1.14, "stride": 0.96,
                                "arm_swing": 0.06, "work_mode": "stand", "scan": 0.45, "idle_amp": 0.35}),
    crowd("crowd-alien-exo-d", "泊星者重载工", "泊星者", "heavy worker",
          BodySpec(height=1.94, heads=8.0, girth=1.04, depth=1.0, limb=0.96, shoulder=1.12, finger_len=1.2,
                   finger_joints=4, nose=0.35, bulk=0.05,
                   arm_pose={"L": dict(abduct=16.0), "R": dict(abduct=16.0)}),
          _exo_d, "alien", **{**ALIEN, "walk_period": 1.2, "stride": 0.94, "walk_stance": 0.62, "arm_swing": 0.08,
                              "sway": 0.8, "bounce": 0.006, "scan": 0.25}),
]
