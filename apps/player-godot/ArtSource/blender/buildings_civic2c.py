"""霜港城建第二批：中继附属、训练场、防风墙。

核心职责：按剪影记忆点拼装中继附属（石台基 + 控制室 + 三只储能电容罐与检修平台 + 中央铜绿线圈塔与信号冠环 +
          变压器散热片与套管 + 铜管线与阀站），呼应中继炉的铜壳、绝缘子与天线环；
          训练场（夯土场地 + 原木围边 + 靶挡墙与木靶 + 攀爬墙、单杠架、跨栏、平衡木 + 沙袋掩体 + 刺杀靶 + 兵器架 + 小哨棚）；
          防风墙（迎风面横钉厚木板与补丁铁皮、沙袋压脚、观察缝与挡板，背风面竖板、斜撑与背风雪坡）。
交互契约：复用 buildings_civic2 的共享助手；返回已收尾的单个对象 bld.<id>.t1.lod0。中继附属第 4 槽 signal 绑定 role=signal，
          由引擎按 gh_signal 让线圈冠环与绝缘子发冷青脉冲（与中继炉天线同一读数）；防风墙第 4 槽为背风雪坡。Blender 内 −Y 为正面。
约束与禁忌：防风墙的背风雪坡是挡风功能本身的体量（与既有雪堆资产同做法），其余积雪仍由着色器参数驱动；
          不写可读文字；几何不低于 z=0；本文件保持 500 行以内。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import kit_architecture as kit
from buildings_civic2 import beam, check_bounds, facing, hanging_lamp, lathe, new_building, register, sandbag, slots_as, torus
from kit_architecture import Opening

_INSULATOR = ((0.1, 0.0), (0.1, 0.04), (0.22, 0.07), (0.22, 0.1), (0.1, 0.13), (0.1, 0.18), (0.22, 0.21), (0.22, 0.24),
              (0.1, 0.27), (0.1, 0.32), (0.22, 0.35), (0.22, 0.38), (0.1, 0.41), (0.1, 0.48))


def _insulator(b, x: float, y: float, z: float, slot: str, scale: float = 1.0, matrix: Matrix | None = None) -> float:
    """三裙绝缘子串；返回顶端高度。"""
    at = (matrix if matrix is not None else Matrix.Translation((x, y, z))) @ Matrix.Scale(scale, 4)
    lathe(b, at, _INSULATOR, slot, 10)
    return z + 0.48 * scale


# ---------------------------------------------------------------------------
# 中继附属
# ---------------------------------------------------------------------------

def relay_annex():
    """中继附属：核心环中继修复与储能（14.5×14.5）。石台基上的控制室、三只铜箍储能罐与检修平台、
    中央 9 米铜绿线圈塔（冠环接 signal 读数）、带散热片与套管的变压器、铜管线、阀站与探照灯。"""
    wall, metal, copper, signal = register("relay-annex", ("wall", "trim.architecture.stone-block", (0.64, 0.62, 0.58), 3.0),
                                           ("metal", "trim.metal.painted", (0.42, 0.47, 0.46), 1.5, 1.0),
                                           ("copper", "trim.metal.copper", (0.5, 0.7, 0.62), 1.5, 1.0, {"patina": 0.65}),
                                           ("signal", "trim.metal.painted", (0.7, 0.74, 0.76), 1.0, 1.0, {"role": "signal"}))
    b = new_building("relay-annex", (wall, metal, copper, signal))
    bb = b.builder
    pad = 0.45
    bb.box((0, 0, 0.15), (14.2, 14.2, 0.3), wall)
    bb.box((0, 0, 0.375), (13.4, 13.4, 0.15), wall)
    for k in range(7):
        bb.box((-4.4 + k * 0.62, -0.9, pad + 0.015), (0.56, 0.6, 0.03), metal)
        bb.box((3.05, 2.6 - k * 0.62, pad + 0.015), (0.6, 0.56, 0.03), metal)
    # 控制室：石墙平顶，门窗朝南；屋面通风帽，北墙接入自中继炉来的三根铜管。
    hx, hy = -4.6, 4.7
    top = kit.shell(b, 4.4, 4.0, 1, 3.2, {"south": [Opening(1.2, 1.0, 0.0, 2.1, "door"), Opening(3.1, 1.2, 1.0, 1.0)],
                                          "east": [Opening(2.0, 1.2, 1.0, 1.0)], "west": [Opening(2.0, 0.8, 1.6, 0.5, "vent")]},
                    thickness=0.35, plinth=0.75, origin=(hx, hy))
    kit.flat_roof(b, 4.4, 4.0, top, parapet=0.4, origin=(hx, hy))
    kit.vent_cap(b, hx + 0.8, hy + 0.6, top + 0.2, 0.35, 0.8)
    with slots_as(b, trim=copper):
        for k in range(3):
            x = hx - 1.0 + k * 1.0
            kit.pipe_run(b, [(x, 6.98, pad), (x, 6.98, 1.8 + k * 0.3), (x, hy + 1.9, 1.8 + k * 0.3)], 0.12, 1.5)
    for x in (hx - 1.4, hx + 1.4):
        _insulator(b, x, hy - 1.5, top + 0.2, signal, 0.8)
    hanging_lamp(b, hx - 1.0, hy - 2.25, 0.75 + 2.5, 0.1, metal)
    beam(b, (hx - 1.0, hy - 2.0, 3.25), (hx - 1.0, hy - 2.28, 3.25), 0.05, 0.05, metal)
    # 储能电容罐 ×3：混凝土座、铜箍罐身、穹顶、绝缘子与球形端子（signal）。
    tanks = (-0.6, 1.9, 4.4)
    ty = 5.0
    for x in tanks:
        bb.cylinder((x, ty, pad), 1.15, 0.4, wall, 16)
        lathe(b, (x, ty, pad + 0.4), ((0.95, 0.0), (0.95, 4.6), (0.8, 4.95), (0.45, 5.15), (0.0, 5.2)), metal, 18)
        for z in (1.0, 2.0, 3.0, 4.0):
            bb.cylinder((x, ty, pad + 0.4 + z), 0.985, 0.12, copper, 18)
        tip = _insulator(b, x, ty, pad + 5.5, signal, 1.2)
        lathe(b, (x, ty, tip), ((0.0, 0.0), (0.12, 0.03), (0.18, 0.15), (0.12, 0.28), (0.0, 0.31)), signal, 10)
        lathe(b, facing((x, ty - 0.97, pad + 1.9)), ((0.16, 0.0), (0.16, 0.06), (0.0, 0.08)), copper, 12)
        b.mark_glass(lathe(b, facing((x, ty - 1.02, pad + 1.9)), ((0.12, 0.0), (0.0, 0.02)), copper, 12))
    # 检修平台：沿罐前的钢格栅走道、立柱与剪刀撑、护栏与爬梯。
    pz = 4.2
    bb.box((1.9, 3.45, pz + 0.035), (7.6, 0.85, 0.07), metal)
    for x in (-1.8, 0.6, 3.2, 5.6):
        for y in (3.1, 3.8):
            bb.tube_between((x, y, pad), (x, y, pz), 0.06, metal, 8)
    for x0, x1 in ((-1.8, 0.6), (0.6, 3.2), (3.2, 5.6)):
        bb.tube_between((x0, 3.1, pad + 0.3), (x1, 3.1, pz - 0.2), 0.035, metal, 6)
        bb.tube_between((x1, 3.1, pad + 0.3), (x0, 3.1, pz - 0.2), 0.035, metal, 6)
    for y in (3.04, 3.86):
        bb.box((1.9, y, pz + 0.12), (7.6, 0.02, 0.14), metal)
    with slots_as(b, trim=metal):
        kit.railing(b, [(-1.85, 3.05, pz + 0.07), (5.65, 3.05, pz + 0.07)], 1.05, 1.25)
        kit.railing(b, [(-1.85, 3.85, pz + 0.07), (-1.85, 3.05, pz + 0.07)], 1.05, 1.0)
        kit.ladder(b, (-2.05, 3.45, pad), pz - pad + 0.9, math.pi / 2, 0.5)
    # 线圈塔：石座、绝缘支柱、铜底盘、芯柱、铜螺旋线圈与撑条、顶盘、信号冠环与尖针。
    cx, cy = 1.4, -1.2
    bb.box((cx, cy, pad + 0.3), (2.6, 2.6, 0.6), wall)
    bb.box((cx, cy, pad + 0.725), (2.0, 2.0, 0.25), wall)
    base = pad + 0.85
    for dx in (-0.75, 0.75):
        for dy in (-0.75, 0.75):
            _insulator(b, cx + dx, cy + dy, base, signal, 1.0)
    lathe(b, (cx, cy, base + 0.48), ((1.1, 0.0), (1.1, 0.1), (0.0, 0.1)), copper, 24)
    bb.cylinder((cx, cy, base + 0.58), 0.32, 5.0, metal, 16)
    turns, per_turn, z0, z1, r = 11, 18, base + 0.8, base + 5.2, 0.8
    steps = turns * per_turn
    points = [Vector((cx + r * math.cos(2 * math.pi * i / per_turn), cy + r * math.sin(2 * math.pi * i / per_turn), z0 + (z1 - z0) * i / steps))
              for i in range(steps + 1)]
    for p, q in zip(points[:-1], points[1:]):
        bb.tube_between(p, q, 0.055, copper, 6, caps=False)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        bb.oriented_box(Matrix.Translation((cx + math.cos(a) * 0.88, cy + math.sin(a) * 0.88, (z0 + z1) / 2)) @ Matrix.Rotation(a, 4, "Z"),
                        (0.07, 0.12, z1 - z0 + 0.4), metal)
    lathe(b, (cx, cy, base + 5.58), ((1.0, 0.0), (1.0, 0.1), (0.5, 0.2), (0.0, 0.22)), copper, 24)
    for k in range(4):
        a = k * math.pi / 2
        bb.tube_between((cx + math.cos(a) * 0.4, cy + math.sin(a) * 0.4, base + 5.75), (cx + math.cos(a) * 0.95, cy + math.sin(a) * 0.95, base + 6.3), 0.04, copper, 6)
    torus(b, (cx, cy, base + 6.35), 1.0, 0.17, signal, 28, 8)
    lathe(b, (cx, cy, base + 5.75), ((0.14, 0.0), (0.06, 1.6), (0.0, 1.75)), signal, 10)
    with slots_as(b, trim=metal):
        ring = [(cx + math.cos(t) * 2.0, cy + math.sin(t) * 2.0, pad) for t in (math.pi / 16 + 2 * math.pi * i / 16 for i in range(17))]
        kit.railing(b, ring, 1.0, 1.4)
    # 变压器：油箱、两侧散热片、储油柜、三只高压套管；导线经门架引入控制室。
    tx, ty2 = -4.4, -3.6
    bb.box((tx, ty2, pad + 0.15), (3.2, 2.2, 0.3), wall)
    bb.box((tx, ty2, pad + 1.3), (2.8, 1.8, 2.0), metal)
    bb.box((tx, ty2, pad + 2.34), (2.9, 1.9, 0.08), metal)
    for s in (-1, 1):
        for k in range(9):
            bb.box((tx - 1.2 + k * 0.3, ty2 + s * 1.15, pad + 1.3), (0.05, 0.5, 1.5), metal)
        for z in (pad + 0.5, pad + 2.1):
            bb.tube_between((tx - 1.3, ty2 + s * 1.15, z), (tx + 1.3, ty2 + s * 1.15, z), 0.05, metal, 8)
    lathe(b, Matrix.Translation((tx - 0.8, ty2 + 0.55, pad + 2.85)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
          ((0.0, 0.0), (0.3, 0.03), (0.3, 1.57), (0.0, 1.6)), metal, 14)
    for x in (tx - 0.6, tx + 0.6):
        bb.box((x, ty2 + 0.55, pad + 2.5), (0.1, 0.3, 0.4), metal)
    for k, x in enumerate((tx - 0.8, tx, tx + 0.8)):
        tip = _insulator(b, x, ty2 - 0.4, pad + 2.38, signal, 1.4)
        bb.cylinder((x, ty2 - 0.4, tip), 0.05, 0.15, copper, 8)
        g0 = Vector((x, ty2 - 0.4, tip + 0.15))
        g1 = Vector((x, -1.6, 4.35))
        g2 = Vector((x, hy - 2.02, 3.4))
        bb.tube_between(g0, g1, 0.03, copper, 6, caps=False)
        bb.tube_between(g1, g2, 0.03, copper, 6, caps=False)
        _insulator(b, x, -1.6, 3.85, signal, 0.9)
    for x in (tx - 1.6, tx + 1.6):
        bb.tube_between((x, -1.6, pad), (x, -1.6, 4.4), 0.08, metal, 8)
    bb.box((tx, -1.6, 3.78), (3.4, 0.2, 0.16), metal)
    # 铜管线：罐底汇流到线圈座；阀站（阀轮、压力表）；探照灯杆。
    lz = pad + 0.22
    with slots_as(b, trim=copper):
        for k, x in enumerate(tanks):
            lane, end = 1.6 - k * 0.3, cx - 0.8 + k * 0.8
            kit.pipe_run(b, [(x, ty - 0.8, lz), (x, lane, lz), (end, lane, lz), (end, cy + 1.3, lz)], 0.1, 2.0)
            bb.box(((x + end) / 2, lane, pad + 0.06), (0.3, 0.3, 0.12), wall)
        kit.pipe_run(b, [(cx + 1.3, cy, lz), (5.6, cy, lz), (5.6, -4.6, lz), (6.85, -4.6, lz), (6.85, -4.6, 0.3)], 0.14, 2.0)
    for x, y in ((5.6, -2.6), (5.6, -3.9)):
        bb.cylinder((x, y, lz + 0.1), 0.05, 0.45, metal, 8)
        torus(b, (x, y, lz + 0.58), 0.26, 0.03, copper, 16, 6)
        for k in range(2):
            bb.oriented_box(Matrix.Translation((x, y, lz + 0.58)) @ Matrix.Rotation(k * math.pi / 2, 4, "Z"), (0.5, 0.03, 0.03), copper)
    lathe(b, facing((6.05, -4.6, lz + 0.6), math.pi / 2), ((0.14, 0.0), (0.14, 0.06), (0.0, 0.08)), copper, 12)
    b.mark_glass(lathe(b, facing((6.12, -4.6, lz + 0.6), math.pi / 2), ((0.11, 0.0), (0.0, 0.015)), copper, 12))
    bb.tube_between((5.7, -4.6, lz + 0.1), (6.06, -4.6, lz + 0.5), 0.025, copper, 6)
    bb.cylinder((6.6, -6.6, pad), 0.1, 5.2, metal, 10)
    bb.box((6.6, -6.6, pad + 5.2), (0.5, 0.2, 0.06), metal)
    lathe(b, facing((6.42, -6.42, pad + 5.0), -2.36), ((0.22, -0.2), (0.22, 0.1), (0.25, 0.14), (0.0, 0.14)), metal, 12)
    b.mark_glass(lathe(b, facing((6.42, -6.42, pad + 5.0), -2.36), ((0.2, 0.14), (0.0, 0.16)), metal, 12))
    # 前右：一排储能柜（铜端子、汇流排、指示灯）与一只铜缆盘。
    for k in range(3):
        x = 3.2 + k * 1.15
        bb.box((x, -5.9, pad + 0.85), (1.0, 0.7, 1.7), metal)
        bb.box((x, -5.9, pad + 1.74), (1.1, 0.8, 0.08), metal)
        bb.box((x, -6.26, pad + 0.85), (0.86, 0.03, 1.45), metal)
        for dx in (-0.25, 0.25):
            bb.cylinder((x + dx, -5.75, pad + 1.78), 0.06, 0.17, copper, 8)
        b.mark_glass(bb.box((x + 0.3, -6.29, pad + 1.4), (0.12, 0.03, 0.08), metal))
    bb.tube_between((2.9, -5.75, pad + 1.95), (5.8, -5.75, pad + 1.95), 0.04, copper, 8)
    reel = Matrix.Translation((3.7, -3.4, pad + 0.56)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    lathe(b, reel, ((0.56, 0.0), (0.56, 0.06), (0.38, 0.06), (0.38, 0.54), (0.56, 0.54), (0.56, 0.6)), metal, 16)
    lathe(b, reel, ((0.46, 0.07), (0.46, 0.53)), copper, 16)
    obj = kit.finalize(b, uv_meters=2.5, rust_height=2.0)
    check_bounds(obj, 14.5, 14.5)
    return obj


# ---------------------------------------------------------------------------
# 训练场
# ---------------------------------------------------------------------------

def training_ground():
    """训练场：外环民兵训练（14.5×14.5）。夯土场地与原木围边；后部挡箭木墙与三只木靶、兵器架、小哨棚；
    左侧攀爬墙与单杠架、前部跨栏与平衡木；右前沙袋掩体、右中三只刺杀靶与教官台。"""
    ground, wood, canvas = register("training-ground", ("ground", "env.grayharbor.mud", (0.55, 0.5, 0.44), 3.0),
                                    ("wood", "trim.wood.planks", (0.52, 0.45, 0.37), 1.5),
                                    ("canvas", "trim.fabric.canvas", (0.56, 0.51, 0.41), 1.0))
    b = new_building("training-ground", (ground, canvas, wood))
    bb = b.builder
    rng = random.Random(5)
    g = 0.1
    bb.box((0, 0, g / 2), (13.9, 13.9, g), ground)
    for s in (-1, 1):
        for a0, a1 in ((-7.0, 0.3), (-0.3, 7.0)):
            bb.tube_between((a0, s * 6.98, 0.13), (a1, s * 6.98, 0.13), 0.13, wood, 8)
            bb.tube_between((s * 6.98, a0, 0.13), (s * 6.98, a1, 0.13), 0.12, wood, 8)
    # 靶场：挡箭木墙（墙脚压沙袋）与三只木靶（木板、草靶、靶心，插着几支箭）。
    by = 6.35
    for x in (-6.6, -4.85, -3.1, -1.35, 0.4):
        bb.box((x, by, g + 1.15), (0.16, 0.16, 2.3), wood)
        beam(b, (x, by + 0.08, g + 1.6), (x, by + 0.45, g), 0.12, 0.12, wood)
    for row in range(8):
        bb.box((-3.1, by - 0.1, g + 0.15 + row * 0.27), (7.2, 0.05, 0.25), wood)
    for k in range(11):
        sandbag(b, -6.3 + k * 0.62, by - 0.33, g, 0.0, canvas, rng)
    for x in (-5.2, -3.0, -0.8):
        ty = 5.5
        for dx in (-0.45, 0.45):
            beam(b, (x + dx, ty + 0.18, g), (x + dx, ty, g + 1.9), 0.08, 0.08, wood)
        bb.box((x, ty, g + 1.86), (1.1, 0.1, 0.1), wood)
        bb.box((x, ty + 0.1, g + 0.7), (1.1, 0.08, 0.08), wood)
        for k, (radius, slot) in enumerate(((0.55, wood), (0.42, canvas), (0.27, wood), (0.12, canvas))):
            lathe(b, facing((x, ty - 0.06 - k * 0.015, g + 1.3)), ((radius, 0.0), (radius, 0.05), (0.0, 0.05)), slot, 20)
        for k in range(rng.randint(1, 3)):
            p = Vector((x + rng.uniform(-0.3, 0.3), ty - 0.1, g + 1.3 + rng.uniform(-0.3, 0.3)))
            bb.tube_between(p, p + Vector((rng.uniform(-0.05, 0.05), -0.55, rng.uniform(-0.02, 0.06))), 0.01, wood, 4)
    # 兵器架：两柱一横杆、脚槽，斜靠长棍与矛；两面圆盾靠在架前。
    rx, ry = 2.4, 6.25
    for x in (rx - 1.0, rx + 1.0):
        bb.box((x, ry, g + 0.75), (0.1, 0.1, 1.5), wood)
        bb.box((x, ry - 0.15, g + 0.04), (0.1, 0.6, 0.08), wood)
    bb.box((rx, ry, g + 1.42), (2.1, 0.1, 0.08), wood)
    bb.box((rx, ry - 0.32, g + 0.2), (2.1, 0.12, 0.1), wood)
    for k in range(8):
        x = rx - 0.85 + k * 0.24
        foot, top = Vector((x, ry - 0.3, g + 0.25)), Vector((x, ry - 0.02, g + 1.85 + rng.uniform(-0.15, 0.2)))
        bb.tube_between(foot, top, 0.022, wood, 6)
        if k % 3 == 0:
            bb.cone_between(top, top + (top - foot).normalized() * 0.22, 0.035, 0.004, wood, 6)
    for x in (rx - 0.5, rx + 0.45):
        lathe(b, facing((x, ry - 0.38, g + 0.36)) @ Matrix.Rotation(-0.45, 4, "X"), ((0.38, 0.0), (0.38, 0.04), (0.12, 0.09), (0.0, 0.1)), canvas, 16)
    # 小哨棚：木板墙、望口与侧门，帆布苫顶；门前长凳、水桶与报警木梆架。
    hx, hy, hs = 5.6, 5.65, 2.2
    z0 = g + 0.2
    bb.box((hx, hy, g + 0.1), (hs + 0.1, hs + 0.1, 0.2), wood)
    corners = [(hx - hs / 2, hy - hs / 2), (hx + hs / 2, hy - hs / 2), (hx + hs / 2, hy + hs / 2), (hx - hs / 2, hy + hs / 2)]
    sides = [[Opening(1.1, 1.3, 1.0, 0.6)], [Opening(1.1, 0.6, 1.2, 0.5)], [], [Opening(0.9, 0.9, 0.0, 1.95, "door")]]
    with slots_as(b, wall=wood):
        for i in range(4):
            kit.wall_segment(b, corners[i], corners[(i + 1) % 4], z0, 2.2, 0.08, sides[i])
    for x, y in corners:
        bb.box((x, y, z0 + 1.1), (0.14, 0.14, 2.2), wood)
    kit.shed_roof(b, hs, hs, z0 + 2.2, 0.4, overhang=0.22, origin=(hx, hy))
    bb.box((hx, hy - 1.5, g + 0.42), (1.4, 0.32, 0.05), wood)
    for x in (hx - 0.55, hx + 0.55):
        bb.box((x, hy - 1.5, g + 0.2), (0.08, 0.28, 0.4), wood)
    lathe(b, (hx - 1.55, hy - 1.25, g), ((0.26, 0.0), (0.3, 0.35), (0.26, 0.7)), wood, 12)
    for x in (hx - 2.2, hx - 1.6):
        bb.box((x, hy + 0.9, g + 0.95), (0.08, 0.08, 1.9), wood)
    bb.box((hx - 1.9, hy + 0.9, g + 1.86), (0.8, 0.1, 0.08), wood)
    bb.tube_between((hx - 1.9, hy + 0.9, g + 1.82), (hx - 1.9, hy + 0.9, g + 1.55), 0.01, canvas, 4, caps=False)
    bb.box((hx - 1.9, hy + 0.9, g + 1.3), (0.45, 0.06, 0.5), wood)
    # 攀爬墙：两面斜板 A 字墙，正面钉踏条，背面垂绳。
    cx, cy = -5.0, -0.2
    for s in (-1, 1):
        beam(b, (cx, cy + s * 0.75, g), (cx, cy + s * 0.08, g + 2.5), 2.4, 0.08, wood)
        for x in (cx - 1.25, cx + 1.25):
            beam(b, (x, cy + s * 0.78, g), (x, cy + s * 0.1, g + 2.5), 0.12, 0.12, wood)
    bb.box((cx, cy, g + 2.52), (2.7, 0.3, 0.12), wood)
    for k in range(6):
        t = 0.12 + k * 0.14
        bb.box((cx, cy - 0.75 + 0.67 * t - 0.06, g + 2.5 * t), (2.2, 0.06, 0.06), wood)
    for x in (cx - 0.6, cx + 0.5):
        bb.tube_between((x, cy + 0.12, g + 2.45), (x, cy + 0.85, g + 0.15), 0.025, canvas, 6)
    # 单杠架（云梯）：两端 A 字架、两道纵梁与横档，一端垂两根爬绳。
    mx0, mx1, my = -6.2, -3.6, -4.3
    for x in (mx0, mx1):
        for s in (-1, 1):
            beam(b, (x, my + s * 0.65, g), (x, my + s * 0.25, g + 2.5), 0.1, 0.1, wood)
        bb.box((x, my, g + 1.0), (0.08, 1.0, 0.08), wood)
    for s in (-1, 1):
        bb.box(((mx0 + mx1) / 2, my + s * 0.25, g + 2.56), (mx1 - mx0 + 0.3, 0.1, 0.1), wood)
    for k in range(7):
        x = mx0 + 0.35 + k * 0.32
        bb.tube_between((x, my - 0.25, g + 2.56), (x, my + 0.25, g + 2.56), 0.025, wood, 6)
    for x in (mx1 - 0.35, mx1 - 0.7):
        bb.tube_between((x, my + 0.25, g + 2.5), (x, my + 0.28, g + 0.45), 0.025, canvas, 6)
    # 跨栏、平衡木、教官台。
    for x in (-2.4, -1.0, 0.4):
        for s in (-1, 1):
            bb.box((x, -5.6 + s * 0.5, g + 0.42), (0.08, 0.08, 0.84), wood)
            bb.box((x, -5.6 + s * 0.5, g + 0.03), (0.5, 0.08, 0.06), wood)
        bb.box((x, -5.6, g + 0.8), (0.06, 1.1, 0.12), wood)
        bb.box((x, -5.6, g + 0.42), (0.04, 1.0, 0.06), wood)
    bb.tube_between((-2.5, -2.6, g + 0.62), (1.7, -2.6, g + 0.62), 0.13, wood, 10)
    for x in (-2.0, -0.4, 1.2):
        for s in (-1, 1):
            beam(b, (x, -2.6 + s * 0.4, g), (x, -2.6 - s * 0.05, g + 0.6), 0.08, 0.08, wood)
    bb.box((0.8, 2.9, g + 0.25), (1.6, 1.2, 0.5), wood)
    for k, h in enumerate((0.34, 0.17)):
        bb.box((0.8, 2.15 - k * 0.3, g + h / 2), (1.0, 0.3, h), wood)
    # 教官台旁旗杆与布旗（旗面纹样由引擎按派系替换）。
    for a in (0.2, 0.2 + math.pi / 2):
        bb.oriented_box(Matrix.Translation((1.9, 3.3, g + 0.05)) @ Matrix.Rotation(a, 4, "Z"), (0.7, 0.1, 0.1), wood)
    lathe(b, (1.9, 3.3, g), ((0.07, 0.0), (0.045, 4.2), (0.07, 4.25), (0.0, 4.33)), wood, 8)
    bb.box((2.38, 3.3, g + 3.85), (0.9, 0.02, 0.55), canvas)
    bb.tube_between((1.94, 3.3, g + 0.9), (1.94, 3.3, g + 4.1), 0.008, canvas, 4, caps=False)
    # 沙袋掩体：U 形四层，正面顶层留射击口；内有弹药箱。
    for layer in range(4):
        z = g + layer * 0.155
        off = 0.3 if layer % 2 else 0.0
        for k in range(6):
            x = 3.2 + off + k * 0.6
            if x <= 6.25 and not (layer == 3 and 4.3 < x < 5.2):
                sandbag(b, x, -6.35, z, 0.0, canvas, rng)
        for sx in (2.9, 6.5):
            for k in range(4):
                y = -5.95 + off + k * 0.6
                if y < -3.8:
                    sandbag(b, sx, y, z, math.pi / 2, canvas, rng)
    bb.box((4.2, -5.3, g + 0.2), (0.7, 0.45, 0.4), wood)
    bb.box((5.3, -4.9, g + 0.22), (1.2, 0.3, 0.06), wood)
    # 刺杀靶：十字木脚、立柱、麻袋躯干与头、横臂。
    for x in (3.6, 4.8, 6.0):
        y = 0.6
        for a in (0.3, 0.3 + math.pi / 2):
            bb.oriented_box(Matrix.Translation((x, y, g + 0.05)) @ Matrix.Rotation(a, 4, "Z"), (0.9, 0.1, 0.1), wood)
        bb.box((x, y, g + 1.05), (0.1, 0.1, 1.9), wood)
        lathe(b, (x, y, g + 0.85), ((0.17, 0.0), (0.24, 0.15), (0.25, 0.55), (0.2, 0.78), (0.08, 0.86), (0.08, 0.9)), canvas, 12)
        lathe(b, (x, y, g + 1.75), ((0.06, 0.0), (0.13, 0.08), (0.14, 0.2), (0.08, 0.3), (0.0, 0.32)), canvas, 10)
        bb.oriented_box(Matrix.Translation((x, y, g + 1.55)) @ Matrix.Rotation(rng.uniform(-0.3, 0.3), 4, "Z"), (0.9, 0.07, 0.07), wood)
    obj = kit.finalize(b, uv_meters=1.5)
    check_bounds(obj, 14.5, 14.5)
    return obj


# ---------------------------------------------------------------------------
# 防风墙
# ---------------------------------------------------------------------------

def _smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def windbreak():
    """防风墙：边环挡风保暖墙段（14×2.4）。迎风面（−Y）横钉厚木板、补丁铁皮与螺栓、沙袋压脚、三道观察缝带外翻挡板；
    背风面竖板、每柱一根斜撑与垫木、观察缝下的踏板，背风雪坡在踏板前被铲开。"""
    wood, metal, canvas, drift = register("windbreak", ("wood", "trim.wood.planks", (0.5, 0.45, 0.39), 1.5),
                                          ("metal", "trim.metal.corrugated", (0.55, 0.5, 0.45), 1.5, 1.0),
                                          ("canvas", "trim.fabric.canvas", (0.55, 0.5, 0.4), 1.0),
                                          ("drift", "env.grayharbor.snow", (0.9, 0.92, 0.95), 4.0))
    b = new_building("windbreak", (wood, metal, canvas, drift))
    bb = b.builder
    rng = random.Random(23)
    posts = (-6.85, -4.57, -2.28, 0.0, 2.28, 4.57, 6.85)
    slits = (-5.71, -1.14, 3.43)
    slit_row, row_h = 5, 0.27
    slit_z0, slit_z1 = 0.02 + slit_row * row_h, 0.02 + slit_row * row_h + 0.25
    for x in posts:
        bb.box((x, -0.3, 2.45), (0.24, 0.24, 4.9), wood)
        bb.box((x, -0.3, 4.92), (0.3, 0.3, 0.04), metal)
    for r in range(17):
        z = 0.02 + r * row_h + 0.125
        joints = [-6.95, -2.28, 2.28, 6.95] if r % 2 == 0 else [-6.95, -4.57, 0.0, 4.57, 6.95]
        if r == slit_row:
            joints = sorted(joints + [s + d for s in slits for d in (-0.3, 0.3)])
        for i, (x0, x1) in enumerate(zip(joints[:-1], joints[1:])):
            if r == slit_row and any(abs((x0 + x1) / 2 - s) < 0.01 for s in slits):
                continue
            bb.box(((x0 + x1) / 2, -0.465 + rng.uniform(-0.008, 0.008), z), (x1 - x0 - 0.02, 0.06, 0.25), wood)
    count = 46
    w = 13.9 / count
    for i in range(count):
        mid = -6.95 + (i + 0.5) * w
        spans = [(0.02, 4.45 - rng.uniform(0.0, 0.12))]
        if any(abs(mid - s) < 0.3 + w / 2 for s in slits):
            spans = [(0.02, slit_z0), (slit_z1, spans[0][1])]
        for z0, z1 in spans:
            bb.box((mid, -0.155, (z0 + z1) / 2), (w - 0.03 - rng.uniform(0.0, 0.03), 0.05, z1 - z0), wood)
    # 迎风面补丁铁皮（下段连片、上段零星）与螺栓。
    sheets = [(-6.2, 0.66, 1.3, 1.15, 0.02), (-4.75, 0.7, 1.4, 1.2, -0.03), (-3.2, 0.62, 1.2, 1.05, 0.01), (-1.75, 0.68, 1.5, 1.15, 0.04),
              (0.1, 0.64, 1.4, 1.1, -0.02), (1.65, 0.7, 1.3, 1.2, 0.02), (3.1, 0.66, 1.4, 1.1, -0.04), (4.7, 0.7, 1.5, 1.2, 0.03),
              (6.2, 0.63, 1.2, 1.05, -0.02), (-3.4, 2.6, 1.3, 1.1, 0.05), (1.0, 3.1, 1.2, 1.0, -0.03), (5.2, 2.45, 1.4, 1.2, 0.02),
              (-6.0, 3.6, 1.0, 0.9, -0.04)]
    for sx, sz, w, h, tilt in sheets:
        m = Matrix.Translation((sx, -0.52 - (0.012 if sz > 2 else 0.0), sz)) @ Matrix.Rotation(tilt, 4, "Y")
        bb.oriented_box(m, (w, 0.025, h), metal)
        for dx in (-w / 2 + 0.08, w / 2 - 0.08):
            bb.oriented_box(m @ Matrix.Translation((dx, -0.02, h / 2 - 0.08)), (0.05, 0.03, 0.05), metal)
    # 顶部铁皮压顶（人字）、迎风面一块绑扎的苫布。
    for y, tilt in ((-0.435, 0.51), (-0.185, -0.51)):
        bb.oriented_box(Matrix.Translation((0, y, 4.65)) @ Matrix.Rotation(tilt, 4, "X"), (13.95, 0.31, 0.025), metal)
    beam(b, (2.2, -0.56, 4.5), (2.2, -0.62, 3.2), 1.9, 0.03, canvas)
    # 观察缝：铁框 + 外翻挡板；背风面踏板。
    for s in slits:
        for dz in (slit_z0 - 0.03, slit_z1 + 0.03):
            bb.box((s, -0.53, dz), (0.7, 0.04, 0.06), metal)
        for dx in (-0.33, 0.33):
            bb.box((s + dx, -0.53, (slit_z0 + slit_z1) / 2), (0.06, 0.04, 0.34), metal)
        hinge = Vector((s, -0.55, slit_z1 + 0.06))
        bb.oriented_box(Matrix.Translation(hinge + Vector((0, -0.16 * math.sin(0.6), -0.16 * math.cos(0.6)))) @ Matrix.Rotation(-0.6, 4, "X"),
                        (0.66, 0.025, 0.32), metal)
        bb.box((s, 0.1, 0.5), (0.9, 0.4, 0.05), wood)
        for dx in (-0.38, 0.38):
            bb.box((s + dx, 0.22, 0.24), (0.07, 0.07, 0.48), wood)
    # 背风斜撑与垫木、一盏背风吊灯。
    for x in posts:
        beam(b, (x, -0.2, 3.3), (x, 1.0, 0.1), 0.16, 0.16, wood)
        bb.box((x, 1.0, 0.075), (0.3, 0.3, 0.15), wood)
    beam(b, (0.0, -0.18, 3.6), (0.0, 0.3, 3.6), 0.06, 0.06, metal)
    hanging_lamp(b, 0.0, 0.26, 3.6, 0.12, metal)
    # 迎风压脚沙袋：内排三层、外排一层，错缝。
    for layer, (y, z) in enumerate(((-0.72, 0.0), (-0.72, 0.155), (-0.72, 0.31), (-1.0, 0.0))):
        off = 0.3 if layer % 2 else 0.0
        for k in range(23):
            x = -6.6 + off + k * 0.6
            if x < 6.7:
                sandbag(b, x, y, z, 0.0, canvas, rng)
    # 背风雪坡：靠墙高、向外凹弧拖尾，沿墙起伏；观察缝下被铲开，两端收薄。
    profile = ((-0.12, 0.0), (-0.12, 1.45), (0.05, 1.42), (0.28, 1.18), (0.52, 0.8), (0.76, 0.42), (0.98, 0.14), (1.16, 0.0))
    bm, index = bb.bm, bb.slot(drift)
    rings = []
    for i in range(41):
        x = -6.95 + 13.9 * i / 40
        s = 0.82 + 0.12 * math.sin(x * 1.3) + 0.06 * math.sin(x * 3.1 + 1.0)
        for sx in slits:
            s *= 0.35 + 0.65 * _smooth(abs(x - sx) / 1.0)
        s *= 0.12 + 0.88 * _smooth((6.95 - abs(x)) / 1.2)
        reach = 0.7 + 0.3 * s
        rings.append([bm.verts.new((x, -0.12 + (py + 0.12) * reach, pz * s)) for py, pz in profile])
    n = len(profile)
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k])).material_index = index
    bm.faces.new(list(reversed(rings[0]))).material_index = index
    bm.faces.new(rings[-1]).material_index = index
    obj = kit.finalize(b, uv_meters=1.5, rust_height=1.2)
    check_bounds(obj, 14.0, 2.4)
    return obj
