"""档案室（内环城建）与战前档案库（城外节点）HD 模型入口；档案室主体（阅览厅 + 书库塔）在本文件。

核心职责：档案室围绕一座拆出来的战前库芯而建——中央厚重石砌书库塔（护脚斜台、转角扶壁、壁柱分跨、只开高窄采光缝，
          防纸张见光；背面铜铁库门与侧上平台），塔顶铜绿攒尖顶与八角通风塔亭（百叶、穹顶、尖饰）和四只蘑菇通风帽；
          正面阅览厅：大拱窗北向采光、屋脊上玻璃采光天窗（通长高侧窗）、中门铜雨篷与石阶、山墙圆窗、檐沟落水；
          两翼与附属（收发间与装卸台、锅炉/除湿间与管线、装订间、晒图棚）见 buildings_hd_archive_parts。
交互契约：archive() → bld.archive.t1.lod0；archive_vault() → bld.archive-vault.t1.lod0（实现于 buildings_hd_archive_vault）；
          均返回 kit_hd.finish_hd 的 (对象, 挂点)。档案室槽 wall=石块、roof=铜绿铜（屋面、管线、五金）、trim=木（门窗框、
          棚架、货箱、晒图架）；挂点 socket.smoke.0（锅炉烟囱）、socket.smoke.1（装订间炉管）、socket.steam.0（除湿排汽口）、
          socket.door（正门石阶前）。Blender 内 −Y 为正面。
约束与禁忌：档案室占地 ≤ 22.5×22.5、z ≥ 0；不写文字；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_civic2 as c2
import buildings_hd_archive_parts as parts
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_stonework import Rect, box, cols, lantern_box, member, oculus, pyramid_roof, rect_wall, soften_small
from frontier_kit import UP

# 书库塔
TX, TY0, TY1 = 4.5, 1.0, 10.0
TCY = (TY0 + TY1) / 2
T_PL, T_MID, T_TOP = 1.2, 6.6, 12.0
# 阅览厅
RX, RY0, RY1 = 6.5, -7.5, 1.0
RCY = (RY0 + RY1) / 2
R_PL, R_TOP, R_PITCH, R_OVER = 0.6, 6.4, 30.0, 0.4


# ---------------------------------------------------------------------------
# 书库塔
# ---------------------------------------------------------------------------

def stack_tower(p, stone, copper, wood):
    """书库塔：护脚斜台、两层墙身（只开采光缝）、转角扶壁与分跨壁柱、腰线与檐口、攒尖铜顶、八角通风塔亭、通风帽。"""
    dk.frustum(p, (0, TCY), (2 * TX + 0.9, TY1 - TY0 + 0.9), (2 * TX + 0.2, TY1 - TY0 + 0.2), 0.0, T_PL, stone)
    c = [(-TX, TY0), (TX, TY0), (TX, TY1), (-TX, TY1)]
    for side in range(4):
        a, b = c[side], c[(side + 1) % 4]
        length = (Vector(b) - Vector(a)).length
        slots = [length * k / 4 for k in (1, 2, 3)]
        lower = [] if side == 0 else [Rect(o, 0.34, 1.3, 3.0, "slit") for o in slots]
        if side == 2:
            lower[1] = Rect(slots[1], 1.7, 0.0, 2.75, "open")
        if side == 3:
            lower = [Rect(slots[0], 0.34, 4.6, 0.6, "slit")]
        rect_wall(p, a, b, T_PL, T_MID - T_PL, 0.8, lower, stone, wood, stone)
        upper = [Rect(o, 0.34, 0.9, 3.6, "slit") for o in slots]
        if side == 1:
            upper[1] = Rect(slots[1], 1.3, 1.5, 2.3, "door")
        rect_wall(p, a, b, T_MID, T_TOP - T_MID, 0.8, upper, stone, wood, stone)
        m = hd.wall_frame(a, b, 0.0)
        for o in (length * 3 / 8, length * 5 / 8):
            hd.oblock(p, m, (o, 0.06, (T_PL + T_TOP) / 2), (0.5, 0.12, T_TOP - T_PL), stone)
        for o in (0.43, length - 0.43):
            hd.oblock(p, m, (o, 0.12, (T_PL + T_TOP) / 2 - 0.3), (1.34, 0.24, T_TOP - T_PL - 0.6), stone)
    outline = hd.outline_rect(2 * TX, TY1 - TY0, (0, TCY))
    hd.band(p, outline, hd.string_profile(0.32, 0.16), stone, z=T_MID - 0.12)
    hd.band(p, outline, hd.cornice_profile(0.66, 0.5), stone, z=T_TOP)
    hd.band(p, outline, [(-0.3, 0.0), (0.12, 0.0), (0.12, 0.5), (-0.3, 0.5)], stone, z=T_TOP + 0.6)
    apex = pyramid_roof(p, 0, TCY, TX - 0.1, T_TOP + 0.95, 22, copper, spacing=0.55)
    # 八角通风塔亭：鼓座、八面百叶、檐、八角穹顶与尖饰。
    z0, r = apex - 0.95, 1.4
    ft.lathe(p, [(0.0, z0), (r + 0.15, z0), (r + 0.15, z0 + 0.4), (r, z0 + 0.46), (r, z0 + 2.2), (r + 0.22, z0 + 2.28),
                 (r + 0.22, z0 + 2.42), (0.0, z0 + 2.42)], copper, 8, center=(0, TCY, 0), soft=False)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        q = Vector((math.cos(a) * r * 0.93, TCY + math.sin(a) * r * 0.93, 0))
        m = cols(q, (-math.sin(a), math.cos(a), 0), (math.cos(a), math.sin(a), 0), UP)
        fx.louver(p, m, 0.0, z0 + 1.33, 0.82, 1.4, wood, slat=0.17, depth=0.09)
    dome = z0 + 2.42
    ft.lathe(p, [(0.0, dome), (r + 0.1, dome), (r - 0.05, dome + 0.45), (r * 0.68, dome + 0.92), (r * 0.36, dome + 1.2), (0.0, dome + 1.28)],
             copper, 8, center=(0, TCY, 0), soft=False)
    ft.lathe(p, [(0.0, dome + 1.22), (0.12, dome + 1.22), (0.07, dome + 1.55), (0.16, dome + 1.68), (0.07, dome + 1.82),
                 (0.035, dome + 2.4), (0.0, dome + 2.45)], copper, 8, center=(0, TCY, 0), soft=True)
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        x, y = dx * 2.8 + dy * 1.25, TCY + dy * 2.8 - dx * 1.25
        z = apex - math.tan(math.radians(22)) * 2.8 - 0.1
        ft.lathe(p, [(0.0, z), (0.18, z), (0.18, z + 0.55), (0.4, z + 0.58), (0.4, z + 0.68), (0.0, z + 0.85)], copper, 10,
                 center=(x, y, 0), soft=True)
    return apex


def tower_access(p, stone, copper, wood):
    """书库塔右侧：上层吊货门外挑吊梁（斜撑、滑轮、吊绳与钩，吊入塔与收发间之间的小院）；锅炉间屋面起的护笼铁梯直上屋顶。"""
    y, z = TCY, T_MID + 4.2
    member(p, (TX - 0.5, y, z), (TX + 1.7, y, z), 0.2, 0.26, wood)
    member(p, (TX + 0.05, y, z - 1.1), (TX + 1.0, y, z - 0.1), 0.12, 0.12, wood)
    ft.lathe(p, [(0.0, -0.04), (0.2, -0.04), (0.2, 0.04), (0.0, 0.04)], copper, 12, matrix=dk.axis((TX + 1.5, y, z - 0.3), (0, 1, 0)),
             soft=False)
    for dy in (-0.06, 0.06):
        member(p, (TX + 1.5, y + dy, z - 0.13), (TX + 1.5, y + dy, z - 0.33), 0.04, 0.02, copper)
    for dx in (-0.2, 0.2):
        ft.tube(p, (TX + 1.5 + dx, y, z - 0.3), (TX + 1.5 + dx, y, 3.6 if dx > 0 else z - 1.4), 0.013, wood, 4, soft=False)
    ft.sweep(p, ft.curve([(TX + 1.7, y, 3.6), (TX + 1.7, y, 3.4), (TX + 1.55, y, 3.36), (TX + 1.52, y, 3.5)], 2), 0.03, copper, 5)
    # 护笼铁梯：自锅炉间屋面到塔顶女儿墙外，墙托固定，顶部弯成扶手。
    ly, x, z0, z1 = 9.05, TX + 0.62, 4.42, T_TOP + 1.35
    dk.ladder(p, (x, ly, z0), (x, ly, z1), (0, 1, 0), copper, 0.46, 0.3, 0.022)
    for zz in (z0 + 1.5, z0 + 4.0, z0 + 6.5, T_TOP - 0.3):
        for s in (-1, 1):
            member(p, (TX + 0.1, ly + s * 0.23, zz), (x, ly + s * 0.23, zz), 0.04, 0.04, copper)
    for s in (-1, 1):
        ft.sweep(p, ft.curve([(x, ly + s * 0.23, z1), (x - 0.1, ly + s * 0.23, z1 + 0.35), (x - 0.62, ly + s * 0.23, z1 + 0.2)], 3),
                 0.022, copper, 6)
    zz = z0 + 2.4
    while zz < T_TOP - 0.6:
        arc = [Vector((x + 0.05 + math.cos(t) * 0.36, ly + math.sin(t) * 0.36, zz)) for t in (math.radians(a) for a in range(-90, 91, 30))]
        ft.sweep(p, arc, 0.012, copper, 4, soft=False)
        zz += 0.9
    for t in (-1, 1):
        ft.tube(p, (x + 0.05, ly + t * 0.36, z0 + 2.4), (x + 0.05, ly + t * 0.36, T_TOP - 0.9), 0.012, copper, 4, soft=False)
    ft.tube(p, (x + 0.41, ly, z0 + 2.4), (x + 0.41, ly, T_TOP - 0.9), 0.012, copper, 4, soft=False)


def vault_door(p, stone, copper, wood):
    """背面库门：铜铁双扇厚门（铆钉箍带、大铰链、锁轮）、石台与沿墙侧下的台阶、铜管栏杆。"""
    y = TY1
    box(p, (0, y + 0.5, T_PL / 2), (2.8, 1.0, T_PL), stone, facet=False)
    for s in (-1, 1):
        box(p, (s * 0.44, y - 0.38, T_PL + 1.37), (0.82, 0.16, 2.72), copper, facet=False)
        for z in (0.45, 1.35, 2.25):
            box(p, (s * 0.44, y - 0.29, T_PL + z), (0.84, 0.04, 0.12), copper)
            box(p, (s * 0.8, y - 0.27, T_PL + z), (0.3, 0.06, 0.16), copper)
    dk.handwheel(p, (0.0, y - 0.24, T_PL + 1.35), (0, 1, 0), 0.26, copper)
    box(p, (0, y + 0.02, T_PL + 2.95), (2.4, 0.22, 0.4), stone, facet=False)
    hd.stairs(p, (3.2, y + 0.45, 0.0), math.pi / 2, 0.8, 6, 0.2, 0.3, stone, cheeks=False)
    prism_pts = [(0.0, 0.0), (1.8, 0.0), (1.8, T_PL + 0.1), (0.0, 0.3)]
    hd.prism(p, Matrix.Translation((3.2, y + 0.92, 0)) @ Matrix.Rotation(math.pi, 4, "Z"), prism_pts, -0.07, 0.07, stone, facet=False)
    for pts in (((-1.35, y + 0.95, T_PL), (1.35, y + 0.95, T_PL)), ((1.4, y + 0.92, T_PL + 0.1), (3.2, y + 0.92, 0.3))):
        a, b = Vector(pts[0]), Vector(pts[1])
        for t in (0.0, 0.5, 1.0):
            q = a.lerp(b, t)
            ft.tube(p, q, q + UP * 1.0, 0.03, copper, 6)
        ft.tube(p, a + UP * 1.0, b + UP * 1.0, 0.03, copper, 6)
        ft.tube(p, a + UP * 0.5, b + UP * 0.5, 0.02, copper, 5)
    fx.wall_lamp(p, hd.wall_frame((TX, TY1), (-TX, TY1)), TX + 1.35, T_PL + 2.4, copper, reach=0.4)


# ---------------------------------------------------------------------------
# 阅览厅
# ---------------------------------------------------------------------------

def reading_room(p, stone, copper, wood):
    """阅览厅：台基勒脚、正面四拱窗一拱门、左侧高侧窗（晒图棚之上）、右侧两拱窗、檐口、铜顶与屋脊采光天窗、山墙圆窗。"""
    width, depth = 2 * RX, RY1 - RY0
    box(p, (0, RCY, R_PL / 2), (width - 0.1, depth - 0.1, R_PL), stone, facet=False)
    outline = hd.outline_rect(width, depth, (0, RCY))
    hd.band(p, outline, hd.plinth_profile(R_PL, 0.16), stone)
    c = [(-RX, RY0), (RX, RY0), (RX, RY1), (-RX, RY1)]
    h = R_TOP - R_PL
    win = dict(sill=0.9, spring=2.6, voussoirs=9)
    front = hd.arched_wall(p, c[0], c[1], R_PL, h, 0.55,
                           [hd.Arch(o, 1.6, **win) for o in (1.55, 3.95, width - 3.95, width - 1.55)] +
                           [hd.Arch(RX, 2.1, 0.0, 2.9, "door")], dress=stone, frame_slot=wood)
    hd.arched_wall(p, c[1], c[2], R_PL, h, 0.55, [hd.Arch(o, 1.4, 0.9, 2.4, voussoirs=7) for o in (1.6, 3.5)], dress=stone, frame_slot=wood)
    rect_wall(p, c[2], c[3], R_PL, h, 0.55, [], stone, wood, stone)
    rect_wall(p, c[3], c[0], R_PL, h, 0.55, [Rect(o, 1.2, 3.75, 1.1) for o in (1.5, 4.25, 7.0)], stone, wood, stone)
    m = hd.wall_frame(c[0], c[1], 0.0)
    for o in (0.3, 2.75, width - 2.75, width - 0.3):
        hd.oblock(p, m, (o, 0.06, (R_PL + R_TOP - 0.5) / 2), (0.6, 0.12, R_TOP - 0.5 - R_PL), stone)
    hd.band(p, outline, hd.cornice_profile(0.5, 0.42), stone, z=R_TOP - 0.5)
    with c2.slots_as(p, trim=copper):
        ridge = kit.gable_roof(p, width, depth, R_TOP, R_PITCH, overhang=R_OVER, thickness=0.18, origin=(0, RCY))
    fx.gable_courses(p, width, depth, R_TOP, R_PITCH, R_OVER, 0.18, copper, origin=(0, RCY), kind="seams", spacing=0.48)
    for s in (-1, 1):
        oculus(p, (s * RX, RCY, R_TOP + 0.85), (s, 0, 0), 0.4, stone, wood)
    # 屋脊采光天窗：通长高侧窗（前后玻璃带 + 木中梃）+ 小双坡铜顶。
    lw, ld, lz = 9.0, 1.9, ridge + 0.95
    for s in (-1, 1):
        box(p, (0, RCY + s * (ld / 2 - 0.06), ridge - 0.075), (lw, 0.12, 0.85), copper, facet=False)
        p.mark_glass(box(p, (0, RCY + s * (ld / 2 - 0.06), ridge + 0.635), (lw - 0.1, 0.04, 0.57), wood))
        for k in range(11):
            box(p, (-lw / 2 + lw * k / 10, RCY + s * (ld / 2 - 0.04), ridge + 0.635), (0.07, 0.08, 0.6), wood)
        box(p, (s * (lw / 2 - 0.06), RCY, ridge + 0.225), (0.12, ld, 1.45), copper, facet=False)
    with c2.slots_as(p, trim=copper):
        kit.gable_roof(p, lw, ld, lz, 24, overhang=0.28, thickness=0.12, origin=(0, RCY))
    fx.gable_courses(p, lw, ld, lz, 24, 0.28, 0.12, copper, origin=(0, RCY), kind="seams", spacing=0.5)
    eave_z = R_TOP - R_OVER * math.tan(math.radians(R_PITCH))
    fx.gutter(p, (-RX - R_OVER, RY0 - R_OVER + 0.04, eave_z - 0.06), (RX + R_OVER, RY0 - R_OVER + 0.04, eave_z - 0.06), copper)
    for x in (-RX + 0.35, RX - 0.35):
        fx.downpipe(p, (x, RY0 - R_OVER + 0.04, eave_z - 0.1), (x, RY0), R_PL + 0.02, (0, -1), copper, standoff=0.17)
    return front, ridge


def entrance(p, stone, copper, wood, front):
    """正门：石阶（挡墙）、铜雨篷与拉杆、门侧壁灯、门上空白石匾、前庭两根铜灯柱与长椅。"""
    hd.stairs(p, (0, RY0 - 0.45 - 1.2, 0.0), 0.0, 3.2, 4, 0.15, 0.3, stone)
    canopy = Matrix.Translation((0, RY0 - 0.6, R_PL + 4.75)) @ Matrix.Rotation(0.18, 4, "X")
    hd.oblock(p, canopy, (0, 0, 0), (3.2, 1.25, 0.08), copper)
    hd.oblock(p, canopy, (0, -0.6, -0.06), (3.24, 0.06, 0.18), copper, facet=True)
    for s in (-1, 1):
        member(p, (s * 1.45, RY0, R_PL + 5.35), (s * 1.45, RY0 - 1.15, R_PL + 4.62), 0.03, 0.03, copper)
        member(p, (s * 1.45, RY0, R_PL + 4.2), (s * 1.45, RY0 - 0.8, R_PL + 4.68), 0.06, 0.04, copper)
        fx.wall_lamp(p, front, RX + s * 1.3, 2.7, copper, reach=0.4)
    fx.sign_blank(p, front, RX, 5.0, 1.6, 0.42, stone, copper, standoff=0.04)
    for s in (-1, 1):
        x, y = s * 4.6, RY0 - 2.2
        ft.lathe(p, [(0.0, 0.0), (0.22, 0.0), (0.22, 0.2), (0.1, 0.32), (0.07, 0.6), (0.05, 3.4), (0.09, 3.5), (0.0, 3.55)], copper, 8,
                 center=(x, y, 0), soft=True)
        lantern_box(p, (x, y, 3.95), 0.22, copper, wood)
        ft.tube(p, (x, y, 3.5), (x, y, 3.97), 0.03, copper, 6)
        box(p, (s * 2.9, y + 0.1, 0.45), (1.6, 0.42, 0.07), wood)
        for dx in (-0.6, 0.6):
            box(p, (s * 2.9 + dx, y + 0.1, 0.21), (0.12, 0.38, 0.42), stone)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def archive():
    """档案室：3×3 占地（≤22.5×22.5），书库塔顶尖饰约 19 米。"""
    stone, copper, wood = hd.materials("archive", ("wall", "trim.architecture.stone-block", (0.66, 0.64, 0.6), 3.0),
                                       ("roof", "trim.metal.copper", (0.5, 0.66, 0.58), 1.5, 1.0, {"patina": 0.6}),
                                       ("trim", "trim.wood.planks", (0.5, 0.43, 0.36), 1.5))
    p = hd.new_piece("bld.archive.t1.lod0", [stone, copper, wood])
    rng = random.Random(47)
    stack_tower(p, stone, copper, wood)
    tower_access(p, stone, copper, wood)
    vault_door(p, stone, copper, wood)
    front, _ = reading_room(p, stone, copper, wood)
    entrance(p, stone, copper, wood, front)
    parts.receiving_wing(p, stone, copper, wood, rng)
    parts.boiler_annex(p, stone, copper, wood, rng)
    parts.bindery(p, stone, copper, wood, rng)
    parts.drying_shed(p, stone, copper, wood, rng)
    p.socket("socket.door", (0.0, RY0 - 2.2, 0.0))
    soften_small(p, 0.12)
    return hd.finish_hd(p)


def archive_vault():
    """战前档案库（城外节点），见 buildings_hd_archive_vault。"""
    import buildings_hd_archive_vault as vault
    return vault.archive_vault()
