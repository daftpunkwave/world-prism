"""泊星者残轨场起重机（alien-gantry-crane）的挂件：行走小车、磁吊与回收残骸板、悬臂操作舱与爬梯、动力单元与导管。

核心职责：小车=四只深色行走台车 + 倒角八边浅色车体（两侧冷光条）+ 顶部深色卷筒与浅色支座 + 伸入两梁间的滑轮座；
          磁吊=四根吊索 → 六角吊梁（冷光环）→ 三根吊杆 → 倒角圆盘电磁铁（下缘一圈冷光环、底面冷光环、顶部浅色毂与径向肋），
          吸着一块弯曲的轨道舱壳残片（浅色蒙皮 + 深色肋、撕裂缺角）；操作舱=倒角八边截面标尺舱（两侧与鼻端冷光窗带）
          由托架与斜撑悬挑在支腿上，舱底一架带六角护圈的爬梯落到格栅垫上；动力单元=六角标尺柜体（冷光带与状态条）。
交互契约：由 frontier_hd_alien_d_crane.gantry_crane 调用，写入同一 Piece；常量 POD_*、LAD_*、PWR 供挂点使用。
约束与禁忌：冷光只在光条、光环、端口；吊着的残片顶面与电磁铁底面相接（不悬空）；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_hd_alien_d_kit as kd
import frontier_kit as ft
import kit_hd as hd

POD_Y, POD_Z = -2.2, 8.45
POD_S0, POD_S1 = -7.25, -5.0
POD = [(0.95, -0.45), (0.95, 0.42), (0.55, 0.92), (-0.55, 0.92), (-0.95, 0.42), (-0.95, -0.45), (-0.5, -0.92), (0.5, -0.92)]
LAD_X, LAD_Y = -5.6, -2.35
PWR = (5.5, -2.9)
MAG_Z0, MAG_TOP = 4.53, 5.3
YOKE_Z0, YOKE_Z1 = 6.75, 7.35


def _octagon(hx: float, hy: float, c: float, cx: float = 0.0, cy: float = 0.0) -> list:
    return [(cx + x, cy + y) for x, y in kd.chamfer_rect(hx, hy, c)]


def trolley(p, tx: float, g1: float, gy: float) -> None:
    z0 = g1 + 0.09
    for sx in (-1, 1):
        for sy in (-1, 1):
            hd.oblock(p, Matrix.Translation((tx + sx * 0.95, sy * gy, z0 + 0.2)), (0, 0, 0), (0.85, 0.36, 0.4), p.roof)
            ak.light_dot(p, (tx + sx * 0.95, sy * (gy + 0.181), z0 + 0.22), (0, sy, 0), 0.07, 0.02, 6)
    hd.oblock(p, Matrix.Translation((tx, 0.0, g1 + 0.18)), (0, 0, 0), (1.1, 0.9, 0.7), p.roof)
    body = _octagon(1.35, 1.6, 0.42, tx, 0.0)
    ak.plate(p, body, g1 + 0.48, g1 + 1.45, p.wall, chamfer=0.16, taper=0.08)
    ak.plate(p, ak.inset_polygon(body, 0.3), g1 + 1.4, g1 + 1.55, p.roof, chamfer=0.04)
    for sy in (-1, 1):
        hd.oblock(p, Matrix.Translation((tx, sy * 1.555, g1 + 0.92)), (0, 0, 0), (1.5, 0.03, 0.07), p.glow, facet=True)
    for sx in (-1, 1):
        hd.oblock(p, Matrix.Translation((tx + sx * 1.305, 0.0, g1 + 0.92)), (0, 0, 0), (0.03, 1.2, 0.07), p.glow, facet=True)
    # 顶部卷筒（沿 Y）：浅色法兰 + 深色绕索；两只浅色支座。
    zc = g1 + 1.92
    prof = [(0.0, -0.95), (0.47, -0.95), (0.47, -0.82), (0.39, -0.82), (0.39, 0.82), (0.47, 0.82), (0.47, 0.95), (0.0, 0.95)]
    ft.lathe(p, prof, [p.wall, p.wall, p.wall, p.roof, p.wall, p.wall, p.wall], 14, matrix=ak.axis((tx, 0.0, zc), (0, 1, 0)), soft=False)
    for sy in (-1, 1):
        ak.plate(p, _octagon(0.42, 0.16, 0.08, tx, sy * 1.12), g1 + 1.5, zc + 0.3, p.wall, chamfer=0.08)
        ak.light_dot(p, (tx, sy * 1.281, zc), (0, sy, 0), 0.1, 0.02, 6)


def lifter(p, tx: float, g1: float) -> None:
    """吊索、六角吊梁、吊杆、电磁铁与被吸住的残骸板。"""
    for dx in (-0.3, 0.3):
        for dy in (-0.22, 0.22):
            ft.tube(p, (tx + dx, dy, g1 - 0.12), (tx + dx, dy, YOKE_Z1 - 0.05), 0.035, p.roof, 6, soft=False)
    prof = [(0.0, YOKE_Z0), (0.45, YOKE_Z0), (0.6, YOKE_Z0 + 0.13), (0.6, 7.0), (0.56, 7.0), (0.56, 7.08), (0.6, 7.08), (0.6, 7.2),
            (0.5, YOKE_Z1), (0.0, YOKE_Z1)]
    kd.hex_lathe(p, (tx, 0.0, 0.0), prof, [p.wall, p.wall, p.wall, p.wall, p.glow, p.wall, p.wall, p.wall, p.wall])
    ft.tube(p, (tx, 0.0, MAG_TOP + 0.3), (tx, 0.0, YOKE_Z0 + 0.05), 0.16, p.roof, 8, soft=False)
    for k in range(3):
        a = math.radians(90.0 + 120.0 * k)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        ak.rod(p, Vector((tx, 0.0, YOKE_Z0 + 0.05)) + d * 0.36, Vector((tx, 0.0, MAG_TOP - 0.02)) + d * 0.92, 0.05, p.roof, 6)
    # 电磁铁：底面冷光环（被残片挡住大半）、下缘内凹冷光带、带两道浅缝的深色轮缘、浅色顶毂。
    prof = [(0.0, MAG_Z0 + 0.03), (1.1, MAG_Z0 + 0.03), (1.12, MAG_Z0), (1.4, MAG_Z0), (1.5, 4.62), (1.5, 4.7), (1.56, 4.75),
            (1.56, 4.86), (1.535, 4.86), (1.535, 4.9), (1.56, 4.9), (1.56, 4.97), (1.535, 4.97), (1.535, 5.01), (1.56, 5.01),
            (1.56, 5.08), (1.45, 5.2), (1.0, MAG_TOP), (0.75, MAG_TOP), (0.75, 5.58), (0.55, 5.72), (0.0, 5.72)]
    r, w, g = p.roof, p.wall, p.glow
    slots = [r, r, g, r, g, r, r, r, r, r, r, r, r, r, r, r, r, r, w, w, w]
    ft.lathe(p, prof, slots, 24, center=(tx, 0.0, 0.0), soft=False)
    for k in range(6):
        a = math.radians(30.0 + 60.0 * k)
        q = Vector((tx + math.cos(a) * 1.1, math.sin(a) * 1.1, 5.27))
        hd.oblock(p, Matrix.Translation(q) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.7, 0.09, 0.14), p.wall, facet=True)
    _wreck_panel(p, tx)


def _wreck_panel(p, tx: float) -> None:
    """被吸住的轨道舱壳残片：沿 X 弯曲（凸面朝上，顶点贴电磁铁底面），浅色蒙皮 + 深色横肋，一角撕裂缺失。"""
    cols, rows = 11, 5
    top = MAG_Z0 - 0.012
    thick = 0.16

    def z_of(u):
        return top - 0.12 * u * u

    jag = {(0, 10): (-0.4, 0.25), (1, 10): (-0.55, 0.0), (0, 9): (-0.12, 0.3), (2, 10): (-0.18, 0.0), (4, 0): (0.15, -0.1)}
    grid = []
    for r in range(rows):
        row = []
        for c in range(cols):
            u, v = -2.3 + 4.6 * c / (cols - 1), -1.5 + 3.0 * r / (rows - 1)
            du, dv = jag.get((r, c), (0.0, 0.0))
            u += du
            v += dv
            row.append((tx + u, v, z_of(u)))
        grid.append(row)
    ft.panel(p, grid, thick, p.wall, soft=False, skip=lambda r, c: (r, c) == (0, 9))
    for u in (-1.75, -1.0, 1.0):
        z = z_of(u)
        kd.bar(p, (tx + u, -1.45, z + 0.015), (tx + u, 1.45, z + 0.015), 0.12, 0.08, p.roof)
    # 舱壳内侧的深色弯肋（沿 X，贴着板底），撕裂一侧较短。
    for v, u1 in ((-1.05, 1.5), (0.0, 2.15), (1.05, 2.15)):
        path = [Vector((tx + u, v, z_of(u) - thick - 0.15)) for u in [-2.2 + (u1 + 2.2) * k / 6 for k in range(7)]]
        ft.sweep(p, path, (0.17, 0.06), p.roof, profile=kd.BAR, soft=False, normal_hint=(0, 0, 1))


def pod(p, leg_x: float, member_y: float, tie_y: float, tie_z: float) -> None:
    """悬臂操作舱：标尺舱体 + 冷光窗带 + 托架 + 斜撑 + 舱顶天线 + 爬梯（六角护圈）+ 格栅垫。"""
    bands = (kd.band_angles(-0.95, 0.02, 0.3), kd.band_angles(0.95, 0.02, 0.3))
    kd.seamed_beam(p, POD, (0.0, POD_Y, POD_Z), kd.X_AXIS, POD_S0, POD_S1, win=(POD_S0 + 0.2, POD_S1 - 0.1), bands=bands,
                   cap0=(0.08, 0.9), cap1=(0.28, 0.76), belly=(235.0, 305.0), phase=POD_S0 + 0.3)
    nose = POD_S1 + 0.28
    hd.oblock(p, Matrix.Translation((nose + 0.004, POD_Y, POD_Z + 0.12)), (0, 0, 0), (0.03, 1.15, 0.2), p.glow, facet=True)
    # 托架（包住支腿）与斜撑（落到支腿中部横撑节点上方）。
    ak.plate(p, _octagon(0.39, 0.55, 0.16, leg_x + 0.12, member_y - 0.05), POD_Z - 0.8, POD_Z + 0.8, p.wall, chamfer=0.1, bottom=True)
    kd.strut(p, [(-6.55, POD_Y + 0.3, POD_Z - 0.86), (leg_x + 0.05, tie_y, tie_z)], (0.1, 0.1), (0.08, 0.08), p.roof)
    ak.rod(p, (-6.7, POD_Y + 0.2, POD_Z + 0.85), (-6.7, POD_Y + 0.2, POD_Z + 1.75), 0.03, p.roof, 6)
    kd.hex_lathe(p, (-6.7, POD_Y + 0.2, 0.0), [(0.0, POD_Z + 1.72), (0.07, POD_Z + 1.72), (0.07, POD_Z + 1.86), (0.0, POD_Z + 1.86)], p.glow)
    # 爬梯：两根深色梯边 + 浅色踏棍（0.3 米）+ 三道六角护圈与两根护条；脚下格栅垫。
    zt = POD_Z - 0.85
    for sx in (-1, 1):
        kd.bar(p, (LAD_X + sx * 0.24, LAD_Y, -0.05), (LAD_X + sx * 0.24, LAD_Y, zt), 0.06, 0.07, p.roof, hint=(0.0, -1.0, 0.0))
    for k in range(1, int(zt / 0.3)):
        z = 0.3 * k
        kd.bar(p, (LAD_X - 0.24, LAD_Y, z), (LAD_X + 0.24, LAD_Y, z), 0.035, 0.035, p.wall)
    hoop = [(-0.24, 0.0), (-0.42, -0.35), (-0.3, -0.72), (0.3, -0.72), (0.42, -0.35), (0.24, 0.0)]
    for z in (2.4, 4.2, 6.0):
        path = [Vector((LAD_X + hx, LAD_Y + hy, z)) for hx, hy in hoop]
        ft.sweep(p, path, (0.03, 0.025), p.wall, profile=kd.BAR, soft=False, normal_hint=(0, 0, 1))
    for hx in (-0.3, 0.3):
        kd.bar(p, (LAD_X + hx, LAD_Y - 0.72, 2.37), (LAD_X + hx, LAD_Y - 0.72, 6.03), 0.04, 0.03, p.roof, hint=(0.0, -1.0, 0.0))
    ak.hex_base(p, (LAD_X, LAD_Y - 0.3), 1.3, -0.2, 0.08, p.trim, 0.03)


def power(p, a, t, n, leg_x: float, member_r) -> None:
    """动力单元（地面六角标尺柜体）+ 沿右榀前腿内侧下行的两根导管与卡箍。"""
    x, y = PWR
    ak.hex_base(p, (x, y), 2.0, -0.35, 0.22, p.roof, 0.06)
    prof, seg = ak.ruler_profile(lambda z: 0.92 - 0.04 * (z - 0.2), 0.2, 1.52, p.wall, p.roof, p.glow, lights=[(1.22, 0.07)])
    prof = [(0.0, 0.2)] + prof + [(0.72, 1.6), (0.72, 1.7), (0.0, 1.7)]
    ft.lathe(p, prof, [p.wall] + seg + [p.roof, p.roof, p.roof], 6, center=(x, y, 0.0), soft=False)
    for dx in (-0.2, 0.0, 0.2):
        hd.oblock(p, Matrix.Translation((x + dx, y - 0.778, 0.85)), (0, 0, 0), (0.06, 0.03, 0.34), p.glow, facet=True)
    ak.light_dot(p, (x - 0.2, y, 1.701), (0, 0, 1), 0.12, 0.02, 6)
    a = Vector(a)
    inward = Vector((-math.copysign(1.0, leg_x), 0.0, 0.0))
    s_top = (13.15 - a.z) / t.z   # 导管上端进入鞍座底面处的弧长

    def on(s, off):
        return a + t * s + inward * (member_r(s)[1] + 0.13) + n * off

    for k, off in enumerate((-0.11, 0.11)):
        end = Vector((x + 0.3, y + (0.12 if k else -0.12), 1.62))
        pts = [on(s_top, off), on(5.5, off), on(1.5, off), on(1.5, off) + Vector((-0.45, 0.1, 0.25)), end + Vector((0.25, 0.0, 0.32)), end]
        ak.conduit(p, pts, 0.065 if k == 0 else 0.05, p.roof)
    for k in range(1, 7):
        s = 1.8 * k
        q = a + t * s + inward * (member_r(s)[1] + 0.1)
        hd.oblock(p, ak.frame(q, inward, t), (0, 0, 0), (0.3, 0.09, 0.36), p.roof, facet=True)
