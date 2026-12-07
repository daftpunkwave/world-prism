"""霜港城建第二批：集市、纪念堂、广场。

核心职责：按剪影记忆点拼装集市（铁皮后棚 + 四间帆布摊位 + 招牌桅杆与红灯笼串 + 货箱木桶）、
          纪念堂（石砌小厅 + 四柱门廊与山花徽环 + 屋脊钟亭与铜钟 + 两翼名牌墙与供灯 + 石灯）、
          广场（卵石铺装 + 石缘与十字石带 + 罗盘铜饰 + 三级讲台与火盆 + 广播喇叭杆 + 灯柱、石凳与系柱）。
交互契约：复用 buildings_civic2 的共享助手；每个函数返回已收尾的单个对象 bld.<id>.t1.lod0，材质槽 3 个；
          灯罩、灯笼与供灯玻璃以遮罩 B 通道标记，夜间由引擎点亮。Blender 内 −Y 为正面。
约束与禁忌：名牌、招牌只用图形块面，不出现可读文字；铺装只用已有 env.grayharbor.paving 表面族；几何不低于 z=0。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import kit_architecture as kit
from buildings_civic2 import (barrel, beam, cable, catenary, check_bounds, crate, facing, hanging_lamp, lantern, lathe,
                              new_building, register, torus)
from kit_architecture import Opening


# ---------------------------------------------------------------------------
# 集市
# ---------------------------------------------------------------------------

def market():
    """集市：内环供给与贸易（14.5×6.5）。木地台上一排四间摊位：后半为锈铁皮披棚与货架墙，前半为下垂的帆布檐与幔片；
    中央桅杆挂图形招牌（天平）与红灯笼串；柜台上的货与檐下的钠灯吊灯让每间摊位各有读数。"""
    wood, canvas, metal = register("market", ("wood", "trim.wood.planks", (0.5, 0.44, 0.37), 1.5),
                                   ("canvas", "trim.fabric.canvas", (0.6, 0.31, 0.25), 1.2),
                                   ("metal", "trim.metal.rust", (0.55, 0.43, 0.34), 1.0, 1.0))
    b = new_building("market", (wood, canvas, metal))
    bb = b.builder
    rng = random.Random(7)
    deck = 0.16
    bb.box((0, 0, deck / 2), (14.2, 6.2, deck), wood)
    for x in (-7.0, -3.5, 0.0, 3.5, 7.0):
        bb.box((x, 2.95, deck + 1.8), (0.2, 0.2, 3.6), wood)
    for row in range(13):
        z = deck + 0.14 + row * 0.25
        joint = -3.5 + (row % 3) * 3.5 + rng.uniform(-0.4, 0.4)
        for x0, x1 in ((-7.05, joint), (joint, 7.05)):
            bb.box(((x0 + x1) / 2, 3.03, z), (x1 - x0 - 0.02, 0.05, 0.22), wood)
    for x in (-7.0, -3.5, 3.5, 7.0):
        bb.box((x, 0.3, deck + 1.55), (0.18, 0.18, 3.1), wood)
    bb.box((0, 0.3, deck + 3.1), (14.2, 0.18, 0.22), wood)
    bb.box((0, 2.95, deck + 3.6), (14.2, 0.18, 0.22), wood)
    for x in (-7.0, -5.25, -3.5, -1.75, 1.75, 3.5, 5.25, 7.0):
        beam(b, (x, 0.2, deck + 3.27), (x, 3.1, deck + 3.78), 0.1, 0.14, wood)
    beam(b, (0, 0.05, deck + 3.35), (0, 3.15, deck + 3.92), 14.3, 0.05, metal)
    for i in range(15):
        x = -7.0 + i * 1.0 + rng.uniform(-0.05, 0.05)
        beam(b, (x, 0.05, deck + 3.39), (x, 3.15, deck + 3.96), 0.05, 0.03, metal)
    # 后墙货架：两层搁板，放罐、匣与布卷。
    for z in (1.25, 2.05):
        bb.box((0, 2.72, deck + z), (13.8, 0.42, 0.05), wood)
        for x in (-6.9, -3.5, 0.0, 3.5, 6.9):
            beam(b, (x, 2.95, deck + z - 0.3), (x, 2.6, deck + z - 0.02), 0.05, 0.05, wood)
        for k in range(14):
            x = -6.6 + k * 0.98 + rng.uniform(-0.15, 0.15)
            if k % 3 == 0:
                crate(b, x, 2.72, deck + z + 0.025, (0.42, 0.32, 0.26), rng.uniform(-0.2, 0.2), wood)
            elif k % 3 == 1:
                lathe(b, (x, 2.72, deck + z + 0.025), ((0.1, 0.0), (0.14, 0.12), (0.12, 0.26), (0.06, 0.3), (0.06, 0.34)), metal, 10)
            else:
                bb.tube_between((x - 0.2, 2.72, deck + z + 0.14), (x + 0.2, 2.72, deck + z + 0.14), 0.11, canvas, 10)
    # 四间摊位：柜台、两段下垂帆布檐、锯齿幔片、前杆与吊灯；檐高逐间错落。
    for i, xc in enumerate((-5.25, -1.75, 1.75, 5.25)):
        dh = 0.18 if i % 2 else 0.0
        bb.box((xc, -0.9, deck + 0.45), (2.9, 0.62, 0.9), wood)
        bb.box((xc, -0.95, deck + 0.93), (3.1, 0.8, 0.06), wood)
        for x in (xc - 1.4, xc + 1.4):
            bb.box((x, -1.24, deck + 0.45), (0.1, 0.08, 0.9), wood)
        # 第三间的帆布檐卷起一半（收摊/晾晒），打破四间一律的节奏。
        yf = -2.0 if i == 2 else -2.85
        az, fz = deck + 3.05 + dh, deck + (2.62 if i == 2 else 2.35) + dh
        a, m, f = (xc, 0.3, az), (xc, (0.3 + yf) / 2, (az + fz) / 2 - 0.08), (xc, yf, fz)
        beam(b, a, m, 3.36, 0.035, canvas)
        beam(b, m, f, 3.36, 0.035, canvas)
        if i == 2:
            bb.tube_between((xc - 1.66, yf - 0.08, fz + 0.06), (xc + 1.66, yf - 0.08, fz + 0.06), 0.12, canvas, 10)
            for x in (xc - 0.9, xc + 0.9):
                bb.cylinder((x, yf - 0.08, fz - 0.08), 0.135, 0.05, wood, 10)
        else:
            for k in range(6):
                h = 0.3 if k % 2 == 0 else 0.22
                bb.box((xc - 1.4 + k * 0.56, yf - 0.03, fz - h / 2), (0.5, 0.02, h), canvas)
        for x in (xc - 1.6, xc + 1.6):
            bb.tube_between((x, yf, deck), (x, yf, fz + 0.06), 0.05, wood, 8)
            bb.tube_between((x, yf, fz - 0.2), (x, yf + 0.45, deck), 0.012, canvas, 4, caps=False)
        bb.box((xc, yf, fz - 0.02), (3.3, 0.07, 0.07), wood)
        lamp_y = yf + 0.7
        lamp_z = fz + (m[2] - fz) * 0.7 / (m[1] - yf)
        hanging_lamp(b, xc + 0.6, lamp_y, lamp_z, 0.45, metal)
        # 招牌：小木牌挂在檐口下，图形压铁片（鱼、圆钱、交叉布匹、钥匙轮廓），不写字。
        sx, sy = xc - 0.9, yf - 0.07
        bb.tube_between((sx - 0.25, sy, fz - 0.05), (sx - 0.25, sy, fz - 0.4), 0.008, metal, 4, caps=False)
        bb.tube_between((sx + 0.25, sy, fz - 0.05), (sx + 0.25, sy, fz - 0.4), 0.008, metal, 4, caps=False)
        bb.box((sx, sy, fz - 0.6), (0.72, 0.04, 0.42), wood)
        plate = (sx, sy - 0.03, fz - 0.6)
        if i == 0:
            bb.oriented_box(Matrix.Translation(plate) @ Matrix.Rotation(math.pi / 4, 4, "Y"), (0.22, 0.02, 0.22), metal)
            bb.oriented_box(Matrix.Translation((sx + 0.2, plate[1], plate[2])) @ Matrix.Rotation(math.pi / 4, 4, "Y"), (0.12, 0.02, 0.12), metal)
        elif i == 1:
            torus(b, facing(plate), 0.12, 0.03, metal, 16, 6)
        elif i == 2:
            for tilt in (math.pi / 4, -math.pi / 4):
                bb.oriented_box(Matrix.Translation(plate) @ Matrix.Rotation(tilt, 4, "Y"), (0.3, 0.02, 0.05), metal)
        else:
            torus(b, facing((sx - 0.12, plate[1], plate[2])), 0.08, 0.025, metal, 12, 6)
            bb.box((sx + 0.1, plate[1], plate[2]), (0.28, 0.02, 0.05), metal)
        # 柜台上的货。
        top = deck + 0.96
        if i == 0:
            for k in range(3):
                crate(b, xc - 1.0 + k * 0.9, -0.95, top, (0.6, 0.45, 0.22), rng.uniform(-0.1, 0.1), wood)
        elif i == 1:
            for k in range(4):
                lathe(b, (xc - 1.1 + k * 0.7, -0.9, top), ((0.14, 0.0), (0.2, 0.18), (0.16, 0.34), (0.08, 0.4), (0.09, 0.46)), metal, 12)
        elif i == 2:
            for k in range(3):
                bb.tube_between((xc - 1.2 + k * 0.8, -0.95, top + 0.12), (xc - 0.6 + k * 0.8, -0.95, top + 0.12), 0.12, canvas, 10)
        else:
            lathe(b, (xc + 0.8, -0.9, top), ((0.26, 0.0), (0.3, 0.3), (0.26, 0.36), (0.26, 0.42)), metal, 14)
            lathe(b, (xc + 0.8, -0.9, top + 0.42), ((0.2, 0.0), (0.2, 0.2), (0.1, 0.28), (0.0, 0.3)), metal, 12)
            bb.tube_between((xc + 0.95, -0.9, top + 0.5), (xc + 1.2, -0.9, top + 0.6), 0.03, metal, 6)
    # 熟食摊的炉子与穿出披棚的烟管。
    sx, sy = 5.9, 1.2
    lathe(b, (sx, sy, deck), ((0.36, 0.0), (0.4, 0.1), (0.4, 0.75), (0.3, 0.85), (0.3, 0.9)), metal, 14)
    bb.cylinder((sx, sy, deck + 0.9), 0.09, 3.5, metal, 10)
    lathe(b, (sx, sy, deck + 4.45), ((0.22, 0.0), (0.0, 0.14)), metal, 10)
    b.soot_points.append((sx, sy, deck + 4.5))
    # 中央桅杆：横担挂图形招牌（天平）与两盏大红灯笼，灯笼串拉向两端。
    bb.cylinder((0, 0.3, deck), 0.13, 5.0, wood, 12)
    bb.box((0, 0.3, deck + 4.8), (3.0, 0.14, 0.16), wood)
    for s in (-1, 1):
        beam(b, (0, 0.3, deck + 4.1), (s * 0.7, 0.3, deck + 4.72), 0.08, 0.08, wood)
    bb.box((0, 0.08, deck + 3.85), (2.4, 0.08, 0.75), wood)
    for s in (-1, 1):
        bb.box((s * 1.2, 0.04, deck + 3.85), (0.06, 0.06, 0.82), wood)
        bb.tube_between((s * 1.0, 0.08, deck + 4.22), (s * 1.0, 0.25, deck + 4.72), 0.01, metal, 4, caps=False)
    bb.box((0, 0.02, deck + 3.85), (0.05, 0.03, 0.5), metal)
    bb.box((0, 0.02, deck + 4.05), (0.9, 0.03, 0.05), metal)
    for s in (-1, 1):
        lathe(b, (s * 0.42, -0.16, deck + 3.6), ((0.0, 0.0), (0.17, 0.06), (0.17, 0.08), (0.0, 0.08)), metal, 12)
        bb.tube_between((s * 0.42, -0.16, deck + 3.68), (s * 0.42, 0.02, deck + 4.05), 0.008, metal, 4, caps=False)
        lantern(b, s * 1.4, 0.3, deck + 4.72, 0.22, 0.48, canvas, metal)
        bb.box((s * 7.0, 0.3, deck + 3.5), (0.12, 0.12, 0.6), wood)
        points = catenary((s * 1.5, 0.3, deck + 4.75), (s * 7.0, 0.3, deck + 3.75), 0.35, 10)
        cable(b, points, 0.01, metal)
        for p in points[2:-1:2]:
            lantern(b, p.x, p.y, p.z, 0.13, 0.3, canvas, metal)
    # 摊位间与两端的货箱、木桶。
    for x, y, s, yaw in ((-6.6, -2.4, 0.55, 0.1), (-6.6, -2.4, 0.45, -0.2), (-3.5, -2.3, 0.5, 0.3), (3.5, -2.2, 0.5, -0.15), (6.55, -1.7, 0.55, 0.05)):
        z = deck if s > 0.5 or x > -6 else deck + 0.55
        crate(b, x, y, z, (s, s * 0.85, s), yaw, wood)
    for x, y in ((-3.5, -1.6), (0.0, -2.5), (6.55, -2.55), (-6.6, -1.6)):
        barrel(b, x, y, deck, 0.26, 0.75, wood, metal)
    obj = kit.finalize(b, uv_meters=1.5)
    check_bounds(obj, 14.5, 6.5)
    return obj


# ---------------------------------------------------------------------------
# 纪念堂
# ---------------------------------------------------------------------------

def memorial():
    """纪念堂：内环公共纪念（14.5×6.5）。石砌小厅 + 四柱门廊与山花铜徽环、屋脊钟亭挂铜钟；
    两翼名牌墙嵌成排无字铜牌、供台上一排供灯；门前一对石灯。肃穆、对称、低饱和。"""
    wall, roof, trim = register("memorial", ("wall", "trim.architecture.stone-block", (0.7, 0.68, 0.64), 2.5),
                                ("roof", "trim.architecture.roof-slate", (0.44, 0.47, 0.52), 2.0),
                                ("trim", "trim.metal.copper", (0.5, 0.66, 0.58), 1.5, 1.0, {"patina": 0.6}))
    b = new_building("memorial", (wall, roof, trim))
    bb = b.builder
    width, depth, oy, plinth = 8.0, 3.7, 1.05, 0.6

    def slit(offset, h=2.0):
        return Opening(offset, 0.45, 1.0, h)

    top = kit.shell(b, width, depth, 1, 4.4, {"south": [slit(1.6), Opening(4.0, 1.6, 0.0, 2.8, "door"), slit(6.4)],
                                               "east": [slit(1.85, 2.2)], "west": [slit(1.85, 2.2)],
                                               "north": [slit(2.0), slit(4.0), slit(6.0)]}, thickness=0.5, plinth=plinth, origin=(0, oy))
    bb.box((0, oy, top - 0.1), (width + 0.36, depth + 0.36, 0.22), wall)
    for x in (-1.3, 1.3):
        bb.box((x, oy - depth / 2 - 0.07, (plinth + top) / 2), (0.36, 0.14, top - plinth), wall)
    ridge = kit.gable_roof(b, width, depth, top + 0.01, 30, overhang=0.3, thickness=0.16, origin=(0, oy))
    # 门廊：台基、四级台阶、带收分的圆柱、额枋与山花；山花上一枚铜徽环。
    bb.box((0, -1.55, plinth / 2), (7.0, 1.6, plinth), wall)
    for k, h in enumerate((0.45, 0.3, 0.15)):
        bb.box((0, -2.49 - k * 0.28, h / 2), (6.6 + k * 0.3, 0.28, h), wall)
    for x in (-2.55, -0.85, 0.85, 2.55):
        bb.box((x, -1.85, plinth + 0.09), (0.62, 0.62, 0.18), wall)
        lathe(b, (x, -1.85, plinth + 0.18), ((0.25, 0.0), (0.26, 1.2), (0.22, 3.3)), wall, 16)
        bb.cylinder((x, -1.85, plinth + 3.4), 0.25, 0.06, wall, 16)
        bb.box((x, -1.85, plinth + 3.58), (0.64, 0.64, 0.2), wall)
        bb.box((x, -1.85, plinth + 3.72), (0.72, 0.72, 0.08), wall)
    bb.box((0, -1.5, plinth + 4.03), (6.7, 1.5, 0.55), wall)
    bb.box((0, -2.28, plinth + 4.36), (6.9, 0.16, 0.12), wall)
    kit.gable_roof(b, 6.7, 1.6, plinth + 4.36, 18, overhang=0.25, thickness=0.14, ridge_along_x=False, origin=(0, -1.55))
    torus(b, facing((0, -2.38, plinth + 4.85)), 0.3, 0.045, trim, 20, 6)
    lathe(b, facing((0, -2.36, plinth + 4.85)), ((0.12, 0.0), (0.12, 0.03), (0.0, 0.05)), trim, 12)
    # 屋脊钟亭：两墩一楣、小坡顶，挂铜钟（带钟钮与横担）。
    bb.box((0, oy, ridge + 0.05), (1.6, 0.8, 0.5), wall)
    for x in (-0.58, 0.58):
        bb.box((x, oy, ridge + 0.68), (0.36, 0.56, 0.86), wall)
    bb.box((0, oy, ridge + 1.2), (1.7, 0.66, 0.2), wall)
    kit.gable_roof(b, 1.5, 0.56, ridge + 1.3, 35, overhang=0.12, thickness=0.08, origin=(0, oy))
    bb.box((0, oy, ridge + 1.06), (0.5, 0.1, 0.08), trim)
    bb.cylinder((0, oy, ridge + 0.96), 0.03, 0.1, trim, 6)
    lathe(b, (0, oy, ridge + 0.36), ((0.3, 0.0), (0.31, 0.04), (0.25, 0.1), (0.2, 0.3), (0.17, 0.48), (0.1, 0.56), (0.0, 0.6)), trim, 16)
    # 两翼名牌墙：石座、压顶、收边框、4×5 无字铜牌、供台与供灯、端墩与石球。
    rng = random.Random(3)
    for s in (-1, 1):
        x0, x1 = s * 4.2, s * 7.0
        cx, length = (x0 + x1) / 2, abs(x1 - x0)
        bb.box((cx, 0.6, 0.125), (length + 0.1, 0.72, 0.25), wall)
        bb.box((cx, 0.6, 1.425), (length, 0.5, 2.35), wall)
        bb.box((cx, 0.6, 2.67), (length + 0.12, 0.66, 0.14), wall)
        bb.box((cx, 0.6, 2.79), (length - 0.1, 0.42, 0.1), wall)
        for z in (0.55, 2.4):
            bb.box((cx - s * 0.1, 0.33, z), (2.25, 0.06, 0.08), wall)
        for x in (cx - s * 0.1 - 1.09, cx - s * 0.1 + 1.09):
            bb.box((x, 0.33, 1.475), (0.08, 0.06, 1.93), wall)
        for r in range(4):
            for c in range(5):
                bb.box((cx - s * 0.1 - 0.84 + c * 0.42, 0.335, 0.8 + r * 0.43), (0.34, 0.03, 0.24), trim)
        bb.box((cx - s * 0.1, 0.2, 0.62), (2.3, 0.3, 0.06), wall)
        for k in range(3):
            lx = cx - s * 0.1 - 0.75 + k * 0.75
            bb.box((lx, 0.15, 0.67), (0.16, 0.16, 0.04), trim)
            b.mark_glass(bb.box((lx, 0.15, 0.79), (0.12, 0.12, 0.18), trim))
            lathe(b, (lx, 0.15, 0.88), ((0.12, 0.0), (0.0, 0.08)), trim, 4, math.pi / 4)
            if rng.random() < 0.7:
                bb.cylinder((lx + 0.2, 0.15, 0.65), 0.03, 0.08 + rng.uniform(0, 0.06), trim, 6)
        ex = s * 6.98
        bb.box((ex, 0.6, 1.5), (0.36, 0.72, 3.0), wall)
        bb.box((ex, 0.6, 3.05), (0.44, 0.8, 0.1), wall)
        lathe(b, (ex, 0.6, 3.1), ((0.1, 0.0), (0.16, 0.08), (0.17, 0.2), (0.1, 0.32), (0.0, 0.34)), wall, 12)
    # 门前石灯一对。
    for s in (-1, 1):
        x, y = s * 5.9, -2.55
        bb.box((x, y, 0.125), (0.62, 0.62, 0.25), wall)
        bb.box((x, y, 0.8), (0.3, 0.3, 1.1), wall)
        bb.box((x, y, 1.39), (0.5, 0.5, 0.08), trim)
        for dx in (-0.19, 0.19):
            for dy in (-0.19, 0.19):
                bb.box((x + dx, y + dy, 1.66), (0.05, 0.05, 0.46), trim)
        b.mark_glass(bb.box((x, y, 1.66), (0.32, 0.32, 0.42), trim))
        lathe(b, (x, y, 1.89), ((0.36, 0.0), (0.36, 0.04), (0.0, 0.3)), trim, 4, math.pi / 4)
        bb.cylinder((x, y, 2.18), 0.04, 0.16, trim, 6)
    b.soot_points.extend([(-5.9, -2.55, 2.0), (5.9, -2.55, 2.0)])
    obj = kit.finalize(b, uv_meters=2.5, bevel_width=0.02)
    check_bounds(obj, 14.5, 6.5)
    return obj


# ---------------------------------------------------------------------------
# 广场
# ---------------------------------------------------------------------------

def _lamp_post(b, x: float, y: float, base: float, stone: str, metal: str) -> None:
    """广场灯柱：石座 + 铜柱 + 方灯笼（玻璃）+ 四坡铜帽与顶钮，约 4.6 米。"""
    bb = b.builder
    bb.box((x, y, base + 0.25), (0.5, 0.5, 0.5), stone)
    bb.box((x, y, base + 0.53), (0.56, 0.56, 0.06), stone)
    lathe(b, (x, y, base + 0.56), ((0.11, 0.0), (0.11, 0.14), (0.075, 0.24), (0.065, 3.1), (0.09, 3.2), (0.09, 3.28)), metal, 12)
    z = base + 3.84
    bb.box((x, y, z + 0.03), (0.38, 0.38, 0.06), metal)
    for dx in (-0.16, 0.16):
        for dy in (-0.16, 0.16):
            bb.box((x + dx, y + dy, z + 0.28), (0.04, 0.04, 0.44), metal)
    b.mark_glass(bb.box((x, y, z + 0.28), (0.3, 0.3, 0.42), metal))
    lathe(b, (x, y, z + 0.5), ((0.32, 0.0), (0.32, 0.04), (0.0, 0.26)), metal, 4, math.pi / 4)
    bb.cylinder((x, y, z + 0.74), 0.035, 0.18, metal, 6)


def plaza():
    """广场：核心/内环集会与广播（14.5×14.5）。卵石铺装 + 石缘与十字石带、八角石环与罗盘铜饰；
    后部三级讲台（讲桌、两只火盆）与广播喇叭杆；六根灯柱、四条石凳、前沿系柱与雨箅。"""
    paving, stone, metal = register("plaza", ("paving", "env.grayharbor.paving", (0.68, 0.68, 0.66), 2.0),
                                    ("stone", "trim.architecture.stone-block", (0.64, 0.62, 0.58), 2.0),
                                    ("metal", "trim.metal.copper", (0.46, 0.6, 0.53), 1.0, 1.0, {"patina": 0.55}))
    b = new_building("plaza", (stone, paving, metal))
    bb = b.builder
    g = 0.12
    bb.box((0, 0, g / 2), (13.6, 13.6, g), paving)
    for s in (-1, 1):
        bb.box((0, s * 6.96, 0.09), (13.6, 0.32, 0.18), stone)
        bb.box((s * 6.96, 0, 0.09), (0.32, 13.6, 0.18), stone)
        for t in (-1, 1):
            bb.box((s * 6.96, t * 6.96, 0.12), (0.46, 0.46, 0.24), stone)
    for s in (-1, 1):
        bb.box((0, s * 4.95, g + 0.012), (0.42, 3.7, 0.025), stone)
        bb.box((s * 4.95, 0, g + 0.012), (3.7, 0.42, 0.025), stone)
    radius = 3.0
    seg = 2 * radius * math.tan(math.pi / 8)
    for k in range(8):
        a = k * math.pi / 4
        bb.oriented_box(Matrix.Translation((math.cos(a) * radius, math.sin(a) * radius, g + 0.015)) @ Matrix.Rotation(a, 4, "Z"),
                        (0.42, seg + 0.17, 0.03), stone)
        bb.oriented_box(Matrix.Translation((math.cos(a + math.pi / 8) * 1.75, math.sin(a + math.pi / 8) * 1.75, g + 0.008))
                        @ Matrix.Rotation(a + math.pi / 8, 4, "Z"), (1.5 if k % 2 == 0 else 1.1, 0.07, 0.016), metal)
    lathe(b, (0, 0, g), ((0.95, 0.0), (0.95, 0.025), (0.0, 0.035)), metal, 16, math.pi / 16)
    torus(b, (0, 0, g + 0.02), 1.0, 0.03, metal, 24, 4)
    # 公共火塘：集会时取暖的八角石圈与铜炉箅（寒港广场的中心）。
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        bb.oriented_box(Matrix.Translation((math.cos(a) * 0.72, math.sin(a) * 0.72, g + 0.23)) @ Matrix.Rotation(a, 4, "Z"), (0.26, 0.66, 0.42), stone)
    lathe(b, (0, 0, g + 0.12), ((0.5, 0.0), (0.6, 0.22), (0.62, 0.3), (0.52, 0.3), (0.0, 0.12)), metal, 16)
    for k in range(4):
        a = k * math.pi / 4
        bb.oriented_box(Matrix.Translation((0, 0, g + 0.46)) @ Matrix.Rotation(a, 4, "Z"), (1.3, 0.05, 0.04), metal)
    b.soot_points.append((0, 0, g + 0.7))
    # 布告柱：石柱身 + 铜帽，贴告示的地方（告示由贴花提供，不写字）。
    lathe(b, (4.3, -4.2, g), ((0.45, 0.0), (0.45, 0.15), (0.38, 0.2), (0.38, 2.3), (0.46, 2.38), (0.46, 2.46)), stone, 16)
    lathe(b, (4.3, -4.2, g + 2.46), ((0.5, 0.0), (0.5, 0.05), (0.3, 0.3), (0.0, 0.42)), metal, 16)
    bb.cylinder((4.3, -4.2, g + 2.88), 0.04, 0.22, metal, 6)
    # 三级讲台：讲桌、两只铜火盆；讲台后是广播喇叭杆。
    for k, (w, d, y) in enumerate(((6.4, 3.0, 5.2), (5.0, 2.4, 5.5), (3.6, 1.8, 5.8))):
        bb.box((0, y, g + 0.15 + k * 0.3), (w, d, 0.3), stone)
        bb.box((0, y - d / 2 + 0.05, g + 0.28 + k * 0.3), (w + 0.04, 0.12, 0.06), stone)
    deck = g + 0.9
    bb.box((0, 5.35, deck + 0.42), (0.6, 0.42, 0.84), stone)
    bb.oriented_box(Matrix.Translation((0, 5.32, deck + 0.93)) @ Matrix.Rotation(math.radians(-18), 4, "X"), (0.8, 0.55, 0.05), metal)
    for s in (-1, 1):
        x, y = s * 2.15, 4.75
        bb.box((x, y, g + 0.6 + 0.3), (0.5, 0.5, 0.6), stone)
        lathe(b, (x, y, g + 1.2), ((0.08, 0.0), (0.2, 0.05), (0.42, 0.22), (0.44, 0.3), (0.36, 0.3), (0.0, 0.18)), metal, 14)
        b.soot_points.append((x, y, g + 1.6))
    mx, my = 0.0, 6.35
    lathe(b, (mx, my, deck), ((0.3, 0.0), (0.3, 0.06), (0.15, 0.1), (0.14, 0.4), (0.1, 6.6), (0.08, 6.75)), metal, 12)
    bb.box((mx, my - 0.16, deck + 1.4), (0.32, 0.18, 0.46), metal)
    bb.tube_between((mx + 0.12, my - 0.08, deck + 0.1), (mx + 0.12, my - 0.08, deck + 6.3), 0.025, metal, 6)
    arm_z = deck + 6.2
    bb.tube_between((mx - 0.9, my, arm_z), (mx + 0.9, my, arm_z), 0.05, metal, 8)
    for yaw, ax, az in ((-0.55, -0.85, arm_z), (0.0, 0.0, arm_z + 0.45), (0.55, 0.85, arm_z)):
        throat = Vector((mx + ax, my - 0.05, az))
        direction = Matrix.Rotation(yaw, 4, "Z") @ Vector((0.0, -1.0, -0.22))
        bb.cylinder((throat.x, throat.y + 0.12, throat.z - 0.13), 0.13, 0.26, metal, 12)
        bb.cone_between(throat, throat + direction.normalized() * 0.9, 0.08, 0.38, metal, 14)
        torus(b, Matrix.Translation(throat + direction.normalized() * 0.9) @ direction.to_track_quat("Z", "Y").to_matrix().to_4x4(),
              0.38, 0.025, metal, 14, 4)
    b.mark_glass(lathe(b, (mx, my, deck + 6.75), ((0.07, 0.0), (0.09, 0.08), (0.0, 0.18)), metal, 8))
    # 灯柱、石凳、系柱、雨箅。
    for x, y in ((-6.2, -6.2), (6.2, -6.2), (-6.2, 0.4), (6.2, 0.4), (-4.0, 6.2), (4.0, 6.2)):
        _lamp_post(b, x, y, g, stone, metal)
    for s in (-1, 1):
        for y in (-3.6, 2.6):
            x = s * 5.4
            for dy in (-0.75, 0.75):
                bb.box((x, y + dy, g + 0.2), (0.42, 0.34, 0.4), stone)
            bb.box((x, y, g + 0.46), (0.55, 2.1, 0.12), stone)
    for x in (-4.6, -2.3, 2.3, 4.6):
        lathe(b, (x, -6.4, g), ((0.17, 0.0), (0.15, 0.55), (0.1, 0.66), (0.0, 0.7)), stone, 10)
        bb.cylinder((x, -6.4, g + 0.42), 0.16, 0.06, metal, 10)
    for x in (-2.2, 2.2):
        bb.box((x, -4.9, g + 0.004), (0.7, 0.42, 0.01), metal)
        for k in range(5):
            bb.box((x - 0.24 + k * 0.12, -4.9, g + 0.012), (0.05, 0.36, 0.012), metal)
    obj = kit.finalize(b, uv_meters=2.0)
    check_bounds(obj, 14.5, 14.5)
    return obj
