"""二十一个群众原型的名册入口与灰港人类五原型的逐原型装配。

核心职责：为灰港工人（2）、灰港居民（2）、民兵（1）定义体型、配色、服装层与职业道具，并汇入巡裔（4）、
          根庭（4）、泊星者（4）三个非人族群名册；剪影与主色两两可分；全部使用群众低面数参数。
交互契约：导出 `ROSTER_C: list[Character]`，字段与 ROSTER_A/B 一致，由 build_characters.py 的 --crowd 构建；
          骨架、挂点与动画与具名角色共用，物种附加骨（长耳、叶冠）经装配返回值 "bones" 追加；
          非人族群分别见 chr_roster_c_fauna / chr_roster_c_flora / chr_roster_c_alien。
约束与禁忌：灰港人群低饱和、冬季磨旧，琥珀色只用于小面积配件；非人族群的禁忌见各自名册模块。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_body import BodySpec
from chr_clothing import band, coat, collar, front_panel, hairline, scarf, shell, surface_at
from chr_crowd_kit import (BAND, COAT, COLLAR, SCARF, SHELL, bucket, goggle_cap, grip_point, knit, low_arms,
                           low_figure, low_hair, low_hands, low_legs, quilt, sash, slung_rifle, tool_belt, ushanka)
from chr_headwear import beanie, beard, braid, headscarf, mustache
from chr_kit import REST_FWD, c, coat_overlap, crowd, sockets, stain, worn
from chr_mesh import shade
from chr_props import armband, buttons, satchel
from chr_roster_c_alien import ROSTER_ALIEN
from chr_roster_c_fauna import ROSTER_FAUNA
from chr_roster_c_flora import ROSTER_FLORA

HALF_PI = math.pi / 2
SOLE = c("1E1B19")
AMBER = c("C8A050")
BRASS = c("A08850")
SOOT = c("2A2724")
RUST = c("8A5444")
LEATHER = c("3A2E26")
# 长外套：裆下过渡收紧、下摆更多随大腿——坐下时后片随大腿压到腿下，而不是垂进坐面
COAT_FOLLOW = ("body", 1.1, 0.85)
COAT_SIT = ("body", 1.15, 1.0)


def _top(body):
    return body.z_neck + 0.036


def _knee(body):
    return body.joints["knee.L"].z


# ---------------------------------------------------------------------------
# 灰港公社
# ---------------------------------------------------------------------------

def _gh_worker_a(b, body):
    skin = c("B08A70")
    head = low_figure(b, body, skin, c("3A3026"), c("3A3430"), jaw=1.1)
    mustache(b, head, c("4A423C"))
    low_hair(b, head, c("3E3A36"), hairline(0.46, 0.04, -0.62), base=0.008, volume=0.0, edge_tint=shade(skin, 0.72))
    goggle_cap(b, head, worn(c("4A4E50")), c("2E2A26"), BRASS, c("5E6E68"))
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, knit(c("6A6458")), drape=0.5, **SHELL)
    collar(b, body, "turtle", knit(c("6A6458")), gap=0, height=0.04, cols=COLLAR)
    canvas = c("6A5E4C")
    jacket = stain(quilt(worn(canvas), 12.0), SOOT, 0.0, 3.0, freq=31.0, density=0.22)
    sec = coat(b, body, z_top - 0.004, body.z_hipj - 0.1, 0.044, jacket, drape=0.8, flare=0.06,
               overlap=coat_overlap(body, v_open=0.05, closed=0.04, v_depth=0.06), lining=c("3A3630"), **COAT)
    collar(b, body, "fold", shade(canvas, 0.82), gap=0.4, height=0.06, spread=0.08, cols=COLLAR)
    low_arms(b, body, jacket, 0.036, cuff=(shade(canvas, 0.75), 0.006), taper=0.85)
    tool_belt(b, body, sec, body.z_hipj - 0.02, LEATHER, c("5A4A36"), c("5A5C5E"), c("6E5238"))
    oil = stain(worn(c("3E3C38")), SOOT, 0.2, 0.75, 41.0, 0.25)
    low_legs(b, body, oil, c("2E2824"), SOLE, off=0.016, boot_h=0.22, boot_r=0.066)
    hp = low_hands(b, body, skin, glove=c("4A3E32"), glove_thick=0.005, curl=[0.4, 0.4])
    return {"sockets": sockets(body, hp)}


def _gh_worker_b(b, body):
    skin = c("C8A088")
    head = low_figure(b, body, skin, c("3A3026"), c("3A3028"), lip=c("A06A5C"))
    scarf_t = lambda u, v, ctr: shade(RUST, 0.8) if math.sin(ctr.x * 120 + ctr.z * 90) > 0.7 else RUST
    headscarf(b, head, scarf_t, knot_tint=shade(RUST, 0.85), cols=22, rows=7)
    z_top = _top(body)
    sweater = knit(c("A49C88"))
    shell(b, body, z_top, body.z_hipj - 0.03, 0.014, sweater, drape=0.5, **SHELL)
    collar(b, body, "turtle", sweater, gap=0, height=0.045, cols=COLLAR)
    jk_c = c("7E7A6C")
    jacket = quilt(worn(jk_c), 11.0, 0.84)
    sec = coat(b, body, z_top - 0.004, body.z_hipj - 0.07, 0.042, jacket, drape=0.75, flare=0.06,
               overlap=lambda z: -0.07, lining=c("4A4640"), **COAT)
    collar(b, body, "fold", shade(jk_c, 0.85), gap=0.5, height=0.05, spread=0.07, cols=COLLAR)
    low_arms(b, body, jacket, 0.032, cuff=(sweater, 0.006), taper=0.85)
    teal = quilt(worn(c("4E6460")), 13.0)
    low_legs(b, body, teal, c("3A3028"), SOLE, off=0.022, boot_h=0.14, knee_patch=c("3E504C"))
    bib = lambda z: body.garment(z, 0.024, 0.5)
    z_bib = body.z_chest + 0.06
    front_panel(b, body, bib, z_bib, body.z_waist - 0.01, 0.6, teal, extra=0.002, rows=6, cols=8)
    front_panel(b, body, bib, body.z_chest + 0.02, body.z_chest - 0.07, 0.28, shade(c("4E6460"), 0.85), extra=0.008,
                rows=2, cols=3)
    buttons(b, [surface_at(body, bib, z_bib - 0.012, -HALF_PI + sg * 0.42, 0.006) for sg in (1, -1)], BRASS, r=0.009)
    satchel(b, body, "L", c("6A5644"), LEATHER, sec=sec)
    hp = low_hands(b, body, skin, glove=c("6A5848"), glove_thick=0.005, curl=[0.35, 0.35])
    return {"sockets": sockets(body, hp)}


def _gh_resident_a(b, body):
    skin = c("B89078")
    grey = c("8E8A84")
    head = low_figure(b, body, skin, c("3A3026"), grey, jaw=0.95)
    beard(b, head, grey, length=0.5)
    mustache(b, head, grey)
    beanie(b, head, knit(c("6A4A40"), 0.8), cuff_tint=knit(c("5A3E36"), 0.8), cols=22, rows=6)
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, knit(c("6E6A62")), drape=0.5, **SHELL)
    robe_c = c("5A4E44")
    robe = quilt(worn(robe_c, 0.16), 9.0, 0.84)
    knee = _knee(body)
    sec = coat(b, body, z_top, knee - 0.24, 0.042, robe, drape=0.85, flare=0.26,
               overlap=coat_overlap(body, v_open=0.03, closed=0.06, split=0.07), lining=c("3A3430"),
               region=COAT_SIT, **COAT)
    collar(b, body, "stand", shade(robe_c, 0.85), gap=0.2, height=0.06, cols=COLLAR)
    low_arms(b, body, robe, 0.042, cuff=(shade(robe_c, 0.78), 0.008))
    band(b, body, sec, body.z_waist - 0.04, 0.05, 0.012, c("5E5448"), slot="cloth", cols=BAND)
    scarf(b, body, c("7A7670"), thick=0.024, tails=((-1, 0.2),), res=SCARF)
    low_legs(b, body, c("3A3836"), c("4E4842"), SOLE, boot_h=0.2, boot_r=0.068)
    hp = low_hands(b, body, skin, curl=[0.45, 0.45])
    return {"sockets": sockets(body, hp), "hem_z": knee - 0.24}


def _gh_resident_b(b, body):
    skin = c("D0A890")
    hair = c("3E3028")
    head = low_figure(b, body, skin, c("3A3026"), c("2E2622"), lip=c("A86A5E"))
    low_hair(b, head, hair, hairline(0.3, 0.02, -0.5), base=0.016, volume=0.01, edge_tint=shade(hair, 1.2))
    braid(b, head, hair, length=0.26 * body.spec.height / 1.75, tie=RUST)
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, knit(c("8A8478")), drape=0.4, **SHELL)
    coat_c = c("5E5052")
    knee = _knee(body)
    sec = coat(b, body, z_top, knee + 0.01, 0.034, quilt(worn(coat_c), 15.0, 0.86), drape=0.7, flare=0.28,
               overlap=coat_overlap(body, v_open=0.04, closed=0.04, split=0.05), lining=c("3A3236"),
               region=COAT_FOLLOW, **COAT)
    collar(b, body, "fold", shade(coat_c, 0.85), gap=0.38, height=0.05, spread=0.06, cols=COLLAR)
    low_arms(b, body, worn(coat_c), 0.034, cuff=(shade(coat_c, 0.8), 0.005))
    stripe = lambda u, v, ctr: c("B4AC98") if (ctr.z * 13) % 1.0 < 0.22 else c("6E7882")
    scarf(b, body, stripe, thick=0.028, tails=((1, 0.46), (-1, 0.3)), res=SCARF)
    band(b, body, sec, body.z_waist - 0.02, 0.035, 0.012, shade(coat_c, 0.7), slot="cloth", cols=BAND)
    low_legs(b, body, c("3E3A38"), c("4A3A2E"), SOLE, boot_h=0.16)
    hp = low_hands(b, body, skin, curl=[0.3, 0.75])
    bucket(b, body, "R", c("7E8284"), c("5A5E60"), c("2A2826"))
    hang = {"kind": "hang", "anchor": grip_point(body, "R") - Vector((0, 0, 0.34))}
    return {"sockets": sockets(body, hp), "hem_z": knee + 0.01, "props": {"R": hang}}


def _gh_militia_a(b, body):
    skin = c("B48C72")
    head = low_figure(b, body, skin, c("2E2822"), c("2E2A26"), jaw=1.1)
    ushanka(b, head, worn(c("4E4C42")), c("9A9282"))
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, knit(c("4A4A46")), drape=0.5, **SHELL)
    collar(b, body, "turtle", knit(c("4A4A46")), gap=0, height=0.045, cols=COLLAR)
    olive_c = c("5A5C48")
    olive = worn(olive_c)
    knee = _knee(body)
    sec = coat(b, body, z_top - 0.004, knee - 0.12, 0.044, olive, drape=0.8, flare=0.18,
               overlap=coat_overlap(body, v_open=0.07, closed=0.07, split=0.05, v_depth=0.06), lining=c("3A3C30"),
               region=COAT_FOLLOW,
               **COAT)
    collar(b, body, "roll", olive, gap=0.42, height=0.075, spread=0.11, cols=COLLAR)
    low_arms(b, body, olive, 0.044, cuff=(shade(olive_c, 0.82), 0.008))
    front_panel(b, body, sec, body.z_chest - 0.03, body.z_chest - 0.13, 0.16, c("6A6650"), extra=0.004, rows=2,
                cols=3, center=-HALF_PI + 0.75)
    btn = [surface_at(body, sec, body.z_waist + dz, th, 0.003) for dz in (0.18, 0.07, -0.04)
           for th in (-HALF_PI - 0.46, -HALF_PI + 0.22)]
    buttons(b, btn, BRASS, r=0.0095)
    band(b, body, sec, body.z_waist - 0.04, 0.05, 0.014, LEATHER, cols=BAND)
    armband(b, body, "L", AMBER, 0.058 * body.spec.height / 1.75 * body.spec.limb + 0.042)
    sash(b, body, sec, 1, body.z_hipj + 0.02, c("3A3228"), extra=0.012)
    slung_rifle(b, body, sec, c("5A4430"), c("4A4C4E"), c("8A7E66"))
    low_legs(b, body, c("3E403A"), c("2A2622"), SOLE, boot_h=0.3, boot_r=0.058)
    hp = low_hands(b, body, skin, glove=c("3A322A"), glove_thick=0.004, curl=[0.35, 0.35])
    return {"sockets": sockets(body, hp), "hem_z": knee - 0.12}


def _crowd(cid, name, faction, role, spec, fn, **style):
    return crowd(cid, name, faction, role, spec, fn, "human", **style)


ROSTER_HUMAN = [
    _crowd("crowd-gh-worker-a", "灰港工人·甲", "灰港公社", "dock worker",
           BodySpec(height=1.74, girth=1.08, depth=1.06, belly=0.015, limb=1.06, shoulder=1.04, bulk=0.046),
           _gh_worker_a, arm_swing=0.2),
    _crowd("crowd-gh-worker-b", "灰港工人·乙", "灰港公社", "worker",
           BodySpec(height=1.63, sex="f", girth=0.94, depth=0.96, limb=0.96, bulk=0.03), _gh_worker_b),
    _crowd("crowd-gh-resident-a", "灰港居民·甲", "灰港公社", "elderly resident",
           BodySpec(height=1.66, girth=0.9, depth=0.94, limb=0.92, bulk=0.044, arm_pose={"L": REST_FWD, "R": REST_FWD}),
           _gh_resident_a, chest_pitch=0.14, spine_pitch=0.06, head_pitch=-0.16, arm_swing=0.12, work_bend=0.85,
           work_mode="stand", work_bench_z=0.9),
    _crowd("crowd-gh-resident-b", "灰港居民·乙", "灰港公社", "resident",
           BodySpec(height=1.68, sex="f", girth=0.92, depth=0.94, limb=0.94, bulk=0.034,
                    arm_pose={"R": dict(abduct=17.0, forward=0.0, elbow=6.0, yaw=0.0, wrist=2.0)}),
           _gh_resident_b, gesture_arm="L", prop_arm="R", head_tilt=0.06, sit_lean=0.25),
    _crowd("crowd-gh-militia-a", "灰港民兵", "灰港公社", "militia",
           BodySpec(height=1.81, girth=1.02, depth=1.0, limb=1.0, shoulder=1.06, bulk=0.046), _gh_militia_a,
           chest_pitch=-0.03, arm_swing=0.2, work_mode="stand", work_bench_z=0.92),
]

ROSTER_C = ROSTER_HUMAN + ROSTER_FAUNA + ROSTER_FLORA + ROSTER_ALIEN
