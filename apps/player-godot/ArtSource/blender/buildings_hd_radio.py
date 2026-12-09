"""广播站（HD）：混凝土发射机房 + 25 米格构铁塔——伊诺每天在这里对全城喊话。

核心职责：拼装 bld.radio-station.t1.lod0（2×1 格，≤ 14.5×6.5 米，预算 2.5 万面，塔高 22–26 米）。
          机房为平顶混凝土小屋（勒脚、带滴水的女儿墙、钢门与混凝土门罩、门灯、加栅小窗、散热百叶、屋面检修口与排风帽、
          角上短桅挂两只号筒喇叭）；西侧铁皮披棚里是带散热器、飞轮与排气管的柴油发电机和两只油桶；
          东侧四腿收分格构塔（混凝土墩、两层带护栏的休息平台、正面带护笼的爬梯、两组号筒喇叭、横担与长线天线、
          顶部笼形天线与两根鞭天线、避雷针与警示灯），机房与塔之间是梯式电缆桥架与绝缘子穿墙入线，
          塔脚围一圈护栏，四根拉线全部锚在占地之内。
交互契约：radio_station() 返回 kit_hd.finish_hd 的 (对象, 挂点)；材质槽 wall=混凝土（机房、墩、锚块、瓷绝缘子）、
          roof=深色钢板（铁塔、平台、披棚、发电机、桥架）、trim=铜（号筒、天线、电缆与线管，带铜绿）；
          挂点 socket.door（机房门前地面）、socket.smoke.0（发电机排气口）；警示灯镜片与门灯灯泡标记为玻璃。
约束与禁忌：拉线锚点不出 ±7.25 / ±3.25 米；不写文字（门边铭牌为空白）；几何 z ≥ 0；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_core_parts as parts
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from kit_architecture import Opening

HX0, HX1, HY0, HY1 = -5.6, -0.6, -1.9, 2.0
HCX, HCY, HW, HD = (HX0 + HX1) / 2, (HY0 + HY1) / 2, HX1 - HX0, HY1 - HY0
ZP, HH = 0.4, 3.2
ZR = ZP + HH
TX, TY, Z0, Z1, R0, R1 = 3.5, 0.0, 0.6, 23.0, 2.0, 0.45
MAST = (HX1 - 0.4, HY0 + 0.4)


def _half(z: float) -> float:
    """塔身在高度 z 处的面半宽（四腿 45° 布置）。"""
    return (R0 + (R1 - R0) * (z - Z0) / (Z1 - Z0)) * math.sqrt(0.5)


def radio_station():
    names = hd.materials("radio-station", ("wall", "trim.architecture.concrete", (0.62, 0.62, 0.6), 2.5),
                         ("roof", "trim.metal.dark-plates", (0.5, 0.52, 0.55), 2.0, 1.0),
                         ("trim", "trim.metal.copper", (0.55, 0.68, 0.6), 1.5, 1.0, {"patina": 0.5}))
    p = hd.new_piece("bld.radio-station.t1.lod0", names)
    rng = random.Random(73)
    _hut(p)
    _generator(p, rng)
    _tower(p)
    _antenna_top(p)
    _horns(p)
    _cables(p)
    _fence_and_guys(p)
    p.socket("socket.door", (HX0 + 1.2, HY0 - 1.0, 0.0))
    parts.facet_small_boxes(p)
    return hd.finish_hd(p)


# ---------------------------------------------------------------------------
# 发射机房
# ---------------------------------------------------------------------------

def _hut(p):
    corners = [(HX0, HY0), (HX1, HY0), (HX1, HY1), (HX0, HY1)]
    ops = [[Opening(1.2, 1.0, 0.0, 2.2, "door"), Opening(2.75, 1.0, 1.1, 1.0), Opening(4.2, 0.8, 1.7, 0.8, "vent")],
           [Opening(2.8, 1.0, 1.5, 1.0, "vent")],
           [Opening(1.5, 1.0, 1.1, 1.0), Opening(3.6, 0.8, 1.7, 0.8, "vent")],
           [Opening(2.0, 0.9, 0.0, 2.1, "door")]]
    with parts.slots_as(p, trim=p.roof):
        for i in range(4):
            kit.wall_segment(p, corners[i], corners[(i + 1) % 4], ZP, HH, 0.3, ops[i])
    outline = hd.outline_rect(HW, HD, (HCX, HCY))
    parts.box(p, (HCX, HCY, ZP + 0.05), (HW - 0.4, HD - 0.4, 0.1), p.wall, facet=True)
    hd.band(p, outline, hd.plinth_profile(ZP + 0.05, 0.1), p.wall)
    parts.box(p, (HCX, HCY, ZR + 0.1), (HW, HD, 0.2), p.wall)
    hd.band(p, outline, [(-0.25, 0.0), (0.04, 0.0), (0.04, 0.42), (0.1, 0.42), (0.1, 0.52), (-0.3, 0.52), (-0.3, 0.42), (-0.25, 0.42)],
            p.wall, z=ZR)
    m_front = hd.wall_frame((HX0, HY0), (HX1, HY0))
    # 门罩、门灯、空白铭牌、窗栅；前墙一根铜线管从屋面下到门边接线盒。
    hd.oblock(p, m_front, (1.2, 0.42, ZP + 2.5), (1.7, 0.84, 0.12), p.wall)
    for dx in (-0.7, 0.7):
        parts.beam(p, m_front @ Vector((1.2 + dx, 0.02, ZP + 2.1)), m_front @ Vector((1.2 + dx, 0.7, ZP + 2.44)), 0.06, 0.08, p.roof, facet=True)
    fx.wall_lamp(p, m_front, 1.2, ZP + 2.95, p.roof, 0.5)
    fx.sign_blank(p, m_front, 2.0, ZP + 1.55, 0.42, 0.32, p.roof, p.trim, 0.03)
    for k in range(5):
        x = 2.75 - 0.4 + 0.2 * k
        ft.tube(p, m_front @ Vector((x, 0.06, ZP + 1.1)), m_front @ Vector((x, 0.06, ZP + 2.1)), 0.014, p.roof, 5, soft=False)
    ft.sweep(p, ft.curve([m_front @ Vector((3.55, 0.07, ZR + 0.3)), m_front @ Vector((3.55, 0.07, ZR - 0.3)),
                          m_front @ Vector((3.55, 0.07, ZP + 1.0))], 3), 0.03, p.trim, 6)
    hd.oblock(p, m_front, (3.55, 0.08, ZP + 0.75), (0.3, 0.1, 0.36), p.roof)
    # 屋面：检修口、排风帽、后角泄水口与落水管。
    parts.box(p, (HCX - 1.2, HCY + 0.6, ZR + 0.38), (0.9, 0.9, 0.36), p.wall)
    parts.box(p, (HCX - 1.2, HCY + 0.6, ZR + 0.6), (1.0, 1.0, 0.07), p.roof)
    ft.lathe(p, [(0.0, 0.0), (0.22, 0.0), (0.22, 0.5), (0.34, 0.55), (0.34, 0.68), (0.0, 0.78)], p.roof, 12,
             center=(HCX + 0.4, HCY + 0.9, ZR + 0.2), soft=True)
    fx.downpipe(p, (HX0 + 0.3, HY1 + 0.28, ZR + 0.1), (HX0 + 0.3, HY1), 0.12, (0, 1), p.roof, 0.05, 0.16)
    parts.box(p, (HX0 + 0.3, HY1 + 0.16, ZR + 0.18), (0.18, 0.3, 0.12), p.roof, facet=True)
    # 后墙配电箱（双门、顶檐）与上下两根线管。
    m_back = hd.wall_frame((HX1, HY1), (HX0, HY1))
    hd.oblock(p, m_back, (2.55, 0.14, ZP + 1.35), (0.9, 0.28, 1.1), p.roof)
    hd.oblock(p, m_back, (2.55, 0.18, ZP + 1.95), (1.0, 0.36, 0.06), p.roof, facet=True)
    for dx in (-0.22, 0.22):
        hd.oblock(p, m_back, (2.55 + dx, 0.29, ZP + 1.35), (0.4, 0.02, 1.0), p.roof, facet=True)
    for dx in (-0.25, 0.25):
        ft.tube(p, m_back @ Vector((2.55 + dx, 0.08, ZP + 2.0)), m_back @ Vector((2.55 + dx, 0.08, ZR + 0.3)), 0.025, p.trim, 6, soft=False)
    # 屋面馈线：长线天线落到角桅后，经两只支柱绝缘子引入屋面穿墙套管。
    for x in (HX1 - 1.3, HX1 - 2.2):
        parts.box(p, (x, HY0 + 0.6, ZR + 0.28), (0.16, 0.16, 0.16), p.wall, facet=True)
        parts.insulator(p, (x, HY0 + 0.6, ZR + 0.36), p.wall, 0.55)
    ft.sweep(p, ft.curve([(HX1 - 0.4, HY0 + 0.4, 7.2), (HX1 - 1.0, HY0 + 0.55, 4.6), (HX1 - 1.3, HY0 + 0.6, ZR + 0.55),
                          (HX1 - 2.2, HY0 + 0.6, ZR + 0.55), (HX1 - 2.5, HY0 + 0.6, ZR + 0.25)], 3), 0.012, p.trim, 4)
    # 角上短桅：两只号筒对着街口与西面，桅顶接长线天线。
    mx, my = MAST
    ft.tube(p, (mx, my, ZR + 0.2), (mx, my, 7.3), 0.06, p.roof, 8, soft=False)
    for z in (ZR + 0.25, 5.5):
        parts.box(p, (mx, my, z), (0.2, 0.2, 0.08), p.roof, facet=True)
    for d in ((0.0, -1.0, -0.22), (-0.75, -0.6, -0.22)):
        dv = Vector(d).normalized()
        parts.horn(p, Vector((mx, my, 6.5)) + Vector((d[0], d[1], 0)).normalized() * 0.28, dv, p.trim, 0.8, 0.32, (mx, my, 6.5))
    parts.insulator(p, (mx, my, 7.3), p.wall, 0.6)


def _generator(p, rng):
    """西侧铁皮披棚：混凝土垫、两根角柱、北/西两面瓦楞墙、单坡瓦楞顶；柴油发电机组与两只油桶。"""
    gx0, gx1, gy0, gy1 = -7.15, HX0, -1.7, 1.9
    gcy = (gy0 + gy1) / 2
    parts.box(p, ((gx0 + gx1) / 2, gcy, 0.08), (gx1 - gx0 + 0.05, gy1 - gy0, 0.16), p.wall)
    zt0, zt1 = 2.95, 2.45
    for y in (gy0 + 0.06, gy1 - 0.06):
        parts.box(p, (gx0 + 0.06, y, (zt1 + 0.16) / 2), (0.1, 0.1, zt1 - 0.16), p.roof, facet=True)
    parts.box(p, (gx0 + 0.06, gcy, zt1 - 0.05), (0.1, gy1 - gy0, 0.12), p.roof, facet=True)
    dk.sheet(p, dk.frame3(((gx0 + gx1) / 2, gy1 - 0.03, 0.16), (1, 0, 0), (0, 0, 1)), gx1 - gx0, zt1 - 0.2, p.roof)
    # 西墙只剩北半两张铁皮（南半被拆去补了别处），发电机从西面也看得见；留一道横撑。
    for k in (2, 3):
        y = gy0 + 0.45 + 0.9 * k
        dk.sheet(p, dk.frame3((gx0 + 0.02, y, 0.16), (0, 1, 0), (0, 0, 1)), 0.92, zt1 - 0.35 + 0.08 * (k % 2), p.roof)
    parts.box(p, (gx0 + 0.06, gy0 + 0.9, 1.2), (0.06, 1.8, 0.08), p.roof, facet=True)
    m = fx.slope_frame((gx0 - 0.05, gcy, zt1 - 0.05), (0, 1, 0), (gx1 - gx0 + 0.05, 0, zt0 - zt1))
    parts.corrugated_roof(p, m, gy1 - gy0 + 0.3, math.hypot(gx1 - gx0 + 0.05, zt0 - zt1), p.roof, rng, 0.9, 1, lift=0.02)
    # 发电机组：钢滑橇、机体、缸盖、散热器、飞轮、立式消声器与穿顶排气管。
    ex, ey = gx0 + 0.55, gcy - 0.35
    for dx in (-0.3, 0.3):
        parts.box(p, (ex + dx, ey, 0.24), (0.1, 1.9, 0.16), p.roof, facet=True)
    parts.box(p, (ex, ey + 0.1, 0.72), (0.6, 1.2, 0.8), p.roof)
    parts.box(p, (ex, ey + 0.2, 1.2), (0.45, 0.9, 0.18), p.roof)
    parts.box(p, (ex, ey - 0.72, 0.78), (0.66, 0.2, 0.9), p.roof)
    for k in range(5):
        parts.box(p, (ex, ey - 0.83, 0.42 + 0.17 * k), (0.56, 0.02, 0.05), p.roof, facet=True)
    ax = dk.axis((ex + 0.36, ey + 0.45, 0.62), (1, 0, 0))
    ft.lathe(p, [(0.0, 0.0), (0.38, 0.0), (0.38, 0.09), (0.0, 0.09)], p.roof, 16, matrix=ax, soft=False)
    qx, qy = ex - 0.3, ey + 0.4
    fx.pipe(p, [(ex - 0.05, qy, 1.3), (ex - 0.05, qy, 1.55), (qx, qy, 1.55), (qx, qy, 3.4)], 0.06, p.roof, flanges=False)
    ft.lathe(p, [(0.0, 0.0), (0.14, 0.0), (0.16, 0.05), (0.16, 0.55), (0.14, 0.6), (0.0, 0.6)], p.roof, 10, center=(qx, qy, 1.8), soft=True)
    ft.lathe(p, [(0.0, 0.0), (0.18, 0.0), (0.0, 0.1)], p.roof, 10, center=(qx, qy, 3.55), soft=False)
    for a in (0.3, 2.4, 4.5):
        ft.tube(p, (qx + math.cos(a) * 0.05, qy + math.sin(a) * 0.05, 3.38), (qx + math.cos(a) * 0.15, qy + math.sin(a) * 0.15, 3.56),
                0.01, p.roof, 4, soft=False)
    p.soot_points.append((qx, qy, 3.5))
    p.socket("socket.smoke.0", (qx, qy, 3.6))
    for x, y in ((gx0 + 0.4, gy1 - 0.42), (gx0 + 0.98, gy1 - 0.38)):
        dk.drum(p, (x, y, 0.16), p.roof, 0.28, 0.85)
    ft.sweep(p, ft.curve([(gx0 + 0.98, gy1 - 0.38, 1.0), (gx0 + 1.0, gy1 - 0.9, 0.75), (ex + 0.1, ey + 0.65, 0.6)], 3), 0.015, p.trim, 5)
    # 机组到机房的电缆：贴地钢槽进西门旁的穿墙套管。
    parts.box(p, ((ex + 0.3 + gx1) / 2, ey + 0.95, 0.2), (gx1 - ex - 0.3, 0.2, 0.08), p.roof, facet=True)
    ft.tube(p, (ex + 0.3, ey + 0.95, 0.26), (gx1 - 0.02, ey + 0.95, 0.26), 0.03, p.trim, 6, soft=False)


# ---------------------------------------------------------------------------
# 铁塔
# ---------------------------------------------------------------------------

def _tower(p):
    for sx in (-1, 1):
        for sy in (-1, 1):
            r = R0 * math.sqrt(0.5)
            dk.frustum(p, (TX + sx * r, TY + sy * r), (0.85, 0.85), (0.55, 0.55), 0.0, Z0, p.wall)
            parts.box(p, (TX + sx * r, TY + sy * r, Z0 + 0.03), (0.4, 0.4, 0.06), p.roof, facet=True)
    fx.lattice(p, (TX, TY), Z0, Z1, R0, R1, p.roof, legs=4, panels=9, leg_radius=0.085, brace_radius=0.03, phase=math.pi / 4)
    for z in (8.6, 16.4):
        h = _half(z) + 0.55
        parts.box(p, (TX, TY, z), (2 * h, 2 * h, 0.06), p.roof)
        for sx in (-1, 1):
            parts.box(p, (TX + sx * (h - 0.03), TY, z + 0.08), (0.04, 2 * h, 0.12), p.roof, facet=True)
            parts.box(p, (TX, TY + sx * (h - 0.03), z + 0.08), (2 * h, 0.04, 0.12), p.roof, facet=True)
            for sy in (-1, 1):
                leg = Vector((TX + sx * _half(z - 0.9), TY + sy * _half(z - 0.9), z - 0.9))
                parts.beam(p, leg, (TX + sx * (h - 0.05), TY + sy * (h - 0.05), z - 0.04), 0.05, 0.05, p.roof, facet=True)
        e = h - 0.05
        parts.rail(p, [(TX - e, TY - e, z + 0.03), (TX + e, TY - e, z + 0.03), (TX + e, TY + e, z + 0.03), (TX - e, TY + e, z + 0.03),
                       (TX - e, TY - e + 0.01, z + 0.03)], p.roof, 1.0, 1.3, 0.02)
    # 西面（朝机房）爬梯，沿塔面收分，带护笼。
    z_a, z_b = Z0, Z1 - 0.4
    a = Vector((TX - _half(z_a) - 0.16, TY, z_a))
    b = Vector((TX - _half(z_b) - 0.16, TY, z_b))
    dk.ladder(p, a, b, (0, 1, 0), p.roof, 0.42, 0.32, 0.018)
    z = 3.0
    while z < z_b - 0.6:
        c = a.lerp(b, (z - z_a) / (z_b - z_a))
        ft.sweep(p, [Vector((c.x - math.sin(t) * 0.42, c.y + math.cos(t) * 0.36, c.z)) for t in (math.radians(d) for d in range(0, 181, 30))],
                 0.013, p.roof, 4, soft=False)
        z += 1.1


def _antenna_top(p):
    """塔顶：中心桅管、笼形天线（两道环 + 八根铜杆）、两根斜鞭天线、横担与绝缘子串、避雷针与警示灯。"""
    ft.tube(p, (TX, TY, Z1 - 0.6), (TX, TY, 25.2), 0.07, p.roof, 8, soft=False)
    for z in (23.5, 24.8):
        dk.ring(p, (TX, TY, z), (0, 0, 1), 0.38, 0.018, p.trim, 16, 4)
        for k in range(4):
            ang = math.pi / 4 + k * math.pi / 2
            ft.tube(p, (TX, TY, z), (TX + math.cos(ang) * 0.38, TY + math.sin(ang) * 0.38, z), 0.014, p.trim, 4, soft=False)
    for k in range(8):
        ang = 2 * math.pi * k / 8
        q = Vector((TX + math.cos(ang) * 0.38, TY + math.sin(ang) * 0.38, 0))
        ft.tube(p, (q.x, q.y, 23.4), (q.x, q.y, 24.9), 0.012, p.trim, 4, soft=False)
    for s in (-1, 1):
        ft.tube(p, (TX + s * 0.2, TY, Z1 - 0.1), (TX + s * 1.0, TY + 0.25, 25.1), 0.016, p.trim, 4, soft=False)
        parts.insulator(p, (TX + s * 0.2, TY, Z1 - 0.3), p.wall, 0.45)
    zc = 21.6
    parts.box(p, (TX, TY, zc), (2.6, 0.1, 0.1), p.roof)
    for s in (-1, 1):
        parts.beam(p, (TX + s * 0.4, TY, zc - 0.8), (TX + s * 1.1, TY, zc - 0.05), 0.05, 0.05, p.roof, facet=True)
        parts.insulator(p, (TX + s * 1.25, TY, zc - 0.04), p.wall, 0.7, (0, 0, -1))
    ft.lathe(p, [(0.0, 0.0), (0.13, 0.0), (0.13, 0.08), (0.09, 0.1), (0.0, 0.1)], p.roof, 10, center=(TX, TY, 25.2), soft=True)
    p.mark_glass(parts.lathe_faces(p, [(0.0, 0.0), (0.1, 0.0), (0.11, 0.14), (0.07, 0.24), (0.0, 0.26)], p.trim, 10, center=(TX, TY, 25.3)))
    ft.lathe(p, [(0.0, 0.0), (0.035, 0.0), (0.012, 0.36), (0.0, 0.38)], p.trim, 6, center=(TX, TY, 25.55), soft=True)


def _horns(p):
    """两组号筒：13.6 米四只从塔角斜向四方（主喊话层，避开西面爬梯），19.6 米三只朝街口、东与北；托架接到塔身安装圈梁。"""
    s = math.sqrt(0.5)
    for z, dirs in ((13.6, ((s, -s), (-s, -s), (s, s), (-s, s))), (19.6, ((0, -1), (1, 0), (0, 1)))):
        h = _half(z)
        e = h + 0.04
        for sx in (-1, 1):
            parts.box(p, (TX + sx * e, TY, z), (0.06, 2 * e + 0.06, 0.1), p.roof, facet=True)
            parts.box(p, (TX, TY + sx * e, z), (2 * e + 0.06, 0.06, 0.1), p.roof, facet=True)
        for dx, dy in dirs:
            d = Vector((dx, dy, 0)).normalized()
            mount = Vector((TX, TY, z)) + d * (e / max(abs(d.x), abs(d.y)))
            parts.horn(p, mount + d * 0.42 - Vector((0, 0, 0.05)), d + Vector((0, 0, -0.22)), p.trim, 0.95, 0.38, mount)


# ---------------------------------------------------------------------------
# 电缆、护栏、拉线
# ---------------------------------------------------------------------------

def _cables(p):
    """机房东墙穿墙入线（套管板 + 三只横置绝缘子）、梯式桥架过院子到塔脚，铜缆管沿塔腿上到两层喇叭与横担；
    塔顶横担到机房角桅的一根长线天线（两端拉线绝缘子）。"""
    y, z = -1.15, 2.7
    x0, x1 = HX1, TX - _half(z) - 0.15
    parts.box(p, (x0 + 0.03, y, z), (0.06, 0.7, 0.55), p.roof)
    for dy in (-0.2, 0.0, 0.2):
        parts.insulator(p, (x0 + 0.06, y + dy, z + 0.05), p.wall, 0.45, (1, 0, 0))
    for dy in (-0.22, 0.22):
        parts.box(p, ((x0 + x1) / 2, y + dy, z - 0.1), (x1 - x0, 0.04, 0.1), p.roof, facet=True)
    n = int((x1 - x0) / 0.3)
    for k in range(n + 1):
        parts.box(p, (x0 + 0.1 + k * (x1 - x0 - 0.2) / n, y, z - 0.13), (0.04, 0.44, 0.03), p.roof, facet=True)
    xp = (x0 + x1) / 2
    parts.box(p, (xp, y, (z - 0.15) / 2), (0.12, 0.12, z - 0.15), p.roof)
    parts.box(p, (xp, y, z - 0.19), (0.12, 0.6, 0.08), p.roof, facet=True)
    for dy in (-0.12, 0.0, 0.12):
        ft.tube(p, (x0 + 0.2, y + dy, z - 0.07), (x1, y + dy, z - 0.07), 0.025, p.trim, 6, soft=False)
    leg = lambda zz: Vector((TX - _half(zz) + 0.1, TY - _half(zz) + 0.1, zz))
    ft.sweep(p, ft.curve([(x1, y, z - 0.07), (x1 + 0.12, y + 0.05, z + 0.1), leg(z + 0.6)], 3), 0.045, p.trim, 6)
    ft.tube(p, leg(z + 0.6), leg(21.4), 0.045, p.trim, 6, soft=False)
    zz = z + 1.6
    while zz < 21.0:
        q = leg(zz)
        parts.box(p, q, (0.14, 0.14, 0.05), p.roof, facet=True, yaw=math.pi / 4)
        zz += 2.0
    a = Vector((TX - 1.25, TY, 21.6 - 0.27))
    b = Vector((MAST[0], MAST[1], 7.45))
    dk.wire(p, a, b, p.trim, 0.55, 0.012, 14)


def _fence_and_guys(p):
    """塔脚护栏（西侧留门）与四根拉线：塔身 11.6 米处出线，锚在占地四角内的混凝土锚块，带花篮螺栓。"""
    f0, f1, fy = TX - 2.3, TX + 2.3, 2.3
    parts.rail(p, [(f0, -0.6, 0.0), (f0, -fy, 0.0), (f1, -fy, 0.0), (f1, fy, 0.0), (f0, fy, 0.0), (f0, 0.6, 0.0)], p.roof, 1.2, 1.15, 0.022)
    for y in (-0.6, 0.6):
        parts.box(p, (f0, y, 0.65), (0.08, 0.08, 1.3), p.roof, facet=True)
    parts.box(p, (TX, -fy - 0.03, 0.85), (0.5, 0.02, 0.4), p.trim, facet=True)
    zg = 11.6
    h = _half(zg)
    for ax, ay in ((6.95, -2.95), (6.95, 2.95), (0.8, -2.95), (0.8, 2.95)):
        top = Vector((TX + math.copysign(h, ax - TX), TY + math.copysign(h, ay), zg))
        anchor = Vector((ax, ay, 0.3))
        parts.box(p, (ax, ay, 0.15), (0.5, 0.5, 0.3), p.wall)
        d = (top - anchor).normalized()
        ft.tube(p, anchor + d * 0.05, anchor + d * 0.5, 0.03, p.roof, 6, soft=False)
        dk.wire(p, top, anchor + d * 0.5, p.roof, 0.12, 0.012, 10)
