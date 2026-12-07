"""泊星者残轨场起重机（alien-gantry-crane）：用回收的轨道电梯导轨重新立起的门式起重机。

核心职责：两榀 A 形支腿（每榀两根回收轨道梁：外侧导向槽里一条冷光线、两侧 0.6 米节距的浅色标尺刻度），由精密的浅色节点
          套环（中间一道冷光环）、中部横撑与顶部鞍座连接；支腿落在深色六边形垫座 + 浅色靴座上，每只脚两根外撑脚；
          鞍座托起两根倒角箱形主梁（0.6 米浅缝、1.8 米深色凸环、外侧一条内嵌冷光带、深色梁腹），后梁外侧挂格栅走道；
          小车、磁吊与残骸板、操作舱与爬梯、动力单元与导管、线缆盘见 frontier_hd_alien_d_crane_parts。
交互契约：跨度沿局部 X（支腿中心 x=±7.6），正面朝 −Y；挂点 socket.work.0（操作舱爬梯脚）、socket.work.1（动力单元前）、
          socket.glow.0（磁吊下缘光环）、socket.glow.1（操作舱窗带）；返回 kit_hd.finish_hd 的 (obj, attachments)。
约束与禁忌：不用涂漆、锈蚀、波纹板、铆钉与木构；冷光只在光线、光环与端口；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_hd_alien_d_crane_parts as cp
import frontier_hd_alien_d_kit as kd
import kit_hd as hd
from buildings_hd_core_parts import facet_small_boxes

KEY = "alien-gantry-crane"
LEG_X = 7.6
FOOT_Y, FOOT_Z = 3.4, 0.5
TOP_Y, TOP_Z = 0.62, 13.35
R_BOT, R_TOP = (0.30, 0.24), (0.22, 0.18)
TIE_Z = 5.2
G0, GH = 14.35, 0.62          # 主梁底面与半高
G1 = G0 + 2 * GH              # 主梁顶面
GIRDER_Y, GIRDER_HW, GIRDER_X = 1.0, 0.42, 9.15
TX = 1.2                      # 小车与磁吊位置
LENGTH = math.hypot(FOOT_Y - TOP_Y, TOP_Z - FOOT_Z)
SADDLE = [(0.8, -0.2), (0.8, 0.6), (-0.8, 0.6), (-0.8, -0.2), (-0.42, -0.65), (0.42, -0.65)]


def member_y(z: float) -> float:
    """支腿轨道梁中心线在高度 z 处的 |y|。"""
    return FOOT_Y + (TOP_Y - FOOT_Y) * (z - FOOT_Z) / (TOP_Z - FOOT_Z)


def member_s(z: float) -> float:
    return (z - FOOT_Z) / (TOP_Z - FOOT_Z) * LENGTH


def member_r(s: float):
    f = s / LENGTH
    return R_BOT[0] + (R_TOP[0] - R_BOT[0]) * f, R_BOT[1] + (R_TOP[1] - R_BOT[1]) * f


def _foot(p, x: float, y: float) -> None:
    """支脚：深色六边形垫座（埋入 0.5 米）+ 浅色六角靴座（内凹冷光环）+ 两根外撑脚落在小垫座与千斤顶上。"""
    sx, sy = math.copysign(1.0, x), math.copysign(1.0, y)
    ak.hex_base(p, (x, y), 1.7, -0.5, 0.28, p.roof, 0.08)
    prof = [(0.0, 0.26), (0.66, 0.26), (0.66, 0.6), (0.61, 0.6), (0.61, 0.68), (0.66, 0.68), (0.66, 0.84), (0.5, 1.0), (0.0, 1.0)]
    kd.hex_lathe(p, (x, y, 0.0), prof, [p.wall, p.wall, p.wall, p.glow, p.wall, p.wall, p.wall, p.wall])
    base = Vector((x, y, 0.0))
    for d, length in ((Vector((sx, 0.0, 0.0)), 1.45), (Vector((0.0, sy, 0.0)), 0.95)):
        q = base + d * length
        ak.hex_base(p, (q.x, q.y), 0.62, -0.35, 0.24, p.roof, 0.05)
        kd.hex_lathe(p, (q.x, q.y, 0.0), [(0.0, 0.22), (0.15, 0.22), (0.15, 0.44), (0.11, 0.5), (0.0, 0.5)], p.wall)
        kd.strut(p, [base + d * 0.45 + Vector((0, 0, 0.66)), q + Vector((0, 0, 0.47))], (0.15, 0.12), (0.1, 0.09), p.roof)


def _a_frame(p, x: float) -> dict:
    """一榀 A 形支腿：两根回收轨道梁 + 节点套环 + 中部横撑与中心节点 + 鞍座；返回两根梁的标架（供挂件使用）。"""
    frames = {}
    for sy in (-1, 1):
        a = Vector((x, sy * FOOT_Y, FOOT_Z))
        b = Vector((x, sy * TOP_Y, TOP_Z))
        hint = (0.0, sy * (TOP_Z - FOOT_Z), FOOT_Y - TOP_Y)
        t, n, bn, _ = kd.rail_member(p, a, b, R_BOT, R_TOP, hint)
        frames[sy] = (a, t, n)
        for z, length in ((TIE_Z - 0.32, 0.64), (12.1, 0.7), (1.35, 0.5)):
            s = member_s(z)
            kd.sleeve(p, a, t, n, s, length, *member_r(s))
        _foot(p, x, sy * FOOT_Y)
    # 中部横撑（倒角方截面标尺梁）+ 中心六角节点（两侧冷光点）。
    half = member_y(TIE_Z) - 0.3
    kd.seamed_beam(p, kd.chamfer_rect(0.19, 0.23, 0.07), (x, 0.0, TIE_Z), kd.Y_AXIS, -half, half, cap0=(0.05, 0.9), phase=0.3)
    kd.hex_lathe(p, (x, 0.0, TIE_Z), [(0.0, -0.34), (0.27, -0.34), (0.38, -0.23), (0.38, 0.23), (0.27, 0.34), (0.0, 0.34)], p.wall,
                 direction=(1.0, 0.0, 0.0))
    for sx in (-1, 1):
        ak.light_dot(p, (x + sx * 0.341, 0.0, TIE_Z), (sx, 0.0, 0.0), 0.12, 0.02, 6)
    # 鞍座：沿 Y 的梯形截面标尺梁，两侧内嵌冷光带；主梁坐在其顶面 z=G0。
    bands = (kd.band_angles(0.8, 0.12, 0.3), kd.band_angles(-0.8, 0.12, 0.3))
    kd.seamed_beam(p, SADDLE, (x, 0.0, G0 - 0.6), kd.Y_AXIS, -2.0, 2.0, win=(-1.75, 1.75), bands=bands, cap0=(0.14, 0.82),
                   cap_slot="hull")
    _gusset(p, x)
    return frames


def _gusset(p, x: float) -> None:
    """A 形顶部的浅色节点板：两边藏在轨道梁里，中间开一只六边形“眼”，眼内衬一圈冷光环。"""
    m = Matrix.Translation((x, 0.0, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Z")
    ys = member_y(11.1)
    outer = [(-0.6, G0 - 1.19), (0.6, G0 - 1.19), (ys, 11.1), (0.5, 9.85), (-0.5, 9.85), (-ys, 11.1)]
    cz = 11.4

    def hexagon(r):
        return [(r * math.cos(math.radians(a)), cz + r * math.sin(math.radians(a))) for a in (120, 60, 0, 300, 240, 180)]

    ak.ring_frame(p, m, outer, hexagon(0.55), -0.05, 0.05, p.wall)
    ak.ring_frame(p, m, hexagon(0.57), hexagon(0.43), -0.035, 0.035, p.glow)


def _bridge(p) -> None:
    """两根倒角箱形主梁 + 顶面行走轨 + 端部缓冲头；后梁外侧挂格栅走道与栏杆（三角托架每 1.8 米一只）。"""
    gp = kd.chamfer_rect(GIRDER_HW, GH, 0.14)
    for sy in (-1, 1):
        y = sy * GIRDER_Y
        kd.seamed_beam(p, gp, (0.0, y, G0 + GH), kd.X_AXIS, -GIRDER_X, GIRDER_X, win=(-8.75, 8.75),
                       bands=(kd.band_angles(sy * GIRDER_HW, 0.06, 0.2),), cap0=(0.16, 0.78), belly=(228.0, 312.0))
        hd.oblock(p, Matrix.Translation((0.0, y, G1 + 0.04)), (0, 0, 0), (2 * GIRDER_X - 0.3, 0.16, 0.1), p.roof, facet=True)
        for sx in (-1, 1):
            end = Vector((sx * (GIRDER_X + 0.16), y, G0 + GH - 0.1))
            kd.hex_lathe(p, end, [(0.0, -0.02), (0.22, -0.02), (0.22, 0.2), (0.16, 0.26), (0.0, 0.26)], p.roof, direction=(sx, 0, 0))
            ak.light_dot(p, end + Vector((sx * 0.261, 0, 0)), (sx, 0, 0), 0.1, 0.02, 6)
    # 走道：后梁外侧，格栅面 z=G1-0.12，三角托架 + 立柱 + 双道扶手。
    y0, y1 = GIRDER_Y + GIRDER_HW, GIRDER_Y + GIRDER_HW + 0.72
    zd = G1 - 0.12
    hd.oblock(p, Matrix.Translation((0.0, (y0 + y1) / 2, zd - 0.03)), (0, 0, 0), (17.2, y1 - y0, 0.06), p.trim, facet=True)
    rot = Matrix.Rotation(math.pi / 2, 4, "Z")
    xs = [-8.4 + 1.8 * k for k in range(10)]
    for x in xs:
        tri = [(y0 - 0.02, zd - 0.06), (y0 - 0.02, zd - 0.75), (y1 - 0.05, zd - 0.06)]
        hd.prism(p, Matrix.Translation((x, 0.0, 0.0)) @ rot, list(reversed(tri)), -0.04, 0.04, p.roof)
        kd.bar(p, (x, y1 - 0.04, zd - 0.06), (x, y1 - 0.04, zd + 1.05), 0.05, 0.05, p.roof, hint=(0.0, 1.0, 0.0))
    for z, w in ((zd + 1.05, 0.06), (zd + 0.55, 0.04)):
        kd.bar(p, (xs[0] - 0.03, y1 - 0.04, z), (xs[-1] + 0.03, y1 - 0.04, z), w, w, p.wall)


def gantry_crane():
    """残轨起重机：A 形回收轨道梁支腿 + 双箱形主梁 + 小车 + 磁吊残骸板 + 操作舱 + 动力单元。"""
    p = ak.new_piece(KEY, grate=True)
    frames = {x: _a_frame(p, x) for x in (-LEG_X, LEG_X)}
    _bridge(p)
    cp.trolley(p, TX, G1, GIRDER_Y)
    cp.lifter(p, TX, G1)
    # 操作舱挂在左榀前腿内侧：上下两道节点套环夹住托架。
    a, t, n = frames[-LEG_X][-1]
    for z in (cp.POD_Z + 1.0, cp.POD_Z - 1.2):
        s = member_s(z)
        kd.sleeve(p, a, t, n, s, 0.5, *member_r(s))
    cp.pod(p, -LEG_X, -member_y(cp.POD_Z), -member_y(TIE_Z + 0.25), TIE_Z + 0.25)
    # 动力单元：右榀前腿内侧两根导管从鞍座下来，进入地面六角动力单元。
    a, t, n = frames[LEG_X][-1]
    cp.power(p, a, t, n, LEG_X, member_r)
    kd.cable_drum(p, (3.4, -3.95, 0.0), 0.0)
    kd.cable_drum(p, (2.05, -4.0, 0.0), 0.12, 0.55, 0.6)
    ak.conduit(p, [(3.78, -3.95, 0.66), (4.2, -3.85, 0.35), (4.5, -3.6, 0.07), (4.75, -3.35, 0.07), (4.95, -3.15, 0.4)], 0.05, p.roof)
    facet_small_boxes(p)
    p.socket("socket.work.0", (cp.LAD_X, cp.LAD_Y - 0.95, 0.0))
    p.socket("socket.work.1", (cp.PWR[0], cp.PWR[1] - 1.25, 0.0))
    p.socket("socket.glow.0", (TX, 0.0, 4.66))
    p.socket("socket.glow.1", (-6.1, cp.POD_Y - 1.0, cp.POD_Z + 0.16))
    return hd.finish_hd(p, rust_height=0.5, hard_angle=25.0)
