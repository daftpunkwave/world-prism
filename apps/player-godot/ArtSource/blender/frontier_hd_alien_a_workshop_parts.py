"""泊星者主工坊（alien-workshop）的吊车、摇篮与半修模块、加工臂、工作台、侧翼散热舱、地缆与人类加装物。

核心职责：两条吊轨自壳内经倾斜舱口伸出 5 米，由两根收分刀形支腿与横梁托住，轨侧等距刻度灯；桥式吊车停在舱口外，
          小车吊着一块六角船体板；舱内摇篮三道弧形托臂托着一具胶囊模块，正面上方蒙皮拆开露出环形框、纵梁与发光芯，
          旁边是三段式加工臂，工具头对准缺口；左右三张单柱悬挑工作台带锚光屏（按壳体内壁定位）；+X 侧贴壳的倒角散热舱
          （切片与肋同倾、内侧贴合壳面、肋位合金箍、外侧与顶部散热片、倒角灯线、端面检修门），两根鹅颈风道自舱顶插回壳体，
          三根带等距卡箍的地缆钻入地下；舱前左侧有人类送来的货箱。
交互契约：由 frontier_hd_alien_a_workshop.workshop() 调用，几何写入同一 Piece；拱形尺寸、肋面位置、拱高函数、
          壳体半宽函数 shell_x(y, z) 与倾角由主模块传入；benches() 返回工作台前站位供工作挂点使用。
约束与禁忌：锚光只在灯线、刻度、屏与发光芯；人类加装物只在舱口附近、数量少；随机数由调用方传入固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_a_kit as ak
import frontier_kit as ft
import kit_hd as hd
from frontier_hd_alien_a_kit import blk
from frontier_kit import UP

RAIL_X, RAIL_Z, RAIL_IN, RAIL_OUT, LEG_Y = 5.0, 7.0, 4.0, -12.0, -11.6
CRANE_Y = -9.0
CX, CY, CZ, CR = 0.0, 0.6, 2.75, 1.3
ANNEX_DEPTH, ANNEX_ROOF = 3.8, 4.6
BENCHES = ((-1, -3.2), (-1, 1.8), (1, 1.8))   # (朝向侧, y)：x 由壳体内壁决定
IDENTITY_MATRIX = Matrix()


# ---------------------------------------------------------------------------
# 吊轨与桥式吊车
# ---------------------------------------------------------------------------

def crane(p, s, sizes, rib_y, arch_z, tau: float):
    length = RAIL_IN - RAIL_OUT
    mid = (RAIL_IN + RAIL_OUT) / 2
    for side in (-1, 1):
        x = side * RAIL_X
        hd.oblock(p, IDENTITY_MATRIX, (x, mid, RAIL_Z + 0.3), (0.44, length, 0.6), s.alloy)
        hd.oblock(p, IDENTITY_MATRIX, (x, mid, RAIL_Z + 0.62), (0.3, length - 0.1, 0.05), s.grate, facet=True)
        for i in range(13):
            y = RAIL_OUT + 0.6 + 1.2 * i
            blk(p, (x + side * 0.23, y, RAIL_Z + 0.3), (0.03, 0.07, 0.24 if i % 5 == 0 else 0.14), s.light)
        for y in (RAIL_IN - 0.15, RAIL_OUT + 0.15):
            blk(p, (x, y, RAIL_Z + 0.75), (0.5, 0.3, 0.3), s.alloy)
        for k in range(1, 5):
            a, b = sizes[k]
            z = arch_z(a, b, x) - 0.12
            y = rib_y[k] + z * tau
            ft.tube(p, (x, y, RAIL_Z + 0.55), (x, y, z), 0.07, s.alloy, 6, soft=False)
            blk(p, (x, y, RAIL_Z + 0.68), (0.5, 0.36, 0.2), s.alloy)
        foot = (x * 1.13, LEG_Y)
        ak.blade(p, [(foot[0], LEG_Y, -0.45), (x * 1.07, LEG_Y, 4.0), (x, LEG_Y, RAIL_Z + 0.3)], (0.55, 0.42), (0.34, 0.28),
                 s.shell, (side, 0, 0), light=s.light, pitch=0.6)
        ak.hex_prism(p, foot, 0.85, -0.5, 0.35, s.alloy, chamfer=0.15)
    hd.oblock(p, IDENTITY_MATRIX, (0.0, LEG_Y, RAIL_Z - 0.2), (2 * RAIL_X + 0.4, 0.5, 0.6), s.alloy)
    hd.oblock(p, IDENTITY_MATRIX, (0.0, LEG_Y - 0.26, RAIL_Z - 0.2), (2 * RAIL_X - 1.0, 0.03, 0.08), s.light, facet=True)
    # 桥式吊车：箱梁 + 端车 + 小车 + 吊钩 + 吊着的一块六角船体板。
    top = RAIL_Z + 0.65
    hd.oblock(p, IDENTITY_MATRIX, (0.0, CRANE_Y, top + 0.5), (2 * RAIL_X + 1.2, 0.75, 0.9), s.shell)
    hd.oblock(p, IDENTITY_MATRIX, (0.0, CRANE_Y - 0.39, top + 0.12), (2 * RAIL_X - 0.4, 0.03, 0.07), s.light, facet=True)
    for side in (-1, 1):
        hd.oblock(p, IDENTITY_MATRIX, (side * RAIL_X, CRANE_Y, top + 0.22), (0.8, 2.1, 0.45), s.alloy)
    tx = 1.6
    hd.oblock(p, IDENTITY_MATRIX, (tx, CRANE_Y, top + 1.25), (1.5, 1.3, 0.6), s.alloy)
    hd.oblock(p, IDENTITY_MATRIX, (tx, CRANE_Y - 0.66, top + 1.25), (1.1, 0.03, 0.08), s.light, facet=True)
    hook = 5.0
    for dx in (-0.25, 0.25):
        ft.tube(p, (tx + dx, CRANE_Y, top + 0.05), (tx + dx, CRANE_Y, hook + 0.35), 0.025, s.alloy, 4, soft=False)
    ft.lathe(p, [(0.0, hook - 0.35), (0.3, hook - 0.3), (0.38, hook + 0.1), (0.3, hook + 0.4), (0.0, hook + 0.45)], s.alloy, 10,
             center=(tx, CRANE_Y, 0.0), soft=False)
    plate_z = 3.3
    corners = ak.hexagon(1.35, 0.0, (tx, CRANE_Y))
    for j in (0, 2, 4):
        cx, cy = corners[j]
        ft.tube(p, (tx, CRANE_Y, hook - 0.32), (cx * 0.9 + tx * 0.1, cy * 0.9 + CRANE_Y * 0.1, plate_z + 0.15), 0.02, s.alloy, 4,
                soft=False)
    ak.hex_prism(p, (tx, CRANE_Y), 1.45, plate_z - 0.12, plate_z + 0.12, s.alloy)
    ak.hex_prism(p, (tx, CRANE_Y), 1.1, plate_z + 0.12, plate_z + 0.2, s.shell)


# ---------------------------------------------------------------------------
# 摇篮、半修模块、加工臂
# ---------------------------------------------------------------------------

def cradle(p, s, floor: float):
    hd.oblock(p, IDENTITY_MATRIX, (CX, CY, floor + 0.15), (5.8, 3.4, 0.3), s.alloy)
    ring_r = CR + 0.22
    for x in (-2.0, 0.0, 2.0):
        arc = [Vector((CX + x, CY + ring_r * math.cos(t), CZ + ring_r * math.sin(t)))
               for t in (math.radians(200 + 140 * i / 12) for i in range(13))]
        ft.sweep(p, arc, (1.0, 1.0), s.shell, profile=[(-0.18, -0.12), (0.18, -0.12), (0.18, 0.16), (-0.18, 0.16)], soft=False,
                 normal_hint=(1, 0, 0))
        for t in (220, 320):
            q = Vector((CX + x, CY + ring_r * math.cos(math.radians(t)), CZ + ring_r * math.sin(math.radians(t))))
            ft.tube(p, (q.x, q.y, floor + 0.28), q, 0.12, s.alloy, 6, soft=False)
    rows = [CX - 2.6 + 0.65 * r for r in range(9)]
    cols = [2 * math.pi * c / 24 for c in range(24)]
    grid = [[Vector((x, CY + CR * math.cos(a), CZ + CR * math.sin(a))) for a in cols] for x in rows]

    def opening(r, c):
        deg = math.degrees(cols[c])
        return 2 <= r <= 5 and 100 <= deg <= 195

    ft.panel(p, grid, 0.08, s.shell, soft=True, skip=opening, closed_u=True)
    for x in (-1.95, -1.3, -0.65, 0.0, 0.65, 1.3, 1.95):
        ring = [Vector((CX + x, CY + 1.16 * math.cos(t), CZ + 1.16 * math.sin(t))) for t in (2 * math.pi * i / 16 for i in range(16))]
        ft.sweep(p, ring, 0.05, s.alloy, 4, soft=False, closed=True)
    for deg in (115, 150, 185):
        a = math.radians(deg)
        ft.tube(p, (CX - 2.3, CY + 1.12 * math.cos(a), CZ + 1.12 * math.sin(a)),
                (CX + 2.3, CY + 1.12 * math.cos(a), CZ + 1.12 * math.sin(a)), 0.04, s.alloy, 4, soft=False)
    core = [(0.0, -2.4), (0.55, -2.4), (0.55, -1.7), (0.6, -1.65), (0.6, -1.45), (0.55, -1.4), (0.55, -0.2), (0.6, -0.15),
            (0.6, 0.15), (0.55, 0.2), (0.55, 1.4), (0.6, 1.45), (0.6, 1.65), (0.55, 1.7), (0.55, 2.4), (0.0, 2.4)]
    core_slots = [s.alloy] * 15
    for i in (3, 7, 11):
        core_slots[i] = s.light
    ft.lathe(p, core, core_slots, 12, soft=False, matrix=Matrix.Translation((CX, CY, CZ)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    nose = [(CR, 0.0), (CR - 0.03, 0.35), (1.05, 0.75), (0.6, 1.0), (0.32, 1.06), (0.22, 1.08), (0.0, 1.12)]
    for side in (-1, 1):
        m = Matrix.Translation((CX + side * 2.6, CY, CZ)) @ Matrix.Rotation(side * math.pi / 2, 4, "Y")
        ft.lathe(p, nose, [s.shell, s.shell, s.shell, s.shell, s.light, s.shell], 24, soft=True, matrix=m)
    # 拆下的两块蒙皮斜靠在摇篮底座边。
    for dx, yaw in ((-1.2, 0.05), (-0.2, -0.04)):
        m = Matrix.Translation((CX + dx, CY + 2.05, floor + 0.62)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(-0.35, 4, "X")
        hd.oblock(p, m, (0, 0, 0), (0.85, 0.06, 1.3), s.shell)


def fab_arm(p, s, floor: float):
    """三段式加工臂：六角底座 + 转台 + 上臂 + 前臂 + 工具头（锚光尖端对准模块缺口）+ 外挂线束。"""
    bx, by = 4.0, -2.3
    ak.hex_prism(p, (bx, by), 0.8, floor - 0.05, floor + 0.45, s.alloy, chamfer=0.12)
    ft.lathe(p, [(0.0, floor + 0.45), (0.58, floor + 0.45), (0.58, floor + 0.9), (0.42, floor + 1.05), (0.0, floor + 1.05)],
             [s.shell, s.shell, s.shell, s.shell], 16, center=(bx, by, 0.0), soft=False)
    shoulder = Vector((bx, by, floor + 1.25))
    elbow = Vector((bx - 0.5, by + 0.4, 4.9))
    wrist = Vector((1.5, by + 0.95, 5.0))
    target = Vector((CX + 0.3, CY - 0.95, CZ + 0.95))
    ak.blade(p, [shoulder, shoulder.lerp(elbow, 0.5) + Vector((0.25, 0, 0)), elbow], (0.3, 0.22), (0.22, 0.17), s.shell,
             (0, -1, 0), light=s.light, pitch=0.6)
    ak.blade(p, [elbow, elbow.lerp(wrist, 0.5) + UP * 0.25, wrist], (0.22, 0.17), (0.16, 0.13), s.shell, (0, 0, 1), pitch=0.6)
    for q in (shoulder, elbow, wrist):
        ft.lathe(p, [(0.0, -0.3), (0.3, -0.3), (0.34, -0.2), (0.34, 0.2), (0.3, 0.3), (0.0, 0.3)], s.alloy, 12, soft=False,
                 matrix=ak.axis_frame(q, (0.6, 0.8, 0.0)))
    m = ak.axis_frame(wrist, target - wrist)
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.24, 0.2), (0.14, 0.55), (0.06, 0.72), (0.04, 0.78), (0.0, 0.84)],
             [s.alloy, s.alloy, s.alloy, s.alloy, s.light, s.light], 10, soft=False, matrix=m)
    ft.sweep(p, ft.curve([shoulder + Vector((0.3, 0.0, -0.2)), shoulder.lerp(elbow, 0.5) + Vector((0.55, 0.1, 0)),
                          elbow + Vector((0.2, 0.2, 0.3)), wrist + Vector((0.2, 0.2, 0.3))], 4), 0.05, s.alloy, 5, soft=False)


def benches(p, s, floor: float, shell_x) -> list[tuple[float, float, float]]:
    """单柱悬挑工作台：合金立柱 + 浅色台面（前缘锚光）+ 靠墙锚光屏 + 少量工具块。
    背面离壳体内壁（外表面内收 0.2）留 0.5 米，避开向内凸出的拱肋；返回各台前的站位（工作挂点）。"""
    spots = []
    for wall, y in BENCHES:
        inner = min(shell_x(y, z) for z in (0.0, 1.1, 2.2)) - 0.2
        x = wall * (inner - 0.5 - 0.44)
        spots.append((x - wall * 1.5, y, floor))
        m = Matrix.Translation((x, y, floor)) @ Matrix.Rotation(0.0 if wall < 0 else math.pi, 4, "Z")
        hd.oblock(p, m, (-0.2, 0.0, 0.45), (0.45, 1.3, 0.9), s.alloy)
        hd.oblock(p, m, (0.15, 0.0, 0.95), (0.95, 2.4, 0.09), s.shell)
        hd.oblock(p, m, (0.62, 0.0, 0.92), (0.03, 2.2, 0.03), s.light, facet=True)
        hd.oblock(p, m, (-0.4, 0.0, 1.35), (0.08, 0.12, 0.8), s.alloy)
        hd.oblock(p, m, (-0.36, 0.0, 1.75), (0.06, 1.7, 0.75), s.shell)
        hd.oblock(p, m, (-0.32, 0.0, 1.75), (0.02, 1.5, 0.6), s.light, facet=True)
        for dy, size in ((-0.7, (0.3, 0.4, 0.18)), (0.3, (0.22, 0.22, 0.3)), (0.75, (0.4, 0.18, 0.1))):
            hd.oblock(p, m, (0.15, dy, 1.0 + size[2] / 2), size, s.alloy, facet=True)
    return spots


# ---------------------------------------------------------------------------
# 侧翼散热舱、风道、地缆
# ---------------------------------------------------------------------------

def _loft(p, rings, slot: str, bevel: bool = True) -> None:
    """等点数闭合轮廓逐片放样成实体，首尾封口；bevel=True 时参与倒角。"""
    vs = [[p.bm.verts.new(Vector(q)) for q in ring] for ring in rings]
    n = len(rings[0])
    faces = []
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append(ft._face(p, (a[i], a[j], b[j], b[i]), slot, False))
    faces += [ft._face(p, list(reversed(vs[0])), slot, False), ft._face(p, vs[-1], slot, False)]
    if bevel:
        for f in faces:
            if f is not None:
                f[p.soft] = 0


def annex(p, s, shell_x, rib_y, tau: float):
    """散热舱贴在 +X 侧壳体上：切片与肋面同倾，内侧逐片取 shell_x（嵌入板条 0.1 米），外墙随壳体收分保持等深；
    肋位处合金箍像肋延续包过舱体，两段之间各一根鹅颈风道从舱顶回插壳体。"""
    ya, yb = (rib_y[1] + rib_y[2]) / 2, (rib_y[4] + rib_y[5]) / 2
    ribs = [r for r in rib_y if ya + 0.05 < r < yb - 0.05]
    top = ANNEX_ROOF
    m = Matrix(((1, 0, 0, 0), (0, 1, tau, 0), (0, 0, 1, 0), (0, 0, 0, 1)))

    def lp(x, z, yp):
        return Vector((x, yp + z * tau, z))

    def xin(yp, z):
        return shell_x(yp + z * tau, z) - 0.1

    def xo(yp):
        return shell_x(yp, 0.0) + ANNEX_DEPTH

    def section(yp, grow=0.0):
        o, t = xo(yp) + grow, top + grow
        pts = [(xin(yp, 0.3), 0.3), (o, 0.3), (o, t - 0.9), (o - 0.9, t)] + [(xin(yp, z), z) for z in (t, 3.4, 2.2, 1.1)]
        return [lp(x, z, yp) for x, z in pts]

    def plinth(yp):
        o = xo(yp) + 0.25
        return [lp(x, z, yp) for x, z in ((xin(yp, -0.5), -0.5), (o, -0.5), (o, 0.3), (xin(yp, 0.3), 0.3))]

    _loft(p, [plinth(y) for y in [ya - 0.25] + ribs + [yb + 0.25]], s.alloy)
    _loft(p, [section(y) for y in [ya] + ribs + [yb]], s.shell)
    for lo, hi in [(ya - 0.03, ya + 0.12), (yb - 0.12, yb + 0.03)] + [(r - 0.2, r + 0.2) for r in ribs]:
        _loft(p, [section(lo, 0.07), section(hi, 0.07)], s.alloy)
    # 端面检修舱门与竖向锚光缝。
    xc = (xin(ya, 1.6) + xo(ya)) / 2 + 0.2
    blk(p, (xc, ya - 0.08, 1.7), (1.3, 0.1, 2.7), s.alloy, m=m)
    blk(p, (xc + 0.95, ya - 0.06, 1.7), (0.08, 0.08, 2.3), s.light, m=m)
    # 外墙竖向散热片与顶面散热片组（避开合金箍）；顶面内侧留出风道带。
    bands = [ya, yb] + ribs
    for i in range(int((yb - ya) / 0.3)):
        y = ya + 0.3 * (i + 1)
        if min(abs(y - b) for b in bands) < 0.32:
            continue
        blk(p, (xo(y) + 0.25, y, 2.05), (0.5, 0.05, 2.6), s.alloy, m=m)
        r0, r1 = xin(y, top) + 1.75, xo(y) - 1.0
        blk(p, ((r0 + r1) / 2, y, top + 0.25), (r1 - r0, 0.05, 0.5), s.alloy, m=m)
    ft.sweep(p, [lp(xo(ya + 0.15) - 0.45, top - 0.45, ya + 0.15), lp(xo(yb - 0.15) - 0.45, top - 0.45, yb - 0.15)], (1.0, 1.0),
             s.light, profile=[(-0.02, -0.1), (0.03, -0.1), (0.03, 0.1), (-0.02, 0.1)], soft=False, normal_hint=(0.707, 0, 0.707))
    ft.sweep(p, [lp(xo(ya + 0.2), 0.55, ya + 0.2), lp(xo(yb - 0.2), 0.55, yb - 0.2)], (1.0, 1.0), s.light,
             profile=[(-0.02, -0.04), (0.03, -0.04), (0.03, 0.04), (-0.02, 0.04)], soft=False, normal_hint=(1, 0, 0))
    # 两根鹅颈风道：自舱顶内侧竖起，弯向壳体并沿法线插入（两端合金套环，中段锚光环）。
    for yd in ((rib_y[2] + rib_y[3]) / 2, (rib_y[3] + rib_y[4]) / 2):
        xb, ze, h = xin(yd, top) + 1.0, top + 1.9, 0.05
        dxdz = (xin(yd, ze + h) - xin(yd, ze - h)) / (2 * h)
        nrm = Vector((1.0, 0.0, -dxdz)).normalized()
        e = Vector((xin(yd, ze) + 0.1, 0.0, ze))
        ctrl = [Vector((xb, 0.0, top - 0.1)), Vector((xb, 0.0, top + 0.7)), e + nrm * 0.9, e - nrm * 0.15]
        path = [lp(q.x, q.z, yd) for q in ft.curve(ctrl, 5)]
        ft.sweep(p, path, 0.4, s.alloy, 12, soft=False)
        collar = [(0.38, -0.1), (0.55, -0.08), (0.55, 0.12), (0.38, 0.14)]
        ft.lathe(p, collar, s.shell, 12, soft=False, loop=True, matrix=Matrix.Translation(lp(xb, top, yd)))
        ft.lathe(p, collar, s.shell, 12, soft=False, loop=True,
                 matrix=ak.axis_frame(lp(e.x + nrm.x * 0.06, e.z + nrm.z * 0.06, yd), m.to_3x3() @ nrm))
        i = len(path) // 2
        ft.lathe(p, [(0.38, -0.12), (0.47, -0.1), (0.47, 0.1), (0.38, 0.12)], [s.shell, s.light, s.shell, s.shell], 12,
                 soft=False, loop=True, matrix=ak.axis_frame(path[i], path[i + 1] - path[i - 1]))
    # 三根地缆：自散热舱背面弯下钻地，0.6 米等距卡箍，入地处六角套环与锚光环（避开末道肋脚）。
    ys = yb + 1.3 * tau - 0.1
    for x in (xo(yb) - 0.45, xo(yb) - 1.17, xo(yb) - 1.89):
        path = ft.curve([(x, ys, 1.3), (x, ys + 0.8, 1.2), (x, ys + 1.4, 0.5), (x, ys + 1.6, -0.45)], 6)
        total = ak.path_length(path)
        marks = ak.stations(total, 0.25, 0.6, 0.08, 0.3)
        pts = ak.resample(path, [d for d, _ in marks])
        ft.sweep(p, pts, [0.27 if seam else 0.22 for _, seam in marks], s.alloy, 10, soft=False)
        ak.hex_prism(p, (x, ys + 1.58), 0.4, -0.3, 0.2, s.alloy, start=math.pi / 6, chamfer=0.08)
        ft.lathe(p, [(0.27, 0.2), (0.33, 0.2), (0.33, 0.26), (0.27, 0.26)], s.light, 12, soft=False, loop=True, center=(x, ys + 1.58, 0.0))


def addons(p, s, rng):
    """舱前左侧人类加装物：歪放的货箱三只、靠在一起的格栅板、一张用货箱和板条拼的矮凳。"""
    for (x, y, z), size in (((-7.9, -10.6, 0.05), (1.0, 0.7, 0.6)), ((-7.85, -10.62, 0.65), (0.8, 0.6, 0.5)),
                            ((-6.9, -11.2, 0.05), (0.7, 0.7, 0.55))):
        yaw = rng.uniform(-0.3, 0.3)
        blk(p, (x, y, z + size[2] / 2), size, s.alloy, yaw=yaw)
        blk(p, (x, y, z + size[2] - 0.05), (size[0] + 0.03, 0.07, 0.06), s.grate, yaw=yaw)
    for i in range(3):
        m = Matrix.Translation((-8.2 + 0.1 * i, -9.2 + 0.05 * i, 0.75)) @ Matrix.Rotation(0.15 * i - 0.1, 4, "Z") @ \
            Matrix.Rotation(-0.28, 4, "X")
        hd.oblock(p, m, (0, 0, 0), (1.2, 0.05, 1.5), s.grate, facet=True)
    blk(p, (-6.6, -9.4, 0.25), (0.5, 0.5, 0.4), s.alloy, yaw=0.2)
    blk(p, (-6.6, -9.4, 0.48), (1.4, 0.32, 0.05), s.grate, yaw=0.2)
