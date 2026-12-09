"""灰港公社八名 NPC 的角色名册与逐角色装配。

核心职责：为闻昭、伊诺、温原、陶安、穆枝、陆沉、阿禾、祁录定义体型、配色、服装层与身份道具，
          并给出动画个性参数（头部倾斜、持物手臂、手势手臂、驼背等）。
交互契约：导出 `ROSTER_A: list[Character]`；每个装配函数返回 {"sockets", "hem_z", "bones"}；
          阵营强调色为黄铜琥珀 #C8A050，只用于小面积配件。
约束与禁忌：低饱和冷色调、冬季磨旧；每人至少一个从 45° 俯视可辨的轮廓特征（帽、包、围裙、背负物等）。
"""

from __future__ import annotations

import math

from mathutils import Vector

from chr_body import BodySpec
from chr_clothing import band, coat, collar, front_panel, hair_cap, hairline, bob, scarf, shell, surface_at
from chr_headwear import beanie, beard, field_cap, flat_cap, headscarf, mustache, surgical_cap
from chr_kit import (HUG, REST_FWD, Character, arms, c, coat_overlap, figure, hands, legs, sockets, stain, worn)
from chr_mesh import lerp, mix, shade, smoothstep, tube
from chr_props import (armband, buttons, headphones, key_ring, ladle, ledger_scroll, pens, pouch, radio_pack,
                       satchel, tag_plate, tape_measure, hammer, wrench, glasses)

HALF_PI = math.pi / 2
AMBER = c("C8A050")
BRASS = c("A08850")
SOLE = c("1E1B19")


def _top(body):
    return body.z_neck + 0.036


def _knit(base, rib=0.86):
    def t(u, v, ctr):
        col = base(u, v, ctr) if callable(base) else base
        return shade(col, rib) if math.sin(ctr.x * 260 + ctr.y * 90) > 0.55 else col
    return t


def _quilt(base, step=16.0, dark=0.82):
    def t(u, v, ctr):
        col = base(u, v, ctr) if callable(base) else base
        return shade(col, dark) if (ctr.z * step) % 1.0 < 0.14 else col
    return t


def _wenzhao(b, body):
    skin = c("C29A80")
    head = figure(b, body, skin, c("3E3228"), c("3A3430"))
    hair_cap(b, head, c("3E3A36"), hairline(0.46, 0.04, -0.62), base=0.008, volume=0.0, edge_tint=shade(skin, 0.7))
    flat_cap(b, head, worn(c("4A4E50")), band=c("3E4244"))
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.12, 0.012, _knit(c("9C9482")), drape=0.5)
    collar(b, body, "stand", c("B8AE98"), gap=0.32, height=0.03)
    coat_t = worn(c("56606A"))
    sec = coat(b, body, z_top, body.joints["knee.L"].z + 0.03, 0.036, coat_t, drape=0.65, flare=0.16,
               overlap=coat_overlap(body, v_open=0.055, closed=0.035, split=0.02), lining=c("3A3430"))
    collar(b, body, "fold", coat_t, gap=0.36, height=0.062, spread=0.08)
    arms(b, body, coat_t, 0.034, cuff=(shade(c("56606A"), 0.85), 0.006))
    armband(b, body, "R", AMBER, 0.06 * body.spec.height / 1.75 + 0.034)
    p, n = surface_at(body, sec, body.z_chest + 0.06, -HALF_PI - 0.42, 0.004)
    tag_plate(b, p, n, c("8A8478"), c("3A3430"))
    btn = [surface_at(body, sec, body.z_waist + dz, -HALF_PI - 0.33, 0.003) for dz in (0.12, 0.0, -0.12)]
    buttons(b, btn, c("2E2A26"))
    legs(b, body, c("3E4245"), c("3A3028"), SOLE, boot_h=0.14)
    hp = hands(b, body, skin, curl=[0.65, 0.3])
    ledger_scroll(b, body, "L", c("B8AE98"), c("5A4232"), AMBER)
    return {"sockets": sockets(body, hp), "hem_z": body.joints["knee.L"].z + 0.03}


def _yinuo(b, body):
    skin = c("D2AE95")
    hair = c("4A3A30")
    head = figure(b, body, skin, c("3A3026"), c("2A2420"), lip=c("A86A5E"))
    hair_cap(b, head, hair, hairline(0.28, 0.02, -0.5), base=0.018, volume=0.01, edge_tint=shade(hair, 1.2))
    bob(b, head, hair, length=0.15, face_half=1.0, thick=0.022, phi_top=0.55)
    z_top = _top(body)
    knit = _knit(c("B8AE98"))
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, knit, drape=0.4)
    collar(b, body, "turtle", knit, gap=0, height=0.05)
    jacket = _quilt(worn(c("5A6470")), 14.0)
    z_hem = body.z_hipj - 0.07
    sec = coat(b, body, z_top - 0.004, z_hem, 0.036, jacket, drape=0.7, flare=0.02,
               overlap=coat_overlap(body, v_open=0.04, closed=0.018, v_depth=0.08), lining=c("3A3E44"))
    band(b, body, sec, z_hem + 0.025, 0.05, 0.006, shade(c("5A6470"), 0.75), slot="cloth")
    collar(b, body, "stand", shade(c("5A6470"), 0.9), gap=0.3, height=0.05)
    arms(b, body, jacket, 0.034, cuff=(shade(c("5A6470"), 0.72), 0.004))
    headphones(b, body, c("34363A"), AMBER)
    pens(b, body, "L", [c("222222"), c("7A4A3A"), BRASS])
    radio_pack(b, body, c("5E6458"), c("3A3630"), c("2A2A2A"))
    legs(b, body, c("3E4450"), c("3A3028"), SOLE, boot_h=0.12)
    ink = c("232838")
    fingers = lambda idx, u: ink if (u > 0.55 and idx in (0, 1, 4)) else None
    hp = hands(b, body, skin, finger_tint=[lambda idx, u: ink if (u > 0.7 and idx == 0) else None, fingers])
    return {"sockets": sockets(body, hp, 0.22)}


def _wenyuan(b, body):
    skin = c("B88E74")
    head = figure(b, body, skin, c("4A3A2A"), c("4A4440"), jaw=1.1)
    beard(b, head, c("5C5650"))
    mustache(b, head, c("5C5650"))
    hair_cap(b, head, c("4A4642"), hairline(0.45, 0.02, -0.62), base=0.008, volume=0.003)
    beanie(b, head, _knit(c("4A5260"), 0.8), cuff_tint=_knit(c("4A5260"), 0.8))
    z_top = _top(body)
    knit = _knit(worn(c("8E8470")), 0.84)
    shell(b, body, z_top, body.z_hipj - 0.02, 0.014, knit, drape=0.6)
    collar(b, body, "turtle", knit, gap=0, height=0.05)
    arms(b, body, knit, 0.018, cuff=(shade(c("8E8470"), 0.8), 0.006))
    vest = _quilt(worn(c("4E5448")), 13.0)
    sec = coat(b, body, z_top - 0.006, body.z_hipj - 0.05, 0.036, vest, drape=0.8, flare=0.05,
               overlap=coat_overlap(body, v_open=0.04, closed=0.03), lining=c("3A3C34"))
    canvas = worn(c("7A6E58"))
    knee = body.joints["knee.L"].z
    z_bib = body.z_chest + 0.07
    front_panel(b, body, sec, z_bib, knee + 0.03, lambda z: lerp(0.5, 1.25, smoothstep(body.z_chest, body.z_waist, z)),
                canvas, extra=0.012, rows=18, cols=12)
    bulge = lambda u, v: 0.016 * math.sin(math.pi * u) ** 0.7 * math.sin(math.pi * v) ** 0.7
    for th in (-HALF_PI - 0.55, -HALF_PI + 0.55):
        front_panel(b, body, sec, body.z_hipj + 0.02, body.z_hipj - 0.14, 0.28, shade(c("7A6E58"), 0.88),
                    extra=0.019, rows=5, cols=6, bulge=bulge, center=th)
    front_panel(b, body, sec, body.z_chest + 0.03, body.z_chest - 0.08, 0.22, shade(c("7A6E58"), 0.88), extra=0.019,
                rows=4, cols=5, bulge=bulge, center=-HALF_PI + 0.15)
    for sg in (1, -1):
        corner, _ = surface_at(body, sec, z_bib, -HALF_PI + sg * 0.5, 0.012)
        tube(b, [corner, Vector((sg * 0.075, -0.02, body.z_neck + 0.02)), Vector((sg * 0.05, 0.06, body.z_neck + 0.035)),
                 Vector((0, 0.075, body.z_neck + 0.035))], 0.008, "cloth", canvas, ("body",), segments=6, samples=10,
             ellipse=(1.0, 0.4), up_hint=(0, -1, 0))
    band(b, body, sec, body.z_waist - 0.02, 0.022, 0.016, shade(c("7A6E58"), 0.8), slot="cloth")
    band(b, body, sec, body.z_hipj + 0.03, 0.045, 0.024, c("3A2E26"))
    w = sec(body.z_hipj)[0]
    key_ring(b, Vector((w + 0.03, -0.01, body.z_hipj - 0.02)), BRASS)
    legs(b, body, c("4A4840"), c("3E3228"), SOLE, boot_h=0.16)
    glove = c("7A6048")
    hp = hands(b, body, skin, glove=glove, glove_thick=0.006, curl=[0.4, 0.4])
    j = body.joints
    for s in ("L", "R"):
        wr, hd = j[f"wrist.{s}"], j[f"hand_dir.{s}"]
        tube(b, [wr - hd * 0.06, wr + hd * 0.005], lambda t: 0.052 - 0.006 * t, "gear", shade(glove, 0.85),
             ("bone", f"hand.{s}"), segments=12, cap0=False, cap1=False)
    return {"sockets": sockets(body, hp), "hem_z": knee + 0.03}


def _taoan(b, body):
    skin = c("B48A70")
    marks = lambda p: c("A0705E") if (p.y < -0.03 and 0.012 < abs(p.x) < 0.052 and -0.03 < p.z < 0.022
                                     and abs(math.hypot(abs(p.x) - 0.031, p.z + 0.004) - 0.02) < 0.004) else None
    head = figure(b, body, skin, c("3E3228"), c("3A3632"), marks=marks, jaw=1.08)
    mustache(b, head, c("3E3A36"))
    hair_cap(b, head, c("3E3A36"), hairline(0.5, 0.06, -0.6), base=0.007, volume=0.004, edge_tint=shade(skin, 0.75))
    hs = head.hs
    head.patch(b, "gear", c("2E2C2A"), ("head",), lambda th: 0.36 + 0.12 * math.sin(th), lambda th: 0.46 + 0.12 * math.sin(th),
               lambda th, s: 0.012 * hs, rows=1, cols=30, cap_top=False, solid=0.008 * hs)
    from chr_props import cylinder
    for sg in (1, -1):
        p = head.point(-HALF_PI + sg * 0.42, 0.42, 0.016 * hs)
        n = (p - head.c).normalized()
        cylinder(b, p, p + n * 0.02 * hs, 0.021 * hs, "gear", BRASS, ("bone", "head"), segments=14)
        cylinder(b, p + n * 0.02 * hs, p + n * 0.024 * hs, 0.017 * hs, "gear", c("3A4446"), ("bone", "head"), segments=14)
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, _knit(c("3E3A38")), drape=0.5)
    collar(b, body, "turtle", _knit(c("3E3A38")), gap=0, height=0.04)
    jacket = worn(c("4E5A66"))
    sec = coat(b, body, z_top - 0.004, body.z_hipj - 0.09, 0.038, jacket, drape=0.75, flare=0.04,
               overlap=coat_overlap(body, v_open=0.06, closed=-0.015, v_depth=0.04), lining=c("3A3E40"))
    collar(b, body, "fold", shade(c("4E5A66"), 0.8), gap=0.42, height=0.055, spread=0.07)
    for th in (-HALF_PI - 0.62, -HALF_PI + 0.62):
        front_panel(b, body, sec, body.z_chest + 0.05, body.z_chest - 0.07, 0.24, shade(c("4E5A66"), 0.86),
                    extra=0.006, rows=3, cols=4, center=th)
    arms(b, body, jacket, 0.036, cuff=(shade(c("4E5A66"), 0.8), 0.005))
    zb = body.z_hipj + 0.01
    band(b, body, sec, zb, 0.06, 0.012, c("4A3626"))
    w = sec(zb)[0]
    pouch(b, Vector((w * 0.55, -sec(zb)[1] * 0.85, zb - 0.07)), Vector((0.3, -1, 0)), (0.1, 0.05, 0.12), c("5A4430"),
          flap=c("4A3626"))
    pouch(b, Vector((-w * 0.6, -sec(zb)[1] * 0.8, zb - 0.07)), Vector((-0.3, -1, 0)), (0.09, 0.05, 0.11), c("5A4430"),
          flap=c("4A3626"))
    tape_measure(b, Vector((w + 0.004, 0.02, zb - 0.03)), Vector((1, 0, 0)), c("8A7A40"), c("C8B060"))
    hammer(b, Vector((-w - 0.015, 0.03, zb + 0.02)), c("5A5C5E"), c("6E5238"))
    wrench(b, Vector((w * 0.2, sec(zb)[2] + 0.02, zb - 0.02)), c("6A6E70"))
    rows = legs(b, body, worn(c("6A6250")), c("4A3828"), SOLE, boot_h=0.17, knee_patch=c("4E4838"))
    hp = hands(b, body, skin, curl=[0.35, 0.35],
               finger_tint=lambda idx, u: c("4A4038") if (u > 0.75 and idx in (0, 1, 4)) else None)
    return {"sockets": sockets(body, hp)}


def _muzhi(b, body):
    skin = c("C49A80")
    head = figure(b, body, skin, c("3A3026"), c("3A3028"), lip=c("A06A5C"))
    hair_cap(b, head, c("3A3028"), hairline(0.45, 0.04, -0.55), base=0.01, volume=0.004)
    surgical_cap(b, head, c("A8B0B0"), band=shade(AMBER, 0.85))
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, _knit(c("6A6E70")), drape=0.4)
    collar(b, body, "stand", c("B8B4A8"), gap=0.3, height=0.032)
    smock = worn(c("C2C0B6"), 0.08)
    sec = coat(b, body, z_top, body.joints["knee.L"].z + 0.01, 0.034, smock, drape=0.6, flare=0.14,
               overlap=coat_overlap(body, v_open=0.05, closed=0.03, split=0.03), lining=c("9A988E"))
    collar(b, body, "fold", smock, gap=0.36, height=0.055, spread=0.065)
    wz = body.joints["wrist.L"].z
    iodine = stain(smock, c("8A5A30"), wz - 0.02, wz + 0.09, freq=48.0, density=0.42)
    arms(b, body, iodine, 0.032, cuff=(stain(shade(c("C2C0B6"), 0.92), c("8A5A30"), 0, 3, 52.0, 0.4), 0.005))
    p, n = surface_at(body, sec, body.z_chest + 0.02, -HALF_PI + 0.5, 0.004)
    front_panel(b, body, sec, body.z_chest + 0.05, body.z_chest - 0.06, 0.2, shade(c("C2C0B6"), 0.92), extra=0.004,
                rows=3, cols=4, center=-HALF_PI + 0.5)
    from chr_props import cylinder
    cylinder(b, p + Vector((0.01, -0.006, 0.0)), p + Vector((0.012, -0.006, 0.12)), 0.005, "gear", c("2E3A48"),
             ("bone", "chest"), segments=6)
    btn = [surface_at(body, sec, body.z_waist + dz, -HALF_PI - 0.3, 0.003) for dz in (0.14, 0.02, -0.1)]
    buttons(b, btn, c("D8D4C8"), r=0.008)
    legs(b, body, c("5A5E62"), c("3A3430"), SOLE, boot_h=0.13)
    hp = hands(b, body, skin, curl=[0.3, 0.3])
    return {"sockets": sockets(body, hp), "hem_z": body.joints["knee.L"].z + 0.01}


def _luchen(b, body):
    skin = c("B08A72")
    head = figure(b, body, skin, c("2E2822"), c("2E2A26"), jaw=1.08)
    hair_cap(b, head, c("2E2A26"), hairline(0.48, 0.05, -0.62), base=0.008, volume=0.003, edge_tint=shade(skin, 0.7))
    field_cap(b, head, worn(c("4E5040")), c("3E4034"))
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.1, 0.012, _knit(c("4A4A48")), drape=0.5)
    collar(b, body, "turtle", _knit(c("4A4A48")), gap=0, height=0.045)
    olive = worn(c("5E6048"))
    sec = coat(b, body, z_top - 0.004, body.z_hipj - 0.085, 0.04, olive, drape=0.85, flare=0.05,
               overlap=coat_overlap(body, v_open=0.075, closed=0.055, v_depth=0.06), lining=c("3A3C30"))
    collar(b, body, "roll", olive, gap=0.42, height=0.07, spread=0.105)
    arms(b, body, olive, 0.038, cuff=(shade(c("5E6048"), 0.85), 0.007))
    btn = []
    for dz in (0.16, 0.06, -0.04):
        for th in (-HALF_PI - 0.42, -HALF_PI + 0.2):
            btn.append(surface_at(body, sec, body.z_waist + dz, th, 0.003))
    buttons(b, btn, BRASS, r=0.0095)
    band(b, body, sec, body.z_waist - 0.03, 0.045, 0.012, c("3A2E26"))
    pouch(b, surface_at(body, sec, body.z_waist - 0.05, -HALF_PI + 1.1, 0.012)[0], Vector((0.7, -0.7, 0)),
          (0.07, 0.04, 0.09), c("3A3228"), flap=c("2E2822"), region=("body",))
    armband(b, body, "L", AMBER, 0.058 * body.spec.height / 1.75 * body.spec.limb + 0.038)
    legs(b, body, c("4A4C44"), c("2E2824"), SOLE, boot_h=0.32, boot_r=0.056)
    glove = c("3A322A")
    hp = hands(b, body, skin, glove=glove, glove_thick=0.003, curl=[0.3, 0.35], short_finger=[-1, 2])
    return {"sockets": sockets(body, hp)}


def _ahe(b, body):
    skin = c("C89880")
    head = figure(b, body, skin, c("3E3026"), c("3E3430"), lip=c("A8665A"), jaw=1.12)
    scarf_t = lambda u, v, ctr: c("B0A48C") if math.sin(ctr.x * 110 + ctr.z * 80) > 0.6 else c("8A4E40")
    headscarf(b, head, scarf_t, knot_tint=c("8A5A44"))
    z_top = _top(body)
    knit = _knit(worn(c("7A4E40")), 0.84)
    shell(b, body, z_top, body.z_hipj - 0.04, 0.016, knit, drape=0.7)
    collar(b, body, "stand", shade(c("7A4E40"), 0.85), gap=0.25, height=0.035)
    arms(b, body, knit, 0.022, cuff=(shade(c("7A4E40"), 0.8), 0.006))
    knee = body.joints["knee.L"].z
    skirt = worn(c("4E4038"))
    sec = shell(b, body, body.z_waist + 0.01, knee - 0.17, 0.034, skirt, drape=0.9, flare=0.32, cap_top=False, rows=14)
    apron = worn(c("B0A890"), 0.1)
    front_panel(b, body, sec, body.z_chest + 0.08, knee - 0.12,
                lambda z: lerp(0.62, 1.3, smoothstep(body.z_chest, body.z_waist, z)), apron, extra=0.014,
                rows=20, cols=14)
    band(b, body, sec, body.z_waist - 0.01, 0.03, 0.02, AMBER, slot="cloth")
    for sg in (1, -1):
        corner, _ = surface_at(body, sec, body.z_chest + 0.08, -HALF_PI + sg * 0.62, 0.014)
        tube(b, [corner, Vector((sg * 0.08, -0.02, body.z_neck + 0.02)), Vector((sg * 0.05, 0.065, body.z_neck + 0.035)),
                 Vector((0, 0.08, body.z_neck + 0.035))], 0.008, "cloth", AMBER, ("body",), segments=6, samples=10,
             ellipse=(1.0, 0.4), up_hint=(0, -1, 0))
    bulge = lambda u, v: 0.012 * math.sin(math.pi * u) * math.sin(math.pi * v)
    front_panel(b, body, sec, body.z_hipj + 0.03, body.z_hipj - 0.12, 0.42, shade(c("B0A890"), 0.88), extra=0.021,
                rows=4, cols=8, bulge=bulge)
    front_panel(b, body, sec, body.z_hipj + 0.02, body.z_hipj - 0.12, 0.3, shade(c("4E4038"), 0.85), extra=0.006,
                rows=4, cols=6, bulge=bulge, center=HALF_PI + 0.45)
    ladle(b, body, c("8A8E90"))
    legs(b, body, c("3E3A38"), c("3E3228"), SOLE, boot_h=0.15)
    hp = hands(b, body, skin, curl=[0.4, 0.4])
    return {"sockets": sockets(body, hp), "hem_z": knee - 0.17}


def _qilu(b, body):
    skin = c("C8A088")
    head = figure(b, body, skin, c("3A3026"), c("3A3028"))
    hair_cap(b, head, c("3A3028"), hairline(0.5, 0.06, -0.58), base=0.014, volume=0.01, part=0.005,
             edge_tint=shade(skin, 0.75))
    glasses(b, head, c("4A4440"), c("8A9AA0"), thread=c("C8C0A8"))
    z_top = _top(body)
    shell(b, body, z_top, body.z_chest - 0.12, 0.012, _knit(c("8A8578")), drape=0.4)
    collar(b, body, "stand", c("B8B0A0"), gap=0.3, height=0.032)
    coat_t = worn(c("4E5650"))
    knee = body.joints["knee.L"].z
    sec = coat(b, body, z_top, knee - 0.1, 0.032, coat_t, drape=0.6, flare=0.12,
               overlap=coat_overlap(body, v_open=0.05, closed=0.03, split=0.04), lining=c("3A3430"))
    collar(b, body, "fold", coat_t, gap=0.36, height=0.06, spread=0.07)
    arms(b, body, coat_t, 0.03, cuff=(shade(c("4E5650"), 0.85), 0.005))
    stripe = lambda u, v, ctr: AMBER if (ctr.z * 14) % 1.0 < 0.12 else c("6E6250")
    scarf(b, body, stripe, thick=0.024, tails=((1, 0.42), (-1, 0.34)), outer=0.04)
    satchel(b, body, "R", c("5A4A3A"), c("3E3228"), folders=(c("B8AE98"), c("7A8A9A"), BRASS), sec=sec)
    legs(b, body, c("4A4C50"), c("3A3028"), SOLE, boot_h=0.1)
    cot = c("C8B898")
    hp = hands(b, body, skin, curl=[0.3, 0.35],
               finger_tint=[None, lambda idx, u: cot if (u > 0.62 and idx in (0, 1)) else None])
    return {"sockets": sockets(body, hp), "hem_z": knee - 0.1}


ROSTER_A = [
    Character("wenzhao", "npc-wenzhao", "闻昭", "灰港公社", "administrator",
              BodySpec(height=1.74, girth=1.0, bulk=0.036, arm_pose={"L": HUG}), _wenzhao,
              style={"head_tilt": -0.12, "prop_arm": "L", "gesture_arm": "R"}),
    Character("yinuo", "npc-yinuo", "伊诺", "灰港公社", "comms officer",
              BodySpec(height=1.66, sex="f", girth=0.9, depth=0.92, limb=0.9, bulk=0.042), _yinuo,
              style={"gesture_arm": "R", "head_pitch": -0.02}),
    Character("wenyuan", "npc-wenyuan", "温原", "灰港公社", "quartermaster",
              BodySpec(height=1.76, girth=1.14, depth=1.12, belly=0.02, limb=1.1, bulk=0.05), _wenyuan,
              style={"gesture_arm": "R", "arm_swing": 0.2}),
    Character("taoan", "npc-taoan", "陶安", "灰港公社", "chief engineer",
              BodySpec(height=1.78, girth=1.12, depth=1.08, limb=1.1, shoulder=1.04, bulk=0.04), _taoan,
              style={"gesture_arm": "R"}),
    Character("muzhi", "npc-muzhi", "穆枝", "灰港公社", "medic",
              BodySpec(height=1.68, sex="f", girth=0.97, bulk=0.034), _muzhi,
              style={"gesture_arm": "R", "head_pitch": 0.03}),
    Character("luchen", "npc-luchen", "陆沉", "灰港公社", "security liaison",
              BodySpec(height=1.86, girth=0.95, depth=0.95, limb=0.94, bulk=0.04), _luchen,
              style={"gesture_arm": "R", "chest_pitch": -0.03, "arm_swing": 0.2}),
    Character("ahe", "npc-ahe", "阿禾", "灰港公社", "rations and canteen",
              BodySpec(height=1.63, sex="f", girth=1.24, depth=1.24, belly=0.045, hip=1.08, limb=1.1, bulk=0.034,
                       arm_pose={"L": REST_FWD, "R": REST_FWD}), _ahe,
              style={"gesture_arm": "R", "head_pitch": 0.05, "chest_pitch": 0.03, "arm_swing": 0.16}),
    Character("qilu", "npc-qilu", "祁录", "灰港公社", "archivist",
              BodySpec(height=1.75, girth=0.86, depth=0.9, limb=0.86, bulk=0.032), _qilu,
              style={"gesture_arm": "L", "chest_pitch": 0.07, "head_pitch": 0.06, "arm_swing": 0.15}),
]
