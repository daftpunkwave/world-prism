"""巡裔灰角渡口（fauna-ferry-landing）：灰角氏族守的冰河渡口——自河岸伸上冰面的干砌卵石堤道与绳渡站。

核心职责：堤道——连续碎石芯体 + 两侧逐层干砌的大圆野石、中线铺大卵石、两沿立砌石板、冰面上滚落的护脚巨石、
          西侧（靠舟侧）绑在桩上的浮木护舷；堤尾缓坡入冰（拖舟滑道）并以圆丘收头。
          绳渡——堤尾跨滑道立一座 6 米骨木三脚架（鹿角冠、灰角头骨），绞皮拖缆自顶部骨环垂向河心、在占地边缘落冰压石，
          后拉缆系在堤上的锚石；滑道上正放一只蒙皮舟，岸上一只翻扣在两副支架上待补。
          岸上——东侧装驮台（低干砌台）+ 拴畜杆、高处瞭望石堆（经幡杆、召渡号角、守望坐石），西侧守渡人火塘与弧形挡风墙，
          堤根一串踏石通往来人处；冰上一列系着救生绳的经幡路标桩自岸边小石堆斜向河心（封冻期的冰上渡线）。
交互契约：ferry_landing() 返回 kit_hd.finish_hd 的 (bld.fauna-ferry-landing, 附件)；槽 stone / hide / bone / hearth。
          场地约定：原点在岸边，−Y 朝河；y < −1 为冰面（z≈−0.05），y > 0 河岸以 BANK=0.2 的坡度升高，岸上构件按 ground(y) 落地。
          堤面步行高度见 top_at(y)（铺石顶 ≈ top_at + 0.08）；挂点 door / work.0..2 / seat.0..1 / fire.0 / beast.0..1。
约束与禁忌：几何 z ≥ −0.8；不用锯材、钉子、金属与玻璃；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_fauna_a_props as fa
import frontier_hd_fauna_a_rock as fr
import frontier_hd_fauna_b_kit as fk
import frontier_hd_fauna_b_works_props as wk
import frontier_hd_fauna_c_ferry_props as cp
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

KEY = "fauna-ferry-landing"
BANK = 0.2
TOP, TIP = 0.72, 0.14
SLIP0, SLIP1 = -6.9, -11.2
BASE = -0.72
AXIS = [(0.05, 4.1), (-0.1, 2.0), (-0.3, -0.6), (-0.25, -3.4), (-0.42, -6.2), (-0.72, -8.8), (-0.95, -11.0)]


def ground(y: float) -> float:
    """场地地面：冰面 z≈−0.05（y < −1），岸线向 +Y 以 BANK 坡度升高。"""
    return BANK * y if y > 0 else max(-0.05, 0.05 * y)


def _smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def top_at(y: float) -> float:
    """堤道芯体顶高：岸上随坡抬升，冰上平 0.72，滑道（y −6.9 → −11.2）缓降到 0.14。"""
    if y > SLIP0:
        return max(TOP, ground(y) + 0.06)
    return TOP - (TOP - TIP) * _smooth((SLIP0 - y) / (SLIP0 - SLIP1))


def width_at(y: float) -> float:
    w = 3.0 + 1.1 * _smooth((y + 0.5) / 4.6)
    return w + 0.35 * _smooth((-9.2 - y) / 1.8)


class Axis:
    """堤道中线：平滑折线 + 按 y 反查弧长。"""

    def __init__(self):
        self.path = fk.Path([(q.x, q.y, 0.0) for q in ft.curve(AXIS, 3)])
        n = int(self.path.length / 0.05)
        self.table = [(self.path.point(self.path.length * i / n).y, self.path.length * i / n) for i in range(n + 1)]

    def s_at(self, y: float) -> float:
        return min(self.table, key=lambda e: abs(e[0] - y))[1]

    def frame_y(self, y: float):
        return self.path.frame(self.s_at(y))

    def H(self, s: float) -> float:
        return top_at(self.path.point(s).y)

    def T(self, s: float) -> float:
        return width_at(self.path.point(s).y)

    def surface(self, s: float, w: float) -> float:
        """芯体顶面在横向偏移 w 处的高度（中部平、两侧微拱降）。"""
        H, T = self.H(s), self.T(s)
        ry = T - 0.12
        k = min(1.0, max(0.0, (abs(w) - 0.198 * ry) / (0.252 * ry)))
        return H - 0.02 - (H - BASE) * 0.1 * k


# ---------------------------------------------------------------------------
# 堤道
# ---------------------------------------------------------------------------

def _causeway(p, ax: Axis, stone, hide, bone, rng, skip_slab):
    path = ax.path
    fk.drystone(p, path, stone, rng, ax.H, ax.T, base=BASE, course_base=-0.3, top=0.9, course=(0.28, 0.4),
                length=(0.6, 1.1), depth=(0.42, 0.62), cap=None, soft_share=0.75, protrude=0.06, seg=0.65)
    # 中线铺石：大小悬殊的河卵石嵌在碎石里（不成行、留碎石缝），顶面 ≈ 芯体 + 0.08；滑道段顺坡倾。
    s = 0.35
    while s < path.length - 0.35:
        q, t, out = path.frame(s)
        T = ax.T(s)
        half = 0.28 * T
        slope = (ax.H(min(s + 0.1, path.length)) - ax.H(max(s - 0.1, 0.0))) / 0.2
        w = -half + rng.uniform(0.0, 0.25)
        step = 0.0
        while w < half - 0.2:
            wd = min(rng.choice((0.5, 0.6, 0.7, 0.85, 1.05)) * rng.uniform(0.9, 1.1), half - w + 0.15)
            wc = w + wd / 2
            w += wd + rng.uniform(0.03, 0.1)
            if wd < 0.32 or rng.random() < 0.07:
                continue
            ln, hh = wd * rng.uniform(0.7, 1.05), rng.uniform(0.2, 0.3)
            step = max(step, ln)
            c = q + out * wc + t * (ln / 2 + rng.uniform(-0.08, 0.08))
            c.z = ax.surface(s, wc) + 0.08 + rng.uniform(-0.03, 0.02) - hh * 0.36
            fk.cobble(p, c, (ln, wd - 0.04, hh), stone, rng, math.atan2(t.y, t.x) + rng.uniform(-0.5, 0.5),
                      -math.atan(slope) + rng.uniform(-0.05, 0.05), rng.uniform(-0.06, 0.06), count=10, box=0.55, noise=0.12)
        s += max(step, 0.45) + rng.uniform(0.0, 0.06)
    # 两沿立砌石板（略外仰），留出缺口与三脚架脚位。
    for side in (1, -1):
        s = rng.uniform(0.6, 1.2)
        while s < path.length - 0.6:
            q, t, out = path.frame(s)
            if rng.random() < 0.78 and not skip_slab(q, side):
                T, H = ax.T(s), ax.H(s)
                h = rng.uniform(0.8, 1.05) * (0.8 if H < 0.5 else 1.0)
                c = q + out * side * (0.45 * T - 0.16) + Vector((0, 0, H + h / 2 - 0.38))
                fk.pillow(p, c, (rng.uniform(0.6, 0.9), rng.uniform(0.22, 0.28), h), stone, rng,
                          math.atan2(t.y, t.x) + rng.uniform(-0.15, 0.15), rng.uniform(-0.08, 0.08), side * rng.uniform(0.05, 0.16),
                          soft=rng.random() < 0.35)
            s += rng.uniform(1.5, 2.3)
    # 护脚巨石：冰面与岸脚上滚落的大圆石，岸上稀疏。
    for side in (1, -1):
        s = rng.uniform(0.2, 0.6)
        while s < path.length - 0.2:
            q, t, out = path.frame(s)
            big = rng.random() < 0.22
            size = rng.uniform(1.0, 1.35) if big else rng.uniform(0.5, 0.9)
            bumper_zone = side == 1 and -7.6 < q.y < -1.2
            if not bumper_zone and (q.y < 0.5 or rng.random() < 0.4):
                c = q + out * side * (0.5 * ax.T(s) + 0.05 + rng.uniform(0.0, 0.3)) + t * rng.uniform(-0.2, 0.2)
                c.z = ground(c.y) - 0.04 + size * 0.1
                fk.cobble(p, c, (size * 1.2, size, size * 0.66), stone, rng, rng.uniform(0, 3.1), rng.uniform(-0.2, 0.2),
                          rng.uniform(-0.2, 0.2), count=12 if big else 10)
            s += rng.uniform(0.9, 1.3)
    _bumpers(p, ax, stone, hide, bone, rng)
    _head(p, ax, stone, rng)
    # 堤根：几块大石把芯体端头埋进岸坡。
    q, t, out = path.frame(0.0)
    for k, (w, dz, size) in enumerate(((-1.2, 0.0, 0.95), (-0.2, 0.15, 1.1), (0.9, 0.05, 0.9), (1.7, -0.1, 0.8))):
        c = q + out * w - t * rng.uniform(0.2, 0.45)
        c.z = ground(c.y) + dz + size * 0.12
        fk.cobble(p, c, (size * 1.25, size, size * 0.7), stone, rng, rng.uniform(0, 3), rng.uniform(-0.15, 0.15), 0.0)


def _bumpers(p, ax: Axis, stone, hide, bone, rng):
    """西侧护舷：两根浮木横靠堤身，外侧桩夹住并皮绳绑扎（开河季节皮舟靠这一侧）。"""
    for y0, y1 in ((-1.6, -4.4), (-4.7, -7.4)):
        s0, s1 = ax.s_at(y0), ax.s_at(y1)
        pts = []
        for s in (s0, s1):
            q, t, out = ax.path.frame(s)
            pts.append(q + out * (0.5 * ax.T(s) + 0.16) + Vector((0, 0, 0.4 + rng.uniform(-0.04, 0.04))))
        d = (pts[1] - pts[0]).normalized()
        fk.pole(p, pts[0] - d * 0.25, pts[1] + d * 0.25, bone, 0.14, 0.11, bow=0.05)
        for f in (0.12, 0.88):
            s = s0 + (s1 - s0) * f
            q, t, out = ax.path.frame(s)
            log = pts[0].lerp(pts[1], f)
            base = q + out * (0.5 * ax.T(s) + 0.4)
            fa.pole(p, Vector((base.x, base.y, -0.45)), Vector((base.x, base.y, 0.95)) + out * 0.08, 0.075, 0.06, bone, rng, 0.02,
                    segments=6, samples=2)
            ft.lashing(p, log.lerp(Vector((base.x, base.y, log.z)), 0.5), t, 0.2, hide, 2, 0.035, 0.012, 8)


def _head(p, ax: Axis, stone, rng):
    """堤尾圆丘：低平的碎石丘把芯体端头收圆，外缘一圈半埋大圆石。"""
    L = ax.path.length
    q, t, out = ax.path.frame(L)
    ft.lathe(p, [(0.0, BASE), (1.6, BASE), (1.6, -0.2), (1.38, 0.02), (0.95, 0.12), (0.0, 0.17)], stone, 12,
             center=(q.x, q.y, 0.0), soft=True, warp=lambda a, i, r, z: (r * (1 + 0.06 * math.sin(3 * a + 1.1)), z))
    yaw = math.atan2(t.y, t.x)
    for k in range(7):
        a = yaw - 1.35 + 2.7 * k / 6 + rng.uniform(-0.1, 0.1)
        size = rng.uniform(0.6, 0.95)
        c = Vector((q.x + math.cos(a) * 1.5, q.y + math.sin(a) * 1.5, -0.05 + size * 0.1))
        fk.cobble(p, c, (size * 1.2, size, size * 0.62), stone, rng, a, rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))


# ---------------------------------------------------------------------------
# 岸上
# ---------------------------------------------------------------------------

def _keel_rest(ax: Axis, ys, keel_off) -> float:
    """皮舟搁在堤面上时龙骨中点应有的高度：沿舟长取样，取 (铺石顶 − 该处龙骨抬高) 的最大值。"""
    best = -9.0
    for y, off in zip(ys, keel_off):
        s = ax.s_at(y)
        best = max(best, ax.surface(s, 0.0) + 0.08 - off)
    return best


def _boats(p, ax: Axis, stone, hide, bone, rng):
    """滑道上正放的皮舟（艏朝岸）与岸上翻扣在两副支架上的皮舟。返回 (补舟站位, 滑道舟中点)。"""
    yb, ys = -7.15, -12.2
    xb, xs = ax.frame_y(yb)[0].x, ax.frame_y(ys + 0.6)[0].x
    L = yb - ys
    pitch_line = [(yb - L * k / 6) for k in range(7)]
    rise = (ax.surface(ax.s_at(yb), 0) - ax.surface(ax.s_at(ys + 0.5), 0)) / L
    pitch = math.atan(rise)
    offs = [(y - (yb + ys) / 2) * math.tan(pitch) + 0.07 * (2 * k / 6 - 1) ** 2 for k, y in enumerate(pitch_line)]
    zc = _keel_rest(ax, [max(y, -11.0) for y in pitch_line], offs)
    yaw = math.atan2(yb - ys, xb - xs)
    mid = Vector(((xb + xs) / 2, (yb + ys) / 2, zc))
    cp.umiak(p, ft.place(mid, yaw, -pitch, 0.05), hide, bone, rng, L - 0.1, 1.4, 0.55, inside=True, paddles=True)
    # 岸上翻扣舟：沿 +Y 顺坡，舷缘搁在支架横杆上。
    yc, bx, length = 3.6, -5.0, 5.2
    slope = math.atan(BANK)
    gun = 0.85 + 0.07 + 0.042
    h = cp.Hull(length, 1.5, 0.6)
    for yt in (yc - 1.3, yc + 1.3):
        cp.trestle(p, (bx - 0.95, yt), (bx + 0.95, yt), ground, 0.85, hide, bone, rng)
    zc = ground(yc) + gun + h.sheer(0.25)
    cp.umiak(p, ft.place((bx, yc, zc), math.pi / 2, -slope, math.pi + 0.03), hide, bone, rng, length, 1.5, 0.6, inside=False)
    # 补舟活计：皮卷、篮、刮皮石。
    fk.bundle(p, (-3.75, 5.1, ground(5.1) + 0.14), (-3.45, 5.85, ground(5.85) + 0.14), 0.15, hide, hide, rng)
    wk.basket(p, Vector((-3.55, 2.75, ground(2.75) - 0.02)), 0.24, 0.36, bone, hide, rng)
    wk.scraping_stone(p, Vector((-3.4, 4.2, ground(4.2) - 0.06)), 1.75, stone, hide, bone, rng)
    return Vector((-3.85, 3.6, ground(3.6))), mid


def _loading(p, stone, hide, bone, rng):
    """东岸装驮区：顺坡的低干砌装驮台（台上驮包、皮囊、绳盘）+ 拴畜杆与垂下的皮缰。返回 (装驮站位, 驮畜位列表)。"""
    pts = [(3.95, 0.7, ground(0.7)), (3.9, 2.7, ground(2.7)), (4.0, 4.7, ground(4.7))]
    curb = fk.Path(pts)
    fk.drystone(p, curb, stone, rng, 0.5, 1.15, base=-0.38, course_base=-0.16, top=0.85, course=(0.2, 0.3),
                length=(0.45, 0.8), depth=(0.3, 0.42), cap="slab", soft_share=0.5)
    for y0, y1 in ((1.1, 2.0), (3.3, 4.15)):
        z0, z1 = ground(y0) + 0.78, ground(y1) + 0.78
        fk.bundle(p, (3.95, y0, z0), (3.92, y1, z1), 0.21, hide, hide, rng)
    fk.bundle(p, (3.75, 2.35, ground(2.35) + 0.97), (4.15, 2.75, ground(2.75) + 0.97), 0.13, hide, hide, rng)
    for y, sc in ((2.45, 1.0), (4.45, 0.85)):
        fk.bag(p, (4.2, y, ground(y) + 0.6 + 0.44 * sc + 0.03), hide, hide, rng, sc, 0.03)
    cp.coil(p, (3.6, 3.05, ground(3.05) + 0.6), hide, rng, 0.3, 0.13, 3.0, 0.022)
    beasts = [Vector((5.4, 1.6, ground(1.6))), Vector((5.4, 3.85, ground(3.85)))]
    cp.hitching_rail(p, [(6.6, 0.45), (6.65, 2.75), (6.6, 5.0)], ground, 1.05, stone, hide, bone, rng, leads=(1.6, 3.85))
    return Vector((2.95, 2.65, ground(2.65))), beasts


def _lookout(p, stone, hide, bone, rng):
    """瞭望石堆：岸坡高处的石堆插经幡杆（顶上鹿角、杆身灰角头骨、召渡号角），河侧一块守望坐石铺皮。返回坐位。"""
    cx, cy = 4.7, 7.7
    g = ground(cy)
    top = cp.stacked_cairn(p, (cx, cy, g - 0.1), 1.0, 2.1, stone, rng)
    a, b = top - UP * 0.9, top + Vector((-0.08, -0.06, 3.6))
    fa.pole(p, a, b, 0.095, 0.055, bone, rng, 0.02, segments=6)
    for k in (-1, 1):
        fk.antler(p, b - UP * 0.05, (k * 0.6, -0.2, 0.5), 0.75, bone, rng, 3, up=(k * 0.25, -0.1, 1.0), r0=0.045)
    ft.lashing(p, b - UP * 0.1, b - a, 0.07, hide, 2, 0.03, 0.01, 6)
    fa.strips(p, b - UP * 0.25, 5, hide, rng, (0.9, 1.5), (0.1, 0.15), 0.1)
    fa.strips(p, a.lerp(b, 0.62), 3, hide, rng, (0.6, 1.0), (0.08, 0.12), 0.08)
    fa.horn_skull(p, a.lerp(b, 0.42) + Vector((0.0, -0.17, 0.0)), (0, -1, 0), bone, rng, 1.1)
    peg = a.lerp(b, 0.3)
    cp.signal_horn(p, peg + Vector((0.1, -0.05, 0.0)), bone, hide)
    ft.lashing(p, peg, b - a, 0.075, hide, 2, 0.03, 0.01, 6)
    sx, sy = 4.05, 6.3
    gs = ground(sy)
    fk.pillow(p, (sx, sy, gs + 0.1), (1.0, 0.78, 0.62), stone, rng, 0.25, 0.0, math.atan(BANK) * 0.6, soft=True)
    fa.hide_rug(p, (sx, sy), (0.62, 0.5), 0.3, hide, rng, z=gs + 0.42)
    return Vector((sx, sy, gs + 0.45))


def _hearth(p, stone, hide, bone, glow, rng):
    """守渡人火塘：余烬盘 + 压火石、西侧弧形干砌挡风墙、墙顶斜搭到两根撑杆上的皮棚、坐木、柴垛。返回 (火心, 坐位)。"""
    fx, fy = -3.3, 8.4
    g = ground(fy)
    fk.embers(p, (fx, fy), 0.48, glow, stone, rng, 9, z=g)
    for k in range(3):
        a = 0.6 + 2.1 * k + rng.uniform(-0.2, 0.2)
        ft.root(p, [(fx + math.cos(a) * 0.62, fy + math.sin(a) * 0.62, g + 0.12), (fx + math.cos(a) * 0.3, fy + math.sin(a) * 0.3, g + 0.17),
                    (fx + math.cos(a) * 0.06, fy + math.sin(a) * 0.06, g + 0.2)], 0.06, 0.04, bone, 2, 6)
    arc = [(x, y, ground(y)) for x, y, _ in fk.arc((fx, fy), 1.7, math.radians(118), math.radians(236), 0.35)]
    fk.drystone(p, fk.Path(arc), stone, rng, 1.15, 0.8, base=-0.35, course_base=-0.15, top=0.68, course=(0.22, 0.32),
                length=(0.4, 0.75), depth=(0.28, 0.4), cap="slab", soft_share=0.6)
    # 背风棚：一张兽皮自墙顶（压石）斜搭到火塘侧两根撑杆上，杆顶拉绳压石。
    m0, m1 = Vector(arc[3]), Vector(arc[-4])
    inward = (Vector((fx, fy, 0)) - Vector((m0.x, m0.y, 0))).normalized()
    inward1 = (Vector((fx, fy, 0)) - Vector((m1.x, m1.y, 0))).normalized()
    tops = []
    for py in (fy + 1.05, fy - 1.05):
        px = fx - 0.55
        top = Vector((px, py, ground(py) + 1.75))
        fa.pole(p, Vector((px - 0.05, py, ground(py) - 0.3)), top + UP * 0.22, 0.055, 0.04, bone, rng, 0.02, segments=5, samples=2)
        fk.tie_down(p, top + UP * 0.12, Vector((px + 0.9, py + (0.5 if py > fy else -0.5), ground(py))), hide, stone, rng, 0.05, 0.28)
        tops.append(top)
    fa.hide_sheet(p, [m1 + UP * 1.27 + inward1 * 0.2, m0 + UP * 1.27 + inward * 0.2, tops[0], tops[1]], hide, rng, 3, 4, 0.12,
                  sag_dir=(0, 0, -1))
    for q, n in ((m0, inward), (m1, inward1)):
        fk.cobble(p, q + UP * 1.36 + n * 0.12, (0.32, 0.26, 0.2), stone, rng, rng.uniform(0, 3))
    sx = fx - 0.95
    fk.pole(p, (sx, fy - 0.75, ground(fy - 0.75) + 0.16), (sx - 0.05, fy + 0.75, ground(fy + 0.75) + 0.16), bone, 0.2, 0.17)
    fa.woodpile(p, (fx + 1.25, fy + 0.95, ground(fy + 0.95)), 0.3, 0.9, 3, 3, bone, rng, 0.085)
    p.soot_points.extend([(fx, fy, g + 0.15), (fx + 0.4, fy, g + 1.0)])
    return Vector((fx, fy, g)), Vector((sx, fy, ground(fy) + 0.36))


def _bank_path(p, stone, hide, bone, rng):
    """堤根到来人处的一串踏石（顺坡平铺）。返回 door 点。"""
    n = Vector((0.0, -BANK, 1.0)).normalized()
    for x, y in ((0.15, 4.9), (0.4, 5.8), (0.22, 6.7), (0.5, 7.6), (0.38, 8.5), (0.58, 9.3)):
        q = Vector((x + rng.uniform(-0.08, 0.08), y, ground(y) + 0.01))
        a = rng.uniform(0, 3.1)
        sx, sy = rng.uniform(0.7, 0.95), rng.uniform(0.5, 0.68)
        pts = []
        for i in range(10):
            zz = 1 - 2 * (i + 0.5) / 10
            r = math.sqrt(max(0.0, 1 - zz * zz))
            t = fk.GOLD * i + rng.uniform(-0.3, 0.3)
            c = (math.cos(t) * r, math.sin(t) * r, zz)
            pts.append(Vector(tuple(math.copysign(abs(v) ** 0.6, v) * s / 2 for v, s in zip(c, (sx, sy, 0.22)))))
        ft.hull(p, pts, stone, fk.surface_frame(q, (math.cos(a), math.sin(a), 0.0), n), True)
    return Vector((0.55, 9.55, ground(9.55)))


def gate_posts(ax: Axis, y: float = 2.9):
    """堤根渡门两根立杆的脚点（立在堤面两沿）。"""
    q, t, out = ax.frame_y(y)
    s = ax.s_at(y)
    off = 0.45 * ax.T(s) - 0.08
    return [q + out * off + UP * (ax.H(s) - 0.02), q - out * off + UP * (ax.H(s) - 0.02)]


def _ford_gate(p, posts, stone, hide, bone, rng):
    """渡门：堤根两沿各立一根 3 米骨木杆（楔石、顶部灰角头骨面朝河），杆顶之间拉一道下垂的经幡绳——来船先看见氏族标记。"""
    tops = []
    for k, f in enumerate(posts):
        top = f + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 3.0 + 0.15 * k))
        fa.pole(p, f - UP * 0.45, top, 0.1, 0.06, bone, rng, 0.02, segments=6)
        for j in range(3):
            a = 2 * math.pi * j / 3 + rng.uniform(-0.3, 0.3)
            fk.cobble(p, f + Vector((math.cos(a) * 0.24, math.sin(a) * 0.24, 0.05)), (0.36, 0.28, 0.24), stone, rng, a)
        fa.horn_skull(p, top - UP * 0.42 + Vector((0, -0.14, 0)), (0, -1, 0), bone, rng, 1.05)
        ft.lashing(p, top - UP * 0.3, UP, 0.07, hide, 2, 0.03, 0.01, 6)
        fa.strips(p, top - UP * 0.05, 2, hide, rng, (0.6, 0.95), (0.09, 0.12), 0.05)
        tops.append(top - UP * 0.12)
    fa.flag_line(p, tops[0], tops[1], hide, hide, rng, 0.5, (0.3, 0.5), 0.35)


def _bank_goods(p, stone, hide, bone, rng):
    """堤根西侧卸下的货：皮卷、驮包、皮囊、一盘绳。"""
    fk.bundle(p, (-2.75, 0.2, 0.2), (-3.55, 0.55, ground(0.55) + 0.2), 0.19, hide, hide, rng)
    fk.bundle(p, (-2.85, 0.75, ground(0.75) + 0.19), (-3.6, 1.15, ground(1.15) + 0.2), 0.18, hide, hide, rng)
    fk.bundle(p, (-3.05, 0.45, ground(0.45) + 0.5), (-3.4, 0.95, ground(0.95) + 0.5), 0.13, hide, hide, rng)
    fk.bag(p, (-2.55, 1.05, ground(1.05) + 0.47), hide, hide, rng, 1.0, 0.03)
    fk.bag(p, (-3.85, 0.05, 0.43), hide, hide, rng, 0.9, 0.03)
    cp.coil(p, (-2.65, 1.75, ground(1.75)), hide, rng, 0.34, 0.14, 3.0, 0.024, tail=(-2.2, 1.45, ground(1.45) + 0.02))


# ---------------------------------------------------------------------------
# 冰上
# ---------------------------------------------------------------------------

def _ice_line(p, stone, hide, bone, rng):
    """封冻期冰上渡线：岸边小石堆 + 立杆起头，四根路标桩斜向河心，桩间拉一道下垂的救生皮绳。"""
    top = fr.cairn(p, stone, rng, (2.5, -0.55, -0.06), 0.55, 0.95, 10)
    a, b = Vector((2.5, -0.55, top - 0.5)), Vector((2.56, -0.58, top + 1.15))
    fa.pole(p, a, b, 0.06, 0.04, bone, rng, 0.02, segments=6)
    fa.strips(p, b - UP * 0.08, 3, hide, rng, (0.5, 0.85), (0.07, 0.1), 0.05)
    ties = [a.lerp(b, 0.75)]
    for x, y, h in ((3.1, -3.4, 2.0), (3.95, -6.2, 1.85), (4.85, -9.0, 2.05), (5.8, -11.8, 1.9)):
        ties.append(cp.marker_stake(p, (x, y, -0.05), h, stone, hide, bone, rng, (rng.uniform(0.04, 0.1), rng.uniform(-0.05, 0.05))))
    for q0, q1 in zip(ties, ties[1:]):
        ft.rope(p, q0, q1, hide, 0.016, 0.28, 8, 4)
    # 西侧冰面：一架装好货、车头朝河心的骨橇，等着沿冰上渡线过河。
    cp.sled(p, ft.place((-3.95, -2.95, -0.05), -math.pi / 2 + 0.12), 2.4, 0.8, hide, bone, rng)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def ferry_landing():
    p, stone, hide, bone, glow = fk.fauna_piece(KEY)
    rng = random.Random(8101)
    ax = Axis()
    # 三脚架：两根后腿立在滑道两沿，弯肋前腿插在堤尾东前方冰里；顶点略探向河心、罩住滑道上的舟。
    qr, tr, outr = ax.frame_y(-8.25)
    sr = ax.s_at(-8.25)
    off = 0.45 * ax.T(sr) - 0.2
    feet = [qr + outr * off + UP * (ax.H(sr) - 0.05), qr - outr * off + UP * (ax.H(sr) - 0.05)]
    qe, te, oute = ax.path.frame(ax.path.length)
    feet.append(qe - oute * 1.75 + te * 0.95 + UP * (-0.05))
    apex = Vector((qe.x + 0.35, -9.85, 6.2))
    anchor_y = -4.35
    posts = gate_posts(ax)

    def skip_slab(q, side):
        return any((Vector((q.x, q.y)) - Vector((f.x, f.y))).length < 0.75 for f in feet[:2] + posts) or \
            (side == 1 and abs(q.y - anchor_y) < 0.8)

    _causeway(p, ax, stone, hide, bone, rng, skip_slab)
    _ford_gate(p, posts, stone, hide, bone, rng)
    ring = cp.ferry_tripod(p, feet, apex, stone, hide, bone, rng)
    # 拖缆：骨环 → 河心方向落冰 → 压缆石；后拉缆 → 堤上锚石（缆尾盘在锚石旁）。
    land = Vector((ring.x + 0.1, -12.35, -0.02))
    weight = Vector((ring.x + 0.2, -12.72, -0.02))
    cp.twisted_rope(p, cp.catenary(ring, land, 0.25, 12) + [weight + UP * 0.12], hide, 0.036)
    fk.cobble(p, weight + UP * 0.12, (0.5, 0.42, 0.34), stone, rng, 0.4)
    ft.lashing(p, weight + UP * 0.14, (1, 0.2, 0), 0.2, hide, 2, 0.04, 0.02, 8)
    qa, ta, outa = ax.frame_y(anchor_y)
    sa = ax.s_at(anchor_y)
    anchor = qa + outa * (0.45 * ax.T(sa) - 0.45) + UP * (ax.H(sa) + 0.2)
    fk.cobble(p, anchor, (0.95, 0.8, 0.62), stone, rng, 0.3, count=12)
    ft.lashing(p, anchor + UP * 0.05, (0, 0, 1), 0.44, hide, 2, 0.04, 0.03, 10)
    ft.rope(p, apex + Vector((0, 0.15, -0.1)), anchor + UP * 0.22 - ta * 0.3, hide, 0.03, 0.12, 12, 5)
    spot = anchor - outa * 0.95 + ta * 0.35
    spot.z = ax.H(sa) + 0.08
    cp.coil(p, spot, hide, rng, 0.36, 0.15, 3.2, 0.026, tail=anchor + UP * 0.18 - outa * 0.3)
    work0, boat_mid = _boats(p, ax, stone, hide, bone, rng)
    work2, beasts = _loading(p, stone, hide, bone, rng)
    seat0 = _lookout(p, stone, hide, bone, rng)
    fire, seat1 = _hearth(p, stone, hide, bone, glow, rng)
    door = _bank_path(p, stone, hide, bone, rng)
    _bank_goods(p, stone, hide, bone, rng)
    _ice_line(p, stone, hide, bone, rng)
    sw = ax.s_at(-7.6)
    qw, tw, outw = ax.path.frame(sw)
    work1 = qw - outw * 0.95 + UP * (ax.surface(sw, 0.95) + 0.08)
    p.socket("socket.door", door)
    p.socket("socket.work.0", work0)
    p.socket("socket.work.1", work1)
    p.socket("socket.work.2", work2)
    p.socket("socket.seat.0", seat0)
    p.socket("socket.seat.1", seat1)
    p.socket("socket.fire.0", fire)
    for i, b in enumerate(beasts):
        p.socket(f"socket.beast.{i}", b)
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.6)
