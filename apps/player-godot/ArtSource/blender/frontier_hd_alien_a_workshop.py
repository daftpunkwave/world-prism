"""泊星者主工坊（alien-workshop）高精度模型：前倾的分段套叠拱肋壳体，正面整面敞开，内部冷青光是雪夜里的记忆点。

核心职责：壳体=五段超椭圆拱（宽 27 米、高 12.8 米起，逐段收小 0.5 米，像被切开的贝壳），所有拱面向后倾 12°；
          每段由 1.25 米等距的浅色复合板条拼成（板缝即接缝），脊带与裙带为深色合金，两侧上腰各一道锚光缝；
          六道收分合金拱肋盖住段间台阶并外撇成爪形肋脚，内侧各一条锚光拱线；正面门肋最粗，内缘与前脸各一圈锚光；
          后端为板条放射收拢的四分之一椭球壳盖（汇于六角锚座），内侧为一面竖向等距“刻度”锚光缝的后墙；
          分段地坪与舱前合金前坪、嵌入式引导灯线。
          吊车轨道、摇篮与半修模块、加工臂、工作台、侧翼散热舱、电缆与人类加装物见 frontier_hd_alien_a_workshop_parts。
交互契约：workshop() 返回 kit_hd.finish_hd 的 (对象 bld.alien-workshop, 附件)；槽 shell / alloy / grate / light（anchor-light）；
          挂点 socket.door（舱口中央地面）、socket.work.0..3（左侧两台工作台、摇篮前、右侧工作台）、socket.glow.0..1（舱内）。
          Blender 内 −Y 为正面（敞开舱口）。
约束与禁忌：占地 ≤ 36×24、埋深 ≤ 0.8；锚光只在灯线、缝与屏；不做波纹板、铆钉、木构；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_alien_a_kit as ak
import frontier_hd_alien_a_workshop_parts as parts
import frontier_kit as ft
import kit_hd as hd

KEY = "alien-workshop"
MX, NZ = 1.6, 2.4             # 超椭圆指数：顶部微尖（MX<2）、侧壁更陡（NZ>2），像贝壳剖面而非半圆拱
TAU = math.tan(math.radians(12.0))
Y0, SEG, K = -7.5, 2.8, 5
SIZES = [(13.6 - 0.72 * k, 12.8 - 0.72 * k) for k in range(K + 1)]
RIB_Y = [Y0 + SEG * k for k in range(K + 1)]
FLOOR = 0.15
STRIPS = 34                   # 每段板条数固定：板缝在各段间对齐，向后收窄如贝壳放射纹


def arch_xz(a: float, b: float, u: float) -> tuple[float, float]:
    c, s = math.cos(u), math.sin(u)
    return a * math.copysign(abs(c) ** (2 / MX), c), b * abs(s) ** (2 / NZ)


def arch_z(a: float, b: float, x: float) -> float:
    """拱在横坐标 x 处的高度。"""
    t = min(1.0, abs(x) / a)
    return b * max(0.0, 1 - t ** MX) ** (1 / NZ)


def arch_x(a: float, b: float, z: float) -> float:
    """拱在高度 z 处的半宽。"""
    t = min(1.0, max(0.0, z / b))
    return a * max(0.0, 1 - t ** NZ) ** (1 / MX)


def shell_x(y: float, z: float) -> float:
    """壳体外表面在 (y, z) 处的半宽（段内尺寸线性收分）。"""
    yp = y - z * TAU
    f = min(max((yp - Y0) / SEG, 0.0), K - 1e-6)
    k = int(f)
    t = f - k
    a = SIZES[k][0] + (SIZES[k + 1][0] - SIZES[k][0]) * t
    b = SIZES[k][1] + (SIZES[k + 1][1] - SIZES[k][1]) * t
    return arch_x(a, b, z)


def shear(y0: float) -> Matrix:
    """拱面坐标系：y = y0 + z·tan12°（整体后倾），用于后墙与墙上缝灯。"""
    return Matrix(((1, 0, 0, 0), (0, 1, TAU, y0), (0, 0, 1, 0), (0, 0, 0, 1)))


def lean(x: float, z: float, y0: float) -> Vector:
    return Vector((x, y0 + z * TAU, z))


def arch_samples(a: float, b: float, step: float):
    """拱线按弧长等距采样：返回 [(x, z)] 与总长。"""
    dense = [Vector((*arch_xz(a, b, math.pi * i / 400), 0.0)) for i in range(401)]
    total = ak.path_length(dense)
    count = max(2, round(total / step))
    pts = ak.resample(dense, [total * i / count for i in range(count + 1)])
    return [(q.x, q.y) for q in pts], total


def _arch_at(a: float, b: float, s_values):
    dense = [Vector((*arch_xz(a, b, math.pi * i / 400), 0.0)) for i in range(401)]
    return [(q.x, q.y) for q in ak.resample(dense, s_values)]


# ---------------------------------------------------------------------------
# 壳体板条、拱肋、后墙与壳盖
# ---------------------------------------------------------------------------

def skin(p, s):
    """五段收分板条壳：每段 34 条，板缝 6 厘米并在段间对齐；下两条与脊上两条为合金，两侧上腰各一道连续锚光缝。"""
    light_at = {round(STRIPS * 0.3), STRIPS - round(STRIPS * 0.3)}
    for k in range(K):
        (af, bf), (ab, bb) = SIZES[k], SIZES[k + 1]
        tf, tb = arch_samples(af, bf, 1.0)[1], arch_samples(ab, bb, 1.0)[1]
        y_front, y_back = RIB_Y[k], RIB_Y[k + 1]

        def edge(frac: float, gap: float):
            (xf, zf), = _arch_at(af, bf, [frac * tf + gap])
            (xb, zb), = _arch_at(ab, bb, [frac * tb + gap])
            return lean(xf, zf, y_front), lean(xb, zb, y_back)

        for j in range(STRIPS):
            g0 = 0.16 if j in light_at else 0.03
            g1 = 0.16 if j + 1 in light_at else 0.03
            f0, b0 = edge(j / STRIPS, g0)
            f1, b1 = edge((j + 1) / STRIPS, -g1)
            alloy = j < 2 or j >= STRIPS - 2 or abs((j + 0.5) - STRIPS / 2) < 1.01
            ft.panel(p, [[b0, b1], [f0, f1]], 0.2, s.alloy if alloy else s.shell, soft=False)
        for j in light_at:
            f0, b0 = edge(j / STRIPS, -0.13)
            f1, b1 = edge(j / STRIPS, 0.13)
            mid = (f0 + f1) / 2
            off = Vector((mid.x, 0.0, mid.z)).normalized() * 0.07
            grid = [[b0 - off, b1 - off], [f0 - off, f1 - off]]
            ft.panel(p, grid, 0.06, s.light, soft=False)


def rib(p, s, k: int):
    """收分拱肋：肋脚外撇成爪，自脚到顶截面收至 0.8；每 1.2 米一道环缝；内侧一条锚光拱线（门肋另加前脸灯线）。"""
    a, b = SIZES[k]
    portal = k == 0
    _, total = arch_samples(a, b, 0.6)
    marks = [(m, seam) for m, seam in ak.stations(total, 0.6, 1.2, 0.08, 0.6) if 1.2 <= m <= total - 1.2]
    arc = _arch_at(a, b, [m for m, _ in marks])
    y0 = RIB_Y[k]
    path = [lean(a + 0.9, 0.0, y0), lean(a + 0.6, 0.55, y0)] + [lean(x, z, y0) for x, z in arc] + \
        [lean(-a - 0.6, 0.55, y0), lean(-a - 0.9, 0.0, y0)]
    flags = [False, False] + [seam for _, seam in marks] + [False, False]
    n = len(path)
    radii = []
    for i in range(n):
        t = i / (n - 1)
        swell = 1.0 - math.sin(math.pi * t)
        rx = 0.8 + 0.55 * swell + 0.8 * math.sin(math.pi * t) ** 12
        seam = flags[i]
        radii.append((rx * (0.92 if seam else 1.0), (0.85 + 0.25 * swell) * (0.9 if seam else 1.0)))
    xin, xout, half = (-0.9, 0.7, 0.55) if portal else (-0.35, 0.6, 0.25)
    prof = [(xin, -half), (xout - 0.12, -half), (xout, -half + 0.12), (xout, half - 0.12), (xout - 0.12, half), (xin, half)]
    ft.sweep(p, path, radii, s.alloy, profile=prof, soft=False, normal_hint=(1, 0, 0))
    _, _, ns, bs = ft.frames(path, (1, 0, 0))
    inner = [path[i] + ns[i] * (xin * radii[i][0] - 0.012) for i in range(2, n - 2)]
    ft.sweep(p, inner, (1.0, 1.0), s.light, profile=[(-0.02, -0.08), (0.02, -0.08), (0.02, 0.08), (-0.02, 0.08)], soft=False,
             normal_hint=(1, 0, 0))
    if portal:
        face = [path[i] + ns[i] * (-0.62 * radii[i][0]) - bs[i] * (half * radii[i][1] + 0.012) for i in range(2, n - 2)]
        ft.sweep(p, face, (1.0, 1.0), s.light, profile=[(-0.09, -0.02), (0.09, -0.02), (0.09, 0.02), (-0.09, 0.02)], soft=False,
                 normal_hint=(1, 0, 0))
    for side in (-1, 1):
        ak.hex_prism(p, (side * (a + 0.75), y0), 0.85, -0.55, 0.45, s.alloy, chamfer=0.18)


def back_wall(p, s):
    """壳内后墙：最后一道肋面上的拱形墙，正面为等距竖向锚光缝，高度随拱线变化（像一把巨大的刻度尺）。"""
    a, b = SIZES[K]
    m = shear(RIB_Y[K] - 0.35)
    poly = [arch_xz(a - 0.3, b - 0.3, math.pi * i / 40) for i in range(41)]
    hd.prism(p, m, poly, -0.15, 0.15, s.shell)
    for i in range(-6, 7):
        x = 1.2 * i
        top = arch_z(a - 0.3, b - 0.3, x) * (0.88 if i % 5 else 0.94) - 0.35
        lo = 0.9 if i % 5 else 0.5
        hd.oblock(p, m, (x, -0.17, (lo + top) / 2), (0.12 if i % 5 else 0.2, 0.04, top - lo), s.light, facet=True)
    hd.oblock(p, m, (0.0, -0.17, 0.55), (16.6, 0.05, 0.08), s.light, facet=True)


def cap(p, s):
    """后端四分之一椭球壳盖（自最后一道肋向后收拢到地面）：末段的 34 条板条、合金脊带/裙带与两道锚光缝
    继续向后收成放射纹，汇聚到地面上的六角锚座。"""
    a, b = SIZES[K]
    y0 = RIB_Y[K]
    depth, rows = 2.2, 6
    total = arch_samples(a, b, 1.0)[1]
    light_at = {round(STRIPS * 0.3), STRIPS - round(STRIPS * 0.3)}

    def sweep_back(xz, inset: float = 0.0):
        out = []
        for r in range(rows + 1):
            phi = (math.pi / 2) * r / rows * 0.96
            c, sn = math.cos(phi), math.sin(phi)
            row = []
            for x, z in xz:
                k = 1.0 - inset / math.hypot(x, z)
                row.append(Vector((x * k * c, y0 + z * k * c * TAU + depth * sn, z * k * c - 0.02)))
            out.append(row[::-1])
        return out

    for j in range(STRIPS):
        g0 = 0.16 if j in light_at else 0.03
        g1 = 0.16 if j + 1 in light_at else 0.03
        alloy = j < 2 or j >= STRIPS - 2 or abs((j + 0.5) - STRIPS / 2) < 1.01
        edge = _arch_at(a, b, [j / STRIPS * total + g0, (j + 1) / STRIPS * total - g1])
        ft.panel(p, sweep_back(edge), 0.2, s.alloy if alloy else s.shell, soft=True)
    for j in light_at:
        edge = _arch_at(a, b, [j / STRIPS * total - 0.13, j / STRIPS * total + 0.13])
        ft.panel(p, sweep_back(edge, 0.07), 0.06, s.light, soft=False)
    ak.hex_prism(p, (0.0, y0 + depth * 0.99), 1.15, -0.5, 0.95, s.alloy, chamfer=0.25)


def floors(p, s):
    """分段地坪（随段宽收窄）+ 舱前合金前坪（伸到吊轨支腿）+ 嵌入式引导灯线与摇篮四周灯框。"""
    outline = [(SIZES[k][0] - 0.15, RIB_Y[k]) for k in range(K + 1)] + \
        [(-SIZES[k][0] + 0.15, RIB_Y[k]) for k in reversed(range(K + 1))]
    p.builder.prism(outline, -0.4, FLOOR, s.alloy, cap_top=True, cap_bottom=True)
    hd.oblock(p, Matrix(), (0.0, -10.0, -0.15), (17.0, 5.0, 0.4), s.alloy)
    for x0 in (-6.0, -3.0, 0.0, 3.0, 6.0):
        hd.oblock(p, Matrix(), (x0, -10.0, 0.06), (2.86, 4.8, 0.04), s.grate, facet=True)
    for x in (-4.2, 4.2):
        hd.oblock(p, Matrix(), (x, -4.0, FLOOR), (0.14, 6.8, 0.03), s.light, facet=True)
        hd.oblock(p, Matrix(), (x, -10.0, 0.08), (0.14, 4.6, 0.03), s.light, facet=True)
    for y in (-2.6, 3.4):
        hd.oblock(p, Matrix(), (0.0, y, FLOOR), (8.4, 0.14, 0.03), s.light, facet=True)
    for i in range(-3, 4):
        hd.oblock(p, Matrix(), (1.2 * i, -11.9, 0.06), (0.5, 0.12, 0.03), s.light, facet=True)
    for x in (-7.5, 7.5):
        for y in (-1.0, 4.0):
            hd.oblock(p, Matrix(), (x, y, FLOOR - 0.01), (2.6, 2.6, 0.04), s.grate, facet=True)


def crest(p, s):
    """门肋顶上的短桅与航标灯、门肋两肩的小探测舱（左右对称）。"""
    a, b = SIZES[0]
    top = lean(0.0, b + 0.75, RIB_Y[0])
    ft.tube(p, top - Vector((0, 0, 0.4)), top + Vector((0, 0.3, 3.2)), 0.09, s.alloy, 6, soft=False, radius_end=0.03)
    ft.lathe(p, [(0.0, -0.02), (0.1, 0.05), (0.0, 0.2)], s.light, 6, center=tuple(top + Vector((0, 0.3, 3.2))), soft=False)
    for side in (-1, 1):
        x = side * a * 0.62
        z = arch_z(a, b, x) + 0.65
        c = lean(x, z, RIB_Y[0])
        ft.lathe(p, [(0.0, -0.3), (0.45, -0.3), (0.45, 0.05), (0.3, 0.3), (0.0, 0.36)], [s.alloy, s.alloy, s.light, s.alloy], 10,
                 center=tuple(c), soft=False)


def workshop():
    s = ak.slots(KEY)
    p = ak.piece(f"bld.{KEY}", s)
    rng = random.Random(9031)
    skin(p, s)
    for k in range(K + 1):
        rib(p, s, k)
    back_wall(p, s)
    cap(p, s)
    floors(p, s)
    crest(p, s)
    parts.crane(p, s, SIZES, RIB_Y, arch_z, TAU)
    parts.cradle(p, s, FLOOR)
    parts.fab_arm(p, s, FLOOR)
    spots = parts.benches(p, s, FLOOR, shell_x)
    parts.annex(p, s, shell_x, RIB_Y, TAU)
    parts.addons(p, s, rng)
    p.socket("socket.door", (0.0, -7.0, FLOOR))
    p.socket("socket.work.0", spots[0])
    p.socket("socket.work.1", spots[1])
    p.socket("socket.work.2", (0.0, -2.1, FLOOR))
    p.socket("socket.work.3", spots[2])
    p.socket("socket.glow.0", (0.0, -4.5, 7.5))
    p.socket("socket.glow.1", (0.0, 3.6, 5.2))
    ak.facet_small(p, 0.08)
    return hd.finish_hd(p, bevel=0.02, ground_z=0.0, rust_height=0.6)
