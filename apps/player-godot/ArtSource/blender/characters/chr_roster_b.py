"""四方领袖与三名异种族领袖的名册与逐角色装配。

核心职责：为岑雁（砾火同盟）、林芜（地生共约）、唐箴（止戈议团）、乔述（远星协进会）定义体型、配色、服装层与
          身份道具；追风（巡裔）、青枝（根庭）、洛（泊星者）的物种解剖与领袖装束分别在 chr_leader_fauna /
          chr_leader_flora / chr_leader_alien 中装配（复用群众的 chr_species_* 物种模块），这里只登记体型与动画个性。
交互契约：导出 `ROSTER_B: list[Character]`；物种附加骨骼（耳骨 / 叶骨）通过装配返回值 "bones" 交给骨架模块；
          泊星者发光区域只出现在 gear 槽且为纯冷青，根庭只在孢子囊 / 种荚上用菌光青绿。
约束与禁忌：异种族不做“兽头人身”“树人”“灰色外星人”造型；不加尾巴；皮肤不发光。
"""

from __future__ import annotations

import math

from mathutils import Vector

import chr_leader_alien as leader_alien
import chr_leader_fauna as leader_fauna
import chr_leader_flora as leader_flora
from chr_body import BodySpec
from chr_clothing import band, cape, coat, collar, front_panel, hair_cap, hairline, scarf, shell, surface_at
from chr_headwear import braid, ponytail, wide_hat
from chr_kit import HUG, TUCK, Character, arms, c, coat_overlap, figure, hands, legs, sockets, worn
from chr_mesh import shade, tube
from chr_props import buttons, clipboard, folder, glasses, gorget, seed_pouch

HALF_PI = math.pi / 2
SOLE = c("1E1B19")
OXIDE = c("B5523B")
JADE = c("5E9A78")
OCHRE = c("CDB872")
VIOLET = c("8A7BB0")


def _top(body):
    return body.z_neck + 0.036


def _knit(base, rib=0.86):
    def t(u, v, ctr):
        col = base(u, v, ctr) if callable(base) else base
        return shade(col, rib) if math.sin(ctr.x * 260 + ctr.y * 90) > 0.55 else col
    return t


def _cenyan(b, body):
    skin = c("B88E74")
    head = figure(b, body, skin, c("3A2E24"), c("2A2420"), lip=c("9A6658"), jaw=1.05, brow_gap=1)
    hs = head.hs
    scar = [head.lookup(0.037, 0.034), head.lookup(0.034, 0.016), head.lookup(0.031, 0.0)]
    tube(b, [p + (p - head.c).normalized() * 0.0012 for p in scar], 0.0022 * hs, "skin", c("D6A898"), ("bone", "head"),
         segments=5, ellipse=(1.0, 0.5), up_hint=(1, 0, 0))
    hair_cap(b, head, c("2A2420"), hairline(0.5, 0.1, -0.5), base=0.012, volume=0.012, edge_tint=shade(skin, 0.7))
    braid(b, head, c("2A2420"), length=0.3 * body.spec.height / 1.75, tie=OXIDE)
    z_top = _top(body)
    knee = body.joints["knee.L"].z
    canvas = c("5A5448")
    quilt = lambda u, v, ctr: shade(canvas, 0.8) if ((ctr.z * 15) % 1.0 < 0.13 or abs(math.sin(v * 52)) > 0.97) \
        else worn(canvas)(u, v, ctr)
    sec = coat(b, body, z_top, knee - 0.17, 0.052, quilt, drape=0.85, flare=0.2,
               overlap=coat_overlap(body, v_open=0.0, closed=0.06, split=0.07), lining=c("3A3630"), rows=28)
    collar(b, body, "stand", shade(canvas, 0.85), gap=0.18, height=0.07)
    arms(b, body, quilt, 0.048, cuff=(shade(canvas, 0.75), 0.008))
    gorget(b, body, c("A08850"), c("6E5A34"))
    cape(b, body, body.z_neck + 0.05, 0.13, 0.3, 0.055, worn(OXIDE, 0.1), rows=10, front_gap=0.62)
    band(b, body, sec, body.z_waist - 0.02, 0.07, 0.012, shade(OXIDE, 0.85), slot="cloth")
    band(b, body, sec, body.z_waist - 0.06, 0.035, 0.016, c("3A2E26"))
    legs(b, body, c("3E3C38"), c("2E2824"), SOLE, boot_h=0.3, boot_r=0.058)
    hp = hands(b, body, skin, glove=c("3A3028"), glove_thick=0.004, curl=[0.4, 0.4])
    return {"sockets": sockets(body, hp), "hem_z": knee - 0.17}


def _linwu(b, body):
    skin = c("C29A80")
    head = figure(b, body, skin, c("3A3226"), c("3E2E24"), lip=c("A06858"))
    hair = c("4A3226")
    hair_cap(b, head, hair, hairline(0.42, 0.02, -0.55), base=0.009, volume=0.003, back=0.0, edge_tint=shade(hair, 1.25))
    ponytail(b, head, hair, length=0.24, tie=JADE)
    wide_hat(b, head, worn(c("4A3E32")), JADE)
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, _knit(c("9C9482")), drape=0.4)
    collar(b, body, "turtle", _knit(c("9C9482")), gap=0, height=0.04)
    field = worn(c("6A5E48"))
    knee = body.joints["knee.L"].z
    sec = coat(b, body, z_top, knee + 0.02, 0.036, field, drape=0.65, flare=0.15,
               overlap=coat_overlap(body, v_open=0.055, closed=0.02, split=0.04), lining=c("4A3E30"))
    collar(b, body, "fold", shade(c("6A5E48"), 0.82), gap=0.38, height=0.055, spread=0.07)
    arms(b, body, field, 0.034, cuff=(shade(c("6A5E48"), 0.82), 0.005))
    for th in (-HALF_PI - 0.6, -HALF_PI + 0.6):
        front_panel(b, body, sec, body.z_hipj + 0.04, body.z_hipj - 0.1, 0.26, shade(c("6A5E48"), 0.85), extra=0.006,
                    rows=3, cols=4, center=th, bulge=lambda u, v: 0.008 * math.sin(math.pi * u) * math.sin(math.pi * v))
    jade = lambda u, v, ctr: shade(JADE, 0.86) if math.sin(ctr.z * 120 + ctr.x * 40) > 0.7 else JADE
    scarf(b, body, jade, thick=0.027, tails=((-1, 0.4), (1, 0.18)), loose=0.03, outer=0.042)
    band(b, body, sec, body.z_waist - 0.03, 0.04, 0.012, c("4A3626"))
    w = sec(body.z_waist - 0.06)[0]
    seed_pouch(b, Vector((w * 0.75, -0.08, body.z_waist - 0.1)), c("8A7A5A"), JADE)
    seed_pouch(b, Vector((w * 0.95, 0.0, body.z_waist - 0.09)), shade(c("8A7A5A"), 0.85), JADE)
    legs(b, body, c("4E4A40"), c("4A3828"), SOLE, boot_h=0.2)
    bark = lambda p: c("5A4A3A") if math.sin(p.x * 300 + p.z * 140) > 0.1 else c("7A6A54")
    hp = hands(b, body, skin, curl=[0.3, 0.3], back_tint=bark)
    return {"sockets": sockets(body, hp), "hem_z": knee + 0.02}


def _tangzhen(b, body):
    skin = c("C8A088")
    head = figure(b, body, skin, c("3A3026"), c("6A6660"))
    grey = lambda u, v, ctr: c("7E7A76") if math.sin(ctr.x * 700 + ctr.z * 520) > 0.55 else c("6A6662")
    hair_cap(b, head, grey, hairline(0.5, 0.06, -0.58), base=0.013, volume=0.009, part=0.004)
    z_top = _top(body)
    knee = body.joints["knee.L"].z
    deep = c("4A5260")
    edge = lambda u, v, ctr: OCHRE if (v < 0.025 and ctr.z > body.z_hipj) else worn(deep)(u, v, ctr)
    sec = coat(b, body, z_top, knee - 0.12, 0.036, edge, drape=0.7, flare=0.14,
               overlap=coat_overlap(body, v_open=0.0, closed=0.04, split=0.04), lining=c("2E3238"))
    collar(b, body, "stand", lambda u, v, ctr: OCHRE if u > 0.7 else shade(deep, 0.9), gap=0.12, height=0.085)
    arms(b, body, worn(deep), 0.034, cuff=(OCHRE, 0.005))
    btn = [surface_at(body, sec, z, -HALF_PI - 0.36, 0.003) for z in
           (body.z_chest + 0.08, body.z_chest - 0.04, body.z_waist, body.z_waist - 0.12)]
    buttons(b, btn, shade(OCHRE, 0.7), r=0.008)
    legs(b, body, c("34383E"), c("2E2824"), SOLE, boot_h=0.1)
    ink = c("232838")
    hp = hands(b, body, skin, curl=[0.6, 0.3],
               finger_tint=[None, lambda idx, u: ink if (u > 0.6 and idx in (0, 1, 4)) else None])
    clipboard(b, body, "L", c("8A6A48"), c("C8C0A8"), c("7A7E80"))
    return {"sockets": sockets(body, hp), "hem_z": knee - 0.12}


def _qiaoshu(b, body):
    skin = c("D0A890")
    head = figure(b, body, skin, c("3A3430"), c("3A3836"))
    hair_cap(b, head, c("3A3836"), hairline(0.52, 0.08, -0.6), base=0.012, volume=0.006, back=0.01,
             edge_tint=shade(skin, 0.72))
    glasses(b, head, c("3A3A3C"), c("9AA8B0"), double=True)
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.12, 0.012, c("B8B4AC"), drape=0.4)
    collar(b, body, "stand", c("C8C4BC"), gap=0.3, height=0.034)
    char = worn(c("3E4248"), 0.08)
    knee = body.joints["knee.L"].z
    sec = coat(b, body, z_top, knee - 0.06, 0.03, char, drape=0.55, flare=0.1,
               overlap=coat_overlap(body, v_open=0.065, closed=0.035, split=0.03, v_depth=0.0), lining=c("4A4258"))
    collar(b, body, "fold", char, gap=0.4, height=0.058, spread=0.085)
    arms(b, body, char, 0.028, cuff=(VIOLET, 0.004), taper=0.92)
    scarf(b, body, shade(VIOLET, 0.85), thick=0.018, tails=((1, 0.36),), loose=0.02, outer=0.034)
    btn = [surface_at(body, sec, body.z_waist + dz, -HALF_PI - 0.34, 0.003) for dz in (0.1, -0.02)]
    buttons(b, btn, c("2A2A2E"), r=0.008)
    folder(b, body, "R", c("5A5070"), VIOLET)
    legs(b, body, c("34363A"), c("26221F"), SOLE, boot_h=0.09)
    hp = hands(b, body, skin, curl=[0.3, 0.45])
    return {"sockets": sockets(body, hp), "hem_z": knee - 0.06}


ROSTER_B = [
    Character("cenyan", "human-independent", "岑雁", "砾火同盟", "leader",
              BodySpec(height=1.82, sex="f", girth=1.06, shoulder=1.14, limb=1.04, depth=1.02, bulk=0.052), _cenyan,
              style={"gesture_arm": "R", "chest_pitch": -0.045, "head_pitch": -0.03, "arm_swing": 0.17}),
    Character("linwu", "human-earth-alliance", "林芜", "地生共约", "leader",
              BodySpec(height=1.70, sex="f", girth=1.0, bulk=0.036), _linwu,
              style={"gesture_arm": "R"}),
    Character("tangzhen", "human-pacifist", "唐箴", "止戈议团", "leader",
              BodySpec(height=1.76, girth=0.98, bulk=0.036, arm_pose={"L": HUG}), _tangzhen,
              style={"gesture_arm": "R", "prop_arm": "L", "chest_pitch": -0.02, "gesture_lift": 0.85}),
    Character("qiaoshu", "human-alien-accord", "乔述", "远星协进会", "leader",
              BodySpec(height=1.84, girth=0.88, depth=0.92, limb=0.9, bulk=0.03, arm_pose={"R": TUCK}), _qiaoshu,
              style={"gesture_arm": "L", "prop_arm": "R", "chest_pitch": -0.015}),
    Character("zhuifeng", "species-fauna", "追风", "巡裔", "envoy",
              BodySpec(height=1.9, heads=8.0, girth=0.9, depth=0.94, limb=0.94, shoulder=1.05, neck_len=1.15,
                       heel_raise=0.12, hock_back=0.05, knee_fwd=0.03, bulk=0.05,
                       arm_pose={"R": dict(abduct=12.0, forward=20.0, elbow=58.0, yaw=10.0, wrist=4.0)}),
              leader_fauna.assemble,
              style={"gesture_arm": "L", "prop_arm": "R", "walk_period": 1.0, "walk_stance": 0.58, "stride": 1.04,
                     "bounce": 0.01, "ear_flick": 0.6, "spine_pitch": -0.03, "head_pitch": 0.04, "arm_swing": 0.2}),
    Character("qingzhi", "species-flora", "青枝", "根庭", "envoy",
              BodySpec(height=1.96, heads=8.5, sex="f", girth=0.84, depth=0.86, limb=0.86, shoulder=0.96, neck_len=1.0,
                       joint_thick=1.2, finger_len=1.1, bulk=0.034,
                       arm_pose={"R": dict(abduct=12.0, forward=18.0, elbow=55.0, yaw=8.0, wrist=4.0)}),
              leader_flora.assemble,
              style={"gesture_arm": "L", "prop_arm": "R", "walk_period": 1.2, "walk_stance": 0.62, "stride": 0.96,
                     "sway": 1.6, "head_amp": 1.3, "bounce": 0.005, "leaf_amp": 1.4, "idle_amp": 1.2,
                     "idle_period": 4.0, "talk_period": 2.8, "arm_swing": 0.16, "head_pitch": 0.02}),
    Character("luo", "species-extraterrestrial", "洛", "泊星者", "envoy",
              BodySpec(height=1.95, heads=8.0, girth=0.86, depth=0.86, limb=0.86, shoulder=1.0, finger_len=1.28,
                       finger_joints=4, nose=0.35, bulk=0.036,
                       arm_pose={"R": dict(abduct=12.0, forward=16.0, elbow=52.0, yaw=8.0, wrist=4.0)}),
              leader_alien.assemble,
              style={"gesture_arm": "L", "prop_arm": "R", "walk_period": 1.08, "walk_stance": 0.6, "stride": 1.0,
                     "arm_swing": 0.08, "head_amp": 0.3, "bounce": 0.0, "sway": 0.5, "idle_amp": 0.45, "scan": 0.42,
                     "gesture_lift": 0.75, "chest_pitch": -0.015}),
]
