"""泊星者（alien-d 组：残轨场起重机与核心托架）共用构件：任意多边形截面的标尺梁、回收的轨道梁构件、节点套环、
撑脚、线缆盘与低矮警戒桩。

核心职责：在 frontier_hd_alien_b_kit 的回转壳/标尺站位之上，补齐“非圆截面”的标尺梁（倒角矩形、梯形截面也能刻 0.6 米
          节距浅缝、每 1.8 米凸起深色大刻度环、内嵌冷青光带）；回收的轨道梁（外侧面导向槽 + 两侧 0.6 米刻度 + 槽内冷光线）；
          套在构件上的精密节点套环（中间一道冷光环）；六边形撑脚、线缆盘、警戒桩等小件。
交互契约：所有函数把几何写入同一 frontier_kit.Piece（槽沿用 ak.new_piece：wall=复合材料、roof=深色合金、trim=格栅、glow=冷光）；
          截面多边形一律为 (u, v) 逆时针、包住原点，frame=(轴向, u, v) 必须右手系（X_AXIS / Y_AXIS）；
          截面尺寸以 r=1 时的多边形为准，刻缝深度、凸环高度按 r 的比例缩放。
约束与禁忌：冷光槽只给光线、光环、端口；不做铆钉、锈蚀、波纹板与木构；不使用随机数；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_b_kit as ak
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import Piece

# 回收轨道梁截面（单位尺寸，(法向 n, 副法向 b) 逆时针）：外侧面 (+n) 中部一道导向槽，四角倒角。
RAIL = [(1.0, -0.82), (1.0, -0.3), (0.55, -0.2), (0.55, 0.2), (1.0, 0.3), (1.0, 0.82), (0.82, 1.0), (-0.82, 1.0),
        (-1.0, 0.82), (-1.0, -0.82), (-0.82, -1.0), (0.82, -1.0)]
# 倒角方截面（单位尺寸，逆时针）。
OCT = [(1.0, -0.6), (1.0, 0.6), (0.6, 1.0), (-0.6, 1.0), (-1.0, 0.6), (-1.0, -0.6), (-0.6, -1.0), (0.6, -1.0)]
BAR = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
X_AXIS = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))   # 沿 X，角 0 指 +Y、90° 指 +Z
Y_AXIS = ((0.0, 1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0))  # 沿 Y，角 0 指 −X、90° 指 +Z


def chamfer_rect(hu: float, hv: float, c: float) -> list:
    """倒角矩形截面 (u, v)，逆时针。"""
    return [(hu, -hv + c), (hu, hv - c), (hu - c, hv), (-hu + c, hv), (-hu, hv - c), (-hu, -hv + c), (-hu + c, -hv), (hu - c, -hv)]


def band_angles(u: float, v0: float, v1: float) -> tuple:
    """竖直侧面 u=常数 上 v0..v1 一段光带对应的角度区间（度）。"""
    a0, a1 = math.degrees(math.atan2(v0, u)) % 360.0, math.degrees(math.atan2(v1, u)) % 360.0
    return (min(a0, a1), max(a0, a1))


def section_place(poly, origin, frame=X_AXIS):
    """多边形截面的回转位置函数 place(s, r, a)：角 a 方向射线与截面边界的交点按 r 缩放。"""
    o = Vector(origin)
    ax, u, v = (Vector(q) for q in frame)
    n = len(poly)

    def place(s, r, a):
        dx, dy = math.cos(a), math.sin(a)
        best = 0.0
        for i in range(n):
            (px, py), (qx, qy) = poly[i], poly[(i + 1) % n]
            ex, ey = qx - px, qy - py
            det = ex * dy - dx * ey
            if abs(det) < 1e-12:
                continue
            t = (ex * py - ey * px) / det
            w = (dx * py - dy * px) / det
            if -1e-6 <= w <= 1.0 + 1e-6 and t > 0.0:
                best = t
                break
        return o + ax * s + (u * dx + v * dy) * (best * r)

    return place


def section_angles(poly, bands=()) -> list:
    """截面角点角度 + 光带边界（各放两次做内嵌台阶），格式同 ak.angle_ring。"""
    out = [(math.degrees(math.atan2(y, x)) % 360.0, 0, False) for x, y in poly]
    out = [q for q in out if not any(b0 - 1e-6 <= q[0] <= b1 + 1e-6 for b0, b1 in bands)]
    for b0, b1 in bands:
        out += [(b0, 0, False), (b0, 1, True), (b1, 0, True), (b1, 1, False)]
    out.sort()
    return [(a, inb) for a, _, inb in out]


def seamed_beam(p: Piece, poly, origin, frame, s0: float, s1: float, win=None, bands=(), cap0=(0.12, 0.86), cap1=None,
                belly=None, proud: float = 0.05, inset: float = 0.06, cap_slot: str = "alloy", phase: float = 0.0) -> list:
    """多边形截面标尺梁：s0..s1 间每 0.6 米浅缝、每 1.8 米深色凸环（相位 phase），win=(a, b) 段在 bands 角度区内嵌冷光带；
    两端 cap=(倒角长, 端面缩放) 收口，端面用 cap_slot。belly=(a0, a1) 角度区用深色合金。"""
    cap1 = cap1 or cap0
    st = ak.ruler_stations(s0, s1, lambda s: 1.0, origin=phase, win=win, rib_proud=proud)
    st = ([(s0 - cap0[0], 0.0, False, cap_slot), (s0 - cap0[0], cap0[1], False, "hull")] + st
          + [(s1 + cap1[0], cap1[1], False, cap_slot), (s1 + cap1[0], 0.0, False, "hull")])
    return ak.shell(p, st, section_angles(poly, bands), section_place(poly, origin, frame), belly=belly, inset=inset, soft=False)


# ---------------------------------------------------------------------------
# 回收轨道梁与节点
# ---------------------------------------------------------------------------

def member_frame(a, b, hint):
    """构件标架：t 沿构件、n 为 hint 去掉 t 分量（外侧面法向）、bn = t × n。"""
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized()
    n = Vector(hint) - t * Vector(hint).dot(t)
    n.normalize()
    return t, n, t.cross(n), (b - a).length


def rail_member(p: Piece, a, b, r0, r1, hint, ticks=(1, -1), light=(0.08, 0.92)):
    """回收的轨道梁：RAIL 截面（半厚 rx 沿 n、半宽 ry 沿 bn）自 r0 收到 r1，深色合金；两侧面每 0.6 米一道浅色刻度
    （每 1.8 米长刻度，像标尺）；导向槽内一条冷光线（light=(起, 止) 比例，None 不放）。返回 (t, n, bn, 长度)。"""
    a, b = Vector(a), Vector(b)
    t, n, bn, length = member_frame(a, b, hint)
    ft.sweep(p, [a, b], [tuple(r0), tuple(r1)], p.roof, profile=RAIL, soft=False, normal_hint=n)
    k = 1
    while k * ak.PITCH < length - 0.4:
        s = k * ak.PITCH
        f = s / length
        rx, ry = r0[0] + (r1[0] - r0[0]) * f, r0[1] + (r1[1] - r0[1]) * f
        major = k % ak.MAJOR == 0
        tl = rx * (1.3 if major else 0.6)
        for side in ticks:
            q = a + t * s + bn * (side * (ry + 0.01)) + n * (rx * 0.82 - tl / 2)
            hd.oblock(p, ak.frame(q, n, t), (0, 0, 0), (tl, 0.05 if major else 0.035, 0.03), p.wall, facet=True)
        k += 1
    if light:
        pts = []
        for f in light:
            rx = r0[0] + (r1[0] - r0[0]) * f
            pts.append(a + t * (length * f) + n * (rx * 0.55 + 0.012))
        ft.sweep(p, pts, (1.0, 1.0), p.glow, profile=[(-0.025, -0.035), (0.025, -0.035), (0.025, 0.035), (-0.025, 0.035)],
                 soft=False, normal_hint=n)
    return t, n, bn, length


def sleeve(p: Piece, a, t, n, s: float, length: float, rx: float, ry: float, pad: float = 0.07, ring: bool = True) -> None:
    """套在构件上的精密节点套环：倒角方截面浅色套筒，中间一道内凹冷光环；a 为构件起点，s 为套环起点弧长。"""
    c0 = Vector(a) + t * s

    def part(u0, u1, grow, slot):
        ft.sweep(p, [c0 + t * u0, c0 + t * u1], (rx + grow, ry + grow), slot, profile=OCT, soft=False, normal_hint=n)

    if ring:
        h = length / 2
        part(0.0, h - 0.05, pad, p.wall)
        part(h - 0.05, h + 0.05, pad - 0.025, p.glow)
        part(h + 0.05, length, pad, p.wall)
    else:
        part(0.0, length, pad, p.wall)


def bar(p: Piece, a, b, w: float, h: float, slot: str, hint=(0.0, 0.0, 1.0), w1: float | None = None, h1: float | None = None):
    """细扁杆（笼肋、栏杆、梯边）：截面 w×h（沿 hint 方向为 h），可收分。"""
    ft.sweep(p, [Vector(a), Vector(b)], [(h / 2, w / 2), ((h1 or h) / 2, (w1 or w) / 2)], slot, profile=BAR, soft=False,
             normal_hint=hint)


def strut(p: Piece, pts, r0, r1, slot: str, hint=(0.0, 0.0, 1.0), samples: int = 3):
    """倒角方截面撑杆（可过多个控制点），半尺寸 r0 收到 r1（各为 (rx, ry)）。"""
    path = ft.curve([Vector(q) for q in pts], samples) if len(pts) > 2 else [Vector(q) for q in pts]
    count = len(path)
    radii = [(r0[0] + (r1[0] - r0[0]) * i / (count - 1), r0[1] + (r1[1] - r0[1]) * i / (count - 1)) for i in range(count)]
    ft.sweep(p, path, radii, slot, profile=OCT, soft=False, normal_hint=hint)
    return path


# ---------------------------------------------------------------------------
# 小件
# ---------------------------------------------------------------------------

def hex_lathe(p: Piece, center, profile, slots, segments: int = 6, start: float = 0.0, direction=None) -> None:
    """六边形（或多边）回转件：profile 自下而上 (r, z)；direction 给定时局部 +Z 指向该方向（center 为局部原点）。"""
    if direction is None:
        m = Matrix.Translation(Vector((center[0], center[1], center[2] if len(center) > 2 else 0.0))) @ Matrix.Rotation(start, 4, "Z")
    else:
        m = ak.axis(center, direction) @ Matrix.Rotation(start, 4, "Z")
    ft.lathe(p, profile, slots, segments, matrix=m, soft=False)


def ring_x(p: Piece, center, r0: float, r1: float, half: float, slot, segments: int = 16, direction=(1.0, 0.0, 0.0),
           chamfer: float = 0.03) -> None:
    """绕 direction 轴的倒角圆环（夹箍、法兰）：内半径 r0、外半径 r1、半宽 half。slot 可为逐段列表（6 段，外圈中段为第 3 段）。"""
    c = chamfer
    prof = [(r0, -half), (r1 - c, -half), (r1, -half + c), (r1, half - c), (r1 - c, half), (r0, half)]
    m = ak.axis(center, direction)
    ft.lathe(p, prof, slot, segments, matrix=m, soft=False, loop=True)


def cable_drum(p: Piece, base, yaw: float, radius: float = 0.62, width: float = 0.7) -> None:
    """线缆盘：两片浅色复合法兰 + 深色绕线 + 两只深色楔形垫块；base 为地面中心，轴沿 yaw 方向水平。"""
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    c = Vector(base) + Vector((0.0, 0.0, radius + 0.04))
    w = width / 2
    prof = [(0.0, -w), (radius, -w), (radius, -w + 0.07), (radius * 0.78, -w + 0.07), (radius * 0.78, w - 0.07), (radius, w - 0.07),
            (radius, w), (0.0, w)]
    slots = [p.wall, p.wall, p.wall, p.roof, p.wall, p.wall, p.wall]
    ft.lathe(p, prof, slots, 14, matrix=ak.axis(c, d), soft=False)
    side = Vector((-d.y, d.x, 0.0))
    for k in (-1, 1):
        q = Vector(base) + side * (k * radius * 0.62)
        hd.oblock(p, Matrix.Translation(q + Vector((0.0, 0.0, 0.12))) @ Matrix.Rotation(yaw, 4, "Z"), (0, 0, 0),
                  (width + 0.1, 0.32, 0.3), p.roof, facet=True)
    ak.light_dot(p, c + d * (w + 0.001), d, 0.07, 0.02, 6)


def warning_post(p: Piece, x: float, y: float, height: float = 0.72, yaw: float = 0.0) -> None:
    """低矮六角警戒桩：深色底板 + 收分浅色桩身 + 一道深色刻度箍 + 冷光桩顶。"""
    h = height
    prof = [(0.0, -0.15), (0.26, -0.15), (0.26, 0.05), (0.2, 0.08), (0.15, 0.1), (0.13, h * 0.55), (0.15, h * 0.58), (0.15, h * 0.66),
            (0.12, h * 0.69), (0.11, h - 0.06), (0.1, h - 0.06), (0.1, h), (0.0, h)]
    slots = [p.roof, p.roof, p.roof, p.roof, p.wall, p.roof, p.roof, p.roof, p.wall, p.wall, p.glow, p.glow]
    ft.lathe(p, prof, slots, 6, matrix=Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(yaw, 4, "Z"), soft=False)


def seal_tag(p: Piece, center, normal, size: float = 0.16) -> None:
    """封签：薄六角浅色牌 + 中心冷光点（贴在锁块或门框外侧，center 为牌背中心）。"""
    m = ak.axis(center, normal)
    ft.lathe(p, [(0.0, 0.0), (size, 0.0), (size, 0.025), (size * 0.8, 0.04), (0.0, 0.04)], p.wall, 6, matrix=m, soft=False)
    ak.light_dot(p, Vector(center) + Vector(normal).normalized() * 0.041, normal, size * 0.32, 0.012, 6)
