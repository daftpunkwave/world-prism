"""HD 工业院落共享构件（热站、仓库、泵房）：杆件与工字钢、管栏杆、真实波纹的瓦楞铁皮坡面、保温热力管、
压力表、手拉葫芦、托盘、独轮车、煤堆与铁锹、灰桶。

核心职责：把“看得出是怎么造的”工业细节做成可复用的小构件：瓦楞铁皮逐张铺设（相邻张压一个波、沿坡分张上压下、
          个别张略翘或错位以示补修），保温管外包扎带与管托，工字钢截面扫掠，链条与吊钩，院落杂物。
交互契约：几何写入 frontier_kit.Piece（kit_hd.new_piece 创建），槽名由调用方传入；坡面函数沿用 kit_hd_fixtures.slope_frame
          坐标系（x 沿檐、y 沿坡向上、z 为坡面外法线）；Blender 内 −Y 为建筑正面。
约束与禁忌：不写可读文字；随机数由调用方传入固定种子的 random.Random；细小件 facet=True 省面；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_civic2 as c2
import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
import kit_hd_fixtures as fx
from frontier_kit import UP

I4 = Matrix()
# 煤堆/沙堆轮廓：同 dressing_kit.MOUND 但底圈落在地面（不埋入地下，满足 z ≥ 0）。
HEAP = ((0.0, 0.0), (1.0, 0.0), (0.97, 0.05), (0.86, 0.3), (0.66, 0.62), (0.42, 0.86), (0.18, 0.98), (0.0, 1.0))


def at(x: float, y: float, z: float = 0.0, yaw: float = 0.0) -> Matrix:
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z")


def cols(o, x, y, z) -> Matrix:
    o, x, y, z = Vector(o), Vector(x), Vector(y), Vector(z)
    return Matrix(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1)))


def member(p, a, c, w: float, h: float, slot: str, up=(0.0, 0.0, 1.0), facet: bool = True):
    """两点间方截面杆件：w 沿 up×轴向，h 与之正交。"""
    a, c = Vector(a), Vector(c)
    z = (c - a).normalized()
    x = Vector(up).cross(z)
    if x.length < 1e-4:
        x = Vector((1.0, 0.0, 0.0)).cross(z)
    x.normalize()
    return hd.oblock(p, cols((a + c) / 2, x, z.cross(x), z), (0, 0, 0), (w, h, (c - a).length), slot, facet)


def ibeam(p, a, c, depth: float, width: float, slot: str, up=(0.0, 0.0, 1.0), flange: float = 0.022, web: float = 0.014):
    """工字钢：截面高 depth 沿 up 方向、翼缘宽 width。"""
    h, w, tw = depth / 2, width / 2, web / 2
    prof = [(-h, -w), (-h, w), (-h + flange, w), (-h + flange, tw), (h - flange, tw), (h - flange, w), (h, w), (h, -w),
            (h - flange, -w), (h - flange, -tw), (-h + flange, -tw), (-h + flange, -w)]
    ft.sweep(p, [Vector(a), Vector(c)], 1.0, slot, profile=prof, soft=False, normal_hint=Vector(up))


def rail(p, pts, slot: str, height: float = 1.0, post_every: float = 1.2, r: float = 0.022):
    """管栏杆：扶手 + 中横杆 + 立柱（含两端）。"""
    pts = [Vector(q) for q in pts]
    lift = Vector((0, 0, height))
    ft.sweep(p, [q + lift for q in pts], r, slot, 6, soft=True)
    ft.sweep(p, [q + lift * 0.5 for q in pts], r * 0.75, slot, 5, soft=True)
    posts = [pts[0]]
    for a, c in zip(pts[:-1], pts[1:]):
        n = max(1, round((c - a).length / post_every))
        posts += [a.lerp(c, k / n) for k in range(1, n + 1)]
    for q in posts:
        ft.tube(p, q, q + lift, r, slot, 6, soft=False)
        hd.oblock(p, I4, q + Vector((0, 0, 0.01)), (0.1, 0.1, 0.02), slot, facet=True)


# ---------------------------------------------------------------------------
# 瓦楞铁皮
# ---------------------------------------------------------------------------

def wave_profile(width: float, pitch: float = 0.18, depth: float = 0.035, thick: float = 0.012):
    """瓦楞截面（x 横截、z 外法线）：上表面正弦波，下表面为平底（屋内不可见），面数约为双面波纹的一半。"""
    n = max(1, round(width / pitch))
    step = width / n
    top = []
    for i in range(n):
        x = -width / 2 + i * step
        top += [(x + step * k / 4, depth * 0.5 * (1 - math.cos(math.pi * k / 2))) for k in range(4)]
    top.append((width / 2, 0.0))
    return top + [(width / 2, -thick), (-width / 2, -thick)]


def slope_sheets(p, m: Matrix, width: float, length: float, slot: str, rng: random.Random, sheet: float = 0.9,
                 pitch: float = 0.18, depth: float = 0.035, runs: int = 1, lap: float = 0.14, skip=(), lifted=()):
    """坡面坐标系 m 内逐张铺瓦楞铁皮：相邻张压一个波；runs>1 时沿坡分张，上张压下张 lap；
    skip 中的张号留空（由调用方另补天窗/补丁），lifted 中的张号略翘起（风掀/补修）。"""
    count = max(1, math.ceil((width - pitch) / (sheet - pitch)))
    step = (width - sheet) / max(1, count - 1) if count > 1 else 0.0
    prof = wave_profile(sheet, pitch, depth)
    for i in range(count):
        if i in skip:
            continue
        x = -width / 2 + sheet / 2 + step * i if count > 1 else 0.0
        for r in range(runs):
            y0 = length * r / runs - (lap if r else 0.0)
            y1 = length * (r + 1) / runs
            lift = 0.008 * (i % 2) + 0.022 * r
            tilt = math.radians(rng.uniform(1.5, 3.0)) if i in lifted and r == runs - 1 else 0.0
            mm = m @ Matrix.Translation((x + rng.uniform(-0.01, 0.01), y0, lift)) @ Matrix.Rotation(tilt, 4, "X")
            dk.extrude(p, mm, prof, y1 - y0, slot)


def gable_frames(width: float, depth: float, z: float, pitch_deg: float, overhang: float, thickness: float, origin=(0.0, 0.0)):
    """与 kit_architecture.gable_roof（屋脊沿 X）一致的两坡坡面坐标系；返回 [(m, 檐长, 坡长)]（前坡在先）。"""
    ox, oy = origin
    a = math.radians(pitch_deg)
    reach = depth / 2 + overhang
    eave_z = z - overhang * math.tan(a)
    out = []
    for sign in (-1, 1):
        eave = Vector((ox, oy + sign * reach, eave_z))
        up = Vector((0, -sign * math.cos(a), math.sin(a)))
        normal = Vector((1, 0, 0)).cross(up)
        if normal.z < 0:
            normal = -normal
        out.append((fx.slope_frame(eave + normal * thickness, (1, 0, 0), up), width + overhang * 2, reach / math.cos(a)))
    return out


# ---------------------------------------------------------------------------
# 管道与仪表
# ---------------------------------------------------------------------------

def insulated(p, pts, radius: float, slot: str, band_every: float = 1.3, bend: float = 0.42):
    """保温热力管：外包铁皮护壳（圆角弯头）+ 等距扎带，两端法兰。"""
    fx.pipe(p, pts, radius, slot, bend=bend, flanges=False, segments=8)
    vs = [Vector(q) for q in pts]
    for a, c in zip(vs[:-1], vs[1:]):
        d = c - a
        usable = d.length - 2 * min(bend + 0.1, d.length * 0.45)
        if usable < 0.3:
            continue
        n = max(1, int(usable / band_every))
        u = d.normalized()
        for k in range(n + 1):
            q = a + u * (d.length / 2 - usable / 2 + usable * k / n)
            ft.tube(p, q - u * 0.025, q + u * 0.025, radius * 1.08, slot, 8, soft=False)
    for q, nb in ((vs[0], vs[1]), (vs[-1], vs[-2])):
        u = (nb - q).normalized()
        ft.tube(p, q, q + u * 0.06, radius * 1.4, slot, 12, soft=False)


def gauge(p, base, normal, slot: str, stem: float = 0.25, r: float = 0.09, up=(0, 0, 1)):
    """压力表：自 base 沿 up 的引压短管 + 表盘（朝 normal）。"""
    b = Vector(base)
    top = b + Vector(up) * stem
    ft.tube(p, b, top, 0.018, slot, 6, soft=False)
    ft.lathe(p, [(0.0, -0.03), (r, -0.03), (r, 0.02), (r * 0.82, 0.035), (0.0, 0.035)], slot, 10,
             matrix=dk.axis(top + Vector(normal).normalized() * 0.02, normal), soft=False)


def sleeper(p, x: float, y0: float, y1: float, top: float, slot: str, saddle: str | None = None, ys=()):
    """管墩：混凝土条墩 + 每根管下的钢管托。"""
    hd.oblock(p, I4, (x, (y0 + y1) / 2, top / 2), (0.32, abs(y1 - y0), top), slot)
    for y in ys:
        hd.oblock(p, I4, (x, y, top + 0.03), (0.2, 0.3, 0.06), saddle or slot, facet=True)


def chain_hoist(p, top, drop: float, slot: str):
    """手拉葫芦：吊耳 + 葫芦体 + 起重链 + 吊钩；top 为吊点。"""
    t = Vector(top)
    ft.tube(p, t, t - UP * 0.12, 0.02, slot, 5, soft=False)
    ft.lathe(p, [(0.0, -0.42), (0.1, -0.42), (0.13, -0.3), (0.13, -0.18), (0.08, -0.12), (0.0, -0.12)], slot, 8,
             center=t, soft=True)
    hd.oblock(p, I4, t + Vector((0.0, 0.13, -0.27)), (0.05, 0.06, 0.16), slot, facet=True)
    low = t - UP * drop
    ft.tube(p, t - UP * 0.42, low, 0.014, slot, 4, soft=False)
    loop = [t + Vector((0.0, 0.16, -0.3)), t + Vector((0.02, 0.2, -drop * 0.55)), t + Vector((0.0, 0.17, -drop * 0.7))]
    ft.sweep(p, ft.curve(loop, 3), 0.01, slot, 4, soft=False)
    hook = [low, low - UP * 0.1, low + Vector((0.0, 0.06, -0.2)), low + Vector((0.0, 0.12, -0.12)), low + Vector((0.0, 0.11, -0.05))]
    ft.sweep(p, ft.curve(hook, 2), 0.022, slot, 6, soft=True)


# ---------------------------------------------------------------------------
# 院落杂物
# ---------------------------------------------------------------------------

def pallet(p, x: float, y: float, z: float, yaw: float, slot: str):
    """欧式托盘（1.2×0.8）：三根垫木 + 五块面板 + 三块底板。"""
    m = at(x, y, z, yaw)
    for bx in (-0.54, 0.0, 0.54):
        hd.oblock(p, m, (bx, 0, 0.072), (0.1, 0.8, 0.1), slot, facet=True)
    for k in range(5):
        hd.oblock(p, m, (0, -0.34 + 0.17 * k, 0.133), (1.2, 0.12, 0.022), slot, facet=True)
    for by in (-0.34, 0.0, 0.34):
        hd.oblock(p, m, (0, by, 0.011), (1.2, 0.12, 0.022), slot, facet=True)
    return z + 0.144


def pallet_stack(p, x: float, y: float, count: int, yaw: float, slot: str, rng: random.Random, z: float = 0.0):
    for _ in range(count):
        z = pallet(p, x + rng.uniform(-0.04, 0.04), y + rng.uniform(-0.04, 0.04), z, yaw + rng.uniform(-0.06, 0.06), slot)
    return z


def sacks(p, x: float, y: float, z: float, yaw: float, slot: str, rng: random.Random, rows=(3, 2, 1)):
    """袋子垛：逐层错缝、逐层减少。"""
    m = at(x, y, 0, yaw)
    for r, n in enumerate(rows):
        for k in range(n):
            q = m @ Vector(((k - (n - 1) / 2) * 0.5, 0.0, 0.0))
            c2.sandbag(p, q.x, q.y, z + r * 0.15, yaw + math.pi / 2 + rng.uniform(-0.12, 0.12), slot, rng, 0.62, 0.42, 0.17)


def wheelbarrow(p, x: float, y: float, yaw: float, body: str, frame: str):
    """独轮车：斗 + 轮 + 双把手 + 支腿（停放时斗面略前倾）。"""
    m = at(x, y, 0, yaw)
    tray = []
    for z, (lx, ly, ox) in ((0.36, (0.5, 0.38, 0.05)), (0.66, (0.82, 0.62, 0.0))):
        for yy in (-ly / 2, ly / 2):
            for xx in (-lx / 2 + ox, lx / 2 + ox):
                tray.append(m @ Vector((xx, yy, z)))
    dk.hexa(p, tray, body)
    hub = m @ Vector((0.52, 0.0, 0.2))
    side = m.to_3x3() @ Vector((0, 1, 0))
    ft.lathe(p, [(0.0, -0.04), (0.17, -0.045), (0.2, -0.03), (0.2, 0.03), (0.17, 0.045), (0.0, 0.04)], frame, 10,
             matrix=dk.axis(hub, side), soft=True)
    for s in (-1, 1):
        a = m @ Vector((0.52, s * 0.07, 0.2))
        b = m @ Vector((-0.2, s * 0.26, 0.4))
        c = m @ Vector((-0.75, s * 0.28, 0.55))
        ft.sweep(p, [a, b, c], 0.018, frame, 5, soft=True)
        ft.tube(p, m @ Vector((-0.25, s * 0.26, 0.4)), m @ Vector((-0.3, s * 0.27, 0.02)), 0.016, frame, 5, soft=False)


def coal_heap(p, center, rx: float, ry: float, h: float, slot: str, rng: random.Random, lumps: int = 9):
    """煤堆：低矮椭圆丘 + 散落煤块；煤尘由烟熏挂点压暗。"""
    cx, cy = center[0], center[1]
    dk.mound(p, (cx, cy, 0.0), rx, ry, h, slot, rng, yaw=0.0, lumps=0.12, segments=14, profile=HEAP)
    for _ in range(lumps):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(0.75, 1.0)
        s = rng.uniform(0.1, 0.2)
        ft.stone(p, (cx + math.cos(a) * rx * d, cy + math.sin(a) * ry * d, s * 0.58), (s, s * 0.8, s * 0.6), slot, rng,
                 rng.uniform(0, 3), 0.2, 0.1, 0.3, 0.06)
    p.soot_points.append((cx, cy, h))


def shovel(p, foot, top, slot: str, handle: str | None = None):
    """铁锹：锹头 + 木柄 + 握把；foot 为锹头插地点。"""
    f, t = Vector(foot), Vector(top)
    u = (t - f).normalized()
    side = u.cross(UP).normalized() if abs(u.z) < 0.99 else Vector((1, 0, 0))
    hd.oblock(p, cols(f + u * 0.15, side, u.cross(side), u), (0, 0, 0), (0.24, 0.02, 0.3), slot, facet=True)
    ft.tube(p, f + u * 0.28, t, 0.018, handle or slot, 5, soft=False)
    ft.tube(p, t - side * 0.07, t + side * 0.07, 0.016, handle or slot, 5, soft=False)


def bin_box(p, x: float, y: float, yaw: float, slot: str, size=(0.8, 0.55, 0.75)):
    """带盖铁皮灰桶：微收分桶身 + 加强箍 + 半开盖 + 两侧提手。"""
    sx, sy, sz = size
    m = at(x, y, 0, yaw)
    pts = [m @ Vector((xx * k, yy * k, z)) for z, k in ((0.0, 0.9), (sz, 1.0)) for yy in (-sy / 2, sy / 2) for xx in (-sx / 2, sx / 2)]
    dk.hexa(p, pts, slot)
    hd.oblock(p, m, (0, 0, sz * 0.7), (sx * 0.98 + 0.03, sy * 0.98 + 0.03, 0.05), slot, facet=True)
    lid = m @ Matrix.Translation((0, sy / 2, sz + 0.01)) @ Matrix.Rotation(math.radians(-28), 4, "X")
    hd.oblock(p, lid, (0, -sy / 2 - 0.02, 0.015), (sx + 0.06, sy + 0.04, 0.03), slot, facet=True)
    for s in (-1, 1):
        ft.sweep(p, [m @ Vector((s * sx / 2, -0.12, sz * 0.75)), m @ Vector((s * (sx / 2 + 0.07), 0, sz * 0.78)),
                     m @ Vector((s * sx / 2, 0.12, sz * 0.75))], 0.012, slot, 4, soft=False)
    p.soot_points.append(tuple(m @ Vector((0, 0, sz))))
