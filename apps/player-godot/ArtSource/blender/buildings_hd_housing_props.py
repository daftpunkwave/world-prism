"""居所（HD）生活杂物与御寒构件：雨水桶、柴垛、劈柴墩、晾衣绳与 T 形杆、保温炉管、长凳、货箱、雪铲、煤桶。

核心职责：给居所底层补上“有人在这里过冬”的证据——每件都有理由：柴垛与煤桶喂炉子、保温炉管排烟、
          雨水桶接落水管、晾衣绳朝向中继炉取暖一侧、雪铲靠门斗；全部低面数，细小件 facet。
交互契约：几何写入 frontier_kit.Piece；坐标为 Blender 局部（−Y 为正面）；炉管口写入 soot 点，挂点由调用方登记。
约束与禁忌：不写文字；随机数由调用方传入固定种子的 random.Random；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd_fixtures as fx
from frontier_kit import Piece
from kit_hd import faces_hexa
from buildings_hd_housing_parts import at, bbox, fbox


def rain_barrel(p: Piece, x: float, y: float, body: str, hoop: str, radius: float = 0.32, height: float = 0.92,
                lid: str | None = None) -> None:
    """木雨水桶：鼓腹桶身 + 两道铁箍 + 半块盖板。"""
    r, h = radius, height
    ft.lathe(p, [(0.0, 0.0), (r * 0.88, 0.0), (r, h * 0.5), (r * 0.9, h), (r * 0.82, h), (r * 0.82, h - 0.08), (0.0, h - 0.08)],
             body, 10, center=(x, y, 0), soft=True)
    for z in (h * 0.2, h * 0.8):
        k = r * (0.93 + 0.07 * math.sin(math.pi * z / h)) + 0.012
        ft.lathe(p, [(k - 0.015, z - 0.035), (k, z - 0.035), (k, z + 0.035), (k - 0.015, z + 0.035)], hoop, 10, center=(x, y, 0),
                 soft=False, loop=True)
    if lid:
        fbox(p, at(x, y, h, 0.3), (0, r * 0.35, 0.015), (r * 1.8, r * 0.9, 0.03), lid)


def drum(p: Piece, x: float, y: float, slot: str, radius: float = 0.29, height: float = 0.88) -> None:
    """铁皮油桶改的雨水桶：两道滚箍。"""
    r, h = radius, height
    ft.lathe(p, [(0.0, 0.0), (r, 0.0), (r, h * 0.32), (r * 1.04, h * 0.33), (r, h * 0.34), (r, h * 0.66), (r * 1.04, h * 0.67),
                 (r, h * 0.68), (r, h), (r * 0.92, h), (r * 0.92, h - 0.06), (0.0, h - 0.06)], slot, 12, center=(x, y, 0), soft=False)


def woodpile(p: Piece, m: Matrix, length: float, height: float, depth: float, slot: str, rng, spacing: float = 0.23) -> None:
    """柴垛（m：x 沿垛长、y 指向端面朝外、z 向上，垛体占 y∈[-depth,0]）：内芯 + 端面一层圆木与劈柴（三/四/五棱）。"""
    bbox(p, m, (length / 2, -depth / 2 - 0.02, height / 2 - 0.04), (length - 0.06, depth - 0.08, height - 0.08), slot)
    rows = max(1, int(height / (spacing * 0.86)))
    for r in range(rows):
        z = spacing * 0.5 + r * spacing * 0.86
        n = max(1, int((length - 0.05) / spacing))
        for i in range(n - (r % 2)):
            x = spacing * (0.55 + i + 0.5 * (r % 2)) + rng.uniform(-0.02, 0.02)
            if x > length - 0.1:
                continue
            seg = rng.choice((3, 4, 5, 5, 6))
            rad = spacing * rng.uniform(0.46, 0.56)
            zz = max(z, rad + 0.012) if r == 0 else z
            a = m @ Vector((x, -0.3, zz + rng.uniform(0.0, 0.02)))
            b = m @ Vector((x, rng.uniform(-0.01, 0.05), zz + rng.uniform(0.0, 0.02)))
            ft.sweep(p, [a, b], rad, slot, profile=ft.circle(seg, rng.uniform(0, math.tau)), soft=False)


def chopping_block(p: Piece, x: float, y: float, wood: str, metal: str) -> None:
    """劈柴墩 + 斜插的斧子。"""
    ft.lathe(p, [(0.0, 0.0), (0.25, 0.0), (0.23, 0.44), (0.0, 0.46)], wood, 8, center=(x, y, 0), soft=False)
    mm = at(x + 0.02, y, 0.46, 0.6) @ Matrix.Rotation(0.5, 4, "Y")
    fbox(p, mm, (0, 0, 0.3), (0.04, 0.03, 0.62), wood)
    fbox(p, mm, (0.06, 0, 0.02), (0.16, 0.02, 0.1), metal)


def tpost(p: Piece, x: float, y: float, height: float, arm: float, yaw: float, slot: str) -> list:
    """晾衣 T 形杆：立杆 + 横担 + 两根斜撑；返回横担两端挂点。"""
    m = at(x, y, 0.0, yaw)
    bbox(p, m, (0, 0, height / 2), (0.1, 0.1, height), slot)
    fbox(p, m, (0, 0, height - 0.05), (arm, 0.08, 0.08), slot)
    for side in (-1, 1):
        mm = m @ Matrix.Translation((side * 0.17, 0, height - 0.22)) @ Matrix.Rotation(side * math.radians(45), 4, "Y")
        fbox(p, mm, (0, 0, 0), (0.05, 0.05, 0.42), slot)
    return [m @ Vector((side * (arm / 2 - 0.05), 0, height - 0.02)) for side in (-1, 1)]


def clothesline(p: Piece, a, b, line: str, cloth: str, rng, count: int = 4, sag: float = 0.22) -> None:
    """晾衣绳（悬链）+ 几件晾晒衣物（薄板）。"""
    a, b = Vector(a), Vector(b)
    pts = [a.lerp(b, t) - Vector((0, 0, 4 * sag * t * (1 - t))) for t in (i / 8 for i in range(9))]
    ft.sweep(p, pts, 0.009, line, 4, soft=False)
    d = b - a
    yaw = math.atan2(d.y, d.x)
    for k in range(count):
        t = (k + 0.7 + rng.uniform(-0.15, 0.15)) / (count + 0.4)
        q = a.lerp(b, t) - Vector((0, 0, 4 * sag * t * (1 - t)))
        w, h = rng.uniform(0.38, 0.7), rng.uniform(0.45, 0.85)
        mm = at(q.x, q.y, q.z, yaw + rng.uniform(-0.12, 0.12)) @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "X")
        fbox(p, mm, (0, 0, -h / 2 + 0.01), (w, 0.012, h), cloth)


def stovepipe(p: Piece, x: float, y: float, z0: float, z1: float, slot: str, radius: float = 0.1, sleeve=None,
              flashing: Matrix | None = None, guys=(), cap: bool = True) -> Vector:
    """保温炉管：钢管 + 包保温层的加粗套管（两道箍）+ 斜坡上的泛水板与锥形领口 + 防雨帽（三脚）+ 拉线；返回管口点。"""
    r = radius
    prof = [(r, z0)]
    if sleeve:
        s0, s1 = sleeve
        prof += [(r, s0), (r * 1.75, s0 + 0.02), (r * 1.75, s1 - 0.02), (r, s1)]
    prof += [(r, z1 - 0.06), (r * 1.18, z1 - 0.05), (r * 1.18, z1), (r * 0.92, z1), (r * 0.92, z1 - 0.3)]
    ft.lathe(p, prof, slot, 10, center=(x, y, 0), soft=True)
    if sleeve:
        for zz in (s0 + 0.12, s1 - 0.12):
            k = r * 1.75 + 0.012
            ft.lathe(p, [(k - 0.02, zz - 0.03), (k, zz - 0.03), (k, zz + 0.03), (k - 0.02, zz + 0.03)], slot, 10, center=(x, y, 0),
                     soft=False, loop=True)
    if flashing is not None:
        fbox(p, flashing, (0, 0, 0.012), (r * 7, r * 7, 0.02), slot)
        base = flashing @ Vector((0, 0, 0))
        ft.lathe(p, [(r * 2.2, base.z - 0.1), (r * 2.2, base.z + 0.06), (r * 1.15, base.z + 0.3), (r * 1.05, base.z + 0.34)], slot, 10,
                 center=(x, y, 0), soft=True)
    if cap:
        ft.lathe(p, [(0.0, z1 + 0.12), (r * 2.4, z1 + 0.12), (r * 2.3, z1 + 0.16), (0.0, z1 + 0.36)], slot, 10, center=(x, y, 0),
                 soft=False)
        for k in range(3):
            ang = math.tau * k / 3 + 0.3
            ft.tube(p, (x + math.cos(ang) * r * 0.95, y + math.sin(ang) * r * 0.95, z1 - 0.04),
                    (x + math.cos(ang) * r * 1.5, y + math.sin(ang) * r * 1.5, z1 + 0.14), 0.012, slot, 4, soft=False)
    collar = Vector((x, y, z1 - 0.4))
    for g in guys:
        g = Vector(g)
        ft.tube(p, collar, g, 0.007, slot, 3, soft=False)
        fbox(p, at(g.x, g.y, g.z), (0, 0, 0), (0.08, 0.08, 0.03), slot)
    if guys:
        ft.lathe(p, [(r * 1.0, collar.z - 0.03), (r * 1.2, collar.z - 0.03), (r * 1.2, collar.z + 0.03), (r * 1.0, collar.z + 0.03)],
                 slot, 10, center=(x, y, 0), soft=False, loop=True)
    mouth = Vector((x, y, z1 + 0.1))
    p.soot_points.append(tuple(mouth))
    return mouth


def bench(p: Piece, x: float, y: float, yaw: float, length: float, slot: str) -> None:
    m = at(x, y, 0.0, yaw)
    bbox(p, m, (0, 0, 0.44), (length, 0.36, 0.06), slot)
    for side in (-1, 1):
        fbox(p, m, (side * (length / 2 - 0.15), 0, 0.21), (0.08, 0.3, 0.42), slot)
    fbox(p, m, (0, 0.1, 0.14), (length - 0.3, 0.05, 0.05), slot)


def crate(p: Piece, x: float, y: float, z: float, size, yaw: float, slot: str) -> None:
    sx, sy, sz = size
    m = at(x, y, z, yaw)
    bbox(p, m, (0, 0, sz / 2), (sx, sy, sz), slot)
    for zz in (0.06, sz - 0.06):
        fbox(p, m, (0, 0, zz), (sx + 0.025, sy + 0.025, 0.06), slot)


def shovel(p: Piece, x: float, y: float, yaw: float, wood: str, metal: str) -> None:
    """靠墙的雪铲：斜靠的木柄 + 宽铲面。"""
    m = at(x, y, 0.03, yaw) @ Matrix.Rotation(-0.22, 4, "X")
    fbox(p, m, (0, 0, 0.82), (0.04, 0.04, 1.1), wood)
    fbox(p, m, (0, 0, 1.4), (0.16, 0.035, 0.035), wood)
    fbox(p, m, (0, 0.01, 0.18), (0.5, 0.02, 0.36), metal)


def scuttle(p: Piece, x: float, y: float, slot: str) -> None:
    """煤桶（门边）：收口铁桶 + 提梁。"""
    ft.lathe(p, [(0.0, 0.0), (0.17, 0.0), (0.2, 0.32), (0.18, 0.34), (0.0, 0.3)], slot, 8, center=(x, y, 0), soft=False)
    ft.sweep(p, [Vector((x - 0.19, y, 0.32)), Vector((x, y, 0.52)), Vector((x + 0.19, y, 0.32))], 0.01, slot, 4, soft=False)


def coal_bin(p: Piece, x: float, y: float, yaw: float, wood: str, metal: str, w: float = 0.9, d: float = 0.6) -> None:
    """靠墙煤箱：木箱体（后高前低）+ 斜铁皮盖 + 前下方取煤口挡板。"""
    m = at(x, y, 0.0, yaw)
    hb, hf = 0.8, 0.6
    corners = [m @ Vector((sx * w / 2, sy * d / 2, sz)) for sz, sy in ((0.0, -1), (0.0, 1), (hf, -1), (hb, 1)) for sx in (-1, 1)]
    faces_hexa(p, corners, wood)
    lid = m @ Matrix.Translation((0, 0, (hf + hb) / 2 + 0.02)) @ Matrix.Rotation(math.atan2(hb - hf, d), 4, "X")
    fbox(p, lid, (0, 0, 0), (w + 0.08, math.hypot(d, hb - hf) + 0.06, 0.025), metal)
    fbox(p, m, (0, -d / 2 - 0.01, 0.2), (w * 0.5, 0.02, 0.26), metal)
    for sx in (-1, 1):
        fbox(p, m, (sx * (w / 2 - 0.03), -d / 2 - 0.015, hf / 2), (0.05, 0.03, hf), wood)


def sack(p: Piece, x: float, y: float, z: float, yaw: float, slot: str) -> None:
    dk.sandbag(p, (x, y, z + 0.12), yaw, slot, size=(0.62, 0.38, 0.24))


def lamp(p: Piece, m: Matrix, x: float, z: float, slot: str, reach: float = 0.45) -> None:
    fx.wall_lamp(p, m, x, z, slot, reach)


def strut(p: Piece, a, b, w: float, h: float, slot: str, up=(0.0, 0.0, 1.0)) -> None:
    """两点间不倒角方料（梯梁、拉杆）：截面 w 沿 up×轴向、h 沿 up 方向。"""
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    side = Vector(up).cross(ax).normalized()
    nz = ax.cross(side)
    c = (a + b) / 2
    m = Matrix(((ax.x, side.x, nz.x, c.x), (ax.y, side.y, nz.y, c.y), (ax.z, side.z, nz.z, c.z), (0, 0, 0, 1)))
    fbox(p, m, (0, 0, 0), ((b - a).length, w, h), slot)


def roof_ladder(p: Piece, a, b, normal, slot: str, width: float = 0.42, rung: float = 0.36, lift: float = 0.09) -> None:
    """屋面爬梯（扫烟囱、清雪用）：两根梯梁 + 横档 + 两端支脚；a 檐口端、b 上端，均为坡面上的点。"""
    a, b, n = Vector(a), Vector(b), Vector(normal).normalized()
    d = b - a
    side = d.cross(n).normalized() * (width / 2)
    for s in (-1, 1):
        strut(p, a + n * lift + side * s, b + n * lift + side * s, 0.05, 0.035, slot, n)
        for q in (a + d * 0.06, b - d * 0.06):
            strut(p, q + side * s, q + side * s + n * lift, 0.04, 0.04, slot, d)
    k = int(d.length / rung)
    for i in range(1, k):
        q = a + d * (i / k) + n * (lift + 0.02)
        strut(p, q - side, q + side, 0.03, 0.03, slot, n)


def snow_guard(p: Piece, a, b, normal, slot: str, every: float = 1.1) -> None:
    """檐口挡雪杆：一根圆杆架在坡面支架上，防止积雪整片滑落砸坏檐沟和门廊。"""
    a, b, n = Vector(a), Vector(b), Vector(normal).normalized()
    ft.tube(p, a + n * 0.13, b + n * 0.13, 0.022, slot, 6, soft=True)
    d = b - a
    k = max(1, int(d.length / every))
    for i in range(k + 1):
        q = a.lerp(b, (0.04 + 0.92 * i / k))
        strut(p, q, q + n * 0.15, 0.04, 0.012, slot, d)
