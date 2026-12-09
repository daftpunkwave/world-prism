"""泊星者议会（alien-council）高精度模型：三根弯刀塔柱把一枚 22 米透镜议事厅托在六角广场上空。

核心职责：透镜厅=上下两段球冠拼成的锐边透镜（上弧矢 3 米、下弧矢 2.6 米），表面按 1.2 米等距刻环缝与 36 道径向缝；
          边缘一圈凹槽内是锚光带，前面 96 片竖鳍把它切成等距狭窗；底面中心为朝下的锚光环（照亮讲台），顶部为
          合金冠毂、六片斜鳍托起的发光晕环、六根细天线与一根偏置的刻度针（唯一的刻意不对称之一）。
          广场=33 米六角板，等距六角环形铺板（浅色）与暗缝，自六个角点向中心讲台的凹入锚光线，边缘合金路缘。
          塔柱、螺旋坡道、讲台座环、灯柱、长凳与人类加装物见 frontier_hd_alien_a_council_parts。
交互契约：council() 返回 kit_hd.finish_hd 的 (对象 bld.alien-council, 附件)；槽 shell / alloy / grate / light（anchor-light）；
          挂点 socket.door（坡道脚）、socket.seat.0..5（讲台座环）、socket.work.0..1（讲台、验收终端）、socket.glow.0..2
          （底面光环下、顶部晕环、舱口平台）。Blender 内 −Y 为正面（坡道脚）。
约束与禁忌：占地 ≤ 36×36、埋深 ≤ 0.8；不写文字；锚光只在灯线、灯环与狭窗；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_alien_a_council_parts as parts
import frontier_hd_alien_a_kit as ak
import frontier_kit as ft
import kit_hd as hd
from frontier_hd_alien_a_kit import Profile, blk, polar

KEY = "alien-council"
R = 11.0                     # 透镜半径（锐边处）
RIM_LO, RIM_HI = 12.6, 13.4  # 边缘凹槽带上下沿
TOP_SAG, BOT_SAG = 3.0, 2.6
RHO_T = (R * R + TOP_SAG ** 2) / (2 * TOP_SAG)
RHO_B = (R * R + BOT_SAG ** 2) / (2 * BOT_SAG)
PLAZA_R, PLAZA_TOP = 17.0, 0.35
HUB_R = 2.7


def z_top(r: float) -> float:
    return RIM_HI + TOP_SAG - (RHO_T - math.sqrt(RHO_T ** 2 - r * r))


def z_bot(r: float) -> float:
    return RIM_LO - BOT_SAG + (RHO_B - math.sqrt(RHO_B ** 2 - r * r))


def _lin(a: float, b: float, n: int):
    return [a + (b - a) * i / n for i in range(n + 1)]


# ---------------------------------------------------------------------------
# 透镜厅
# ---------------------------------------------------------------------------

def lens(p, s):
    """透镜主体：底面光环 → 下球冠（刻缝）→ 边缘凹槽（锚光带）→ 上球冠（刻缝）→ 冠毂。返回冠毂顶高。"""
    zb0 = z_bot(0.0)
    prof = Profile()
    prof.add([(0.0, zb0 + 0.34), (1.0, zb0 + 0.34), (1.12, zb0 + 0.12)], s.alloy)
    prof.add([(1.12, zb0 + 0.12), (1.9, z_bot(1.9) + 0.02)], s.light)
    prof.add([(1.9, z_bot(1.9) + 0.02), (2.15, z_bot(2.15) - 0.06), (2.3, z_bot(2.3))], s.alloy)
    under = [(r, z_bot(r)) for r in _lin(2.3, R - 0.1, 48)]
    prof.add(ak.grooved(under, 1.2, step=1.2, width=0.09, depth=0.04), s.shell, seam=True)
    prof.add([(R - 0.1, z_bot(R - 0.1)), (R + 0.1, RIM_LO + 0.05), (R + 0.17, RIM_LO + 0.16)], s.shell)
    prof.add([(R + 0.17, RIM_LO + 0.16), (R - 0.24, RIM_LO + 0.24)], s.alloy)
    prof.add([(R - 0.24, RIM_LO + 0.24), (R - 0.24, RIM_HI - 0.24)], s.light)
    prof.add([(R - 0.24, RIM_HI - 0.24), (R + 0.2, RIM_HI - 0.15)], s.alloy)
    prof.add([(R + 0.2, RIM_HI - 0.15), (R + 0.22, RIM_HI - 0.03), (R - 0.06, z_top(R - 0.06))], s.shell)
    top = [(r, z_top(r)) for r in _lin(R - 0.06, HUB_R, 48)]
    prof.add(ak.grooved(top, 1.2, step=1.2, width=0.09, depth=0.04), s.shell, seam=True)
    zt = z_top(HUB_R)
    hub_top = zt + 1.05
    prof.add([(HUB_R, zt), (HUB_R + 0.08, zt + 0.1), (HUB_R - 0.2, zt + 0.18)], s.shell)
    prof.add([(HUB_R - 0.2, zt + 0.18), (HUB_R - 0.2, zt + 0.42)], s.alloy)
    prof.add([(HUB_R - 0.2, zt + 0.42), (HUB_R - 0.26, zt + 0.48), (HUB_R - 0.26, zt + 0.6)], s.light)
    prof.add([(HUB_R - 0.26, zt + 0.6), (HUB_R - 0.2, zt + 0.66), (HUB_R - 0.2, zt + 0.8)], s.alloy)
    prof.add([(HUB_R - 0.2, zt + 0.8), (HUB_R - 0.55, hub_top - 0.05), (1.3, hub_top), (0.6, hub_top + 0.1),
              (0.0, hub_top + 0.12)], s.shell)
    ak.seamed_lathe(p, prof, panels=36, sub=2, gap=0.09, depth=0.045)
    # 边缘狭窗：96 片竖鳍把凹槽内的锚光带切成等距窄窗。
    for k in range(96):
        a = 2 * math.pi * (k + 0.5) / 96
        blk(p, polar(R - 0.05, a, (RIM_LO + RIM_HI) / 2), (0.38, 0.46, 0.5), s.shell, yaw=a)
    # 底面一圈 12 盏下照灯（随底面倾斜）。
    beta = math.atan(8.2 / math.sqrt(RHO_B ** 2 - 8.2 ** 2))
    for k in range(12):
        a = math.radians(15 + 30 * k)
        m = Matrix.Translation(polar(8.2, a, z_bot(8.2))) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(-beta, 4, "Y")
        ft.lathe(p, [(0.0, 0.06), (0.36, 0.06), (0.36, -0.05), (0.26, -0.1), (0.0, -0.1)], [s.alloy, s.alloy, s.alloy, s.light],
                 8, soft=False, matrix=m)
    return hub_top


def crown(p, s, hub_top: float, rng: random.Random):
    """顶部：晕环（内侧与顶面内半圈发光）+ 六片斜鳍 + 六根细天线（高低相间）+ 中心桅 + 偏置刻度针。"""
    zr = z_top(4.8) + 2.1
    ak.ring(p, [(4.4, -0.1), (5.2, -0.1), (5.3, 0.0), (5.2, 0.12), (4.8, 0.12), (4.42, 0.07)],
            [s.alloy, s.shell, s.shell, s.shell, s.light, s.light], z=zr, segments=72)
    for k in range(6):
        a = math.radians(30 + 60 * k)
        poly = [(6.3, z_top(6.3) - 0.12), (5.15, zr - 0.08), (4.6, zr - 0.08), (5.45, z_top(5.45) - 0.12)]
        hd.prism(p, Matrix.Rotation(a, 4, "Z"), poly, -0.08, 0.08, s.shell)
        foot = polar(5.9, a)
        ak.hex_prism(p, (foot.x, foot.y), 0.42, z_top(5.9) - 0.3, z_top(5.9) + 0.14, s.alloy, start=a)
    # 两枚传感泡（正面与左后）；第三个方位留给偏置刻度针。
    for deg in (270, 150):
        a = math.radians(deg)
        c = polar(8.8, a, z_top(8.8))
        tilt = math.atan(8.8 / math.sqrt(RHO_T ** 2 - 8.8 ** 2))
        ft.lathe(p, [(0.0, -0.3), (1.0, -0.3), (1.0, 0.08), (0.9, 0.14), (0.86, 0.2), (0.78, 0.24), (0.6, 0.5), (0.3, 0.66),
                     (0.0, 0.7)],
                 [s.shell, s.shell, s.shell, s.light, s.alloy, s.alloy, s.alloy, s.alloy], 16, soft=False,
                 matrix=Matrix.Translation(c) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(tilt, 4, "Y"))
    for k in range(6):
        a = math.radians(60 * k)
        base = polar(1.65, a, hub_top - 0.1)
        h = 3.2 if k % 2 else 4.8
        ft.tube(p, base, base + Vector((0, 0, h)), 0.075, s.alloy, 6, soft=False, radius_end=0.025)
        for t in (0.45, 0.75):
            q = base + Vector((0, 0, h * t))
            ft.tube(p, q - polar(0.28, a + math.pi / 2), q + polar(0.28, a + math.pi / 2), 0.02, s.alloy, 4, soft=False)
        ft.lathe(p, [(0.0, -0.02), (0.07, 0.03), (0.0, 0.14)], s.light, 6, center=tuple(base + Vector((0, 0, h))), soft=False)
    ft.tube(p, (0, 0, hub_top), (0, 0, hub_top + 6.2), 0.12, s.alloy, 6, soft=False, radius_end=0.035)
    ft.lathe(p, [(0.0, -0.05), (0.32, 0.0), (0.34, 0.05), (0.0, 0.14)], s.shell, 12, center=(0, 0, hub_top + 3.6), soft=False)
    ft.lathe(p, [(0.0, -0.02), (0.09, 0.04), (0.0, 0.2)], s.light, 6, center=(0, 0, hub_top + 6.2), soft=False)
    # 偏置刻度针：右后方，等距刻度（每第五格为锚光）。
    a = math.radians(42)
    r0 = 7.3
    zb = z_top(r0)
    ak.hex_prism(p, (polar(r0, a).x, polar(r0, a).y), 0.55, zb - 0.4, zb + 0.35, s.alloy, chamfer=0.12)
    base = polar(r0, a, zb + 0.3)
    height = 9.0
    ft.tube(p, base, base + Vector((0, 0, height)), 0.13, s.shell, 6, soft=False, radius_end=0.05)
    for i in range(1, 14):
        z = 0.6 * i
        major = i % 5 == 0
        w = 0.62 if major else 0.36
        blk(p, base + Vector((0, 0, z)), (w, 0.05, 0.05), s.light if major else s.alloy, yaw=a + math.pi / 2)
    ft.lathe(p, [(0.0, -0.02), (0.1, 0.05), (0.0, 0.24)], s.light, 6, center=tuple(base + Vector((0, 0, height))), soft=False)
    # 三道沿塔柱方位的顶面锚光线（夜里从上方看是三辐）。
    for k in range(3):
        a = math.radians(90 + 120 * k)
        path = [polar(r, a, z_top(r) + 0.01) for r in _lin(10.5, 5.6, 10)]
        ft.sweep(p, path, (1.0, 1.0), s.light, profile=[(-0.03, -0.07), (0.03, -0.07), (0.03, 0.07), (-0.03, 0.07)],
                 soft=False, normal_hint=(0, 0, 1))


# ---------------------------------------------------------------------------
# 广场
# ---------------------------------------------------------------------------

def _trapezoid(a: float, b: float, j: int, gap: float, corner_gap: float):
    c0, c1 = math.radians(60 * j), math.radians(60 * (j + 1))
    u = (polar(1, c1) - polar(1, c0)).normalized()
    pts = [polar(a, c0) + u * corner_gap, polar(a, c1) - u * corner_gap, polar(b, c1) - u * corner_gap, polar(b, c0) + u * corner_gap]
    # 环间暗缝：沿边心方向内外各收 gap/2。
    mid = polar(1, (c0 + c1) / 2)
    return [(q.x, q.y) for q in (pts[0] + mid * gap / 2, pts[1] + mid * gap / 2, pts[2] - mid * gap / 2, pts[3] - mid * gap / 2)]


def plaza(p, s):
    """六角广场：合金底板与裙边、中心六角板、四圈等距六角环铺板（浅色）、外圈合金路缘、六条角线锚光。"""
    top = PLAZA_TOP
    p.builder.prism(ak.hexagon(PLAZA_R + 0.25), -0.8, -0.05, s.alloy, cap_top=True, cap_bottom=True)
    p.builder.prism(ak.hexagon(PLAZA_R), -0.05, top - 0.07, s.alloy, cap_top=True, cap_bottom=False)
    p.builder.prism(ak.hexagon(6.0 - 0.05), top - 0.07, top, s.shell, cap_top=True)
    edges = [6.0, 8.6, 11.2, 13.8, 16.1]
    for a, b in zip(edges, edges[1:]):
        for j in range(6):
            p.builder.prism(_trapezoid(a, b, j, 0.09, 0.13), top - 0.07, top, s.shell, cap_top=True)
    for j in range(6):
        p.builder.prism(_trapezoid(16.1, PLAZA_R, j, 0.06, 0.02), top - 0.07, top + 0.1, s.alloy, cap_top=True)
        c = math.radians(60 * j)
        blk(p, polar(11.05, c, top - 0.05), (10.0, 0.16, 0.06), s.light, yaw=c)
        # 角点信标：收分六角方尖柱，顶下一道锚光狭缝。
        q = polar(PLAZA_R - 0.5, c)
        ft.lathe(p, [(0.0, top), (0.42, top), (0.42, top + 0.18), (0.3, top + 0.26), (0.2, top + 2.5), (0.17, top + 2.55),
                     (0.17, top + 2.95), (0.2, top + 3.0), (0.0, top + 3.35)],
                 [s.alloy, s.alloy, s.alloy, s.shell, s.shell, s.light, s.shell, s.shell], 6, soft=False,
                 matrix=Matrix.Translation((q.x, q.y, 0.0)) @ Matrix.Rotation(c, 4, "Z"))


# ---------------------------------------------------------------------------
# 组装
# ---------------------------------------------------------------------------

def council():
    s = ak.slots(KEY)
    p = ak.piece(f"bld.{KEY}", s)
    rng = random.Random(4417)
    plaza(p, s)
    hub_top = lens(p, s)
    crown(p, s, hub_top, rng)
    for k in range(3):
        parts.pylon(p, s, math.radians(90 + 120 * k), z_bot)
    hatch = parts.ramp(p, s, z_bot, PLAZA_TOP)
    parts.speaking_floor(p, s, PLAZA_TOP)
    parts.furniture(p, s, PLAZA_R, PLAZA_TOP, rng)
    p.socket("socket.door", (-0.9, -13.2, PLAZA_TOP + 0.04))
    for k in range(6):
        a = math.radians(30 + 60 * k)
        p.socket(f"socket.seat.{k}", polar(3.5, a, parts.SEAT_Z))
    p.socket("socket.work.0", (0.0, -0.95, parts.DAIS_TOP))
    p.socket("socket.work.1", parts.TERMINAL_WORK)
    p.socket("socket.glow.0", (0.0, 0.0, z_bot(0.0) - 0.6))
    p.socket("socket.glow.1", (0.0, 0.0, hub_top + 0.6))
    p.socket("socket.glow.2", hatch)
    ak.facet_small(p, 0.08)
    return hd.finish_hd(p, bevel=0.02, ground_z=0.0, rust_height=0.6)
