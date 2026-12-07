"""泊星者观测塔（alien-observation-tower）的底板、三足、六角基座舱与检修舱口、台面器物，以及独立子对象 Scanner。

核心职责：六角底板（合金裙边埋入地下、斜切边沿、两圈等距六角环铺板、正面两道引导灯线）；三根自底板角点升起、
          向塔身收拢的收分刀形足（0.6 米等距环缝、内侧凹槽锚光线、六角合金足靴）；塔脚六角基座舱（等距环缝、
          顶部凹入锚光带）与正面（−Y）切角检修舱口（≥2.6 米净高、中缝灯线）；终端台、两张六角凳、接线柜与导管、
          灯柱和人类送来的货箱；Scanner = 套在塔身上的轴环 + 一侧 5.5 米刻度尺臂（0.3 米刻度、每 0.6 米一道锚光刻度、
          尖端传感头）+ 另一侧六角配重 + 下撑杆，几何围绕自身原点建造。
交互契约：由 frontier_hd_alien_a_tower.observation_tower() 调用；spire_r(z) 为塔身半径纯函数，主模块与本模块共用；
          常量 PLATE_TOP / SCAN_Z / LEGS 等供主模块放挂点；scanner(s) 返回尚未收尾的 Piece（名为 Scanner）。
约束与禁忌：锚光只在灯线、灯带、刻度与镜头；人类加装物只有角落里两只货箱；不写文字；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_a_kit as ak
import frontier_kit as ft
import kit_hd as hd
from frontier_hd_alien_a_kit import blk, polar
from frontier_kit import UP

PLATE_R, PLATE_TOP = 5.3, 0.3
POD_R = 2.05                     # 六角基座舱角点半径（平面朝 ±Y）
SPIRE_Z0, SPIRE_Z1 = 3.5, 34.2
SCAN_Z = 27.0
LEGS = tuple(math.radians(a) for a in (90.0, 210.0, 330.0))
FRONT = math.radians(270.0)
TERMINAL = (1.95, -3.15)
CABINET = polar(3.25, math.radians(30.0))
BENCHES = (polar(3.35, math.radians(138.0)), polar(3.35, math.radians(168.0)))

# 刻度尺臂截面（x 沿法线=上，y 沿副法线）：上下平面 + 四角切角。
RULER = [(1.0, 0.0), (1.0, 0.78), (0.45, 1.0), (-0.45, 1.0), (-1.0, 0.78), (-1.0, -0.78), (-0.45, -1.0), (0.45, -1.0),
         (1.0, -0.78)]


def spire_r(z: float) -> float:
    t = min(max((z - SPIRE_Z0) / (SPIRE_Z1 - SPIRE_Z0), 0.0), 1.0)
    return 0.5 + 0.92 * (1.0 - t) ** 1.35


def _trapezoid(a: float, b: float, j: int, gap: float, corner_gap: float):
    """六角环带的第 j 段梯形铺板（角点在 30°+60°k）；环间与角缝各留暗缝。"""
    c0, c1 = math.radians(30 + 60 * j), math.radians(90 + 60 * j)
    u = (polar(1, c1) - polar(1, c0)).normalized()
    mid = polar(1, (c0 + c1) / 2)
    pts = [polar(a, c0) + u * corner_gap + mid * gap / 2, polar(a, c1) - u * corner_gap + mid * gap / 2,
           polar(b, c1) - u * corner_gap - mid * gap / 2, polar(b, c0) + u * corner_gap - mid * gap / 2]
    return [(q.x, q.y) for q in pts]


# ---------------------------------------------------------------------------
# 底板、三足、基座舱
# ---------------------------------------------------------------------------

def plate(p, s):
    """六角底板：合金裙边 + 斜切边沿 + 两圈浅色梯形铺板 + 正面引导灯线 + 两个空角点的锚光刻线。"""
    top = PLATE_TOP
    ft.lathe(p, [(0.0, -0.55), (PLATE_R, -0.55), (PLATE_R, 0.04), (PLATE_R - 0.32, top - 0.04), (0.0, top - 0.04)],
             s.alloy, 6, soft=False, matrix=Matrix.Rotation(math.pi / 6, 4, "Z"))
    edges = [2.0, 3.5, PLATE_R - 0.36]
    for a, b in zip(edges, edges[1:]):
        for j in range(6):
            p.builder.prism(_trapezoid(a, b, j, 0.08, 0.1), top - 0.07, top, s.shell, cap_top=True, cap_bottom=True)
    for x in (-0.82, 0.82):
        blk(p, (x, -3.55, top + 0.004), (0.07, 3.1, 0.03), s.light)
    for deg in (30, 150):
        c = math.radians(deg)
        blk(p, polar(4.55, c, top + 0.004), (0.7, 0.07, 0.03), s.light, yaw=c)


def legs(p, s):
    """三足：底板角点处的六角合金足靴 → 收分刀形足向塔身弯入 11–12 米处的抱箍；内侧凹槽锚光线。"""
    rz = [(4.3, -0.5), (4.25, 1.0), (3.9, 3.8), (3.05, 6.6), (2.05, 9.0), (1.35, 10.9), (1.05, 11.9)]
    for phi in LEGS:
        ak.blade(p, [polar(r, phi, z) for r, z in rz], (0.62, 0.46), (0.3, 0.24), s.shell, polar(1, phi), light=s.light,
                 pitch=0.6, light_span=(0.08, 0.8))
        c = polar(4.3, phi)
        ak.hex_prism(p, (c.x, c.y), 1.0, -0.55, PLATE_TOP + 0.5, s.alloy, start=phi + math.pi / 6, chamfer=0.22)
        blk(p, c + polar(0.87, phi + math.pi, PLATE_TOP + 0.18), (0.05, 0.62, 0.07), s.light, yaw=phi)


def pod(p, s):
    """塔脚六角基座舱（平面朝 ±Y）：合金踢脚、0.6 米等距环缝的浅色舱壁、顶部凹入锚光带、斜切顶。"""
    top = PLATE_TOP
    prof = ak.Profile()
    prof.add([(0.0, top - 0.05), (POD_R + 0.15, top - 0.05), (POD_R + 0.15, top + 0.2), (POD_R, top + 0.32)], s.alloy)
    prof.add(ak.grooved([(POD_R, top + 0.32), (1.93, 3.25)], 0.6, step=1.2, width=0.06, depth=0.03), s.shell)
    prof.add([(1.93, 3.25), (1.97, 3.3), (1.86, 3.34)], s.shell)
    prof.add([(1.86, 3.34), (1.86, 3.5)], s.light)
    prof.add([(1.86, 3.5), (1.97, 3.54), (1.68, 3.85), (0.0, 3.85)], s.shell)
    ft.lathe(p, prof.pts, prof.slots[:-1], 6, soft=False)
    # 两侧（三足之间的空当）平面各一道竖向锚光狭缝。
    def apothem(z: float) -> float:
        return 0.866 * (POD_R - 0.12 * (z - top - 0.32) / (3.25 - top - 0.32))

    for deg in (30.0, 150.0):
        a = math.radians(deg)
        ft.sweep(p, [polar(apothem(z), a, z) for z in (0.85, 2.95)], (1.0, 1.0), s.light,
                 profile=[(-0.03, -0.045), (0.018, -0.045), (0.018, 0.045), (-0.03, 0.045)], soft=False, normal_hint=polar(1, a))


def hatch(p, s) -> float:
    """正面切角检修舱口：合金背板 + 浅色双扇门板（净高 2.62 米）+ 凸出 0.2 米的门柱与切角门楣（形成门洞进深）
    + 中缝与门楣灯线 + 门前六角踏板。返回门前地面 y。"""
    top = PLATE_TOP
    y_face = -0.866 * POD_R
    frame = [(-0.95, top), (0.95, top), (0.95, 2.85), (0.62, 3.2), (-0.62, 3.2), (-0.95, 2.85)]
    hd.prism(p, Matrix(), frame, y_face - 0.06, y_face + 0.25, s.alloy, facet=False)
    leaf = [(-0.66, top), (0.66, top), (0.66, 2.68), (0.42, 2.92), (-0.42, 2.92), (-0.66, 2.68)]
    hd.prism(p, Matrix(), leaf, y_face - 0.1, y_face, s.shell)
    lintel = [(-0.95, 2.68), (-0.66, 2.68), (-0.42, 2.92), (0.42, 2.92), (0.66, 2.68), (0.95, 2.68), (0.95, 2.85),
              (0.62, 3.2), (-0.62, 3.2), (-0.95, 2.85)]
    hd.prism(p, Matrix(), lintel, y_face - 0.3, y_face - 0.05, s.alloy, facet=False)
    for x in (-0.805, 0.805):
        hd.oblock(p, Matrix(), (x, y_face - 0.175, (top + 2.68) / 2), (0.29, 0.25, 2.68 - top), s.alloy)
    blk(p, (0.0, y_face - 0.105, 1.6), (0.04, 0.02, 2.5), s.light)
    blk(p, (0.0, y_face - 0.305, 3.03), (0.8, 0.03, 0.06), s.light)
    for x in (-0.3, 0.3):
        blk(p, (x, y_face - 0.115, 1.45), (0.12, 0.04, 0.5), s.alloy)
    ak.hex_prism(p, (0.0, y_face - 0.75), 0.75, top - 0.06, top + 0.05, s.alloy, start=0.0)
    return y_face - 0.75


# ---------------------------------------------------------------------------
# 台面器物
# ---------------------------------------------------------------------------

def furniture(p, s, rng):
    """终端台（斜屏朝前）、两张六角凳、接线柜与贴地导管、舱口前两根灯柱、角落里两只人类货箱。"""
    top = PLATE_TOP
    tx, ty = TERMINAL
    ft.lathe(p, [(0.0, top - 0.02), (0.34, top - 0.02), (0.34, top + 0.1), (0.19, top + 0.2), (0.12, top + 1.0),
                 (0.2, top + 1.08), (0.0, top + 1.1)], [s.alloy, s.alloy, s.alloy, s.shell, s.shell, s.shell], 6,
             soft=False, matrix=Matrix.Translation((tx, ty, 0.0)))
    m = Matrix.Translation((tx, ty - 0.05, top + 1.2)) @ Matrix.Rotation(math.radians(35), 4, "X")
    hd.oblock(p, m, (0, 0, 0), (0.8, 0.52, 0.07), s.shell, facet=True)
    hd.oblock(p, m, (0, 0.0, 0.04), (0.64, 0.38, 0.02), s.light, facet=True)
    for q in BENCHES:
        ak.hex_bench(p, s, q.x, q.y, top, 0.7, math.atan2(q.y, q.x))
    # 接线柜：切角六角柜身 + 朝前竖向锚光狭缝 + 贴地导管接入基座舱。
    cx, cy = CABINET.x, CABINET.y
    ak.hex_prism(p, (cx, cy), 0.62, top - 0.04, top + 0.16, s.alloy, start=math.pi / 6)
    ak.hex_prism(p, (cx, cy), 0.52, top + 0.16, top + 1.75, s.shell, start=math.pi / 6, chamfer=0.14)
    blk(p, (cx, cy - 0.46, top + 1.0), (0.06, 0.04, 0.9), s.light)
    a = math.radians(30)
    ft.tube(p, polar(2.75, a, top + 0.1), polar(1.6, a, top + 0.1), 0.1, s.alloy, 8, soft=False)
    for r in (2.45, 2.0):
        blk(p, polar(r, a, top + 0.06), (0.12, 0.3, 0.14), s.alloy, yaw=a)
    for x in (-1.2, 1.2):
        ak.bollard(p, s, x, -4.2, top, 1.15, 0.0)
    for (x, y, z), size in (((2.05, 3.05, 0.0), (0.9, 0.62, 0.55)), ((2.1, 3.0, 0.55), (0.68, 0.52, 0.42))):
        yaw = rng.uniform(-0.4, 0.4) + 0.5
        blk(p, (x, y, top + z + size[2] / 2), size, s.alloy, yaw=yaw)
        blk(p, (x, y, top + z + size[2] - 0.04), (size[0] + 0.03, 0.06, 0.05), s.grate, yaw=yaw)


# ---------------------------------------------------------------------------
# Scanner：套在塔身上的轴环 + 刻度尺臂 + 配重（几何围绕自身原点）
# ---------------------------------------------------------------------------

def _ruler_size(t: float) -> tuple[float, float]:
    """尺臂 (半厚, 半宽) 随外伸比例 t 收分。"""
    return 0.24 - 0.11 * t, 0.62 - 0.26 * t


def scanner(s):
    """Scanner：轴环（中段凹入锚光带）→ +X 刻度尺臂（0.6 米环缝、0.3 米刻度、每 0.6 米锚光长刻度，侧面同步刻度）
    → 尖端传感头（锚光镜头）；−X 短臂 + 六角配重（一圈锚光带）；两根下撑杆。"""
    p = ak.piece("Scanner", s)
    rin = spire_r(SCAN_Z - 0.6) + 0.05
    ak.ring(p, [(rin, -0.55), (1.0, -0.55), (1.24, -0.36), (1.24, 0.27), (1.18, 0.3), (1.18, 0.42), (1.24, 0.45),
                (1.24, 0.48), (1.02, 0.58), (rin, 0.58)],
            [s.alloy, s.alloy, s.shell, s.shell, s.light, s.shell, s.shell, s.alloy, s.alloy, s.alloy], segments=28)
    x0, x1 = 1.0, 5.2
    length = x1 - x0
    marks = ak.stations(length, 0.6, 0.6, 0.05, 0.3)
    radii = []
    for m, seam in marks:
        th, w = _ruler_size(m / length)
        radii.append((th - 0.025, w - 0.025) if seam else (th, w))
    ft.sweep(p, [Vector((x0 + m, 0.0, 0.0)) for m, _ in marks], radii, s.shell, profile=RULER, soft=False, normal_hint=UP)
    for i in range(13):
        x = 1.4 + 0.3 * i
        th, w = _ruler_size((x - x0) / length)
        major = i % 2 == 0
        span = w * (0.95 if major else 0.45)
        blk(p, (x, -0.78 * w + span / 2, th + 0.006), (0.05, span, 0.03), s.light if major else s.alloy)
        if major:
            blk(p, (x, -w - 0.004, 0.0), (0.05, 0.03, 0.7 * th), s.light)
    ft.lathe(p, [(0.0, -0.3), (0.26, -0.24), (0.34, -0.04), (0.34, 0.16), (0.27, 0.26), (0.2, 0.29), (0.0, 0.32)],
             [s.shell, s.shell, s.shell, s.alloy, s.alloy, s.light], 6, soft=False,
             matrix=ak.axis_frame((x1 - 0.05, 0.0, 0.0), (1, 0, 0)) @ Matrix.Rotation(math.pi / 6, 4, "Z"))
    # 配重侧：短臂 + 六角配重。
    ft.sweep(p, [Vector((-1.0, 0, 0)), Vector((-1.7, 0, 0)), Vector((-1.76, 0, 0)), Vector((-1.82, 0, 0)), Vector((-2.4, 0, 0))],
             [(0.27, 0.42), (0.27, 0.42), (0.245, 0.395), (0.27, 0.42), (0.27, 0.42)], s.shell, profile=RULER, soft=False,
             normal_hint=UP)
    ft.lathe(p, [(0.0, 0.0), (0.42, 0.0), (0.55, 0.12), (0.55, 0.5), (0.5, 0.53), (0.5, 0.63), (0.55, 0.66), (0.55, 0.95),
                 (0.42, 1.07), (0.0, 1.07)],
             [s.alloy, s.alloy, s.alloy, s.alloy, s.light, s.alloy, s.alloy, s.alloy, s.alloy], 6, soft=False,
             matrix=ak.axis_frame((-2.25, 0.0, 0.0), (-1, 0, 0)) @ Matrix.Rotation(math.pi / 6, 4, "Z"))
    # 尺臂下的合金龙骨（下沿一条锚光线：夜里是一道慢慢扫过的冷青直线）；配重侧短龙骨。龙骨根部避开下方固定轴承。
    hd.prism(p, Matrix(), [(1.0, -0.5), (1.3, -0.62), (5.0, -0.12), (5.0, 0.0), (1.0, 0.0)], -0.05, 0.05, s.alloy, facet=False)
    ft.sweep(p, [Vector((1.36, 0.0, -0.612)), Vector((4.9, 0.0, -0.133))], (1.0, 1.0), s.light,
             profile=[(-0.02, -0.065), (0.035, -0.065), (0.035, 0.065), (-0.02, 0.065)], soft=False, normal_hint=(0, 0, -1))
    hd.prism(p, Matrix(), [(-1.0, -0.5), (-1.3, -0.6), (-2.2, -0.22), (-2.2, 0.0), (-1.0, 0.0)], -0.05, 0.05, s.alloy,
             facet=False)
    return p
