"""巡裔 A 组：营地器物与骨木皮件（岩洞聚居、岩棚、议事场、营门、路标共用）。

核心职责：弯曲漂木杆、弯枝拱架、带松垂与毛边的绷皮/搭皮、顺风门帘、皮囊与水囊、骨片串、骨铃、结绳路标、经幡布条、
          鹿角/长牙/巨肋、刻纹路标盘、石圈火塘（余烬为 hearth 槽）、柴垛、畜粪饼堆、晾皮架、刻口独木梯、骨角挂钉、皮褥。
交互契约：所有函数把几何写入同一 frontier_kit.Piece；槽名由调用方传入（rock / hide / bone / hearth）；盛行风自西（−X）
          吹向东（+X），布条与门帘默认顺风偏向 +X；Blender 坐标（Z 上、−Y 为正面）。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；无锯材、无钉、无金属板；构件均为闭合体；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_kit import UP, Piece

WIND = (1.0, 0.18)


def v3(q) -> Vector:
    return Vector((q[0], q[1], q[2] if len(q) > 2 else 0.0))


def _side(d: Vector) -> Vector:
    s = d.cross(UP)
    return s.normalized() if s.length > 1e-4 else Vector((1.0, 0.0, 0.0))


# ---------------------------------------------------------------------------
# 杆、拱、皮
# ---------------------------------------------------------------------------

def pole(p: Piece, a, b, r0: float, r1: float, slot: str, rng: random.Random, bend: float = 0.035, segments: int = 6,
         samples: int = 3):
    """弯曲漂木杆/树苗杆：两个中间控制点侧向随机偏移，粗细收分并有节疤起伏。返回中心线点。"""
    a, b = Vector(a), Vector(b)
    d = b - a
    s = _side(d)
    u = s.cross(d.normalized())
    ln = d.length
    ctrl = [a, a.lerp(b, 0.36) + (s * rng.uniform(-bend, bend) + u * rng.uniform(-bend, bend)) * ln,
            a.lerp(b, 0.7) + (s * rng.uniform(-bend, bend) + u * rng.uniform(-bend, bend)) * ln, b]
    return ft.root(p, ctrl, r0, r1, slot, samples, segments, rng, knot=0.07)


def bent_arch(p: Piece, a, b, height: float, radius: float, slot: str, rng: random.Random, lean=(0.0, 0.0), segments: int = 6):
    """弯枝拱：两端插入地面以下，顶部圆拱；lean 让拱顶整体偏移（顺风或靠岩）。返回中心线。"""
    a, b = v3(a), v3(b)
    mid = (a + b) / 2 + Vector((lean[0], lean[1], height))
    ctrl = [a - UP * 0.25, a + UP * height * 0.55 + (mid - a) * 0.08, mid, b + UP * height * 0.55 + (mid - b) * 0.08, b - UP * 0.25]
    path = ft.curve(ctrl, 4)
    ft.sweep(p, path, [radius * (1.0 - 0.25 * math.sin(math.pi * i / (len(path) - 1))) for i in range(len(path))], slot, segments)
    return path


def hide_sheet(p: Piece, corners, slot: str, rng: random.Random, rows: int = 4, cols: int = 5, sag: float = 0.12, sag_dir=None,
               ragged: float = 0.06, thick: float = 0.025, lump: float = 0.02):
    """绷/搭兽皮：四角 (a,b,c,d) 为行 0 列 0、行 0 列末、末行列末、末行列 0；中部按 sag 沿 sag_dir 松垂，边缘毛糙。"""
    a, b, c, d = (Vector(q) for q in corners)
    n = (b - a).cross(d - a)
    n = n.normalized() if n.length > 1e-6 else UP
    sd = Vector(sag_dir).normalized() if sag_dir is not None else -n
    grid = []
    for r in range(rows + 1):
        t = r / rows
        row = []
        for k in range(cols + 1):
            u = k / cols
            q = a.lerp(b, u).lerp(d.lerp(c, u), t)
            q += sd * sag * math.sin(math.pi * u) * math.sin(math.pi * t)
            q += n * rng.uniform(-lump, lump)
            if r in (0, rows) or k in (0, cols):
                inward = ((a + b + c + d) / 4 - q)
                if inward.length > 1e-6:
                    q += inward.normalized() * rng.uniform(-ragged, ragged * 1.6)
            row.append(q)
        grid.append(row)
    ft.panel(p, grid, thick, slot)
    return grid


def curtain(p: Piece, a, b, drop: float, slot: str, rng: random.Random, folds: float = 2.5, depth: float = 0.08, cols: int = 8,
            rows: int = 3, sway: float = 0.12, flare: float = 0.0):
    """门帘：自横杆 a→b 下垂 drop，竖向褶皱，下摆不齐并顺风（+X）偏摆；flare 让下摆向外鼓出。返回网格。"""
    a, b = Vector(a), Vector(b)
    along = b - a
    n = Vector((along.y, -along.x, 0.0)).normalized()
    phase = rng.uniform(0, 6.28)
    grid = []
    for r in range(rows + 1):
        t = r / rows
        row = []
        for k in range(cols + 1):
            u = k / cols
            hem = drop * (1.0 + (rng.uniform(-0.05, 0.03) if r == rows else 0.0))
            q = a.lerp(b, u) - UP * hem * t
            q += n * (depth * math.sin(2 * math.pi * folds * u + phase) * (0.4 + 0.6 * t) + flare * t * t)
            q += Vector((WIND[0], WIND[1], 0.0)) * sway * t * t
            row.append(q)
        grid.append(row)
    ft.panel(p, grid, 0.022, slot)
    return grid


def hide_rug(p: Piece, center, size, yaw: float, slot: str, rng: random.Random, z: float = 0.02):
    """铺地皮褥：不规则兽皮轮廓（四腿皮外伸），微起伏。"""
    sx, sy = size
    cx, cy = center[0], center[1]
    ca, sa = math.cos(yaw), math.sin(yaw)
    grid = []
    for r in range(5):
        row = []
        for k in range(5):
            u, v = k / 4 - 0.5, r / 4 - 0.5
            leg = 1.18 if (r in (0, 4) and k in (0, 4)) else 1.0
            pinch = 0.86 if (r in (0, 4) and k == 2) or (k in (0, 4) and r == 2) else 1.0
            x, y = u * sx * leg * pinch, v * sy * leg * pinch
            row.append(Vector((cx + x * ca - y * sa, cy + x * sa + y * ca, z + rng.uniform(-0.01, 0.025))))
        grid.append(row)
    ft.panel(p, grid, 0.03, slot)


# ---------------------------------------------------------------------------
# 挂件：皮囊、骨串、铃、结绳、布条
# ---------------------------------------------------------------------------

def hide_bag(p: Piece, top, slot: str, cord_slot: str, rng: random.Random, scale: float = 1.0, cord: float = 0.3,
             stretch: float = 1.0):
    """收口皮囊：鼓腹、扎颈、系绳下垂；stretch > 1 时为长水囊。"""
    top = Vector(top)
    prof = [(0.0, -0.36), (0.09, -0.35), (0.16, -0.29), (0.18, -0.18), (0.16, -0.07), (0.09, 0.0), (0.05, 0.03),
            (0.075, 0.07), (0.0, 0.085)]
    phase = rng.uniform(0, 6.28)
    center = top - Vector((0, 0, cord + 0.085 * scale * stretch))
    ft.lathe(p, [(r * scale, z * scale * stretch) for r, z in prof], slot, 8, center,
             warp=lambda a, i, r, z: (r * (1 + 0.1 * math.sin(3 * a + phase) * (0 < i < 6)), z))
    ft.sweep(p, [top, center + Vector((0, 0, 0.07 * scale * stretch))], 0.011, cord_slot, 4)
    return center


def bone_string(p: Piece, top, count: int, slot: str, cord_slot: str, rng: random.Random):
    """骨片串：皮绳穿起的骨珠，末端一块扁骨牌。"""
    top = Vector(top)
    length = 0.12 + count * 0.11
    ft.sweep(p, [top, top - Vector((0.02, 0.0, length))], 0.008, cord_slot, 4)
    bead = [(0.0, -0.03), (0.045, -0.025), (0.055, 0.0), (0.045, 0.025), (0.0, 0.03)]
    for i in range(count):
        s = rng.uniform(0.8, 1.2)
        ft.lathe(p, [(r * s, z * s) for r, z in bead], slot, 6, top - Vector((0.02 * (i + 1) / count, 0.0, 0.14 + i * 0.11)))
    ft.stone(p, top - Vector((0.02, 0.0, length + 0.06)), (0.09, 0.025, 0.13), slot, rng, yaw=rng.uniform(0, 3.1), chamfer=0.4)


def bell(p: Piece, top, slot: str, cord_slot: str, size: float = 0.09, cord: float = 0.12):
    """骨/角铃：短绳 + 钟形杯 + 舌。"""
    top = Vector(top)
    s = size
    c = top - UP * (cord + s * 1.1)
    ft.lathe(p, [(0.0, s * 1.1), (s * 0.35, s * 1.05), (s * 0.55, s * 0.6), (s * 0.85, s * 0.1), (s, 0.0), (s * 0.8, 0.02),
                 (0.0, s * 0.3)], slot, 8, c, soft=True)
    ft.sweep(p, [top, c + UP * s * 1.1], 0.008, cord_slot, 4)
    ft.sweep(p, [c + UP * s * 0.3, c - UP * s * 0.25], 0.014, cord_slot, 4)


def knot_cord(p: Piece, top, length: float, slot: str, rng: random.Random, knots: int = 4, drift: float = 0.08):
    """结绳路标：一根皮绳上按路线编码的绳结（粗细不等的鼓包），末端散穗。"""
    top = Vector(top)
    n = knots * 4 + 2
    path, radii = [], []
    marks = sorted(rng.uniform(0.12, 0.92) for _ in range(knots))
    for i in range(n + 1):
        t = i / n
        path.append(top - UP * length * t + Vector((WIND[0], WIND[1], 0)) * drift * t * t)
        bump = max((max(0.0, 1 - abs(t - m) / 0.035) for m in marks), default=0.0)
        radii.append(0.009 + 0.022 * bump * rng.uniform(0.7, 1.2))
    ft.sweep(p, path, radii, slot, 5)
    return path[-1]


def strips(p: Piece, top, count: int, slot: str, rng: random.Random, length=(0.6, 1.1), width=(0.07, 0.12), spread: float = 0.12):
    """经幡/风条：一束顺风（+X）飘的皮条布条。"""
    top = Vector(top)
    for i in range(count):
        q = top + Vector((rng.uniform(-spread, spread), rng.uniform(-spread, spread), rng.uniform(-0.04, 0.04)))
        ft.strip(p, q, rng.uniform(*length), rng.uniform(*width), slot, rng, WIND)


def flag_line(p: Piece, a, b, slot: str, cord_slot: str, rng: random.Random, every: float = 0.45, length=(0.35, 0.6),
              sag: float = 0.25):
    """拉在两杆之间的经幡绳：下垂的皮绳 + 等距挂下的布条（顺风偏摆）。"""
    path = ft.rope(p, a, b, cord_slot, 0.012, sag, 10, 4)
    total = sum((q1 - q0).length for q0, q1 in zip(path, path[1:]))
    count = max(1, int(total / every))
    for i in range(count):
        t = (i + 0.5) / count
        idx = min(int(t * (len(path) - 1)), len(path) - 2)
        f = t * (len(path) - 1) - idx
        q = path[idx].lerp(path[idx + 1], f)
        ft.strip(p, q, rng.uniform(*length), rng.uniform(0.09, 0.15), slot, rng, (WIND[0] * 0.5, 0.15), steps=4)


# ---------------------------------------------------------------------------
# 骨、角、牙
# ---------------------------------------------------------------------------

def antler(p: Piece, base, direction, side, length: float, r0: float, slot: str, rng: random.Random, tines: int = 3,
           palm: float = 0.0):
    """鹿角：主枝自 base 沿 direction 后弯上扬，向 side 外展；沿主枝向上分出 tines 根叉。返回主枝中心线。"""
    base, dvec, svec = Vector(base), Vector(direction).normalized(), Vector(side).normalized()
    ctrl = [base, base + dvec * length * 0.35 + svec * length * 0.12 + UP * length * 0.18,
            base + dvec * length * 0.65 + svec * length * 0.22 + UP * length * 0.45,
            base + dvec * length * 0.8 + svec * length * 0.18 + UP * length * 0.78]
    path = ft.root(p, ctrl, r0, r0 * 0.3, slot, 4, 6)
    for k in range(tines):
        i = int((0.25 + 0.6 * k / max(1, tines - 1)) * (len(path) - 1))
        q = path[i]
        ln = length * rng.uniform(0.22, 0.34) * (1.0 - 0.3 * k / max(1, tines))
        out = (UP * 0.8 - dvec * 0.35 + svec * rng.uniform(-0.2, 0.3)).normalized()
        ft.root(p, [q, q + out * ln * 0.5 + dvec * ln * 0.1, q + out * ln + UP * ln * 0.15], r0 * 0.55, r0 * 0.12, slot, 2, 5)
    if palm > 0:
        tip = path[-1]
        ft.boulder(p, tip - dvec * 0.05, (palm, palm * 0.3, palm * 0.6), slot, rng, 12, 0.2, yaw=math.atan2(svec.y, svec.x))
    return path


def tusk(p: Piece, base, tip, bulge, r0: float, r1: float, slot: str, samples: int = 5, segments: int = 8):
    """长牙/巨肋：自 base 至 tip 的弧形收分骨，bulge 为弧顶外凸向量。返回中心线。"""
    base, tip = Vector(base), Vector(tip)
    b = Vector(bulge)
    ctrl = [base, base.lerp(tip, 0.3) + b * 0.75, base.lerp(tip, 0.62) + b, tip]
    return ft.root(p, ctrl, r0, r1, slot, samples, segments, power=1.1)


def horn_skull(p: Piece, center, facing, slot: str, rng: random.Random, scale: float = 1.0):
    """灰角头骨：长吻颅骨 + 两只向后外弯的粗角（灰角氏族标记）。"""
    c = Vector(center)
    f = Vector(facing).normalized()
    s = _side(f)
    yaw = math.atan2(f.y, f.x)
    ft.boulder(p, c, (0.2 * scale, 0.13 * scale, 0.13 * scale), slot, rng, 16, 0.12, yaw=yaw, soft=True)
    ft.boulder(p, c + f * 0.2 * scale - UP * 0.04 * scale, (0.15 * scale, 0.07 * scale, 0.07 * scale), slot, rng, 12, 0.1, yaw=yaw,
               soft=True)
    for k in (-1, 1):
        q = c + s * k * 0.1 * scale + UP * 0.06 * scale
        ft.root(p, [q, q + s * k * 0.22 * scale - f * 0.08 * scale + UP * 0.12 * scale,
                    q + s * k * 0.34 * scale - f * 0.28 * scale + UP * 0.02 * scale,
                    q + s * k * 0.3 * scale - f * 0.36 * scale - UP * 0.14 * scale], 0.05 * scale, 0.012 * scale, slot, 3, 6)


def peg(p: Piece, at, direction, slot: str, length: float = 0.38, radius: float = 0.035):
    """骨角挂钉：插进岩缝的角枝，末端上翘便于挂物。返回挂点。"""
    a = Vector(at)
    d = Vector(direction).normalized()
    tip = a + d * length + UP * length * 0.28
    ft.root(p, [a - d * 0.12, a + d * length * 0.55, tip], radius, radius * 0.35, slot, 2, 5)
    return a + d * length * 0.72 + UP * 0.03


def route_disc(p: Piece, center, normal, radius: float, slot: str, cord_slot: str, rng: random.Random):
    """刻纹路标盘：骨盘 + 外缘凸环 + 放射刻棱（路线）+ 中心孔环；由皮绳吊挂。"""
    m = dk.axis(center, normal)
    r = radius
    ft.lathe(p, [(0.0, -0.025), (r, -0.025), (r * 1.02, 0.0), (r, 0.025), (0.0, 0.025)], slot, 14, matrix=m, soft=False)
    dk.ring(p, m @ Vector((0, 0, 0.028)), m.to_3x3() @ Vector((0, 0, 1)), r * 0.82, 0.012, slot, 14, 4)
    dk.ring(p, m @ Vector((0, 0, 0.028)), m.to_3x3() @ Vector((0, 0, 1)), r * 0.25, 0.012, slot, 8, 4)
    for k in range(5):
        a = 2 * math.pi * k / 5 + rng.uniform(-0.2, 0.2)
        q0 = m @ Vector((math.cos(a) * r * 0.3, math.sin(a) * r * 0.3, 0.03))
        q1 = m @ Vector((math.cos(a + 0.3) * r * 0.78, math.sin(a + 0.3) * r * 0.78, 0.03))
        ft.tube(p, q0, q1, 0.011, slot, 4, soft=False)


# ---------------------------------------------------------------------------
# 火塘、燃料、晾架、梯
# ---------------------------------------------------------------------------

def fire_pit(p: Piece, center, rock: str, hearth: str, wood: str, rng: random.Random, radius: float = 0.8, stones: int = 11):
    """石圈火塘：低凹余烬床（hearth 槽，夜间发光）+ 一圈烧黑的立石 + 交叉焦木；烟熏点在火心。"""
    x, y = center[0], center[1]
    ft.lathe(p, [(0.0, 0.02), (radius * 0.88, 0.02), (radius * 0.92, 0.06), (radius * 0.6, 0.1), (0.0, 0.13)], hearth, 14,
             center=(x, y, 0.0), soft=True)
    ft.lathe(p, [(0.0, -0.25), (radius * 1.05, -0.25), (radius * 1.05, 0.04), (radius * 0.9, 0.05), (0.0, 0.05)], rock, 14,
             center=(x, y, 0.0), soft=False)
    for k in range(stones):
        a = 2 * math.pi * k / stones + rng.uniform(-0.06, 0.06)
        rr = radius + rng.uniform(0.05, 0.12)
        s = rng.uniform(0.85, 1.15)
        ft.stone(p, (x + math.cos(a) * rr, y + math.sin(a) * rr, 0.1 * s), (0.42 * s, 0.3 * s, 0.32 * s), rock, rng,
                 yaw=a + math.pi / 2 + rng.uniform(-0.3, 0.3), pitch=rng.uniform(-0.2, 0.2), roll=rng.uniform(-0.2, 0.05),
                 chamfer=0.66, jitter=0.11)
    for k in range(4):
        a = k * math.pi / 2 + rng.uniform(-0.3, 0.3)
        ft.root(p, [(x + math.cos(a) * radius * 0.95, y + math.sin(a) * radius * 0.95, 0.12),
                    (x + math.cos(a) * radius * 0.45, y + math.sin(a) * radius * 0.45, 0.2),
                    (x + math.cos(a) * 0.08, y + math.sin(a) * 0.08, 0.27)], 0.075, 0.045, wood, 2, 6, rng, 0.12)
    p.soot_points.append((x, y, 0.15))


def tripod_pot(p: Piece, center, wood: str, rock: str, cord: str, rng: random.Random, height: float = 1.9, spread: float = 0.95):
    """三脚架与皂石吊锅。"""
    x, y = center[0], center[1]
    apex = Vector((x, y, height))
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.4
        base = Vector((x + math.cos(a) * spread, y + math.sin(a) * spread, -0.1))
        pole(p, base, apex + (apex - base).normalized() * 0.28, 0.04, 0.028, wood, rng, 0.02)
    ft.lashing(p, apex, (0, 0, 1), 0.07, cord, 2, 0.04)
    pot = [(0.0, 0.5), (0.16, 0.51), (0.24, 0.58), (0.26, 0.7), (0.23, 0.79), (0.25, 0.82), (0.21, 0.84), (0.19, 0.77), (0.0, 0.75)]
    ft.lathe(p, [(r, z) for r, z in pot], rock, 10, (x, y, 0.0))
    ft.sweep(p, [apex, Vector((x, y, 0.95))], 0.01, cord, 4)


def woodpile(p: Piece, origin, yaw: float, length: float, rows: int, cols: int, slot: str, rng: random.Random, radius: float = 0.09):
    """漂木柴垛（端面朝局部 ±y），整体抬高几厘米避免沉入地面。"""
    dk.log_stack(p, (origin[0], origin[1], origin[2] + 0.03 if len(origin) > 2 else 0.03), yaw, length, rows, cols, radius, slot, rng)


def dung_stack(p: Piece, center, yaw: float, slot: str, rng: random.Random, rows: int = 4, per_row: int = 5, size: float = 0.32):
    """畜粪饼燃料堆：扁饼逐层错半码成一道矮垛（顶层少一块），底部一条连续芯以免远景消失。"""
    x, y = center[0], center[1]
    ca, sa = math.cos(yaw), math.sin(yaw)
    length = per_row * size * 0.95
    ft.sweep(p, [Vector((x - ca * length / 2, y - sa * length / 2, 0.0)), Vector((x + ca * length / 2, y + sa * length / 2, 0.0))],
             1.0, slot, profile=[(0.0, -size * 0.45), (0.0, size * 0.45), (rows * 0.075, size * 0.3), (rows * 0.075, -size * 0.3)],
             soft=False, normal_hint=(0, 0, 1))
    for r in range(rows):
        n = per_row - (r % 2)
        for i in range(n):
            u = (i + 0.5 + 0.5 * (r % 2)) / per_row - 0.5
            q = (x + ca * u * length, y + sa * u * length, 0.05 + r * 0.085)
            ft.boulder(p, q, (size * 0.5, size * 0.46, 0.05), slot, rng, 12, 0.12, yaw=rng.uniform(0, 3), soft=True)


def drying_frame(p: Piece, center, yaw: float, width: float, height: float, wood: str, hide: str, rng: random.Random):
    """晾皮架：两根插地漂木 + 上下横杆（皮绳绑扎）+ 绷开的整张兽皮（四肢外伸）+ 四角皮绳拉紧。返回 (左杆, 右杆)。"""
    c = Vector((center[0], center[1], 0.0))
    along = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    out = Vector((along.y, -along.x, 0.0))
    poles = []
    for s in (-0.5, 0.5):
        base = c + along * s * width - UP * 0.25
        top = c + along * s * width * 0.94 + UP * height + out * 0.1
        pole(p, base, top, 0.055, 0.038, wood, rng, 0.02)
        poles.append((base, top))
    for t in (0.2, 0.93):
        a = poles[0][0].lerp(poles[0][1], t) - along * 0.12
        b = poles[1][0].lerp(poles[1][1], t) + along * 0.12
        pole(p, a, b, 0.036, 0.03, wood, rng, 0.01)
        for q in (a + along * 0.12, b - along * 0.12):
            ft.lashing(p, q, (0, 0, 1), 0.05, hide, 2, 0.03)
    grid = []
    for r in range(5):
        t = r / 4
        wd = 0.62 + 0.16 * math.sin(math.pi * t) + (0.14 if r in (0, 4) else 0.0)
        row = []
        for k in range(5):
            u = k / 4
            s = 0.5 + (u - 0.5) * wd + rng.uniform(-0.02, 0.02)
            h = 0.3 + 0.56 * t + (0.04 * math.sin(u * 9) if r in (0, 4) else 0.0)
            left, right = poles[0][0].lerp(poles[0][1], h), poles[1][0].lerp(poles[1][1], h)
            row.append(left.lerp(right, s) + out * (0.04 + 0.05 * math.sin(math.pi * u) * math.sin(math.pi * t)))
        grid.append(row)
    ft.panel(p, grid, 0.022, hide)
    for r in (0, 2, 4):
        for k, pl in ((0, poles[0]), (4, poles[1])):
            ft.rope(p, grid[r][k], pl[0].lerp(pl[1], 0.3 + 0.56 * r / 4), hide, 0.01, 0.0, 2, 4)
    return poles


def notched_ladder(p: Piece, base, top, radius: float, slot: str, rng: random.Random, spacing: float = 0.34):
    """刻口独木梯：一根粗漂木斜靠，沿长度刻出锯齿形踏口（截面骤收再渐复）。"""
    base, top = Vector(base), Vector(top)
    d = top - base
    ln = d.length
    path, radii = [], []
    s = 0.0
    while s < ln - 0.05:
        for ds, k in ((0.0, 1.0), (0.012, 0.5), (spacing * 0.5, 0.8), (spacing - 0.02, 1.0)):
            if s + ds < ln:
                path.append(base + d * ((s + ds) / ln))
                taper = 1.0 - 0.25 * (s + ds) / ln
                radii.append((radius * taper * k, radius * taper))
        s += spacing
    path.append(top)
    radii.append((radius * 0.72, radius * 0.75))
    side = _side(d)
    ft.sweep(p, path, radii, slot, 7, normal_hint=d.cross(side))
    return path
