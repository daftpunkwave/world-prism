"""角色装配套件：把身体、头面、四肢与常用服装层组合成可复用的“穿着人形”。

核心职责：定义角色记录 `Character`（身份、体型、动画个性、装配函数），并提供头面（含唇色、印痕）、
          颈、双手、裤腿+裤裆、靴、常用外套层与衣袖的组合函数，供名册模块逐角色调用。
交互契约：装配函数签名 `assemble(b, body) -> dict`，返回 {"bones": 追加骨骼, "hem_z": 衣摆高度,
          "sockets": {名称: (骨名, 位置)}}；颜色参数一律为线性 RGB（由 `c()` 从 sRGB 十六进制转换）。
约束与禁忌：同一角色的服装层由内到外逐层加厚，外层偏移必须大于内层；不在这里放角色专属道具。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from mathutils import Vector

from chr_body import Body, BodySpec, Head, hand, neck
from chr_clothing import boot, coat, ring_patch, shell, sleeve, trouser_leg
from chr_mesh import Builder, hex_lin, mix, shade, smoothstep

HALF_PI = math.pi / 2


def c(code: str) -> tuple:
    return hex_lin(code)


@dataclass
class Character:
    char_id: str
    agent_id: str
    display_name: str
    faction: str
    role: str
    spec: BodySpec
    assemble: Callable
    style: dict = field(default_factory=dict)
    materials: dict = field(default_factory=dict)


def crowd(cid: str, name: str, faction: str, role: str, spec: BodySpec, fn: Callable, species: str = "human",
          **style) -> Character:
    """群众原型记录：默认右手手势；species（human/fauna/flora/alien）写进 style，供动画风格与 model.json 使用。"""
    style.setdefault("gesture_arm", "R")
    style["species"] = species
    return Character(cid, None, name, faction, role, spec, fn, style=style)


def face_tint(head: Head, skin, lip=None, marks: Callable | None = None):
    lip = lip if lip is not None else mix(skin, (0.35, 0.12, 0.1), 0.35)
    cheek = mix(skin, (0.45, 0.16, 0.12), 0.12)
    hs = head.hs

    def t(u, v, ctr):
        p = (ctr - head.c) / hs
        if marks is not None:
            m = marks(p)
            if m is not None:
                return m
        if p.y < -0.05 and abs(p.x) < 0.021 and -0.097 < p.z < -0.077:
            return lip
        if p.y < -0.04 and 0.03 < abs(p.x) < 0.06 and -0.055 < p.z < -0.025:
            return cheek
        return skin
    return t


def figure(b: Builder, body: Body, skin, iris, brow, lip=None, marks=None, ears: bool = True, nose: float = 1.0,
           sclera=None, eye_slot: str = "skin", all_iris: bool = False, neck_tint=None, jaw: float = 1.0,
           skull_back: float = 0.0, eye_radius: float = 0.0118, brow_gap: int = 0, head_res=(34, 26)) -> Head:
    head = Head(body, skull_back=skull_back, nose=nose, jaw=jaw, fem=body.spec.sex == "f")
    head.mesh(b, face_tint(head, skin, lip, marks), cols=head_res[0], rows=head_res[1])
    lid = shade(skin, 0.62)
    head.eyes(b, sclera or c("B4AEA2"), iris, c("161412"), slot=eye_slot, all_iris=all_iris, lid=lid,
              radius=eye_radius)
    if ears:
        head.ears(b, shade(skin, 0.97))
    head.brows(b, brow, gap_side=brow_gap)
    neck(b, body, neck_tint or skin)
    return head


def hands(b: Builder, body: Body, skin, glove=None, glove_thick: float = 0.0035, curl=(0.3, 0.3), finger_tint=None,
          short_finger=(-1, -1), back_tint=None, scale: float = 1.0, finger_res=(6, 7)) -> dict:
    # 逐侧参数用 list 表示（[左, 右]），颜色本身是 tuple，二者据此区分
    out = {}
    for i, s in enumerate(("L", "R")):
        g = glove[i] if isinstance(glove, list) else glove
        slot = "gear" if g is not None else "skin"
        ft = finger_tint[i] if isinstance(finger_tint, list) else finger_tint
        out[s] = hand(b, body, s, slot, g if g is not None else skin, curl=curl[i], glove=glove_thick if g else 0.0,
                      finger_tint=ft, short_finger=short_finger[i], back_tint=back_tint, scale=scale,
                      finger_res=finger_res)
    return out


def legs(b: Builder, body: Body, trousers, boots, sole, off: float = 0.012, boot_h: float = 0.15,
         tuck: bool = True, flare: float = 0.0, knee_patch=None, boot_r: float = 0.058, wraps=None,
         res=(14, 18, 16, 26, 10)) -> dict:
    """res = (裤腿环向段数, 裤腿轴向采样, 靴底环段数, 裤裆列数, 裤裆行数)；群众版本传入更低的值。"""
    leg_seg, leg_samples, boot_ring, crotch_cols, crotch_rows = res
    k = body.spec.height / 1.75
    rows = {}
    shaft = boot_r * k * body.spec.limb
    for s in ("L", "R"):
        zb = body.joints[f"ankle.{s}"].z + (boot_h * k - 0.04 if tuck else 0.05)
        rows[s] = trouser_leg(b, body, s, off, trousers, z_bottom=zb, flare=flare, fold=not tuck,
                              end_r=shaft * 0.94 - 0.004 if tuck else None, segments=leg_seg, samples=leg_samples)
        boot(b, body, s, boots, sole, shaft_h=boot_h, shaft_r=boot_r, wraps=wraps, ring=boot_ring)
        if knee_patch is not None:
            n = len(rows[s])
            ki = int(n * 0.55)
            seg = len(rows[s][0])
            ring_patch(b, rows[s], ki - 2, ki + 2, seg // 4 - 2, seg // 4 + 2, 0.004, knee_patch,
                       ("leg", s))
    shell(b, body, body.z_waist + 0.02, body.z_crotch - 0.035, off + 0.004, trousers, drape=0.3, fold=0,
          cap_top=False, rows=crotch_rows, cols=crotch_cols)
    return rows


def arms(b: Builder, body: Body, tint, off: float, cuff=None, taper: float = 1.0, end_extra: float = 0.012,
         res=(14, 16)) -> dict:
    return {s: sleeve(b, body, s, off, tint, cuff=cuff, taper=taper, end_extra=end_extra, segments=res[0],
                      samples=res[1]) for s in ("L", "R")}


def coat_overlap(body: Body, v_open: float = 0.05, closed: float = 0.03, split: float = 0.0, v_depth: float = 0.03,
                 split_from: float | None = None):
    """返回 z->叠门量：领口 V 形开口、胸腹叠门、下摆开衩。"""
    z_v = body.z_chest + v_depth
    z_split = split_from if split_from is not None else body.z_hipj

    def ov(z):
        if z > z_v:
            return -v_open * smoothstep(z_v, body.z_neck + 0.03, z) + closed * (1 - smoothstep(z_v, z_v + 0.04, z))
        if z < z_split:
            return closed - (closed + split) * smoothstep(z_split, z_split - 0.25, z)
        return closed
    return ov


def stain(base, stain_col, z_lo: float, z_hi: float, freq: float = 37.0, density: float = 0.35):
    """按位置散布的斑块污渍（墨水、碘酒、油污），返回 tint 函数。"""
    def t(u, v, ctr):
        if z_lo < ctr.z < z_hi:
            n = math.sin(ctr.x * freq * 1.7 + ctr.z * freq) * math.sin(ctr.y * freq * 2.3 - ctr.z * freq * 0.7)
            if n > 1 - density:
                return stain_col
        return base(u, v, ctr) if callable(base) else base
    return t


def worn(base, amount: float = 0.12):
    """布料磨旧：下摆与边缘略深、局部轻微色差，保持低饱和。"""
    def t(u, v, ctr):
        col = base(u, v, ctr) if callable(base) else base
        grime = 1 - amount * (1 - smoothstep(0.1, 0.9, ctr.z))
        var = 1 + 0.04 * math.sin(ctr.x * 23 + ctr.z * 17) * math.sin(ctr.y * 19 - ctr.z * 11)
        return shade(col, grime * var)
    return t


def sockets(body: Body, hand_pts: dict, back_off: float = 0.15) -> dict:
    j = body.joints
    k = body.spec.height / 1.75
    return {
        "socket.hand.L": ("hand.L", hand_pts["L"]),
        "socket.hand.R": ("hand.R", hand_pts["R"]),
        "socket.head": ("head", Vector((0, 0, body.z_crown + 0.01))),
        "socket.back": ("chest", Vector((0, back_off * k, body.z_chest + 0.02))),
    }


HUG = dict(abduct=6.0, forward=34.0, elbow=82.0, yaw=62.0, wrist=8.0, palm=(0.0, 1.0, 0.2), auto_clear=False)
TUCK = dict(abduct=17.0, forward=-3.0, elbow=22.0, yaw=0.0, wrist=5.0)
REST_FWD = dict(abduct=11.0, forward=10.0, elbow=30.0, yaw=8.0, wrist=6.0)
