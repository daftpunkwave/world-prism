"""外环/边环生产建筑（第二批）的共享硬表面构件：材质登记、玻璃/灯罩标记收尾、瓦楞板阵与瓦楞墙、型钢、法兰管、钠灯、护栏、
敞口斗、窄轨与矿车。

核心职责：在 frontier_kit.Piece / dressing_kit 之上补齐城建生产建筑常用的构件，供 buildings_works2*.py 的七类建筑复用。
交互契约：materials() 登记 mat.bld.<id>.<slot>（≤ 4 槽，只引用 material-bindings.json 已有的表面族）；piece() 建 Piece；
          done() 在 frontier_finish.finish 之后补写玻璃标记 Mask.B=1（窗与钠灯罩夜间发琥珀光），返回 (对象, 挂点)。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；板材与型钢均为闭合体；不改动 kit_architecture、dressing_kit、
          frontier_* 的既有行为；不写可读文字。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
from frontier_finish import finish
from frontier_kit import FACETED, UP, Piece, place

CONE = ((0.0, -0.25), (1.0, -0.25), (0.96, 0.05), (0.78, 0.26), (0.56, 0.52), (0.34, 0.76), (0.14, 0.94), (0.0, 1.0))
RAIL = [(0.0, -0.032), (0.0, 0.032), (0.012, 0.032), (0.012, 0.007), (0.058, 0.007), (0.058, 0.02), (0.075, 0.02),
        (0.075, -0.02), (0.058, -0.02), (0.058, -0.007), (0.012, -0.007), (0.012, -0.032)]


# ---------------------------------------------------------------------------
# 材质、Piece 与收尾
# ---------------------------------------------------------------------------

def materials(asset: str, specs) -> list:
    """specs 为 [(slot, (surface, tint, uvMeters[, metallic[, 额外参数]]))]，最多 4 项；返回材质名列表（顺序同 specs）。"""
    names = []
    for slot, (surface, tint, meters, *rest) in specs:
        names.append(ft.bind(asset, slot, surface, tint, meters, rest[0] if rest else None, **(rest[1] if len(rest) > 1 else {})))
    return names


def piece(asset: str, names, name: str | None = None) -> Piece:
    return Piece(name or f"bld.{asset}.t1.lod0", names[0], names[1], names[2], glow=names[3] if len(names) > 3 else None)


def done(p: Piece, ground_z: float = 0.0, rust_height: float = 1.8, bevel: float = 0.015):
    """frontier_finish.finish 之后补写玻璃标记（B 通道），让窗与钠灯罩在夜里亮起。"""
    layer = p.bm.faces.layers.int.get(kit.GLASS_LAYER)
    glass = [f.calc_center_median().copy() for f in p.bm.faces if f[layer] == 1]
    obj, sockets = finish(p, bevel_width=bevel, ground_z=ground_z, rust_height=rust_height)
    if glass:
        kit.paint_building_masks(obj, glass, p.soot_points, ground_z, rust_height)
    return obj, sockets


def glassy(p: Piece, build) -> None:
    """把 build() 新建的全部面标成玻璃（不倒角）。"""
    p.bm.faces.ensure_lookup_table()
    start = len(p.bm.faces)
    build()
    p.bm.faces.ensure_lookup_table()
    faces = [p.bm.faces[i] for i in range(start, len(p.bm.faces))]
    for f in faces:
        f[p.soft] = FACETED
    p.mark_glass(faces)


def pane(p: Piece, matrix: Matrix, size, slot: str) -> None:
    glassy(p, lambda: p.builder.oriented_box(matrix, size, slot))


# ---------------------------------------------------------------------------
# 板材与型钢
# ---------------------------------------------------------------------------

def sheets(p: Piece, origin, u, v, width: float, spans, slot: str, rng: random.Random, sheet: float = 0.92,
           pitch: float = 0.24, depth: float = 0.032, wave: str = "trapezoid", lift: float = 0.0, tilt: float = 0.008):
    """瓦楞板阵：沿 u 铺满 width，第 i 列板沿 v 覆盖 spans(t) 给出的 [(v0, v1)]（t 为列中心距起点的距离）；
    板面外法线 = u × v；相邻板交替外移 12mm 搭接，带微小歪斜。"""
    o, u, v = Vector(origin), Vector(u).normalized(), Vector(v).normalized()
    n = max(1, round(width / sheet))
    w = width / n
    out = u.cross(v)
    for i in range(n):
        t = (i + 0.5) * w
        for v0, v1 in spans(t):
            if v1 - v0 < 0.05:
                continue
            base = o + u * t + v * v0 + out * (lift + 0.012 * (i % 2))
            m = dk.frame3(base, u, v) @ Matrix.Rotation(rng.uniform(-tilt, tilt), 4, "Z")
            dk.sheet(p, m, w + 0.05, v1 - v0, slot, pitch, depth, 0.008, wave)


def clad_wall(p: Piece, a, b, base: float, top, holes, slot: str, rng: random.Random, sheet: float = 0.9):
    """竖向瓦楞墙 a→b（外法线 along × UP）：板底 base、板顶 top(点)；holes=[(c0, c1, z0, z1)] 为沿墙距离与高度，
    在洞口边界处断开板列，保证洞口框与板缝对齐。"""
    a, b = Vector(a), Vector(b)
    along = (b - a).normalized()
    cuts = sorted(holes)
    marks = [0.0] + [v for c0, c1, _, _ in cuts for v in (c0, c1)] + [(b - a).length]
    for s0, s1 in zip(marks[:-1], marks[1:]):
        hole = next((h for h in cuts if abs(h[0] - s0) < 1e-6 and abs(h[1] - s1) < 1e-6), None)

        def spans(t, s0=s0, hole=hole):
            hi = top(a + along * (s0 + t))
            if hole is None:
                return [(base, hi)]
            return ([(base, hole[2])] if hole[2] > base + 0.05 else []) + [(hole[3], hi)]

        sheets(p, a + along * s0, along, UP, s1 - s0, spans, slot, rng, sheet)


def roof_sheets(p: Piece, high_a, high_b, low_mid, slot: str, rng: random.Random, sheet: float = 0.95):
    """坡屋面瓦楞板：自高边 high_a→high_b 顺坡铺向 low_mid 所在的低边；板面法线自动朝上。"""
    a, b, c = Vector(high_a), Vector(high_b), Vector(low_mid)
    width = (b - a).length
    u = (b - a).normalized()
    down = c - (a + b) / 2
    v = (down - u * down.dot(u))
    length = v.length
    v.normalize()
    if u.cross(v).z < 0:
        a, u = b, -u
    sheets(p, a, u, v, width, lambda t: [(0.0, length)], slot, rng, sheet, 0.2, 0.03, "sine")


def ibeam(p: Piece, a, b, slot: str, depth: float = 0.3, width: float = 0.18, web: float = 0.014, flange: float = 0.02, hint=None):
    """工字钢：腹板高 depth 沿 hint（缺省取竖直/水平中较合适者），翼缘宽 width。"""
    h, w, t, f = depth / 2, width / 2, web / 2, flange
    prof = [(-h, -w), (-h, w), (-h + f, w), (-h + f, t), (h - f, t), (h - f, w), (h, w), (h, -w), (h - f, -w), (h - f, -t),
            (-h + f, -t), (-h + f, -w)]
    dk.member(p, (Vector(a), Vector(b)), slot, prof, hint)


def angle(p: Piece, a, b, slot: str, size: float = 0.08, hint=None):
    dk.member(p, (Vector(a), Vector(b)), slot, dk.angle_profile(size, size * 0.14, (-0.7071, 0.7071), (-0.7071, -0.7071)), hint)


def flange_pipe(p: Piece, points, radius: float, slot: str, flange_every: float = 2.2, segments: int = 10):
    """带法兰与弯头的管线（折线，转角处加球形弯头）。"""
    pts = [Vector(q) for q in points]
    for a, b in zip(pts[:-1], pts[1:]):
        ft.tube(p, a, b, radius, slot, segments)
        d = (b - a).normalized()
        steps = max(1, int((b - a).length / flange_every))
        for s in range(1, steps):
            c = a.lerp(b, s / steps)
            ft.tube(p, c - d * 0.03, c + d * 0.03, radius * 1.45, slot, segments, soft=False)
    for q in pts[1:-1]:
        ft.lathe(p, [(0.0, -radius * 1.1), (radius * 0.8, -radius * 1.05), (radius * 1.12, 0.0), (radius * 0.8, radius * 1.05),
                     (0.0, radius * 1.1)], slot, segments, center=q)


def lamp(p: Piece, at, housing: str, direction=(0, 0, -1), size: float = 0.8, arm=None) -> None:
    """钠灯：扁锥灯罩 + 玻璃灯碗（Mask.B，夜里发琥珀光）；arm 给出时从该点拉一根灯臂到灯头。"""
    m = dk.axis(at, -Vector(direction))
    s = size
    ft.lathe(p, [(0.0, 0.0), (0.3 * s, 0.0), (0.33 * s, 0.05 * s), (0.18 * s, 0.2 * s), (0.06 * s, 0.26 * s), (0.0, 0.27 * s)],
             housing, 10, matrix=m, soft=False)
    glassy(p, lambda: ft.lathe(p, [(0.0, -0.08 * s), (0.15 * s, -0.06 * s), (0.22 * s, -0.01 * s), (0.22 * s, 0.01 * s), (0.0, 0.01 * s)],
                               housing, 10, matrix=m))
    if arm is not None:
        top = Vector(at) - Vector(direction).normalized() * 0.26 * s
        ft.sweep(p, ft.curve([Vector(arm), Vector(arm).lerp(top, 0.6) + UP * 0.25, top], 3), 0.03, housing, 6)


def railing(p: Piece, points, slot: str, height: float = 1.0, post_every: float = 1.2, radius: float = 0.022):
    pts = [Vector(q) for q in points]
    for a, b in zip(pts[:-1], pts[1:]):
        ft.tube(p, a + UP * height, b + UP * height, radius, slot, 6)
        ft.tube(p, a + UP * height * 0.5, b + UP * height * 0.5, radius * 0.8, slot, 5)
        steps = max(1, round((b - a).length / post_every))
        for s in range(steps + (1 if b is pts[-1] else 0)):
            q = a.lerp(b, s / steps)
            ft.tube(p, q, q + UP * height, radius, slot, 6)


def heap(p: Piece, center, rx: float, ry: float, height: float, slot: str, rng: random.Random, yaw: float = 0.0,
         chunks: int = 0, chunk=(0.1, 0.3), segments: int = 20, lumps: float = 0.12):
    """料堆（煤、碎石、骨料）：近休止角的锥丘 + 落在坡面上的散块（块体半埋，避免悬空）。"""
    c = Vector(center)
    dk.mound(p, c, rx, ry, height, slot, rng, yaw, lumps, segments, CONE)
    rot = Matrix.Rotation(yaw, 3, "Z")
    for _ in range(chunks):
        a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random()) * 0.92
        z = next(z0 + (z1 - z0) * (r - r0) / (r1 - r0) for (r0, z0), (r1, z1) in zip(CONE[1:], CONE[2:]) if r1 <= r <= r0)
        s = rng.uniform(*chunk)
        q = c + rot @ Vector((math.cos(a) * r * rx, math.sin(a) * r * ry, max(z, 0.0) * height * (1 - lumps * 0.5) - s * 0.15))
        ft.stone(p, q, (s * rng.uniform(1.0, 1.6), s * rng.uniform(0.7, 1.1), s * rng.uniform(0.45, 0.8)), slot, rng,
                 rng.uniform(0, math.pi), rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0.3, 0.06)


def tray(p: Piece, m: Matrix, bottom, top, z0: float, z1: float, t: float, slot: str) -> None:
    """敞口斗（矿车斗、料斗、分拣箱）：底板 + 四块外撇侧板，局部原点在底面中心。"""
    (bx, by), (tx, ty) = bottom, top
    for s in (-1, 1):
        cx, cy = [], []
        for wx, wy, z in ((bx, by, z0), (tx, ty, z1)):
            xa, xb = sorted((s * wx / 2, s * (wx / 2 - t)))
            ya, yb = sorted((s * wy / 2, s * (wy / 2 - t)))
            for y in (-wy / 2, wy / 2):
                cx += [m @ Vector((xa, y, z)), m @ Vector((xb, y, z))]
            for y in (ya, yb):
                cy += [m @ Vector((-wx / 2 + t, y, z)), m @ Vector((wx / 2 - t, y, z))]
        dk.hexa(p, cx, slot)
        dk.hexa(p, cy, slot)
    dk.block(p, m @ Matrix.Translation((0, 0, z0 + t / 2)), (bx - 2 * t, by - 2 * t, t), slot)


def track(p: Piece, path, rail: str, sleeper: str, gauge: float = 0.6, spacing: float = 0.62, rng=None, length: float = 1.05):
    """窄轨：两根工字轨沿 path 扫掠 + 等距枕木；返回 (点, 切线) 列表供摆车。"""
    pts, ts, _, _ = ft.frames([Vector(q) for q in path], UP)
    for side in (-1, 1):
        rail_pts = [q + t.cross(UP).normalized() * side * gauge / 2 + UP * 0.1 for q, t in zip(pts, ts)]
        dk.member(p, rail_pts, rail, RAIL, UP)
    total = sum((b - a).length for a, b in zip(pts[:-1], pts[1:]))
    s, run, i = spacing / 2, 0.0, 0
    while s < total and i < len(pts) - 1:
        seg = (pts[i + 1] - pts[i]).length
        if s > run + seg:
            run += seg
            i += 1
            continue
        q = pts[i].lerp(pts[i + 1], (s - run) / seg)
        t = (pts[i + 1] - pts[i]).normalized()
        jitter = rng.uniform(-0.05, 0.05) if rng else 0.0
        dk.plank(p, q + UP * 0.05, (0.15, length, 0.1), sleeper, math.atan2(t.y, t.x) + jitter)
        s += spacing
    return list(zip(pts, ts))


def tub(p: Piece, at, yaw: float, body: str, load: str | None = None, rng=None, roll: float = 0.0, z: float = 0.0):
    """窄轨矿车：外撇斗身 + 口沿包边 + 四个带轮缘的钢轮与轴箱 + 两端挂钩；load 给出时斗里堆煤。"""
    m = place((at[0], at[1], z), yaw) @ Matrix.Rotation(roll, 4, "X")
    tray(p, m, (0.92, 0.6), (1.16, 0.8), 0.3, 0.92, 0.035, body)
    for sx in (-1, 1):
        dk.block(p, m @ Matrix.Translation((sx * 0.575, 0, 0.9)), (0.05, 0.84, 0.07), body)
        dk.block(p, m @ Matrix.Translation((sx * 0.5, 0, 0.26)), (0.1, 0.5, 0.12), body)
        ft.tube(p, m @ Vector((sx * 0.52, 0, 0.3)), m @ Vector((sx * 0.68, 0, 0.3)), 0.03, body, 6)
        dk.ring(p, m @ Vector((sx * 0.72, 0, 0.3)), m.to_3x3() @ Vector((0, 1, 0)), 0.05, 0.014, body, 8, 4)
        for sy in (-1, 1):
            hub = m @ Vector((sx * 0.3, sy * 0.3, 0.17))
            ft.lathe(p, [(0.0, -0.05), (0.19, -0.05), (0.19, -0.03), (0.16, -0.02), (0.16, 0.04), (0.06, 0.05), (0.0, 0.06)], body, 12,
                     matrix=dk.axis(hub, m.to_3x3() @ Vector((0, sy, 0))), soft=False)
            dk.block(p, m @ Matrix.Translation((sx * 0.3, sy * 0.36, 0.22)), (0.18, 0.08, 0.14), body)
    for sy in (-1, 1):
        dk.block(p, m @ Matrix.Translation((0, sy * 0.405, 0.9)), (1.2, 0.05, 0.07), body)
    if load is not None:
        dk.mound(p, m @ Vector((0, 0, 0.78)), 0.55, 0.38, 0.3, load, rng, yaw, 0.18, 10)
