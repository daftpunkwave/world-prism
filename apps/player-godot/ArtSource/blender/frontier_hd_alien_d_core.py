"""泊星者残轨场的核心托架（alien-core-cradle）：一枚回收的轨道核心部件被封存在密封托架里——“核心部件不得盗采”。

核心职责：深色六边形台座（侧面 0.6 米浅色刻度、内凹冷光环）+ 浅色甲板；核心=沿 X 的倒角长圆柱（3.6 米，标尺浅缝、
          两道深色凸环、赤道法兰上一圈冷光线、四条内嵌冷光缝透出内部微光，两端同心环端面与冷光环）；
          两组夹箍（深色圆环 + 浅色鞍座 + 两侧弯臂在顶上合拢于浅色锁块，锁块挂封签）；细合金肋六角笼（立柱、三道水平环、
          六根穹肋汇于冷光顶毂，正面一扇带封签锁板的笼门）；左前方一根监控柱（刻度柱身、状态冷光环、朝外的传感眼）；
          地面一圈十根低矮六角警戒桩（冷光桩顶）；正面一只检视台。
交互契约：正面朝 −Y；挂点 socket.work.0（台座正面检视位，地面）、socket.work.1（台座背面检视位，地面）、socket.glow.0（核心中心）；
          返回 kit_hd.finish_hd 的 (obj, attachments)。
约束与禁忌：不用玻璃，笼子只由细肋构成；冷光只在光缝、光环、桩顶与端口；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_hd_alien_d_kit as kd
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_core_parts import facet_small_boxes

KEY = "alien-core-cradle"
PLINTH_FLAT, DECK_FLAT = 5.2, 4.6
DECK_Z = 0.62
CZ = 2.05                 # 核心轴高
CORE_R = 0.86            # 中段半径；两级台阶 0.76（x=1.0..1.28，夹箍处）与 0.64
CLAMP_X, CLAMP_R = 1.14, 0.77
HUB_Z = 4.6
# 灯笼形细肋笼的肋线 (r, z)：自甲板起微鼓，再收拢到顶毂（次肋只到顶环 CAGE_RIB[3]）。
CAGE_RIB = [(2.12, 0.6), (2.3, 1.35), (2.32, 2.6), (2.12, 3.4), (1.6, 4.0), (0.85, 4.42), (0.2, HUB_Z)]
POST_R, MONITOR_POST = 3.95, 3   # 警戒桩环半径；第 3 根（216°，左前）换成监控柱


def _plinth(p) -> None:
    ak.hex_base(p, (0.0, 0.0), PLINTH_FLAT, -0.5, 0.42, p.roof, 0.1)
    rc = DECK_FLAT / math.sqrt(3.0)
    prof = [(0.0, 0.36), (rc, 0.36), (rc, 0.45), (rc - 0.05, 0.45), (rc - 0.05, 0.5), (rc, 0.5), (rc, 0.57), (rc - 0.05, DECK_Z),
            (0.0, DECK_Z)]
    ft.lathe(p, prof, [p.wall, p.wall, p.wall, p.glow, p.wall, p.wall, p.wall, p.wall], 6, soft=False)
    # 台座侧面刻度：每条边 0.6 米节距，中点与 ±1.8 米为长刻度（浅色，贴在深色侧面上）。
    r_in = PLINTH_FLAT / 2
    for k in range(6):
        a = math.radians(30.0 + 60.0 * k)
        out = Vector((math.cos(a), math.sin(a), 0.0))
        along = Vector((-out.y, out.x, 0.0))
        for m in range(-2, 3):
            major = m % 3 == 0
            h = 0.26 if major else 0.14
            q = out * (r_in + 0.008) + along * (m * ak.PITCH) + Vector((0.0, 0.0, 0.3 - h / 2))
            hd.oblock(p, Matrix.Translation(q) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.03, 0.05 if major else 0.035, h), p.wall,
                      facet=True)


def _core(p) -> None:
    """核心：中段标尺圆柱（内嵌冷光缝、两道深色凸环）→ 两级收分台阶环 → 深色端环 → 同心环端面（内凹冷光环 + 发光毂环）；
    赤道一圈深色法兰，法兰外缘一线冷光。"""
    st = ak.ruler_stations(-1.0, 1.0, lambda s: CORE_R, origin=-0.9, win=(-0.78, 0.78), rib_proud=0.05)
    right = [(1.0, CORE_R, False, "alloy"), (1.0, 0.76, False, "hull"), (1.28, 0.76, False, "alloy"), (1.28, 0.81, False, "alloy"),
             (1.34, 0.81, False, "alloy"), (1.34, 0.64, False, "hull"), (1.58, 0.64, False, "alloy"), (1.58, 0.68, False, "alloy"),
             (1.66, 0.68, False, "alloy"), (1.69, 0.6, False, "alloy"), (1.69, 0.5, False, "alloy"), (1.65, 0.5, False, "light"),
             (1.65, 0.4, False, "alloy"), (1.71, 0.4, False, "alloy"), (1.71, 0.3, False, "hull"), (1.77, 0.3, False, "hull"),
             (1.83, 0.24, False, "light"), (1.83, 0.12, False, "hull"), (1.83, 0.0, False, "hull")]
    stations = ak.mirror_stations(right) + st[1:-1] + right
    bands = [(a - 6.0, a + 6.0) for a in (45.0, 135.0, 225.0, 315.0)]
    ak.shell(p, stations, ak.angle_ring(16, bands, 0.0), ak.x_axis(CZ), inset=0.05, soft=False)
    kd.ring_x(p, (0.0, 0.0, CZ), CORE_R - 0.04, 1.12, 0.1, [p.roof, p.roof, p.glow, p.roof, p.roof, p.roof], 24)


def _clamps(p) -> None:
    """两组夹箍：深色圆环 + 浅色鞍座（坐在甲板上）+ 两侧弯臂在顶部合拢于浅色锁块，锁块正面挂封签。"""
    rot = Matrix.Rotation(math.pi / 2, 4, "Z")
    cradle = [(-0.82, DECK_Z - 0.05), (0.82, DECK_Z - 0.05), (0.82, 1.62), (0.6, 1.34), (0.32, 1.19), (0.0, 1.13), (-0.32, 1.19),
              (-0.6, 1.34), (-0.82, 1.62)]
    for sx in (-1, 1):
        x = sx * CLAMP_X
        kd.ring_x(p, (x, 0.0, CZ), CLAMP_R, 0.95, 0.11, p.roof, 16)
        hd.prism(p, Matrix.Translation((x, 0.0, 0.0)) @ rot, list(reversed(cradle)), -0.18, 0.18, p.wall, facet=False)
        for sy in (-1, 1):
            ctrl = [(sy * 1.28, DECK_Z + 0.12), (sy * 1.2, 1.35)]
            ctrl += [(sy * 1.03 * math.cos(math.radians(a)), CZ + 1.03 * math.sin(math.radians(a))) for a in (-10.0, 25.0, 55.0, 80.0)]
            ctrl.append((sy * 0.12, CZ + 1.07))
            pts = [Vector((x, y, z)) for y, z in ctrl]
            kd.strut(p, pts, (0.06, 0.1), (0.05, 0.08), p.roof, hint=(1.0, 0.0, 0.0), samples=3)
            hd.oblock(p, Matrix.Translation((x, sy * 1.28, DECK_Z + 0.12)), (0, 0, 0), (0.3, 0.26, 0.24), p.wall, facet=True)
        hd.oblock(p, Matrix.Translation((x, 0.0, CZ + 1.08)), (0, 0, 0), (0.32, 0.42, 0.24), p.wall)
        kd.seal_tag(p, (x, -0.21, CZ + 1.04), (0.0, -1.0, -0.25), 0.11)


def _rib_point(a: float, r: float, z: float) -> Vector:
    return Vector((r * math.cos(a), r * math.sin(a), z))


def _cage(p) -> None:
    """灯笼形细肋笼：12 根合金细肋（六根主肋落在浅色肋脚上）自甲板微鼓再收拢到冷光顶毂，两道 12 边水平环、
    顶环六处浅色节点；正面 270° 肋上一块锁板 + 封签，左右一道门闩横杆。"""
    for k in range(12):
        a = math.radians(30.0 * k)
        main = k % 2 == 0
        rib = CAGE_RIB if main else CAGE_RIB[:4]
        path = ft.curve([_rib_point(a, r, z) for r, z in rib], 4)
        d = (math.cos(a), math.sin(a), 0.0)
        w, h = (0.08, 0.07) if main else (0.045, 0.045)
        ft.sweep(p, path, (h / 2, w / 2), p.roof, profile=kd.BAR, soft=False, normal_hint=d)
        if main:
            r0, z0 = CAGE_RIB[0]
            kd.hex_lathe(p, _rib_point(a, r0, 0.0), [(0.0, DECK_Z - 0.02), (0.17, DECK_Z - 0.02), (0.17, DECK_Z + 0.12),
                                                     (0.11, DECK_Z + 0.2), (0.0, DECK_Z + 0.2)], p.wall, start=a)
            r3, z3 = CAGE_RIB[3]
            hd.oblock(p, Matrix.Translation(_rib_point(a, r3, z3)) @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0), (0.14, 0.2, 0.2), p.wall,
                      facet=True)
    for r, z, w in ((CAGE_RIB[1][0], CAGE_RIB[1][1], 0.035), (CAGE_RIB[2][0], CAGE_RIB[2][1], 0.035), (CAGE_RIB[3][0], CAGE_RIB[3][1], 0.06)):
        ring = [_rib_point(math.radians(30.0 * k), r, z) for k in range(12)]
        ft.sweep(p, ring, (w / 2, w / 2), p.roof, profile=kd.BAR, soft=False, normal_hint=(0, 0, 1), closed=True)
    prof = [(0.0, HUB_Z - 0.12), (0.26, HUB_Z - 0.12), (0.3, HUB_Z - 0.04), (0.3, HUB_Z + 0.06), (0.22, HUB_Z + 0.12),
            (0.13, HUB_Z + 0.12), (0.13, HUB_Z + 0.2), (0.0, HUB_Z + 0.2)]
    kd.hex_lathe(p, (0.0, 0.0, 0.0), prof, [p.roof, p.roof, p.wall, p.wall, p.wall, p.glow, p.glow])
    # 笼门锁：270° 肋（正面）上一块浅色锁板 + 封签；240°–300° 两主肋间一道门闩横杆。
    zl = 2.0
    rl = CAGE_RIB[2][0] + 0.02
    lock = _rib_point(math.radians(270.0), rl + 0.04, zl)
    hd.oblock(p, Matrix.Translation(lock), (0, 0, 0), (0.3, 0.08, 0.4), p.wall, facet=True)
    kd.seal_tag(p, lock + Vector((0.0, -0.04, -0.04)), (0.0, -1.0, 0.0), 0.1)
    kd.bar(p, _rib_point(math.radians(240.0), rl, zl + 0.1), _rib_point(math.radians(300.0), rl, zl + 0.1), 0.05, 0.05, p.roof)


def _monitor(p, x: float, y: float, face) -> None:
    """监控柱：深色六角底座 + 收分浅色刻度柱身（中段冷光带）+ 顶部状态冷光环 + 朝外的传感眼（深色镜筒、冷光镜环）。"""
    ak.hex_base(p, (x, y), 0.9, -0.3, 0.2, p.roof, 0.05)
    prof, seg = ak.ruler_profile(lambda z: 0.22 - 0.025 * z, 0.2, 3.5, p.wall, p.roof, p.glow, lights=[(1.6, 0.1)])
    prof = [(0.0, 0.2)] + prof + [(0.2, 3.56), (0.2, 3.66), (0.16, 3.66), (0.16, 3.76), (0.0, 3.76)]
    ft.lathe(p, prof, [p.wall] + seg + [p.roof, p.glow, p.glow, p.roof, p.roof], 6, center=(x, y, 0.0), soft=False)
    d = Vector(face).normalized()
    head = Vector((x, y, 3.97))
    yaw = math.atan2(d.y, d.x)
    hd.oblock(p, Matrix.Translation(head) @ Matrix.Rotation(yaw, 4, "Z"), (0, 0, 0), (0.46, 0.34, 0.44), p.wall)
    ft.lathe(p, [(0.0, 0.0), (0.15, 0.0), (0.15, 0.16), (0.12, 0.2), (0.1, 0.2), (0.1, 0.18), (0.0, 0.18)],
             [p.roof, p.roof, p.roof, p.glow, p.glow, p.roof], 12, matrix=ak.axis(head + d * 0.2, d), soft=False)
    ak.rod(p, head + Vector((0, 0, 0.2)), head + Vector((0, 0, 0.75)), 0.02, p.roof, 6)


def _console(p, x: float, y: float) -> None:
    """检视台：六角底座 + 收分六角立柱（一道冷光环）+ 朝 −Y 斜置的浅色六角台面与冷光读数面。"""
    ak.hex_base(p, (x, y), 0.8, -0.2, 0.1, p.roof, 0.04)
    kd.hex_lathe(p, (x, y, 0.0), [(0.0, 0.08), (0.2, 0.08), (0.17, 0.62), (0.15, 0.62), (0.15, 0.68), (0.165, 0.68), (0.15, 0.94),
                                  (0.0, 0.94)], [p.wall, p.wall, p.wall, p.glow, p.wall, p.wall, p.wall])
    m = Matrix.Translation((x, y, 1.02)) @ Matrix.Rotation(math.radians(35.0), 4, "X")
    ak.plate(p, ak.hexagon(0.13), -0.22, -0.03, p.roof, bottom=True, m=m)
    ak.plate(p, ak.hexagon(0.34), -0.04, 0.03, p.wall, chamfer=0.02, bottom=True, m=m)
    ak.plate(p, ak.hexagon(0.24), 0.02, 0.035, p.glow, m=m)


def core_cradle():
    """核心托架：台座 + 核心 + 夹箍 + 细肋笼 + 监控柱 + 警戒桩环 + 检视台。"""
    p = ak.new_piece(KEY)
    _plinth(p)
    _core(p)
    _clamps(p)
    _cage(p)
    _console(p, 0.0, -2.98)
    for k in range(10):
        a = math.radians(90.0 + 18.0 + 36.0 * k)
        if k == MONITOR_POST:
            _monitor(p, POST_R * math.cos(a), POST_R * math.sin(a), (math.cos(a), math.sin(a), 0.0))
        else:
            kd.warning_post(p, POST_R * math.cos(a), POST_R * math.sin(a), yaw=a)
    facet_small_boxes(p)
    p.socket("socket.work.0", (0.0, -3.62, 0.0))
    p.socket("socket.work.1", (0.0, 3.2, 0.0))
    p.socket("socket.glow.0", (0.0, 0.0, CZ))
    return hd.finish_hd(p, rust_height=0.4, hard_angle=25.0)
