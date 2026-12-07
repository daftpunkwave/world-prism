"""外环/内环公用建筑：水站与车库。

核心职责：水站 = 钢塔架（收分四腿、横撑、带花篮螺栓的交叉拉杆、顶部井字梁）上的保温木桶水塔（44 块桶板、八道铁箍、锥形木顶与
          通气帽、检修口、浮标水位牌、环形检修走台与护栏、两段爬梯）+ 包木防冻立管箱 + 混凝土泵房（雨棚、门灯、铁皮烟囱）
          + 两座铆接过滤塔与阀门歧管 + 前侧过滤槽（格栅盖、闸板与阀轮）+ 帆布包裹、铁皮箍扎的保温输水管；
          车库 = 两开间混凝土车库（阶梯形假立面与空白标牌、壁柱、勒脚）、西间半卷起的瓦楞卷帘门、东间对开钢门（一扇外开 40°）、
          门洞外伸的悬臂吊链、门内工具墙与工作台、门前混凝土坪上的车辙与油渍、西端披棚（工作台、工具墙、轮胎垛、油桶）、
          东侧加油桩（玻璃灯球、油管与油枪）、门间挂灯、铁皮烟囱与屋面通风帽。
交互契约：water_station() / garage() 返回 (对象, extra)；材质 mat.bld.<id>.<slot> 四槽；玻璃（窗、灯罩、加油桩灯球）写 Mask.B=1。
约束与禁忌：占地 14.5 × 6.5 米内；不写可读文字（标牌、水位牌无字）；冰挂与积雪由着色器参数驱动。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_works2_kit as bk
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
from buildings_works2_kit import done, ibeam, lamp, materials, pane, piece, roof_sheets
from frontier_kit import UP, Piece
from kit_architecture import Opening


def _fillet(points, r: float = 0.3, steps: int = 4) -> list:
    """折线圆角化：每个转角用二次贝塞尔过渡。"""
    pts = [Vector(q) for q in points]
    out = [pts[0]]
    for a, q, b in zip(pts[:-2], pts[1:-1], pts[2:]):
        p0, p2 = q - (q - a).normalized() * min(r, (q - a).length / 2), q + (b - q).normalized() * min(r, (b - q).length / 2)
        out += [p0 * (1 - t) ** 2 + q * 2 * (1 - t) * t + p2 * t * t for t in (i / steps for i in range(steps + 1))]
    return out + [pts[-1]]


def _lagged(p: Piece, points, radius: float, lag: str, steel: str, band_every: float = 0.75) -> None:
    """保温管：帆布包裹层 + 等距铁皮箍；两端露出钢管与法兰。"""
    path = _fillet(points, radius * 3.0)
    ft.sweep(p, path, radius * 1.6, lag, 10)
    run, nxt = 0.0, band_every / 2
    for a, b in zip(path[:-1], path[1:]):
        seg = (b - a).length
        while nxt <= run + seg:
            dk.ring(p, a.lerp(b, (nxt - run) / max(seg, 1e-6)), b - a, radius * 1.66, 0.012, steel, 12, 3)
            nxt += band_every
        run += seg
    for end, nb in ((path[0], path[1]), (path[-1], path[-2])):
        d = (end - nb).normalized()
        ft.tube(p, end - d * 0.02, end + d * 0.14, radius, steel, 10)
        ft.tube(p, end + d * 0.1, end + d * 0.16, radius * 1.5, steel, 10, soft=False)


def _wall(p: Piece, m: Matrix, length: float, top, holes, slot: str, thick: float = 0.25, breaks=()) -> None:
    """墙段坐标系里的实心墙：在洞口边界与 breaks 处断开，洞口上下补窗下墙与过梁；top(t) 给出墙顶。"""
    marks = sorted({0.0, length, *breaks, *(v for c0, c1, _, _ in holes for v in (c0, c1))})
    for a, b in zip(marks[:-1], marks[1:]):
        hole = next((h for h in holes if h[0] - 1e-6 <= a and b <= h[1] + 1e-6), None)
        if hole is None:
            dk.slab(p, m, a, b, 0.0, top(a + 1e-4), top(b - 1e-4), thick, slot)
            continue
        if hole[2] > 0.01:
            dk.slab(p, m, a, b, 0.0, hole[2], hole[2], thick, slot)
        dk.slab(p, m, a, b, hole[3], max(top(a + 1e-4), hole[3] + 0.05), max(top(b - 1e-4), hole[3] + 0.05), thick, slot)


def _window(p: Piece, m: Matrix, hole, frame: str, sill: str) -> None:
    c0, c1, z0, z1 = hole
    for c in (c0, c1):
        dk.slab(p, m, c - 0.04, c + 0.04, z0, z1, z1, 0.12, frame, y0=-0.04)
    for z in (z0, z1 - 0.06, (z0 + z1) / 2):
        dk.slab(p, m, c0, c1, z, z + 0.06, z + 0.06, 0.12, frame, y0=-0.04)
    dk.slab(p, m, (c0 + c1) / 2 - 0.025, (c0 + c1) / 2 + 0.025, z0, z1, z1, 0.1, frame, y0=-0.05)
    pane(p, m @ Matrix.Translation(((c0 + c1) / 2, -0.11, (z0 + z1) / 2)), (c1 - c0, 0.02, z1 - z0), frame)
    dk.slab(p, m, c0 - 0.12, c1 + 0.12, z0 - 0.08, z0, z0, 0.36, sill, y0=0.1)


# ---------------------------------------------------------------------------
# 水站
# ---------------------------------------------------------------------------

T = Vector((4.0, 0.0, 0.0))  # 水塔中心
TANK_R, TANK_Z0, TANK_Z1 = 2.0, 5.78, 9.0


def _tower_leg(sx: int, sy: int, z: float) -> Vector:
    h = 1.9 - 0.4 * (z - 0.3) / 5.3
    return T + Vector((sx * h, sy * h, z))


def _tower(p: Piece, conc: str, wood: str, steel: str, rng: random.Random) -> None:
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for sx, sy in corners:
        ibeam(p, _tower_leg(sx, sy, 0.3), _tower_leg(sx, sy, 5.6), steel, 0.24, 0.2, hint=(sx, sy, 0))
        f = _tower_leg(sx, sy, 0.0)
        dk.frustum(p, (f.x, f.y), (0.75, 0.75), (0.52, 0.52), -0.1, 0.32, conc)
    levels = (0.6, 2.3, 4.0, 5.5)
    for (ax_, ay_), (bx_, by_) in zip(corners, corners[1:] + corners[:1]):
        normal = Vector(((ax_ + bx_) / 2, (ay_ + by_) / 2, 0)).normalized()
        for z in levels[1:]:
            dk.bar(p, _tower_leg(ax_, ay_, z), _tower_leg(bx_, by_, z), steel, 0.16, 0.025, normal)
        for z0, z1 in zip(levels[:-1], levels[1:]):
            a0, b0, a1, b1 = _tower_leg(ax_, ay_, z0), _tower_leg(bx_, by_, z0), _tower_leg(ax_, ay_, z1), _tower_leg(bx_, by_, z1)
            ft.tube(p, a0 + normal * 0.05, b1 + normal * 0.05, 0.016, steel, 5)
            ft.tube(p, b0 + normal * 0.08, a1 + normal * 0.08, 0.016, steel, 5)
            mid = (a0 + b1) / 2 + normal * 0.065
            ft.lathe(p, [(0.0, -0.1), (0.035, -0.1), (0.035, 0.1), (0.0, 0.1)], steel, 6, matrix=dk.axis(mid, b1 - a0), soft=False)
    for k in (-1, 1):
        ibeam(p, T + Vector((-2.2, k * 0.7, 5.62)), T + Vector((2.2, k * 0.7, 5.62)), steel, 0.28, 0.18, hint=UP)
        ibeam(p, T + Vector((k * 0.7, -2.2, 5.4)), T + Vector((k * 0.7, 2.2, 5.4)), steel, 0.2, 0.14, hint=UP)
    # 木桶水塔：桶板、铁箍（带紧固耳）、桶底、锥顶、通气帽、检修口。
    n = 44
    for i in range(n):
        a = 2 * math.pi * i / n
        dk.plank(p, T + Vector((math.cos(a) * TANK_R, math.sin(a) * TANK_R, (TANK_Z0 + TANK_Z1) / 2 + rng.uniform(-0.02, 0.02))),
                 (0.1, 2 * math.pi * TANK_R / n - 0.01, TANK_Z1 - TANK_Z0), wood, a)
    ft.lathe(p, [(0.0, TANK_Z0 - 0.02), (TANK_R + 0.02, TANK_Z0 - 0.02), (TANK_R + 0.02, TANK_Z0 + 0.1), (0.0, TANK_Z0 + 0.1)], wood, 24, T,
             soft=False)
    for k, z in enumerate((5.98, 6.32, 6.68, 7.05, 7.45, 7.9, 8.4, 8.85)):
        dk.ring(p, T + UP * z, UP, TANK_R + 0.07, 0.02, steel, 32, 4)
        a = 0.6 + k * 0.9
        dk.plank(p, T + Vector((math.cos(a) * (TANK_R + 0.1), math.sin(a) * (TANK_R + 0.1), z)), (0.07, 0.16, 0.07), steel, a)
    ft.lathe(p, [(0.0, TANK_Z1 - 0.05), (TANK_R + 0.25, TANK_Z1 - 0.05), (TANK_R + 0.25, TANK_Z1 + 0.04), (0.3, TANK_Z1 + 0.95),
                 (0.0, TANK_Z1 + 1.0)], wood, 28, T, soft=False)
    ft.lathe(p, [(0.0, 0.0), (0.12, 0.0), (0.12, 0.25), (0.3, 0.3), (0.26, 0.4), (0.0, 0.45)], steel, 12, T + UP * (TANK_Z1 + 0.92),
             soft=False)
    hatch = T + Vector((0.0, -1.2, TANK_Z1 + 0.42))
    dk.block(p, dk.frame3(hatch, (1, 0, 0), (0, 1, 0.4)), (0.6, 0.6, 0.12), wood)
    # 浮标水位牌（无字）：竖板、指针、顶滑轮与绳。
    a = math.radians(-115)
    g = T + Vector((math.cos(a) * (TANK_R + 0.16), math.sin(a) * (TANK_R + 0.16), 0))
    dk.plank(p, g + UP * 7.3, (0.06, 0.32, 2.9), wood, a)
    dk.plank(p, g + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, 7.9)), (0.05, 0.42, 0.08), steel, a)
    ft.tube(p, g + UP * 7.9, g + UP * 9.05, 0.008, steel, 4)
    dk.ring(p, g + UP * 9.1, (math.cos(a + math.pi / 2), math.sin(a + math.pi / 2), 0), 0.08, 0.015, steel, 8, 3)
    # 环形检修走台、托架、护栏与两段爬梯。
    seg = 18
    for i in range(seg):
        a = 2 * math.pi * (i + 0.5) / seg
        dk.plank(p, T + Vector((math.cos(a) * 2.38, math.sin(a) * 2.38, 5.7)), (0.62, 2 * math.pi * 2.38 / seg + 0.02, 0.05), wood, a)
    for i in range(8):
        a = 2 * math.pi * i / 8 + math.pi / 8
        dk.bar(p, T + Vector((math.cos(a) * 1.8, math.sin(a) * 1.8, 5.66)), T + Vector((math.cos(a) * 2.68, math.sin(a) * 2.68, 5.66)),
               steel, 0.1, 0.02, UP)
    ring = [T + Vector((math.cos(2 * math.pi * i / seg) * 2.66, math.sin(2 * math.pi * i / seg) * 2.66, 5.72)) for i in range(seg + 1)]
    for q0, q1 in zip(ring[:-1], ring[1:]):
        ft.tube(p, q0 + UP * 1.0, q1 + UP * 1.0, 0.022, steel, 5)
        ft.tube(p, q0 + UP * 0.5, q1 + UP * 0.5, 0.016, steel, 4)
        ft.tube(p, q0, q0 + UP * 1.0, 0.02, steel, 5)
    la = math.radians(-78)
    lq = T + Vector((math.cos(la) * 2.82, math.sin(la) * 2.82, 0))
    dk.ladder(p, (lq.x, lq.y, 0.0), (lq.x, lq.y, 6.75), (math.cos(la + math.pi / 2), math.sin(la + math.pi / 2), 0), steel, 0.44, 0.3, 0.02)
    ta = math.radians(-60)
    tq = T + Vector((math.cos(ta) * (TANK_R + 0.18), math.sin(ta) * (TANK_R + 0.18), 0))
    dk.ladder(p, (tq.x, tq.y, 5.75), (tq.x, tq.y, TANK_Z1 + 0.15), (math.cos(ta + math.pi / 2), math.sin(ta + math.pi / 2), 0), steel, 0.4,
              0.3, 0.018)
    la0 = math.radians(-110)
    lamp(p, T + Vector((math.cos(la0) * 3.0, math.sin(la0) * 3.0, 6.55)), steel, (-0.2, -0.4, -1), 0.6,
         T + Vector((math.cos(la0) * 2.66, math.sin(la0) * 2.66, 6.72)))
    # 防冻立管箱（包木）与溢流管。
    dk.plank(p, T + Vector((0, 0, 2.9)), (0.7, 0.7, 5.3), wood)
    for z in (0.6, 2.0, 3.4, 4.8):
        dk.plank(p, T + Vector((0, 0, z)), (0.76, 0.76, 0.08), wood)
    dk.plank(p, T + Vector((0, -0.36, 1.2)), (0.4, 0.04, 0.6), wood)
    ov = T + Vector((-TANK_R - 0.15, 0.7, 8.7))
    bk.flange_pipe(p, [ov + Vector((0.2, 0, 0)), ov, Vector((ov.x, ov.y, 0.4))], 0.07, steel, 2.5, 8)
    dk.plank(p, (ov.x, ov.y, 0.08), (0.5, 0.5, 0.16), conc)


def water_station():
    """水站：钢塔架保温木桶水塔 + 混凝土泵房 + 两座过滤塔与过滤槽 + 帆布保温输水管与阀轮。"""
    asset = "water-station"
    names = materials(asset, [("wall", ("trim.architecture.concrete", (0.64, 0.64, 0.62), 2.5)),
                              ("roof", ("trim.wood.planks", (0.47, 0.42, 0.36), 1.2)),
                              ("trim", ("trim.metal.painted", (0.36, 0.49, 0.47), 1.0, 1.0)),
                              ("lagging", ("trim.fabric.canvas", (0.66, 0.63, 0.56), 1.0))])
    conc, wood, steel, lag = names
    p = piece(asset, names)
    rng = random.Random(8606)
    _tower(p, conc, wood, steel, rng)
    # 泵房：混凝土墙、双坡木板顶、门前雨棚与门灯、铁皮烟囱。
    hx = -4.9
    top = kit.shell(p, 4.2, 4.6, 1, 3.0, {"south": [Opening(1.3, 1.0, 0.0, 2.1, "door"), Opening(3.05, 1.1, 1.0, 1.1)],
                                          "east": [Opening(3.5, 0.9, 1.5, 0.9)], "north": [Opening(2.1, 1.2, 1.0, 1.1)],
                                          "west": [Opening(2.3, 0.9, 1.4, 0.9, "vent")]}, thickness=0.3, plinth=0.35, origin=(hx, 0.0))
    ridge = kit.gable_roof(p, 4.2, 4.6, top, 28, overhang=0.18, thickness=0.12, ridge_along_x=True, origin=(hx, 0.0))
    kit.awning(p, (hx - 0.8, -2.3, 0.0), 1.7, 0.85, 2.55, math.pi, 0.25)
    lamp(p, (hx + 0.1, -2.62, 2.35), steel, (0, -0.3, -1), 0.45, (hx + 0.1, -2.32, 2.5))
    sp = Vector((hx - 1.1, 1.0, 0.0))
    ft.tube(p, sp + UP * (top + 0.4), sp + UP * (ridge + 1.1), 0.08, steel, 8)
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.05, 0.15), (0.0, 0.16)], steel, 8, sp + UP * (ridge + 1.14), soft=False)
    p.soot_points.append(tuple(sp + UP * (ridge + 1.2)))
    p.socket("socket.smoke.stove", tuple(sp + UP * (ridge + 1.3)))
    dk.plank(p, (hx + 1.5, -2.36, 1.6), (0.4, 0.12, 0.5), steel)
    ft.tube(p, (hx + 1.5, -2.36, 1.85), (hx + 1.5, -2.36, top), 0.025, steel, 5)
    # 过滤塔两座：混凝土台座、铆接罐体、检修人孔、压力表、通气弯管。
    dk.plank(p, (-0.4, 1.35, 0.15), (3.9, 2.0, 0.3), conc)
    for fx in (-1.3, 0.5):
        c = Vector((fx, 1.35, 0.0))
        ft.lathe(p, [(0.0, 0.3), (0.62, 0.3), (0.66, 0.36), (0.66, 2.6), (0.62, 2.66), (0.5, 2.85), (0.3, 2.98), (0.0, 3.02)], steel, 18, c,
                 soft=False)
        for z in (0.95, 1.8, 2.55):
            dk.ring(p, c + UP * z, UP, 0.67, 0.014, steel, 18, 3)
        ft.lathe(p, [(0.0, 0.0), (0.24, 0.0), (0.24, 0.06), (0.18, 0.09), (0.0, 0.09)], steel, 12, matrix=dk.axis(c + Vector((0, -0.65, 1.4)),
                                                                                                              (0, -1, 0)), soft=False)
        ft.sweep(p, ft.curve([c + UP * 2.95, c + UP * 3.4, c + Vector((0.15, 0, 3.55)), c + Vector((0.3, 0, 3.4))], 3), 0.05, steel, 6)
        ft.lathe(p, [(0.0, 0.0), (0.09, 0.0), (0.09, 0.04), (0.0, 0.05)], steel, 10, matrix=dk.axis(c + Vector((0.3, -0.62, 2.2)), (0.4, -1, 0)))
        bk.flange_pipe(p, [(fx, 0.25, 1.13), (fx, 0.68, 1.35)], 0.06, steel)
        dk.handwheel(p, (fx, 0.42, 1.48), UP, 0.14, steel)
    # 过滤槽：混凝土槽壁、格栅盖、闸板与阀轮。
    tx0, tx1, ty0, ty1 = -2.2, 1.4, -2.8, -1.5
    for (a, b) in (((tx0, ty0), (tx1, ty0)), ((tx1, ty0), (tx1, ty1)), ((tx1, ty1), (tx0, ty1)), ((tx0, ty1), (tx0, ty0))):
        m = dk.basis((*a, 0.0), (b[0] - a[0], b[1] - a[1], 0.0))
        dk.slab(p, m, -0.05, math.hypot(b[0] - a[0], b[1] - a[1]) + 0.05, -0.1, 0.75, 0.75, 0.2, conc)
    dk.plank(p, ((tx0 + tx1) / 2, (ty0 + ty1) / 2, 0.1), (tx1 - tx0, ty1 - ty0, 0.2), conc)
    for i in range(14):
        dk.plank(p, (tx0 + 0.3 + i * 0.16, (ty0 + ty1) / 2, 0.73), (0.04, ty1 - ty0 - 0.3, 0.06), steel, facet=True)
    for y in (ty0 + 0.25, ty1 - 0.25):
        dk.plank(p, (tx0 + 1.4, y, 0.73), (2.4, 0.06, 0.08), steel)
    dk.plank(p, (tx1 - 0.35, (ty0 + ty1) / 2, 0.95), (0.05, ty1 - ty0 - 0.35, 0.5), steel)
    for dy in (-0.45, 0.45):
        ft.tube(p, (tx1 - 0.35, (ty0 + ty1) / 2 + dy, 0.7), (tx1 - 0.35, (ty0 + ty1) / 2 + dy, 1.5), 0.03, steel, 5)
    dk.handwheel(p, (tx1 - 0.35, (ty0 + ty1) / 2, 1.55), UP, 0.18, steel)
    # 帆布保温输水管：泵房→过滤塔歧管→水塔立管箱；过滤槽→泵房。
    _lagged(p, [(-2.75, 0.25, 0.95), (1.75, 0.25, 0.95), (2.2, 0.25, 0.55), (T.x - 0.38, 0.25, 0.55)], 0.11, lag, steel)
    _lagged(p, [(tx0 + 0.05, -2.1, 0.5), (-2.75, -2.1, 0.5)], 0.09, lag, steel)
    _lagged(p, [(-2.75, 1.85, 2.0), (-2.2, 1.85, 2.0), (-2.2, 1.85, 0.5), (-1.95, 1.85, 0.4)], 0.07, lag, steel)
    for x in (-1.9, 0.0, 1.6):
        dk.plank(p, (x, 0.25, 0.38), (0.25, 0.4, 0.76), conc)
    dk.handwheel(p, (-2.45, 0.25, 1.32), UP, 0.17, steel)
    ft.tube(p, (-2.45, 0.25, 1.1), (-2.45, 0.25, 1.32), 0.03, steel, 5)
    for q in ((-1.9, -0.6), (-1.5, -0.85)):
        dk.drum(p, (q[0], q[1], 0.0), steel)
    obj, sockets = done(p, rust_height=1.4)
    return obj, {"sockets": sockets,
                 "collision": "cylinder r 2.7 m × 10.3 m tower at +X, box 4.6 × 5.0 × 4.6 m pump house at -X, low boxes for filters and trough",
                 "notes": "tower on the +X end, pump house on the -X end; the pump house door faces -Y (glTF +Z)"}


# ---------------------------------------------------------------------------
# 车库
# ---------------------------------------------------------------------------

GX0, GX1, GY0, GY1 = -5.7, 5.7, -2.0, 2.8
YC, HALF, EAVE_G, RISE_G = (GY0 + GY1) / 2, (GY1 - GY0) / 2, 4.2, 0.55


def _gable_top(y: float) -> float:
    return EAVE_G + RISE_G * (1 - abs(y - YC) / HALF)


def _leaf(p: Piece, hinge, u, width: float, height: float, paint: str, sheet: str) -> None:
    """钢框对开门扇：框、下部钢板、上部玻璃、斜撑与三副合页。"""
    h, u = Vector(hinge), Vector(u).normalized()
    c = [h + u * 0.03, h + u * width, h + u * width + UP * height, h + u * 0.03 + UP * height]
    for a, b in zip(c, c[1:] + c[:1]):
        ft.tube(p, a, b, 0.04, paint, 6)
    dk.block(p, dk.frame3(h + u * width / 2 + UP * height * 0.33, u, UP), (width - 0.06, height * 0.64, 0.03), paint)
    ft.tube(p, c[0] + UP * 0.05, h + u * width + UP * height * 0.64, 0.03, paint, 5)
    pane(p, dk.frame3(h + u * width / 2 + UP * height * 0.82, u, UP), (width - 0.12, height * 0.3, 0.02), paint)
    dk.block(p, dk.frame3(h + u * width / 2 + UP * height * 0.66, u, UP), (width - 0.06, 0.06, 0.05), paint)
    for z in (0.3, height * 0.5, height - 0.3):
        dk.block(p, dk.frame3(h + u * 0.18 + UP * z, u, UP), (0.36, 0.06, 0.04), sheet)


def _apron(p: Piece, conc: str, mud: str, rng: random.Random) -> None:
    dk.plank(p, (0.0, -2.62, 0.04), (11.3, 1.22, 0.12), conc)
    dk.plank(p, (0.0, (GY0 + GY1) / 2, 0.05), (GX1 - GX0 - 0.4, GY1 - GY0 - 0.4, 0.1), conc)
    for bx, bend, ys in ((-3.0, -0.45, (1.2, 0.0, -1.2, -2.0, -2.6, -3.18)), (3.0, 0.7, (-2.12, -2.6, -2.9, -3.18))):
        for side in (-0.78, 0.78):
            pts = [Vector((bx + side + bend * max(0.0, (-y - 1.2) / 2.0) ** 2 + rng.uniform(-0.02, 0.02), y, 0.112)) for y in ys]
            ft.sweep(p, pts, (0.008, 0.16), mud, 4, profile=[(1, 1), (-1, 1), (-1, -1), (1, -1)], normal_hint=UP)
            for y in (-2.4, -2.9):
                dk.mound(p, (bx + side + bend * ((-y - 1.2) / 2.0) ** 2 + 0.24, y, 0.1), 0.18, 0.1, 0.04, mud, rng, 0.0, 0.2, 8)
    for x, y, r in ((-3.2, -0.4, 0.55), (2.7, -1.3, 0.45), (3.5, -2.7, 0.35), (-2.5, -2.8, 0.3), (3.3, 0.6, 0.5)):
        ph = rng.uniform(0, 6)
        ft.lathe(p, [(0.0, 0.0), (r, 0.0), (r * 0.95, 0.005), (0.0, 0.006)], mud, 14, (x, y, 0.1015 if abs(y) < 1.9 else 0.101),
                 warp=lambda a, i, rr, z, ph=ph: (rr * (1 + 0.25 * math.sin(3 * a + ph) + 0.12 * math.sin(5 * a)), z), soft=False)


def _shell(p: Piece, conc: str, paint: str, rng: random.Random) -> None:
    front = dk.basis((GX0, GY0, 0.0), (1, 0, 0))
    tops = [(0.0, 0.9, 4.6), (0.9, 4.5, 4.9), (4.5, 6.9, 5.6), (6.9, 10.5, 4.9), (10.5, 11.4, 4.6)]

    def ftop(t):
        return next(h for a, b, h in tops if a - 1e-6 <= t <= b + 1e-6)

    _wall(p, front, 11.4, ftop, [(0.9, 4.5, 0.0, 3.3), (6.9, 10.5, 0.0, 3.3)], conc, 0.25, (4.5, 6.9))
    for a, b, h in tops:
        dk.slab(p, front, a - 0.04, b + 0.04, h, h + 0.1, h + 0.1, 0.36, conc, y0=0.06)
    for t in (0.2, 4.6, 6.8, 11.2):
        dk.slab(p, front, t - 0.2, t + 0.2, 0.0, ftop(t) - 0.15, ftop(t) - 0.15, 0.12, conc, y0=0.12)
    dk.slab(p, front, 0.0, 11.4, 0.0, 0.35, 0.35, 0.1, conc, y0=0.08)
    for a, b in ((0.9, 4.5), (6.9, 10.5)):
        dk.slab(p, front, a - 0.1, b + 0.1, 3.3, 3.5, 3.5, 0.32, conc, y0=0.08)
    dk.block(p, front @ Matrix.Translation((5.7, 0.07, 4.85)), (1.9, 0.05, 0.6), paint)
    for dx in (-0.85, 0.85):
        for dz in (-0.22, 0.22):
            ft.tube(p, front @ Vector((5.7 + dx, 0.09, 4.85 + dz)), front @ Vector((5.7 + dx, 0.13, 4.85 + dz)), 0.025, paint, 6)
    sides = (((GX0, GY1), (GX0, GY0), [(3.2, 4.5, 2.0, 3.0)]), ((GX1, GY0), (GX1, GY1), [(3.1, 4.1, 0.0, 2.15)]))
    for a, b, holes in sides:
        m = dk.basis((*a, 0.0), (b[0] - a[0], b[1] - a[1], 0.0))
        _wall(p, m, GY1 - GY0, lambda t, a=a, b=b: _gable_top(a[1] + (b[1] - a[1]) * t / (GY1 - GY0)), holes, conc, 0.25,
              (abs(YC - a[1]),))
        for h in holes:
            if h[2] > 0.5:
                _window(p, m, h, paint, conc)
            else:
                dk.slab(p, m, h[0], h[1], 0.02, h[3], h[3], 0.05, paint, y0=-0.1)
                dk.slab(p, m, h[0] - 0.08, h[1] + 0.08, h[3], h[3] + 0.1, h[3] + 0.1, 0.32, conc, y0=0.07)
    back = dk.basis((GX1, GY1, 0.0), (-1, 0, 0))
    holes = [(2.0, 3.4, 2.6, 3.4), (8.0, 9.4, 2.6, 3.4)]
    _wall(p, back, 11.4, lambda t: EAVE_G, holes, conc)
    for h in holes:
        _window(p, back, h, paint, conc)


def garage():
    """车库：两开间混凝土车库（假立面）+ 卷帘门与对开钢门 + 悬臂吊链 + 门内工具墙 + 车辙油渍 + 西端披棚 + 加油桩。"""
    asset = "garage"
    names = materials(asset, [("wall", ("trim.architecture.concrete", (0.62, 0.61, 0.58), 2.5)),
                              ("roof", ("trim.metal.corrugated", (0.55, 0.53, 0.5), 2.0, 1.0)),
                              ("trim", ("trim.metal.painted", (0.52, 0.33, 0.27), 1.0, 1.0)),
                              ("ground", ("env.grayharbor.mud", (0.3, 0.27, 0.24), 2.0))])
    conc, tin, paint, mud = names
    p = piece(asset, names)
    rng = random.Random(8707)
    _shell(p, conc, paint, rng)
    ridge = EAVE_G + RISE_G
    for y_low, z_low in ((GY0 + 0.1, _gable_top(GY0 + 0.1)), (GY1 + 0.22, _gable_top(GY1 + 0.22))):
        roof_sheets(p, (GX0 - 0.15, YC, ridge + 0.1), (GX1 + 0.15, YC, ridge + 0.1), (0.0, y_low, z_low + 0.1), tin, rng, 1.0)
    for s in (-1, 1):
        dk.plank(p, (0.0, YC + s * 0.14, ridge + 0.17), (GX1 - GX0 + 0.3, 0.3, 0.02), tin, 0.0, 0.0, -s * 0.22)
    ft.tube(p, (GX0 - 0.15, GY1 + 0.25, 4.06), (GX1 + 0.15, GY1 + 0.25, 4.06), 0.07, paint, 8)
    for x in (GX0 + 0.75, GX1 - 0.75):
        ft.sweep(p, [Vector((x, GY1 + 0.25, 4.04)), Vector((x, GY1 + 0.25, 3.7)), Vector((x, GY1 + 0.1, 3.4)), Vector((x, GY1 + 0.1, 0.2))],
                 0.05, paint, 6)
    kit.vent_cap(p, 1.5, 1.6, _gable_top(1.6) + 0.1, 0.3, 0.7)
    st = Vector((-3.6, 2.0, _gable_top(2.0)))
    ft.tube(p, st, st + UP * 1.4, 0.08, paint, 8)
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.05, 0.15), (0.0, 0.16)], paint, 8, st + UP * 1.44, soft=False)
    p.soot_points.append(tuple(st + UP * 1.5))
    p.socket("socket.smoke.stove", tuple(st + UP * 1.6))
    # 西间：半卷起的卷帘门（横向瓦楞帘片）、导轨、卷筒罩、底梁。
    bk.sheets(p, (-1.2, GY0 - 0.07, 1.45), UP, (-1, 0, 0), 1.85, lambda t: [(0.0, 3.6)], tin, rng, 0.62, 0.12, 0.02, tilt=0.0)
    dk.plank(p, (-3.0, GY0 - 0.08, 1.45), (3.62, 0.1, 0.1), paint)
    for x in (-4.86, -1.14):
        dk.plank(p, (x, GY0 - 0.08, 1.7), (0.1, 0.14, 3.4), paint)
    dk.plank(p, (-3.0, GY0 - 0.24, 3.66), (3.9, 0.46, 0.44), paint)
    for x in (-3.6, -2.4):
        ft.tube(p, (x, GY0 - 0.14, 1.35), (x, GY0 - 0.2, 1.35), 0.02, paint, 4)
    # 东间：一扇关闭、一扇外开 40° 的钢门；门内工具墙与工作台。
    _leaf(p, (1.2, GY0 - 0.04, 0.06), (1, 0, 0), 1.8, 3.2, paint, mud)
    _leaf(p, (4.8, GY0 - 0.04, 0.06), (math.cos(math.radians(220)), math.sin(math.radians(220)), 0), 1.8, 3.2, paint, mud)
    board = Vector((3.2, GY1 - 0.27, 1.75))
    dk.plank(p, board, (2.4, 0.03, 1.2), paint)
    for i in range(7):
        x = board.x - 1.0 + i * 0.32
        dk.plank(p, (x, board.y - 0.03, board.z + 0.1 - 0.06 * (i % 3)), (0.04, 0.02, 0.45 - 0.05 * (i % 3)), tin)
        dk.ring(p, (x, board.y - 0.03, board.z + 0.36 - 0.06 * (i % 3)), (0, 1, 0), 0.05, 0.012, tin, 8, 3)
    dk.plank(p, (3.2, GY1 - 0.6, 0.9), (2.4, 0.65, 0.06), paint)
    for dx in (-1.1, 1.1):
        for dy in (-0.27, 0.27):
            ft.tube(p, (3.2 + dx, GY1 - 0.6 + dy, 0.1), (3.2 + dx, GY1 - 0.6 + dy, 0.88), 0.025, paint, 4)
    # 悬臂吊链：外伸工字梁、斜撑、小车、链葫芦、起重链与手拉链、吊钩。
    ibeam(p, (3.0, GY0 + 0.3, 3.98), (3.0, -3.12, 3.98), paint, 0.2, 0.12, hint=UP)
    ft.tube(p, (3.0, GY0 - 0.05, 3.52), (3.0, -2.75, 3.88), 0.04, paint, 6)
    hk = Vector((3.0, -2.8, 0.0))
    dk.plank(p, hk + UP * 3.8, (0.3, 0.26, 0.16), paint)
    ft.lathe(p, [(0.0, -0.1), (0.16, -0.1), (0.16, 0.1), (0.0, 0.1)], paint, 12, matrix=dk.axis(hk + UP * 3.5, (1, 0, 0)), soft=False)
    ft.sweep(p, [hk + Vector((0, 0.02, 3.4)), hk + Vector((0.02, 0.0, 2.55))], 0.018, tin, 4, twist=0.9)
    ft.sweep(p, ft.curve([hk + Vector((0.0, -0.18, 2.55)), hk + Vector((0.0, 0.0, 2.4)), hk + Vector((0.0, 0.14, 2.5)), hk + Vector((0, 0.1, 2.6))], 3),
             0.03, paint, 6)
    for dx in (0.17, 0.12):
        ft.tube(p, hk + Vector((dx, 0, 3.5)), hk + Vector((dx, 0.05, 1.5)), 0.01, tin, 4)
    ft.sweep(p, ft.curve([hk + Vector((0.12, 0.05, 1.5)), hk + Vector((0.15, 0.08, 1.35)), hk + Vector((0.17, 0.05, 1.5))], 3), 0.01, tin, 4)
    # 门间挂灯（红漆铁框 + 玻璃）、门前车辙与油渍。
    lt = Vector((0.0, GY0 - 0.45, 2.75))
    ft.sweep(p, [Vector((0.0, GY0 - 0.12, 3.15)), Vector((0.0, GY0 - 0.45, 3.15)), lt + UP * 0.28], 0.02, paint, 5)
    bk.glassy(p, lambda: ft.lathe(p, [(0.0, -0.18), (0.12, -0.15), (0.15, 0.0), (0.12, 0.15), (0.0, 0.18)], paint, 10, lt))
    for z in (-0.19, 0.19):
        ft.lathe(p, [(0.0, -0.025), (0.1, -0.025), (0.1, 0.025), (0.0, 0.025)], paint, 10, lt + UP * z, soft=False)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        ft.tube(p, lt + Vector((math.cos(a) * 0.12, math.sin(a) * 0.12, -0.18)), lt + Vector((math.cos(a) * 0.12, math.sin(a) * 0.12, 0.18)),
                0.008, paint, 4)
    _apron(p, conc, mud, rng)
    # 西端披棚：檐檩、立柱、瓦楞披檐、工作台、工具墙、台钳、轮胎垛、油桶。
    ibeam(p, (GX0 - 0.12, -1.6, 2.95), (GX0 - 0.12, 2.7, 2.95), paint, 0.16, 0.1, hint=UP)
    for y in (-1.5, 0.6, 2.6):
        ft.tube(p, (-7.0, y, 0.0), (-7.0, y, 2.6), 0.05, paint, 6)
    ft.tube(p, (-7.0, -1.6, 2.6), (-7.0, 2.7, 2.6), 0.045, paint, 6)
    roof_sheets(p, (GX0 - 0.05, -1.75, 3.08), (GX0 - 0.05, 2.85, 3.08), (-7.2, 0.5, 2.62), tin, rng, 0.95)
    dk.plank(p, (-6.0, 0.3, 0.9), (0.62, 2.4, 0.07), paint)
    for y in (-0.8, 1.4):
        for x in (-6.25, -5.8):
            ft.tube(p, (x, y, 0.0), (x, y, 0.87), 0.025, paint, 4)
    dk.plank(p, (GX0 - 0.03, 1.0, 1.75), (0.03, 1.9, 1.0), paint)
    for i in range(8):
        y = 0.2 + i * 0.23
        dk.plank(p, (GX0 - 0.06, y, 1.8 - 0.05 * (i % 3)), (0.02, 0.04, 0.5 - 0.06 * (i % 3)), tin)
        dk.ring(p, (GX0 - 0.06, y, 2.08 - 0.08 * (i % 3)), (1, 0, 0), 0.05, 0.012, tin, 8, 3)
    dk.plank(p, (-6.0, -0.75, 1.0), (0.2, 0.16, 0.14), tin)
    for k in range(4):
        ft.lathe(p, [(0.22, 0.0), (0.36, 0.02), (0.38, 0.11), (0.36, 0.2), (0.22, 0.22), (0.2, 0.11)], mud, 14,
                 (-6.65 + rng.uniform(-0.04, 0.04), 2.15, k * 0.22), soft=True, loop=True)
    for q in ((-6.7, -1.1), (-6.65, -0.5)):
        dk.drum(p, (q[0], q[1], 0.0), paint)
    for x in (-6.15, -5.9):
        dk.plank(p, (x, 1.1, 0.25), (0.18, 0.32, 0.46), paint)
    # 东侧加油桩：混凝土岛台、柱身、顶罩、玻璃灯球、油管与油枪、油桶。
    fp = Vector((6.45, -1.3, 0.0))
    dk.plank(p, fp + UP * 0.08, (0.8, 1.0, 0.16), conc)
    dk.plank(p, fp + UP * 0.8, (0.42, 0.34, 1.3), paint)
    dk.plank(p, fp + UP * 1.55, (0.5, 0.42, 0.22), paint)
    pane(p, Matrix.Translation(fp + Vector((0.0, -0.18, 1.12))), (0.26, 0.02, 0.2), paint)
    bk.glassy(p, lambda: ft.lathe(p, [(0.0, 0.0), (0.12, 0.02), (0.17, 0.15), (0.12, 0.3), (0.0, 0.32)], paint, 12, fp + UP * 1.66))
    ft.lathe(p, [(0.0, 0.0), (0.08, 0.0), (0.03, 0.06), (0.0, 0.07)], paint, 8, fp + UP * 1.98, soft=False)
    ft.sweep(p, ft.curve([fp + Vector((0.22, 0.0, 1.2)), fp + Vector((0.4, -0.1, 0.5)), fp + Vector((0.32, -0.3, 0.35)),
                          fp + Vector((0.24, -0.2, 0.95))], 3), 0.02, mud, 5)
    ft.tube(p, fp + Vector((0.24, -0.2, 0.95)), fp + Vector((0.24, -0.08, 1.05)), 0.025, paint, 6)
    ft.tube(p, fp + Vector((-0.21, 0.0, 1.1)), fp + Vector((-0.32, 0.0, 1.1)), 0.02, paint, 4)
    for q in ((6.55, -0.35), (6.7, 0.25)):
        dk.drum(p, (q[0], q[1], 0.0), paint)
    lamp(p, (6.3, -2.4, 3.6), paint, (0, -0.3, -1), 0.5, (GX1 + 0.02, -1.9, 3.7))
    # 背墙：壁柱与勒脚、上屋面检修梯、电表箱与线管、靠墙的旧瓦楞板。
    back = dk.basis((GX1, GY1, 0.0), (-1, 0, 0))
    for t in (0.2, 3.8, 7.6, 11.2):
        dk.slab(p, back, t - 0.2, t + 0.2, 0.0, EAVE_G - 0.12, EAVE_G - 0.12, 0.12, conc, y0=0.12)
    dk.slab(p, back, 0.0, 11.4, 0.0, 0.35, 0.35, 0.1, conc, y0=0.08)
    dk.slab(p, dk.basis((GX0, GY1, 0.0), (0, -1, 0)), 0.0, GY1 - GY0, 0.0, 0.35, 0.35, 0.1, conc, y0=0.08)
    dk.ladder(p, (-1.0, GY1 + 0.33, 0.0), (-1.0, GY1 + 0.33, 4.55), (1, 0, 0), paint, 0.44, 0.3, 0.02)
    for z in (1.2, 3.6):
        ft.tube(p, (-1.22, GY1 + 0.33, z), (-1.22, GY1 + 0.02, z), 0.02, paint, 4)
        ft.tube(p, (-0.78, GY1 + 0.33, z), (-0.78, GY1 + 0.02, z), 0.02, paint, 4)
    dk.plank(p, (2.5, GY1 + 0.1, 1.8), (0.5, 0.2, 0.65), paint)
    ft.tube(p, (2.5, GY1 + 0.08, 2.12), (2.5, GY1 + 0.08, 4.0), 0.03, paint, 5)
    ft.tube(p, (2.5, GY1 + 0.08, 0.3), (2.5, GY1 + 0.08, 1.48), 0.03, paint, 5)
    for k in range(3):
        o = Vector((0.6 + k * 0.08, GY1 + 0.36 - k * 0.04, 0.02))
        dk.sheet(p, dk.frame3(o, (-1, 0, 0), (0, -0.18, 1)), 0.9, 2.1 - 0.15 * k, tin, 0.2, 0.03, 0.008)
    obj, sockets = done(p, rust_height=1.2)
    return obj, {"sockets": sockets,
                 "collision": "box 11.4 × 5.1 × 4.8 m garage (+ parapet to 5.7 m), lean-to box 1.5 × 4.4 × 3 m at -X, fuel island at +X",
                 "notes": "two bays face -Y (glTF +Z): -X bay roller shutter half up, +X bay one steel door swung out; ruts and oil "
                          "stains run out onto the apron"}
