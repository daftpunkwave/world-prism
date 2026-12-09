"""霜港调度台 UI 套件的九宫格件配方：面板框、标题条、内嵌屏、按钮、图标座、页签、标签牌、输入框、角码。

核心职责：为每一种界面件搭建高度场几何（倒角、台阶、沉槽、背光缝），再按“漆面 → 五金件 → 锈 → 污垢 → 自发光”
          的顺序上材质并渲染，返回最终分辨率 RGBA。
交互契约：每个配方返回 (rgba, meta)；meta 里给出九宫格切片边距 slice=(左, 上, 右, 下) 与可选的附加信息；
          尺寸与切片是引擎侧约定（ui-kit.json），改动须同步引擎；同一 seed 输出逐字节稳定。
约束与禁忌：面板框中心必须完全透明（引擎在后面画模糊烟玻璃）；中段（九宫格边条与中心）内的几何只能沿边条方向不变，
          螺丝、指示灯、斜纹块等特征只放在角块里；内容区底色保持足够暗（浅字 ≥7:1）或足够亮（深字 ≥4.5:1）。
"""

from __future__ import annotations

import numpy as np

import ui_kit_parts as p
from ui_kit_core import Surf, bevel, cover, hexc, sd_box, sd_circle


def _band_period(w, h, sl, axes="xy"):
    left_border, top_border, right_border, bottom_border = sl
    return (left_border, top_border, (w - left_border - right_border) if "x" in axes else None,
            (h - top_border - bottom_border) if "y" in axes else None)


def panel_frame(raised=False, seed=11):
    if raised:
        w, h, sl, ring, top, ch_out, gusset = 224, 208, (44, 56, 56, 44), 16, 34, 10, 22
    else:
        w, h, sl, ring, top, ch_out, gusset = 192, 192, (40, 40, 40, 40), 13, 13, 9, 24
    s = Surf(w, h, seed, period=_band_period(w, h, sl))
    d_out = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(ch_out,) * 4)
    d_in = sd_box(s.xx, s.yy, ring, top, w - ring, h - ring, chamfer=(gusset,) * 4)
    s.alpha = cover(np.maximum(d_out, -d_in))
    rail = 3.0
    h_outer = bevel(-d_out, 2.4, rail)
    h_inner = 0.5 + bevel(d_in - 1.6, 1.4, 1.4) + bevel(d_in - 6.0, 1.0, rail - 1.9)
    s.height = np.minimum(h_outer, h_inner)
    plates = [(2.5, 2.5, 30, 30, (7, 0, 14, 0)), (2.5, h - 30, 30, h - 2.5, (0, 0, 0, 7)),
              (w - 30, h - 30, w - 2.5, h - 2.5, (14, 0, 7, 0))]
    if raised:
        d_lip = sd_box(s.xx, s.yy, 0, 0, w, 30, chamfer=(ch_out, ch_out, 3, 3))
        s.height = np.where(d_lip < 0, np.maximum(s.height, rail + bevel(-d_lip, 1.6, 0.9)), s.height)
        plates = plates[1:]
    else:
        plates.insert(1, (w - 30, 2.5, w - 2.5, 30, (0, 7, 0, 14)))
    plate_mask = np.zeros_like(s.alpha)
    for x0, y0, x1, y1, chamfer in plates:
        d_pl = sd_box(s.xx, s.yy, x0, y0, x1, y1, chamfer=chamfer)
        s.height = np.where(d_pl < 0, np.maximum(s.height, rail + bevel(-d_pl, 1.5, 1.4)), s.height)
        plate_mask = np.maximum(plate_mask, cover(d_pl))
    if raised:
        for k in range(3):
            d_slot = sd_box(s.xx, s.yy, 26 + k * 4.5, 9, 28 + k * 4.5, 21, radius=1.0)
            s.height -= 1.6 * cover(d_slot)
    gasket = s.alpha * cover(d_in - 1.6)
    color = p.lerp(np.broadcast_to(p.GUNMETAL, s.albedo.shape), p.OLIVE_PLATE, plate_mask)
    p.paint(s, color, 10, mask=s.alpha * (1 - gasket), wear=1.35)
    p.flat_material(s, p.RUBBER, gasket, 0.9, salt=12)
    screws = [(13, 13), (w - 13, h - 13), (13, h - 13), (w - 13, 13)]
    if raised:
        screws = [(13, 15), (w - 13, 15), (14, h - 14), (w - 14, h - 14)]
    pts = []
    for i, (cx, cy) in enumerate(screws):
        p.screw(s, cx, cy, 4.8, 20 + i)
        top_corner = cy < h / 2
        pts.append((cx, cy, 4.8, 9.0 if top_corner else 11.0, sl[1] - 2 if top_corner else None))
    if raised:
        p.led(s, w - 40, 15, 2.6, p.AMBER, on=True)
        p.led(s, w - 29, 15, 2.6, p.AMBER, on=True)
    p.rust(s, pts, 30, amount=1.1)
    p.grime(s, 40, extra=np.exp(-np.maximum(d_in - 1.6, 0) / 1.6) * 0.35 * s.alpha)
    meta = {"lipHeight": 30} if raised else {}
    return s.render(), dict(slice=sl, **meta)


def panel_header(seed=21):
    w, h, sl = 256, 48, (64, 14, 24, 14)
    s = Surf(w, h, seed, period=_band_period(w, h, sl, "x"))
    d = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(5, 5, 5, 5))
    s.alpha = cover(d)
    s.height = bevel(-d, 2.6, 2.0)
    s.height -= 0.7 * cover(np.abs(s.xx - 57) - 0.7)
    block = cover(sd_box(s.xx, s.yy, 17, 8, 51, 40, chamfer=(3, 3, 3, 3)))
    color = p.hazard_field(s, p.OLIVE_PLATE * 0.8, block, period=11.0, salt=5)
    p.paint(s, color, 22, wear=1.1)
    pts = []
    for i, cx in enumerate((8.5, w - 9)):
        p.screw(s, cx, 24, 3.4, 23 + i)
        pts.append((cx, 24, 3.4, 6.0, None))
    p.rust(s, pts, 31, amount=0.8)
    p.grime(s, 41)
    return s.render(), dict(slice=sl)


def display_inset(seed=31):
    w, h, sl = 128, 128, (24, 24, 24, 24)
    s = Surf(w, h, seed, period=_band_period(w, h, sl))
    d_out = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(4, 4, 4, 4))
    s.alpha = cover(d_out)
    d_g = sd_box(s.xx, s.yy, 6, 6, w - 6, h - 6, radius=2.5)
    floor = -1.6
    s.height = np.minimum(bevel(-d_out, 1.8, 2.0), floor + (2.0 - floor) * np.clip(1 + d_g / 1.4, 0, 1))
    glass = cover(d_g + 1.4)
    p.paint(s, p.GUNMETAL_DARK, 32, mask=s.alpha * (1 - glass), wear=0.45)
    p.flat_material(s, hexc("#0A0C0A"), glass, 0.06, salt=33, grain=0.05)
    inside = np.maximum(-d_g - 1.4, 0)
    s.ao *= 1 - 0.5 * np.exp(-inside / 6.0) * glass
    scan = 0.5 + 0.5 * np.cos(np.pi * s.yy)
    phosphor = hexc("#1B2216") * 0.22
    s.emissive += phosphor * (glass * (0.75 + 0.5 * scan))[..., None]
    s.emissive += hexc("#C9D2CC") * (glass * 0.010 * np.exp(-np.maximum(s.yy - 7.4, 0) / 5.0))[..., None]
    p.grime(s, 42, amount=0.8)
    return s.render(), dict(slice=sl)


BUTTON_STYLES = {
    "steel": dict(color=p.GUNMETAL, housing=p.GUNMETAL_DARK, glow=p.AMBER),
    "primary": dict(color=p.AMBER_ENAMEL, housing=p.GUNMETAL_DARK, glow=p.AMBER),
    "danger": dict(color=p.OXIDE, housing=p.GUNMETAL_DARK, glow=hexc("#E07A3F")),
}


def button(style="steel", state="normal", seed=41):
    w, h = 96, 48
    sl = (20, 16, 20, 16) if style == "danger" else (16, 16, 16, 16)
    st = BUTTON_STYLES[style]
    s = Surf(w, h, seed)
    d_house = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(6, 6, 6, 6))
    s.alpha = cover(d_house)
    d_pl = sd_box(s.xx, s.yy, 4, 4, w - 4, h - 4, chamfer=(4, 4, 4, 4))
    plate = cover(d_pl)
    inner = cover(d_pl - 1.0)
    house_h = bevel(-d_house, 1.3, 1.2)
    if state == "pressed":
        plate_h = -0.35 + 0.8 * (1 - np.clip(-d_pl / 3.0, 0, 1)) ** 2
    elif state == "disabled":
        plate_h = 0.4 + bevel(-d_pl, 4.0, 0.7)
    else:
        plate_h = 0.6 + bevel(-d_pl, 3.0, 1.6)
    s.height = house_h * (1 - inner) + (-1.0) * (inner - plate) + plate_h * plate
    color = st["color"]
    if style == "danger":
        ends = cover(np.minimum(s.xx - 15.5, (w - 15.5) - s.xx))
        color = p.hazard_field(s, color, ends * plate, period=8.0, salt=7, fade=0.2)
    scale = {"normal": 1.0, "hover": 1.07, "pressed": 0.84 if style == "primary" else 0.72, "disabled": 1.0}[state]
    if state == "disabled":
        grey = p.lerp(color, np.full(3, float(np.mean(color))), 0.75)
        color = grey * 0.95
    p.paint(s, p.GUNMETAL_DARK if style != "steel" else st["housing"], 50, mask=s.alpha * (1 - inner), wear=0.35)
    p.flat_material(s, hexc("#090A0A"), inner - plate, 0.8, salt=51)
    wear = 0.55 if state == "disabled" else 1.0
    p.paint(s, color * scale, 52, mask=plate, wear=wear, detail=0.18 if state == "disabled" else 0.3,
            gloss=0.12 if style == "primary" else 0.0, variation=0.5 if state == "disabled" else 1.0)
    if state == "disabled":
        s.rough = np.maximum(s.rough, 0.85)
    p.grime(s, 53, amount=0.9, extra=0.3 * np.exp(-np.maximum(-d_pl, 0) / 3.0) * plate)
    if state == "hover":
        gap = np.clip(inner - plate, 0, 1)
        p.emit(s, st["glow"], gap, 1.6, spill_field=np.abs(d_pl - 0.5), spill=0.55, spill_len=2.2)
        if style == "primary":
            s.emissive += st["glow"] * (plate * 0.012)[..., None]
    elif state == "pressed":
        gap = np.clip(inner - plate, 0, 1)
        p.emit(s, st["glow"], gap, 0.35, spill_field=np.abs(d_pl - 0.5), spill=0.12)
    return s.render(), dict(slice=sl)


def icon_plate(state="normal", seed=61):
    w = h = 64
    sl = (20, 20, 20, 20)
    s = Surf(w, h, seed)
    d_out = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(5, 5, 5, 5))
    s.alpha = cover(d_out)
    d_s = sd_box(s.xx, s.yy, 11, 11, w - 11, h - 11, radius=4.0)
    floor = -1.7 if state == "pressed" else -1.1
    rim = 2.0
    s.height = np.minimum(bevel(-d_out, 2.0, rim), floor + (rim - floor) * np.clip(1 + d_s / 2.0, 0, 1))
    socket = cover(d_s + 2.0)
    p.paint(s, p.GUNMETAL, 62, mask=s.alpha * (1 - socket), wear=1.1)
    floor_col = p.GUNMETAL_DARK * (0.55 if state == "pressed" else 0.75)
    p.flat_material(s, floor_col, socket, 0.7, metal=0.3, salt=63, grain=0.25)
    s.add_detail("Metal035", 0.25, 64, 1.0, mask=socket)
    for i, (cx, cy) in enumerate(((5.5, 5.5), (w - 5.5, 5.5), (5.5, h - 5.5), (w - 5.5, h - 5.5))):
        p.rivet(s, cx, cy, 1.7, 65 + i)
    p.grime(s, 69, amount=1.1)
    if state == "pressed":
        s.ao *= 1 - 0.25 * socket
    if state in ("hover", "pressed"):
        seam = cover(np.abs(d_s + 2.3) - 0.45)
        p.emit(s, p.AMBER, seam, 1.5 if state == "hover" else 0.45, spill_field=np.abs(d_s + 2.3),
               spill=0.5 if state == "hover" else 0.15, spill_len=3.0)
    return s.render(), dict(slice=sl)


def tab(selected=False, seed=71):
    w, h, sl = 112, 40, (16, 12, 16, 12)
    s = Surf(w, h, seed)
    d = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(8, 8, 0, 0))
    d_body = sd_box(s.xx, s.yy, 0, 0, w, h + 20, chamfer=(8, 8, 0, 0))
    s.alpha = cover(d)
    s.height = bevel(-d_body, 2.2, 1.6)
    d_bar = sd_box(s.xx, s.yy, 10, 33, w - 10, 36.5, radius=1.2)
    bar = cover(d_bar)
    s.height -= 0.5 * bar
    face = p.GUNMETAL * 1.12 if selected else p.GUNMETAL_DARK * 1.05
    p.paint(s, face, 72, mask=s.alpha * (1 - bar), wear=0.9)
    p.flat_material(s, hexc("#1A1206"), bar, 0.1, salt=73, grain=0.05)
    p.grime(s, 74)
    if selected:
        p.emit(s, p.AMBER, bar, 1.5, spill_field=np.maximum(d_bar, 0), spill=0.5, spill_len=2.6)
    else:
        s.emissive += p.AMBER * (bar * 0.02)[..., None]
    return s.render(), dict(slice=sl)


def chip(seed=81):
    w, h, sl = 48, 24, (14, 10, 10, 10)
    s = Surf(w, h, seed)
    d = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(5, 3, 3, 5))
    d_hole = sd_circle(s.xx, s.yy, 7.0, 12.0, 2.2)
    shape = np.maximum(d, -d_hole)
    s.alpha = cover(shape)
    s.height = bevel(-shape, 1.6, 1.2)
    p.paint(s, hexc("#8A8A88"), 82, wear=0.7, variation=0.7)
    p.grime(s, 83, amount=0.7, dirt=hexc("#121212"))
    return s.render(), dict(slice=sl)


def input_field(focus=False, seed=91):
    w, h, sl = 128, 40, (12, 12, 12, 12)
    s = Surf(w, h, seed, period=_band_period(w, h, sl, "x"))
    d_out = sd_box(s.xx, s.yy, 0, 0, w, h, chamfer=(3, 3, 3, 3))
    s.alpha = cover(d_out)
    d_f = sd_box(s.xx, s.yy, 3.5, 3.5, w - 3.5, h - 3.5, radius=2.0)
    floor = -0.9
    s.height = np.minimum(bevel(-d_out, 1.2, 1.2), floor + (1.2 - floor) * np.clip(1 + d_f / 1.2, 0, 1))
    field = cover(d_f + 1.2)
    p.paint(s, p.GUNMETAL_DARK, 92, mask=s.alpha * (1 - field), wear=0.4)
    p.flat_material(s, hexc("#0D0F0E"), field, 0.75, salt=93, grain=0.15)
    s.ao *= 1 - 0.35 * np.exp(-np.maximum(-d_f - 1.2, 0) / 3.0) * field
    p.grime(s, 94, amount=0.7)
    if focus:
        lit = cover(np.abs(d_f + 0.6) - 0.5)
        p.emit(s, p.AMBER, lit, 1.3, spill_field=np.abs(d_f + 0.6), spill=0.45, spill_len=2.4)
    return s.render(), dict(slice=sl)


def corner_bracket(seed=101):
    w = h = 32
    s = Surf(w, h, seed)
    arm_h = sd_box(s.xx, s.yy, 0.5, 0.5, 30.5, 8.5, chamfer=(3, 0, 4, 0))
    arm_v = sd_box(s.xx, s.yy, 0.5, 0.5, 8.5, 30.5, chamfer=(3, 0, 4, 0))
    block = sd_box(s.xx, s.yy, 0.5, 0.5, 15, 15, chamfer=(3, 0, 6, 0))
    d = np.minimum(np.minimum(arm_h, arm_v), block)
    s.alpha = cover(d)
    s.height = bevel(-d, 1.6, 1.6)
    p.paint(s, p.OLIVE_PLATE, 102, wear=1.2)
    p.screw(s, 7.3, 7.3, 3.0, 103)
    p.rust(s, [(7.3, 7.3, 3.0, 6.0, None)], 104, amount=0.8)
    p.grime(s, 105)
    rgba = s.render()
    return halo(rgba, 1.2, 0.4), dict(slice=None)


def halo(rgba, radius, strength):
    """在形状外加一圈对称的接触暗影（镜像使用时方向不出错）。"""
    from ui_kit_core import blur
    a = rgba[..., 3].astype(np.float32) / 255
    hal = np.clip(blur(a, radius) * 1.6, 0, 1) * strength
    out_a = a + hal * (1 - a)
    rgb = rgba[..., :3].astype(np.float32)
    dark = np.array([10, 10, 9], np.float32)
    mix = np.where(out_a[..., None] > 0, (rgb * a[..., None] + dark * (hal * (1 - a))[..., None])
                   / np.maximum(out_a, 1e-4)[..., None], rgb)
    out = np.dstack([mix, out_a * 255])
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)
