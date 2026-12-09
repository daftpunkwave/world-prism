"""泊星者残轨场：断轨（alien-rail-segment）——轨道电梯攀爬器导轨梁的一段，断成两截。

核心职责：截面 1.6 × 1.2 米的精密导轨梁（倒角外形；两侧深导向槽、槽底深色磁轨嵌条；顶面中央凹槽里一节节深色
          磁性嵌块，每 0.6 米留一道浅色间隙；每 1.8 米一道模块接缝；顶面外缘一排标尺刻度，1.8 米处为长刻度）；
          长段（13.2 米）平架在两层六角合金垫木上，短段（9.6 米）的断头折叠压在长段断头上、另一端落在低垫木上，
          两个断头参差撕裂、露出中空内腔与炸开的导管/光纤；两个远端是泊星者整齐的平切口（深色切面），长段上已划好
          下一刀的切割线并挂编号牌；切下的一节 1.8 米轨段放在 −Y 侧垫木上；一侧导槽里还残存一小段暗淡冷光。
交互契约：rail_segment() 返回 (obj, attachments)；挂点 socket.work.0（断口旁 −Y 侧地面）。三个槽：hull / alloy / light。
约束与禁忌：不用锈蚀/油漆材质；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_alien_c_kit as ck
import frontier_kit as ft
import kit_hd as hd

KEY = "alien-rail-segment"
H = 1.2
LEN_A, LEN_B = 13.2, 9.6
CRIB = 0.26

# 截面（y, z），z 以梁高中心为 0；逆时针。边序号见 _SLOTS。
PROFILE = [(-0.62, -0.6), (0.62, -0.6), (0.8, -0.42), (0.8, -0.12), (0.6, -0.08), (0.6, 0.08), (0.8, 0.12), (0.8, 0.36),
           (0.56, 0.6), (0.25, 0.6), (0.25, 0.54), (-0.25, 0.54), (-0.25, 0.6), (-0.56, 0.6), (-0.8, 0.36), (-0.8, 0.12),
           (-0.6, 0.08), (-0.6, -0.08), (-0.8, -0.12), (-0.8, -0.42)]
# 每条边：h=浅色壳、a=深色（底面、导向槽、凹槽侧壁）、i=顶面磁性嵌块（间隙处浅色）、g=正面（−Y）导槽底（可残存冷光）
EDGE = "ahhaaahhhaiahhhagahh"


def _stations(length: float, start: str, end: str):
    """站位 [(x, 缩放, 段类型)]：每 0.6 米一道嵌块间隙（gap），每 1.8 米加一道模块接缝（缩 1.5%）；
    break 端为参差撕口 + 0.35 米深中空内腔（段类型 end）。"""
    st = []
    if start == "break":
        st += [(0.35, 0.82, "end"), (0.0, 0.82, "end")]
    st.append((0.0, 1.0, "ins"))
    k = 1
    while 0.6 * k < length - 0.1:
        x = 0.6 * k
        if k % 3 == 0:
            st += [(x - 0.05, 1.0, "joint"), (x, 0.985, "joint"), (x + 0.05, 1.0, "ins")]
        else:
            st += [(x - 0.05, 1.0, "gap"), (x + 0.05, 1.0, "ins")]
        k += 1
    st.append((length, 1.0, "end"))
    if end == "break":
        st += [(length, 0.82, "end"), (length - 0.35, 0.82, "end")]
    return st


def _rail(p, m: Matrix, length: float, start: str, end: str, rng: random.Random, lit=()):
    """一段导轨梁（局部 x 0..length，底面 z=0）；break 端参差撕裂、cut 端平切深色切面。返回断端内腔中心（局部）。"""
    st = _stations(length, start, end)
    prof = [(y, z) for y, z in PROFILE]
    jag0 = [rng.uniform(-0.05, 0.4) for _ in prof]
    jag1 = [rng.uniform(-0.4, 0.05) for _ in prof]
    n0 = 2 if start == "break" else 0
    n1 = len(st) - (3 if end == "break" else 1)

    def warp(i, j, q):
        dx = 0.0
        if start == "break" and i <= n0:
            dx = jag0[j]
        if end == "break" and i >= n1:
            dx = jag1[j]
        return Vector((q.x + dx, q.y, q.z + H / 2))

    def slot_of(i, j):
        kind, e = st[i][2], EDGE[j]
        if kind == "end" or e == "a":
            return p.roof
        if e == "i":
            return p.wall if kind in ("gap", "joint") else p.roof
        if kind == "joint":
            return p.roof   # 1.8 米模块接缝：一圈深色窄环（大刻度）
        if e == "g":
            return p.glow if any(a <= st[i][0] < b for a, b in lit) and kind == "ins" else p.roof
        return p.wall

    ck.beam(p, m, [(x, k) for x, k, _ in st], prof, slot_of, caps=(p.roof, p.roof), warp=warp)
    # 顶面外缘标尺刻度：0.6 米一道短刻度，1.8 米一道长刻度。
    k = 2 if start == "break" else 1
    while 0.6 * k < length - (0.6 if end == "break" else 0.3):
        major = k % 3 == 0
        w = 0.26 if major else 0.12
        hd.oblock(p, m, (0.6 * k + 0.12, 0.54 - w / 2, H + 0.002), (0.05 if major else 0.03, w, 0.014), p.roof, facet=True)
        k += 1
    if end == "break":
        return Vector((length - 0.4, 0.0, H / 2))
    if start == "break":
        return Vector((0.4, 0.0, H / 2))
    return None


def _conduits(p, origin: Vector, direction: Vector, rng: random.Random, count: int = 6, droop: float = 0.5):
    """断口内腔伸出的导管束：粗细不一、长短参差、向外弯并下垂；外加一簇细光纤。"""
    d = direction.normalized()
    side = d.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(d).normalized()
    for k in range(count):
        a = 2 * math.pi * k / count + rng.uniform(-0.3, 0.3)
        off = side * (math.cos(a) * 0.3) + up * (math.sin(a) * 0.22)
        n = rng.uniform(0.5, 1.3)
        q0 = origin - d * 0.3 + off
        q1 = origin + d * (n * 0.5) + off * 1.4
        q2 = origin + d * n + off * 2.2 - Vector((0, 0, droop * n))
        ft.sweep(p, ft.curve([q0, q1, q2], 3), rng.uniform(0.035, 0.07), p.roof if k % 3 else p.wall, 6, soft=True)
    ck.fibre_fan(p, origin + d * 0.05, d, 10, rng, p.wall, length=(0.4, 0.9))


def rail_segment():
    """断轨：长段平架在垫木上、短段折压在长段断头上并落在低垫木上；断口导管外露；切下的一节放在一旁。"""
    rng = random.Random(7741)
    p = ck.new_piece(KEY, ground=False)
    x0 = -11.6
    # 长段：三垛两层垫木。
    for x in (-10.2, -5.4, -0.6):
        ck.crib(p, (x, 0.0, 0.0), 0.0, 2, p.roof, length=1.6, bar=CRIB, end_slot=p.wall)
    ma = Matrix.Translation((x0, 0.0, 2 * CRIB))
    hole_a = _rail(p, ma, LEN_A, "cut", "break", rng, lit=((4.2, 5.4), (8.4, 9.0)))
    end_a = x0 + LEN_A
    top_a = 2 * CRIB + H
    # 正面上倒角里残存的暗淡状态灯条（两段亮、一段已熄成深色）。
    cm = ma @ ck.frame((0.0, -0.68, 1.08), (1, 0, 0), (0.0, 0.707, 0.707))
    for xa, xb, slot in ((3.7, 4.8, p.glow), (4.9, 5.4, p.roof), (5.5, 6.6, p.glow)):
        hd.oblock(p, cm, ((xa + xb) / 2, 0.0, 0.004), (xb - xa, 0.07, 0.016), slot, facet=True)
    # 短段：断头搭在长段断头顶边上，另一端落在单层垫木上。
    yaw = math.radians(11.0)
    c, xf = 1.15, LEN_B - 0.6      # 短段底线：距断头 c 处压在长段顶面、xf 处落在单层垫木上
    sin_t = (top_a - CRIB) / (xf - c)
    tau = math.asin(sin_t)
    d = Vector((math.cos(tau) * math.cos(yaw), math.cos(tau) * math.sin(yaw), -sin_t))
    origin = Vector((end_a - 0.45, 0.1, top_a)) - d * c
    mb = ck.frame(origin, d, (-math.sin(yaw), math.cos(yaw), 0.0))
    hole_b = _rail(p, mb, LEN_B, "break", "cut", rng)
    far = mb @ Vector((xf, 0.0, 0.0))
    ck.crib(p, (far.x, far.y, 0.0), yaw + math.pi / 2, 1, p.roof, length=1.6, bar=CRIB, end_slot=p.wall)
    # 断口导管：长段的向外下垂到地，短段的从高处垂落搭在长段上。
    _conduits(p, ma @ hole_a, Vector((1, 0, 0)), rng, 7, droop=0.7)
    _conduits(p, mb @ hole_b, -d, rng, 6, droop=0.6)
    # 泊星者拆解痕迹：长段近远端已划好下一刀切割线 + 编号牌；切下的一节 1.8 米轨段在 −Y 侧垫木上。
    for xs in (1.8, 3.6):
        ck.cut_line(p, ma @ Matrix.Translation((xs, 0.0, H)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), 1.3)
    ck.tag(p, ma @ Matrix.Translation((0.5, -0.81, H * 0.78)))
    cx, cy = -4.6, -2.5
    ck.crib(p, (cx, cy, 0.0), 0.06, 2, p.roof, length=1.5, bar=CRIB, end_slot=p.wall)
    mc = Matrix.Translation((cx - 0.9, cy, 2 * CRIB)) @ Matrix.Rotation(0.06, 4, "Z")
    _rail(p, mc, 1.8, "cut", "cut", rng)
    ck.tag(p, mc @ Matrix.Translation((0.9, -0.81, H * 0.75)), ticks=2)
    ck.facet_all_small(p)
    brk = Vector((end_a, -2.2, 0.0))
    p.socket("socket.work.0", brk)
    ck.recenter(p)
    return hd.finish_hd(p, rust_height=0.4)
