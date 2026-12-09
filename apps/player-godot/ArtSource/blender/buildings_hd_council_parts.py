"""议事厅（HD 地标）的分部构件：台基、柱廊与山花、钟楼、侧翼、灯柱、长椅、告示板与山墙斜檐。

核心职责：把议事厅拆成可读的几块分别拼装——带粗面石的台基与正面大台阶、四柱托斯卡纳柱廊（檐部、齿饰、山花铜徽）、
          背侧钟楼（隅石、钟面、开敞钟室与铜钟、广播喇叭、八角鼓座、铜穹顶与灯笼尖顶）、左右侧翼（拱窗、平顶女儿墙、烟囱）；
          以及前庭的铸铁灯柱、木长椅、告示板。
交互契约：由 buildings_hd_council.council_hall() 调用；坐标为 Blender 局部（−Y 为正面，台基顶 PZ）；材质槽 wall（石）、
          roof（石板瓦）、trim（铜）、wood（木）四个；铜徽为五等分（五派），无任何文字；钟面只有刻度块与指针。
约束与禁忌：只用 kit_hd / kit_hd_fixtures / kit_architecture / frontier_kit / dressing_kit 的构件；随机数用固定种子；
          不建室内（规格：室内场景另做）；单文件 < 500 行。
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
from frontier_kit import Piece

PZ = 1.2  # 台基顶
RAKE = [(-0.05, -0.16), (0.42, -0.16), (0.42, 0.0), (0.3, 0.08), (0.2, 0.2), (0.14, 0.34), (-0.05, 0.34)]


def rake(p: Piece, a, b, slot: str, outward=(0.0, -1.0, 0.0)):
    """山墙斜檐：沿坡边扫掠檐口截面（截面 x 朝外、y 朝坡下）。"""
    ft.sweep(p, [Vector(a), Vector(b)], 1.0, slot, profile=RAKE, soft=False, normal_hint=Vector(outward))


def podium(p: Piece, outline, rng: random.Random):
    """台基：多边形实心座 + 底部勒脚 + 顶部压檐 + 一圈粗面石（两皮错缝，石缝 2 厘米）。"""
    p.builder.prism(outline, 0.0, PZ, p.wall, cap_top=True, cap_bottom=False)
    hd.band(p, outline, hd.plinth_profile(0.28, 0.16), p.wall)
    hd.band(p, outline, [(-0.05, 0.0), (0.12, 0.0), (0.12, 0.12), (0.2, 0.16), (0.2, 0.24), (-0.05, 0.24)], p.wall, z=PZ - 0.24)
    n = len(outline)
    for i in range(n):
        a, b = Vector((*outline[i], 0)), Vector((*outline[(i + 1) % n], 0))
        length = (b - a).length
        if length < 0.6:
            continue
        m = hd.wall_frame(outline[i], outline[(i + 1) % n])
        for row, (z0, z1) in enumerate(((0.3, 0.62), (0.64, 0.94))):
            shift = 0.55 if row % 2 else 0.0
            x = -shift
            while x < length - 0.05:
                w = rng.uniform(0.85, 1.25)
                xa, xb = max(0.06, x + 0.01), min(length - 0.06, x + w - 0.01)
                if xb - xa > 0.25:
                    hd.oblock(p, m, ((xa + xb) / 2, 0.02, (z0 + z1) / 2), (xb - xa, 0.05, z1 - z0), p.wall)
                x += w


def portico(p: Piece, y_front: float, y_back: float, half_w: float, col_h: float, rng: random.Random):
    """四柱柱廊：托斯卡纳凹槽柱、整块檐部（额枋/檐壁/檐口 + 齿饰）、坡顶山花与铜徽。返回山花顶高。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    cy = y_front + 0.55
    for x in (-5.2, -1.8, 1.8, 5.2):
        hd.column(p, (x, cy, PZ), col_h, 0.44, wall, flutes=16, segments=24)
    z0 = PZ + col_h
    depth = y_back - y_front
    mid = (y_front + y_back) / 2
    hd.oblock(p, Matrix(), (0, mid, z0 + 0.3), (half_w * 2, depth, 0.6), wall)
    hd.oblock(p, Matrix(), (0, mid + 0.04, z0 + 0.86), (half_w * 2 - 0.1, depth - 0.08, 0.52), wall)
    hd.band(p, hd.outline_rect(half_w * 2, depth, (0, mid)), [(-0.05, 0.0), (0.06, 0.0), (0.06, 0.08), (-0.05, 0.08)], trim, z=z0 + 0.6)
    top = z0 + 1.12
    hd.band(p, hd.outline_rect(half_w * 2, depth, (0, mid)), hd.cornice_profile(0.6, 0.42), wall, z=top)
    x = -half_w + 0.2
    while x < half_w - 0.1:
        hd.oblock(p, Matrix(), (x, y_front - 0.12, top + 0.16), (0.16, 0.22, 0.2), wall, facet=True)
        x += 0.36
    # 柱廊顶棚的藻井格：从柱廊下方仰视时可见。
    for gx in range(-3, 4):
        hd.oblock(p, Matrix(), (gx * 1.75, mid, z0 - 0.06), (0.14, depth - 0.3, 0.12), wall, facet=True)
    roof_z = top + 0.6
    pitch = 28.0
    over = 0.4
    kit.gable_roof(p, half_w * 2, depth, roof_z, pitch, overhang=over, thickness=0.18, ridge_along_x=False, origin=(0, mid))
    fx.gable_courses(p, half_w * 2, depth, roof_z, pitch, over, 0.18, roof, origin=(0, mid), ridge_along_x=False,
                     tile=0.5, rng=rng, course=0.34)
    rise = half_w * math.tan(math.radians(pitch))
    eave_z = roof_z - over * math.tan(math.radians(pitch))
    apex = roof_z + rise + 0.2
    for side in (-1, 1):
        rake(p, (side * (half_w + over), y_front - 0.05, eave_z + 0.2), (0, y_front - 0.05, apex), wall)
    # 山花铜徽：圆盘 + 五等分放射肋（五派），不写文字。
    m = dk.axis((0, y_front - 0.02, roof_z + rise * 0.38), (0, -1, 0))
    ft.lathe(p, [(0.0, 0.0), (0.95, 0.0), (1.0, 0.06), (0.92, 0.12), (0.0, 0.14)], trim, 28, matrix=m, soft=True)
    for k in range(5):
        a = math.pi / 2 + 2 * math.pi * k / 5
        hd.oblock(p, m @ Matrix.Rotation(a, 4, "Z"), (0.48, 0, 0.17), (0.8, 0.07, 0.07), trim, facet=True)
    ft.lathe(p, [(0.0, 0.1), (0.2, 0.1), (0.2, 0.22), (0.0, 0.24)], trim, 14, matrix=m, soft=True)
    return apex


def tower(p: Piece, cx: float, cy: float, half: float, rng: random.Random):
    """钟楼：石塔身（隅石、腰线）、钟面、开敞钟室（铜钟）、广播喇叭、檐口、八角鼓座、铜穹顶、灯笼与尖顶。返回顶高。"""
    wall, trim = p.wall, p.trim
    shaft_top = 18.2
    hd.oblock(p, Matrix(), (cx, cy, (PZ + shaft_top) / 2), (half * 2, half * 2, shaft_top - PZ), wall)
    outline = hd.outline_rect(half * 2, half * 2, (cx, cy))
    for z in (10.2, 14.0):
        hd.band(p, outline, hd.string_profile(0.26, 0.12), wall, z=z)
    for i, (c, da, db) in enumerate((((cx - half, cy - half), (1, 0), (0, 1)), ((cx + half, cy - half), (-1, 0), (0, 1)),
                                     ((cx + half, cy + half), (-1, 0), (0, -1)), ((cx - half, cy + half), (1, 0), (0, -1)))):
        fx.quoins(p, c, da, db, PZ + 4.0, shaft_top - 0.1, wall)
    # 钟面：四面石盘 + 铜圈 + 刻度块 + 两根指针（每面时刻不同，只是造型）。
    for k, (nx, ny) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        normal = Vector((nx, ny, 0))
        center = Vector((cx, cy, 16.1)) + normal * (half + 0.01)
        m = dk.axis(center, normal)
        ft.lathe(p, [(0.0, 0.0), (1.05, 0.0), (1.05, 0.06), (0.0, 0.08)], wall, 28, matrix=m, soft=True)
        dk.ring(p, center + normal * 0.08, normal, 1.08, 0.07, trim, 28, 6)
        for h in range(12):
            a = 2 * math.pi * h / 12
            hd.oblock(p, m @ Matrix.Rotation(a, 4, "Z"), (0.86, 0, 0.1), (0.2 if h % 3 == 0 else 0.12, 0.06, 0.04), trim, facet=True)
        for length, angle, width in ((0.55, 0.9 + k, 0.08), (0.85, 2.4 + k * 1.7, 0.05)):
            hd.oblock(p, m @ Matrix.Rotation(angle, 4, "Z"), (length / 2 - 0.08, 0, 0.13), (length, width, 0.03), trim, facet=True)
    hd.band(p, outline, hd.string_profile(0.22, 0.1), wall, z=17.95)
    # 钟室：四面开敞拱洞 + 洞内百叶 + 楼板 + 铜钟。
    belfry_h = 3.6
    for a, b in ((outline[0], outline[1]), (outline[1], outline[2]), (outline[2], outline[3]), (outline[3], outline[0])):
        m = hd.arched_wall(p, a, b, shaft_top, belfry_h, 0.5, [hd.Arch(half, 1.7, 0.35, 1.9, kind="open", voussoirs=9)])
        for k in range(6):
            z = 0.55 + k * 0.3
            mm = m @ Matrix.Translation((half, -0.25, z)) @ Matrix.Rotation(math.radians(-35), 4, "X")
            hd.oblock(p, mm, (0, 0, 0), (1.62, 0.26, 0.03), trim, facet=True)
    hd.oblock(p, Matrix(), (cx, cy, shaft_top + 0.1), (half * 2 - 0.2, half * 2 - 0.2, 0.2), wall)
    bell_top = shaft_top + 3.0
    hd.oblock(p, Matrix(), (cx, cy, bell_top + 0.1), (half * 2 - 0.6, 0.18, 0.18), p.glow or trim)
    ft.lathe(p, [(0.0, bell_top - 1.25), (0.62, bell_top - 1.25), (0.6, bell_top - 1.12), (0.46, bell_top - 0.7),
                 (0.36, bell_top - 0.25), (0.3, bell_top - 0.05), (0.0, bell_top)], trim, 20, center=(cx, cy, 0), soft=True)
    p.socket("socket.bell", (cx, cy, bell_top - 0.6))
    top = shaft_top + belfry_h
    hd.band(p, outline, hd.cornice_profile(0.6, 0.45), wall, z=top)
    # 广播喇叭：钟面下方四角伸出（公开广播）；前两只斜指广场，后两只朝两侧（不越出地块）。
    for sx, sy, dy in ((-1, -1, -1), (1, -1, -1), (1, 1, 0), (-1, 1, 0)):
        base = Vector((cx + sx * half, cy + sy * half, 14.4))
        arm = Vector((sx, dy, 0)).normalized() * 0.35
        out = Vector((sx, dy, -0.35)).normalized()
        p.builder.tube_between(base, base + arm, 0.05, trim, 6)
        p.builder.cone_between(base + arm, base + arm + out * 0.9, 0.12, 0.42, trim, 14)
    # 塔顶平台：石板封顶 + 四面宝瓶栏杆（鼓座退后一圈，留出检修走道）。
    hd.oblock(p, Matrix(), (cx, cy, top + 0.45), (half * 2 - 0.1, half * 2 - 0.1, 0.3), wall)
    edge = half - 0.22
    corners = [(cx - edge, cy - edge), (cx + edge, cy - edge), (cx + edge, cy + edge), (cx - edge, cy + edge)]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        hd.balustrade(p, a, b, top + 0.6, wall, height=0.8, spacing=0.34)
    # 八角鼓座 + 铜穹顶 + 灯笼 + 尖顶。
    R = 1.62
    drum0 = top + 0.6
    ft.lathe(p, [(0.0, drum0), (R, drum0), (R, drum0 + 1.3), (R + 0.16, drum0 + 1.4), (R + 0.16, drum0 + 1.55), (0.0, drum0 + 1.55)],
             wall, 8, center=(cx, cy, 0), soft=False)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        q = Vector((cx + math.cos(a) * (R - 0.12), cy + math.sin(a) * (R - 0.12), drum0 + 0.7))
        n = Vector((math.cos(a), math.sin(a), 0))
        dk.ring(p, q + n * 0.12, n, 0.24, 0.05, wall, 12, 5)
        p.mark_glass(_disc(p, q + n * 0.1, n, 0.2, trim))
    d0 = drum0 + 1.55
    dome = [(R + 0.05, d0), (R + 0.03, d0 + 0.3)] + [((R + 0.03) * math.cos(t), d0 + 0.3 + 2.0 * math.sin(t)) for t in
                                                    (math.radians(a) for a in range(12, 90, 12))] + [(0.3, d0 + 2.28), (0.0, d0 + 2.3)]
    ft.lathe(p, dome, trim, 24, center=(cx, cy, 0), soft=True)
    for k in range(8):
        a = 2 * math.pi * k / 8
        path = [Vector((cx + math.cos(a) * (R + 0.07) * math.cos(t), cy + math.sin(a) * (R + 0.07) * math.cos(t), d0 + 0.3 + 2.02 * math.sin(t)))
                for t in (math.radians(v) for v in range(0, 86, 10))]
        ft.sweep(p, path, 0.05, trim, 5, soft=True)
    l0 = d0 + 2.25
    for k in range(6):
        a = 2 * math.pi * k / 6
        p.builder.tube_between((cx + math.cos(a) * 0.42, cy + math.sin(a) * 0.42, l0), (cx + math.cos(a) * 0.42, cy + math.sin(a) * 0.42, l0 + 0.9),
                               0.05, trim, 6)
    ft.lathe(p, [(0.0, l0), (0.5, l0), (0.5, l0 + 0.08), (0.0, l0 + 0.1)], trim, 12, center=(cx, cy, 0), soft=False)
    ft.lathe(p, [(0.0, l0 + 0.88), (0.62, l0 + 0.9), (0.5, l0 + 1.0), (0.08, l0 + 1.5), (0.04, l0 + 2.6), (0.0, l0 + 2.7)],
             trim, 12, center=(cx, cy, 0), soft=True)
    ft.lathe(p, [(0.0, l0 + 1.7), (0.12, l0 + 1.8), (0.0, l0 + 1.9)], trim, 10, center=(cx, cy, 0), soft=True)
    return l0 + 2.7


def _disc(p: Piece, center, normal, radius: float, slot: str) -> list:
    before = set(p.bm.faces)
    ft.lathe(p, [(0.0, 0.0), (radius, 0.0), (radius, 0.02), (0.0, 0.02)], slot, 12, matrix=dk.axis(center, normal), soft=False)
    return [f for f in p.bm.faces if f not in before]


def wing(p: Piece, side: int, x_in: float, x_out: float, y0: float, y1: float, height: float, rng: random.Random, door_back: bool):
    """侧翼（记录员与书吏用房）：拱窗外墙、平顶与女儿墙压顶、檐口、砖烟囱；door_back 时背面开侧门。返回烟囱口。"""
    s = side
    xa, xb = (x_in, x_out) if s > 0 else (-x_out, -x_in)
    walls = [((xa, y0), (xb, y0)), ((xb, y0), (xb, y1)) if s > 0 else ((xa, y1), (xa, y0)), ((xb, y1), (xa, y1))]
    for k, (a, b) in enumerate(walls):
        length = (Vector(b) - Vector(a)).length
        if k == 1:
            arches = [hd.Arch(length * (i + 0.5) / 3, 1.15, 1.05, 1.75, voussoirs=7) for i in range(3)]
        elif k == 2 and door_back:
            arches = [hd.Arch(length / 2, 1.3, 0.0, 2.1, kind="door", voussoirs=7)]
        else:
            arches = [hd.Arch(length / 2, 1.15, 1.05, 1.75, voussoirs=7)]
        hd.arched_wall(p, a, b, PZ, height, 0.45, arches)
    outline = [(xa, y0), (xb, y0), (xb, y1), (xa, y1)]
    top = PZ + height
    hd.oblock(p, Matrix(), ((xa + xb) / 2, (y0 + y1) / 2, top - 0.1), (xb - xa, y1 - y0, 0.2), p.roof)
    hd.band(p, outline, hd.cornice_profile(0.42, 0.26), p.wall, z=top - 0.42)
    hd.band(p, outline, [(-0.3, 0.0), (0.0, 0.0), (0.0, 0.55), (0.06, 0.58), (0.06, 0.68), (-0.36, 0.68), (-0.36, 0.58), (-0.3, 0.55)],
            p.wall, z=top)
    cxn = (xa + xb) / 2 + s * 0.2
    cyn = y1 - 1.6
    mouth = top + 2.3
    fx.chimney_hd(p, cxn, cyn, top - 0.2, mouth, 0.72, p.wall, p.trim, pots=2, flashing=p.trim)
    return (cxn, cyn, mouth + 0.55)


def lamp_post(p: Piece, x: float, y: float, slot: str, height: float = 4.2):
    """铸铁灯柱：石墩 + 车削柱身 + 横担 + 四面玻璃灯笼（夜间点亮）。"""
    hd.oblock(p, Matrix(), (x, y, 0.35), (0.62, 0.62, 0.7), p.wall)
    ft.lathe(p, [(0.0, 0.7), (0.2, 0.7), (0.2, 0.85), (0.12, 1.0), (0.09, 1.6), (0.07, height - 0.5), (0.1, height - 0.4),
                 (0.06, height - 0.3), (0.0, height - 0.3)], slot, 12, center=(x, y, 0), soft=True)
    z = height - 0.3
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        p.builder.tube_between((x + math.cos(a) * 0.17, y + math.sin(a) * 0.17, z), (x + math.cos(a) * 0.2, y + math.sin(a) * 0.2, z + 0.6),
                               0.018, slot, 4)
    glass = hd.oblock(p, Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.pi / 4, 4, "Z"), (0, 0, z + 0.3), (0.3, 0.3, 0.52), slot)
    p.mark_glass(glass)
    ft.lathe(p, [(0.0, z + 0.58), (0.3, z + 0.6), (0.24, z + 0.7), (0.05, z + 0.85), (0.0, z + 0.95)], slot, 4, center=(x, y, 0), soft=False)
    return (x, y, z + 0.3)


def bench(p: Piece, x: float, y: float, yaw: float, slot: str, iron: str, length: float = 2.0):
    m = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(yaw, 4, "Z")
    for k in range(3):
        hd.oblock(p, m, (0, -0.15 + k * 0.15, 0.45), (length, 0.12, 0.05), slot, facet=True)
    for k in range(2):
        hd.oblock(p, m @ Matrix.Translation((0, 0.3, 0.62 + k * 0.17)) @ Matrix.Rotation(-0.2, 4, "X"), (0, 0, 0), (length, 0.04, 0.12), slot,
                  facet=True)
    for sx in (-1, 1):
        hd.oblock(p, m, (sx * (length / 2 - 0.2), 0.0, 0.22), (0.07, 0.5, 0.44), iron, facet=True)
        hd.oblock(p, m, (sx * (length / 2 - 0.2), 0.3, 0.6), (0.07, 0.06, 0.6), iron, facet=True)


def notice_board(p: Piece, x: float, y: float, yaw: float, wood: str, paper: str, rng: random.Random):
    """告示板：两根立柱 + 小雨檐 + 板面 + 若干张空白告示（议事厅外聚集的人看的东西，无字）。"""
    m = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(yaw, 4, "Z")
    for sx in (-1.05, 1.05):
        hd.oblock(p, m, (sx, 0, 1.15), (0.12, 0.12, 2.3), wood)
    hd.oblock(p, m, (0, 0.0, 1.45), (2.0, 0.07, 1.2), wood)
    hd.oblock(p, m @ Matrix.Translation((0, -0.12, 2.25)) @ Matrix.Rotation(0.35, 4, "X"), (0, 0, 0), (2.4, 0.5, 0.05), wood)
    for k in range(7):
        w, h = rng.uniform(0.28, 0.45), rng.uniform(0.35, 0.55)
        hd.oblock(p, m @ Matrix.Translation((rng.uniform(-0.75, 0.75), -0.045, rng.uniform(1.05, 1.85))) @ Matrix.Rotation(rng.uniform(-0.08, 0.08), 4, "Y"),
                  (0, 0, 0), (w, 0.01, h), paper, facet=True)
