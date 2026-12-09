"""外环能源建筑（第二批）：矿井；其余六类在 buildings_works2_plant / _quarry / _yard / _small / _utility.py。

核心职责：矿井 = 钢架井架（四腿收分、三层交叉撑、绞轮平台与护栏、后撑、带护笼爬梯）+ 独立子节点绞轮 Rotor + 瓦楞井口棚
          （单坡顶、泛水罩、矿车门）+ 石砌卷扬机房（山墙绳孔、屋脊气窗）+ 锅炉房与砖烟囱 + 蒸汽管架 + 窄轨矿车与车挡
          + 煤堆与散煤 + 矸石堆、电缆盘、矿灯房、储气罐、油桶、钠灯与备用钢轨。
交互契约：mine() 返回 (对象, extra)，对象名 bld.mine.t1.lod0；extra.children=[Rotor]（轴心在轮心，绕本地 X 轴转，轮面在本地 YZ 平面）；
          extra.sockets 为 socket.smoke.chimney / socket.dust.coal / socket.rope.shaft 空物体；材质 wall/roof/trim/coal 四槽。
约束与禁忌：占地严格落在 14.5 × 14.5 米内、枢轴在底面中心、Blender −Y 为正面；雪与锈不建进几何；不写可读文字。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_works2_kit as bk
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
from buildings_works2_kit import angle, clad_wall, done, ibeam, lamp, materials, pane, piece, railing, roof_sheets
from frontier_kit import UP, Piece
from kit_architecture import Opening

S = Vector((-2.4, -2.0, 0.0))  # 井筒中心
R = 1.45  # 绞轮半径
W = Vector((S.x, S.y + R, 12.5))  # 绞轮轴心
DECK = 11.62


def _leg(sx: int, sy: int, z: float) -> Vector:
    half = 1.35 + (0.8 - 1.35) * (z - 0.35) / (11.6 - 0.35)
    return Vector((S.x + sx * half, S.y + sy * half, z))


def _rotor(steel: str) -> Piece:
    """绞轮：局部原点即轮心，轮面在 YZ 平面、绕局部 X 旋转；带绳槽的轮缘、双排扁钢辐条、加强环、轮毂、穿心螺栓与轴。"""
    p = Piece("Rotor", steel, steel, steel)
    ax = dk.axis((0, 0, 0), (1, 0, 0))
    rim = [(R - 0.1, -0.1), (R + 0.03, -0.12), (R + 0.03, -0.07), (R - 0.035, -0.035), (R - 0.035, 0.035), (R + 0.03, 0.07),
           (R + 0.03, 0.12), (R - 0.1, 0.1)]
    ft.lathe(p, rim, steel, 40, matrix=ax, soft=False, loop=True)
    ft.lathe(p, [(0.0, -0.24), (0.2, -0.24), (0.27, -0.16), (0.27, 0.16), (0.2, 0.24), (0.0, 0.24)], steel, 14, matrix=ax, soft=False)
    ft.tube(p, (-0.6, 0, 0), (0.6, 0, 0), 0.085, steel, 10)
    for x in (-0.09, 0.09):
        dk.ring(p, (x, 0, 0), (1, 0, 0), R * 0.55, 0.028, steel, 24, 5)
    for k in range(12):
        a = 2 * math.pi * k / 12 + 0.13
        d = Vector((0, math.cos(a), math.sin(a)))
        side = 1 if k % 2 else -1
        dk.bar(p, Vector((side * 0.17, 0, 0)) + d * 0.24, Vector((side * 0.05, 0, 0)) + d * (R - 0.08), steel, 0.1, 0.022,
               Vector((1, 0, 0)))
    for k in range(6):
        a = 2 * math.pi * k / 6
        ft.tube(p, (-0.29, math.cos(a) * 0.17, math.sin(a) * 0.17), (0.29, math.cos(a) * 0.17, math.sin(a) * 0.17), 0.025, steel, 6)
    return p


def _headframe(p: Piece, steel: str, stone: str, roof_at) -> None:
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for sx, sy in corners:
        ibeam(p, _leg(sx, sy, 0.3), _leg(sx, sy, DECK), steel, 0.32, 0.24, hint=(sx, 0, 0))
        dk.frustum(p, (_leg(sx, sy, 0).x, _leg(sx, sy, 0).y), (0.9, 0.9), (0.62, 0.62), -0.2, 0.32, stone)
    levels = (5.0, 7.2, 9.4, DECK - 0.07)
    for k0, k1 in ((0, 1), (1, 2), (2, 3), (3, 0)):
        (ax_, ay_), (bx_, by_) = corners[k0], corners[k1]
        normal = Vector(((ax_ + bx_) / 2, (ay_ + by_) / 2, 0)).normalized()
        for z in levels:
            dk.bar(p, _leg(ax_, ay_, z), _leg(bx_, by_, z), steel, 0.2, 0.03, normal)
        for z0, z1 in zip(levels[:-1], levels[1:]):
            angle(p, _leg(ax_, ay_, z0) + normal * 0.06, _leg(bx_, by_, z1) + normal * 0.06, steel, 0.09, normal)
            angle(p, _leg(bx_, by_, z0) + normal * 0.1, _leg(ax_, ay_, z1) + normal * 0.1, steel, 0.09, normal)
    # 顶部绞轮平台：轮槽两侧铺板，纵梁伸到后撑顶；轴承座托住绞轮轴。
    y0, y1, z = S.y - 0.95, W.y + R + 0.5, DECK
    for sx in (-1, 1):
        ibeam(p, (S.x + sx * 0.8, y0, z - 0.17), (S.x + sx * 0.8, y1, z - 0.17), steel, 0.34, 0.2, hint=UP)
        dk.plank(p, (S.x + sx * 0.62, (y0 + y1) / 2, z + 0.03), (0.74, y1 - y0, 0.05), steel)
        dk.plank(p, (W.x + sx * 0.5, W.y, (z + W.z) / 2), (0.3, 0.6, W.z - z), steel)
        dk.plank(p, (W.x + sx * 0.5, W.y, W.z + 0.06), (0.36, 0.46, 0.2), steel)
        for dy in (-0.18, 0.18):
            ft.tube(p, (W.x + sx * 0.5, W.y + dy, W.z - 0.1), (W.x + sx * 0.5, W.y + dy, W.z + 0.22), 0.025, steel, 6)
    for y in (y0 + 0.1, y1 - 0.1):
        dk.plank(p, (S.x, y, z + 0.03), (1.98, 0.22, 0.05), steel)
    railing(p, [(S.x - 0.98, y1, z + 0.05), (S.x - 0.98, y0, z + 0.05), (S.x + 0.98, y0, z + 0.05), (S.x + 0.98, y1, z + 0.05)],
            steel, 1.0, 1.3)
    lamp(p, (S.x + 0.6, y0 - 0.5, z + 0.75), steel, (0.3, -0.6, -1.0), 0.7, (S.x + 0.6, y0, z + 1.0))
    # 后撑：两根斜撑落到卷扬机房前，横撑、交叉撑与连向后腿的水平撑。
    feet = [Vector((S.x + sx * 1.75, 3.45, 0.3)) for sx in (-1, 1)]
    tops = [Vector((S.x + sx * 0.8, y1 - 0.35, z - 0.3)) for sx in (-1, 1)]
    for foot, top in zip(feet, tops):
        ibeam(p, foot, top, steel, 0.36, 0.26, hint=(0, 1, 0.3))
        dk.frustum(p, (foot.x, foot.y), (1.0, 1.0), (0.7, 0.7), -0.2, 0.34, stone)
    for t in (0.3, 0.55, 0.8):
        a, b = feet[0].lerp(tops[0], t), feet[1].lerp(tops[1], t)
        dk.bar(p, a, b, steel, 0.18, 0.03, (0, 1, 0.3))
        for sx, q in ((-1, a), (1, b)):
            ibeam(p, q, _leg(sx, 1, q.z), steel, 0.18, 0.12, hint=UP)
    for t0, t1 in ((0.3, 0.55), (0.55, 0.8)):
        angle(p, feet[0].lerp(tops[0], t0), feet[1].lerp(tops[1], t1), steel, 0.08, (0, 1, 0.3))
        angle(p, feet[1].lerp(tops[1], t0), feet[0].lerp(tops[0], t1), steel, 0.08, (0, 1, 0.3))
    # 爬梯与护笼：沿井架左面自井口棚顶到平台。
    lx, ly = S.x - 1.32, S.y - 0.35
    base = roof_at(ly) + 0.1
    dk.ladder(p, (lx, ly, base), (lx, ly, z + 0.05), (0, 1, 0), steel, 0.44, 0.3, 0.02)
    for zz in (base + 0.6, 7.2, 9.4, 11.0):
        ibeam(p, (lx + 0.02, ly, zz), _leg(-1, -1, zz).lerp(_leg(-1, 1, zz), 0.5), steel, 0.08, 0.06, hint=UP)
    hoops = [base + 1.6 + i * 1.0 for i in range(int((z - base - 1.6) / 1.0) + 1)]
    for zz in hoops:
        dk.ring(p, (lx - 0.1, ly, zz), UP, 0.36, 0.014, steel, 10, 4, arc=(math.pi * 0.42, math.pi * 1.58))
    for a in (math.pi * 0.75, math.pi, math.pi * 1.25):
        q = Vector((lx - 0.1 + math.cos(a) * 0.36, ly + math.sin(a) * 0.36, 0))
        dk.bar(p, q + UP * hoops[0], q + UP * hoops[-1], steel, 0.04, 0.008, Vector((math.cos(a), math.sin(a), 0)))
    # 钢丝绳：前侧垂直入井。
    ft.tube(p, (W.x, W.y - R + 0.03, W.z), (W.x, W.y - R + 0.03, roof_at(S.y) - 0.2), 0.025, steel, 6)
    p.socket("socket.rope.shaft", (W.x, W.y - R + 0.03, roof_at(S.y) + 0.3))


def _rope_to_house(p: Piece, steel: str, drum: Vector, wall_y: float) -> float:
    """绞轮后侧切点到卷扬滚筒的斜绳，返回穿过机房前山墙处的高度。"""
    d = drum - W
    n = Vector((0, -d.z, d.y)).normalized()
    if n.z < 0:
        n = -n
    a = W + n * (R - 0.03)
    port = a.lerp(drum, (wall_y - a.y) / (drum.y - a.y))
    ft.tube(p, a, port + (drum - a).normalized() * 0.4, 0.025, steel, 6)
    return port.z


def _headhouse(p: Piece, tin: str, stone: str, steel: str, rng: random.Random):
    """瓦楞井口棚：单坡顶（后高前低），东墙开矿车门、南墙人行门与窗；井架腿穿顶处加泛水罩。返回屋面高度函数。"""
    x0, x1, y0, y1 = -4.6, -0.2, -4.2, 0.2

    def top(y):
        return 3.9 + 0.8 * (y - y0) / (y1 - y0)

    walls = (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))
    holes = {0: [(0.6, 1.9, 2.3, 3.3), (2.9, 3.9, 0.0, 2.15)], 1: [(1.4, 3.0, 0.0, 2.5)], 3: [(1.6, 2.8, 2.2, 3.2)]}
    for w, ((ax_, ay_), (bx_, by_)) in enumerate(walls):
        a, b = Vector((ax_, ay_, 0)), Vector((bx_, by_, 0))
        cut = holes.get(w, [])
        clad_wall(p, a, b, 0.55, lambda q: top(q.y), cut, tin, rng)
        m = dk.basis(a, b - a)
        length = (b - a).length
        dk.slab(p, m, -0.1, length + 0.1, -0.1, 0.6, 0.6, 0.3, stone, y0=0.06)
        for c0, c1, z0, z1 in cut:
            for c in (c0, c1):
                dk.slab(p, m, c - 0.05, c + 0.05, max(z0, 0.55), z1, z1, 0.12, steel, y0=0.08)
            dk.slab(p, m, c0 - 0.05, c1 + 0.05, z1, z1 + 0.1, z1 + 0.1, 0.12, steel, y0=0.08)
            if z0 > 0.6:
                dk.slab(p, m, c0 - 0.1, c1 + 0.1, z0 - 0.08, z0, z0, 0.2, steel, y0=0.12)
                pane(p, m @ Matrix.Translation(((c0 + c1) / 2, -0.03, (z0 + z1) / 2)), (c1 - c0, 0.02, z1 - z0), steel)
                dk.slab(p, m, (c0 + c1) / 2 - 0.025, (c0 + c1) / 2 + 0.025, z0, z1, z1, 0.06, steel, y0=0.0)
            elif w == 0:
                dk.slab(p, m, c0, c1, 0.05, z1, z1, 0.05, steel, y0=-0.08)
    for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ibeam(p, (cx, cy, 0.5), (cx, cy, top(cy) + 0.05), steel, 0.2, 0.14, hint=(1, 0, 0))
    over = 0.3
    roof_sheets(p, (x0 - over, y1 + over, top(y1 + over) + 0.1), (x1 + over, y1 + over, top(y1 + over) + 0.1),
                ((x0 + x1) / 2, y0 - over, top(y0 - over) + 0.1), tin, rng)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = _leg(sx, sy, 4.4)
        q = _leg(sx, sy, top(q.y) + 0.1)
        ft.lathe(p, [(0.0, 0.0), (0.36, 0.0), (0.32, 0.12), (0.24, 0.32), (0.0, 0.32)], tin, 8, (q.x, q.y, q.z), soft=False)
    kit.vent_cap(p, x0 + 0.9, y1 - 0.7, top(y1 - 0.7) + 0.1, 0.3, 0.8)
    lamp(p, (x1 + 0.55, S.y - 1.2, 2.95), steel, (0.3, 0, -1), 0.55, (x1 + 0.02, S.y - 1.2, 3.05))
    for i in range(3):
        dk.plank(p, (-1.2, y0 - 0.2 - i * 0.28, 0.08), (1.5, 0.3, 0.16 - i * 0.05), stone)
    return top


def mine():
    """矿井：钢架井架 + 独立绞轮 Rotor；瓦楞井口棚、石砌卷扬机房（高窗、山墙绳孔）、锅炉房与砖烟囱（铁箍、烟熏点）；
    窄轨自井口棚东门伸向煤堆（装煤矿车、空车、车挡）；煤堆与散落煤块、蒸汽管架、矿灯房、储气罐、油桶、钠灯与备用钢轨。"""
    asset = "mine"
    names = materials(asset, [("wall", ("trim.architecture.stone-block", (0.6, 0.56, 0.52), 2.5)),
                              ("roof", ("trim.metal.corrugated", (0.55, 0.52, 0.48), 2.0, 1.0)),
                              ("trim", ("trim.metal.rust-plate", (0.56, 0.47, 0.41), 1.5, 1.0)),
                              ("coal", ("env.grayharbor.rock", (0.19, 0.19, 0.2), 2.0))])
    stone, tin, steel, coal = names
    p = piece(asset, names)
    rng = random.Random(8101)
    roof_at = _headhouse(p, tin, stone, steel, rng)
    _headframe(p, steel, stone, roof_at)
    # 卷扬机房：石砌、山墙朝井架，钢丝绳穿山墙绳孔。
    hx, hy, hd = -2.4, 5.45, 3.0
    top = kit.shell(p, 6.4, hd, 1, 4.6, {"south": [Opening(1.1, 1.1, 1.4, 2.4), Opening(3.2, 1.4, 0.0, 2.6, "door"), Opening(5.3, 1.1, 1.4, 2.4)],
                                         "west": [Opening(1.5, 1.0, 1.5, 2.0)],
                                         "north": [Opening(1.6, 1.1, 1.4, 2.4), Opening(4.8, 1.1, 1.4, 2.4)]},
                    thickness=0.35, plinth=0.4, origin=(hx, hy))
    kit.gable_roof(p, 6.4, hd, top, 38, overhang=0.22, thickness=0.14, ridge_along_x=False, origin=(hx, hy))
    rope_z = _rope_to_house(p, steel, Vector((W.x, 5.9, 1.8)), hy - hd / 2)
    dk.block(p, Matrix.Translation((W.x, hy - hd / 2 - 0.05, rope_z)), (0.7, 0.16, 0.7), steel)
    dk.block(p, Matrix.Translation((W.x, hy - hd / 2 - 0.12, rope_z)), (0.42, 0.04, 0.42), coal)
    # 锅炉房与砖烟囱。
    btop = kit.shell(p, 2.8, 2.45, 1, 3.0, {"south": [Opening(1.4, 1.0, 0.0, 2.1, "door")], "east": [Opening(1.2, 0.9, 1.3, 0.9, "vent")]},
                     thickness=0.3, plinth=0.35, origin=(2.2, 5.625))
    kit.shed_roof(p, 2.8, 2.45, btop, 0.7, overhang=0.2, origin=(2.2, 5.625))
    cx, cy = 4.25, 5.7
    dk.frustum(p, (cx, cy), (1.3, 1.3), (1.1, 1.1), -0.1, 2.6, stone)
    dk.plank(p, (cx, cy, 2.7), (1.3, 1.3, 0.2), stone)
    ft.lathe(p, [(0.0, 2.6), (0.56, 2.6), (0.52, 6.0), (0.46, 9.8), (0.56, 9.9), (0.56, 10.2), (0.4, 10.2), (0.38, 9.6), (0.0, 9.6)],
             stone, 16, (cx, cy, 0.0), soft=False)
    for zz in (4.0, 5.6, 7.2, 8.8):
        dk.ring(p, (cx, cy, zz), UP, 0.55 - (zz - 2.6) * 0.0135, 0.022, steel, 16, 4)
    p.soot_points.append((cx, cy, 10.2))
    p.socket("socket.smoke.chimney", (cx, cy, 10.4))
    bk.flange_pipe(p, [(1.6, 4.3, 2.6), (1.6, -0.7, 2.6), (-0.12, -0.7, 2.6)], 0.09, steel)
    for y in (3.0, 1.0):
        ibeam(p, (1.6, y, 0.0), (1.6, y, 2.48), steel, 0.14, 0.1, hint=(1, 0, 0))
        dk.plank(p, (1.6, y, 2.47), (0.5, 0.14, 0.06), steel)
    # 窄轨、矿车、车挡、煤堆。
    bk.track(p, [(-1.0, S.y, 0.0), (1.95, S.y, 0.0)], steel, stone, rng=rng)
    dk.plank(p, (1.95, S.y, 0.4), (0.22, 0.9, 0.4), steel)
    for dy in (-0.3, 0.3):
        ft.tube(p, (1.85, S.y + dy, 0.12), (1.95, S.y + dy, 0.45), 0.04, steel, 6)
    bk.tub(p, (-0.35, S.y), 0.0, steel, coal, rng, z=0.17)
    bk.tub(p, (1.15, S.y), 0.0, steel, None, rng, z=0.17)
    bk.heap(p, (4.5, -3.7, 0.0), 2.3, 2.6, 2.5, coal, rng, 0.4, 70, (0.12, 0.34), 22, 0.16)
    bk.heap(p, (2.95, -2.75, 0.0), 1.05, 0.95, 0.8, coal, rng, 0.2, 10, (0.08, 0.2), 14, 0.2)
    dk.rubble(p, (4.0, -3.5, 0.0), 2.7, coal, rng, 22, (0.1, 0.28), 0.5)
    dk.rubble(p, (0.4, S.y - 0.9, 0.0), 0.9, coal, rng, 8, (0.08, 0.18), 0.5)
    p.socket("socket.dust.coal", (3.0, -2.6, 1.2))
    p.soot_points += [(3.0, -2.6, 0.4), (0.4, S.y, 0.3)]
    # 矿灯房、储气罐、油桶、钠灯杆、备用钢轨。
    lx0, lx1, ly0, ly1 = 4.2, 6.8, 1.1, 3.1
    for w, ((ax_, ay_), (bx_, by_)) in enumerate((((lx0, ly0), (lx1, ly0)), ((lx1, ly0), (lx1, ly1)), ((lx1, ly1), (lx0, ly1)),
                                                  ((lx0, ly1), (lx0, ly0)))):
        hole = [(0.75, 1.65, 0.0, 2.1)] if w == 0 else [(0.7, 1.3, 1.3, 1.9)] if w == 3 else []
        clad_wall(p, (ax_, ay_, 0), (bx_, by_, 0), 0.3, lambda q: 2.55 + 0.25 * (q.y - ly0) / (ly1 - ly0), hole, tin, rng)
        if w == 3:
            pane(p, Matrix.Translation((lx0 + 0.02, ly1 - 1.0, 1.6)), (0.03, 0.6, 0.6), steel)
    dk.plank(p, ((lx0 + lx1) / 2, (ly0 + ly1) / 2, 0.15), (lx1 - lx0 + 0.2, ly1 - ly0 + 0.2, 0.3), stone)
    dk.plank(p, (lx0 + 1.2, ly0 - 0.04, 1.2), (0.86, 0.05, 1.8), steel)
    roof_sheets(p, (lx0 - 0.25, ly1 + 0.3, 2.95), (lx1 + 0.25, ly1 + 0.3, 2.95), ((lx0 + lx1) / 2, ly0 - 0.3, 2.6), tin, rng)
    ft.tube(p, (lx1 - 0.6, ly1 - 0.5, 2.4), (lx1 - 0.6, ly1 - 0.5, 3.9), 0.07, steel, 8)
    ft.lathe(p, [(0.0, 0.0), (0.18, 0.0), (0.04, 0.14), (0.0, 0.15)], steel, 8, (lx1 - 0.6, ly1 - 0.5, 3.92), soft=False)
    p.soot_points.append((lx1 - 0.6, ly1 - 0.5, 3.9))
    ft.lathe(p, [(0.0, 0.3), (0.5, 0.3), (0.55, 0.45), (0.55, 2.4), (0.4, 2.7), (0.0, 2.75)], steel, 14, (6.5, 4.8, 0.0))
    for k in range(3):
        a = 2 * math.pi * k / 3
        ft.tube(p, (6.5 + math.cos(a) * 0.45, 4.8 + math.sin(a) * 0.45, 0.0), (6.5 + math.cos(a) * 0.45, 4.8 + math.sin(a) * 0.45, 0.5),
                0.04, steel, 6)
    dk.handwheel(p, (6.5, 4.22, 1.2), (0, -1, 0), 0.16, steel)
    for q in ((3.5, 3.4), (3.95, 3.1), (3.6, 2.75)):
        dk.drum(p, (q[0], q[1], 0.0), steel)
    ft.tube(p, (1.0, -5.6, 0.0), (1.0, -5.6, 5.6), 0.07, steel, 8)
    dk.frustum(p, (1.0, -5.6), (0.5, 0.5), (0.36, 0.36), -0.1, 0.3, stone)
    lamp(p, (1.7, -5.3, 5.5), steel, (0.4, 0.4, -1), 0.7, (1.0, -5.6, 5.5))
    for i in range(5):
        y = -6.75 + (i % 3) * 0.2 + (i // 3) * 0.1
        dk.member(p, [(-6.9, y, 0.08 + (i // 3) * 0.08), (-4.4, y + 0.08, 0.08 + (i // 3) * 0.08)], steel, bk.RAIL, UP)
    for x in (-6.4, -4.9):
        dk.plank(p, (x, -6.5, 0.04), (0.14, 0.9, 0.08), stone)
    # 矸石堆（井下带出的废石）与电缆盘、卷扬机房屋脊气窗与落水管。
    for i in range(52):
        a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random()) * 1.1
        s = rng.uniform(0.16, 0.38)
        ft.stone(p, (-6.0 + math.cos(a) * r, -1.4 + math.sin(a) * r * 1.2, max(0.0, 1.25 * (1 - r / 1.15)) + s * 0.1),
                 (s * 1.4, s, s * 0.7), stone, rng, rng.uniform(0, math.pi), rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.32, 0.07)
    drum = Vector((-3.4, -5.5, 0.62))
    for dx in (-0.36, 0.36):
        ft.lathe(p, [(0.0, -0.05), (0.62, -0.05), (0.62, 0.05), (0.0, 0.05)], steel, 16, matrix=dk.axis(drum + Vector((dx, 0, 0)), (1, 0, 0)),
                 soft=False)
    ft.lathe(p, [(0.0, -0.36), (0.34, -0.36), (0.36, 0.36), (0.0, 0.36)], coal, 14, matrix=dk.axis(drum, (1, 0, 0)))
    ridge = top + 3.2 * math.tan(math.radians(38))
    dk.plank(p, (hx, hy, ridge + 0.32), (0.7, 1.4, 0.45), tin)
    dk.plank(p, (hx, hy, ridge + 0.6), (0.95, 1.7, 0.08), tin)
    for sx in (-1, 1):
        ft.tube(p, (hx + sx * 3.36, hy - 1.62, 0.1), (hx + sx * 3.36, hy - 1.62, top - 0.15), 0.05, steel, 6)
    obj, sockets = done(p, rust_height=2.2)
    rotor, _ = done(_rotor(steel), ground_z=-W.z, rust_height=0.2)
    rotor.location = W
    rotor.parent = obj
    return obj, {"children": [rotor], "sockets": sockets,
                 "rotatingNodes": {"Rotor": {"axis": "X (glTF local; the sheave lies in the local YZ plane)",
                                             "pivot": [round(W.x, 3), round(W.z, 3), round(-W.y, 3)],
                                             "note": "spin about local X while the cage runs; reverse for the down-run; about 0.3-0.6 rev/s"}},
                 "collision": "box 4.8 × 4.8 m headhouse + tapered tower box to 14 m + hoist house box 6.8 × 3.4 × 7.5 m",
                 "notes": "shaft under the headhouse; the rope drops at socket.rope.shaft; coal heap on the front-right (+X, +Z) side"}
