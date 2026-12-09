"""泊星者观测塔（alien-observation-tower）高精度模型：三足托起的收分细塔，27 米处一把慢慢转动的刻度尺。

核心职责：塔身=自六角基座舱升起的圆截面收分尖塔（根部直径约 2.8 米收到 0.9 米，1.2 米等距环缝 + 16 道径向缝），
          正面与两侧三道凹入锚光竖线、背面一条检修导轨；11–12 米处合金抱箍接住三足；14.6 / 18.4 / 21.9 米三枚逐级
          缩小的透镜形仪器环（边缘凹槽锚光、下方六片托鳍，最大一枚顶面三只传感罩）；26–28 米为扫描臂上下的轴承环；
          30.6–33.4 米气象传感冠（六根外撇细齿高低相间 + 系环 + 传感头）；34 米航空灯环；顶端刻度针与灯。
          底板、三足、基座舱与检修舱口、台面器物与 Scanner 子对象几何见 frontier_hd_alien_a_tower_parts。
交互契约：observation_tower() 返回 (对象 bld.alien-observation-tower, 附件)；附件含 socket.* 空物体、Detail 子网格与
          子网格 Scanner（父为主对象，原点在塔轴 z=27 米，glTF 平移 (0, 27, 0)，引擎绕其局部 Y 慢速旋转）。
          槽 shell / alloy / grate / light（anchor-light）。挂点 socket.door（舱口前踏板）、socket.work.0..1（终端台、
          接线柜）、socket.seat.0..1（六角凳）、socket.glow.0（塔尖灯）、socket.glow.1（舱口门楣灯）。Blender 内 −Y 为正面。
约束与禁忌：占地 ≤ 11×11（扫描臂任意转角都在内）、埋深 ≤ 0.6；锚光只在灯线、灯环、刻度；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

import bpy
from mathutils import Matrix

import frontier_hd_alien_a_kit as ak
import frontier_hd_alien_a_tower_parts as parts
import frontier_kit as ft
import kit_hd as hd
from frontier_hd_alien_a_kit import Profile, blk, polar
from frontier_hd_alien_a_tower_parts import PLATE_TOP, SCAN_Z, spire_r

KEY = "alien-observation-tower"
RINGS = ((14.6, 2.25), (18.4, 1.9), (21.9, 1.55))
CROWN_Z = 30.6
BEACON_Z = 34.3
TIP_Z = 37.3
LINES = tuple(math.radians(a) for a in (270.0, 30.0, 150.0))
RAIL = math.radians(90.0)


def _lin(a: float, b: float, n: int):
    return [a + (b - a) * i / n for i in range(n + 1)]


def _collar(p, prof, slots, segments: int):
    """套在塔身上的回转环件：剖面首尾各补一个轴心点封口（流形闭合，避免阴影体穿帮）。"""
    sl = [slots] * (len(prof) - 1) if isinstance(slots, str) else list(slots)
    ft.lathe(p, [(0.0, prof[0][1]), *prof, (0.0, prof[-1][1])], [sl[0], *sl, sl[-1]], segments, soft=False)


# ---------------------------------------------------------------------------
# 塔身与环件
# ---------------------------------------------------------------------------

def spire(p, s):
    """塔身：基座舱内起步 → 合金根箍 → 1.2 米等距环缝、16 道径向缝的收分浅色塔身 → 收尖；顶端刻度针与灯。"""
    z0 = parts.SPIRE_Z0
    prof = Profile()
    prof.add([(0.0, z0), (spire_r(z0) + 0.02, z0), (spire_r(3.8) + 0.14, 3.8), (spire_r(3.8) + 0.14, 4.15),
              (spire_r(4.3), 4.3)], s.alloy)
    shaft = [(spire_r(z), z) for z in _lin(4.3, 33.6, 40)]
    prof.add(ak.grooved(shaft, 1.2, step=1.2, width=0.08, depth=0.035), s.shell, seam=True)
    prof.add([(spire_r(33.6), 33.6), (0.47, 34.9), (0.3, 35.08), (0.0, 35.12)], s.shell)
    ak.seamed_lathe(p, prof, panels=16, sub=1, gap=0.07, depth=0.035)
    ft.tube(p, (0, 0, 35.0), (0, 0, TIP_Z - 0.2), 0.16, s.alloy, 8, soft=False, radius_end=0.035)
    for i, z in enumerate(_lin(35.5, 36.7, 4)):
        w = 0.3 if i % 2 == 0 else 0.18
        blk(p, (0.0, 0.0, z), (w, 0.03, 0.03), s.light if i % 2 == 0 else s.alloy, yaw=math.radians(30))
    ft.lathe(p, [(0.0, -0.02), (0.08, 0.05), (0.0, 0.22)], s.light, 8, center=(0, 0, TIP_Z - 0.22), soft=False)


def clamp(p, s):
    """三足顶部的合金抱箍：下锥口吞入三足，中段浅色带（12 道径向缝）一道凹入锚光环。"""
    a, b = 10.3, 12.6
    prof = Profile()
    prof.add([(0.0, a), (spire_r(a) - 0.02, a), (1.5, 10.6), (1.8, 10.9)], s.alloy)
    prof.add([(1.8, 10.9)], s.shell)
    prof.add([(1.8, 10.97), (1.8, 11.48)], s.shell, seam=True)
    prof.add([(1.8, 11.55), (1.74, 11.6), (1.74, 11.6)], s.shell)
    prof.add([(1.74, 11.6), (1.74, 11.8)], s.light)
    prof.add([(1.74, 11.8), (1.8, 11.85)], s.shell)
    prof.add([(1.8, 11.92), (1.8, 12.08)], s.shell, seam=True)
    prof.add([(1.8, 12.15)], s.shell)
    prof.add([(1.8, 12.15), (1.35, 12.5), (spire_r(b) - 0.02, b), (0.0, b)], s.alloy)
    ak.seamed_lathe(p, prof, panels=12, sub=2, gap=0.07, depth=0.035)


def instrument_ring(p, s, z: float, big_r: float, pods: bool):
    """透镜形仪器环：锐边、边缘凹槽锚光带；下方六片三角托鳍；pods=True 时顶面三只传感罩。"""
    rs = spire_r(z)
    prof = [(rs - 0.04, z - 0.5), (rs + 0.22, z - 0.42), (big_r - 0.3, z - 0.14), (big_r, z - 0.05), (big_r - 0.07, z - 0.02),
            (big_r - 0.07, z + 0.07), (big_r, z + 0.1), (big_r - 0.12, z + 0.2), (rs + 0.3, z + 0.34), (rs - 0.04, z + 0.42)]
    _collar(p, prof, [s.alloy, s.shell, s.shell, s.alloy, s.light, s.alloy, s.shell, s.shell, s.shell], 40)
    for k in range(6):
        a = math.radians(60 * k)
        poly = [(spire_r(z - 1.3) - 0.04, z - 1.3), (big_r - 0.5, z - 0.16), (rs - 0.04, z - 0.4)]
        hd.prism(p, Matrix.Rotation(a, 4, "Z"), poly, -0.05, 0.05, s.shell)
    if pods:
        r0, r1 = big_r - 0.12, rs + 0.3
        for deg in (45, 165, 285):
            r = big_r - 0.55
            zt = z + 0.2 + 0.14 * (r0 - r) / (r0 - r1)
            q = polar(r, math.radians(deg))
            ft.lathe(p, [(0.0, zt - 0.06), (0.24, zt - 0.06), (0.24, zt + 0.12), (0.18, zt + 0.22), (0.1, zt + 0.27),
                         (0.0, zt + 0.29)], [s.alloy, s.alloy, s.shell, s.shell, s.shell], 8, center=(q.x, q.y, 0.0),
                     soft=False)


def bearings(p, s):
    """扫描臂上下的合金轴承环（Scanner 轴环夹在两者之间，上下各留 3–4 厘米缝）。"""
    lo, hi = SCAN_Z - 0.58, SCAN_Z + 0.62
    r = spire_r(lo) + 0.44
    _collar(p, [(spire_r(lo - 0.7) - 0.02, lo - 0.7), (r - 0.1, lo - 0.45), (r, lo - 0.32), (r, lo - 0.1), (r - 0.12, lo),
                (spire_r(lo) - 0.02, lo)], s.alloy, 32)
    r = spire_r(hi) + 0.36
    _collar(p, [(spire_r(hi) - 0.02, hi), (r, hi), (r, hi + 0.12), (r - 0.1, hi + 0.2), (spire_r(hi + 0.55) - 0.02, hi + 0.55)],
            s.alloy, 28)


def crown(p, s):
    """气象传感冠：合金冠箍 + 六根外撇细齿（高低相间，顶端传感头）+ 32.3 米系环。"""
    z = CROWN_Z
    _collar(p, [(spire_r(z - 0.25) - 0.02, z - 0.25), (0.68, z - 0.1), (0.8, z + 0.05), (0.8, z + 0.35), (0.66, z + 0.52),
                (spire_r(z + 0.6) - 0.02, z + 0.6)], [s.alloy, s.alloy, s.shell, s.alloy, s.alloy], 24)
    for k in range(6):
        a = math.radians(60 * k)
        h = 33.4 if k % 2 == 0 else 32.75
        path = ft.curve([polar(0.7, a, z + 0.25), polar(0.95, a, z + 0.9), polar(1.12, a, 32.3), polar(1.1, a, h)], 4)
        n = len(path)
        ft.sweep(p, path, [0.09 - 0.05 * i / (n - 1) for i in range(n)], s.alloy, 6, soft=False)
        tip = polar(1.1, a, h)
        if k % 2 == 0:
            ft.lathe(p, [(0.0, -0.08), (0.14, -0.05), (0.17, 0.08), (0.1, 0.2), (0.0, 0.23)],
                     [s.shell, s.shell, s.shell, s.light], 8, center=tuple(tip), soft=False)
        else:
            ft.lathe(p, [(0.0, -0.04), (0.13, 0.0), (0.13, 0.08), (0.0, 0.12)], s.shell, 8, center=tuple(tip), soft=False)
    ak.ring(p, [(1.05, -0.05), (1.18, -0.05), (1.18, 0.05), (1.05, 0.05)], s.shell, z=32.3, segments=36)


def beacon(p, s):
    """航空灯环：合金环箍中段一圈凹入锚光带 + 四只外凸灯头。"""
    z = BEACON_Z
    _collar(p, [(0.45, z - 0.5), (0.64, z - 0.4), (0.78, z - 0.28), (0.78, z - 0.18), (0.73, z - 0.15), (0.73, z + 0.15),
                (0.78, z + 0.18), (0.78, z + 0.28), (0.62, z + 0.42), (0.44, z + 0.5)],
            [s.alloy, s.alloy, s.alloy, s.alloy, s.light, s.alloy, s.alloy, s.alloy, s.alloy], 24)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        ft.lathe(p, [(0.0, 0.0), (0.1, 0.0), (0.1, 0.07), (0.0, 0.14)], [s.alloy, s.alloy, s.light], 8, soft=False,
                 matrix=ak.axis_frame(polar(0.72, a, z), polar(1, a)))


def lines_and_rail(p, s):
    """塔身三道锚光竖线（正面与两侧，朝三足之间的空当）+ 背面检修导轨与等距托架。"""
    zs = _lin(4.4, 25.5, 36)
    for a in LINES:
        ft.sweep(p, [polar(spire_r(z) - 0.008, a, z) for z in zs], (1.0, 1.0), s.light,
                 profile=[(-0.03, -0.055), (0.03, -0.055), (0.03, 0.055), (-0.03, 0.055)], soft=False, normal_hint=polar(1, a))
    zs = _lin(4.3, 25.7, 36)
    ft.sweep(p, [polar(spire_r(z) + 0.13, RAIL, z) for z in zs], (1.0, 1.0), s.alloy,
             profile=[(-0.05, -0.09), (0.05, -0.09), (0.05, 0.09), (-0.05, 0.09)], soft=False, normal_hint=polar(1, RAIL))
    for z in _lin(4.9, 25.3, 17):
        blk(p, polar(spire_r(z) + 0.05, RAIL, z), (0.17, 0.12, 0.08), s.alloy, yaw=RAIL)


# ---------------------------------------------------------------------------
# 组装
# ---------------------------------------------------------------------------

def observation_tower():
    s = ak.slots(KEY)
    p = ak.piece(f"bld.{KEY}", s)
    rng = random.Random(7121)
    parts.plate(p, s)
    parts.legs(p, s)
    parts.pod(p, s)
    door_y = parts.hatch(p, s)
    spire(p, s)
    clamp(p, s)
    for i, (z, big_r) in enumerate(RINGS):
        instrument_ring(p, s, z, big_r, i == 0)
    bearings(p, s)
    crown(p, s)
    beacon(p, s)
    lines_and_rail(p, s)
    parts.furniture(p, s, rng)
    p.socket("socket.door", (0.0, door_y, PLATE_TOP + 0.05))
    tx, ty = parts.TERMINAL
    p.socket("socket.work.0", (tx, ty - 0.65, PLATE_TOP))
    p.socket("socket.work.1", (parts.CABINET.x, parts.CABINET.y - 0.85, PLATE_TOP))
    for k, q in enumerate(parts.BENCHES):
        p.socket(f"socket.seat.{k}", (q.x, q.y, PLATE_TOP + 0.47))
    p.socket("socket.glow.0", (0.0, 0.0, TIP_Z + 0.08))
    p.socket("socket.glow.1", (0.0, door_y + 0.2, 3.3))
    ak.facet_small(p, 0.08)
    obj, attachments = hd.finish_hd(p, bevel=0.02, ground_z=0.0, rust_height=0.6)
    sp = parts.scanner(s)
    ak.facet_small(sp, 0.08)
    scan, _ = hd.finish_hd(sp, bevel=0.02, ground_z=-SCAN_Z, rust_height=0.6, detail_threshold=None)
    scan.name = "Scanner"
    scan.location = (0.0, 0.0, SCAN_Z)
    scan.parent = obj
    # 刷新世界矩阵：驱动程序用 matrix_world 量包围盒/埋深，新挂父子关系的对象不刷新时仍按原点计算。
    bpy.context.view_layer.update()
    return obj, [*attachments, scan]
