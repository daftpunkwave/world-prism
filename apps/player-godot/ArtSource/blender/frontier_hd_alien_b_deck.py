"""泊星者锚区地面甲板（alien-deck）与锚桩能源塔（alien-pylon）。

核心职责：甲板=对边 12.0 米的正六边形合金甲板（顶点在 +X，平边朝 ±Y），顶面 z=0.25 平整可走；深色合金底座与倒角边框，
          顶面按同心六边形分成 25 块浅色复合板（中心 6 块三角、中环 6 块梯形、外环 18 块），板缝即深色刻度线；
          边框上一圈 0.6 米节距的浅色刻度（每 1.8 米一道长刻度），几处内嵌冷光点/线与一块检修口；裙边埋到 −0.9 米。
          锚桩=六边形双层基座 + 三片浅色撑鳍 + 渐细倒角六棱深色合金塔身（浅色刻度环、三条竖向冷光线）+ 发射尖；
          上部三道冷光环与辐条、轴套为独立子对象 Rotor（原点在塔轴 (0,0,0)），引擎绕竖轴慢转；基座三处线缆插座与入地电缆。
交互契约：甲板拼铺时中心距 12.0 米（平边对平边，邻接方向 ±Y 与 ±60°）；可按 60° 整数倍旋转制造变化；顶面以上不超过 0.3 米。
          锚桩挂点 socket.glow.0（发射尖）；Rotor 为主体子节点。
约束与禁忌：甲板不放任何高于 0.3 米的东西；冷光只在灯点、光线、光环与发射尖；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_core_parts import facet_small_boxes

DECK_R = 12.0 / math.sqrt(3.0)
DECK_TOP = 0.25
RIM = 0.38
SEAM = 0.03
IDENTITY_MATRIX = Matrix()


def _ccw(poly):
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    return list(poly) if area > 0 else list(reversed(poly))


def _hexdir(k: int, t: float = 0.0) -> Vector:
    a, b = k * math.pi / 3, (k + 1) * math.pi / 3
    return Vector((math.cos(a), math.sin(a))).lerp(Vector((math.cos(b), math.sin(b))), t)


def _panels(ri: float):
    """顶面分板：中心 6 三角、中环每扇区 2 块、外环每扇区 3 块；返回 [(polygon, 扇区, 环)]（环 1/2 中环，3..5 外环）。"""
    f1, f2 = 0.3 * ri, 0.64 * ri
    out = []
    for k in range(6):
        out.append(([(0.0, 0.0), tuple(_hexdir(k) * f1), tuple(_hexdir(k + 1) * f1)], k, 0))
        for s in range(2):
            t0, t1 = s / 2, (s + 1) / 2
            out.append(([tuple(_hexdir(k, t0) * f1), tuple(_hexdir(k, t1) * f1), tuple(_hexdir(k, t1) * f2), tuple(_hexdir(k, t0) * f2)],
                        k, 1 + s))
        for s in range(3):
            t0, t1 = s / 3, (s + 1) / 3
            out.append(([tuple(_hexdir(k, t0) * f2), tuple(_hexdir(k, t1) * f2), tuple(_hexdir(k, t1) * ri), tuple(_hexdir(k, t0) * ri)],
                        k, 3 + s))
    return out


def deck():
    """六边形甲板：深色底座/边框 + 25 块浅色面板（板缝 6 厘米）+ 边框刻度 + 冷光点/线 + 检修口。"""
    p = ak.new_piece("alien-deck")
    r = DECK_R
    ri = r - RIM
    prof = [(0.0, -0.9), (r - 0.3, -0.9), (r - 0.02, -0.4), (r, 0.17), (r - 0.08, DECK_TOP), (ri, DECK_TOP), (ri, DECK_TOP - 0.03),
            (0.0, DECK_TOP - 0.03)]
    ft.lathe(p, prof, p.roof, 6, soft=False)
    hatch_sector = 2
    for poly, k, ring in _panels(ri):
        poly = ak.inset_polygon(_ccw(poly), SEAM)
        if ring == 0:
            # 中心六块三角用深色合金：拼铺后每块甲板中心一枚深色六边形“徽记”，六角各一颗冷光点。
            ak.plate(p, poly, DECK_TOP - 0.04, DECK_TOP - 0.004, p.roof)
            continue
        if ring == 2 and k == hatch_sector:
            ak.plate(p, poly, DECK_TOP - 0.04, DECK_TOP - 0.005, p.roof)
            lid = ak.inset_polygon(poly, 0.22)
            ak.plate(p, lid, DECK_TOP - 0.04, DECK_TOP, p.wall, chamfer=0.01)
            c = sum((Vector(q) for q in lid), Vector((0.0, 0.0))) / len(lid)
            d = (Vector(lid[1]) - Vector(lid[0])).normalized()
            for s in (-1, 1):
                q = c + d * s * 0.55
                hd.oblock(p, Matrix.Translation((q.x, q.y, DECK_TOP)) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z"), (0, 0, 0),
                          (0.36, 0.08, 0.012), p.roof, facet=True)
            ak.light_dot(p, (c.x - d.y * 0.45, c.y + d.x * 0.45, DECK_TOP + 0.001), (0, 0, 1), 0.06)
            continue
        ak.plate(p, poly, DECK_TOP - 0.04, DECK_TOP, p.wall)
    # 冷光点：中心六边形的六个角（板缝交点）；冷光线：+X/−X 两条外环径向板缝。
    for k in range(6):
        q = _hexdir(k) * 0.3 * ri
        ft.lathe(p, [(0.0, DECK_TOP - 0.04), (0.17, DECK_TOP - 0.04), (0.17, DECK_TOP + 0.002), (0.0, DECK_TOP + 0.002)], p.glow, 6,
                 center=(q.x, q.y, 0.0), soft=False)
    for k in (0, 3):
        a, b = _hexdir(k) * (0.64 * ri + 0.2), _hexdir(k) * (ri - 0.2)
        mid, length = (a + b) / 2, (b - a).length
        hd.oblock(p, Matrix.Translation((mid.x, mid.y, DECK_TOP - 0.02)) @ Matrix.Rotation(k * math.pi / 3, 4, "Z"), (0, 0, 0),
                  (length, 0.05, 0.04), p.glow, facet=True)
    # 边框刻度：每条边 0.6 米节距，中点与 ±1.8 米为长刻度。
    mid_r = r - (RIM + 0.08) / 2
    for k in range(6):
        a, b = _hexdir(k) * mid_r, _hexdir(k + 1) * mid_r
        along = (b - a).normalized()
        inward = Vector((-along.y, along.x))
        centre = (a + b) / 2
        yaw = math.atan2(along.y, along.x)
        for m in range(-5, 6):
            major = m % 3 == 0
            length = 0.2 if major else 0.11
            q = centre + along * (m * ak.PITCH) + inward * ((RIM - 0.08) * math.cos(math.pi / 6) / 2 - length / 2 - 0.03)
            hd.oblock(p, Matrix.Translation((q.x, q.y, DECK_TOP - 0.004)) @ Matrix.Rotation(yaw, 4, "Z"), (0, 0, 0),
                      (0.045 if major else 0.035, length, 0.012), p.wall, facet=True)
    return hd.finish_hd(p, rust_height=0.4)


# ---------------------------------------------------------------------------
# 锚桩
# ---------------------------------------------------------------------------

SHAFT0, SHAFT1 = 0.75, 8.7


def _shaft_r(z: float) -> float:
    return 0.62 - (0.62 - 0.28) * (z - SHAFT0) / (SHAFT1 - SHAFT0)


def _hex_place(s, r, a):
    """倒角六棱截面：角度 a 方向上落在外接圆半径 r 的正六边形边上（顶点在 0°、60°…）。"""
    local = (math.degrees(a) % 60.0) - 30.0
    rr = r * math.cos(math.radians(30.0)) / math.cos(math.radians(local))
    return Vector((rr * math.cos(a), rr * math.sin(a), s))


def _rotor(p, rings):
    """转子：浅色轴套 + 三道冷光环 + 每环三根深色辐条与环上节点；原点在塔轴 (0,0,0)。"""
    q = ak.child_piece(p, "Rotor")
    z0, z1 = 5.95, 8.05
    ft.lathe(q, [(0.43, z0), (0.56, z0), (0.56, z0 + 0.2), (0.47, z1 - 0.15), (0.47, z1), (0.34, z1)], q.wall, 16, loop=True, soft=False)
    for z in (z0 + 0.32, z1 - 0.3):
        ft.lathe(q, [(0.5, z - 0.04), (0.58, z - 0.04), (0.58, z + 0.04), (0.5, z + 0.04)], q.roof, 16, loop=True, soft=False)
    for k, (z, radius) in enumerate(rings):
        ft.lathe(q, [(radius - 0.05, z - 0.09), (radius + 0.05, z - 0.09), (radius + 0.05, z + 0.09), (radius - 0.05, z + 0.09)],
                 q.glow, 48, loop=True, soft=False)
        sleeve = 0.56 - 0.09 * (z - z0) / (z1 - z0)
        for j in range(3):
            a = math.radians(90.0 + 40.0 * k + 120.0 * j)
            d = Vector((math.cos(a), math.sin(a), 0.0))
            ak.rod(q, d * (sleeve - 0.05) + Vector((0, 0, z - 0.2)), d * (radius - 0.03) + Vector((0, 0, z)), 0.025, q.roof, 6)
            node = d * radius + Vector((0, 0, z))
            hd.oblock(q, Matrix.Translation(node) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.16, 0.13, 0.24), q.roof, facet=True)
    rotor, _ = hd.finish_hd(q, rust_height=0.3, detail_threshold=None)
    return rotor


def pylon():
    """锚桩：六边形双层基座 + 三片撑鳍 + 刻度塔身与竖向冷光线 + 发射尖；转子 Rotor 为子对象。"""
    p = ak.new_piece("alien-pylon")
    ak.hex_base(p, (0.0, 0.0), 3.1, -0.6, 0.35, p.roof, 0.1)
    ak.hex_base(p, (0.0, 0.0), 1.9, 0.2, SHAFT0, p.wall, 0.08)
    ports = (270.0, 30.0, 150.0)
    bands = [(a - 4.0, a + 4.0) for a in ports]
    angles = ak.angle_ring(6, bands, 0.0)
    chamfered = []
    for a, inb in angles:
        if abs(a % 60.0) < 1e-6:
            chamfered += [(a - 9.0, inb), (a + 9.0, inb)]
        else:
            chamfered.append((a, inb))
    chamfered = sorted(((a % 360.0, inb) for a, inb in chamfered), key=lambda t: t[0])
    stations = ak.ruler_stations(SHAFT0, 5.75, _shaft_r, origin=SHAFT0, win=(1.3, 5.3), rib_proud=0.045)
    stations += [(SHAFT1, _shaft_r(SHAFT1), False, "hull"), (SHAFT1, 0.0, False, "hull")]
    ak.shell(p, stations, chamfered, _hex_place, slots={"hull": p.roof, "alloy": p.wall}, inset=0.03, soft=False)
    # 轴承肩（固定）：转子轴套坐在上面。
    ft.lathe(p, [(0.0, 5.75), (0.64, 5.75), (0.64, 5.88), (0.6, 5.95), (0.0, 5.95)], p.roof, 12, soft=False)
    # 发射尖：浅色箍 + 渐尖锥 + 冷光透镜段。
    prof = [(0.0, 8.55), (0.42, 8.55), (0.42, 8.85), (0.3, 9.0), (0.24, 9.55), (0.2, 9.6), (0.2, 9.95), (0.14, 10.0), (0.0, 10.75)]
    ft.lathe(p, prof, [p.wall, p.wall, p.wall, p.roof, p.roof, p.glow, p.roof, p.roof], 12, soft=False)
    # 三片撑鳍（朝 90°、210°、330°，与冷光线交错）。
    for a in (90.0, 210.0, 330.0):
        m = Matrix.Rotation(math.radians(a), 4, "Z")
        poly = [(0.3, 0.75), (0.95, 0.75), (0.95, 0.35), (1.42, 0.35), (1.42, 0.55), (0.62, 2.4), (0.45, 3.6), (0.3, 3.6)]
        hd.prism(p, m, poly, -0.06, 0.06, p.wall, facet=False)
        hd.prism(p, m, [(1.0, 0.42), (1.3, 0.42), (1.3, 0.52), (0.95, 1.15), (0.9, 1.05)], -0.075, 0.075, p.roof)
    # 线缆插座：基座顶面三只合金插座 + 冷光圈 + 电缆越过基座边缘入地。
    for a in ports:
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0))
        q = d * 1.18
        ft.lathe(p, [(0.0, 0.3), (0.25, 0.3), (0.25, 0.56), (0.19, 0.64), (0.0, 0.64)], p.roof, 6, center=(q.x, q.y, 0.0),
                 soft=False)
        ak.light_dot(p, q + Vector((0, 0, 0.645)), (0, 0, 1), 0.11, 0.02, 6)
        ak.conduit(p, [q + d * 0.1 + Vector((0, 0, 0.45)), d * 1.6 + Vector((0, 0, 0.45)), d * 1.78 + Vector((0, 0, 0.28)),
                       d * 1.95 + Vector((0, 0, -0.05)), d * 2.0 + Vector((0, 0, -0.35))], 0.075, p.roof)
    facet_small_boxes(p)
    p.socket("socket.glow.0", (0.0, 0.0, 9.8))
    obj, attachments = hd.finish_hd(p, rust_height=0.8, hard_angle=25.0)
    rotor = _rotor(p, [(6.3, 1.8), (7.05, 1.45), (7.75, 1.1)])
    rotor.parent = obj
    return obj, attachments + [rotor]
