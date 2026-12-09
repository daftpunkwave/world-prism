"""公库/食堂（HD）的粮仓翼与装卸台：架高地面的石砌底层 + 搭接木板上层 + 40° 木瓦顶，前山墙吊货梁与吊货雨罩，
装卸台上的粮袋垛、过磅秤、货箱与搬运车，台前停着装满粮袋的双轮手推车。

核心职责：给 buildings_hd_canteen 补上“公库”的一半——粮食从哪来、怎么进仓：底层大门对着 1 米高装卸台，
          二层装货门两扇门板翻开贴墙、门内可见粮袋，屋脊下伸出吊货梁、滑轮与正在吊起的一袋粮；
          底层只开带铁栅的窄窗，勒脚留通风箅（防潮防鼠），上层窗带挡板。
交互契约：granary(p, rng) / dock(p, rng) 把几何写入同一 Piece（槽：p.wall 石块 / p.roof 瓦楞铁皮金属件 / p.trim 木板），
          坐标与厨房大厅一致（粮仓 x 1.6..6.6、y −1.0..6.75，西墙与厨房东墙背靠背）。
约束与禁忌：东檐沟外缘不超出 x = 7.25；不写文字；随机数只用调用方给的 rng；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_core_parts as parts
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from kit_architecture import Opening

GX0, GX1, GY0, GY1 = 1.6, 6.6, -1.0, 6.75
GCX, GCY, GW, GD = (GX0 + GX1) / 2, (GY0 + GY1) / 2, GX1 - GX0, GY1 - GY0
GZP, GZM, GZE = 1.0, 4.2, 7.2
PITCH, OVER, RT = 40.0, 0.4, 0.14
DX0, DX1, DY0 = 1.75, 6.55, -3.2


def granary(p, rng: random.Random) -> None:
    corners = [(GX0, GY0), (GX1, GY0), (GX1, GY1), (GX0, GY1)]
    lower = [[Opening(2.5, 2.0, 0.0, 2.6, "door")], [Opening(o, 0.6, 1.8, 0.8) for o in (1.8, 4.0, 6.2)],
             [Opening(2.5, 0.6, 1.8, 0.8)], [Opening(1.1, 0.6, 1.8, 0.8)]]
    upper = [[Opening(0.6, 0.6, 0.9, 0.8), Opening(2.5, 1.4, 0.0, 2.0, "open"), Opening(4.4, 0.6, 0.9, 0.8)],
             [Opening(o, 0.8, 0.9, 0.9, "shutter") for o in (1.8, 4.0, 6.2)], [Opening(2.5, 0.8, 0.9, 0.9, "shutter")], []]
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        kit.wall_segment(p, a, b, GZP, GZM - GZP, 0.45, lower[i])
        with parts.slots_as(p, wall=p.trim):
            kit.wall_segment(p, a, b, GZM, GZE - GZM, 0.2, upper[i])
        m = hd.wall_frame(a, b)
        length = (Vector(b) - Vector(a)).length
        holes = []
        for o in upper[i]:
            extra = o.width / 2 + 0.14 if o.kind == "shutter" else 0.1
            holes.append((o.offset - o.width / 2 - extra, o.offset + o.width / 2 + extra, GZM + o.sill - 0.14, GZM + o.sill + o.height + 0.24))
        fx.clapboard(p, m, 0.08, length - 0.08, GZM + 0.12, GZE - 0.2, p.trim, 0.22, 0.03, holes)
        # 底层窄窗加竖铁栅。
        for o in lower[i]:
            if o.kind != "window":
                continue
            for k in range(3):
                x = o.offset - o.width / 2 + o.width * (k + 1) / 4
                ft.tube(p, m @ Vector((x, 0.05, GZP + o.sill)), m @ Vector((x, 0.05, GZP + o.sill + o.height)), 0.014, p.roof, 5, soft=False)
    for cx, cy in corners:
        parts.box(p, (cx, cy, (GZM + GZE) / 2), (0.16, 0.16, GZE - GZM), p.trim, facet=True)
    parts.box(p, (GCX, GCY, GZP + 0.05), (GW - 0.6, GD - 0.6, 0.1), p.wall, facet=True)
    parts.box(p, (GCX, GCY, GZM + 0.05), (GW - 0.3, GD - 0.3, 0.1), p.trim, facet=True)
    outline = hd.outline_rect(GW, GD, (GCX, GCY))
    hd.band(p, outline, hd.plinth_profile(GZP + 0.05, 0.12), p.wall)
    hd.band(p, outline, [(-0.05, 0.0), (0.11, 0.0), (0.11, 0.24), (-0.05, 0.24)], p.trim, z=GZM - 0.14)
    hd.band(p, outline, [(-0.05, 0.0), (0.07, 0.0), (0.07, 0.2), (-0.05, 0.2)], p.trim, z=GZE - 0.2)
    # 勒脚通风箅（架空地面防潮防鼠）。
    for x, y, n in [(GX1, y, (1, 0)) for y in (0.4, 2.9, 5.4)] + [(x, GY1, (0, 1)) for x in (2.6, 5.6)]:
        q = Vector((x + n[0] * 0.13, y + n[1] * 0.13, 0.5))
        parts.box(p, q, (0.03 if n[0] else 0.5, 0.5 if n[0] else 0.03, 0.24), p.roof, facet=True)
        for k in (-1, 0, 1):
            parts.box(p, q + Vector((n[0] * 0.02 + n[1] * 0.13 * k, n[1] * 0.02 + n[0] * 0.13 * k, 0)), (0.025, 0.025, 0.24), p.roof, facet=True)
    # 楼层梁拉杆的 X 形铁锚板（木楼板拉住石墙）。
    for q, yaw in [((GX1 + 0.03, y, GZM - 0.35), math.pi / 2) for y in (0.6, 2.9, 5.2)] + [((x, GY1 + 0.03, GZM - 0.35), 0.0) for x in (2.4, 5.8)]:
        for r in (0.785, -0.785):
            parts.box(p, q, (0.5, 0.025, 0.06), p.roof, yaw=yaw, facet=True, pitch=r)
        parts.box(p, q, (0.09, 0.05, 0.09), p.roof, yaw=yaw, facet=True)
    _roof(p, rng)
    _hoist(p, rng)


def _roof(p, rng) -> None:
    with parts.slots_as(p, wall=p.trim, roof=p.trim):
        kit.gable_roof(p, GW, GD, GZE, PITCH, overhang=OVER, thickness=RT, ridge_along_x=False, origin=(GCX, GCY))
    fx.gable_courses(p, GW, GD, GZE, PITCH, OVER, RT, p.trim, origin=(GCX, GCY), ridge_along_x=False, kind="courses",
                     course=0.36, tile=0.55, rng=rng, lift=0.04)
    rise = GW / 2 * math.tan(math.radians(PITCH))
    fx.louver(p, hd.wall_frame((GX1, GY1), (GX0, GY1)), GW / 2, GZE + rise * 0.4, 0.9, 0.7, p.trim)
    eave_z = GZE - OVER * math.tan(math.radians(PITCH))
    x = GCX + GW / 2 + OVER + 0.06
    fx.gutter(p, (x, GY0 - OVER, eave_z - 0.07), (x, GY1 + OVER, eave_z - 0.07), p.roof, 0.085)
    for y in (GY0 + 0.3, GY1 - 0.3):
        fx.downpipe(p, (x, y, eave_z - 0.1), (GX1, y), 0.12, (1, 0), p.roof, 0.05, 0.2)
    # 屋脊铁皮压条（木瓦屋脊防漏）。
    parts.box(p, (GCX, GCY, GZE + rise + RT + 0.1), (0.36, GD + 2 * OVER, 0.08), p.roof, facet=True)


def _hoist(p, rng) -> None:
    """吊货：穿出山墙的吊货梁、小双坡雨罩、滑轮与吊绳、半空中一袋粮；二层装货门板翻开贴墙、门内粮袋。"""
    zb = 8.35
    tip = GY0 - 1.2
    parts.beam(p, (GCX, GY0 + 0.8, zb), (GCX, GY0 - 1.38, zb), 0.2, 0.24, p.trim)
    th = math.radians(36)
    for s in (-1, 1):
        hd.oblock(p, Matrix.Translation((GCX + s * 0.36, GY0 - 0.72, zb + 0.5)) @ Matrix.Rotation(s * th, 4, "Y"), (0, 0, 0),
                  (0.86, 1.5, 0.05), p.trim)
    parts.box(p, (GCX, GY0 - 0.72, zb + 0.78), (0.1, 1.55, 0.08), p.roof, facet=True)
    for s in (-1, 1):
        parts.beam(p, (GCX + s * 0.7, GY0 - 0.02, zb + 0.18), (GCX + s * 0.05, GY0 - 1.4, zb + 0.66), 0.05, 0.08, p.trim, facet=True)
    ax = dk.axis((GCX, tip, zb - 0.28), (1, 0, 0))
    ft.lathe(p, [(0.0, -0.05), (0.17, -0.05), (0.15, 0.0), (0.17, 0.05), (0.0, 0.05)], p.roof, 12, matrix=ax, soft=True)
    for dx in (-0.07, 0.07):
        parts.box(p, (GCX + dx, tip, zb - 0.17), (0.02, 0.1, 0.32), p.roof, facet=True)
    sack_top = 4.5
    ft.tube(p, (GCX, tip - 0.16, zb - 0.3), (GCX, tip - 0.16, sack_top), 0.016, p.trim, 5, soft=False)
    parts.sack(p, (GCX, tip - 0.16, sack_top - 0.74), p.trim, rng, 0.72, 0.26)
    ft.tube(p, (GCX, tip + 0.16, zb - 0.3), (GCX + 0.25, GY0 + 0.3, GZM + 1.15), 0.016, p.trim, 5, soft=False)
    for s in (-1, 1):
        x = GCX + s * (0.7 + 0.37)
        parts.box(p, (x, GY0 - 0.1, GZM + 1.0), (0.7, 0.05, 1.95), p.trim)
        for z in (GZM + 0.45, GZM + 1.55):
            parts.box(p, (x - s * 0.15, GY0 - 0.135, z), (0.42, 0.02, 0.06), p.roof, facet=True)
    parts.box(p, (GCX, GY0 - 0.06, GZM + 1.0), (1.5, 0.06, 0.08), p.trim, facet=True)
    parts.sack_lying(p, (GCX - 0.3, GY0 + 0.55, GZM + 0.25), 0.1, p.trim, rng)
    parts.sack_lying(p, (GCX + 0.35, GY0 + 0.7, GZM + 0.25), -0.15, p.trim, rng)
    parts.sack(p, (GCX + 0.05, GY0 + 0.95, GZM + 0.1), p.trim, rng)


# ---------------------------------------------------------------------------
# 装卸台与街面
# ---------------------------------------------------------------------------

def dock(p, rng: random.Random) -> None:
    dcx, dw, dd = (DX0 + DX1) / 2, DX1 - DX0, GY0 - DY0
    parts.box(p, (dcx, (DY0 + GY0) / 2, 0.47), (dw, dd, 0.94), p.wall)
    parts.box(p, (dcx, (DY0 + GY0) / 2 + 0.02, 0.97), (dw + 0.04, dd + 0.02, 0.06), p.trim)
    parts.box(p, (dcx, DY0 - 0.08, 0.7), (dw, 0.14, 0.28), p.trim)
    for x in (DX0 + 0.5, dcx, DX1 - 0.9):
        parts.box(p, (x, DY0 - 0.17, 0.5), (0.2, 0.08, 0.85), p.trim, facet=True)
    hd.stairs(p, (6.0, DY0 - 4 * 0.3, 0.0), 0.0, 0.9, 4, 0.25, 0.3, p.wall)
    fx.wall_lamp(p, hd.wall_frame((GX0, GY0), (GX1, GY0)), 0.7, 3.7, p.roof, 0.4)
    z = 1.0
    # 粮袋垛（卧放、错层）与门边两袋立放。
    for (x, y, lz) in ((2.15, -1.6, 0), (2.62, -1.6, 0), (2.15, -2.45, 0), (2.62, -2.45, 0), (2.38, -1.6, 1), (2.38, -2.45, 1), (2.38, -2.02, 2)):
        parts.sack_lying(p, (x, y, z + 0.13 + lz * 0.22), math.pi / 2, p.trim, rng)
    for x, y in ((3.3, -2.55), (3.72, -2.75)):
        parts.sack(p, (x, y, z), p.trim, rng)
    _scale(p, (5.45, -2.0, z), rng)
    parts.crate(p, (6.2, -1.45, z), (0.6, 0.5, 0.45), 0.05, p.trim)
    parts.crate(p, (6.18, -1.48, z + 0.45), (0.5, 0.45, 0.38), -0.12, p.trim)
    _hand_truck(p, (4.95, -2.85, z), rng)
    _handcart(p, (3.4, -4.8, 0.0), 0.1, rng)


def _scale(p, base, rng) -> None:
    """台秤：木台面、后立柱、秤杆与砣，台上一袋粮正在过磅。"""
    x, y, z = base
    parts.box(p, (x, y, z + 0.08), (0.8, 0.6, 0.16), p.trim)
    parts.box(p, (x, y + 0.34, z + 0.7), (0.08, 0.08, 1.4), p.roof, facet=True)
    parts.box(p, (x + 0.1, y + 0.34, z + 1.35), (0.7, 0.03, 0.04), p.roof, facet=True)
    parts.box(p, (x + 0.32, y + 0.34, z + 1.3), (0.06, 0.05, 0.1), p.roof, facet=True)
    parts.sack(p, (x, y - 0.05, z + 0.16), p.trim, rng, 0.68)


def _hand_truck(p, base, rng) -> None:
    """搬运车：两根把手长杆、鼻板、两只小轮，后仰靠着放。"""
    m = ft.place(base, 0.3, -0.35)
    for s in (-1, 1):
        ft.tube(p, m @ Vector((0, s * 0.2, 0.1)), m @ Vector((0, s * 0.2, 1.3)), 0.02, p.roof, 6, soft=False)
        ft.lathe(p, [(0.1, -0.03), (0.13, -0.03), (0.13, 0.03), (0.1, 0.03)], p.roof, 10, matrix=m @ dk.axis((0.12, s * 0.26, 0.13), (0, s, 0)),
                 soft=False, loop=True)
    for zz in (0.45, 0.85, 1.28):
        ft.tube(p, m @ Vector((0, -0.2, zz)), m @ Vector((0, 0.2, zz)), 0.014, p.roof, 5, soft=False)
    hd.oblock(p, m, (-0.15, 0, 0.03), (0.3, 0.42, 0.02), p.roof, facet=True)


def _handcart(p, base, yaw: float, rng) -> None:
    """双轮手推车：木车厢（低栏板）、辐条大轮与轴、两根车辕前伸落地，车上三袋卧放一袋立放。"""
    m = ft.place(base, yaw)
    zb = 0.62
    hd.oblock(p, m, (0, 0, zb), (1.5, 0.95, 0.06), p.trim)
    for s in (-1, 1):
        hd.oblock(p, m, (0, s * 0.46, zb + 0.13), (1.5, 0.04, 0.22), p.trim, facet=True)
        hd.oblock(p, m, (s * 0.73, 0, zb + 0.13), (0.04, 0.95, 0.22), p.trim, facet=True)
        c = Vector((0.0, s * 0.6, 0.49))
        ax = m @ dk.axis(c, (0, s, 0))
        ft.lathe(p, [(0.42, -0.035), (0.48, -0.035), (0.48, 0.035), (0.42, 0.035)], p.trim, 16, matrix=ax, soft=False, loop=True)
        ft.lathe(p, [(0.0, -0.08), (0.08, -0.08), (0.08, 0.08), (0.0, 0.08)], p.trim, 8, matrix=ax, soft=False)
        for k in range(8):
            a = 2 * math.pi * k / 8
            ft.tube(p, ax @ Vector((0, 0, 0)), ax @ Vector((math.cos(a) * 0.43, math.sin(a) * 0.43, 0)), 0.016, p.trim, 4, soft=False)
        parts.beam(p, m @ Vector((0.7, s * 0.32, zb - 0.05)), m @ Vector((1.75, s * 0.28, 0.1)), 0.07, 0.07, p.trim, facet=True)
    ft.tube(p, m @ Vector((0, -0.62, 0.49)), m @ Vector((0, 0.62, 0.49)), 0.03, p.roof, 6, soft=False)
    ft.tube(p, m @ Vector((1.72, -0.3, 0.12)), m @ Vector((1.72, 0.3, 0.12)), 0.025, p.trim, 5, soft=False)
    for dx, dy, lz, yw in ((-0.36, -0.22, 0, 0.1), (-0.36, 0.24, 0, -0.05), (0.36, -0.2, 0, 0.0), (-0.3, 0.0, 1, 0.1)):
        q = m @ Vector((dx, dy, zb + 0.16 + lz * 0.22))
        parts.sack_lying(p, q, yaw + yw, p.trim, rng)
    parts.sack(p, m @ Vector((0.45, 0.24, zb + 0.03)), p.trim, rng, 0.66)
