"""巡裔晾架 fauna-drying-rack 的器物：吊在脊杆下的弯杆圈绷皮、搭在横杆上的对折生皮、烟熏沟、编篮、刮皮石。

核心职责：给 frontier_hd_fauna_b_works.drying_rack 提供围绕晾架的生活器物；全部用野石、兽皮、骨与浮木表现，
          没有锯材与金属；烟熏沟只把余烬顶面放进发光槽。
交互契约：函数写入同一 frontier_kit.Piece，槽名由调用方传入；smoke_trench 返回火心地面点（socket.fire.0）；
          along_x(path, x) 取路径上 x 坐标处的点（晾架杆件沿 X 排布）。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；不建任何直角锯切形体；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_fauna_b_kit as fk
import frontier_kit as ft
from frontier_kit import UP


def along_x(path, x: float) -> Vector:
    for a, b in zip(path[:-1], path[1:]):
        if (a.x - x) * (b.x - x) <= 0 and abs(b.x - a.x) > 1e-6:
            return a.lerp(b, (x - a.x) / (b.x - a.x))
    return min(path, key=lambda q: abs(q.x - x)).copy()


def hoop_hide(p, hang, c, rx: float, rz: float, tilt: float, hide, bone, rng: random.Random):
    """弯杆圈绷皮：椭圆弯杆圈（底部搭接处绑绳），兽皮以放射皮绳绷在圈内，两根皮绳把圈吊在脊杆上；圈面朝 −Y。"""
    hang, c = Vector(hang), Vector(c)
    s = Vector((1.0, 0.0, 0.0))
    u = Vector((0.0, math.sin(tilt), math.cos(tilt)))
    f = s.cross(u)
    hoop = []
    for i in range(20):
        t = 2 * math.pi * i / 20
        k = 1 + 0.05 * math.sin(3 * t + 0.6)
        hoop.append(c + s * math.cos(t) * rx * k + u * math.sin(t) * rz * k)
    ft.sweep(p, hoop, 0.034, bone, 6, closed=True)
    ft.lashing(p, c - u * rz * 0.98, s, 0.055, hide, 2, 0.03, 0.01, 6)
    # 毛皮轮廓：四角外伸成四条腿、上沿中点为颈、下沿中点为尾、两侧中段收腰。
    grid = []
    for i in range(5):
        y = -1 + 2 * i / 4
        row = []
        for j in range(5):
            x = -1 + 2 * j / 4
            corner = 0.3 if (i in (0, 4) and j in (0, 4)) else 0.0
            px = x * math.sqrt(1 - y * y / 2) * (1 + corner) * (0.86 if (j in (0, 4) and i == 2) else 1.0)
            py = y * math.sqrt(1 - x * x / 2) * (1 + corner) * (1.22 if (j == 2 and i in (0, 4)) else 1.0)
            bulge = 0.05 * (1 - x * x) * (1 - y * y)
            row.append(c + s * px * rx * 0.72 + u * py * rz * 0.72 + f * (0.01 + bulge) + s * rng.uniform(-0.02, 0.02) * (i in (0, 4)))
        grid.append(row)
    ft.panel(p, grid, 0.025, hide)
    for i in range(5):
        for j in range(5):
            if (i not in (0, 4) and j not in (0, 4)) or (i + j) % 2:
                continue
            q = grid[i][j]
            rel = q - c
            th = math.atan2(rel.dot(u) / rz, rel.dot(s) / rx)
            ft.tube(p, q, c + s * math.cos(th) * rx * 0.97 + u * math.sin(th) * rz * 0.97, 0.008, hide, 4)
    for a in (math.radians(62), math.radians(118)):
        q = c + s * math.cos(a) * rx + u * math.sin(a) * rz
        ft.sweep(p, [q, hang + s * (q - c).dot(s) * 0.35 - Vector((0, 0, 0.04))], 0.014, hide, 4)


def draped_hide(p, rail, x: float, width: float, hide, rng: random.Random):
    """对折搭在横杆上的生皮：前片长、后片短，下沿毛边参差，中段随杆位略弯。"""
    prof = [(-0.13, -0.72), (-0.11, -0.45), (-0.08, -0.16), (-0.04, 0.0), (0.0, 0.065), (0.05, 0.0), (0.08, -0.18), (0.11, -0.48)]
    grid = []
    for r, (dy, dz) in enumerate(prof):
        row = []
        for c in range(6):
            spread = 1 + 0.28 * max(0.0, -dz - 0.15)
            xc = x + (-width / 2 + width * c / 5) * spread
            q = along_x(rail, x - width / 2 + width * c / 5)
            edge = r in (0, len(prof) - 1)
            sag = 0.06 * math.sin(math.pi * c / 5) if dz < -0.1 else 0.0
            leg = 0.12 if edge and c in (0, 5) else 0.0
            row.append(Vector((xc + (rng.uniform(-0.05, 0.05) if edge else 0.0), q.y + dy + 0.02 * math.sin(c * 2.3 + r), q.z + dz - sag - leg
                               - (rng.uniform(0.0, 0.1) if edge else 0.0))))
        grid.append(row)
    ft.panel(p, grid, 0.025, hide)


def smoke_trench(p, span, stone, bone, glow, rng: random.Random) -> Vector:
    """烟熏沟：长条灰坑 + 余烬床（发光）+ 两侧压沟石 + 西口叠石挡风 + 半燃的浮木。返回火心地面点。"""
    x0, x1 = span
    xc = (x0 + x1) / 2
    ft.sweep(p, [Vector((x0 - 0.12, 0, -0.03)), Vector((xc, 0.02, -0.03)), Vector((x1 + 0.12, 0, -0.03))], (0.06, 0.4), stone, 8,
             normal_hint=UP)
    ft.sweep(p, [Vector((x0 + 0.08, 0, 0.0)), Vector((xc, 0.01, 0.0)), Vector((x1 - 0.08, 0, 0.0))], (0.06, 0.2), glow, 8,
             normal_hint=UP)
    for side in (1, -1):
        x = x0 - 0.05
        while x < x1 + 0.05:
            size = rng.uniform(0.24, 0.34)
            fk.cobble(p, (x + size / 2, side * (0.4 + rng.uniform(-0.03, 0.04)), size * 0.25), (size, size * 0.8, size * 0.6), stone, rng,
                      rng.uniform(-0.3, 0.3), rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15))
            x += size * 0.92
    for dy, z, size in ((-0.22, 0.14, 0.44), (0.22, 0.14, 0.42), (0.02, 0.4, 0.5)):
        fk.cobble(p, (x0 - 0.3, dy, z), (0.34, size, 0.3), stone, rng, rng.uniform(-0.2, 0.2), rng.uniform(-0.1, 0.1),
                  rng.uniform(-0.1, 0.1), soft=rng.random() < 0.5)
    fk.cobble(p, (x1 + 0.25, 0.0, 0.12), (0.3, 0.5, 0.24), stone, rng, 0.1)
    for a, b, r in (((x0 + 0.2, -0.24, 0.05), (x0 + 0.85, 0.16, 0.09), 0.05), ((x1 - 0.15, 0.2, 0.06), (x1 - 0.95, -0.06, 0.08), 0.045),
                    ((xc - 0.1, -0.12, 0.07), (xc + 0.35, 0.18, 0.06), 0.04)):
        ft.tube(p, a, b, r, bone, 6, radius_end=r * 0.8)
    return Vector((xc, 0.0, 0.0))


def basket(p, base, r: float, h: float, bone, hide, rng: random.Random, meat: bool = False):
    """编篮：略鼓的篮身（竖向编条起棱）、外翻篮沿；meat=True 时装着肉块并搭出两条肉干。"""
    base = Vector(base)
    prof = [(0.0, 0.0), (r * 0.72, 0.0), (r * 0.93, h * 0.25), (r, h * 0.82), (r * 1.06, h), (r * 0.95, h * 1.01), (r * 0.9, h * 0.85),
            (r * 0.82, h * 0.3), (0.0, h * 0.12)]
    ft.lathe(p, prof, bone, 12, base, warp=lambda a, i, rr, z: (rr * (1 + 0.04 * math.cos(9 * a)) if 0 < i < 7 else rr, z))
    ft.sweep(p, [base + Vector((math.cos(a) * r * 1.07, math.sin(a) * r * 1.07, h * 0.99)) for a in (2 * math.pi * i / 10 for i in range(10))],
             0.03, bone, 4, closed=True)
    for zf, rf in ((0.3, 0.95), (0.62, 1.0)):
        ft.sweep(p, [base + Vector((math.cos(a) * r * rf * 1.04, math.sin(a) * r * rf * 1.04, h * zf)) for a in (2 * math.pi * i / 10 for i in range(10))],
                 0.018, hide, 3, closed=True)
    if not meat:
        return
    for k in range(3):
        a = 2 * math.pi * k / 3 + rng.uniform(-0.3, 0.3)
        fk.cobble(p, base + Vector((math.cos(a) * r * 0.4, math.sin(a) * r * 0.4, h * 0.88)), (r * 0.7, r * 0.5, r * 0.35), hide, rng,
                  a, rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
    for a in (0.6, 2.4):
        ft.strip(p, base + Vector((math.cos(a) * r * 1.02, math.sin(a) * r * 1.02, h + 0.02)), 0.36, 0.07, hide, rng,
                 (math.cos(a), math.sin(a)), 0.014, 4)


def scraping_stone(p, pos, yaw: float, stone, hide, bone, rng: random.Random):
    """刮皮石：一块斜躺的平石，上搭一张翻边的生皮，皮上放一把骨刮刀。"""
    c = Vector(pos)
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    s = Vector((-d.y, d.x, 0.0))
    fk.slab(p, c + Vector((0, 0, 0.14)), (0.95, 0.62, 0.3), stone, rng, yaw, 0.0, 0.06)
    grid = []
    for i in range(4):
        row = []
        for j in range(4):
            x, y = -0.55 + 1.1 * j / 3, -0.4 + 0.8 * i / 3
            inside = abs(x) < 0.42 and abs(y) < 0.27
            z = 0.31 + 0.02 * y if inside else 0.31 - 0.14 * max(abs(x) - 0.42, abs(y) - 0.27) / 0.13
            row.append(c + d * x + s * y + Vector((0, 0, z + rng.uniform(-0.01, 0.01))))
        grid.append(row)
    ft.panel(p, grid, 0.025, hide)
    fk.curved(p, [c - d * 0.22 + s * 0.05 + Vector((0, 0, 0.35)), c + Vector((0, 0, 0.36)), c + d * 0.24 - s * 0.06 + Vector((0, 0, 0.35))],
              bone, 0.03, 0.018, 2, 5)
