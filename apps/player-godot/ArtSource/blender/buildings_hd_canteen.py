"""公库/食堂（HD）：石砌厨房大厅 + 木构粮仓翼 + 配给排队雨棚——“蒸汽与队伍”。

核心职责：拼装 bld.canteen.t1.lod0（2×2 格，≤ 14.5×14.5 米，预算 4.5 万面）。厨房大厅为石墙、勒脚/腰线/檐带、正面转角隅石，
          28° 瓦楞铁皮双坡顶（逐张铺板、上下两排搭接、补板），屋脊百叶排汽天窗与三根蒸汽管，西山墙外挑石砌大烟囱；
          正面通长单坡瓦楞雨棚（木柱、斜撑、椽与檩、吊灯、檐沟落水进雨水桶）下是两个打饭窗口（上翻挡板、出餐台板、
          窗内暖光）与蛇形排队栏（贴墙一道木栏、外侧一道绳栏），队伍入口立着无字配给告示板；西墙根柴垛、后院煤箱与泔水桶。
          粮仓翼（石砌底层 + 木板墙上层 + 木瓦顶 + 吊货梁与吊货雨罩 + 装卸台）见 buildings_hd_canteen_parts。
交互契约：canteen() 返回 kit_hd.finish_hd 的 (对象, 挂点)；材质槽 wall=石块、roof=瓦楞铁皮（金属件、桶箍、煤块）、trim=木板
          （门窗框、柱梁、木瓦、麻袋、货箱、柴）；挂点 socket.door、socket.smoke.0（大烟囱）、socket.steam.0..3（天窗与蒸汽管口）。
          Blender 内 −Y 为正面，轴心为占地底面中心。
约束与禁忌：告示板只做空白板与几张空白纸；不写文字；雪、湿、锈、烟熏交给着色器；几何 z ≥ 0、不出 ±7.25 米；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_canteen_parts as gp
import buildings_hd_core_parts as parts
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from kit_architecture import Opening

KX0, KX1, KY0, KY1 = -6.2, 1.6, -2.4, 4.6
KCX, KCY, KW, KD = (KX0 + KX1) / 2, (KY0 + KY1) / 2, KX1 - KX0, KY1 - KY0
KZP, KZB, KZE, KT = 0.5, 3.6, 4.7, 0.5
PITCH, OVER, RT = 28.0, 0.45, 0.15
CPY, CFY, CZW, CZF = -5.95, -6.3, 3.55, 3.0


def canteen():
    names = hd.materials("canteen", ("wall", "trim.architecture.stone-block", (0.7, 0.67, 0.61), 3.0),
                         ("roof", "trim.metal.corrugated", (0.6, 0.58, 0.55), 2.0, 1.0),
                         ("trim", "trim.wood.planks", (0.62, 0.54, 0.45), 1.5))
    p = hd.new_piece("bld.canteen.t1.lod0", names)
    rng = random.Random(57)
    _kitchen(p)
    _kitchen_roof(p, rng)
    _chimney(p)
    _canopy(p, rng)
    _queue(p)
    _kitchen_yard(p, rng)
    gp.granary(p, rng)
    gp.dock(p, rng)
    p.socket("socket.door", (-2.3, -6.9, 0.0))
    parts.facet_small_boxes(p)
    return hd.finish_hd(p)


# ---------------------------------------------------------------------------
# 厨房大厅
# ---------------------------------------------------------------------------

def _kitchen(p):
    corners = [(KX0, KY0), (KX1, KY0), (KX1, KY1), (KX0, KY1)]
    lower = [[Opening(0.95, 1.0, 0.0, 2.3, "door"), Opening(3.0, 1.7, 0.95, 1.05, "open"), Opening(5.3, 1.7, 0.95, 1.05, "open"),
              Opening(7.0, 0.9, 1.0, 1.5)],
             [Opening(0.7, 0.6, 1.9, 0.7)],
             [Opening(1.5, 1.2, 1.1, 1.5), Opening(3.6, 1.0, 0.0, 2.2, "door"), Opening(5.7, 1.2, 1.1, 1.5)],
             [Opening(1.3, 1.0, 1.2, 1.4), Opening(5.8, 1.0, 1.2, 1.4)]]
    upper = [[Opening(o, 1.1, 0.2, 0.6) for o in (2.0, 3.9, 5.8)], [], [Opening(1.5, 1.1, 0.2, 0.6), Opening(5.7, 1.1, 0.2, 0.6)], []]
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        kit.wall_segment(p, a, b, KZP, KZB - KZP, KT, lower[i])
        kit.wall_segment(p, a, b, KZB, KZE - KZB, KT, upper[i])
    parts.box(p, (KCX, KCY, KZP + 0.05), (KW - 0.8, KD - 0.8, 0.1), p.wall, facet=True)
    outline = hd.outline_rect(KW, KD, (KCX, KCY))
    hd.band(p, outline, hd.plinth_profile(KZP + 0.05, 0.12), p.wall)
    hd.band(p, outline, hd.string_profile(0.2, 0.09), p.wall, z=KZB - 0.05)
    hd.band(p, outline, [(-0.05, 0.0), (0.08, 0.0), (0.08, 0.1), (0.16, 0.16), (0.16, 0.3), (-0.05, 0.3)], p.wall, z=KZE - 0.3)
    for c, da, db in (((KX0, KY0), (1, 0), (0, 1)), ((KX1, KY0), (-1, 0), (0, 1))):
        fx.quoins(p, c, da, db, KZP + 0.04, KZE - 0.32, p.wall, course=0.4, long=0.5, short=0.28)
    m_front = hd.wall_frame((KX0, KY0), (KX1, KY0))
    for off in (3.0, 5.3):
        _hatch(p, m_front, off, KZP + 0.95, 1.7, 1.05)
    # 西墙根柴垛（厨房灶用）与铁皮小披檐。
    dk.log_stack(p, (-6.62, -1.25, 0.0), -math.pi / 2, 0.62, 7, 10, 0.09, p.trim, random.Random(5))
    t = math.radians(14)
    for y in (-2.25, -0.25):
        parts.box(p, (-6.95, y, 0.68), (0.07, 0.07, 1.36), p.trim, facet=True)
    dk.sheet(p, dk.frame3((-6.3, -1.25, 1.58), (0, 1, 0), (-math.cos(t), 0, -math.sin(t))), 2.3, 0.86, p.roof)
    # 檐沟与落水管（前檐落水穿雨棚进桶，后檐进桶）。
    eave_z = KZE - OVER * math.tan(math.radians(PITCH))
    for sgn in (-1, 1):
        y = KCY + sgn * (KD / 2 + OVER + 0.08)
        fx.gutter(p, (KX0 - OVER, y, eave_z - 0.07), (KX1 + 0.1, y, eave_z - 0.07), p.roof, 0.09)
    fx.downpipe(p, (1.3, KCY - KD / 2 - OVER - 0.08, eave_z - 0.1), (1.3, KY0), 0.95, (0, -1), p.roof, 0.055, 0.25)
    fx.downpipe(p, (-0.4, KCY + KD / 2 + OVER + 0.08, eave_z - 0.1), (-0.4, KY1), 0.95, (0, 1), p.roof, 0.055, 0.22)
    parts.barrel(p, (1.3, KY0 - 0.72, 0.0), 0.32, 0.9, p.trim, p.roof)
    parts.barrel(p, (-0.4, KY1 + 0.7, 0.0), 0.32, 0.9, p.trim, p.roof)


def _hatch(p, m, off: float, z_sill: float, w: float, h: float):
    """打饭窗口：出餐台板与托架、上翻挡板（两根撑杆）、窗内暖光面（夜间点亮）、窗框。"""
    hd.oblock(p, m, (off, 0.26, z_sill - 0.03), (w + 0.3, 0.55, 0.06), p.trim)
    for dx in (-w / 2 + 0.1, w / 2 - 0.1):
        parts.beam(p, m @ Vector((off + dx, 0.02, z_sill - 0.45)), m @ Vector((off + dx, 0.45, z_sill - 0.06)), 0.05, 0.05, p.trim, facet=True)
    hinge = Vector((off, 0.04, z_sill + h + 0.06))
    a = math.radians(112)
    flap = m @ Matrix.Translation(hinge) @ Matrix.Rotation(a, 4, "X")
    hd.oblock(p, flap, (0, 0, -h / 2 - 0.05), (w + 0.12, 0.05, h + 0.1), p.trim)
    for zz in (-0.2, -h + 0.1):
        hd.oblock(p, flap, (0, 0.035, zz), (w + 0.12, 0.03, 0.08), p.roof, facet=True)
    tip = flap @ Vector((0, 0, -h - 0.05))
    for dx in (-w / 2 + 0.1, w / 2 - 0.1):
        ft.tube(p, m @ Vector((off + dx, 0.48, z_sill)), tip + m.to_3x3() @ Vector((dx, 0, 0)), 0.018, p.trim, 5, soft=False)
    for dx in (-w / 2 + 0.04, w / 2 - 0.04):
        hd.oblock(p, m, (off + dx, 0.02, z_sill + h / 2), (0.08, 0.06, h + 0.08), p.trim, facet=True)
    p.mark_glass(hd.oblock(p, m, (off, -0.42, z_sill + h / 2), (w - 0.1, 0.02, h - 0.1), p.trim, facet=True))


# ---------------------------------------------------------------------------
# 屋面、天窗、蒸汽管、烟囱
# ---------------------------------------------------------------------------

def _slope(sign: int):
    a = math.radians(PITCH)
    reach = KD / 2 + OVER
    eave = Vector((KCX, KCY + sign * reach, KZE - OVER * math.tan(a)))
    up = Vector((0, -sign * math.cos(a), math.sin(a)))
    normal = Vector((1, 0, 0)).cross(up)
    if normal.z < 0:
        normal = -normal
    return fx.slope_frame(eave + normal * RT, (1, 0, 0), up), reach / math.cos(a)


def _kitchen_roof(p, rng):
    ridge = kit.gable_roof(p, KW, KD, KZE, PITCH, overhang=OVER, thickness=RT, origin=(KCX, KCY))
    for sign in (-1, 1):
        m, length = _slope(sign)
        patches = [(-1.6, 1.4, 0.9, 1.2)] if sign < 0 else [(2.1, 2.2, 0.9, 1.0), (-3.0, 0.6, 0.9, 1.3)]
        parts.corrugated_roof(p, m, KW + 2 * OVER - 0.1, length - 0.1, p.roof, rng, 0.9, 2, patches=patches)
    rz = ridge + RT
    parts.box(p, (KCX, KCY, rz + 0.08), (KW + 2 * OVER, 0.42, 0.12), p.roof, facet=True)
    # 屋脊百叶排汽天窗（厨房蒸汽从这里散出）。
    lx0, lx1 = KCX - 2.3, KCX + 2.0
    lc, ll = (lx0 + lx1) / 2, lx1 - lx0
    parts.box(p, (lc, KCY, rz + 0.2), (ll, 1.0, 0.5), p.trim)
    for sgn in (-1, 1):
        mm = Matrix.Translation((lc, KCY + sgn * 0.5, 0)) @ Matrix.Rotation(math.pi if sgn < 0 else 0.0, 4, "Z")
        for k in range(3):
            fx.louver(p, mm, -ll / 2 + ll * (k + 0.5) / 3, rz + 0.27, ll / 3 - 0.12, 0.36, p.trim)
        hd.oblock(p, Matrix.Translation((lc, KCY + sgn * 0.33, rz + 0.62)) @ Matrix.Rotation(-sgn * math.radians(PITCH), 4, "X"),
                  (0, 0, 0), (ll + 0.4, 0.74, 0.05), p.roof)
    parts.box(p, (lc, KCY, rz + 0.8), (ll + 0.45, 0.18, 0.08), p.roof, facet=True)
    p.socket("socket.steam.0", (lc, KCY, rz + 1.0))
    # 三根蒸汽管：前坡两根、后坡一根，带泛水锥与三脚防雨帽。
    for k, (sign, x, s) in enumerate(((-1, -5.0, 2.1), (-1, 0.6, 2.4), (1, -2.9, 2.0))):
        m, _ = _slope(sign)
        base = m @ Vector((x - KCX, s, 0.0))
        top = base.z + 1.35
        ft.tube(p, base - Vector((0, 0, 0.3)), (base.x, base.y, top), 0.15, p.roof, 10)
        ft.lathe(p, [(0.0, 0.0), (0.34, 0.0), (0.16, 0.22), (0.0, 0.22)], p.roof, 10, center=(base.x, base.y, base.z - 0.05), soft=False)
        for j in range(3):
            ang = 2 * math.pi * j / 3
            ft.tube(p, (base.x + math.cos(ang) * 0.12, base.y + math.sin(ang) * 0.12, top - 0.02),
                    (base.x + math.cos(ang) * 0.26, base.y + math.sin(ang) * 0.26, top + 0.16), 0.014, p.roof, 4, soft=False)
        ft.lathe(p, [(0.0, 0.0), (0.38, 0.0), (0.0, 0.18)], p.roof, 10, center=(base.x, base.y, top + 0.15), soft=False)
        p.socket(f"socket.steam.{k + 1}", (base.x, base.y, top + 0.1))


def _chimney(p):
    """西山墙外挑石砌大烟囱：墙前烟囱腹、檐下收分泛水、穿出檐口的方身与两道铁箍、双烟囱帽。"""
    cx, cy = KX0 - 0.45, KCY
    parts.box(p, (cx, cy, (KZE - 0.2) / 2), (0.92, 1.7, KZE - 0.2), p.wall)
    hd.faces_hexa(p, [(cx - 0.46, cy - 0.85, KZE - 0.2), (cx + 0.46, cy - 0.85, KZE - 0.2), (cx - 0.46, cy + 0.85, KZE - 0.2),
                      (cx + 0.46, cy + 0.85, KZE - 0.2), (cx - 0.42, cy - 0.5, KZE + 0.4), (cx + 0.46, cy - 0.5, KZE + 0.4),
                      (cx - 0.42, cy + 0.5, KZE + 0.4), (cx + 0.46, cy + 0.5, KZE + 0.4)], p.wall)
    top = 10.6
    fx.chimney_hd(p, cx + 0.02, cy, KZE + 0.3, top, 0.95, p.wall, p.roof, pots=2)
    for z in (7.2, 9.0):
        parts.box(p, (cx + 0.02, cy, z), (1.0, 1.0, 0.07), p.roof, facet=True)
    hd.band(p, hd.outline_rect(0.92, 1.7, (cx, cy)), hd.plinth_profile(0.55, 0.08), p.wall)
    p.socket("socket.smoke.0", (cx + 0.02, cy, top + 0.65))


# ---------------------------------------------------------------------------
# 排队雨棚与队列
# ---------------------------------------------------------------------------

def _canopy(p, rng):
    x0, x1 = KX0 - 0.1, KX1 + 0.1
    xs = [KX0 + 0.2 + k * (KW - 0.4) / 4 for k in range(5)]
    for x in xs:
        parts.box(p, (x, CPY, 0.08), (0.32, 0.32, 0.16), p.wall, facet=True)
        parts.box(p, (x, CPY, (CZF - 0.3) / 2 + 0.08), (0.16, 0.16, CZF - 0.46), p.trim)
        for dx in (-1, 1):
            if x0 + 0.3 < x + dx * 0.6 < x1 - 0.3:
                parts.beam(p, (x, CPY, CZF - 1.0), (x + dx * 0.6, CPY, CZF - 0.4), 0.08, 0.08, p.trim, facet=True)
    parts.box(p, ((x0 + x1) / 2, CPY, CZF - 0.27), (x1 - x0, 0.16, 0.26), p.trim)
    parts.box(p, ((x0 + x1) / 2, KY0 - 0.07, CZW - 0.25), (x1 - x0, 0.14, 0.2), p.trim)
    slope = (CZW - CZF) / (KY0 - CFY)
    for k in range(6):
        x = x0 + 0.06 + k * (x1 - x0 - 0.12) / 5
        parts.beam(p, (x, KY0 - 0.1, CZW - 0.12), (x, CFY, CZF - 0.12 - (CPY - CFY) * slope), 0.07, 0.15, p.trim, facet=True)
    for y in (-3.7, -4.9):
        z = CZW - (KY0 - y) * slope
        parts.box(p, ((x0 + x1) / 2, y, z - 0.02), (x1 - x0, 0.08, 0.08), p.trim, facet=True)
    zf = CZF - (CPY - CFY) * slope
    m = fx.slope_frame((((x0 + x1) / 2), CFY, zf), (1, 0, 0), (0, KY0 - CFY, CZW - zf))
    run = math.hypot(KY0 - CFY, CZW - zf)
    parts.corrugated_roof(p, m, x1 - x0, run, p.roof, rng, 0.9, 1, lift=0.045, patches=[(1.2, 1.0, 0.9, 1.4)])
    fx.gutter(p, (x0, CFY - 0.1, zf - 0.03), (x1, CFY - 0.1, zf - 0.03), p.roof, 0.075)
    fx.downpipe(p, (x0 + 0.15, CFY - 0.1, zf - 0.06), (x0 + 0.15, CPY), 0.95, (0, -1), p.roof, 0.05, 0.3)
    parts.barrel(p, (x0 + 0.15, CPY - 0.48, 0.0), 0.3, 0.88, p.trim, p.roof)
    for k in (1, 3, 4):
        x = x0 + 0.06 + k * (x1 - x0 - 0.12) / 5
        parts.hanging_lamp(p, x, -4.3, CZW - (KY0 + 4.3) * slope - 0.16, 0.3, p.roof)


def _queue(p):
    """蛇形排队栏：贴墙一道木栏（窗口通道外沿，东端留口）、外侧一道绳栏（西端留口）；入口立空白配给告示板。"""
    ya, yb = -3.75, -4.9
    posts = [KX0 + 0.1 + k * 1.18 for k in range(7)]
    for x in posts:
        parts.box(p, (x, ya, 0.52), (0.09, 0.09, 1.04), p.trim, facet=True)
    for z in (1.0, 0.55):
        parts.box(p, ((posts[0] + posts[-1]) / 2, ya, z), (posts[-1] - posts[0] + 0.1, 0.06, 0.07), p.trim, facet=True)
    posts = [-5.3 + k * 1.38 for k in range(6)]
    for x in posts:
        ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.16, 0.06), (0.04, 0.09), (0.04, 0.98), (0.06, 1.02), (0.0, 1.06)], p.trim, 8,
                 center=(x, yb, 0.0), soft=True)
    for a, b in zip(posts[:-1], posts[1:]):
        ft.rope(p, (a, yb, 0.95), (b, yb, 0.95), p.trim, 0.016, 0.12, 6, 5)
    # 配给告示板：两根立柱、带框空白板、小双坡顶、几张钉着的空白纸。
    bx, by = 1.3, -6.72
    for dx in (-0.66, 0.66):
        parts.box(p, (bx + dx, by, 1.2), (0.1, 0.1, 2.4), p.trim, facet=True)
    mb = hd.wall_frame((bx - 1, by), (bx + 1, by))
    fx.sign_blank(p, mb, 1.0, 1.75, 1.3, 0.95, p.trim, p.trim, 0.06)
    for sgn in (-1, 1):
        hd.oblock(p, Matrix.Translation((bx, by + sgn * 0.13, 2.47)) @ Matrix.Rotation(-sgn * 0.6, 4, "X"), (0, 0, 0), (1.6, 0.3, 0.03),
                  p.roof, facet=True)
    for dx, dz, w, h in ((-0.35, 1.95, 0.3, 0.4), (0.05, 1.9, 0.28, 0.36), (0.38, 1.98, 0.26, 0.34), (-0.1, 1.48, 0.32, 0.26)):
        parts.box(p, (bx + dx, by - 0.125, dz), (w, 0.01, h), p.wall, facet=True, pitch=dx * 0.1)


def _kitchen_yard(p, rng):
    """后院：后门台阶、煤箱（木板围、煤块露顶）、两只泔水桶、一摞菜箱。"""
    parts.box(p, (-2.0, KY1 + 0.6, 0.12), (1.4, 0.35, 0.24), p.wall)
    bx, by = -4.9, 6.25
    parts.box(p, (bx, by + 0.6, 0.45), (1.9, 0.08, 0.9), p.trim)
    for dx in (-0.95, 0.95):
        parts.box(p, (bx + dx, by, 0.45), (0.08, 1.25, 0.9), p.trim)
    parts.box(p, (bx, by - 0.6, 0.2), (1.9, 0.08, 0.4), p.trim)
    dk.rubble(p, (bx, by + 0.05, 0.1), 0.75, p.roof, rng, 16, (0.16, 0.3), 0.6)
    dk.mound(p, (bx, by + 0.1, 0.15), 0.85, 0.5, 0.55, p.roof, rng, lumps=0.2)
    ft.tube(p, (bx + 1.05, by - 0.4, 0.05), (bx + 1.1, by - 0.2, 1.25), 0.018, p.trim, 5, soft=False)
    parts.box(p, (bx + 1.04, by - 0.42, 0.18), (0.24, 0.05, 0.3), p.roof, facet=True, roll=0.08)
    for x in (-3.65, -3.08):
        dk.drum(p, (x, KY1 + 0.6, 0.0), p.roof, 0.27, 0.78)
    # 灶台排烟罩的方风管：穿后墙、贴墙上行、在檐沟下折出、立管顶防雨帽（油烟与水汽从这里出）。
    dx, y0, y1 = -2.95, KY1 + 0.23, KY1 + 0.85
    parts.box(p, (dx, KY1 + 0.03, 2.6), (0.62, 0.06, 0.52), p.roof, facet=True)
    parts.box(p, (dx, y0, 3.15), (0.45, 0.35, 1.2), p.roof)
    parts.beam(p, (dx, y0, 3.65), (dx, y1, 4.05), 0.45, 0.35, p.roof)
    parts.box(p, (dx, y1, 5.25), (0.45, 0.35, 2.4), p.roof)
    for z in (3.9, 5.0, 6.0):
        parts.box(p, (dx, (y0 + y1) / 2 if z < 4 else y1, z), (0.5, 0.4 if z > 4 else 0.7, 0.05), p.roof, facet=True)
    parts.beam(p, (dx, KY1 + 0.02, 5.4), (dx, y1 - 0.17, 5.4), 0.06, 0.06, p.roof, facet=True)
    for sx in (-0.2, 0.2):
        for sy in (-0.15, 0.15):
            parts.box(p, (dx + sx, y1 + sy, 6.55), (0.03, 0.03, 0.2), p.roof, facet=True)
    hd.oblock(p, Matrix.Translation((dx, y1, 6.7)), (0, 0, 0), (0.75, 0.65, 0.05), p.roof)
    for k, (dx, dz, yaw) in enumerate(((0.0, 0.0, 0.05), (0.62, 0.0, -0.04), (0.3, 0.42, 0.1))):
        parts.crate(p, (0.3 + dx, 5.9, dz), (0.58, 0.42, 0.42), yaw, p.trim)
