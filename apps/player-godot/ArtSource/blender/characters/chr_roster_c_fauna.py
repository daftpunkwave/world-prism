"""巡裔群众四原型：牧者、向导、长老、少年。

核心职责：为巡裔定义一个可辨认的“族群”：同一套物种解剖（长耳、角芽、短毛脊线、趾行腿、爪形裹足）与
          同一族群语汇（黄褐兽皮、浅色毛边、骨扣绳环、锈红路标布条与结绳），再以年龄与职业拉开剪影——
          牧者披单肩毛斗篷持路标杖、向导背迁徙背架、长老佝偻披重毛披风拄雕杖、少年轻装斜挎小囊。
交互契约：导出 `ROSTER_FAUNA: list[Character]`，由 chr_roster_c 汇入 ROSTER_C；装配返回 sockets / bones（耳骨）/
          hem_z / props（持杖手与杖底，供 work/sit 让杖竖直落地）。
约束与禁忌：不做兽头、不加尾巴；色彩低饱和的暖褐系，锈红只做小面积路标；BodySpec 必须给 heel_raise/hock_back。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_body import BodySpec
from chr_clothing import band, coat, collar, shell, surface_at
from chr_crowd_kit import (BAND, COAT, COLLAR, SHELL, bracers, knit, low_arms, low_hands, route_bag, sash)
from chr_kit import c, coat_overlap, crowd, sockets, worn
from chr_mesh import shade
from chr_species_fauna import (bands, digi_legs, fauna_head, fur, fur_at, mantle, pack_frame, route_cords,
                               route_staff, short_sleeves, sling_bag, toggle_loops)

HALF_PI = math.pi / 2
RUST = c("A0503A")
BONE = c("DCD0B4")
CREAM = c("C8BCA0")
SLATE = c("5E7A8A")
LEATHER = c("3E3024")
SOLE = c("2A221C")
CLAW = c("2A221C")
FAUNA = dict(species="fauna", walk_period=1.0, walk_stance=0.58, stride=1.04, bounce=0.012, ear_flick=0.55,
             spine_pitch=-0.035, head_pitch=0.04)


def _cords(b, body, sec, z, th0, cols, length=0.2):
    anchors = []
    for i in range(len(cols)):
        p, n = surface_at(body, sec, z, th0 + 0.09 * i, 0.012)
        anchors.append(p)
    route_cords(b, anchors, cols, length=length)


def _herder_a(b, body):
    coat_c, dark, pale = c("9A7650"), c("3A2A1E"), c("D6C6A4")
    _, bones = fauna_head(b, body, coat_c, dark, pale, c("5A4030"), c("A07A2A"), c("B4A27E"), ear=(0.26, 0.08))
    z_top = body.z_neck + 0.036
    tunic_c = c("6A5440")
    tunic = fur(worn(tunic_c), 0.9)
    shell(b, body, z_top, body.z_hipj - 0.14, 0.022, tunic, drape=0.6, **SHELL)
    collar(b, body, "stand", shade(tunic_c, 0.85), gap=0.3, height=0.035, cols=COLLAR)
    low_arms(b, body, worn(c("5E4A36")), 0.026, cuff=(pale, 0.008))
    hide = fur(worn(c("7A6450")), 0.88)
    mantle(b, body, body.z_neck + 0.05, 0.34, 0.68, 0.05, hide, fur(c("C8B898")), shag=0.07, asym=0.28,
           front_gap=0.3, ruff=0.03, ruff_tint=fur(c("CDBD9C")))
    bracers(b, body, 0.026, c("5A4632"), CREAM)
    sec = lambda z: body.garment(z, 0.03, 0.6)
    toggle_loops(b, body, lambda z: body.garment(z, 0.075, 0.6),
                 [(body.z_chest + 0.12, -HALF_PI + 0.42), (body.z_chest + 0.04, -HALF_PI + 0.5)], BONE, LEATHER)
    band(b, body, sec, body.z_hipj + 0.02, 0.045, 0.01, c("4A3626"), cols=BAND)
    route_bag(b, body, sec, body.z_hipj - 0.03, -HALF_PI + 1.05, c("6E5440"), [CREAM, RUST, c("A08850")])
    route_bag(b, body, sec, body.z_hipj - 0.03, HALF_PI + 0.9, c("5E4836"), [CREAM, c("6E8A70")])
    _cords(b, body, sec, body.z_hipj + 0.0, -HALF_PI - 0.75, [RUST, CREAM, RUST, dark])
    digi_legs(b, body, c("5A5040"), bands(c("8A7A62"), c("6E604C")), coat_c, c("6A5A48"), SOLE, CLAW)
    claw = lambda idx, u: CLAW if u > 0.85 else None
    hp = low_hands(b, body, coat_c, curl=[0.35, 0.8], finger_tint=claw, back_tint=fur_at(coat_c))
    lo = route_staff(b, body, "R", c("6E5438"), [RUST, CREAM, SLATE])
    return {"sockets": sockets(body, hp), "bones": bones, "props": {"R": {"kind": "staff", "anchor": lo}}}


def _guide_b(b, body):
    coat_c, dark, pale = c("A89070"), c("4A382A"), c("E2D6BE")
    _, bones = fauna_head(b, body, coat_c, dark, pale, c("6A5644"), c("7A863A"), c("C2B28E"), ear=(0.25, 0.076),
                          ear_lift=0.42)
    z_top = body.z_neck + 0.036
    collar(b, body, "turtle", knit(c("B8AC98"), 0.9), gap=0, height=0.05, cols=COLLAR)
    jk = c("6A4A36")
    jacket = lambda u, v, ctr: shade(jk, 0.7) if abs(math.sin(v * 25)) > 0.985 else worn(jk)(u, v, ctr)
    sec = coat(b, body, z_top, body.z_hipj - 0.08, 0.032, jacket, drape=0.7, flare=0.06,
               overlap=coat_overlap(body, v_open=0.0, closed=0.05), lining=c("4A3A2E"), **COAT)
    low_arms(b, body, jacket, 0.03, cuff=(fur(c("C8B898")), 0.008))
    toggle_loops(b, body, sec, [(body.z_chest + dz, -HALF_PI - 0.36) for dz in (0.1, 0.0, -0.1)], BONE, LEATHER)
    rope = lambda u, v, ctr: RUST if (u * 9) % 1.0 < 0.16 else (c("8A7448") if math.sin(u * 160) > 0.3
                                                                 else c("B09A6A"))
    sash(b, body, sec, -1, body.z_hipj + 0.04, rope, r=0.017, extra=0.02, flat=0.9)
    band(b, body, sec, body.z_hipj - 0.02, 0.04, 0.01, LEATHER, cols=BAND)
    route_bag(b, body, sec, body.z_hipj - 0.06, -HALF_PI + 0.95, c("7A5E44"), [CREAM, RUST])
    _cords(b, body, sec, body.z_hipj - 0.04, -HALF_PI - 0.9, [RUST, CREAM, SLATE], 0.18)
    pack_frame(b, body, 0.04, c("8A6E4C"), LEATHER, [c("9A8466"), c("6E5A44")], LEATHER, height=0.52)
    digi_legs(b, body, c("5A5246"), bands(c("9A8C74"), c("7A6E5A")), coat_c, c("7A6A54"), SOLE, CLAW)
    claw = lambda idx, u: CLAW if u > 0.85 else None
    hp = low_hands(b, body, coat_c, curl=[0.3, 0.3], finger_tint=claw, back_tint=fur_at(coat_c))
    return {"sockets": sockets(body, hp, 0.2), "bones": bones}


def _elder_c(b, body):
    coat_c, dark, pale = c("8A7C6C"), c("4A4038"), c("CCC6BA")
    _, bones = fauna_head(b, body, coat_c, dark, pale, c("8A8074"), c("8A7A40"), c("9A8C74"), ear=(0.24, 0.074),
                          ear_lift=0.22, ear_droop=0.15, muzzle=c("D4D0C6"), tip=c("6A6258"))
    z_top = body.z_neck + 0.036
    knee = body.joints["knee.L"].z
    robe_c = c("5A4A3C")
    robe = fur(worn(robe_c, 0.16), 0.9)
    sec = coat(b, body, z_top, knee - 0.1, 0.04, robe, drape=0.85, flare=0.2,
               overlap=coat_overlap(body, v_open=0.03, closed=0.06, split=0.06), lining=c("3A3028"), **COAT)
    low_arms(b, body, robe, 0.04, cuff=(fur(c("B0A48C")), 0.01))
    hide = fur(worn(c("5E5044")), 0.86)
    mantle(b, body, body.z_neck + 0.055, 0.44, 0.8, 0.07, hide, fur(c("B0A48C"), 0.8), shag=0.1, asym=0.0,
           front_gap=0.22, rows=10, ruff=0.048, ruff_tint=fur(c("BEB298"), 0.82), seed=11)
    toggle_loops(b, body, lambda z: body.garment(z, 0.1, 0.6),
                 [(body.z_chest + 0.1, -HALF_PI + 0.3), (body.z_chest + 0.1, -HALF_PI - 0.3)], BONE, LEATHER)
    band(b, body, sec, body.z_waist - 0.03, 0.05, 0.012, c("4A3A2C"), cols=BAND)
    _cords(b, body, sec, body.z_waist - 0.05, -HALF_PI + 0.55, [RUST, CREAM, RUST, CREAM, dark], 0.26)
    digi_legs(b, body, c("4E463C"), bands(c("7A6E5E"), c("5E5448")), coat_c, c("5E5448"), SOLE, CLAW)
    claw = lambda idx, u: CLAW if u > 0.85 else None
    hp = low_hands(b, body, coat_c, curl=[0.4, 0.85], finger_tint=claw, back_tint=fur_at(coat_c))
    lo = route_staff(b, body, "R", c("5A4430"), [RUST, CREAM], r=0.019, carved=c("8A7458"), knob=c("B8AA8A"),
                     top_extra=0.0, lean=(0.0, -0.16, 1.0))
    return {"sockets": sockets(body, hp), "bones": bones, "hem_z": knee - 0.1,
            "props": {"R": {"kind": "staff", "anchor": lo}}}


def _youth_d(b, body):
    coat_c, dark, pale = c("B08250"), c("4A3220"), c("E8D8B8")
    _, bones = fauna_head(b, body, coat_c, dark, pale, c("6A4A2E"), c("A08030"), c("C8B690"), ear=(0.22, 0.072),
                          ear_lift=0.46, ear_droop=0.07)
    z_top = body.z_neck + 0.036
    tunic_c = c("9A8A6C")
    shell(b, body, z_top, body.z_hipj - 0.1, 0.016, worn(tunic_c), drape=0.5, **SHELL)
    collar(b, body, "stand", shade(tunic_c, 0.85), gap=0.35, height=0.03, cols=COLLAR)
    short_sleeves(b, body, worn(tunic_c), shade(tunic_c, 0.8), coat_c)
    vest_c = c("7A5A3E")
    sec = coat(b, body, z_top - 0.004, body.z_waist - 0.04, 0.03, fur(worn(vest_c), 0.88), drape=0.7, flare=0.04,
               overlap=coat_overlap(body, v_open=0.08, closed=-0.04), lining=c("4A3A2A"), **COAT)
    band(b, body, lambda z: body.garment(z, 0.02, 0.6), body.z_hipj + 0.02, 0.04, 0.01, LEATHER, cols=BAND)
    sling_bag(b, body, "L", c("6E5440"), c("4A3626"), CREAM)
    _cords(b, body, lambda z: body.garment(z, 0.02, 0.6), body.z_hipj, -HALF_PI - 0.6, [RUST, CREAM], 0.14)
    digi_legs(b, body, c("6A5E4A"), bands(c("A0927A"), c("7E705A"), 34.0), coat_c, c("7A6A54"), SOLE, CLAW,
              off=0.012)
    claw = lambda idx, u: CLAW if u > 0.85 else None
    hp = low_hands(b, body, coat_c, curl=[0.3, 0.35], finger_tint=claw, back_tint=fur_at(coat_c))
    return {"sockets": sockets(body, hp, 0.13), "bones": bones}


ROSTER_FAUNA = [
    crowd("crowd-fauna-herder-a", "巡裔牧者", "巡裔", "herder",
          BodySpec(height=1.88, heads=8.0, girth=1.0, depth=1.0, shoulder=1.08, neck_len=1.15, heel_raise=0.12,
                   hock_back=0.05, knee_fwd=0.03, bulk=0.05,
                   arm_pose={"R": dict(abduct=12.0, forward=20.0, elbow=58.0, yaw=10.0, wrist=4.0)}),
          _herder_a, **{**FAUNA, "gesture_arm": "L", "prop_arm": "R", "arm_swing": 0.2}),
    crowd("crowd-fauna-guide-b", "巡裔向导", "巡裔", "guide",
          BodySpec(height=1.78, heads=8.0, sex="f", girth=0.86, depth=0.9, limb=0.9, neck_len=1.15, heel_raise=0.12,
                   hock_back=0.046, knee_fwd=0.028, bulk=0.034),
          _guide_b, **{**FAUNA, "walk_period": 0.98, "stride": 1.06, "bounce": 0.014, "ear_flick": 0.65,
                       "spine_pitch": -0.03, "head_pitch": 0.05, "arm_swing": 0.24}),
    crowd("crowd-fauna-elder-c", "巡裔长老", "巡裔", "elder",
          BodySpec(height=1.8, heads=8.0, girth=0.92, depth=0.96, limb=0.92, shoulder=1.02, neck_len=1.15,
                   heel_raise=0.11, hock_back=0.045, knee_fwd=0.03, bulk=0.05,
                   arm_pose={"R": dict(abduct=10.0, forward=30.0, elbow=50.0, yaw=8.0, wrist=4.0)}),
          _elder_c, **{**FAUNA, "gesture_arm": "L", "prop_arm": "R", "arm_swing": 0.1, "walk_period": 1.3,
                       "walk_stance": 0.62, "stride": 0.86, "bounce": 0.004, "ear_flick": 0.3, "idle_amp": 0.8,
                       "chest_pitch": 0.16, "spine_pitch": 0.06, "head_pitch": -0.14, "gesture_lift": 0.7,
                       "work_bend": 0.8}),
    crowd("crowd-fauna-youth-d", "巡裔少年", "巡裔", "youth",
          BodySpec(height=1.45, heads=7.2, girth=0.84, depth=0.88, limb=0.9, neck_len=1.12, heel_raise=0.1,
                   hock_back=0.04, knee_fwd=0.024, bulk=0.028),
          _youth_d, **{**FAUNA, "walk_period": 0.9, "stride": 1.0, "bounce": 0.018, "ear_flick": 0.8,
                       "head_pitch": -0.02, "arm_swing": 0.3, "idle_amp": 1.2}),
]
