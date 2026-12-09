"""城建高精度建筑（工坊）的工业构件与器物：钢格工业窗、吊挂推拉门扇、工字钢、通风帽、工作台、皮带砂轮机、
车床、两轮手推车、废料斗与齿轮图形牌。

核心职责：给工坊补上“在干活”的细节——多格钢窗配石窗台与拱心石过梁、带斜撑与滚轮的吊挂木门扇、
          吊运单轨用的工字钢截面、屋面旋转通风帽、带台钳与工具板的工作台、由墙上天轴皮带带动的砂轮机、
          门内可见的车床、装着钢管的两轮手推车、装满废铁的料斗，以及只用几何图形（齿轮）的招牌。
交互契约：几何写入 frontier_kit.Piece；墙面坐标系沿用 kit_architecture / kit_hd.wall_frame（x 沿墙、y 外法线、z 向上）；
          器物以底面中心 base + 偏航 yaw 定位，局部 +Y 指向靠墙一侧；玻璃（窗、灯）经 mark_glass 标记；随机数由调用方传入。
约束与禁忌：不写可读文字；细小件 facet 省面；构件闭合；几何不低于 z=0；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_core_parts as cp
import buildings_hd_works_parts as wk
import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece


def i_profile(h: float, f: float, tf: float = 0.02, tw: float = 0.014):
    """工字钢截面（x 为腹板方向、y 为翼缘方向），供 ft.sweep 使用。"""
    a, b = h / 2, f / 2
    return [(-a, -b), (-a, b), (-a + tf, b), (-a + tf, tw / 2), (a - tf, tw / 2), (a - tf, b), (a, b), (a, -b), (a - tf, -b),
            (a - tf, -tw / 2), (-a + tf, -tw / 2), (-a + tf, -b)]


def i_beam(p: Piece, a, b, slot: str, h: float = 0.3, f: float = 0.16, web_dir=UP) -> None:
    ft.sweep(p, [Vector(a), Vector(b)], 1.0, slot, profile=i_profile(h, f), soft=False, normal_hint=Vector(web_dir))


def industrial_window(p: Piece, m: Matrix, x: float, sill: float, w: float, h: float, metal: str, stone: str,
                      cols: int = 4, rows: int = 3, recess: float = 0.16) -> None:
    """钢格工业窗（墙面坐标系，洞口由 wall_segment 的 open 洞留出）：玻璃 + 钢格 + 外框、挑出石窗台、过梁与拱心石。"""
    out = m.to_3x3() @ Vector((0, 1, 0))
    y = -recess
    c = [m @ Vector(q) for q in ((x - w / 2, y, sill), (x + w / 2, y, sill), (x + w / 2, y, sill + h), (x - w / 2, y, sill + h))]
    wk.glaze(p, c, metal, cols, rows, outward=out, bar=0.04, depth=0.05, rim=0.07)
    hd.oblock(p, m, (x, 0.06, sill - 0.06), (w + 0.26, 0.2, 0.12), stone)
    hd.oblock(p, m, (x, 0.035, h + sill + 0.17), (w + 0.36, 0.07, 0.34), stone)
    hd.oblock(p, m, (x, 0.06, h + sill + 0.2), (0.28, 0.1, 0.42), stone)


def sliding_leaf(p: Piece, m: Matrix, x0: float, x1: float, z0: float, z1: float, y: float, wood: str, metal: str,
                 handle_left: bool = False) -> None:
    """吊挂推拉门扇（墙面坐标系，门扇在墙外 y 处）：木板芯 + 边梃与三道冒头 + 上下两组斜撑 + 吊轮与把手。"""
    out = m.to_3x3() @ Vector((0, 1, 0))
    w, xc, zc = x1 - x0, (x0 + x1) / 2, (z0 + z1) / 2
    hd.oblock(p, m, (xc, y, zc), (w, 0.06, z1 - z0), wood)
    for xx in (x0 + 0.08, x1 - 0.08):
        hd.oblock(p, m, (xx, y + 0.04, zc), (0.16, 0.03, z1 - z0), wood, facet=True)
    for zz in (z0 + 0.1, zc, z1 - 0.1):
        hd.oblock(p, m, (xc, y + 0.045, zz), (w - 0.3, 0.03, 0.18), wood, facet=True)
    for za, zb in ((z0 + 0.2, zc - 0.1), (zc + 0.1, z1 - 0.2)):
        cp.beam(p, m @ Vector((x0 + 0.18, y + 0.04, za)), m @ Vector((x1 - 0.18, y + 0.04, zb)), 0.14, 0.028, wood, facet=True, up=out)
    for xx in (x0 + 0.3, x1 - 0.3):
        hd.oblock(p, m, (xx, y, z1 + 0.1), (0.12, 0.025, 0.26), metal, facet=True)
        ft.lathe(p, [(0.0, -0.03), (0.08, -0.03), (0.08, 0.03), (0.0, 0.03)], metal, 10,
                 matrix=dk.axis(m @ Vector((xx, y, z1 + 0.2)), out), soft=False)
        hd.oblock(p, m, (xx, y + 0.06, z0 + 0.12), (0.18, 0.02, 0.12), metal, facet=True)
    hx = x0 + 0.25 if handle_left else x1 - 0.25
    ft.tube(p, m @ Vector((hx, y + 0.1, zc - 0.3)), m @ Vector((hx, y + 0.1, zc + 0.3)), 0.018, metal, 5, soft=False)
    for dz in (-0.3, 0.3):
        ft.tube(p, m @ Vector((hx, y + 0.03, zc + dz)), m @ Vector((hx, y + 0.11, zc + dz)), 0.014, metal, 4, soft=False)


def cowl(p: Piece, base, metal: str) -> None:
    """屋面旋转通风帽：方座泛水 + 颈管 + 鼓形帽 + 腰箍。"""
    x, y, z = base
    hd.oblock(p, Matrix.Translation((x, y, z)), (0, 0, 0.1), (0.55, 0.55, 0.2), metal, facet=True)
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.16, 0.5), (0.27, 0.55), (0.33, 0.66), (0.3, 0.8), (0.16, 0.88), (0.04, 0.9), (0.0, 0.9)],
             metal, 12, center=(x, y, z + 0.1), soft=True)
    cp.hoop(p, (x, y, z + 0.1), 0.33, metal, 0.66, 0.05, 0.015, 12)


def workbench(p: Piece, base, yaw: float, length: float, wood: str, metal: str) -> Matrix:
    """钳工台：厚台面 + 四腿 + 下层搁板 + 后挡板工具板（挂扳手锉刀）+ 左端台钳 + 零件箱与锤子。返回局部坐标系。"""
    m = ft.place(base, yaw)
    L2, D = length / 2, 0.7
    hd.oblock(p, m, (0, 0, 0.88), (length, D, 0.08), wood)
    for sx in (-1, 1):
        for sy in (-1, 1):
            hd.oblock(p, m, (sx * (L2 - 0.08), sy * (D / 2 - 0.08), 0.42), (0.09, 0.09, 0.84), wood)
        hd.oblock(p, m, (sx * (L2 - 0.08), 0, 0.2), (0.06, D - 0.16, 0.06), wood, facet=True)
    hd.oblock(p, m, (0, 0, 0.24), (length - 0.1, D - 0.1, 0.03), wood, facet=True)
    hd.oblock(p, m, (0, D / 2 - 0.03, 1.25), (length, 0.04, 0.66), wood, facet=True)
    for k in range(5):
        hd.oblock(p, m, (-L2 + 0.75 + k * 0.2, D / 2 - 0.07, 1.3 - 0.04 * (k % 2)), (0.04, 0.02, 0.28 + 0.06 * (k % 3)), metal, facet=True)
    vx = -L2 + 0.32
    hd.oblock(p, m, (vx, -D / 2 + 0.02, 1.0), (0.26, 0.12, 0.16), metal)
    hd.oblock(p, m, (vx, -D / 2 - 0.12, 1.0), (0.26, 0.07, 0.16), metal)
    ft.tube(p, m @ Vector((vx, -D / 2 - 0.1, 0.96)), m @ Vector((vx, -D / 2 - 0.3, 0.96)), 0.02, metal, 6, soft=False)
    ft.tube(p, m @ Vector((vx - 0.15, -D / 2 - 0.3, 0.96)), m @ Vector((vx + 0.15, -D / 2 - 0.3, 0.96)), 0.012, metal, 4, soft=False)
    cp.crate(p, tuple(m @ Vector((0.1, 0.08, 0.92))), (0.4, 0.3, 0.16), yaw, wood)
    ft.tube(p, m @ Vector((-0.35, -0.15, 0.94)), m @ Vector((-0.05, -0.2, 0.94)), 0.016, wood, 5, soft=False)
    hd.oblock(p, m @ Matrix.Rotation(-0.16, 4, "Z"), (-0.02, -0.21, 0.95), (0.05, 0.14, 0.05), metal, facet=True)
    return m


def grinder(p: Piece, base, metal: str, spindle_dir=(0.0, 1.0)) -> Vector:
    """皮带砂轮机（立在台面上）：底座 + 主轴壳 + 前端砂轮与护罩 + 后端皮带轮。返回皮带轮中心。"""
    b = Vector(base)
    d = Vector((spindle_dir[0], spindle_dir[1], 0.0)).normalized()
    hd.oblock(p, ft.place(b, math.atan2(d.y, d.x)), (0, 0, 0.09), (0.3, 0.14, 0.18), metal)
    c = b + UP * 0.24
    ft.tube(p, c - d * 0.2, c + d * 0.2, 0.055, metal, 10, soft=True)
    wheel = c - d * 0.26
    ft.lathe(p, [(0.0, -0.02), (0.13, -0.02), (0.13, 0.02), (0.0, 0.02)], metal, 14, matrix=dk.axis(wheel, d), soft=False)
    hd.oblock(p, ft.place(wheel + UP * 0.05, math.atan2(d.y, d.x)), (0, 0, 0), (0.08, 0.06, 0.2), metal, facet=True)
    pulley = c + d * 0.25
    ft.lathe(p, [(0.0, -0.025), (0.08, -0.025), (0.065, 0.0), (0.08, 0.025), (0.0, 0.025)], metal, 12, matrix=dk.axis(pulley, d), soft=False)
    return pulley


def belt(p: Piece, a, b, slot: str, axis, width: float = 0.06) -> None:
    """平皮带：宽度沿皮带轮轴向。"""
    w = width / 2
    ft.sweep(p, [Vector(a), Vector(b)], 1.0, slot, profile=[(-w, -0.004), (w, -0.004), (w, 0.004), (-w, 0.004)], soft=False,
             normal_hint=Vector(axis))


def lathe_machine(p: Piece, base, yaw: float, metal: str) -> None:
    """车床：两只柜脚 + 床身导轨 + 主轴箱 + 卡盘 + 刀架拖板 + 尾座。局部 x 为床身方向。"""
    m = ft.place(base, yaw)
    for sx in (-0.75, 0.75):
        hd.oblock(p, m, (sx, 0, 0.4), (0.42, 0.5, 0.8), metal)
    hd.oblock(p, m, (0, 0, 0.88), (2.0, 0.36, 0.16), metal)
    hd.oblock(p, m, (-0.78, 0, 1.15), (0.46, 0.44, 0.4), metal)
    ft.lathe(p, [(0.0, 0.0), (0.13, 0.0), (0.13, 0.1), (0.0, 0.1)], metal, 12, matrix=dk.axis(m @ Vector((-0.55, 0, 1.15)), m.to_3x3() @ Vector((1, 0, 0))),
             soft=False)
    hd.oblock(p, m, (0.05, -0.04, 1.04), (0.3, 0.42, 0.14), metal)
    hd.oblock(p, m, (0.05, 0.0, 1.16), (0.14, 0.14, 0.1), metal, facet=True)
    hd.oblock(p, m, (0.78, 0, 1.08), (0.26, 0.28, 0.28), metal)
    ft.tube(p, m @ Vector((0.62, 0, 1.12)), m @ Vector((0.4, 0, 1.12)), 0.03, metal, 6, soft=False)


def spoked_wheel(p: Piece, hub, axis, radius: float, wood: str, metal: str, spokes: int = 8) -> None:
    dk.ring(p, hub, axis, radius, 0.035, wood, 16, 5)
    m = dk.axis(hub, axis)
    for k in range(spokes):
        a = 2 * math.pi * k / spokes
        ft.tube(p, m @ Vector((0, 0, 0)), m @ Vector((math.cos(a) * radius, math.sin(a) * radius, 0)), 0.016, wood, 4, soft=False)
    ft.lathe(p, [(0.0, -0.08), (0.07, -0.08), (0.07, 0.08), (0.0, 0.08)], metal, 10, matrix=m, soft=False)


def handcart(p: Piece, base, yaw: float, wood: str, metal: str, load: bool = True) -> None:
    """两轮手推车：板车厢 + 两只辐条木轮 + 车轴 + 前伸车把与撑脚；车上捆着几根钢管。局部 +X 为车把方向。"""
    m = ft.place(base, yaw)
    hd.oblock(p, m, (0, 0, 0.66), (1.5, 0.9, 0.05), wood)
    for sy in (-1, 1):
        hd.oblock(p, m, (0, sy * 0.45, 0.78), (1.5, 0.04, 0.2), wood, facet=True)
        spoked_wheel(p, m @ Vector((-0.1, sy * 0.58, 0.47)), m.to_3x3() @ Vector((0, 1, 0)), 0.43, wood, metal)
        ft.tube(p, m @ Vector((0.6, sy * 0.3, 0.64)), m @ Vector((1.55, sy * 0.25, 0.5)), 0.025, wood, 6, soft=False)
        ft.tube(p, m @ Vector((0.6, sy * 0.3, 0.62)), m @ Vector((0.62, sy * 0.3, 0.02)), 0.02, wood, 5, soft=False)
    hd.oblock(p, m, (-0.73, 0, 0.78), (0.04, 0.9, 0.2), wood, facet=True)
    ft.tube(p, m @ Vector((-0.1, -0.62, 0.47)), m @ Vector((-0.1, 0.62, 0.47)), 0.025, metal, 6, soft=False)
    if load:
        for k, (yy, zz, r) in enumerate(((-0.25, 0.75, 0.06), (-0.08, 0.75, 0.05), (0.1, 0.75, 0.07), (-0.16, 0.86, 0.05),
                                         (0.02, 0.87, 0.06))):
            ft.tube(p, m @ Vector((-0.95, yy, zz)), m @ Vector((1.0, yy, zz)), r, metal, 8, soft=False)
        ft.sweep(p, [m @ Vector((0.3, -0.46, 0.68)), m @ Vector((0.3, -0.2, 0.95)), m @ Vector((0.3, 0.2, 0.95)),
                     m @ Vector((0.3, 0.46, 0.68))], 0.012, wood, 4, soft=False)


def skip_bin(p: Piece, base, yaw: float, metal: str, scrap: str, rng: random.Random) -> None:
    """废料斗：上大下小的开口钢斗（四壁 + 底板 + 滑橇 + 吊耳），斗内废钢管、钢板与碎块。"""
    m = ft.place(base, yaw)
    bx, by, tx, ty, z0, z1, t = 0.7, 0.45, 0.95, 0.58, 0.18, 1.0, 0.05

    def P(x, y, z):
        return m @ Vector((x, y, z))

    for sy in (-1, 1):
        hd.faces_hexa(p, [P(-bx, sy * by, z0), P(bx, sy * by, z0), P(-bx, sy * (by - t), z0), P(bx, sy * (by - t), z0),
                          P(-tx, sy * ty, z1), P(tx, sy * ty, z1), P(-tx, sy * (ty - t), z1), P(tx, sy * (ty - t), z1)], metal)
        ft.tube(p, P(-tx - 0.02, sy * ty * 0.5, z1 - 0.15), P(-tx - 0.14, sy * ty * 0.5, z1 - 0.15), 0.035, metal, 6, soft=False)
        ft.tube(p, P(tx + 0.02, sy * ty * 0.5, z1 - 0.15), P(tx + 0.14, sy * ty * 0.5, z1 - 0.15), 0.035, metal, 6, soft=False)
    for sx in (-1, 1):
        hd.faces_hexa(p, [P(sx * bx, -by, z0), P(sx * (bx - t), -by, z0), P(sx * bx, by, z0), P(sx * (bx - t), by, z0),
                          P(sx * tx, -ty, z1), P(sx * (tx - t), -ty, z1), P(sx * tx, ty, z1), P(sx * (tx - t), ty, z1)], metal)
    hd.oblock(p, m, (0, 0, z0 + 0.03), (2 * bx, 2 * by, 0.06), metal)
    for sy in (-0.3, 0.3):
        hd.oblock(p, m, (0, sy, z0 / 2), (2 * bx + 0.3, 0.12, z0), metal)
    hd.oblock(p, m, (0, 0, 0.75), (1.45, 0.88, 0.4), scrap, facet=True)
    for k in range(5):
        a = rng.uniform(-0.6, 0.6)
        q0 = P(rng.uniform(-0.6, 0.6), rng.uniform(-0.3, 0.3), 0.8)
        ft.tube(p, q0, q0 + Vector((math.cos(yaw + a) * 0.9, math.sin(yaw + a) * 0.9, rng.uniform(0.2, 0.55))), rng.uniform(0.03, 0.06),
                metal, 6, soft=False)
    for k in range(3):
        hd.oblock(p, ft.place(P(rng.uniform(-0.5, 0.5), rng.uniform(-0.2, 0.2), 1.0), yaw + rng.uniform(-1, 1), rng.uniform(-0.5, 0.5),
                              rng.uniform(-0.4, 0.4)), (0, 0, 0), (0.6, 0.4, 0.02), metal, facet=True)
    dk.rubble(p, tuple(P(0, 0, 0)), 0.5, scrap, rng, count=6, size=(0.15, 0.3), flat=0.6, z=0.95)


def cog_sign(p: Piece, m: Matrix, x: float, z: float, r: float, slot: str, standoff: float = 0.12, teeth: int = 8) -> None:
    """齿轮图形牌（墙面坐标系）：齿盘 + 齿 + 轴孔环，表示“工坊”，不写字。"""
    c = m @ Vector((x, standoff, z))
    out = m.to_3x3() @ Vector((0, 1, 0))
    ax = dk.axis(c, out)
    ft.lathe(p, [(0.0, 0.0), (r, 0.0), (r, 0.05), (0.0, 0.05)], slot, 16, matrix=ax, soft=False)
    for k in range(teeth):
        a = 2 * math.pi * k / teeth
        hd.oblock(p, ax @ Matrix.Rotation(a, 4, "Z"), (r + 0.06, 0, 0.025), (0.14, 0.13, 0.05), slot, facet=True)
    ft.lathe(p, [(r * 0.25, 0.05), (r * 0.42, 0.05), (r * 0.42, 0.09), (r * 0.25, 0.09)], slot, 12, matrix=ax, soft=False, loop=True)
