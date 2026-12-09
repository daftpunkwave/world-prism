"""边环哨塔（HD）：四腿收分木构栈架塔 + 铁皮瞭望室 + 悬挑环廊，记忆点“风与铁皮”。

核心职责：按剪影记忆点（细高、探照灯、警钟/风铃）拼装哨塔：木垛脚基与钢靴、四根收分木腿、四道横枋与交叉斜撑
          （正面底跨留门洞改用角撑）、带螺栓的钢节点板、塔内之字形木梯与两层休息台、悬挑环廊与外挂瓦楞挡风板、
          撑开式铁皮遮板的瞭望室、立边咬口四坡顶与鞭状天线、炉管与防雨帽、后角探照灯（玻璃灯镜）、前角警钟、
          檐角风铃、风向袋杆、沿腿下行的野战电话线，以及塔脚的沙袋环（朝城内一侧留入口）。
交互契约：watchtower() 返回 kit_hd.finish_hd 的 (对象, 挂点)；对象 bld.watchtower.t1.lod0；槽 wall=木（塔身与板）、
          roof=瓦楞铁（瞭望室、屋面与全部钢件）、trim=帆布（沙袋、风向袋）；挂点 socket.smoke.0（炉管口）、
          socket.door（沙袋环入口前地面）。Blender 内 −Y 为正面（朝城内中继炉），+Y 背面朝荒野。
约束与禁忌：占地 ≤ 6.5×6.5、几何 z ≥ 0；不写文字；随机数只用固定种子；细小件 facet 省面；单文件 < 500 行。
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

FOOT, TOP, Z_FOOT, Z_TOP, LEG = 2.1, 1.3, 0.35, 9.4, 0.28
RAKE = (TOP - FOOT) / (Z_TOP - Z_FOOT)
LEVELS = (0.5, 3.2, 6.3, 9.2)
FLOOR, CAB, WALL_H, EAVE, PITCH = 9.86, 1.5, 2.35, 1.95, math.radians(28)
SIDES = ((0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0))  # 前、右、后、左（外法线）
BAG = ((-0.5, 0.0), (0.5, 0.0), (0.5, 0.55), (0.0, 1.0), (-0.5, 0.55))


# ---------------------------------------------------------------------------
# 坐标与小构件
# ---------------------------------------------------------------------------

def half(z: float) -> float:
    """塔腿中心线在高度 z 处距中轴的半宽（收分）。"""
    return FOOT + RAKE * (z - Z_FOOT)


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


def face_axes(side: int):
    """塔面坐标轴：d 水平外法线、a 沿面（逆时针）、n 收分后的面法线、tz 沿面向上。"""
    dx, dy = SIDES[side]
    d, a = Vector((dx, dy, 0.0)), Vector((-dy, dx, 0.0))
    tz = (d * RAKE + UP).normalized()
    n = a.cross(tz).normalized()
    return d, a, (n if n.dot(d) > 0 else -n), tz


def fp(side: int, u: float, z: float, off: float = 0.0) -> Vector:
    d, a, n, _ = face_axes(side)
    return a * u + d * half(z) + UP * z + n * off


def bolt(p, at, normal, slot: str, size: float = 0.055):
    hd.oblock(p, dk.axis(at, normal), (0, 0, 0.012), (size, size, 0.03), slot, facet=True)


def new_faces(p, build) -> list:
    before = set(p.bm.faces)
    build()
    return [f for f in p.bm.faces if f not in before]


def sandbag(p, at, yaw: float, slot: str, rng: random.Random, length: float = 0.62, width: float = 0.36, height: float = 0.17):
    """低面数沙袋：五边截面三环放样（平滑后呈鼓包），两端扎口收窄，底面平贴。"""
    m = ft.place(at, yaw + rng.uniform(-0.08, 0.08), 0.0, rng.uniform(-0.04, 0.04))
    rings = [[p.bm.verts.new(m @ Vector((x, y * width * sw, z * height * sh))) for y, z in BAG]
             for x, sw, sh in ((-length / 2, 0.7, 0.62), (0.0, 1.0, 1.0), (length / 2, 0.7, 0.62))]
    k = len(BAG)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(k):
            ft._face(p, (r0[i], r0[(i + 1) % k], r1[(i + 1) % k], r1[i]), slot, True)
    ft._face(p, list(reversed(rings[0])), slot, True)
    ft._face(p, rings[-1], slot, True)


# ---------------------------------------------------------------------------
# 塔身
# ---------------------------------------------------------------------------

def trestle(p, wood, steel):
    """木垛脚基 + 钢靴、收分木腿、横枋、交叉斜撑（正面底跨改角撑留门洞）、钢节点板与螺栓。"""
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = Vector((sx * half(Z_FOOT), sy * half(Z_FOOT), 0.0))
            for k, off in enumerate((-0.2, 0.2)):
                hd.oblock(p, Matrix.Translation(c), (0, off, 0.085), (1.05, 0.24, 0.17), wood, facet=True)
                hd.oblock(p, Matrix.Translation(c), (off, 0, 0.255), (0.24, 1.05, 0.17), wood, facet=True)
            hd.oblock(p, Matrix.Translation(c), (0, 0, 0.5), (0.4, 0.4, 0.32), steel, facet=True)
            for n in ((sx, 0, 0), (0, sy, 0)):
                bolt(p, c + Vector(n) * 0.2 + Vector((0, 0, 0.55)), n, steel)
            member(p, (c.x, c.y, Z_FOOT), (sx * TOP, sy * TOP, Z_TOP), LEG, LEG, wood, up=(0, 1, 0), facet=False)
    for side in range(4):
        d, a, n, tz = face_axes(side)
        for z in LEVELS:
            h = half(z)
            member(p, fp(side, -h - 0.26, z, 0.2), fp(side, h + 0.26, z, 0.2), 0.22, 0.12, wood, up=n, facet=z != LEVELS[0])
        for bay, (za, zb) in enumerate(zip(LEVELS[:-1], LEVELS[1:])):
            ha, hb = half(za), half(zb)
            if side == 0 and bay == 0:
                # 正面底跨：门洞，两角加短角撑。
                for su in (-1, 1):
                    member(p, fp(side, su * ha, zb - 1.0, 0.2), fp(side, su * (hb - 0.9), zb - 0.08, 0.2), 0.16, 0.08, wood, up=n)
                continue
            member(p, fp(side, -ha + 0.12, za + 0.14, 0.18), fp(side, hb - 0.12, zb - 0.14, 0.18), 0.16, 0.07, wood, up=n)
            member(p, fp(side, ha - 0.12, za + 0.14, 0.26), fp(side, -hb + 0.12, zb - 0.14, 0.26), 0.16, 0.07, wood, up=n)
            bolt(p, fp(side, 0.0, za + (zb - za) * (ha / (ha + hb)), 0.3), n, steel, 0.07)
        for z in LEVELS[1:]:
            h = half(z)
            for su in (-1, 1):
                center = fp(side, su * (h - 0.04), z, 0.31)
                hd.oblock(p, cols(center, a, n, tz), (0, 0, 0), (0.52, 0.014, 0.5), steel, facet=True)
                bolt(p, fp(side, su * h, z + 0.13, 0.318), n, steel)
                if z == LEVELS[-1]:
                    bolt(p, fp(side, su * (h - 0.18), z - 0.03, 0.318), n, steel)


def deck(p, wood, rng):
    """腿顶主梁、格栅与边梁、木板面、八根悬挑斜撑。"""
    for sy in (-1, 1):
        hd.oblock(p, Matrix(), (0, sy * TOP, 9.51), (4.5, 0.26, 0.22), wood)
    for x in (-2.18, -1.3, 0.0, 1.3, 2.18):
        hd.oblock(p, Matrix(), (x, 0, 9.71), (0.14, 4.5, 0.18), wood, facet=True)
    for sy in (-1, 1):
        hd.oblock(p, Matrix(), (0, sy * 2.18, 9.71), (4.5, 0.14, 0.18), wood, facet=True)
    count = 15
    w = 4.56 / count
    for i in range(count):
        hd.oblock(p, Matrix(), (rng.uniform(-0.03, 0.03), -2.28 + (i + 0.5) * w, 9.83), (4.52, w - 0.025, 0.06), wood, facet=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            foot = Vector((sx * half(8.2), sy * half(8.2), 8.2))
            for tip in ((sx * 2.12, sy * TOP, 9.6), (sx * TOP, sy * 2.12, 9.6)):
                member(p, foot, tip, 0.14, 0.12, wood)


def ladders(p, wood):
    """塔内之字形木梯三跑 + 两层休息台（台下托梁搭在横枋上）。"""
    lt1, lt2 = 3.5, 6.6
    flights = (((0.55, -1.75, 0.04), (0.55, -0.45, lt1)), ((-0.3, 0.55, lt1), (-0.3, -0.75, lt2)),
               ((0.55, -1.25, lt2), (0.55, 0.05, FLOOR)))
    side = Vector((1.0, 0.0, 0.0))
    for base, top in flights:
        base, top = Vector(base), Vector(top)
        for s in (-1, 1):
            member(p, base + side * s * 0.26, top + side * s * 0.26 + (top - base).normalized() * 0.5, 0.13, 0.06, wood, up=side)
        d = top - base
        for i in range(1, int(d.length / 0.3) + 1):
            q = base + d * (i * 0.3 / d.length)
            ft.tube(p, q - side * 0.24, q + side * 0.24, 0.024, wood, 4)
    for lt, z, y0, y1 in ((lt1, 3.2, -0.45, 0.85), (lt2, 6.3, -1.45, -0.75)):
        reach = half(z) + 0.1
        for x in (-0.85, 1.15):
            hd.oblock(p, Matrix(), (x, 0, lt - 0.12), (0.12, 2 * reach, 0.18), wood, facet=True)
        n = max(2, round((y1 - y0) / 0.28))
        for i in range(n):
            hd.oblock(p, Matrix(), (0.15, y0 + (y1 - y0) * (i + 0.5) / n, lt - 0.015), (2.1, (y1 - y0) / n - 0.02, 0.05), wood, facet=True)
        for x in (-0.85, 1.15):
            hd.oblock(p, Matrix(), (x, y1 - 0.05, lt + 0.5), (0.08, 0.08, 1.0), wood, facet=True)
        hd.oblock(p, Matrix(), (0.15, y1 - 0.05, lt + 0.95), (2.08, 0.07, 0.07), wood, facet=True)


# ---------------------------------------------------------------------------
# 环廊与瞭望室
# ---------------------------------------------------------------------------

def gallery(p, wood, steel, rng):
    """环廊木栏杆 + 外挂瓦楞挡风板（背面、左侧满挂，右侧缺一块——被风掀走）。"""
    r = 2.2
    for side in range(4):
        d, a, _, _ = face_axes(side)
        for k in range(4):
            q = a * (-r + 2 * r * k / 4) + d * r
            hd.oblock(p, Matrix.Translation(q), (0, 0, FLOOR + 0.53), (0.1, 0.1, 1.06), wood, facet=True)
        for z, hz, t in ((FLOOR + 1.04, 0.07, 0.12), (FLOOR + 0.56, 0.06, 0.06), (FLOOR + 0.09, 0.14, 0.04)):
            hd.oblock(p, cols(d * r, a, d, UP), (0, 0, z), (2 * r + 0.1, t, hz), wood, facet=True)
    sheets = {2: (-1.45, 0.0, 1.45), 3: (-1.45, 0.0), 1: (1.45,)}
    for side, centers in sheets.items():
        d, a, _, _ = face_axes(side)
        for uc in centers:
            o = a * uc + d * (r + 0.09) + UP * (FLOOR + 0.06)
            tilt = Matrix.Rotation(rng.uniform(-0.03, 0.03), 4, d)
            m = Matrix.Translation(o) @ tilt @ dk.frame3((0, 0, 0), a, UP)
            dk.sheet(p, m, 1.42, 0.98, steel, pitch=0.28, depth=0.035, thick=0.01)
            for s in (-1, 1):
                bolt(p, o + a * s * 0.55 + UP * 0.5 + d * 0.03, d, steel, 0.04)


def _opening(p, m, x0, x1, z0, z1, kind, wood, steel):
    """瞭望室洞口：贴脸、窗台、玻璃与中梃，铁皮遮板（open 撑开成雨篷 / closed 放下）；门为三板竖拼带 Z 撑。"""
    xc, w, h = (x0 + x1) / 2, x1 - x0, z1 - z0
    for x in (x0 - 0.04, x1 + 0.04):
        hd.oblock(p, m, (x, 0.02, (z0 + z1) / 2 + 0.02), (0.08, 0.04, h + 0.12), wood, facet=True)
    hd.oblock(p, m, (xc, 0.02, z1 + 0.07), (w + 0.16, 0.04, 0.08), wood, facet=True)
    if kind == "door":
        for k in range(3):
            hd.oblock(p, m, (x0 + w * (k + 0.5) / 3, -0.05, h / 2), (w / 3 - 0.015, 0.04, h - 0.02), wood, facet=True)
        for z in (0.32, h - 0.32):
            hd.oblock(p, m, (xc, -0.02, z), (w - 0.1, 0.03, 0.12), wood, facet=True)
        out = m.col[1].xyz
        member(p, m @ Vector((x0 + 0.1, -0.02, 0.38)), m @ Vector((x1 - 0.1, -0.02, h - 0.38)), 0.1, 0.03, wood, up=out)
        hd.oblock(p, m, (x1 - 0.12, 0.0, h * 0.5), (0.04, 0.05, 0.16), steel, facet=True)
        return
    hd.oblock(p, m, (xc, 0.07, z0 - 0.03), (w + 0.2, 0.14, 0.05), wood, facet=True)
    p.mark_glass(hd.oblock(p, m, (xc, -0.06, (z0 + z1) / 2), (w, 0.015, h), steel, facet=True))
    hd.oblock(p, m, (xc, -0.045, (z0 + z1) / 2), (0.05, 0.03, h), wood, facet=True)
    hd.oblock(p, m, (xc, -0.045, z0 + h * 0.55), (w, 0.03, 0.04), wood, facet=True)
    hinge = Vector((xc, 0.06, z1 + 0.12))
    ang = math.radians(74 if kind == "open" else 4)
    v, nrm = Vector((0, math.sin(ang), -math.cos(ang))), Vector((0, math.cos(ang), math.sin(ang)))
    sm = m @ cols(hinge, (1, 0, 0), nrm, v)
    length = h + 0.16
    hd.oblock(p, sm, (0, 0, length / 2), (w + 0.12, 0.03, length), steel, facet=True)
    if kind == "open":
        tip = hinge + v * (length - 0.04)
        for s in (-1, 1):
            a = m @ (tip + Vector((s * (w / 2 - 0.06), 0, 0)))
            b = m @ Vector((xc + s * (w / 2 - 0.06), 0.03, z0 - 0.15))
            ft.tube(p, a, b, 0.012, steel, 4, soft=False)


def cabin(p, wood, steel):
    """铁皮瞭望室：四面窗（遮板撑开）、左侧门与门灯、木护角与上下压条、背面补丁铁皮。"""
    corners = [(-CAB, -CAB), (CAB, -CAB), (CAB, CAB), (-CAB, CAB)]
    win0, win1 = (0.2, 1.2), (1.8, 2.8)
    plan = {0: [(*win0, 1.0, 1.85, "open"), (*win1, 1.0, 1.85, "open")],
            1: [(*win0, 1.0, 1.85, "open"), (*win1, 1.0, 1.85, "open")],
            2: [(*win0, 1.0, 1.85, "open"), (*win1, 1.0, 1.85, "closed")],
            3: [(0.25, 1.25, 1.0, 1.85, "closed"), (1.95, 2.75, 0.0, 1.95, "door")]}
    t = 0.1
    for side in range(4):
        m = hd.wall_frame(corners[side], corners[(side + 1) % 4], FLOOR)
        cursor = 0.0
        for x0, x1, z0, z1, kind in plan[side]:
            if x0 > cursor:
                hd.oblock(p, m, ((cursor + x0) / 2, -t / 2, WALL_H / 2), (x0 - cursor, t, WALL_H), steel, facet=True)
            if z0 > 0:
                hd.oblock(p, m, ((x0 + x1) / 2, -t / 2, z0 / 2), (x1 - x0, t, z0), steel, facet=True)
            hd.oblock(p, m, ((x0 + x1) / 2, -t / 2, (z1 + WALL_H) / 2), (x1 - x0, t, WALL_H - z1), steel, facet=True)
            _opening(p, m, x0, x1, z0, z1, kind, wood, steel)
            cursor = x1
        hd.oblock(p, m, ((cursor + 2 * CAB) / 2, -t / 2, WALL_H / 2), (2 * CAB - cursor, t, WALL_H), steel, facet=True)
        if side == 3:
            fx.wall_lamp(p, m, 2.35, 2.12, steel, reach=0.35)
        if side == 2:
            for x, z, w, h in ((1.5, 0.45, 0.7, 0.5), (0.4, 2.05, 0.5, 0.35)):
                hd.oblock(p, m, (x, 0.012, z), (w, 0.02, h), steel, facet=True)
    for z, h in ((0.0, 0.2), (WALL_H - 0.2, 0.2)):
        hd.band(p, hd.outline_rect(2 * CAB, 2 * CAB), [(-0.05, 0.0), (0.05, 0.0), (0.05, h), (-0.05, h)], wood, z=FLOOR + z)
    for x, y in corners:
        hd.oblock(p, Matrix(), (x, y, FLOOR + WALL_H / 2), (0.16, 0.16, WALL_H), wood, facet=True)


def roof(p, steel, rng):
    """四坡铁皮顶（立边咬口、包角、尖饰）、鞭状天线与引入线、炉管与防雨帽。返回 (檐口高, 顶点高)。"""
    ze = FLOOR + WALL_H
    rise = EAVE * math.tan(PITCH)
    apex = ze + 0.05 + rise
    ft.lathe(p, [(0.0, ze - 0.1), (EAVE * math.sqrt(2), ze - 0.1), (EAVE * math.sqrt(2), ze + 0.05), (0.0, apex)], steel, 4,
             matrix=Matrix.Rotation(math.pi / 4, 4, "Z"), soft=False)
    for side in range(4):
        d, a, _, _ = face_axes(side)
        mid = d * EAVE + UP * (ze + 0.05)
        up = Vector((0, 0, apex)) - mid
        fm = fx.slope_frame(mid, a, up)
        for k in range(-4, 5):
            x = k * 0.4
            yl = up.length * (1 - abs(x) / EAVE) - 0.08
            if yl > 0.25:
                hd.oblock(p, fm, (x, yl / 2 + 0.02, 0.02), (0.035, yl, 0.04), steel, facet=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ft.tube(p, (sx * EAVE, sy * EAVE, ze + 0.07), (0, 0, apex + 0.02), 0.045, steel, 6)
    ft.lathe(p, [(0.0, apex - 0.05), (0.14, apex - 0.05), (0.14, apex + 0.04), (0.06, apex + 0.1), (0.06, apex + 0.22), (0.0, apex + 0.26)],
             steel, 8, soft=False)
    # 鞭状天线：绝缘座、三根下斜地网辐条、加感线圈；引入线沿后坡下到后墙。
    ft.tube(p, (0, 0, apex + 0.2), (0, 0, 15.0), 0.03, steel, 6, radius_end=0.012)
    ft.lathe(p, [(0.0, apex + 0.26), (0.07, apex + 0.26), (0.07, apex + 0.3), (0.05, apex + 0.34), (0.07, apex + 0.38),
                 (0.07, apex + 0.42), (0.0, apex + 0.42)], steel, 8, soft=False)
    for k in range(3):
        ang = 2 * math.pi * k / 3 + 0.3
        ft.tube(p, (0, 0, apex + 0.4), (math.cos(ang) * 0.75, math.sin(ang) * 0.75, apex + 0.05), 0.01, steel, 4, soft=False)
    ft.lathe(p, [(0.0, 14.2), (0.055, 14.2), (0.055, 14.48), (0.0, 14.48)], steel, 8, soft=False)
    lead = [Vector((0.06, 0.0, apex + 0.36)), Vector((0.3, 1.0, apex - 0.42)), Vector((0.45, EAVE + 0.06, ze + 0.12)),
            Vector((0.45, CAB + 0.1, FLOOR + 2.0))]
    ft.sweep(p, ft.curve(lead, 3), 0.012, steel, 4)
    # 炉管：穿后坡，泛水罩、箍、三脚防雨帽、三根拉线。
    sx, sy, top = 0.75, 0.95, 13.85
    zr = apex - math.tan(PITCH) * max(abs(sx), abs(sy))
    ft.tube(p, (sx, sy, ze - 0.2), (sx, sy, top), 0.075, steel, 10)
    ft.lathe(p, [(0.0, zr - 0.08), (0.24, zr - 0.08), (0.2, zr + 0.05), (0.095, zr + 0.2), (0.0, zr + 0.2)], steel, 10, center=(sx, sy, 0), soft=False)
    for z in (zr + 0.55, top - 0.25):
        ft.lathe(p, [(0.0, z), (0.09, z), (0.09, z + 0.05), (0.0, z + 0.05)], steel, 10, center=(sx, sy, 0), soft=False)
    ft.lathe(p, [(0.0, top + 0.1), (0.24, top + 0.1), (0.24, top + 0.13), (0.0, top + 0.3)], steel, 10, center=(sx, sy, 0), soft=False)
    for k in range(3):
        ang = 2 * math.pi * k / 3
        c = Vector((sx + math.cos(ang) * 0.07, sy + math.sin(ang) * 0.07, top - 0.02))
        ft.tube(p, c, c + Vector((math.cos(ang) * 0.06, math.sin(ang) * 0.06, 0.13)), 0.01, steel, 4, soft=False)
        anchor = Vector((sx + math.cos(ang + 0.6) * 0.9, sy + math.sin(ang + 0.6) * 0.9, 0.0))
        anchor.z = apex - math.tan(PITCH) * max(abs(anchor.x), abs(anchor.y)) + 0.07
        ft.tube(p, (sx, sy, top - 0.35), anchor, 0.006, steel, 3, soft=False)
    p.soot_points.append((sx, sy, top + 0.15))
    p.socket("socket.smoke.0", (sx, sy, top + 0.12))
    return ze, apex


# ---------------------------------------------------------------------------
# 器具：探照灯、警钟、风铃、风向袋、电话线、塔脚
# ---------------------------------------------------------------------------

def searchlight(p, steel):
    """后右角探照灯：立柱 + 转盘 + U 形叉架 + 灯筒（散热环、后把手）+ 玻璃灯镜，朝荒野略俯。"""
    bx, by, z0 = 1.9, 1.9, FLOOR
    ft.lathe(p, [(0.0, z0), (0.18, z0), (0.18, z0 + 0.05), (0.07, z0 + 0.12), (0.06, z0 + 1.15), (0.16, z0 + 1.18),
                 (0.16, z0 + 1.26), (0.0, z0 + 1.26)], steel, 10, center=(bx, by, 0), soft=False)
    aim = Vector((0.55, 1.0, -0.22)).normalized()
    side = aim.cross(UP).normalized()
    pivot = Vector((bx, by, z0 + 1.72))
    for s in (-1, 1):
        q = pivot + side * s * 0.43
        member(p, (q.x, q.y, z0 + 1.3), q + UP * 0.05, 0.07, 0.035, steel, up=side)
        ft.lathe(p, [(0.0, -0.02), (0.07, -0.02), (0.07, 0.06), (0.0, 0.06)], steel, 8, matrix=dk.axis(q, side * s), soft=False)
    yoke = Vector((bx, by, z0 + 1.3))
    member(p, yoke - side * 0.46, yoke + side * 0.46, 0.07, 0.06, steel, up=UP)
    m = dk.axis(pivot, aim)
    ft.lathe(p, [(0.0, -0.45), (0.19, -0.45), (0.28, -0.38), (0.35, -0.25), (0.35, 0.3), (0.39, 0.32), (0.39, 0.41), (0.0, 0.41)],
             steel, 12, matrix=m, soft=True)
    ft.lathe(p, [(0.35, -0.13), (0.43, -0.13), (0.43, -0.08), (0.35, -0.08)], steel, 12, matrix=m, soft=False, loop=True)
    p.mark_glass(new_faces(p, lambda: ft.lathe(p, [(0.33, 0.41), (0.32, 0.43), (0.0, 0.46)], steel, 12, matrix=m, soft=True)))
    ft.sweep(p, [m @ Vector((-0.15, 0, -0.45)), m @ Vector((-0.15, 0, -0.62)), m @ Vector((0.15, 0, -0.62)), m @ Vector((0.15, 0, -0.45))],
             0.018, steel, 5)


def bell(p, wood, steel, canvas):
    """前左角警钟：加高角柱 + 斜挑钟架与斜撑 + 钟体 + 钟舌 + 下拉绳（系在栏杆上）。"""
    c = Vector((-2.2, -2.2, 0.0))
    out = Vector((-1.0, -1.0, 0.0)).normalized()
    hd.oblock(p, Matrix.Translation(c), (0, 0, FLOOR + 1.2), (0.12, 0.12, 2.4), wood, facet=True)
    tip = c + out * 0.48 + UP * (FLOOR + 2.32)
    member(p, c + UP * (FLOOR + 2.32) - out * 0.1, tip, 0.12, 0.1, wood)
    member(p, c + UP * (FLOOR + 1.75), c + out * 0.32 + UP * (FLOOR + 2.27), 0.08, 0.06, wood)
    hd.oblock(p, Matrix.Translation(tip), (0, 0, -0.14), (0.06, 0.16, 0.2), steel, facet=True)
    z0 = FLOOR + 1.5
    ft.lathe(p, [(0.0, z0 + 0.05), (0.25, z0), (0.28, z0 + 0.04), (0.21, z0 + 0.19), (0.16, z0 + 0.41), (0.15, z0 + 0.55),
                 (0.09, z0 + 0.62), (0.0, z0 + 0.64)], steel, 12, center=(tip.x, tip.y, 0), soft=True)
    ft.lathe(p, [(0.0, z0 - 0.12), (0.05, z0 - 0.08), (0.05, z0 - 0.02), (0.0, z0 + 0.02)], steel, 6, center=(tip.x, tip.y, 0))
    ft.sweep(p, ft.curve([(tip.x, tip.y, z0 - 0.12), (tip.x + 0.1, tip.y + 0.1, FLOOR + 1.2), (-2.12, -2.0, FLOOR + 1.02)], 3),
             0.012, canvas, 4)


def wind_chime(p, steel, ze, rng):
    """檐角风铃：吊盘 + 五根长短不一的铁管 + 中心击片与风帆。"""
    c = Vector((1.82, -1.82, ze - 0.12))
    ft.lathe(p, [(0.0, c.z - 0.03), (0.1, c.z - 0.03), (0.1, c.z), (0.0, c.z)], steel, 8, center=(c.x, c.y, 0), soft=False)
    ft.tube(p, c, c + UP * 0.1, 0.006, steel, 3, soft=False)
    for k in range(5):
        a = 2 * math.pi * k / 5
        q = c + Vector((math.cos(a) * 0.075, math.sin(a) * 0.075, -0.03))
        top = q - UP * 0.08
        ft.tube(p, q, top, 0.004, steel, 3, soft=False)
        ft.tube(p, top, top - UP * rng.uniform(0.22, 0.42), 0.014, steel, 5)
    ft.tube(p, c, c - UP * 0.34, 0.004, steel, 3, soft=False)
    hd.oblock(p, Matrix.Translation(c - UP * 0.42), (0, 0, 0), (0.12, 0.01, 0.16), steel, facet=True)


def windsock(p, steel, canvas):
    """后左角风向袋杆：抱箍固定在环廊角柱外，顶部转环、撑臂与袋口圈，帆布袋顺风下垂。"""
    base = Vector((-2.3, 2.3, FLOOR - 0.55))
    top = 14.35
    ft.tube(p, base, (base.x, base.y, top), 0.045, steel, 8, radius_end=0.03)
    for z in (FLOOR - 0.35, FLOOR + 0.3, FLOOR + 0.95):
        hd.oblock(p, Matrix.Translation((base.x + 0.05, base.y - 0.05, z)), (0, 0, 0), (0.18, 0.18, 0.06), steel, facet=True)
    ft.lathe(p, [(0.0, top - 0.1), (0.06, top - 0.1), (0.06, top + 0.05), (0.0, top + 0.1)], steel, 8, center=(base.x, base.y, 0), soft=False)
    mouth = Vector((base.x + 0.28, base.y, top - 0.12))
    dk.ring(p, mouth, (1, 0, 0), 0.17, 0.012, steel, 12, 4)
    for s in (-1, 1):
        ft.tube(p, (base.x, base.y, top - 0.02), mouth + Vector((0, 0, s * 0.17)), 0.01, steel, 4, soft=False)
    path = [mouth + Vector((0.02, 0, 0)), mouth + Vector((0.45, 0.04, -0.06)), mouth + Vector((0.9, 0.1, -0.2)), mouth + Vector((1.3, 0.14, -0.38))]
    ft.sweep(p, ft.curve(path, 2), [0.165, 0.15, 0.135, 0.12, 0.1, 0.085, 0.065], canvas, 8, caps=(True, True))


def field_line(p, steel):
    """野战电话线：自瞭望室底沿前左腿外棱下行，接腿脚接线盒后入地。"""
    pts = [Vector((-1.25, -1.25, FLOOR - 0.05)), Vector((-1.3, -1.3, Z_TOP - 0.1))]
    for z in (8.0, 6.0, 4.0, 2.0):
        k = half(z) + 0.17
        pts.append(Vector((-k, -k, z)))
    k = half(1.1) + 0.17
    pts.append(Vector((-k, -k, 1.15)))
    ft.sweep(p, pts, 0.014, steel, 4)
    box = Vector((-k, -k, 0.95))
    hd.oblock(p, cols(box, (1, -1, 0), (-1, -1, 0), UP), (0, 0, 0), (0.26, 0.14, 0.34), steel, facet=True)
    ft.sweep(p, [box - UP * 0.17, box - UP * 0.5, box + Vector((-0.25, -0.25, -0.9))], 0.016, steel, 4)
    for z in (8.0, 6.0, 4.0, 2.0):
        k = half(z) + 0.15
        hd.oblock(p, cols((-k, -k, z), (1, -1, 0), (-1, -1, 0), UP), (0, 0, 0), (0.08, 0.05, 0.05), steel, facet=True)


def base_ring(p, wood, steel, canvas, rng):
    """塔脚：沙袋环（圆角方形，朝城内正面留入口；背面三层、其余两层）、门口吊灯、货箱与水桶。"""
    s, r = 2.92, 0.85
    loop = []
    for k, (cx, cy) in enumerate(((s - r, -(s - r)), (s - r, s - r), (-(s - r), s - r), (-(s - r), -(s - r)))):
        a0 = -math.pi / 2 + k * math.pi / 2
        loop += [Vector((cx + r * math.cos(a0 + math.pi / 2 * i / 6), cy + r * math.sin(a0 + math.pi / 2 * i / 6), 0)) for i in range(7)]
    lengths = [(loop[(i + 1) % len(loop)] - loop[i]).length for i in range(len(loop))]
    total = sum(lengths)

    def at(dist):
        dist %= total
        for i, seg in enumerate(lengths):
            if dist <= seg:
                a, b = loop[i], loop[(i + 1) % len(loop)]
                return a.lerp(b, dist / seg), (b - a).normalized()
            dist -= seg
        return loop[0], (loop[1] - loop[0]).normalized()

    count = int(total / 0.64)
    for row in range(3):
        for i in range(count):
            q, t = at((i + 0.5 * (row % 2)) * total / count)
            if q.y < -s + 0.4 and -1.3 < q.x < 1.45:
                continue
            if row == 2 and q.y < 1.6:
                continue
            q.z = row * 0.15 + 0.012
            sandbag(p, q, math.atan2(t.y, t.x), canvas, rng, length=0.66)
    # 门口：右前腿伸出短臂挂一盏钠灯；腿间一只信号弹货箱与一只水桶。
    leg = Vector((half(2.6), -half(2.6), 2.6))
    tip = leg + Vector((-0.75, 0.08, 0.0))
    member(p, leg, tip, 0.06, 0.06, steel)
    member(p, leg - UP * 0.45, tip - Vector((-0.15, 0, 0)), 0.04, 0.04, steel)
    c2.hanging_lamp(p, tip.x + 0.05, tip.y, tip.z, 0.25, steel)
    c2.crate(p, -1.25, -1.2, 0.0, (0.8, 0.55, 0.5), 0.2, wood)
    c2.crate(p, -1.2, -1.15, 0.5, (0.55, 0.4, 0.35), -0.15, wood)
    c2.barrel(p, -1.35, 0.15, 0.0, 0.3, 0.85, wood, steel)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def watchtower():
    """边环哨塔：1×1 占地（≤6.5×6.5），塔顶约 13.6 米、天线 15 米。"""
    wood, steel, canvas = hd.materials("watchtower", ("wall", "trim.wood.planks", (0.52, 0.45, 0.38), 1.5),
                                       ("roof", "trim.metal.corrugated", (0.5, 0.49, 0.47), 2.0, 1.0),
                                       ("trim", "trim.fabric.canvas", (0.56, 0.51, 0.42), 1.0))
    p = hd.new_piece("bld.watchtower.t1.lod0", [wood, steel, canvas])
    rng = random.Random(14)
    trestle(p, wood, steel)
    deck(p, wood, rng)
    ladders(p, wood)
    gallery(p, wood, steel, rng)
    cabin(p, wood, steel)
    ze, _ = roof(p, steel, rng)
    searchlight(p, steel)
    bell(p, wood, steel, canvas)
    wind_chime(p, steel, ze, rng)
    windsock(p, steel, canvas)
    field_line(p, steel)
    base_ring(p, wood, steel, canvas, rng)
    p.socket("socket.door", (0.55, -3.45, 0.0))
    return hd.finish_hd(p, rust_height=1.6)
