"""医务所（城中医院，HD）：野战医院长成的常设病房——两层抹灰病房楼、门廊与担架坡道、救护车位、帆布分诊帐、
屋顶水塔与锅炉烟囱、后院晾晒床单。

核心职责：拼装 bld.clinic.t1.lod0（3×2 格，≤ 22.5×14.5 米，预算 6 万面）。病房楼为抹灰砖石墙、勒脚/腰线/檐口三道线脚、
          转角隅石、成排长窗（上层病房窗高、带横档亮子），西端转角隔离病房的窄窗加铁栅；28° 铁皮立边屋面带补丁与绑扎苫布、
          屋脊两座百叶通风天窗与两座病房烟囱；正面钢柱门廊（立边铺顶、带白盘十字图形牌的檐板、吊灯与壁灯、候诊长椅），
          西侧担架坡道与救护车位；东侧帆布分诊帐、后部锅炉房 + 钢架水塔 + 圆烟囱与后院见 buildings_hd_clinic_parts。
交互契约：clinic() 返回 kit_hd.finish_hd 的 (对象, 挂点)；材质槽 wall=抹灰、roof=帆布（帐篷、床单、担架、苫布）、
          trim=涂装钢（门窗框、屋面、檐沟、水塔、气瓶，即图形牌的蓝绿十字色）；挂点 socket.door / socket.smoke.0（锅炉烟囱）/
          socket.smoke.1（东病房烟囱）/ socket.steam.0（锅炉房排汽口）。Blender 内 −Y 为正面，轴心为占地底面中心。
约束与禁忌：不用红十字标志，图形只用白圆盘 + 蓝绿十字方块；不写文字；雪、湿、锈、烟熏交给着色器；几何 z ≥ 0；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_clinic_parts as cp
import buildings_hd_core_parts as parts
import dressing_kit as dk
import frontier_kit as ft
import kit_architecture as kit
import kit_hd as hd
import kit_hd_fixtures as fx
from kit_architecture import Opening

X0, X1, Y0, Y1 = -9.6, 4.4, -3.4, 4.0
CX, CY, W, D = (X0 + X1) / 2, (Y0 + Y1) / 2, X1 - X0, Y1 - Y0
ZP, FH, T = 0.55, 3.2, 0.45
ZE = ZP + 2 * FH
PITCH, OVER, RT = 28.0, 0.5, 0.16
DECK, PY = 0.5, -6.15


def clinic():
    names = hd.materials("clinic", ("wall", "trim.architecture.plaster", (0.76, 0.74, 0.68), 2.5),
                         ("roof", "trim.fabric.canvas", (0.64, 0.61, 0.53), 1.5),
                         ("trim", "trim.metal.painted", (0.6, 0.64, 0.63), 2.0, 1.0))
    p = hd.new_piece("bld.clinic.t1.lod0", names)
    rng = random.Random(41)
    _ward_block(p)
    _roof(p, rng)
    _porch(p)
    _bay(p)
    cp.service_wing(p, rng)
    cp.triage_annex(p, rng)
    cp.back_yard(p, rng)
    p.socket("socket.door", (CX, -7.15, 0.0))
    parts.facet_small_boxes(p)
    return hd.finish_hd(p)


# ---------------------------------------------------------------------------
# 病房楼
# ---------------------------------------------------------------------------

def _openings():
    def win(o, w=1.2):
        return Opening(o, w, 0.85, 1.75)

    def up(o, w=1.2):
        return Opening(o, w, 0.7, 1.85)

    bay = [1.3 + 1.9 * k for k in range(7)]
    # 第四跨是门道；计算出的 1.3 + 1.9 * 3 并不精确等于 7.0，按序号选择而非比较浮点坐标。
    south = ([win(o) for index, o in enumerate(bay) if index != 3] + [Opening(7.0, 1.7, 0.0, 2.55, "door")],
             [Opening(1.3, 0.9, 0.95, 1.5)] + [up(o) for index, o in enumerate(bay[1:], 1) if index != 3])
    east = ([Opening(2.2, 1.2, 0.0, 2.3, "door"), win(5.4)], [up(1.8), up(3.7), up(5.6)])
    north = ([win(1.3), win(3.2), Opening(5.1, 1.2, 0.0, 2.3, "door"), win(7.0)], [up(o) for o in bay])
    west = ([win(1.9), win(4.4)], [up(1.9), up(4.1), Opening(6.3, 0.9, 0.95, 1.5)])
    return [south, east, north, west]


def _ward_block(p):
    corners = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    sides = _openings()
    for floor in range(2):
        z0 = ZP + floor * FH
        for i, side in enumerate(sides):
            kit.wall_segment(p, corners[i], corners[(i + 1) % 4], z0, FH, T, side[floor])
            # 窗套：两侧抹灰贴脸 + 过梁正中拱心石（套件只给窗台与过梁）。
            m = hd.wall_frame(corners[i], corners[(i + 1) % 4])
            for o in side[floor]:
                if o.kind != "window":
                    continue
                for sx in (-1, 1):
                    hd.oblock(p, m, (o.offset + sx * (o.width / 2 + 0.06), 0.03, z0 + o.sill + o.height / 2), (0.1, 0.06, o.height + 0.04),
                              p.wall, facet=True)
                hd.oblock(p, m, (o.offset, 0.06, z0 + o.sill + o.height + 0.1), (0.2, 0.1, 0.24), p.wall, facet=True)
    # 两层楼板（从门窗洞看进去不透空）。
    parts.box(p, (CX, CY, ZP + 0.05), (W - 0.6, D - 0.6, 0.1), p.wall, facet=True)
    outline = hd.outline_rect(W, D, (CX, CY))
    hd.band(p, outline, hd.plinth_profile(ZP + 0.05, 0.14), p.wall)
    hd.band(p, outline, hd.string_profile(0.24, 0.1), p.wall, z=ZP + FH - 0.12)
    hd.band(p, outline, hd.cornice_profile(0.42, 0.34), p.wall, z=ZE - 0.42)
    for c, da, db in (((X0, Y0), (1, 0), (0, 1)), ((X1, Y0), (-1, 0), (0, 1)), ((X1, Y1), (-1, 0), (0, -1)), ((X0, Y1), (1, 0), (0, -1))):
        fx.quoins(p, c, da, db, ZP + 0.04, ZE - 0.44, p.wall, course=0.42, long=0.56, short=0.3)
    # 西南转角隔离病房：两面窄窗加竖向铁栅、窗顶小雨罩；墙上一只排风百叶。
    z_iso = ZP + FH + 0.95
    for a, b, n in (((X0 + 0.85, Y0 - 0.07), (X0 + 1.75, Y0 - 0.07), (0, -1)), ((X0 - 0.07, Y0 + 0.65), (X0 - 0.07, Y0 + 1.55), (-1, 0))):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        for k in range(6):
            q = a.lerp(b, (k + 0.5) / 6)
            ft.tube(p, (q.x, q.y, z_iso - 0.05), (q.x, q.y, z_iso + 1.55), 0.016, p.trim, 5, soft=False)
        for z in (z_iso - 0.02, z_iso + 1.52):
            parts.beam(p, (a.x, a.y, z), (b.x, b.y, z), 0.05, 0.03, p.trim, facet=True)
        mid = (a + b) / 2
        parts.box(p, (mid.x + n[0] * 0.18, mid.y + n[1] * 0.18, z_iso + 1.78), (1.2 if n[1] else 0.42, 0.42 if n[1] else 1.2, 0.05), p.trim,
                  facet=True, roll=-0.25 * n[1], pitch=0.25 * n[0])
    m_west = hd.wall_frame((X0, Y1), (X0, Y0))
    fx.louver(p, m_west, 5.2, ZP + FH + 2.15, 0.6, 0.45, p.trim)
    # 正面一扇被铁板钉死的底层窗（战时碎窗后封堵）。
    m_front = hd.wall_frame((X0, Y0), (X1, Y0))
    zw = ZP + 0.85 + 0.875
    hd.oblock(p, m_front @ Matrix.Translation((3.2, 0.03, zw)) @ Matrix.Rotation(0.03, 4, "Y"), (0, 0, 0), (1.3, 0.03, 1.85), p.trim)
    for dz in (-0.55, 0.0, 0.55):
        hd.oblock(p, m_front, (3.2, 0.06, zw + dz), (1.45, 0.025, 0.08), p.trim, facet=True)
    # 入口轴线二层不开窗，挂蓝绿钢牌白盘十字（远看的识别点）。
    zc = ZP + FH + 1.5
    parts.box(p, (CX, Y0 - 0.04, zc), (1.7, 0.06, 1.7), p.trim)
    parts.pictogram(p, (CX, Y0 - 0.07, zc), 0.0, 0.66, p.wall, p.trim)
    # 外挂帆布卷帘（病房遮光）：几扇上层窗放下不同长度。
    m_north = hd.wall_frame((X1, Y1), (X0, Y1))
    z_top = ZP + FH + 0.7 + 1.85
    for m, off, drop in ((m_front, 5.1, 0.75), (m_front, 10.8, 1.2), (m_north, 3.2, 0.6), (m_north, 8.9, 1.25), (m_north, 12.7, 0.9),
                         (m_west, 1.9, 0.85)):
        hd.oblock(p, m, (off, 0.1, z_top + 0.07), (1.36, 0.13, 0.13), p.trim, facet=True)
        hd.oblock(p, m, (off, 0.1, z_top - drop / 2), (1.2, 0.02, drop), p.roof, facet=True)
        hd.oblock(p, m, (off, 0.1, z_top - drop), (1.24, 0.04, 0.04), p.trim, facet=True)
    # 山墙百叶（阁楼通风）。
    rise = D / 2 * math.tan(math.radians(PITCH))
    fx.louver(p, m_west, CY - Y1 + D, ZE + rise * 0.42, 1.0, 0.7, p.trim)
    fx.louver(p, hd.wall_frame((X1, Y0), (X1, Y1)), CY - Y0, ZE + rise * 0.42, 1.0, 0.7, p.trim)
    # 落水管与雨水桶；后墙热水管自锅炉房沿墙进病房。
    eave_z = ZE - OVER * math.tan(math.radians(PITCH))
    for sgn in (-1, 1):
        y = CY + sgn * (D / 2 + OVER + 0.08)
        fx.gutter(p, (X0 - OVER, y, eave_z - 0.07), (X1 + OVER, y, eave_z - 0.07), p.trim, 0.09)
    for x, sgn, bottom in ((X0 + 0.32, -1, 0.12), (X1 - 0.32, -1, 0.12), (X1 - 0.32, 1, 0.92), (-4.45, 1, 0.12)):
        wall_y = Y0 if sgn < 0 else Y1
        fx.downpipe(p, (x, CY + sgn * (D / 2 + OVER + 0.08), eave_z - 0.1), (x, wall_y), bottom, (0, sgn), p.trim, 0.055, 0.22)
    parts.barrel(p, (X1 - 0.32, Y1 + 0.62, 0.0), 0.32, 0.9, p.trim)
    fx.pipe(p, [(-4.75, Y1 + 0.45, 3.3), (2.15, Y1 + 0.45, 3.3), (2.15, Y1 + 0.02, 3.3)], 0.07, p.trim, flange_every=2.2)
    fx.valve(p, (-1.8, Y1 + 0.45, 3.3), (0, 1, 0), 0.07, p.trim)
    for x in (-3.6, -1.1, 0.7):
        parts.box(p, (x, Y1 + 0.24, 3.3), (0.06, 0.46, 0.05), p.trim, facet=True)


# ---------------------------------------------------------------------------
# 屋面
# ---------------------------------------------------------------------------

def _slope(sign: int):
    """前坡 sign=-1 / 后坡 +1 的坡面坐标系（原点在檐口中点、立边顶面）。"""
    a = math.radians(PITCH)
    reach = D / 2 + OVER
    eave = Vector((CX, CY + sign * reach, ZE - OVER * math.tan(a)))
    up = Vector((0, -sign * math.cos(a), math.sin(a)))
    normal = Vector((1, 0, 0)).cross(up)
    if normal.z < 0:
        normal = -normal
    return fx.slope_frame(eave + normal * RT, (1, 0, 0), up), reach / math.cos(a)


def _roof(p, rng):
    with parts.slots_as(p, roof=p.trim):
        ridge = kit.gable_roof(p, W, D, ZE, PITCH, overhang=OVER, thickness=RT, origin=(CX, CY))
    fx.gable_courses(p, W, D, ZE, PITCH, OVER, RT, p.trim, origin=(CX, CY), kind="seams", spacing=0.55)
    # 补丁铁皮（新旧不一、略斜），后坡一块绑扎苫布压着两只沙袋。
    for x in (CX - 3.5, CX + 3.5):
        _dormer(p, x)
    for sign, x, s, w, h, yaw in ((-1, -8.6, 2.1, 1.5, 1.2, 0.04), (-1, -1.2, 1.2, 1.1, 1.5, -0.05), (-1, 2.6, 3.0, 1.6, 1.1, 0.02),
                                  (1, -5.6, 1.6, 1.3, 1.2, -0.03), (1, 0.8, 2.8, 1.2, 1.0, 0.05)):
        m, _ = _slope(sign)
        hd.oblock(p, m @ Matrix.Translation((x - CX, s, 0.06)) @ Matrix.Rotation(yaw, 4, "Z"), (0, 0, 0), (w, h, 0.025), p.trim, facet=True)
    # 两坡檐口上方双管挡雪栏（冷港铁皮屋面必备，防雪团砸到门廊与晾衣场）。
    for sign in (-1, 1):
        m, _ = _slope(sign)
        half = W / 2 + OVER - 0.25
        for k in range(int(2 * half / 1.6) + 1):
            x = -half + k * (2 * half / int(2 * half / 1.6))
            hd.oblock(p, m, (x, 0.62, 0.08), (0.05, 0.22, 0.12), p.trim, facet=True)
        for s, z in ((0.55, 0.11), (0.7, 0.11)):
            ft.tube(p, m @ Vector((-half, s, z)), m @ Vector((half, s, z)), 0.022, p.trim, 6, soft=False)
    m, length = _slope(1)
    tarp = m @ Matrix.Translation((-2.6 - CX, 2.4, 0.07)) @ Matrix.Rotation(0.06, 4, "Z")
    hd.oblock(p, tarp, (0, 0, 0), (2.3, 1.9, 0.03), p.roof, facet=True)
    for dx in (-0.8, 0.8):
        ft.tube(p, tarp @ Vector((dx, -0.95, 0.03)), tarp @ Vector((dx, 0.95, 0.03)), 0.015, p.roof, 4, soft=False)
        q = tarp @ Vector((dx, 0.7, 0.1))
        dk.sandbag(p, q, rng.uniform(-0.2, 0.2), p.roof, (0.6, 0.34, 0.16), 0.0, -math.radians(PITCH))
    # 屋脊：两座百叶通风天窗（病房换气）与两座病房烟囱。
    rz = ridge + RT
    for x in (-5.3, 0.1):
        parts.box(p, (x, CY, rz + 0.2), (2.2, 0.9, 0.62), p.wall)
        for sgn in (-1, 1):
            mm = Matrix.Translation((x, CY + sgn * 0.45, 0)) @ Matrix.Rotation(math.pi if sgn < 0 else 0.0, 4, "Z")
            fx.louver(p, mm, 0.0, rz + 0.25, 1.8, 0.4, p.trim)
            hd.oblock(p, Matrix.Translation((x, CY + sgn * 0.29, rz + 0.69)) @ Matrix.Rotation(-sgn * math.radians(PITCH), 4, "X"),
                      (0, 0, 0), (2.6, 0.66, 0.06), p.trim)
        parts.box(p, (x, CY, rz + 0.84), (2.65, 0.16, 0.08), p.trim, facet=True)
    for x, y in ((-8.3, CY + 0.9), (2.9, CY + 0.9)):
        base = ridge - 0.9 * math.tan(math.radians(PITCH)) - 0.1
        fx.chimney_hd(p, x, y, base, ridge + 1.6, 0.72, p.wall, p.trim, pots=2, flashing=p.trim)
    p.socket("socket.smoke.1", (2.9, CY + 0.9, ridge + 2.25))


def _dormer(p, x: float):
    """前坡平顶百叶通风罩（阁楼换气）：抹灰正墙带百叶、两侧楔形侧墙随坡面收进、平盖板前挑。"""
    a = math.tan(math.radians(PITCH))
    top = ZE + D / 2 * a + RT / math.cos(math.radians(PITCH))
    yf = -2.6
    zf = top - (CY - yf) * a
    zt = zf + 0.62
    yb = CY - (top - zt) / a
    parts.box(p, (x, yf, (zf - 0.1 + zt) / 2), (1.2, 0.12, zt - zf + 0.1), p.wall)
    fx.louver(p, hd.wall_frame((x - 0.6, yf - 0.06), (x + 0.6, yf - 0.06)), 0.6, zf + 0.3, 0.92, 0.42, p.trim)
    for s in (-1, 1):
        m = hd.wall_frame((x + s * 0.6, yf), (x + s * 0.6, yb))
        hd.prism(p, m, [(0.0, zf - 0.1), (yb - yf, zt - 0.02), (yb - yf, zt), (0.0, zt)], -0.08 if s > 0 else 0.0, 0.0 if s > 0 else 0.08,
                 p.wall)
    parts.box(p, (x, (yf - 0.2 + yb + 0.1) / 2, zt + 0.03), (1.4, yb - yf + 0.3, 0.06), p.trim)


# ---------------------------------------------------------------------------
# 正面门廊
# ---------------------------------------------------------------------------

def _porch(p):
    px0, px1 = CX - 3.6, CX + 3.6
    front = PY - 0.35
    parts.box(p, (CX, (Y0 + front + 0.15) / 2, DECK / 2), (6.8, Y0 - front - 0.15, DECK), p.wall)
    parts.box(p, (CX, front + 0.2, DECK - 0.03), (6.9, 0.12, 0.08), p.wall, facet=True)
    hd.stairs(p, (CX, front + 0.15 - 3 * 0.28, 0.0), 0.0, 2.4, 3, DECK / 3, 0.28, p.wall)
    # 钢柱、斜撑、前梁、墙上托梁与椽。
    z_wall, z_front = 3.62, 3.4
    for x in (CX - 3.3, CX - 1.1, CX + 1.1, CX + 3.3):
        parts.box(p, (x, PY, DECK + 0.04), (0.34, 0.34, 0.08), p.trim, facet=True)
        parts.box(p, (x, PY, (DECK + z_front - 0.3) / 2), (0.16, 0.16, z_front - 0.3 - DECK), p.trim)
        for dx in (-1, 1):
            if abs(x + dx * 0.6 - CX) < 3.6:
                parts.beam(p, (x, PY, z_front - 0.9), (x + dx * 0.6, PY, z_front - 0.32), 0.07, 0.07, p.trim, facet=True)
    parts.box(p, (CX, PY, z_front - 0.16), (7.3, 0.16, 0.3), p.trim)
    parts.box(p, (CX, Y0 - 0.07, z_wall - 0.2), (7.3, 0.14, 0.2), p.trim)
    slope = math.atan2(z_wall - z_front, Y0 - PY)
    for k in range(7):
        x = px0 + 0.1 + k * (7.0 / 6)
        parts.beam(p, (x, Y0 - 0.1, z_wall - 0.06), (x, front, z_front - 0.12 - 0.35 * math.tan(slope)), 0.07, 0.14, p.trim, facet=True)
    m = fx.slope_frame((CX, front, z_front - 0.35 * math.tan(slope)), (1, 0, 0), (0, Y0 - front, z_wall - z_front))
    run = math.hypot(Y0 - front, z_wall - z_front) - 0.02
    hd.oblock(p, m, (0, run / 2, 0.04), (7.4, run, 0.08), p.trim)
    fx.seams(p, m @ Matrix.Translation((0, 0, 0.08)), 7.3, run - 0.05, p.trim, spacing=0.5)
    # 檐板与图形牌：蓝绿钢板檐板，正中立一块牌，白盘十字。
    zf = z_front - 0.35 * math.tan(slope)
    parts.box(p, (CX, front - 0.04, zf + 0.1), (7.4, 0.05, 0.5), p.trim)
    parts.box(p, (CX, front - 0.02, zf + 0.82), (1.5, 0.06, 1.25), p.trim)
    for dx in (-0.55, 0.55):
        parts.beam(p, (CX + dx, front, zf + 1.2), (CX + dx, front + 0.9, zf + 0.12), 0.05, 0.05, p.trim, facet=True)
    parts.pictogram(p, (CX, front - 0.05, zf + 0.82), 0.0, 0.5, p.wall, p.trim)
    fx.gutter(p, (px0 - 0.1, front - 0.12, zf - 0.05), (px1 + 0.1, front - 0.12, zf - 0.05), p.trim, 0.07)
    ft.tube(p, (px1 + 0.02, front - 0.12, zf - 0.08), (px1 + 0.02, front - 0.12, 0.25), 0.045, p.trim, 8)
    ft.tube(p, (px1 + 0.02, front - 0.12, 0.25), (px1 + 0.02, front - 0.4, 0.06), 0.045, p.trim, 8)
    # 灯：门两侧壁灯、廊下两盏吊灯；候诊长椅两条。
    m_front = hd.wall_frame((X0, Y0), (X1, Y0))
    for off in (6.05, 7.95):
        fx.wall_lamp(p, m_front, off, 2.95, p.trim, 0.35)
    for k in (1, 5):
        parts.hanging_lamp(p, px0 + 0.1 + k * (7.0 / 6), -5.0, 3.36, 0.3, p.trim)
    for x in (CX - 2.0, CX + 2.0):
        parts.bench(p, (x, Y0 - 0.5, DECK), 0.0, 1.7, p.trim)
    # 西侧担架坡道（贴墙下行到救护车位）与扶手；廊台两端护栏。
    xr0, xr1, yr0, yr1 = CX - 3.4, -9.3, Y0 - 1.35, Y0 - 0.05
    hd.faces_hexa(p, [(xr1, yr0, 0.0), (xr0, yr0, 0.0), (xr1, yr1, 0.0), (xr0, yr1, 0.0),
                      (xr1, yr0, 0.03), (xr0, yr0, DECK), (xr1, yr1, 0.03), (xr0, yr1, DECK)], p.wall)
    parts.rail(p, [(xr1 + 0.15, yr0 + 0.06, 0.03), (xr0, yr0 + 0.06, DECK), (xr0, front + 0.25, DECK)], p.trim, 0.95, 1.1)
    parts.rail(p, [(px1 - 0.2, Y0 - 0.2, DECK), (px1 - 0.2, front + 0.25, DECK)], p.trim, 0.95, 1.1)
    # 门廊东侧墙前担架架（三副担架）。
    for x in (1.75, 3.65):
        parts.box(p, (x, Y0 - 0.25, 0.8), (0.07, 0.07, 1.6), p.trim, facet=True)
        for z in (0.38, 0.78, 1.18):
            parts.box(p, (x, Y0 - 0.5, z - 0.05), (0.06, 0.55, 0.05), p.trim, facet=True)
    for z in (0.38, 0.78, 1.18):
        parts.stretcher(p, (2.7, Y0 - 0.5, z + 0.02), 0.0, p.trim, p.roof)


def _bay(p):
    """救护车位：混凝土地坪、车轮挡、两根护柱、停着一辆双轮手推救护车（带半圆帆布篷）。"""
    parts.box(p, (-8.65, -5.95, 0.02), (4.7, 2.3, 0.04), p.wall, facet=True)
    for x in (-10.0, -8.1):
        parts.box(p, (x, -6.85, 0.08), (0.9, 0.22, 0.16), p.wall)
    for x in (-10.95, -6.55):
        parts.bollard(p, (x, -6.95, 0.0), p.wall, p.trim)
    cp.hand_ambulance(p, (-9.05, -6.0, 0.0), 0.06)
    m_front = hd.wall_frame((X0, Y0), (X1, Y0))
    fx.wall_lamp(p, m_front, 0.45, 2.7, p.trim, 0.45)
