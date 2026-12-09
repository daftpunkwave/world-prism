"""核心环高精度建筑（医务所、公库食堂、广播站）共享细部构件：槽位临时改写、方梁、回转体取面、帆布框架帐篷、
长椅、担架、气瓶、木箱、木桶、麻袋、晾晒床单、吊灯、号筒喇叭、绝缘子与医疗图形牌。

核心职责：把“有人在用”的生活细节做成可复用的小构件——按开间下垂的帆布帐篷与拉绳、候诊长椅、担架、氧气瓶、
          粮袋与木箱、晾衣绳上的床单、钠灯吊灯、广播号筒与绝缘子；全部写入同一 frontier_kit.Piece，由 kit_hd.finish_hd 收尾。
交互契约：坐标为 Blender 局部（Z 上、−Y 为建筑正面）；yaw 绕 Z；slot 参数直接传材质名（p.wall / p.roof / p.trim）；
          灯罩、帐篷纱窗类面经 Piece.mark_glass 标记（夜间由引擎点亮）；随机数由调用方传入固定种子的 random.Random。
约束与禁忌：不写可读文字（图形牌只用圆盘与十字方块）；细小件用 facet 省面；构件均为闭合体；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random
from contextlib import contextmanager

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

INSULATOR = ((0.0, 0.0), (0.05, 0.0), (0.05, 0.03), (0.11, 0.05), (0.11, 0.08), (0.05, 0.1), (0.05, 0.13), (0.11, 0.15),
             (0.11, 0.18), (0.05, 0.2), (0.05, 0.23), (0.11, 0.25), (0.11, 0.28), (0.05, 0.3), (0.05, 0.34), (0.0, 0.34))


@contextmanager
def slots_as(p: Piece, **mapping):
    """临时改写套件使用的槽（如让 gable_roof 的坡面用 trim 槽），离开时恢复。"""
    saved = {key: getattr(p, key) for key in mapping}
    for key, value in mapping.items():
        setattr(p, key, value)
    try:
        yield p
    finally:
        for key, value in saved.items():
            setattr(p, key, value)


def box(p: Piece, center, size, slot: str, yaw: float = 0.0, facet: bool = False, pitch: float = 0.0, roll: float = 0.0):
    return hd.oblock(p, ft.place(center, yaw, pitch, roll), (0, 0, 0), size, slot, facet)


def beam(p: Piece, a, c, width: float, height: float, slot: str, facet: bool = False, up=(0.0, 0.0, 1.0)):
    """两点之间的方截面构件：width 沿 up×轴向（水平），height 与之正交。"""
    a, c = Vector(a), Vector(c)
    axis = c - a
    z = axis.normalized()
    x = Vector(up).cross(z)
    if x.length < 1e-4:
        x = Vector((1.0, 0.0, 0.0)).cross(z)
    x.normalize()
    y = z.cross(x)
    mid = (a + c) / 2
    m = Matrix(((x.x, y.x, z.x, mid.x), (x.y, y.y, z.y, mid.y), (x.z, y.z, z.z, mid.z), (0.0, 0.0, 0.0, 1.0)))
    return hd.oblock(p, m, (0, 0, 0), (width, height, axis.length), slot, facet)


def facet_small_boxes(p: Piece, thin: float = 0.09, small: float = 0.3) -> int:
    """收尾前调用：把细薄或很小的独立方块（窗框、玻璃、窗台、侧壁薄片、隅石等，最短边 < thin 或最长边 < small）
    标为自带削角（不再倒角），倒角只留给墙垛、梁柱等大块，省下约三成面数。返回处理的方块数。"""
    bm = p.bm
    bm.verts.index_update()
    parent = list(range(len(bm.verts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for e in bm.edges:
        a, b = find(e.verts[0].index), find(e.verts[1].index)
        if a != b:
            parent[a] = b
    groups = {}
    for v in bm.verts:
        groups.setdefault(find(v.index), []).append(v)
    count = 0
    for verts in groups.values():
        if len(verts) != 8:
            continue
        faces = {f for v in verts for f in v.link_faces}
        if len(faces) != 6 or any(f[p.soft] != 0 for f in faces) or len(verts[0].link_edges) != 3:
            continue
        lengths = sorted(e.calc_length() for e in verts[0].link_edges)
        if lengths[0] < thin or lengths[2] < small:
            for f in faces:
                f[p.soft] = ft.FACETED
            count += 1
    return count


def lathe_faces(p: Piece, profile, slot: str, segments: int, **kw) -> list:
    """ft.lathe 并返回新建的面（用于标记玻璃）。"""
    rings = ft.lathe(p, profile, slot, segments, **kw)
    return list({f for ring in rings for v in ring for f in v.link_faces})


def hoop(p: Piece, center, radius: float, slot: str, z: float, width: float = 0.06, proud: float = 0.015, segments: int = 14):
    """贴在回转体表面的箍带（桶箍、罐箍）。"""
    ft.lathe(p, [(radius - 0.01, z - width / 2), (radius + proud, z - width / 2), (radius + proud, z + width / 2),
                 (radius - 0.01, z + width / 2)], slot, segments, center=center, soft=False, loop=True)


# ---------------------------------------------------------------------------
# 灯、图形牌
# ---------------------------------------------------------------------------

def hanging_lamp(p: Piece, x: float, y: float, z_top: float, drop: float, slot: str) -> None:
    """钠灯吊灯：吊杆 + 锥形灯罩 + 玻璃灯泡（标记为玻璃，夜间琥珀光）。"""
    ft.tube(p, (x, y, z_top), (x, y, z_top - drop), 0.014, slot, 5, soft=False)
    z = z_top - drop
    ft.lathe(p, [(0.0, 0.03), (0.07, 0.03), (0.25, -0.13), (0.26, -0.16), (0.0, -0.16)], slot, 12, center=(x, y, z), soft=True)
    p.mark_glass(lathe_faces(p, [(0.0, -0.16), (0.1, -0.18), (0.08, -0.28), (0.0, -0.3)], slot, 8, center=(x, y, z)))


def pictogram(p: Piece, center, yaw: float, radius: float, disc: str, cross: str, depth: float = 0.05) -> None:
    """医疗图形牌：朝局部 −Y 的白色圆盘 + 细边环 + 两条方块组成的简单十字（不用红十字标志）。"""
    m = ft.place(center, yaw) @ Matrix.Rotation(math.pi / 2, 4, "X")
    ft.lathe(p, [(0.0, 0.0), (radius, 0.0), (radius, depth), (0.0, depth)], disc, 24, matrix=m, soft=False)
    ft.lathe(p, [(radius - 0.05, depth - 0.01), (radius + 0.02, depth - 0.01), (radius + 0.02, depth + 0.02),
                 (radius - 0.05, depth + 0.02)], cross, 24, matrix=m, soft=False, loop=True)
    w = ft.place(center, yaw)
    arm, bar = radius * 1.22, radius * 0.36
    hd.oblock(p, w, (0, -depth - 0.012, 0), (arm, 0.03, bar), cross, facet=True)
    hd.oblock(p, w, (0, -depth - 0.012, 0), (bar, 0.03, arm), cross, facet=True)


# ---------------------------------------------------------------------------
# 器物
# ---------------------------------------------------------------------------

def bench(p: Piece, base, yaw: float, length: float, slot: str, back: bool = True) -> None:
    """候诊长椅：三条座板、两组侧架、低位拉杆，可带两条靠背板；座面朝局部 −Y。"""
    m = ft.place(base, yaw)
    for k in range(3):
        hd.oblock(p, m, (0, -0.14 + k * 0.14, 0.45), (length, 0.12, 0.045), slot, facet=True)
    for sx in (-1, 1):
        x = sx * (length / 2 - 0.18)
        hd.oblock(p, m, (x, -0.16, 0.22), (0.05, 0.05, 0.44), slot, facet=True)
        hd.oblock(p, m, (x, 0.0, 0.4), (0.05, 0.44, 0.05), slot, facet=True)
        hd.oblock(p, m, (x, 0.17, 0.48 if back else 0.22), (0.05, 0.05, 0.96 if back else 0.44), slot, facet=True)
    hd.oblock(p, m, (0, 0.0, 0.12), (length - 0.36, 0.04, 0.04), slot, facet=True)
    if back:
        for z in (0.72, 0.88):
            hd.oblock(p, m, (0, 0.2, z), (length, 0.03, 0.11), slot, facet=True)


def stretcher(p: Piece, center, yaw: float, pole: str, cloth: str, length: float = 2.1, width: float = 0.56) -> None:
    """担架：两根长杆 + 帆布床面 + 两道撑杆 + 四只支脚；center 为杆中线高度。"""
    m = ft.place(center, yaw)
    for s in (-1, 1):
        ft.tube(p, m @ Vector((-length / 2, s * width / 2, 0)), m @ Vector((length / 2, s * width / 2, 0)), 0.022, pole, 6, soft=False)
        for e in (-1, 1):
            hd.oblock(p, m, (e * (length / 2 - 0.38), s * width / 2, -0.06), (0.03, 0.03, 0.12), pole, facet=True)
    hd.oblock(p, m, (0, 0, -0.012), (length - 0.56, width - 0.02, 0.018), cloth, facet=True)
    for e in (-1, 1):
        ft.tube(p, m @ Vector((e * (length / 2 - 0.26), -width / 2, -0.02)), m @ Vector((e * (length / 2 - 0.26), width / 2, -0.02)),
                0.014, pole, 5, soft=False)


def gas_cylinder(p: Piece, base, slot: str, radius: float = 0.11, height: float = 1.4, yaw: float = 0.0, pitch: float = 0.0) -> None:
    """气瓶：圆底瓶身、肩部收口、瓶阀与护帽；pitch 可让它斜靠。"""
    r, h = radius, height
    prof = [(0.0, 0.0), (r * 0.85, 0.0), (r, 0.04), (r, h - 0.2), (r * 0.78, h - 0.08), (r * 0.34, h - 0.02), (r * 0.34, h + 0.03),
            (r * 0.5, h + 0.05), (r * 0.5, h + 0.16), (r * 0.36, h + 0.2), (0.0, h + 0.2)]
    ft.lathe(p, prof, slot, 10, matrix=ft.place(base, yaw, pitch), soft=True)


def crate(p: Piece, base, size, yaw: float, slot: str) -> None:
    """货箱：倒角箱体 + 上下两道外箍板。base 为底面中心。"""
    sx, sy, sz = size
    m = ft.place((base[0], base[1], base[2] + sz / 2), yaw)
    hd.oblock(p, m, (0, 0, 0), (sx, sy, sz), slot)
    for dz in (-sz / 2 + 0.07, sz / 2 - 0.07):
        hd.oblock(p, m, (0, 0, dz), (sx + 0.03, sy + 0.03, 0.07), slot, facet=True)
    for dx in (-sx / 2 + 0.05, sx / 2 - 0.05):
        hd.oblock(p, m, (dx, 0, 0), (0.07, sy + 0.03, sz - 0.1), slot, facet=True)


def barrel(p: Piece, base, radius: float, height: float, slot: str, hoop_slot: str | None = None) -> None:
    """鼓腹桶：回转桶身 + 两道桶箍。"""
    r, h = radius, height
    ft.lathe(p, [(0.0, 0.0), (r * 0.86, 0.0), (r * 0.96, h * 0.25), (r, h * 0.5), (r * 0.96, h * 0.75), (r * 0.86, h),
                 (r * 0.8, h - 0.02), (0.0, h - 0.02)], slot, 12, center=base, soft=True)
    for t in (0.14, 0.86):
        hoop(p, base, r * (0.86 + 0.14 * math.sin(math.pi * t)), hoop_slot or slot, h * t, 0.05, 0.012, 12)


def sack(p: Piece, base, slot: str, rng: random.Random, height: float = 0.66, radius: float = 0.27, yaw: float = 0.0) -> None:
    """立放粮袋：鼓腹袋身、扎口与翻出的袋角，表面带随机鼓包。"""
    h, r = height * rng.uniform(0.9, 1.08), radius * rng.uniform(0.92, 1.06)
    ph = [rng.uniform(0, 2 * math.pi) for _ in range(2)]
    prof = [(0.0, 0.0), (r * 0.84, 0.0), (r, h * 0.08), (r * 1.06, h * 0.4), (r * 1.02, h * 0.68), (r * 0.86, h * 0.8),
            (r * 0.5, h * 0.88), (r * 0.24, h * 0.92), (r * 0.42, h * 0.98), (r * 0.3, h), (0.0, h * 0.99)]

    def warp(a, i, rr, zz):
        return rr * (1 + 0.13 * math.cos(2 * a) + 0.07 * math.sin(3 * a + ph[0]) + 0.05 * math.sin(5 * a + ph[1])), zz

    ft.lathe(p, prof, slot, 9, matrix=ft.place(base, yaw, rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)), warp=warp)


def sack_lying(p: Piece, center, yaw: float, slot: str, rng: random.Random, size=(0.82, 0.46, 0.26)) -> None:
    dk.sandbag(p, center, yaw + rng.uniform(-0.12, 0.12), slot, size, rng.uniform(-0.05, 0.05), rng.uniform(-0.06, 0.06))


def hung_sheet(p: Piece, a, b, drop: float, slot: str, rng: random.Random, cols: int = 5, rows: int = 4, sway: float = 0.07) -> None:
    """晾衣绳上的床单：上缘贴绳、下缘随风轻摆、两侧略内收。"""
    a, b = Vector(a), Vector(b)
    side = (b - a).cross(UP).normalized()
    ph = rng.uniform(0, 2 * math.pi)
    grid = []
    for r in range(rows):
        t = r / (rows - 1)
        row = []
        for c in range(cols):
            u = c / (cols - 1)
            q = a.lerp(b, 0.5 + (u - 0.5) * (1 - 0.06 * t)) - UP * drop * t * (1 + 0.04 * math.sin(u * 7 + ph))
            row.append(q + side * sway * t * math.sin(u * math.pi * 2 + ph))
        grid.append(row)
    ft.panel(p, grid, 0.012, slot)


def rail(p: Piece, points, slot: str, height: float = 1.0, post_every: float = 1.2, radius: float = 0.022, mid: bool = True) -> None:
    """钢管栏杆：扶手 + 中横杆 + 立柱（折线各段等分，转角共用一根立柱）；点可带高度（坡道）。"""
    pts = [Vector(q) for q in points]
    lift = UP * height
    for i, (a, c) in enumerate(zip(pts[:-1], pts[1:])):
        ft.tube(p, a + lift, c + lift, radius * 1.3, slot, 6, soft=False)
        if mid:
            ft.tube(p, a + lift * 0.5, c + lift * 0.5, radius, slot, 5, soft=False)
        n = max(1, round((c - a).length / post_every))
        for k in range(0 if i == 0 else 1, n + 1):
            q = a.lerp(c, k / n)
            ft.tube(p, q, q + lift, radius, slot, 5, soft=False)


def corrugated_roof(p: Piece, m: Matrix, width: float, length: float, slot: str, rng: random.Random, sheet: float = 0.9,
                    courses: int = 1, lift: float = 0.016, patches=()) -> None:
    """在坡面坐标系 m（x 沿檐、y 沿坡向上、z 法线）上铺真实瓦楞铁皮：逐张略斜、搭接一个波、上下两排时上排压下排；
    patches=[(x, y, w, l)] 处再压一张新补的短板。"""
    count = max(1, round(width / (sheet - 0.1)))
    step = width / count
    course_len = length / courses
    for c in range(courses):
        y0 = c * course_len - (0.15 if c else 0.0)
        for k in range(count):
            x = -width / 2 + step * (k + 0.5)
            ln = course_len + (0.15 if c else 0.0) + rng.uniform(-0.04, 0.06)
            mm = m @ Matrix.Translation((x, y0 - rng.uniform(0.0, 0.05), lift + 0.012 * c + 0.004 * (k % 2))) @ Matrix.Rotation(
                rng.uniform(-0.008, 0.008), 4, "Z")
            dk.sheet(p, mm, sheet, ln, slot, 0.2, 0.03, 0.01)
    for x, y, w, ln in patches:
        dk.sheet(p, m @ Matrix.Translation((x, y, lift + 0.035 + 0.012 * courses)) @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "Z"),
                 w, ln, slot, 0.2, 0.03, 0.01)


def bollard(p: Piece, base, concrete: str, band: str) -> None:
    x, y, z = base
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.15, 0.7), (0.12, 0.82), (0.0, 0.86)], concrete, 10, center=(x, y, z), soft=True)
    hoop(p, (x, y, z), 0.152, band, 0.58, 0.1, 0.012, 10)


# ---------------------------------------------------------------------------
# 帆布帐篷
# ---------------------------------------------------------------------------

def tent(p: Piece, cx: float, y0: float, y1: float, half: float, wall_h: float, ridge_h: float, cloth: str, frame: str,
         bays: int, door=None, windows=(), guy_sides=(1,), guy_reach: float = 0.9, sag: float = 0.13, stove_y: float | None = None,
         fly=None):
    """框架帐篷：屋脊沿 Y（y0 为正面山墙）；帆布在开间之间下垂，立柱半露于墙面；door=(半宽, 高) 开在正面山墙并带卷起门帘；
    windows=[(side, y_lo, y_hi)] 为侧墙卷帘窗洞（纱窗面标记为玻璃）；guy_sides 给出有拉绳的一侧（±1）；
    fly=(外伸, 宽, 内高, 外高) 在门前张一片带两根撑杆与拉绳的门廊天幕；stove_y 给出时在 +X 坡面穿出铁皮炉管。
    返回炉管口坐标（或 None）。"""
    n = bays * 4
    cols = [y0 + (y1 - y0) * k / n for k in range(n + 1)]
    bay_len = (y1 - y0) / bays

    def bow(y):
        return math.sin(math.pi * (((y - y0) / bay_len) % 1.0))

    def top(x):
        return wall_h + (ridge_h - wall_h) * max(0.0, 1 - abs(x - cx) / half)

    over = 0.16
    slope = (ridge_h - wall_h) / half
    ez = wall_h - over * slope
    for side in (-1, 1):
        ex = cx + side * (half + over)
        ys = cols if side > 0 else cols[::-1]
        grid = []
        for r in range(5):
            s = r / 4
            x, z = ex + (cx - ex) * s, ez + (ridge_h + 0.03 - ez) * s
            grid.append([(x, y, z - sag * bow(y) * math.sin(math.pi * s)) for y in ys])
        ft.panel(p, grid, 0.03, cloth)
        hd.oblock(p, Matrix.Translation((ex - side * 0.01, (y0 + y1) / 2, ez - 0.1)), (0, 0, 0), (0.02, y1 - y0 + 0.04, 0.2), cloth, facet=True)
        x = cx + side * half
        zs = (0.04, 0.85, 1.55, wall_h)
        grid = [[(x - side * sag * 0.6 * bow(y) * math.sin(math.pi * z / wall_h), y, z) for y in ys] for z in zs]
        wins = [(lo, hi) for s, lo, hi in windows if s == side]

        def skip(r, c, ys=ys, wins=wins):
            yc = (ys[c] + ys[c + 1]) / 2
            return r == 1 and any(lo < yc < hi for lo, hi in wins)

        ft.panel(p, grid, 0.03, cloth, skip=skip)
        for lo, hi in wins:
            ft.tube(p, (x + side * 0.07, lo - 0.05, 1.63), (x + side * 0.07, hi + 0.05, 1.63), 0.075, cloth, 8)
            for yy in (lo + 0.12, hi - 0.12):
                hd.oblock(p, Matrix.Translation((x + side * 0.1, yy, 1.6)), (0, 0, 0), (0.03, 0.04, 0.24), frame, facet=True)
            p.mark_glass(hd.oblock(p, Matrix.Translation((x - side * 0.1, (lo + hi) / 2, 1.2)), (0, 0, 0), (0.01, hi - lo, 0.7), cloth, facet=True))
    for end, y in ((0, y0), (1, y1)):
        xs = [cx - half + 2 * half * k / 8 for k in range(9)]
        dh = door[0] if door and end == 0 else None
        fr = [0.012, 0.3, 0.5, 0.68, 0.84, 1.0]
        if dh:
            xs = sorted(set([round(x, 4) for x in xs] + [round(cx - dh, 4), round(cx + dh, 4)]))
            fr = sorted(set(fr + [round(door[1] / top(cx + dh * 0.5), 4)]))
        if end == 1:
            xs = xs[::-1]
        inward = 1 if end == 0 else -1
        grid = [[(x, y + inward * 0.05 * math.sin(math.pi * (x - cx + half) / (2 * half)) * math.sin(math.pi * f), top(x) * f) for x in xs]
                for f in fr]

        def skip(r, c, xs=xs, fr=fr, dh=dh):
            if not dh:
                return False
            xc = (xs[c] + xs[c + 1]) / 2
            return abs(xc - cx) < dh and (fr[r] + fr[r + 1]) / 2 * top(xc) < door[1]

        ft.panel(p, grid, 0.03, cloth, skip=skip)
        ft.tube(p, (cx, y, ridge_h - 0.2), (cx, y, ridge_h + 0.42), 0.035, frame, 6, soft=False)
        ft.lathe(p, [(0.0, 0.0), (0.06, 0.03), (0.06, 0.08), (0.0, 0.11)], frame, 8, center=(cx, y, ridge_h + 0.4), soft=True)
        if end == 1 or not fly:
            far = y0 - guy_reach * 1.2 if end == 0 else y1 + guy_reach * 1.2
            ft.rope(p, (cx, y, ridge_h + 0.3), (cx, far, 0.08), cloth, 0.012, 0.06, 6, 4)
            box(p, (cx, far, 0.16), (0.05, 0.05, 0.3), frame, facet=True, pitch=0.0, roll=0.35 * (1 if end == 0 else -1))
    if fly:
        depth, fw, zin, zout = fly
        xs = [cx - fw / 2 + fw * k / 6 for k in range(7)]
        grid = [[(x, y0 - depth * t, zin + (zout - zin) * t - 0.1 * math.sin(math.pi * (x - xs[0]) / fw) * math.sin(math.pi * t)) for x in xs]
                for t in (k / 3 for k in range(4))]
        ft.panel(p, grid, 0.025, cloth)
        hd.oblock(p, Matrix.Translation((cx, y0 - depth - 0.01, zout - 0.1)), (0, 0, 0), (fw + 0.04, 0.02, 0.2), cloth, facet=True)
        for s in (-1, 1):
            px, py = cx + s * fw / 2, y0 - depth
            ft.tube(p, (px, py, 0.0), (px, py, zout + 0.18), 0.035, frame, 6, soft=False)
            stake = (px + s * 0.35, py - 0.75, 0.16)
            ft.rope(p, (px, py, zout + 0.12), (stake[0], stake[1], 0.08), cloth, 0.011, 0.04, 6, 4)
            box(p, stake, (0.05, 0.05, 0.3), frame, facet=True, roll=0.35)
    if door:
        dh, door_h = door
        for s in (-1, 1):
            ft.tube(p, (cx + s * dh, y0 - 0.03, 0.0), (cx + s * dh, y0 - 0.03, door_h), 0.035, frame, 6, soft=False)
            ft.tube(p, (cx + s * (dh + 0.1), y0 - 0.08, 0.3), (cx + s * (dh + 0.08), y0 - 0.08, door_h + 0.05), 0.08, cloth, 8)
        ft.tube(p, (cx - dh - 0.05, y0 - 0.1, door_h + 0.18), (cx + dh + 0.05, y0 - 0.1, door_h + 0.18), 0.07, cloth, 8)
    for k in range(bays + 1):
        y = y0 + bay_len * k
        for side in (-1, 1):
            x = cx + side * half
            ft.tube(p, (x, y, 0.0), (x, y, wall_h + 0.02), 0.04, frame, 6, soft=False)
            beam(p, (cx + side * (half + over), y, ez + 0.035), (cx, y, ridge_h + 0.065), 0.09, 0.016, cloth, facet=True)
            if side in guy_sides:
                stake = (x + side * guy_reach, y, 0.1)
                ft.rope(p, (x + side * (over - 0.02), y, ez + 0.03), stake, cloth, 0.011, 0.05, 6, 4)
                box(p, (stake[0], stake[1], 0.16), (0.05, 0.05, 0.3), frame, facet=True, pitch=0.35 * side)
    box(p, (cx, (y0 + y1) / 2, 0.015), (2 * half, y1 - y0, 0.03), cloth, facet=True)
    if stove_y is None:
        return None
    s = 0.45
    sx, sz = cx + half * (1 - s), wall_h + (ridge_h - wall_h) * s
    tip = (sx, stove_y, ridge_h + 0.9)
    ft.tube(p, (sx, stove_y, 1.2), tip, 0.075, frame, 10, soft=True)
    ft.lathe(p, [(0.0, -0.06), (0.2, -0.06), (0.2, 0.0), (0.0, 0.0)], frame, 10, center=(sx, stove_y, sz + 0.02), soft=False)
    ft.lathe(p, [(0.0, 0.0), (0.24, 0.0), (0.0, 0.16)], frame, 10, center=(sx, stove_y, tip[2] + 0.12), soft=False)
    for k in range(3):
        a = 2 * math.pi * k / 3
        ft.tube(p, (sx + math.cos(a) * 0.07, stove_y + math.sin(a) * 0.07, tip[2] - 0.02),
                (sx + math.cos(a) * 0.18, stove_y + math.sin(a) * 0.18, tip[2] + 0.13), 0.012, frame, 4, soft=False)
    p.soot_points.append(tip)
    return tip


# ---------------------------------------------------------------------------
# 广播与电工件
# ---------------------------------------------------------------------------

def horn(p: Piece, at, direction, slot: str, length: float = 0.9, mouth: float = 0.36, bracket_to=None) -> None:
    """号筒喇叭：后部驱动头 + 渐开号筒 + 内凹喇叭口；bracket_to 给出时用方钢托架连到安装点。"""
    m = dk.axis(at, direction)
    L, R = length, mouth
    prof = [(0.0, -0.3), (0.1, -0.3), (0.13, -0.25), (0.13, -0.1), (0.06, -0.06), (0.05, 0.0), (0.065, L * 0.35),
            (0.12, L * 0.65), (R * 0.72, L * 0.88), (R, L), (R - 0.025, L), (R * 0.5, L * 0.8), (0.06, L * 0.45), (0.0, L * 0.42)]
    ft.lathe(p, prof, slot, 12, matrix=m, soft=True)
    if bracket_to is not None:
        beam(p, m @ Vector((0, 0, 0.1)), Vector(bracket_to), 0.05, 0.05, slot, facet=True)


def insulator(p: Piece, base, slot: str, scale: float = 1.0, direction=(0.0, 0.0, 1.0)) -> Vector:
    """三裙绝缘子；返回顶端点。"""
    m = dk.axis(base, direction) @ Matrix.Scale(scale, 4)
    ft.lathe(p, INSULATOR, slot, 8, matrix=m, soft=True)
    return m @ Vector((0, 0, 0.34))
