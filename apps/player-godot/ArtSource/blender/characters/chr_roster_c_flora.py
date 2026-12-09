"""根庭群众四原型：园护甲、园护乙、老园护、幼芽。

核心职责：为根庭定义一个一眼可辨的“族群”：同一套物种解剖（8.5 头身的细长体、绿褐斑驳的裸肩裸臂、
          无眼白、四片大叶冠、肘膝外侧树皮板、肩颈背光面的苔、锁骨/前臂孢子囊）与同一族群语汇（编织纤维
          裹袍与长巾、苔绿/麦秆/赭色的植物染、种荚挎囊、根杖、幼苗陶钵），再以年龄与职业拉开剪影——
          园护甲着及胫裹袍披斜巾挎种荚囊、园护乙短裹裙交叉胸带背幼苗篓、老园护佝偻拄根杖（树皮灰化、苔厚、
          叶冠半枯卷）、幼芽矮小叶冠鲜亮、双手捧幼苗陶钵。
交互契约：导出 `ROSTER_FLORA: list[Character]`（species="flora"），由 chr_roster_c 汇入 ROSTER_C；
          装配返回 sockets / bones（叶骨）/ hem_z / props（根杖 staff、陶钵 carry）。
约束与禁忌：不做树人、不做藤蔓乱缠；苔只在肩头与后颈；动作比人类慢、带摇曳（style 中 sway/leaf_amp）。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

from chr_body import BodySpec
from chr_clothing import band, coat, shell
from chr_crowd_kit import BAND, COAT, back_basket, low_hands, shears
from chr_kit import c, crowd, sockets, worn
from chr_props_flora import cross_straps, root_staff, seed_satchel, seedling_pot, stole
from chr_species_flora import (BIO_GLOW, bare_arms, bare_legs, bark, collar_sacs, fiber, flora_head, moss, mottle,
                               neck_skin, wraps)

HALF_PI = math.pi / 2
MOSS, MOSS_D = c("6A8A34"), c("445E28")
BARK, BARK_R = c("5E4A36"), c("3A2E22")
LEAF, RIB = c("4E8A36"), c("8AB45A")
SOLE = c("2E2A22")
CORD = c("5A4A34")
FLORA = dict(walk_period=1.22, walk_stance=0.62, stride=0.96, sway=1.8, head_amp=1.5, bounce=0.006, leaf_amp=1.5,
             idle_amp=1.3, idle_period=4.0, talk_period=2.8, arm_swing=0.18)


def _hands(b, body, skin, mt, curl):
    return low_hands(b, body, skin, curl=curl, back_tint=lambda p: mt(0, 0, p))


def _wrap_overlap(body, closed, split, split_from):
    def ov(z):
        if z < split_from:
            t = min(1.0, (split_from - z) / 0.25)
            return closed - (closed + split) * (t * t * (3 - 2 * t))
        return closed
    return ov


def _keeper_a(b, body):
    rnd = random.Random(11)
    skin, dark, light = c("868058"), c("5C6A3C"), c("A8A07A")
    mt = mottle(skin, dark, light, 1.0, 0.75)
    _, bones = flora_head(b, body, skin, dark, light, c("7A8A1E"), c("3E4630"), c("5E6A42"), LEAF, RIB,
                          leaf_len=0.31, leaf_w=0.13, seed=3)
    neck_skin(b, body, mt)
    moss(b, body, rnd, 7, 6, MOSS, MOSS_D)
    collar_sacs(b, body)
    bt = bark(BARK, BARK_R)
    bare_arms(b, body, mt, bt, BARK_R, rnd)
    knee = body.joints["knee.L"].z
    robe_c = c("B8A472")
    robe = fiber(worn(robe_c, 0.14))
    hem = knee - 0.1
    sec = coat(b, body, body.z_armpit - 0.035, hem, 0.022, robe, drape=0.65, flare=0.16,
               overlap=_wrap_overlap(body, 0.06, 0.07, knee + 0.16), lining=c("5A5038"), **COAT)
    stole(b, body, sec, 1, body.z_hipj - 0.02, fiber(c("9E7440"), 0.84), width=0.1)
    band(b, body, sec, body.z_waist - 0.02, 0.05, 0.014, fiber(c("6A5236")), slot="cloth", cols=BAND)
    seed_satchel(b, body, "R", sec, fiber(c("9A7E52")), CORD, [c("7A5A34"), BIO_GLOW, c("8A6A40")])
    w = sec(body.z_waist - 0.08)[0]
    shears(b, Vector((w + 0.02, 0.01, body.z_waist - 0.08)), c("8A8E88"), c("5A4632"))
    bare_legs(b, body, mt, bt, BARK_R, wraps(c("A89A72"), c("8A7C58")), fiber(c("8A7A56")), SOLE, rnd)
    hp = _hands(b, body, skin, mt, [0.3, 0.3])
    return {"sockets": sockets(body, hp), "bones": bones, "hem_z": hem}


def _keeper_b(b, body):
    rnd = random.Random(23)
    skin, dark, light = c("76704C"), c("4E5A34"), c("989068")
    mt = mottle(skin, dark, light, 1.0, 0.75)
    _, bones = flora_head(b, body, skin, dark, light, c("8A8A1A"), c("343C28"), c("4E5A36"), c("5A8E3A"),
                          c("94BC62"), leaf_len=0.33, leaf_w=0.135, seed=7)
    neck_skin(b, body, mt)
    moss(b, body, rnd, 8, 6, MOSS, MOSS_D)
    collar_sacs(b, body)
    bt = bark(BARK, BARK_R)
    bare_arms(b, body, mt, bt, BARK_R, rnd)
    knee = body.joints["knee.L"].z
    kilt_c = c("A89870")
    sec = shell(b, body, body.z_waist + 0.03, knee + 0.07, 0.022, fiber(worn(kilt_c)), drape=0.6, flare=0.22,
                cols=18, rows=8)
    tsec = lambda z: body.garment(z, 0.012, 0.5)
    cross_straps(b, body, tsec, fiber(c("8E6036"), 0.86), width=0.042, z_lo=body.z_waist + 0.02)
    band(b, body, sec, body.z_waist + 0.01, 0.06, 0.016, fiber(c("7A5A3A")), slot="cloth", cols=BAND)
    seed_satchel(b, body, "L", sec, fiber(c("8A7048")), CORD, [c("6A5030"), c("8A6A40")], z=body.z_hipj - 0.02)
    back_basket(b, body, 0.03, c("9A8456"), c("6E5A3A"), c("3A3024"), c("5E8A4A"), c("4A3A28"))
    bare_legs(b, body, mt, bt, BARK_R, wraps(c("8A7C5A"), c("6A5E44")), fiber(c("7A6A4A")), SOLE, rnd,
              wrap_top=0.3)
    hp = _hands(b, body, skin, mt, [0.35, 0.35])
    return {"sockets": sockets(body, hp, 0.26), "bones": bones}


def _elder_c(b, body):
    rnd = random.Random(31)
    skin, dark, light = c("7E7866"), c("5A5E48"), c("A09C8A")
    mt = mottle(skin, dark, light, 1.0, 0.75)
    _, bones = flora_head(b, body, skin, dark, light, c("8A7A2A"), c("4A4A3E"), c("6E6A5A"), c("5A7A3A"),
                          c("8A9A5A"), leaf_len=0.29, leaf_w=0.12, dry=c("8A7444"), curl=0.9, seed=13)
    neck_skin(b, body, mt)
    moss(b, body, rnd, 13, 11, c("7A9A3C"), MOSS, size=1.45)
    collar_sacs(b, body, 0.008)
    bt = bark(c("7A7468"), c("4E4A42"))
    bare_arms(b, body, mt, bt, c("4E4A42"), rnd, sac_count=3, plates=6, plate_size=1.25)
    robe_c = c("7E7456")
    hem = body.joints["knee.L"].z - 0.12
    sec = coat(b, body, body.z_armpit - 0.03, hem, 0.03, fiber(worn(robe_c, 0.18), 0.86), drape=0.8, flare=0.16,
               overlap=_wrap_overlap(body, 0.07, 0.02, body.joints["knee.L"].z + 0.05), lining=c("3A3828"), **COAT)
    stole(b, body, sec, -1, body.z_hipj, fiber(c("9A6A3A"), 0.84), width=0.12)
    band(b, body, sec, body.z_waist - 0.03, 0.06, 0.016, fiber(c("4A3E2E")), slot="cloth", cols=BAND)
    seed_satchel(b, body, "L", sec, fiber(c("7A6448")), CORD, [c("6A5434"), BIO_GLOW])
    bare_legs(b, body, mt, bt, c("4E4A42"), wraps(c("7A7058"), c("5E5644")), fiber(c("6A5E48")), SOLE, rnd,
              plates=5, plate_size=1.2)
    hp = _hands(b, body, skin, mt, [0.4, 0.85])
    lo = root_staff(b, body, "R", c("5A4632"), c("6E5A44"), lean=(0.0, -0.16, 1.0), top_extra=0.0)
    return {"sockets": sockets(body, hp), "bones": bones, "hem_z": hem,
            "props": {"R": {"kind": "staff", "anchor": lo}}}


def _youth_d(b, body):
    rnd = random.Random(41)
    skin, dark, light = c("8C9060"), c("6A7A44"), c("B0B084")
    mt = mottle(skin, dark, light, 1.3, 0.7)
    _, bones = flora_head(b, body, skin, dark, light, c("8A9A22"), c("4A5A32"), c("6E7E48"), c("6EAA3E"),
                          c("B4D47A"), leaf_len=0.2, leaf_w=0.095, seed=17)
    neck_skin(b, body, mt)
    moss(b, body, rnd, 3, 3, MOSS, MOSS_D, size=0.75)
    collar_sacs(b, body, 0.007)
    bt = bark(c("6A5A40"), c("4A3E2C"))
    bare_arms(b, body, mt, bt, c("4A3E2C"), rnd, sac_count=3, plates=3, plate_size=0.75)
    tunic_c = c("BCB28E")
    sec = coat(b, body, body.z_armpit - 0.03, body.z_crotch - 0.04, 0.018, fiber(worn(tunic_c)), drape=0.5, flare=0.2,
               overlap=_wrap_overlap(body, 0.05, 0.0, body.z_crotch), lining=c("6A6448"), **COAT)
    band(b, body, sec, body.z_waist - 0.01, 0.045, 0.012, fiber(c("6A7A4A")), slot="cloth", cols=BAND)
    bare_legs(b, body, mt, bt, c("4A3E2C"), wraps(c("A0966E"), c("847A58")), fiber(c("8A7E5A")), SOLE, rnd,
              wrap_top=0.35, plates=3, plate_size=0.75)
    hp = _hands(b, body, skin, mt, [0.55, 0.55])
    anchor = seedling_pot(b, body, "L", c("9A6A48"), c("3A2C20"), c("5A7A34"), c("7ABA48"))
    return {"sockets": sockets(body, hp, 0.13), "bones": bones, "props": {"L": {"kind": "carry", "anchor": anchor}}}


POT = dict(abduct=8.0, forward=6.0, elbow=78.0, yaw=42.0, wrist=4.0, auto_clear=False)

ROSTER_FLORA = [
    crowd("crowd-flora-keeper-a", "根庭园护·甲", "根庭", "garden keeper",
          BodySpec(height=1.92, heads=8.5, sex="f", girth=0.84, depth=0.86, limb=0.84, shoulder=0.96, neck_len=1.0,
                   joint_thick=1.2, finger_len=1.08, bulk=0.026),
          _keeper_a, "flora", **FLORA),
    crowd("crowd-flora-keeper-b", "根庭园护·乙", "根庭", "garden keeper",
          BodySpec(height=1.96, heads=8.5, girth=0.9, depth=0.9, limb=0.88, shoulder=1.0, neck_len=1.0,
                   joint_thick=1.2, finger_len=1.08, bulk=0.026),
          _keeper_b, "flora", **{**FLORA, "chest_pitch": 0.03, "arm_swing": 0.2}),
    crowd("crowd-flora-elder-c", "根庭老园护", "根庭", "elder keeper",
          BodySpec(height=1.9, heads=8.5, girth=0.86, depth=0.9, limb=0.82, shoulder=0.98, neck_len=0.98,
                   joint_thick=1.26, finger_len=1.08, bulk=0.03,
                   arm_pose={"R": dict(abduct=10.0, forward=30.0, elbow=50.0, yaw=8.0, wrist=4.0)}),
          _elder_c, "flora", **{**FLORA, "gesture_arm": "L", "prop_arm": "R", "arm_swing": 0.1, "walk_period": 1.5,
                                "walk_stance": 0.66, "stride": 0.78, "sway": 1.4, "bounce": 0.0, "idle_amp": 0.9,
                                "chest_pitch": 0.17, "spine_pitch": 0.06, "head_pitch": -0.12, "gesture_lift": 0.7,
                                "leaf_amp": 1.0, "work_bend": 0.8}),
    crowd("crowd-flora-youth-d", "根庭幼芽", "根庭", "sprout",
          BodySpec(height=1.42, heads=7.0, girth=0.8, depth=0.84, limb=0.84, shoulder=0.94, neck_len=1.05,
                   joint_thick=1.15, bulk=0.022, arm_pose={"L": POT, "R": POT}),
          _youth_d, "flora", **{**FLORA, "prop_arm": "LR", "gesture_arm": "R", "walk_period": 1.0, "stride": 0.98,
                                "sway": 1.6, "bounce": 0.012, "idle_amp": 1.4, "leaf_amp": 1.8}),
]
