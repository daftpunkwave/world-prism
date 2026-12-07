"""城建高精度建筑（HD）的屋面、管线与附属件：瓦面层、立边咬口、檐沟落水、圆角管道、格构桅杆、百叶、壁灯、
空白招牌、搭接板墙、转角隅石、砖烟囱与工业烟囱。

核心职责：给 kit_hd 的墙体补上“看得出是怎么造的”细节——瓦片逐层错台、铁皮立边、檐沟与落水管走向、管道弯头与法兰、
          桅杆的腿/横隔/交叉斜撑、百叶片、带玻璃灯罩的壁灯、无字招牌、搭接木板（避开门窗洞）、隅石咬槎与烟囱叠涩。
交互契约：几何写入 frontier_kit.Piece；坡面函数以“檐口中点 + 沿檐方向 + 沿坡向上方向”定义坡面坐标系（z 为坡面外法线）；
          墙面函数沿用 kit_hd.wall_frame（x 沿墙、y 外法线、z 向上）；灯罩与灯泡面标记为玻璃，夜间由引擎点亮。
约束与禁忌：不写可读文字；随机数由调用方传入固定种子；细小件用 facet（不倒角）省面；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_kit as ft
from frontier_kit import UP, Piece
from kit_hd import faces_hexa, oblock, prism


def slope_frame(origin, x_axis, up_axis) -> Matrix:
    """坡面坐标系：x 沿檐口、y 沿坡向上、z 为坡面外法线。"""
    x = Vector(x_axis).normalized()
    y = Vector(up_axis)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    if z.z < 0:
        x, z = -x, -z
    o = Vector(origin)
    return Matrix(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1)))


# ---------------------------------------------------------------------------
# 屋面
# ---------------------------------------------------------------------------

def courses(p: Piece, m: Matrix, width: float, length: float, slot: str, course: float = 0.32, lift: float = 0.035,
            tile: float | None = None, rng: random.Random | None = None, gap: float = 0.012):
    """瓦/石板逐层错台：每层是下缘厚、上缘薄的楔形条；tile 给定时按瓦宽分块并隔层错缝，rng 给出轻微翘起。"""
    rows = max(1, int(length / course))
    step = length / rows
    for i in range(rows):
        y0, y1 = i * step, min(length, (i + 1) * step + step * 0.25)
        spans = [(-width / 2, width / 2)]
        if tile:
            shift = tile / 2 if i % 2 else 0.0
            xs = [-width / 2] + [x for x in (-width / 2 + shift + tile * k for k in range(1, int(width / tile) + 2)) if -width / 2 < x < width / 2] + [width / 2]
            spans = [(a + gap / 2, b - gap / 2) for a, b in zip(xs[:-1], xs[1:]) if b - a > gap * 3]
        for a, b in spans:
            extra = rng.uniform(0.0, lift * 0.6) if rng else 0.0
            corners = []
            for zz in ("bottom", "top"):
                for y, h in ((y0, lift + extra), (y1, lift * 0.25)):
                    for x in (a, b):
                        corners.append(m @ Vector((x, y, 0.0 if zz == "bottom" else h)))
            faces_hexa(p, corners, slot, facet=True)


def seams(p: Piece, m: Matrix, width: float, length: float, slot: str, spacing: float = 0.5, height: float = 0.045):
    """铁皮屋面立边咬口：沿坡向的细肋。"""
    count = max(1, int(width / spacing))
    for k in range(count + 1):
        x = -width / 2 + width * k / count
        oblock(p, m, (x, length / 2, height / 2), (0.03, length, height), slot, facet=True)


def gable_courses(p: Piece, width: float, depth: float, z: float, pitch_deg: float, overhang: float, thickness: float,
                  slot: str, origin=(0.0, 0.0), ridge_along_x: bool = True, kind: str = "courses", **kw):
    """给 kit_architecture.gable_roof 生成的两坡面铺瓦层或立边（参数需与 gable_roof 一致）。"""
    ox, oy = origin
    angle = math.radians(pitch_deg)
    half_span = (depth if ridge_along_x else width) / 2
    length = (width if ridge_along_x else depth) + overhang * 2
    reach = half_span + overhang
    eave_z = z - overhang * math.tan(angle)
    slope_len = reach / math.cos(angle)
    for sign in (-1, 1):
        if ridge_along_x:
            eave = Vector((ox, oy + sign * reach, eave_z))
            up = Vector((0, -sign * math.cos(angle), math.sin(angle)))
            along = Vector((1, 0, 0))
        else:
            eave = Vector((ox + sign * reach, oy, eave_z))
            up = Vector((-sign * math.cos(angle), 0, math.sin(angle)))
            along = Vector((0, 1, 0))
        normal = along.cross(up)
        if normal.z < 0:
            normal = -normal
        m = slope_frame(eave + normal * thickness, along, up)
        if kind == "seams":
            seams(p, m, length - 0.1, slope_len - 0.15, slot, **kw)
        else:
            courses(p, m, length - 0.05, slope_len - 0.12, slot, **kw)


# ---------------------------------------------------------------------------
# 雨水与管道
# ---------------------------------------------------------------------------

def gutter(p: Piece, a, b, slot: str, radius: float = 0.08, thick: float = 0.012):
    """半圆檐沟（开口朝上）：截面在 (法线=上, 副法线) 平面内取下半圆环。"""
    outer = [(math.sin(math.pi + math.pi * k / 6) * radius, math.cos(math.pi + math.pi * k / 6) * radius) for k in range(7)]
    inner = [(x * (radius - thick) / radius, y * (radius - thick) / radius) for x, y in reversed(outer)]
    ft.sweep(p, [Vector(a), Vector(b)], 1.0, slot, profile=outer + inner, soft=False, normal_hint=UP)


def downpipe(p: Piece, top, wall_point, bottom_z: float, wall_out, slot: str, radius: float = 0.05, standoff: float = 0.12):
    """落水管：自檐沟出水口（top）鹅颈弯回墙面（wall_point 为墙面上一点），离墙 standoff 下行，末端外踢；每 1.6 米一道管卡。"""
    out = Vector((wall_out[0], wall_out[1], 0.0)).normalized()
    t = Vector(top)
    w = Vector((wall_point[0], wall_point[1], 0.0))
    run = w + out * standoff
    path = [t, t - UP * 0.22, Vector((run.x, run.y, t.z - 0.75)), Vector((run.x, run.y, bottom_z + 0.4)),
            Vector((run.x, run.y, bottom_z + 0.12)) + out * 0.22]
    # 样条在末端会略微下冲：把所有点抬到管口半径以上，保证落地管不穿入地面。
    smooth = [Vector((q.x, q.y, max(q.z, bottom_z + radius + 0.02))) for q in ft.curve(path, 3)]
    ft.sweep(p, smooth, radius, slot, 8, soft=True)
    yaw = math.atan2(out.y, out.x)
    z = t.z - 1.2
    while z > bottom_z + 0.6:
        c = Vector((w.x, w.y, z))
        oblock(p, Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, "Z"), ((standoff + radius) / 2, 0, 0),
               (standoff + radius * 1.6, radius * 2.6, 0.05), slot, facet=True)
        z -= 1.6


def pipe(p: Piece, points, radius: float, slot: str, bend: float | None = None, flanges: bool = True, segments: int = 10,
         flange_every: float = 3.0):
    """带圆角弯头的管道：拐点按 bend 半径倒圆后一次扫掠；直段两端与每 flange_every 米加法兰。"""
    pts = [Vector(q) for q in points]
    bend = bend if bend is not None else radius * 2.5
    path = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, c, b = pts[i - 1], pts[i], pts[i + 1]
        d0, d1 = (c - a), (b - c)
        r = min(bend, d0.length * 0.45, d1.length * 0.45)
        p0, p1 = c - d0.normalized() * r, c + d1.normalized() * r
        for k in range(5):
            s = k / 4
            path.append(p0.lerp(c, s).lerp(c.lerp(p1, s), s))
    path.append(pts[-1])
    ft.sweep(p, path, radius, slot, segments, soft=True)
    if not flanges:
        return
    for a, b in zip(pts[:-1], pts[1:]):
        d = b - a
        if d.length < 0.8:
            continue
        n = max(1, int(d.length / flange_every))
        off = min(bend + 0.08, d.length * 0.45)
        for k in range(n + 1):
            q = a.lerp(b, (off + (d.length - 2 * off) * k / n) / d.length)
            u = d.normalized()
            ft.tube(p, q - u * 0.035, q + u * 0.035, radius * 1.45, slot, segments, soft=False)


def valve(p: Piece, at, direction, radius: float, slot: str):
    """闸阀：阀体 + 阀杆 + 手轮（沿 direction 伸出）。"""
    d = Vector(direction).normalized()
    c = Vector(at)
    ft.lathe(p, [(0.0, -radius * 1.1), (radius * 1.3, -radius * 1.1), (radius * 1.5, 0.0), (radius * 1.3, radius * 1.1), (0.0, radius * 1.1)],
             slot, 10, matrix=Matrix.Translation(c) @ UP.rotation_difference(d).to_matrix().to_4x4(), soft=True)
    stem = c + d * (radius * 3.2)
    ft.tube(p, c, stem, radius * 0.18, slot, 6, soft=False)
    import dressing_kit as dk
    dk.handwheel(p, stem, d, radius * 1.6, slot)


# ---------------------------------------------------------------------------
# 桅杆、百叶、灯、招牌
# ---------------------------------------------------------------------------

def lattice(p: Piece, center, z0: float, z1: float, r0: float, r1: float, slot: str, legs: int = 4, panels: int = 6,
            leg_radius: float = 0.07, brace_radius: float = 0.03, phase: float | None = None):
    """格构桅杆：legs 根主腿自 z0 半径 r0 收分到 z1 半径 r1；每节一道横隔与每面一对交叉斜撑。返回各节 (z, 半径)。"""
    cx, cy = center[0], center[1]
    phase = math.pi / legs if phase is None else phase

    def at(k, z):
        r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        a = phase + 2 * math.pi * k / legs
        return Vector((cx + math.cos(a) * r, cy + math.sin(a) * r, z))

    levels = [z0 + (z1 - z0) * (i / panels) ** 0.92 for i in range(panels + 1)]
    for k in range(legs):
        ft.tube(p, at(k, z0), at(k, z1), leg_radius, slot, 6, soft=False, radius_end=leg_radius * 0.75)
    for i, (za, zb) in enumerate(zip(levels[:-1], levels[1:])):
        for k in range(legs):
            k2 = (k + 1) % legs
            ft.tube(p, at(k, zb), at(k2, zb), brace_radius * 1.1, slot, 5, soft=False)
            ft.tube(p, at(k, za), at(k2, zb), brace_radius, slot, 5, soft=False)
            ft.tube(p, at(k2, za), at(k, zb), brace_radius, slot, 5, soft=False)
    return [(z, r0 + (r1 - r0) * (z - z0) / (z1 - z0)) for z in levels]


def louver(p: Piece, m: Matrix, x: float, z: float, w: float, h: float, slot: str, slat: float = 0.11, depth: float = 0.1):
    """百叶窗（墙面坐标系）：外框 + 斜置叶片，叶片外倾挡雨雪。"""
    for sx in (-1, 1):
        oblock(p, m, (x + sx * (w / 2 - 0.03), 0.0, z), (0.06, depth, h), slot)
    for sz in (-1, 1):
        oblock(p, m, (x, 0.0, z + sz * (h / 2 - 0.03)), (w, depth, 0.06), slot)
    n = max(2, int((h - 0.1) / slat))
    for k in range(n):
        zz = z - h / 2 + 0.08 + (h - 0.16) * (k + 0.5) / n
        mm = m @ Matrix.Translation((x, 0.0, zz)) @ Matrix.Rotation(math.radians(-38), 4, "X")
        oblock(p, mm, (0, 0, 0), (w - 0.1, slat * 1.15, 0.012), slot, facet=True)


def wall_lamp(p: Piece, m: Matrix, x: float, z: float, slot: str, reach: float = 0.45):
    """壁灯（墙面坐标系）：墙座 + 弯臂 + 碟形灯罩 + 玻璃灯泡（夜间点亮）。"""
    oblock(p, m, (x, 0.03, z), (0.16, 0.06, 0.24), slot)
    arm = [m @ Vector((x, 0.05, z)), m @ Vector((x, reach * 0.6, z + 0.12)), m @ Vector((x, reach, z + 0.1))]
    ft.sweep(p, ft.curve(arm, 3), 0.018, slot, 5, soft=True)
    tip = m @ Vector((x, reach, z + 0.06))
    ft.lathe(p, [(0.0, 0.05), (0.05, 0.05), (0.19, -0.06), (0.2, -0.08), (0.0, -0.08)], slot, 10, center=tip, soft=True)
    p.mark_glass(_lathe_faces(p, [(0.0, -0.08), (0.07, -0.1), (0.05, -0.17), (0.0, -0.18)], slot, 8, tip))


def _lathe_faces(p: Piece, profile, slot: str, segments: int, center) -> list:
    before = set(p.bm.faces)
    ft.lathe(p, profile, slot, segments, center=center, soft=True)
    return [f for f in p.bm.faces if f not in before]


def sign_blank(p: Piece, m: Matrix, x: float, z: float, w: float, h: float, board: str, frame: str, standoff: float = 0.08):
    """无字招牌（墙面坐标系）：带框木板 + 两支托架；图形由调用方另加，不写文字。"""
    oblock(p, m, (x, standoff + 0.03, z), (w, 0.05, h), board)
    for sz in (-1, 1):
        oblock(p, m, (x, standoff + 0.06, z + sz * (h / 2 - 0.025)), (w + 0.04, 0.04, 0.05), frame, facet=True)
    for sx in (-1, 1):
        oblock(p, m, (x + sx * (w / 2 - 0.025), standoff + 0.06, z), (0.05, 0.04, h), frame, facet=True)
        oblock(p, m, (x + sx * (w / 2 - 0.2), standoff / 2, z), (0.05, standoff, 0.05), frame, facet=True)


# ---------------------------------------------------------------------------
# 墙面肌理与烟囱
# ---------------------------------------------------------------------------

def clapboard(p: Piece, m: Matrix, x0: float, x1: float, z0: float, z1: float, slot: str, board: float = 0.2,
              lap: float = 0.028, holes=()):
    """搭接板墙（墙面坐标系，贴在 y=0 外）：每块板下缘厚、上缘薄；holes=[(x0, x1, z0, z1)] 处断开。"""
    rows = max(1, int((z1 - z0) / board))
    step = (z1 - z0) / rows
    for i in range(rows):
        za, zb = z0 + i * step, z0 + (i + 1) * step + 0.02
        cuts = sorted((hx0, hx1) for hx0, hx1, hz0, hz1 in holes if hz0 < zb and hz1 > za)
        spans, cursor = [], x0
        for hx0, hx1 in cuts:
            if hx0 > cursor + 0.05:
                spans.append((cursor, hx0))
            cursor = max(cursor, hx1)
        if cursor < x1 - 0.05:
            spans.append((cursor, x1))
        for a, b in spans:
            corners = []
            for zz, thick in ((za, lap), (zb, 0.006)):
                for y in (0.0, thick):
                    for x in (a, b):
                        corners.append(m @ Vector((x, y, zz)))
            faces_hexa(p, [corners[i] for i in (0, 1, 4, 5, 2, 3, 6, 7)], slot, facet=True)


def quoins(p: Piece, corner, along_a, along_b, z0: float, z1: float, slot: str, course: float = 0.34,
           long: float = 0.62, short: float = 0.34, proud: float = 0.035):
    """转角隅石：沿两墙面交替长短的凸出石块（咬槎）；along_a/along_b 为自转角沿两墙离开的方向。"""
    c = Vector((corner[0], corner[1], 0.0))
    da, db = Vector(along_a).normalized(), Vector(along_b).normalized()
    rows = max(1, int((z1 - z0) / course))
    step = (z1 - z0) / rows
    for k in range(rows):
        za = z0 + k * step + 0.012
        h = step - 0.024
        la, lb = (long, short) if k % 2 == 0 else (short, long)
        for d, other, length in ((da, db, la), (db, da, lb)):
            normal = -other
            mm = Matrix(((d.x, normal.x, 0, c.x), (d.y, normal.y, 0, c.y), (0, 0, 1, za), (0, 0, 0, 1)))
            oblock(p, mm, ((length - proud) / 2, proud / 2 - 0.01, h / 2), (length + proud, proud + 0.02, h), slot)


def chimney_hd(p: Piece, x: float, y: float, base_z: float, top_z: float, size: float, slot: str, cap_slot: str,
               pots: int = 1, flashing: str | None = None):
    """砖烟囱：方身 + 两道叠涩出挑 + 压顶板 + 陶土烟囱帽；soot 挂点写入 Piece。"""
    oblock(p, Matrix.Translation((x, y, 0)), (0, 0, (base_z + top_z) / 2), (size, size, top_z - base_z), slot)
    for k, (dz, grow) in enumerate(((-0.55, 0.08), (-0.35, 0.14))):
        oblock(p, Matrix.Translation((x, y, 0)), (0, 0, top_z + dz), (size + grow, size + grow, 0.14), slot)
    oblock(p, Matrix.Translation((x, y, 0)), (0, 0, top_z + 0.05), (size + 0.2, size + 0.2, 0.1), cap_slot)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * size * 0.42
        ft.lathe(p, [(0.0, top_z + 0.1), (0.13, top_z + 0.1), (0.11, top_z + 0.42), (0.14, top_z + 0.5), (0.1, top_z + 0.52),
                     (0.0, top_z + 0.4)], cap_slot, 10, center=(px, y, 0), soft=True)
        p.soot_points.append((px, y, top_z + 0.6))
    if flashing:
        oblock(p, Matrix.Translation((x, y, 0)), (0, 0, base_z + 0.12), (size + 0.12, size + 0.12, 0.06), flashing, facet=True)


def stack(p: Piece, x: float, y: float, z0: float, z1: float, r0: float, r1: float, slot: str, band_slot: str,
          bands: int = 5, segments: int = 18, ladder_side: float | None = None):
    """工业烟囱：收分圆身 + 加固箍 + 外翻帽口 + 可选爬梯与护笼；返回帽口高度。"""
    ft.lathe(p, [(r0 * 1.08, z0), (r0, z0 + 0.3), (r1, z1 - 0.4), (r1 * 1.18, z1 - 0.2), (r1 * 1.18, z1), (r1 * 0.9, z1),
                 (r1 * 0.9, z1 - 0.6)], slot, segments, center=(x, y, 0), soft=True)
    for k in range(bands):
        z = z0 + (z1 - z0) * (k + 1) / (bands + 1)
        r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        ft.lathe(p, [(r - 0.01, z - 0.06), (r + 0.04, z - 0.06), (r + 0.04, z + 0.06), (r - 0.01, z + 0.06)], band_slot, segments,
                 center=(x, y, 0), soft=False, loop=True)
    if ladder_side is not None:
        import dressing_kit as dk
        out = Vector((math.cos(ladder_side), math.sin(ladder_side), 0))
        side = Vector((-out.y, out.x, 0))
        base = Vector((x, y, z0 + 2.4)) + out * (r0 + 0.2)
        top = Vector((x, y, z1 - 0.3)) + out * (r1 + 0.2)
        dk.ladder(p, base, top, side, band_slot, 0.42, 0.32, 0.018)
        z = z0 + 3.0
        while z < z1 - 0.8:
            r = r0 + (r1 - r0) * (z - z0) / (z1 - z0) + 0.2
            c = Vector((x, y, z))
            arc = [c + (out * math.cos(t) + side * math.sin(t)) * 0.5 + out * r for t in (math.radians(a) for a in range(-80, 81, 32))]
            ft.sweep(p, arc, 0.012, band_slot, 4, soft=False)
            z += 0.9
    p.soot_points.append((x, y, z1))
    return z1
