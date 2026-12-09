"""根庭根拱门（flora-root-arch）与路边发光根灯（flora-glow-post）。

核心职责：根拱门——两束三股编根柱自地面螺旋上升，在约 7.6 米处交叉熔合成尖拱，交叉后的根梢再上挑成一对带叶芽的尖顶；
          柱脚外撇板根，两侧各有前后两道飞根自外侧落地撑住柱身，飞根与柱身之间张着奶油色膜翼；拱顶垂一只大发光种荚，
          拱腹两侧各挂一只小荚，飞根下再各垂一只低荚照路；柱身贴层孔菌与发光根结，拱背披苔舌，柱脚有苔垫与发光小菌。
          发光根灯——两股缠绕的弯根自四根外撇板根上升约 2.9 米，顶端回弯成牧杖钩，钩尖垂一只叶罩兜住的发光荚。
交互契约：root_arch()/glow_post() 返回 kit_hd.finish_hd 的 (对象, 附件)；对象 bld.flora-root-arch / bld.flora-glow-post。
          根拱门：通行轴沿局部 Y，跨度沿 X，净空 3.5 米宽 × 5 米以上高；槽 bark/moss/flesh/glow；
          挂点 socket.door（通道中心地面）、socket.glow.0（拱顶大荚中心）。
          根灯：荚朝 -Y（正面）垂下；槽 bark/moss/glow；挂点 socket.glow.0（荚中心）。
约束与禁忌：拱门占地 ≤ 10×4.5、埋深 ≤ 0.6；根灯 ≤ 2,500 三角面、占地 ≤ 1.6×1.6、埋深 ≤ 0.3；不做石砌、锯木、金属、直墙、
          树人脸；发光只给荚体、根结与小菌盖；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_b_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

SPREAD = 0.3
R_BASE = 0.4


def _strand_r(s: float) -> float:
    return R_BASE - 0.3 * s ** 0.85


def _bundle_r(s: float) -> float:
    """编根柱在路径参数 s 处的外包半径（股径 + 股距）。"""
    r = _strand_r(s)
    return r + SPREAD * r / R_BASE


def _arch_ctrl(s: int):
    """一侧根柱的中心线：自地下起、内收上升，过拱顶中线后继续上挑成根梢。"""
    return [Vector(q) for q in ((s * 2.95, 0.0, -0.38), (s * 2.88, 0.06 * s, 1.2), (s * 2.72, -0.05 * s, 3.0),
                                (s * 2.48, 0.0, 4.6), (s * 2.02, 0.05 * s, 5.9), (s * 1.22, 0.0, 6.9),
                                (s * 0.3, -0.03 * s, 7.45), (-s * 0.35, 0.1 * s, 7.9), (-s * 0.48, 0.16 * s, 8.35))]


def _at_z(path, z: float) -> tuple[Vector, float]:
    """沿路径（上升段）找到高度 z 处的点与路径参数。"""
    n = len(path)
    for i in range(n - 1):
        a, b = path[i], path[i + 1]
        if (a.z - z) * (b.z - z) <= 0 and abs(b.z - a.z) > 1e-6:
            t = (z - a.z) / (b.z - a.z)
            return a.lerp(b, t), (i + t) / (n - 1)
    return path[-1].copy(), 1.0


def column(p: Piece, mats: dict, rng: random.Random, s: int):
    """一侧根柱：三股编根 + 外撇板根；返回中心线路径。"""
    bark = mats["bark"]
    ctrl = _arch_ctrl(s)
    ft.braid(p, ctrl, bark, 3, _strand_r, SPREAD, 2.6, 4, 7, phase=0.7 * s)
    base = Vector((s * 2.95, 0.0, 0.0))
    out = 0.0 if s > 0 else math.pi
    for off, reach in ((0.0, 1.8), (0.85, 1.55), (-0.85, 1.5), (1.75, 1.3), (-1.75, 1.3)):
        a = out + off * s
        fk.buttress(p, base + UP * rng.uniform(1.1, 1.35), (math.cos(a), math.sin(a)), bark, rng, reach, 0.36, 0.42,
                    segments=6)
    return ft.curve(ctrl, 4)


def flying(p: Piece, mats: dict, rng: random.Random, s: int, side: int, center):
    """飞根：自柱外侧落地，弧形上升并汇入柱身；与柱身之间张一片膜翼（下缘呈弧形，带细根卷边）。返回飞根路径。"""
    bark, flesh = mats["bark"], mats["flesh"]
    ctrl = [(s * 4.25, side * 1.3, -0.4), (s * 4.35, side * 1.25, 0.6), (s * 4.1, side * 0.95, 2.1),
            (s * 3.45, side * 0.5, 3.45), (s * 2.7, side * 0.12, 4.2)]
    path = ft.root(p, ctrl, 0.22, 0.1, bark, 4, 7, rng, 0.06)
    foot = Vector((s * 4.25, side * 1.3, 0.0))
    a = math.atan2(side * 0.8, s * 0.6)
    fk.buttress(p, foot + UP * 0.45, (math.cos(a), math.sin(a)), bark, rng, 0.55, 0.15, 0.3, segments=5)
    rows, cols = 5, 5
    grid = []
    z0, z1 = 0.75, 3.7
    for i in range(rows):
        row = []
        for j in range(cols):
            t = j / (cols - 1)
            z = z0 + (z1 - z0) * i / (rows - 1)
            if i == 0:
                z += 0.75 * math.sin(math.pi * t)
            inner, s_par = _at_z(center, z)
            outer, _ = _at_z(path, z)
            d = fk.horiz(outer - inner)
            inner = inner + d * _bundle_r(s_par) * 0.55
            q = inner.lerp(outer, t)
            q += Vector((0.0, side * 0.08, 0.0)) * math.sin(math.pi * t)
            row.append(q)
        grid.append(row)
    ft.panel(p, grid, 0.03, flesh)
    ft.sweep(p, ft.curve(grid[0], 2), 0.035, bark, 5)
    return path


def arch_moss(p: Piece, mats: dict, center, s: int):
    """拱背苔舌：沿根柱上段外背贴覆，自拱肩到拱顶由宽变窄。"""
    pts = []
    for k in range(8):
        q, sp = _at_z(center, 4.6 + 2.8 * k / 7)
        n = Vector((q.x, 0.0, q.z - 4.2)).normalized()
        pts.append(q + n * _bundle_r(sp) * (0.62 + 0.08 * math.sin(k * 1.9)) + Vector((0.0, 0.08 * s * math.sin(k * 1.3), 0.0)))
    fk.tongue(p, pts, 0.75, 0.3, 0.13, mats["moss"], normal_hint=Vector((0.0, 1.0, 0.0)))


def on_column(center, z: float, yaw: float, k: float = 0.95) -> tuple[Vector, float]:
    q, sp = _at_z(center, z)
    return q + Vector((math.cos(yaw), math.sin(yaw), 0.0)) * _bundle_r(sp) * k, sp


def root_arch():
    """根拱门：跨度约 9.6 米，拱顶约 7.6 米，根梢至约 8.6 米。"""
    asset = "flora-root-arch"
    mats = fk.materials(asset, "bark", "moss", "flesh", "glow")
    bark, moss, flesh, glow = mats["bark"], mats["moss"], mats["flesh"], mats["glow"]
    p = fk.piece(asset, mats)
    rng = random.Random(7307)
    st = {}
    centers = {s: column(p, mats, rng, s) for s in (-1, 1)}
    fk.tally(p, "columns", st)
    flies = {}
    for s in (-1, 1):
        for side in (-1, 1):
            flies[(s, side)] = flying(p, mats, rng, s, side, centers[s])
    fk.tally(p, "flying", st)
    for s in (-1, 1):
        arch_moss(p, mats, centers[s], s)
        fk.rosette(p, centers[s][-1] - UP * 0.04, 0.45, moss, rng, leaves=2, lift=0.9, width=0.3)
    fk.rosette(p, Vector((0.0, 0.0, 7.85)), 1.05, moss, rng, leaves=6, lift=0.55, width=0.34, thick=0.03)
    fk.tally(p, "moss", st)
    # 拱顶一串种荚（大荚居中）+ 拱腹两只小荚 + 飞根下两只低荚
    top = Vector((0.0, 0.0, 7.62 - _bundle_r(0.78) * 0.7))
    main = fk.pod(p, top, 0.45, 1.15, 0.34, glow, moss, bark, rng, lobes=4, segments=10, hood_scale=1.12)
    for dx, dy, drop in ((0.32, 0.22, 0.2), (-0.3, -0.2, 0.32)):
        fk.pod(p, top + Vector((dx, dy, 0.05)), drop, 0.55, 0.17, glow, moss, bark, rng, lobes=3, segments=8, hood_scale=1.15)
    for s in (-1, 1):
        q, sp = _at_z(centers[s], 6.75)
        fk.pod(p, q - UP * _bundle_r(sp) * 0.7, 0.35, 0.65, 0.2, glow, moss, bark, rng, lobes=3, segments=8, hood_scale=1.15)
    for s, side in ((-1, -1), (1, 1)):
        q, _ = _at_z(flies[(s, side)], 2.7)
        fk.pod(p, q - UP * 0.12, 0.3, 0.6, 0.19, glow, moss, bark, rng, lobes=3, segments=8, hood_scale=1.15)
    fk.tally(p, "pods", st)
    # 层孔菌与发光根结
    for s in (-1, 1):
        out = 0.0 if s > 0 else math.pi
        shelves = ((1.5, out - 0.9 * s, 0.9), (2.3, out - 0.3 * s, 0.7)) if s < 0 else ((1.9, out + 0.7 * s, 0.85),)
        for k, (z, yaw, w) in enumerate(shelves):
            at, _ = on_column(centers[s], z, yaw, 0.9)
            fk.shelf(p, at, yaw, w, w * 0.62, 0.2, flesh, seed=k * 1.7 + s, segments=10, embed=0.2,
                     crust=bark if k == 0 else None)
        for z, yaw in ((2.0, -math.pi / 2 + 0.3 * s), (4.3, math.pi / 2 - 0.2 * s)):
            at, _ = on_column(centers[s], z, yaw, 0.88)
            fk.node(p, at, Vector((math.cos(yaw), math.sin(yaw), 0.15)), 0.11, glow, 8)
    fk.tally(p, "fungi+nodes", st)
    # 柱脚：苔垫、发光小菌、苍白小菌
    for s in (-1, 1):
        fk.cushion(p, (s * 3.75, 0.35 * s, 0.0), 0.75, 0.55, 0.28, moss, rng, yaw=0.4 * s, segments=10)
        fk.cushion(p, (s * 3.1, -0.95 * s, 0.0), 0.5, 0.35, 0.2, moss, rng, yaw=-0.6 * s, segments=8)
    fk.toadstools(p, (-3.35, -1.0, 0.0), bark, rng, 4, 0.3, (0.08, 0.15), cap_slot=glow)
    fk.toadstools(p, (3.4, 1.0, 0.0), bark, rng, 3, 0.3, (0.08, 0.15), cap_slot=glow)
    fk.toadstools(p, (3.7, -0.9, 0.0), flesh, rng, 3, 0.25, (0.12, 0.22))
    fk.tally(p, "ground", st)
    p.socket("socket.door", (0.0, 0.0, 0.0))
    p.socket("socket.glow.0", tuple(main))
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.8)


# ---------------------------------------------------------------------------
# 发光根灯
# ---------------------------------------------------------------------------

def glow_post():
    """发光根灯：约 2.95 米高的牧杖钩形双股根，钩尖垂发光荚。"""
    asset = "flora-glow-post"
    mats = fk.materials(asset, "bark", "moss", "glow")
    bark, moss, glow = mats["bark"], mats["moss"], mats["glow"]
    p = fk.piece(asset, mats)
    rng = random.Random(5521)
    ctrl = [(0.0, 0.06, -0.22), (0.03, 0.1, 0.7), (-0.06, 0.16, 1.6), (0.02, 0.1, 2.36), (0.0, -0.1, 2.78),
            (0.0, -0.34, 2.76), (0.0, -0.44, 2.53)]
    ft.braid(p, ctrl, bark, 2, lambda s: 0.065 + 0.065 * (1 - s) ** 2.5, 0.075, 2.2, 3, 6, phase=0.4)
    fk.feet(p, (0.0, 0.06, 0.0), bark, rng, 4, (0.6, 0.68), 0.09, 0.62, 0.4, 0.26)
    pod_c = fk.pod(p, (0.0, -0.44, 2.51), 0.06, 0.68, 0.19, glow, moss, bark, rng, lobes=3, segments=8, hood_scale=1.12)
    fk.rosette(p, Vector((0.0, -0.08, 2.78)), 0.42, moss, rng, leaves=3, lift=-0.35, width=0.3, thick=0.025)
    path = ft.curve(ctrl, 3)
    q = path[5]
    fk.node(p, q + Vector((0.0, -0.1, 0.0)), (0.0, -1.0, 0.2), 0.06, glow, 6)
    q = path[7]
    ft.root(p, [q, q + Vector((0.18, 0.05, 0.12)), q + Vector((0.3, 0.02, 0.3)), q + Vector((0.24, -0.02, 0.4)),
                q + Vector((0.18, 0.0, 0.33))], 0.035, 0.015, bark, 2, 5)
    fk.cushion(p, (0.15, 0.25, 0.0), 0.4, 0.3, 0.16, moss, rng, yaw=0.5, segments=8)
    p.socket("socket.glow.0", tuple(pod_c))
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.6)
