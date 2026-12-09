"""公库/仓库（HD）：外环的拱形瓦楞铁皮库房——真实波纹的半椭圆拱顶 + 混凝土端墙大门 + 装卸台与雨棚 + 山墙吊梁 + 门卫亭。

核心职责：保留旧版“拱形铁皮顶”的剪影记忆点并做实：拱顶为一整张沿拱扫掠的真实瓦楞（波纹顺拱向），按扶壁分跨的搭接压条、
          沿长度的檩钉线、两侧采光带（玻璃，夜间透琥珀光）、两端包边泛水、屋脊两只通风帽；混凝土矮墙 + 楔形扶壁 + 百叶通风口；
          正端墙：拱形压顶肋与角墩、带混凝土门框的大洞口、两扇吊轨推拉木门（一扇半开可见库内托盘）、悬挑雨棚（工字钢挑梁
          + 拉杆 + 瓦楞板 + 吊灯）、山墙顶伸出的吊梁与手拉葫芦、侧窗与百叶、无字门牌；装卸台（钢护角、木防撞块、东侧台阶、
          西侧防滑坡道与扶手）、台上托盘货箱与水泥袋、手推车；东前角门卫亭（木板墙、窗、门、单坡顶、炉管）；
          后端墙小门与台阶、后加的单坡披棚（油桶、木料）；两侧墙根托盘垛、木料垛与货箱。
交互契约：warehouse() 返回 kit_hd.finish_hd 的 (对象, 挂点)；对象 bld.warehouse.t1.lod0；槽 wall=混凝土（端墙、矮墙、扶壁、
          装卸台、水泥袋）、roof=瓦楞铁（拱顶、雨棚、吊梁、门轨与全部钢件）、trim=木（推拉门、托盘、货箱、门卫亭墙、披棚）；
          挂点 socket.smoke.0（门卫亭炉管口）、socket.door（大门前装卸台下地面）。pump_house() 见 buildings_hd_store_pump。
约束与禁忌：占地 ≤ 14.5×22.5、几何 z ≥ 0；不写文字；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_civic2 as c2
import buildings_hd_yard_parts as yp
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from buildings_hd_store_pump import pump_house  # noqa: F401  （驱动按 buildings_hd_store.pump_house 调用）
from buildings_hd_yard_parts import I4, at, member

HX, KNEE, RISE = 5.5, 1.5, 5.0
YF, YB, OV = -7.6, 10.2, 0.3
ARC = 18
FLOOR = 1.1
DW, DZ1 = 1.9, 4.6
BAYS = (-5.8, -2.2, 1.4, 5.0, 8.6)
WAVE = 0.05


def arc(s: float, grow: float = 0.0):
    t = math.pi * (1 - s)
    return (HX + grow) * math.cos(t), KNEE + (RISE + grow) * math.sin(t)


def arc_z(x: float, grow: float = 0.0) -> float:
    return KNEE + (RISE + grow) * math.sqrt(max(0.0, 1 - (x / (HX + grow)) ** 2))


def arc_path(y: float, s0: float = 0.0, s1: float = 1.0, steps: int = ARC, grow: float = 0.0, skirt: float = 0.0):
    pts = [Vector((arc(s0 + (s1 - s0) * k / steps, grow)[0], y, arc(s0 + (s1 - s0) * k / steps, grow)[1])) for k in range(steps + 1)]
    if skirt:
        pts = [Vector((pts[0].x, y, KNEE - skirt))] + pts + [Vector((pts[-1].x, y, KNEE - skirt))]
    return pts


def new_faces(p, fn):
    before = set(p.bm.faces)
    fn()
    return [f for f in p.bm.faces if f not in before]


def warehouse():
    names = hd.materials(
        "warehouse",
        ("wall", "trim.architecture.concrete", (0.62, 0.61, 0.58), 3.0),
        ("roof", "trim.metal.corrugated", (0.56, 0.54, 0.5), 2.0, 1.0),
        ("trim", "trim.wood.planks", (0.52, 0.44, 0.35), 1.5))
    p = hd.new_piece("bld.warehouse.t1.lod0", names)
    rng = random.Random(964)
    hall(p)
    vault(p)
    front_end(p, rng)
    dock(p, rng)
    booth(p)
    back_end(p, rng)
    sides(p, rng)
    p.socket("socket.door", (0.0, YF - 3.0, 0.0))
    return hd.finish_hd(p)


# ---------------------------------------------------------------------------
# 库身：矮墙、扶壁、端墙、拱顶
# ---------------------------------------------------------------------------

def hall(p):
    wall, roof = p.wall, p.roof
    length = YB - YF
    ym = (YF + YB) / 2
    for s in (-1, 1):
        hd.oblock(p, I4, (s * (HX - 0.175), ym, KNEE / 2), (0.35, length, KNEE), wall)
    hd.band(p, hd.outline_rect(HX * 2, length, (0.0, ym)), hd.plinth_profile(0.42, 0.1), wall)
    hd.oblock(p, I4, (0.0, ym, FLOOR / 2), (HX * 2 - 0.6, length - 0.5, FLOOR), wall, facet=True)
    for y in BAYS:
        for s in (-1, 1):
            xi, xo, xt = s * (HX - 0.05), s * (HX + 0.85), s * (HX + 0.14)
            corners = [Vector((x, y + dy, z)) for z, xx in ((0.0, xo), (1.95, xt)) for dy in (-0.22, 0.22) for x in (xi, xx)]
            dk.hexa(p, corners, wall)
            hd.oblock(p, I4, (s * (HX + 0.1), y, 1.98), (0.36, 0.52, 0.08), wall, facet=True)
    for y in (-4.0, -0.4, 3.2, 6.8):
        for s in (-1, 1):
            vent(p, hd.wall_frame((s * HX, y - s * 0.5), (s * HX, y + s * 0.5)), 0.5, 0.82, 0.8, 0.4)
    for y, inward in ((YF, 1), (YB, -1)):
        end_wall(p, y, inward, door=(y == YF))
        prof = [(-0.12, -0.34), (0.3, -0.34), (0.3, -0.02), (-0.12, -0.02)]
        if inward < 0:
            prof = [(-x, z) for x, z in reversed(prof)]
        path = [Vector((-HX + 0.02, y, 0.05))] + arc_path(y, grow=-0.02) + [Vector((HX - 0.02, y, 0.05))]
        ft.sweep(p, path, 1.0, wall, profile=prof, soft=False, normal_hint=Vector((0, 1, 0)))


def end_wall(p, y: float, inward: int, door: bool):
    """端墙：沿拱轮廓的混凝土墙板（正端墙留大门洞，分三块拼）。"""
    wall = p.wall
    g = -0.03
    r = HX + g
    m = Matrix.Translation((0.0, y, 0.0))
    y0, y1 = (0.0, 0.3) if inward > 0 else (-0.3, 0.0)
    pts = [arc(k / ARC, g) for k in range(ARC, -1, -1)]
    if not door:
        hd.prism(p, m, [(-r, 0.0), (r, 0.0)] + pts, y0, y1, wall)
        return
    zt = arc_z(DW, g)
    left = [(-r, 0.0), (-DW, 0.0), (-DW, zt)] + [q for q in pts if q[0] < -DW - 0.05]
    right = [(DW, 0.0), (r, 0.0)] + [q for q in pts if q[0] > DW + 0.05] + [(DW, zt)]
    top = [(-DW, DZ1), (DW, DZ1), (DW, zt)] + [q for q in pts if -DW + 0.05 < q[0] < DW - 0.05] + [(-DW, zt)]
    for poly in (left, right, top):
        hd.prism(p, m, poly, y0, y1, wall)
    hd.oblock(p, I4, (0.0, y + 0.15, FLOOR / 2), (DW * 2, 0.3, FLOOR), wall, facet=True)


def vault(p):
    """拱顶：整张真实瓦楞沿拱扫掠（下表面平），按跨压条、檩钉线、采光带、两端包边泛水、通风帽。"""
    roof = p.roof
    y0, y1 = YF - OV, YB + OV
    ym, length = (y0 + y1) / 2, y1 - y0
    ft.sweep(p, arc_path(ym, skirt=0.3), 1.0, roof, profile=yp.wave_profile(length, 0.3, WAVE, 0.015), soft=True,
             normal_hint=Vector((0, 1, 0)))
    strap = [(-0.045, WAVE - 0.004), (0.045, WAVE - 0.004), (0.045, WAVE + 0.01), (-0.045, WAVE + 0.01)]
    for y in BAYS:
        ft.sweep(p, arc_path(y, skirt=0.28), 1.0, roof, profile=strap, soft=False, normal_hint=Vector((0, 1, 0)))
    for s in (0.12, 0.25, 0.5, 0.75, 0.88):
        x, z = arc(s, WAVE + 0.012)
        ft.tube(p, (x, y0 + 0.08, z), (x, y1 - 0.08, z), 0.014, roof, 4, soft=False)
    for y, sign in ((y0, 1), (y1, -1)):
        prof = [(-0.025, -0.12), (0.0, -0.12), (0.0, WAVE + 0.015), (0.18, WAVE + 0.015), (0.18, WAVE + 0.035), (-0.025, WAVE + 0.035)]
        if sign < 0:
            prof = [(-x, z) for x, z in reversed(prof)]
        ft.sweep(p, arc_path(y, skirt=0.3), 1.0, roof, profile=prof, soft=False, normal_hint=Vector((0, 1, 0)))
    pane = [(-0.55, WAVE + 0.006), (0.55, WAVE + 0.006), (0.55, WAVE + 0.026), (-0.55, WAVE + 0.026)]
    batten = [(-0.04, WAVE), (0.04, WAVE), (0.04, WAVE + 0.045), (-0.04, WAVE + 0.045)]
    for yc in (-4.0, -0.4, 3.2, 6.8):
        for s0, s1 in ((0.27, 0.41), (0.59, 0.73)):
            p.mark_glass(new_faces(p, lambda: ft.sweep(p, arc_path(yc, s0, s1, 4), 1.0, roof, profile=pane, soft=False,
                                                       normal_hint=Vector((0, 1, 0)))))
            for dy in (-0.6, 0.6):
                ft.sweep(p, arc_path(yc + dy, s0 - 0.005, s1 + 0.005, 4), 1.0, roof, profile=batten, soft=False,
                         normal_hint=Vector((0, 1, 0)))
    for y in (-0.4 + 1.8, 6.8 - 1.8):
        z = KNEE + RISE + WAVE
        ft.lathe(p, [(0.0, z - 0.1), (0.5, z - 0.1), (0.24, z + 0.12), (0.22, z + 0.5), (0.3, z + 0.52), (0.3, z + 0.9),
                     (0.44, z + 0.94), (0.44, z + 0.99), (0.0, z + 1.12)], roof, 12, center=(0.0, y, 0.0), soft=False)
        for k in range(8):
            a = k * math.pi / 4
            ft.tube(p, (0.31 * math.cos(a), y + 0.31 * math.sin(a), z + 0.54), (0.31 * math.cos(a + 0.35), y + 0.31 * math.sin(a + 0.35),
                                                                              z + 0.88), 0.018, roof, 4, soft=False)
    # 后补的平钢板补丁（铆在波峰上），记录风损修补。
    patch = [(-0.42, WAVE), (0.42, WAVE), (0.42, WAVE + 0.012), (-0.42, WAVE + 0.012)]
    for yc, s0, s1 in ((-6.6, 0.08, 0.17), (2.3, 0.8, 0.9), (8.1, 0.44, 0.53)):
        ft.sweep(p, arc_path(yc, s0, s1, 3), 1.0, roof, profile=patch, soft=False, normal_hint=Vector((0, 1, 0)))


def vent(p, m: Matrix, x: float, z: float, w: float, h: float, frame: str | None = None):
    """简化百叶风口（墙面坐标系）：外框 + 三片斜叶 + 防虫网背板。"""
    slot = frame or p.roof
    for sz in (-1, 1):
        hd.oblock(p, m, (x, 0.04, z + sz * (h / 2 - 0.03)), (w, 0.08, 0.06), slot, facet=True)
    for sx in (-1, 1):
        hd.oblock(p, m, (x + sx * (w / 2 - 0.03), 0.04, z), (0.06, 0.08, h), slot, facet=True)
    hd.oblock(p, m, (x, 0.005, z), (w - 0.08, 0.01, h - 0.08), slot, facet=True)
    n = max(2, int(h / 0.12))
    for k in range(n):
        zz = z - h / 2 + 0.06 + (h - 0.12) * (k + 0.5) / n
        hd.oblock(p, m @ Matrix.Translation((x, 0.05, zz)) @ Matrix.Rotation(math.radians(-35), 4, "X"), (0, 0, 0),
                  (w - 0.12, (h - 0.12) / n * 1.2, 0.012), slot, facet=True)


def blind_window(p, m: Matrix, x: float, z: float, w: float, h: float, sill_slot: str, bars: bool = True):
    """贴墙窗（不开洞）：铁窗框 + 中梃 + 玻璃 + 混凝土窗台 + 可选护栏。"""
    roof = p.roof
    for sx in (-1, 1):
        hd.oblock(p, m, (x + sx * (w / 2 - 0.03), 0.05, z + h / 2), (0.06, 0.1, h), roof, facet=True)
    for zz, bar_thickness in ((z + 0.03, 0.06), (z + h - 0.03, 0.06), (z + h * 0.55, 0.04)):
        hd.oblock(p, m, (x, 0.05, zz), (w, 0.1, bar_thickness), roof, facet=True)
    hd.oblock(p, m, (x, 0.05, z + h / 2), (0.04, 0.09, h), roof, facet=True)
    p.mark_glass(hd.oblock(p, m, (x, 0.03, z + h / 2), (w - 0.06, 0.02, h - 0.06), roof, facet=True))
    hd.oblock(p, m, (x, 0.1, z - 0.05), (w + 0.2, 0.2, 0.1), sill_slot)
    hd.oblock(p, m, (x, 0.04, z + h + 0.1), (w + 0.24, 0.08, 0.18), sill_slot, facet=True)
    if bars:
        for k in range(1, 4):
            xx = x - w / 2 + w * k / 4
            ft.tube(p, m @ Vector((xx, 0.14, z - 0.02)), m @ Vector((xx, 0.14, z + h + 0.02)), 0.012, roof, 4, soft=False)


# ---------------------------------------------------------------------------
# 正端：大门、雨棚、吊梁
# ---------------------------------------------------------------------------

def front_end(p, rng):
    wall, roof, trim = p.wall, p.roof, p.trim
    fm = hd.wall_frame((-HX, YF), (HX, YF))
    for s in (-1, 1):
        hd.oblock(p, I4, (s * (DW + 0.15), YF - 0.1, (FLOOR + DZ1) / 2 + 0.1), (0.3, 0.2, DZ1 - FLOOR + 0.2), wall)
    hd.oblock(p, I4, (0.0, YF - 0.1, DZ1 + 0.17), (DW * 2 + 0.6, 0.22, 0.34), wall)
    member(p, (-4.3, YF - 0.2, 5.02), (4.3, YF - 0.2, 5.02), 0.1, 0.12, roof, facet=False)
    for x in (-4.0, -1.4, 1.4, 4.0):
        hd.oblock(p, I4, (x, YF - 0.1, 5.02), (0.08, 0.2, 0.18), roof, facet=True)
    for x0, x1 in ((-1.97, 0.1), (1.97, 4.04)):
        door_leaf(p, x0, x1)
    for k in range(2):
        c2.crate(p, 0.7 + k * 0.55, YF + 1.2 + k * 0.4, FLOOR, (0.8, 0.7, 0.7), 0.2 * k, trim)
    yp.pallet_stack(p, 1.0, YF + 2.6, 3, 0.1, trim, rng, FLOOR)
    # 悬挑雨棚：两根工字钢挑梁 + 斜拉杆 + 前檐槽钢 + 檩条 + 瓦楞板 + 两盏吊灯。
    zw, ze, dep, half = 5.25, 4.95, 2.6, 2.8
    for s in (-1, 1):
        yp.ibeam(p, (s * 2.6, YF + 0.05, zw), (s * 2.6, YF - dep, ze), 0.2, 0.1, roof)
        ft.tube(p, (s * 2.6, YF - 0.02, 5.62), (s * 2.6, YF - dep + 0.1, ze + 0.1), 0.02, roof, 5, soft=False)
        hd.oblock(p, I4, (s * 2.6, YF - 0.03, 5.62), (0.18, 0.06, 0.18), roof, facet=True)
    member(p, (-half, YF - dep, ze - 0.02), (half, YF - dep, ze - 0.02), 0.06, 0.2, roof, facet=False)
    for k in (0.3, 0.65):
        yy, zz = YF - dep * k, zw + (ze - zw) * k
        ft.tube(p, (-half, yy, zz + 0.12), (half, yy, zz + 0.12), 0.04, roof, 6, soft=False)
    ang = math.atan2(zw - ze, dep)
    m = fx.slope_frame((0.0, YF - dep - 0.08, ze + 0.12), (1, 0, 0), (0, math.cos(ang), math.sin(ang)))
    yp.slope_sheets(p, m, half * 2 + 0.2, dep + 0.05, roof, rng, sheet=1.05, pitch=0.21, lifted=(4,))
    for x in (-1.5, 1.5):
        c2.hanging_lamp(p, x, YF - dep * 0.55, zw + (ze - zw) * 0.55 + 0.05, 0.45, roof)
    # 山墙吊梁：工字钢自墙内伸出，斜撑、端挡、小车与手拉葫芦。
    yp.ibeam(p, (0.0, YF + 0.5, 6.0), (0.0, YF - 3.0, 6.0), 0.28, 0.16, roof)
    member(p, (0.0, YF - 0.05, 5.52), (0.0, YF - 1.45, 5.86), 0.1, 0.1, roof)
    hd.oblock(p, I4, (0.0, YF - 3.0, 6.0), (0.24, 0.03, 0.34), roof, facet=True)
    hd.oblock(p, I4, (0.0, YF - 2.75, 5.8), (0.26, 0.3, 0.12), roof, facet=True)
    yp.chain_hoist(p, (0.0, YF - 2.75, 5.74), 2.4, roof)
    # 端墙：两侧贴墙窗、山墙百叶、门牌（货箱图形）、壁灯。
    for s in (-1, 1):
        blind_window(p, fm, HX + s * 4.45, 2.4, 0.8, 1.05, wall)
        vent(p, fm, HX + s * 1.2, 5.68, 0.62, 0.32)
    fx.sign_blank(p, fm, HX - 2.75, 3.2, 0.7, 0.55, trim, roof)
    for zz in (3.04, 3.36):
        hd.oblock(p, fm, (HX - 2.75, 0.15, zz), (0.36, 0.03, 0.04), roof, facet=True)
    for xx in (-0.16, 0.16):
        hd.oblock(p, fm, (HX - 2.75 + xx, 0.15, 3.2), (0.04, 0.03, 0.32), roof, facet=True)
    member(p, fm @ Vector((HX - 2.9, 0.15, 3.06)), fm @ Vector((HX - 2.6, 0.15, 3.34)), 0.035, 0.03, roof, up=(0, 1, 0))
    boom_gate(p)


def boom_gate(p):
    """门卫亭旁的抬杆：立柱 + 转轴箱 + 抬起的长杆与配重 + 落杆叉架。"""
    wall, roof = p.wall, p.roof
    px, py, pz = 4.8, -10.95, 1.0
    hd.oblock(p, I4, (px, py, 0.1), (0.4, 0.4, 0.2), wall, facet=True)
    hd.oblock(p, I4, (px, py, 0.6), (0.18, 0.18, 0.8), roof)
    hd.oblock(p, I4, (px, py, pz + 0.05), (0.26, 0.3, 0.3), roof)
    a = math.radians(76)
    tip = Vector((px - 3.3 * math.cos(a), py, pz + 3.3 * math.sin(a)))
    member(p, (px + 0.45 * math.cos(a), py - 0.18, pz - 0.45 * math.sin(a) + 0.1), tip + Vector((0, -0.18, 0)), 0.07, 0.07, roof)
    hd.oblock(p, I4, (px + 0.4 * math.cos(a), py - 0.18, pz - 0.35), (0.22, 0.12, 0.3), roof, facet=True)
    hd.oblock(p, I4, (1.7, py, 0.45), (0.1, 0.1, 0.9), roof, facet=True)
    for s in (-1, 1):
        member(p, (1.7, py, 0.88), (1.7, py + s * 0.12, 1.02), 0.04, 0.04, roof)


def door_leaf(p, x0: float, x1: float):
    """吊轨推拉木门：竖板门扇 + 上下横档与 Z 形斜撑 + 钢包边 + 两只吊轮 + 拉手。"""
    roof, trim = p.roof, p.trim
    y = YF - 0.27
    w, z0, z1 = x1 - x0, FLOOR + 0.03, DZ1 + 0.08
    cx = (x0 + x1) / 2
    hd.oblock(p, I4, (cx, y, (z0 + z1) / 2), (w, 0.07, z1 - z0), trim)
    for k in range(1, int(w / 0.22)):
        hd.oblock(p, I4, (x0 + k * w / int(w / 0.22), y - 0.037, (z0 + z1) / 2), (0.015, 0.01, z1 - z0 - 0.1), trim, facet=True)
    for zz in (z0 + 0.25, (z0 + z1) / 2, z1 - 0.25):
        hd.oblock(p, I4, (cx, y - 0.06, zz), (w - 0.1, 0.05, 0.16), trim, facet=True)
    for za, zb in ((z0 + 0.33, (z0 + z1) / 2 - 0.08), ((z0 + z1) / 2 + 0.08, z1 - 0.33)):
        member(p, (x0 + 0.12, y - 0.06, za), (x1 - 0.12, y - 0.06, zb), 0.12, 0.05, trim, up=(0, 1, 0))
    for xx in (x0 + 0.02, x1 - 0.02):
        hd.oblock(p, I4, (xx, y, (z0 + z1) / 2), (0.05, 0.09, z1 - z0), roof, facet=True)
    for xx in (x0 + 0.35, x1 - 0.35):
        hd.oblock(p, I4, (xx, y + 0.02, z1 + 0.12), (0.06, 0.03, 0.3), roof, facet=True)
        ft.lathe(p, [(0.0, -0.03), (0.07, -0.03), (0.07, 0.03), (0.0, 0.03)], roof, 8, matrix=dk.axis((xx, YF - 0.2, 5.12), (0, 1, 0)),
                 soft=False)
    hd.oblock(p, I4, (x1 - 0.2, y - 0.07, 2.6), (0.04, 0.06, 0.4), roof, facet=True)


def dock(p, rng):
    """装卸台：混凝土台身 + 钢护角 + 木防撞块 + 东侧台阶 + 西侧防滑坡道与扶手；台上货物与手推车。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    y0 = YF - 2.4
    hd.oblock(p, I4, (0.0, (YF + y0) / 2, FLOOR / 2), (8.4, 2.4, FLOOR), wall)
    hd.oblock(p, I4, (0.0, y0 - 0.02, FLOOR - 0.03), (8.42, 0.06, 0.06), roof, facet=True)
    hd.oblock(p, I4, (-4.21, (YF + y0) / 2, FLOOR - 0.03), (0.06, 2.4, 0.06), roof, facet=True)
    for x in (-3.2, -1.1, 1.1, 3.2):
        hd.oblock(p, I4, (x, y0 - 0.08, 0.62), (0.32, 0.16, 0.42), trim)
        for zz in (0.5, 0.74):
            hd.oblock(p, I4, (x, y0 - 0.17, zz), (0.04, 0.03, 0.04), roof, facet=True)
    hd.stairs(p, (5.4, YF - 0.9, 0.0), math.pi / 2, 1.0, 4, FLOOR / 4, 0.3, wall)
    rx0, rx1, ry0, ry1 = -7.1, -4.2, y0 + 0.2, YF - 0.4
    dk.hexa(p, [Vector((x, y, z)) for z0 in (0, 1) for y in (ry0, ry1) for x, z in (((rx0, 0.0), (rx1, 0.0)) if z0 == 0 else
                                                                                     ((rx0, 0.03), (rx1, FLOOR)))], wall)
    for k in range(1, int((rx1 - rx0) / 0.36)):
        x = rx0 + k * 0.36
        z = 0.03 + (FLOOR - 0.03) * (x - rx0) / (rx1 - rx0)
        hd.oblock(p, I4, (x, (ry0 + ry1) / 2, z + 0.012), (0.05, ry1 - ry0 - 0.1, 0.025), roof, facet=True)
    yp.rail(p, [(rx0 + 0.15, ry0 + 0.06, 0.08), (rx1, ry0 + 0.06, FLOOR), (rx1 + 1.0, ry0 + 0.06, FLOOR)], roof, 1.0, 1.0)
    yp.pallet_stack(p, -2.9, y0 + 1.0, 2, 0.05, trim, rng, FLOOR)
    for k, (dx, dy, sz) in enumerate(((-0.25, -0.15, 0.6), (0.3, 0.1, 0.55), (0.0, 0.0, 0.45))):
        c2.crate(p, -2.9 + dx, y0 + 1.0 + dy, FLOOR + 0.29 + (0.6 if k == 2 else 0.0), (sz, sz * 0.9, sz), 0.1 * k, trim)
    zp = yp.pallet(p, 2.6, y0 + 0.9, FLOOR, 0.05, trim)
    yp.sacks(p, 2.6, y0 + 0.9, zp, 0.05, wall, rng, (3, 2, 1))
    hc = at(0.9, y0 + 1.1, FLOOR, 0.3)
    for s in (-1, 1):
        ft.tube(p, hc @ Vector((s * 0.2, 0.0, 0.12)), hc @ Vector((s * 0.2, 0.35, 1.25)), 0.018, roof, 5, soft=False)
        ft.lathe(p, [(0.0, -0.03), (0.12, -0.03), (0.12, 0.03), (0.0, 0.03)], roof, 10, matrix=dk.axis(hc @ Vector((s * 0.27, -0.02, 0.12)),
                                                                                              (1, 0, 0)), soft=False)
    hd.oblock(p, hc, (0, -0.12, 0.02), (0.42, 0.25, 0.03), roof, facet=True)
    ft.tube(p, hc @ Vector((-0.2, 0.35, 1.25)), hc @ Vector((0.2, 0.35, 1.25)), 0.016, roof, 5, soft=False)


def booth(p):
    """门卫亭：混凝土底座 + 木板墙（窗、门）+ 角柱 + 外挑单坡铁皮顶 + 炉管 + 壁灯。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    x0, x1, y0, y1 = 5.15, 6.95, -11.05, -9.4
    hd.oblock(p, I4, ((x0 + x1) / 2, (y0 + y1) / 2, 0.1), (x1 - x0 + 0.2, y1 - y0 + 0.2, 0.2), wall)
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    openings = [[kit.Opening(0.9, 1.0, 0.9, 0.85)], [kit.Opening(0.85, 0.7, 1.05, 0.7)], [kit.Opening(0.95, 0.8, 0.0, 2.0, "door")],
                [kit.Opening(0.9, 1.0, 0.9, 0.85)]]
    frames = []
    with c2.slots_as(p, wall=trim, trim=roof):
        for i in range(4):
            frames.append(kit.wall_segment(p, corners[i], corners[(i + 1) % 4], 0.2, 2.3, 0.12, openings[i]))
    for x, y in corners:
        hd.oblock(p, I4, (x, y, 1.35), (0.14, 0.14, 2.3), trim, facet=True)
    m = fx.slope_frame(((x0 + x1) / 2, y0 - 0.15, 2.5), (1, 0, 0), (0, 1, 0.04))
    hd.oblock(p, m, (0, 1.05, 0.04), (x1 - x0 + 0.4, 2.1, 0.08), roof)
    fx.seams(p, m @ ft.place((0, 0, 0.08)), x1 - x0 + 0.3, 2.05, roof, spacing=0.4)
    sx, sy = x1 - 0.45, y1 - 0.5
    ft.tube(p, (sx, sy, 2.4), (sx, sy, 3.6), 0.07, roof, 8, soft=False)
    ft.lathe(p, [(0.0, 3.55), (0.2, 3.55), (0.0, 3.75)], roof, 8, center=(sx, sy, 0), soft=False)
    p.soot_points.append((sx, sy, 3.6))
    p.socket("socket.smoke.0", (sx, sy, 3.62))
    fx.wall_lamp(p, frames[2], 1.55, 2.0, roof, reach=0.35)
    c2.cable(p, c2.catenary((x0 + 0.2, y1 - 0.2, 2.5), (4.3, YF - 0.12, 4.05), 0.3, 6), 0.014, roof)
    hd.oblock(p, I4, (4.3, YF - 0.06, 4.05), (0.06, 0.12, 0.06), roof, facet=True)
    ft.lathe(p, [(0.0, 0.0), (0.04, 0.0), (0.05, 0.07), (0.03, 0.1), (0.0, 0.1)], roof, 6, center=(4.3, YF - 0.12, 4.07), soft=True)


# ---------------------------------------------------------------------------
# 后端与两侧
# ---------------------------------------------------------------------------

def back_end(p, rng):
    """后端墙：带台阶的小门与雨披、两扇贴墙窗、山墙百叶；东侧后加的单坡披棚（油桶、木料、货箱）。"""
    wall, roof, trim = p.wall, p.roof, p.trim
    bm = hd.wall_frame((HX, YB), (-HX, YB))
    dx = HX + 2.4
    hd.oblock(p, bm, (dx, 0.06, FLOOR + 1.12), (1.36, 0.12, 2.24), wall)
    hd.oblock(p, bm, (dx, 0.1, FLOOR + 1.04), (1.0, 0.06, 2.06), trim)
    for zz in (FLOOR + 0.35, FLOOR + 1.7):
        hd.oblock(p, bm, (dx, 0.14, zz), (0.9, 0.03, 0.1), trim, facet=True)
    hd.oblock(p, bm, (dx - 0.35, 0.15, FLOOR + 1.0), (0.04, 0.05, 0.18), roof, facet=True)
    hd.stairs(p, (-2.4, YB + 1.0, 0.0), math.pi, 1.3, 4, FLOOR / 4, 0.25, wall)
    hm = bm @ Matrix.Translation((dx, 0.0, FLOOR + 2.55))
    for s in (-1, 1):
        member(p, hm @ Vector((s * 0.6, 0.0, 0.0)), hm @ Vector((s * 0.6, 0.85, 0.12)), 0.05, 0.08, roof, up=(0, 0, 1))
        member(p, hm @ Vector((s * 0.6, 0.0, -0.55)), hm @ Vector((s * 0.6, 0.75, 0.1)), 0.04, 0.04, roof)
    sm = fx.slope_frame(hm @ Vector((0.0, 0.92, 0.2)), (1, 0, 0), (0, -1, 0.25))
    yp.slope_sheets(p, sm, 1.5, 0.95, roof, rng, sheet=0.8, pitch=0.2)
    fx.wall_lamp(p, bm, dx + 0.95, FLOOR + 2.1, roof)
    for x in (-4.45, 0.0):
        blind_window(p, bm, HX - x, 2.4, 0.8 if x else 0.9, 1.05, wall)
    vent(p, bm, HX, 5.55, 0.7, 0.36)
    for x in (-1.25, 1.25, 3.3):
        top = arc_z(x, -0.02) - 0.3
        hd.oblock(p, I4, (x, YB + 0.05, top / 2), (0.32, 0.1, top), wall, facet=True)
    # 后加单坡披棚：两根木柱 + 檐梁 + 墙上檩托 + 瓦楞铁皮 + 东端挡板；棚下油桶、木料、货箱。
    lx0, lx1, ly = 1.0, 4.4, YB + 0.8
    for x in (lx0 + 0.1, lx1 - 0.1):
        hd.oblock(p, I4, (x, ly, 1.18), (0.14, 0.14, 2.36), trim)
        hd.oblock(p, I4, (x, ly, 0.08), (0.28, 0.28, 0.16), wall, facet=True)
    hd.oblock(p, I4, ((lx0 + lx1) / 2, ly, 2.42), (lx1 - lx0 + 0.2, 0.16, 0.14), trim)
    hd.oblock(p, I4, ((lx0 + lx1) / 2, YB + 0.08, 2.9), (lx1 - lx0 + 0.2, 0.16, 0.14), trim)
    for x in (lx0 + 0.1, (lx0 + lx1) / 2, lx1 - 0.1):
        member(p, (x, YB + 0.05, 2.98), (x, ly + 0.15, 2.47), 0.08, 0.12, trim, up=(1, 0, 0))
    rise = math.atan2(0.5, ly + 0.17 - YB)
    sm = fx.slope_frame(((lx0 + lx1) / 2, ly + 0.17, 2.52), (1, 0, 0), (0, -math.cos(rise), math.sin(rise)))
    yp.slope_sheets(p, sm, lx1 - lx0 + 0.3, (ly + 0.17 - YB) / math.cos(rise), roof, rng, sheet=1.0, pitch=0.2)
    for k in range(4):
        hd.oblock(p, I4, (lx1 - 0.05, YB + 0.15 + k * 0.2, 1.15), (0.03, 0.18, 2.1), trim, facet=True)
    for x in (1.45, 2.05):
        c2.barrel(p, x, YB + 0.42, 0.0, 0.29, 0.88, roof, roof)
    for r in range(3):
        for k in range(3 - r):
            hd.oblock(p, I4, (3.6 + (k - (2 - r) / 2) * 0.24, YB + 0.45, 0.06 + r * 0.09), (0.22, 0.8, 0.08), trim, facet=True)
    c2.crate(p, 2.75, YB + 0.5, 0.0, (0.6, 0.55, 0.55), 0.15, trim)


def sides(p, rng):
    """两侧墙根：西侧托盘垛与木料垛，东侧货箱与铁桶。"""
    roof, trim = p.roof, p.trim
    yp.pallet_stack(p, -6.55, -7.0, 5, math.pi / 2, trim, rng)
    yp.pallet_stack(p, -6.6, -0.4, 3, math.pi / 2 + 0.08, trim, rng)
    for r in range(3):
        for k in range(4 - (r % 2)):
            hd.oblock(p, I4, (-6.85 + k * 0.24 + (r % 2) * 0.12, 3.2, 0.18 + r * 0.085), (0.2, 2.5, 0.08), trim, facet=True)
    for y in (2.4, 4.0):
        hd.oblock(p, I4, (-6.5, y, 0.08), (0.9, 0.12, 0.12), trim, facet=True)
    for k, (x, y, s) in enumerate(((6.35, -0.6, 0.75), (6.4, 0.15, 0.6), (6.35, -0.3, 0.5))):
        c2.crate(p, x, y, 0.0 if k < 2 else 0.75, (s, s, s), 0.1 * k, trim)
    c2.barrel(p, 6.45, 3.0, 0.0, 0.29, 0.88, roof, roof)
    c2.barrel(p, 6.5, 3.7, 0.0, 0.29, 0.88, roof, roof)
    yp.pallet_stack(p, 6.55, 6.8, 2, math.pi / 2, trim, rng)
