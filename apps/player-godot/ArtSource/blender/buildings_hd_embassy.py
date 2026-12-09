"""使节馆（内环，远星协进会）HD 模型：人类石砌接待馆 + 三族礼遇附属，记忆点“两面旗 + 译员窗 + 门廊”。

核心职责：主馆为两层石砌（勒脚、壁柱、腰线、古典檐口），正面一层拱窗与拱门、二层拱窗与居中的“译员窗”（通向门廊
          顶上宝瓶栏杆阳台的拱形落地门），两柱托斯卡纳门廊与四级石阶；铜绿立边咬口双坡顶、山墙圆窗、砖石烟囱、
          檐沟与落水管；门前两根独立旗杆、二层两支斜挑旗杆托、门廊下两盏纸灯笼、石座铜灯；
          左翼巡裔叠涩石屋与路标杆、右翼嫁接的泊星者舱段、门前根庭石花槽与根椅（见 buildings_hd_embassy_parts）。
交互契约：embassy() 返回 kit_hd.finish_hd 的 (对象, 挂点)；对象 bld.embassy.t1.lod0；槽 wall=石块、roof=铜绿铜（屋面、
          金属件、苔与活根）、trim=浅色漆面金属（门窗框、门扇、舱段、旗杆、路标杆）；挂点 socket.smoke.0（烟囱罐口）、
          socket.door（门前石阶下地面）。Blender 内 −Y 为正面。
约束与禁忌：占地 ≤ 14.5×6.5、几何 z ≥ 0；不写文字（铭牌为空白铜板）；旗面由引擎另挂；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_civic2 as c2
import buildings_hd_embassy_parts as parts
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_stonework import Rect, box, crate, flagpole, lantern_box, member, oculus, rect_wall, soften_small
from frontier_kit import UP

X0, X1, Y0, Y1 = -4.2, 4.2, -1.6, 2.7
W, D, CY = X1 - X0, Y1 - Y0, (Y0 + Y1) / 2
GF, UF, TOP = 0.6, 4.0, 7.3
PITCH, OVER = 35.0, 0.42


def hall(p, stone, copper, paint):
    """两层石砌主馆：台基与勒脚、四面墙（正面拱券，其余矩形窗）、壁柱、腰线、檐口。返回正面一层墙段坐标系。"""
    box(p, (0, CY, GF / 2), (W - 0.1, D - 0.1, GF), stone, facet=False)
    hd.band(p, hd.outline_rect(W, D, (0, CY)), hd.plinth_profile(GF, 0.15), stone)
    c = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    front = hd.arched_wall(p, c[0], c[1], GF, UF - GF, 0.5,
                           [hd.Arch(1.6, 1.3, 0.9, 1.35, voussoirs=7), hd.Arch(W / 2, 1.7, 0.0, 2.05, "door"),
                            hd.Arch(W - 1.6, 1.3, 0.9, 1.35, voussoirs=7)], dress=stone, frame_slot=paint)
    hd.arched_wall(p, c[0], c[1], UF, TOP - UF, 0.45,
                   [hd.Arch(1.6, 1.05, 0.75, 1.0, voussoirs=7), hd.Arch(W / 2, 1.3, 0.0, 1.75, "door", voussoirs=7),
                    hd.Arch(W - 1.6, 1.05, 0.75, 1.0, voussoirs=7)], dress=stone, frame_slot=paint)
    up_win = [Rect(1.1, 0.9, 0.85, 1.5), Rect(D - 1.1, 0.9, 0.85, 1.5)]
    rect_wall(p, c[1], c[2], GF, UF - GF, 0.5, [Rect(D / 2, 1.1, 0.0, 2.2, "door")], stone, paint, stone)
    rect_wall(p, c[1], c[2], UF, TOP - UF, 0.45, up_win, stone, paint, stone)
    rect_wall(p, c[3], c[0], GF, UF - GF, 0.5, [Rect(0.55, 0.8, 1.0, 1.4)], stone, paint, stone)
    rect_wall(p, c[3], c[0], UF, TOP - UF, 0.45, up_win, stone, paint, stone)
    back = rect_wall(p, c[2], c[3], GF, UF - GF, 0.5, [Rect(1.3, 1.0, 0.9, 1.6, shutters=True), Rect(3.3, 1.1, 0.0, 2.25, "door"),
                                                       Rect(5.4, 1.0, 0.9, 1.6, shutters=True), Rect(7.1, 1.0, 0.9, 1.6, shutters=True)],
                     stone, paint, stone)
    rect_wall(p, c[2], c[3], UF, TOP - UF, 0.45, [Rect(1.3, 1.0, 0.85, 1.5), Rect(3.3, 1.0, 0.85, 1.5, "blind"),
                                                 Rect(5.4, 1.0, 0.85, 1.5), Rect(7.1, 1.0, 0.85, 1.5)], stone, paint, stone)
    hd.band(p, hd.outline_rect(W, D, (0, CY)), hd.string_profile(0.26, 0.11), stone, z=UF - 0.08)
    hd.band(p, hd.outline_rect(W, D, (0, CY)), hd.cornice_profile(0.55, 0.4), stone, z=TOP - 0.55)
    for (x, y), (sx, sy) in zip(c, ((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for along, out in (((sx, 0), (0, -sy)), ((0, sy), (-sx, 0))):
            q = Vector((x + along[0] * 0.21 + out[0] * 0.04, y + along[1] * 0.21 + out[1] * 0.04, 0))
            size = (0.58 if along[0] else 0.08, 0.58 if along[1] else 0.08, TOP - 0.55 - GF)
            box(p, (q.x, q.y, GF + size[2] / 2), size, stone, facet=False)
    return front, back


def roof(p, stone, copper, paint):
    """铜绿双坡顶（屋面、封檐、屋脊用铜）、立边咬口、山墙圆窗、烟囱、檐沟与落水管。"""
    with c2.slots_as(p, trim=copper):
        ridge = kit.gable_roof(p, W, D, TOP, PITCH, overhang=OVER, thickness=0.16, origin=(0, CY))
    fx.gable_courses(p, W, D, TOP, PITCH, OVER, 0.16, copper, origin=(0, CY), kind="seams", spacing=0.42)
    for s in (-1, 1):
        ft.lathe(p, [(0.0, ridge + 0.12), (0.12, ridge + 0.12), (0.12, ridge + 0.22), (0.06, ridge + 0.3), (0.06, ridge + 0.55),
                     (0.1, ridge + 0.62), (0.0, ridge + 0.72)], copper, 8, center=(s * (W / 2 + OVER - 0.1), CY, 0), soft=True)
        oculus(p, (s * W / 2, CY, TOP + 0.62), (s, 0, 0), 0.32, stone, paint)
    fx.chimney_hd(p, -2.9, CY + 1.05, TOP + 0.2, ridge + 1.25, 0.66, stone, copper, pots=2, flashing=copper)
    p.socket("socket.smoke.0", (-2.9 - 0.66 * 0.21, CY + 1.05, ridge + 1.25 + 0.6))
    eave_z = TOP - OVER * math.tan(math.radians(PITCH))
    for y, wall_y, out in ((Y0 - OVER + 0.04, Y0, (0, -1)), (Y1 + OVER - 0.04, Y1, (0, 1))):
        fx.gutter(p, (X0 - OVER, y, eave_z - 0.06), (X1 + OVER, y, eave_z - 0.06), copper)
        for x in (X0 + 0.3, X1 - 0.3):
            fx.downpipe(p, (x, y, eave_z - 0.1), (x, wall_y), GF + 0.02, out, copper, standoff=0.16)
    return ridge


def pediment(p, stone, copper, paint):
    """正面中跨山花（十字脊）：中跨墙面以石砌矮墙升出檐口，上承三角山花（斜檐线脚、底线脚、圆窗），
    小双坡顶向后搭到主屋脊、与主屋面同高相交，强调译员窗一跨。"""
    pw, over, z = 3.0, 0.3, TOP + 0.45
    front, back = Y0 - over, CY
    depth = back - front - 2 * over
    box(p, (0, Y0 + 0.22, (TOP + z) / 2), (pw, 0.44, z - TOP), stone, facet=False)
    with c2.slots_as(p, trim=copper):
        kit.gable_roof(p, pw, depth, z, PITCH, overhang=over, thickness=0.16, ridge_along_x=False, origin=(0, front + over + depth / 2))
    fx.gable_courses(p, pw, depth, z, PITCH, over, 0.16, copper, origin=(0, front + over + depth / 2), ridge_along_x=False,
                     kind="seams", spacing=0.38)
    rise = pw / 2 * math.tan(math.radians(PITCH))
    for s in (-1, 1):
        member(p, (s * (pw / 2 + 0.05), Y0 - 0.05, z + 0.04), (0, Y0 - 0.05, z + rise + 0.06), 0.2, 0.12, stone, up=(0, -1, 0))
    box(p, (0, Y0 - 0.06, z + 0.02), (pw + 0.24, 0.16, 0.14), stone)
    oculus(p, (0, Y0, z + 0.42), (0, -1, 0), 0.2, stone, paint)


def balustrade(p, a, b, z: float, stone, spacing: float = 0.34):
    """阳台宝瓶栏杆（六棱回转宝瓶省面）：底座条、压顶扶手、端柱。"""
    a3, b3 = Vector((a[0], a[1], z)), Vector((b[0], b[1], z))
    d = b3 - a3
    mm = Matrix.Translation((a3 + b3) / 2) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
    hd.oblock(p, mm, (0, 0, 0.07), (d.length, 0.28, 0.14), stone)
    hd.oblock(p, mm, (0, 0, 0.88), (d.length, 0.3, 0.12), stone)
    count = max(1, int((d.length - 0.5) / spacing))
    for i in range(count):
        q = a3.lerp(b3, (0.25 + (d.length - 0.5) * (i + 0.5) / count) / d.length)
        hd.baluster(p, q.x, q.y, z + 0.14, 0.68, stone, segments=6)
    for q in (a3, b3):
        box(p, (q.x, q.y, z + 0.47), (0.32, 0.32, 0.94), stone, facet=False)


def portico(p, stone, copper, paint, front):
    """两柱门廊：石台与三面勒脚、四级石阶（带挡墙）、托斯卡纳柱、阳台板与栏杆、两盏纸灯笼、空白铜铭牌。"""
    py0 = Y0 - 0.65
    box(p, (0, (py0 + Y0) / 2, GF / 2), (3.1, Y0 - py0, GF), stone, facet=False)
    hd.band(p, [(-1.55, Y0), (-1.55, py0), (1.55, py0), (1.55, Y0)], hd.plinth_profile(GF, 0.1), stone, closed=False)
    hd.stairs(p, (0, py0 - 0.96, 0.0), 0.0, 2.4, 4, 0.15, 0.24, stone)
    for x in (-1.2, 1.2):
        hd.column(p, (x, Y0 - 0.37, GF), UF - GF, 0.19, stone, segments=12)
    box(p, (0, Y0 - 0.37, UF + 0.12), (3.3, 0.8, 0.24), stone, facet=False)
    hd.band(p, [(-1.65, Y0), (-1.65, Y0 - 0.77), (1.65, Y0 - 0.77), (1.65, Y0)], hd.string_profile(0.2, 0.08), stone,
            closed=False, z=UF - 0.2)
    balustrade(p, (-1.48, Y0 - 0.62), (1.48, Y0 - 0.62), UF + 0.24, stone)
    for s in (-1, 1):
        balustrade(p, (s * 1.48, Y0 - 0.62), (s * 1.48, Y0 - 0.05), UF + 0.24, stone, spacing=0.5)
    for x in (-0.62, 0.62):
        ft.tube(p, (x, Y0 - 0.5, UF + 0.01), (x, Y0 - 0.5, UF - 0.3), 0.008, copper, 4, soft=False)
        c2.lantern(p, x, Y0 - 0.5, UF - 0.28, 0.2, 0.5, paint, copper)
    fx.sign_blank(p, front, W / 2 - 1.55, 1.55, 0.36, 0.5, copper, copper, standoff=0.05)


def facade_dressing(p, stone, copper, paint, rng):
    """立面与门前：二层两支斜挑旗杆托、两根独立旗杆、右侧石座铜灯、石护柱。"""
    for s in (-1, 1):
        x = s * (W / 2 - 0.55)
        box(p, (x, Y0 - 0.04, UF + 1.55), (0.22, 0.08, 0.42), paint)
        a = Vector((x, Y0 - 0.06, UF + 1.5))
        b = a + Vector((s * 0.35, -0.95, 0.95))
        ft.tube(p, a, b, 0.035, paint, 6)
        member(p, a - UP * 0.25, a.lerp(b, 0.45), 0.03, 0.03, paint)
        ft.lathe(p, [(0.0, -0.02), (0.05, 0.0), (0.06, 0.06), (0.0, 0.12)], copper, 8, matrix=Matrix.Translation(b), soft=True)
    for s in (-1, 1):
        flagpole(p, s * 1.95, -2.85, 8.4, paint, stone, copper)
    lx, ly = 3.2, -2.75
    box(p, (lx, ly, 0.08), (0.5, 0.5, 0.16), stone, facet=False)
    box(p, (lx, ly, 0.8), (0.28, 0.28, 1.3), stone, facet=False)
    box(p, (lx, ly, 1.5), (0.38, 0.38, 0.1), stone)
    lantern_box(p, (lx, ly, 1.95), 0.2, copper, paint)
    for x in (2.6, 3.85):
        ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.15, 0.45), (0.1, 0.55), (0.0, 0.58)], stone, 8, center=(x, -2.95, 0), soft=True)


def back_dressing(p, stone, copper, paint, back):
    """背面：后门铜雨篷与托架、门灯、煤仓（铜盖）、两只木箱。"""
    door_x = X1 - 3.3
    hood = Matrix.Translation((door_x, Y1 + 0.27, GF + 2.9)) @ Matrix.Rotation(-0.25, 4, "X")
    hd.oblock(p, hood, (0, 0, 0), (1.7, 0.56, 0.06), copper)
    for dx in (-0.7, 0.7):
        member(p, (door_x + dx, Y1, GF + 2.4), (door_x + dx, Y1 + 0.48, GF + 2.86), 0.05, 0.05, paint)
    fx.wall_lamp(p, back, 3.3 + 0.95, 2.3, copper, reach=0.35)
    bx = X1 - 1.35
    box(p, (bx, Y1 + 0.2, 0.35), (1.3, 0.46, 0.7), stone, facet=False)
    box(p, (bx, Y1 + 0.22, 0.73), (1.36, 0.52, 0.05), copper)
    box(p, (bx, Y1 + 0.47, 0.68), (0.3, 0.04, 0.04), copper)
    # 两只漆面铁皮行李箱（使团行装）。
    crate(p, -2.2, Y1 + 0.27, 0.0, (0.62, 0.42, 0.48), 0.1, paint)
    crate(p, -1.5, Y1 + 0.25, 0.0, (0.5, 0.38, 0.4), -0.2, paint)


def embassy():
    """使节馆：2×1 占地（≤14.5×6.5）。"""
    stone, copper, paint = hd.materials("embassy", ("wall", "trim.architecture.stone-block", (0.7, 0.67, 0.62), 3.0),
                                        ("roof", "trim.metal.copper", (0.52, 0.68, 0.6), 1.5, 1.0, {"patina": 0.55}),
                                        ("trim", "trim.metal.painted", (0.74, 0.74, 0.71), 1.2, 1.0))
    p = hd.new_piece("bld.embassy.t1.lod0", [stone, copper, paint])
    rng = random.Random(31)
    front, back = hall(p, stone, copper, paint)
    roof(p, stone, copper, paint)
    pediment(p, stone, copper, paint)
    portico(p, stone, copper, paint, front)
    facade_dressing(p, stone, copper, paint, rng)
    back_dressing(p, stone, copper, paint, back)
    parts.nomad_hut(p, stone, paint, rng)
    parts.route_pole(p, -6.75, -1.95, 3.6, (0.12, -0.08), stone, paint, rng)
    parts.route_pole(p, -5.15, -2.7, 3.1, (-0.1, -0.06), stone, paint, rng)
    parts.route_pole(p, -6.85, 2.55, 3.3, (0.08, 0.1), stone, paint, rng)
    parts.mount_trough(p, -5.4, 2.6, stone)
    parts.starfarer_annex(p, stone, paint, copper)
    parts.root_planter(p, stone, copper, rng)
    p.socket("socket.door", (0.0, -3.6, 0.0))
    soften_small(p, 0.12)
    return hd.finish_hd(p)
