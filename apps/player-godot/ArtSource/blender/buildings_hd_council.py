"""议事厅（HD 地标）：灰港核心环的五派议事之所——战前石砌公共建筑，被幸存者修补、加装后继续使用。

核心职责：整栋拼装议事厅外壳：台基与正面大台阶 → 主厅（三面拱窗、侧墙高窗、正门拱券、转角壁柱与隅石、檐口与齿饰、
          石板瓦双坡顶与铜脊、屋脊采光亭、山墙圆窗与斜檐）→ 四柱柱廊与山花五等分铜徽 → 背侧钟楼（钟面、钟室、铜穹顶）→
          左右侧翼（记录员与书吏用房、平顶、烟囱）→ 前庭铸铁灯柱、长椅、告示板 → 幸存者的加装（木门斗、铁皮补丁、柴垛、
          贴墙炉管、自中继来的线缆与瓷瓶）。
交互契约：议事厅 3×3 地块（≤22.5×22.5 米），地标预算 120,000 三角面、4 个材质槽（石/石板瓦/铜/木）；正面 −Y 朝中继炉；
          挂点 socket.smoke.0/1（侧翼烟囱口）、socket.door（台阶前）、socket.bell（钟室）、socket.lamp.0/1（前庭灯柱灯笼）；
          五派旗帜由舞台布局在正门前另行生成，模型不带旗杆。
约束与禁忌：规格允许地标整栋一体建模；不建室内（五张长桌的室内场景另做）；无可读文字（告示是空白纸）；随机数固定种子。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_council_parts import PZ, bench, lamp_post, notice_board, podium, portico, rake, tower, wing

HALL_X = 8.0            # 主厅半宽
HALL_Y0, HALL_Y1 = -4.0, 8.0
WALL_H = 9.0            # 台基顶以上墙高
EAVE = PZ + WALL_H
PITCH = 28.0
OVER = 0.55
ROOF_T = 0.2
WING_X0, WING_X1, WING_Y0, WING_Y1, WING_H = 8.0, 10.75, -2.5, 6.5, 5.2
TOWER_CX, TOWER_CY, TOWER_HALF = 0.0, 8.45, 2.3


def _outline():
    """台基外轮廓（逆时针）：柱廊前出、主厅、两侧翼、背侧钟楼。"""
    px, hx, wx, tx = 6.8, HALL_X + 0.4, WING_X1 + 0.2, TOWER_HALF + 0.4
    yf, yh, yw0, yw1, yb, yt = -8.9, HALL_Y0 - 0.4, WING_Y0 - 0.4, WING_Y1 + 0.4, HALL_Y1 + 0.4, 10.8
    right = [(px, yf), (px, yh), (hx, yh), (hx, yw0), (wx, yw0), (wx, yw1), (hx, yw1), (hx, yb), (tx, yb), (tx, yt)]
    left = [(-x, y) for x, y in reversed(right)]
    return right + left


def council_hall():
    rng = random.Random(1964)
    names = hd.materials(
        "council-hall",
        ("wall", "trim.architecture.stone-block", (0.76, 0.73, 0.67), 3.0),
        ("roof", "trim.architecture.roof-slate", (0.47, 0.5, 0.55), 2.0),
        ("trim", "trim.metal.copper", (0.52, 0.7, 0.62), 1.5, 1.0, {"patina": 0.55}),
        ("wood", "trim.wood.planks", (0.5, 0.42, 0.34), 1.5),
    )
    wall, roof, trim, wood = names
    p = hd.new_piece("bld.council-hall.t1.lod0", names)

    podium(p, _outline(), rng)
    hd.stairs(p, (0, -11.2, 0.0), 0.0, 11.0, 5, PZ / 5, 0.46, wall)
    _hall(p, rng)
    portico(p, -8.25, HALL_Y0, 6.4, 6.6, rng)
    tower(p, TOWER_CX, TOWER_CY, TOWER_HALF, rng)
    smoke = [wing(p, s, WING_X0, WING_X1, WING_Y0, WING_Y1, WING_H, rng, door_back=s < 0) for s in (1, -1)]
    for i, q in enumerate(smoke):
        p.socket(f"socket.smoke.{i}", q)
    _forecourt(p, rng)
    _retrofits(p, rng)
    p.socket("socket.door", (0.0, -11.9, 0.0))
    obj, sockets = hd.finish_hd(p, bevel=0.018, rust_height=2.2)
    return obj, sockets


def _hall(p, rng: random.Random):
    """主厅：四面墙（正面正门 + 两窗、侧墙高窗、背面两窗）、转角壁柱、腰线与檐口齿饰、双坡顶、采光亭、山墙圆窗与斜檐。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    c = [(-HALL_X, HALL_Y0), (HALL_X, HALL_Y0), (HALL_X, HALL_Y1), (-HALL_X, HALL_Y1)]
    length_x, length_y = HALL_X * 2, HALL_Y1 - HALL_Y0
    front = [hd.Arch(HALL_X, 3.0, 0.0, 3.8, kind="door", voussoirs=11),
             hd.Arch(HALL_X - 3.5, 1.5, 1.7, 3.3, mullions=1), hd.Arch(HALL_X + 3.5, 1.5, 1.7, 3.3, mullions=1)]
    clerestory = [hd.Arch(length_y * (i + 0.5) / 4, 1.8, 5.95, 1.7, mullions=2) for i in range(4)]
    back = [hd.Arch(2.8, 1.7, 1.7, 4.0, mullions=1), hd.Arch(length_x - 2.8, 1.7, 1.7, 4.0, mullions=1)]
    fm = hd.arched_wall(p, c[0], c[1], PZ, WALL_H, 0.6, front)
    hd.arched_wall(p, c[1], c[2], PZ, WALL_H, 0.6, clerestory)
    hd.arched_wall(p, c[2], c[3], PZ, WALL_H, 0.6, back)
    hd.arched_wall(p, c[3], c[0], PZ, WALL_H, 0.6, clerestory)
    for x in (HALL_X - 2.2, HALL_X + 2.2):
        fx.wall_lamp(p, fm, x, 3.2, trim)
    outline = hd.outline_rect(length_x, length_y, (0, (HALL_Y0 + HALL_Y1) / 2))
    # 窗台腰线：绕主厅一周，在正门两侧断开（线脚不得横穿门洞）。
    sill_course = [(1.95, HALL_Y0), (HALL_X, HALL_Y0), (HALL_X, HALL_Y1), (-HALL_X, HALL_Y1), (-HALL_X, HALL_Y0), (-1.95, HALL_Y0)]
    hd.band(p, sill_course, hd.string_profile(0.24, 0.12), wall, closed=False, z=PZ + 1.45)
    cornice_z = EAVE - 0.8
    hd.band(p, outline, hd.cornice_profile(0.8, 0.55), wall, z=cornice_z)
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        a, b = Vector((ax, ay, 0)), Vector((bx, by, 0))
        d = (b - a).normalized()
        out = Vector((d.y, -d.x, 0))
        steps = int((b - a).length / 0.38)
        for k in range(1, steps):
            q = a.lerp(b, k / steps) + out * 0.1
            hd.oblock(p, Matrix.Translation((q.x, q.y, cornice_z + 0.24)) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z"), (0, 0, 0),
                      (0.17, 0.2, 0.2), wall, facet=True)
    # 转角壁柱（正面两角加隅石）。
    for sx in (-1, 1):
        for sy, y in ((-1, HALL_Y0), (1, HALL_Y1)):
            hd.oblock(p, Matrix(), (sx * (HALL_X + 0.06), y + sy * 0.06, PZ + (WALL_H - 0.8) / 2), (1.0, 1.0, WALL_H - 0.8), wall)
        fx.quoins(p, (sx * (HALL_X + 0.56), HALL_Y0 - 0.56), (-sx, 0), (0, 1), PZ + 0.1, cornice_z - 0.05, wall, proud=0.03)
    # 侧墙高窗之间的壁柱（侧翼屋顶以上）。
    for sx in (-1, 1):
        for k in range(5):
            y = HALL_Y0 + length_y * k / 4
            hd.oblock(p, Matrix(), (sx * (HALL_X + 0.07), y, PZ + WING_H + 1.75), (0.16, 0.62, 3.5), wall)
    # 双坡顶（屋脊沿进深方向，正面露山墙）+ 石板瓦层 + 檐沟与落水。
    oy = (HALL_Y0 + HALL_Y1) / 2
    ridge = kit.gable_roof(p, length_x, length_y, EAVE, PITCH, overhang=OVER, thickness=ROOF_T, ridge_along_x=False, origin=(0, oy))
    fx.gable_courses(p, length_x, length_y, EAVE, PITCH, OVER, ROOF_T, roof, origin=(0, oy), ridge_along_x=False,
                     tile=0.48, rng=rng, course=0.34)
    eave_z = EAVE - OVER * math.tan(math.radians(PITCH))
    for sx in (-1, 1):
        x = sx * (HALL_X + OVER + 0.06)
        fx.gutter(p, (x, HALL_Y0 - OVER, eave_z - 0.05), (x, HALL_Y1 + OVER, eave_z - 0.12), trim, 0.1)
        for y, face in ((HALL_Y0 - 0.25, HALL_X + 0.56), (HALL_Y1 - 1.2, HALL_X)):
            bottom = PZ + WING_H if WING_Y0 < y < WING_Y1 else PZ
            fx.downpipe(p, (x, y, eave_z - 0.1), (sx * face, y), bottom, (sx, 0), trim, 0.06, 0.1)
    rise = HALL_X * math.tan(math.radians(PITCH))
    apex = EAVE + rise + ROOF_T
    for y, out in ((HALL_Y0 - 0.06, -1), (HALL_Y1 + 0.06, 1)):
        for side in (-1, 1):
            rake(p, (side * (HALL_X + OVER), y, eave_z + ROOF_T), (0, y, apex), wall, (0, out, 0))
    # 山墙圆窗（玫瑰窗简化为圆窗 + 十字棂）。
    # 山墙圆窗：高过柱廊屋脊，从广场上能看见。
    center = Vector((0, HALL_Y0 - 0.02, EAVE + rise * 0.8))
    n = Vector((0, -1, 0))
    dk.ring(p, center + n * 0.06, n, 0.64, 0.11, wall, 24, 6)
    dk.ring(p, center + n * 0.02, n, 0.52, 0.045, trim, 24, 5)
    m = dk.axis(center, n)
    glass = hd.prism(p, m @ Matrix.Rotation(math.pi / 2, 4, "X"), [(math.cos(t) * 0.5, math.sin(t) * 0.5) for t in
                                                                   (2 * math.pi * k / 20 for k in range(20))], -0.01, 0.01, trim)
    p.mark_glass(glass)
    for a in (0.0, math.pi / 2, math.pi / 4, -math.pi / 4):
        hd.oblock(p, m @ Matrix.Rotation(a, 4, "Z"), (0, 0, 0.03), (1.02, 0.05, 0.04), trim, facet=True)
    _lantern(p, ridge, oy, rng)
    return ridge


def _lantern(p, ridge: float, oy: float, rng: random.Random):
    """屋脊采光亭：给议事堂引天光；两侧高窗、铜皮小坡顶、两端通风百叶。"""
    wall, trim = p.wall, p.trim
    y0, y1 = oy - 3.2, oy + 1.4
    base = ridge - 0.5
    h = 1.5
    for sx in (-1, 1):
        a, b = ((sx * 1.2, y0), (sx * 1.2, y1)) if sx > 0 else ((sx * 1.2, y1), (sx * 1.2, y0))
        m = hd.wall_frame(a, b, base)
        length = y1 - y0
        hd.oblock(p, m, (length / 2, -0.12, 0.4), (length, 0.24, 0.8), wall)
        hd.oblock(p, m, (length / 2, -0.12, h - 0.1), (length, 0.24, 0.2), wall)
        for k in range(6):
            hd.oblock(p, m, (length * k / 5, -0.12, 1.1), (0.16, 0.26, 0.6), trim)
        for k in range(5):
            pane = hd.oblock(p, m, (length * (k + 0.5) / 5, -0.16, 1.1), (length / 5 - 0.18, 0.02, 0.58), trim)
            p.mark_glass(pane)
    for y, sgn in ((y0, -1), (y1, 1)):
        hd.oblock(p, Matrix(), (0, y, base + h / 2), (2.64, 0.24, h), wall)
        fm = hd.wall_frame((-1.2, y), (1.2, y)) if sgn < 0 else hd.wall_frame((1.2, y), (-1.2, y))
        fx.louver(p, fm @ Matrix.Translation((0, 0.13, base)), 1.2, h * 0.55, 1.2, 0.7, trim)
    kit.gable_roof(p, 2.4, y1 - y0, base + h, 32, overhang=0.25, thickness=0.08, ridge_along_x=False, origin=(0, (y0 + y1) / 2))
    fx.gable_courses(p, 2.4, y1 - y0, base + h, 32, 0.25, 0.08, trim, origin=(0, (y0 + y1) / 2), ridge_along_x=False,
                     kind="seams", spacing=0.4)


def _forecourt(p, rng: random.Random):
    """前庭：台阶两端灯柱、两侧长椅、告示板。"""
    wall, trim, wood = p.wall, p.trim, p.glow
    for i, sx in enumerate((-1, 1)):
        lamp = lamp_post(p, sx * 6.25, -10.85, trim)
        p.socket(f"socket.lamp.{i}", lamp)
        bench(p, sx * 8.6, -10.5, 0.0, wood, trim)
        notice_board(p, sx * 9.9, -9.55, 0.0, wood, wall, rng)


def _retrofits(p, rng: random.Random):
    """幸存者的加装：左翼背门木门斗、主厅屋面铜皮补丁、柴垛、贴墙炉管、来自中继的线缆与瓷瓶、右翼一扇钉板窗。"""
    wall, roof, trim, wood = p.wall, p.roof, p.trim, p.glow
    # 木门斗（左翼背门外）：板墙 + 单坡铁皮顶 + 小窗。
    # 门斗落地（台基在此只出挑 0.4 米）：板墙自地面起，内设与台基齐平的木地台，背面三级木踏步。
    dx, dy = -(WING_X0 + WING_X1) / 2, WING_Y1 + 0.9
    top = PZ + 2.5
    for sx in (-1, 1):
        hd.oblock(p, Matrix(), (dx + sx * 0.95, dy, top / 2), (0.1, 1.8, top), wood)
    hd.oblock(p, Matrix(), (dx - 0.62, dy + 0.85, top / 2), (0.76, 0.1, top), wood)
    hd.oblock(p, Matrix(), (dx + 0.62, dy + 0.85, top / 2), (0.76, 0.1, top), wood)
    hd.oblock(p, Matrix(), (dx, dy + 0.85, PZ + 2.3), (0.5, 0.1, 0.4), wood)
    hd.oblock(p, Matrix(), (dx, dy + 0.82, PZ + 0.95), (0.46, 0.06, 1.9), wood)
    for k in range(6):
        hd.oblock(p, Matrix(), (dx - 0.8 + k * 0.32, dy + 0.92, top / 2), (0.05, 0.04, top - 0.1), wood, facet=True)
    for k in range(3):
        hd.oblock(p, Matrix(), (dx, dy + 1.1 + (2 - k) * 0.3, PZ * (k + 1) / 3 - 0.06), (0.9, 0.32, 0.12), wood)
    sm = Matrix.Translation((dx, dy - 0.05, top + 0.25)) @ Matrix.Rotation(-0.25, 4, "X")
    hd.oblock(p, sm, (0, 0, 0), (2.4, 2.2, 0.06), trim)
    # 柴垛：主厅背面台基脚下（避开钟楼与门斗）。
    for x in (4.6, -5.2):
        dk.log_stack(p, Vector((x, 9.55, 0.0)), 0.0, 1.0, 4, 6, 0.11, wood, rng)
    # 贴墙炉管：右翼外墙铜管上行，过檐口后加防雨帽。
    x = WING_X1 + 0.28
    fx.pipe(p, [(WING_X1, 3.6, PZ + 1.6), (x, 3.6, PZ + 1.6), (x, 3.6, PZ + WING_H + 1.8)], 0.11, trim, bend=0.25, flange_every=1.6)
    ft.lathe(p, [(0.0, PZ + WING_H + 1.8), (0.28, PZ + WING_H + 1.85), (0.24, PZ + WING_H + 1.95), (0.0, PZ + WING_H + 2.1)], trim, 10,
             center=(x, 3.6, 0), soft=False)
    p.soot_points.append((x, 3.6, PZ + WING_H + 2.0))
    # 屋面铜皮补丁：右坡几块。
    a = math.radians(PITCH)
    for k in range(4):
        y = rng.uniform(HALL_Y0 + 1.0, HALL_Y1 - 2.0)
        t = rng.uniform(1.0, 4.5)
        x = HALL_X + OVER - t * math.cos(a)
        z = EAVE - OVER * math.tan(a) + ROOF_T + t * math.sin(a) + 0.09
        hd.oblock(p, Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "Y"), (0, 0, 0), (rng.uniform(0.8, 1.4), rng.uniform(0.6, 1.1), 0.04),
                  trim, facet=True)
    # 钉板窗：右翼正面窗洞外钉三块木板（修缮未完成）。
    for k in range(3):
        hd.oblock(p, Matrix.Translation(((WING_X0 + WING_X1) / 2, WING_Y0 - 0.06, PZ + 1.5 + k * 0.45)) @ Matrix.Rotation(0.12 * (k - 1), 4, "Y"),
                  (0, 0, 0), (1.4, 0.04, 0.22), wood, facet=True)
    # 来自中继的线缆：钟楼侧面瓷瓶横担 + 出线段。
    for sx in (-1, 1):
        bx = TOWER_CX + sx * (TOWER_HALF + 0.05)
        hd.oblock(p, Matrix(), (bx + sx * 0.3, TOWER_CY - 1.0, 12.4), (0.6, 0.1, 0.1), trim)
        for k in (-0.6, 0.0, 0.6):
            q = Vector((bx + sx * 0.5, TOWER_CY - 1.0 + k * 0.5, 12.45))
            ft.lathe(p, [(0.0, 0.0), (0.06, 0.0), (0.08, 0.06), (0.05, 0.1), (0.08, 0.14), (0.0, 0.2)], trim, 8,
                     center=tuple(q), soft=True)
        dk.cable_stub(p, Vector((bx + sx * 0.5, TOWER_CY - 1.0, 12.65)), Vector((sx, -1.2, 0)), trim, 2.6, 0.5, 0.02)
