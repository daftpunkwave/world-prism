"""泊星者议会（alien-council）的托柱、螺旋坡道与吊舱口、讲台座环、广场灯柱与长凳、验收终端与人类加装物。

核心职责：三根收分弯刀塔柱（内侧凹槽锚光线、0.6 米等距环缝、六角合金基座与顶部抱箍）；自广场正面起步、
          先在外圈绕过右前塔柱、再向内收、从后塔柱内侧绕过、终点对接透镜下吊舱门的螺旋坡道（等坡约 10°，
          鱼腹截面、两侧矮护墙内嵌灯线、格栅踏面、1.2 米等距接缝；前半段两根细柱、后半段由透镜底面的拉杆吊起）；
          透镜正下方的圆形讲台（径向缝与环缝、中心讲桌与地面光环、六段带靠背的弧形座环）；广场边缘灯柱与六角凳；
          坡道脚旁的验收终端；三十年流亡留下的人类加装物（木箱般的货箱、电缆盘、手焊路牌）。
交互契约：由 frontier_hd_alien_a_council.council() 调用，几何写入同一 Piece；坡道中心线 ramp_path() 为纯函数，
          灯柱避让与挂点共用；常量 SEAT_Z / DAIS_TOP / TERMINAL_WORK 供主模块放挂点。
约束与禁忌：锚光只在灯线、灯环、屏幕；人类加装物只在入口附近、数量少；随机数由调用方传入固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

import frontier_hd_alien_a_kit as ak
import frontier_kit as ft
import kit_hd as hd
from frontier_hd_alien_a_kit import blk, polar
from frontier_kit import UP

PLAZA_TOP = 0.35
DAIS_R, DAIS_TOP = 5.05, 0.6
SEAT_R = 3.6
SEAT_Z = DAIS_TOP + 0.45
RAMP_R0, RAMP_R1, RAMP_RISE = 13.2, 6.6, 7.8
RAMP_FLARE = 3.0             # 坡道起步段：护墙自 0.35 倍高逐渐升到全高
TERMINAL = (-3.3, -10.7)
TERMINAL_WORK = (-3.3, -11.35, PLAZA_TOP)

# 坡道截面（x 向上、y 向外）：踏面 → 外侧护墙（内面、顶、外面）→ 鱼腹 → 内侧护墙。
RAMP = [(0.0, -1.0), (0.0, 1.0), (0.9, 1.06), (1.0, 1.18), (0.95, 1.33), (0.1, 1.37), (-0.3, 1.2), (-0.62, 0.6),
        (-0.7, 0.0), (-0.62, -0.6), (-0.3, -1.2), (0.1, -1.37), (0.95, -1.33), (1.0, -1.18), (0.9, -1.06)]
SEAT = [(0.0, -0.3), (0.42, -0.3), (0.46, -0.25), (0.46, 0.18), (0.98, 0.27), (1.03, 0.36), (0.97, 0.43), (0.0, 0.4)]


def _smoothstep(a: float, b: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def ramp_path(n: int = 240) -> list[Vector]:
    """坡道踏面中心线：自正面 (0, −13.2) 逆时针绕 240°，半径自 12.8 收到 6.6，按水平弧长等坡升高 7.8 米。"""
    flat = []
    for i in range(n + 1):
        s = i / n
        th = math.radians(270 + 240 * s)
        r = RAMP_R1 + (RAMP_R0 - RAMP_R1) * (1 - _smoothstep(0.27, 0.72, s))
        flat.append(Vector((r * math.cos(th), r * math.sin(th), 0.0)))
    lengths = [0.0]
    for a, b in zip(flat, flat[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    return [Vector((q.x, q.y, PLAZA_TOP + RAMP_RISE * arc_length / lengths[-1]))
            for q, arc_length in zip(flat, lengths)]


def _side(path, i: int) -> Vector:
    t = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
    t.z = 0.0
    return t.normalized().cross(UP)


# ---------------------------------------------------------------------------
# 托柱
# ---------------------------------------------------------------------------

def pylon(p, s, phi: float, z_bot):
    """弯刀塔柱：根部外鼓、上部内收抱住透镜；六角基座带倒角，顶部六角抱箍嵌入透镜底面。"""
    rz = [(9.8, -0.55), (10.25, 2.0), (10.35, 4.6), (9.8, 7.2), (8.6, 9.5), (7.2, 10.9), (6.6, 11.8)]
    ak.blade(p, [polar(r, phi, z) for r, z in rz], (1.05, 0.74), (0.52, 0.4), s.shell, polar(1, phi), light=s.light,
             pitch=0.6, light_span=(0.07, 0.9))
    c = polar(9.8, phi)
    ak.hex_prism(p, (c.x, c.y), 1.75, -0.75, PLAZA_TOP + 0.45, s.alloy, start=phi + math.pi / 6, chamfer=0.28)
    blk(p, c + polar(1.53, phi + math.pi, 0.38), (0.05, 1.0, 0.08), s.light, yaw=phi)
    c2 = polar(6.85, phi)
    zb = z_bot(6.85)
    ak.hex_prism(p, (c2.x, c2.y), 1.2, zb - 0.6, zb + 0.7, s.alloy, start=phi + math.pi / 6)
    ft.lathe(p, [(1.05, zb - 0.75), (1.12, zb - 0.68), (1.12, zb - 0.6), (0.0, zb - 0.6)], s.alloy, 6, soft=False,
             matrix=Matrix.Translation((c2.x, c2.y, 0.0)) @ Matrix.Rotation(phi + math.pi / 6, 4, "Z"))


# ---------------------------------------------------------------------------
# 坡道与吊舱口
# ---------------------------------------------------------------------------

def ramp(p, s, z_bot, top: float) -> Vector:
    """螺旋坡道 + 两根细柱 + 吊杆 + 终点吊舱（圆筒自透镜垂下，底部光环，正对坡道开门）。返回舱口发光挂点位置。"""
    path = ramp_path()
    total = ak.path_length(path)
    marks = ak.stations(total, 0.9, 1.2, 0.07, 0.6)
    pts = ak.resample(path, [m for m, _ in marks])
    radii = []
    for m, seam in marks:
        k = 0.35 + 0.65 * _smoothstep(0.0, RAMP_FLARE, m)
        radii.append((0.96 * k, 0.972) if seam else (k, 1.0))
    ft.sweep(p, pts, radii, s.shell, profile=RAMP, soft=False, normal_hint=UP)
    plain = ak.resample(path, [total * i / 60 for i in range(61)])
    ft.sweep(p, plain, (1.0, 1.0), s.grate, profile=[(-0.01, -1.0), (0.035, -1.0), (0.035, 1.0), (-0.01, 1.0)],
             soft=False, normal_hint=UP)
    lit = ak.resample(path, [RAMP_FLARE + (total - RAMP_FLARE - 0.3) * i / 56 for i in range(57)])
    for prof in ([(0.5, -1.03), (0.6, -1.03), (0.6, -0.99), (0.5, -0.99)], [(0.5, 0.99), (0.6, 0.99), (0.6, 1.03), (0.5, 1.03)],
                 [(0.42, 1.33), (0.5, 1.33), (0.5, 1.375), (0.42, 1.375)]):
        ft.sweep(p, lit, (1.0, 1.0), s.light, profile=prof, soft=False, normal_hint=UP)
    # 起步门槛：六角合金踏板 + 两道锚光刻线。
    ak.hex_prism(p, (-0.9, -RAMP_R0), 1.5, top - 0.1, top + 0.04, s.alloy, start=math.pi / 6)
    for dy in (-0.55, 0.55):
        blk(p, (-0.9, -RAMP_R0 + dy, top + 0.04), (1.2, 0.06, 0.03), s.light)
    # 前半段：两根收分六角细柱。
    for frac in (0.2, 0.4):
        q = ak.resample(path, [total * frac])[0]
        zt = q.z - 0.55
        ft.lathe(p, [(0.0, top - 0.05), (0.5, top - 0.05), (0.5, top + 0.12), (0.34, top + 0.26), (0.2, zt - 0.5),
                     (0.3, zt - 0.32), (0.3, zt), (0.0, zt)], [s.alloy, s.alloy, s.alloy, s.shell, s.alloy, s.alloy, s.alloy],
                 6, soft=False, matrix=Matrix.Translation((q.x, q.y, 0.0)))
    # 后半段：两侧护墙顶到透镜底面的吊杆。
    for frac in (0.5, 0.58, 0.66, 0.74, 0.82, 0.9):
        i = round(frac * (len(path) - 1))
        q, side = path[i], _side(path, i)
        for sign in (-1, 1):
            a = q + side * sign * 1.2 + UP * 1.0
            zb = z_bot(math.hypot(a.x, a.y)) + 0.2
            ft.tube(p, a, Vector((a.x, a.y, zb)), 0.045, s.alloy, 6, soft=False)
            blk(p, a + UP * 0.08, (0.16, 0.16, 0.16), s.alloy)
            blk(p, Vector((a.x, a.y, zb - 0.32)), (0.24, 0.24, 0.3), s.alloy)
    # 终点吊舱：门框正对坡道，筒身 0.6 米环缝，底部光环。
    end = path[-1]
    t = path[-1] - path[-4]
    t.z = 0.0
    t.normalize()
    c = end + t * 1.6
    ez = end.z
    zc = z_bot(math.hypot(c.x, c.y)) + 0.5
    prof = ak.Profile()
    prof.add([(0.0, ez - 1.62), (0.35, ez - 1.6)], s.alloy)
    prof.add([(0.35, ez - 1.6), (0.75, ez - 1.5)], s.light)
    prof.add([(0.75, ez - 1.5), (1.05, ez - 1.28), (1.3, ez - 0.86), (1.36, ez - 0.55)], s.shell)
    prof.add(ak.grooved([(1.36, ez - 0.55), (1.36, zc)], 0.6, step=1.2, width=0.06, depth=0.03), s.shell, seam=True)
    prof.add([(1.36, zc), (0.0, zc)], s.shell)
    ak.seamed_lathe(p, prof, panels=12, sub=2, gap=0.06, depth=0.03, center=(c.x, c.y, 0.0))
    yaw = math.atan2(t.y, t.x)
    m = Matrix.Translation((end.x, end.y, ez)) @ Matrix.Rotation(yaw, 4, "Z")
    hd.oblock(p, m, (0.5, 0.0, 1.55), (1.0, 3.0, 3.3), s.alloy)
    hd.oblock(p, m, (-0.03, 0.0, 1.45), (0.06, 1.7, 2.85), s.shell, facet=True)
    for dy in (-0.92, 0.92):
        hd.oblock(p, m, (-0.04, dy, 1.45), (0.06, 0.1, 2.85), s.light, facet=True)
    hd.oblock(p, m, (-0.04, 0.0, 2.95), (0.06, 1.94, 0.1), s.light, facet=True)
    hd.oblock(p, m, (0.4, 0.0, -0.12), (1.2, 2.9, 0.3), s.alloy)
    return end - t * 0.4 + UP * 3.2


# ---------------------------------------------------------------------------
# 讲台与座环
# ---------------------------------------------------------------------------

def speaking_floor(p, s, top: float):
    """透镜正下方的圆形讲台：径向缝与环缝、中心讲桌与地面光环、六段带靠背的弧形座环（座下脚灯）。"""
    prof = ak.Profile()
    prof.add([(DAIS_R + 0.05, top - 0.03), (DAIS_R + 0.05, DAIS_TOP - 0.1), (DAIS_R - 0.08, DAIS_TOP)], s.alloy)
    prof.add(ak.grooved([(DAIS_R - 0.08, DAIS_TOP), (1.45, DAIS_TOP)], 1.2, step=1.2, width=0.06, depth=0.025), s.shell,
             seam=True)
    prof.add([(1.45, DAIS_TOP), (1.4, DAIS_TOP - 0.02)], s.shell)
    prof.add([(1.4, DAIS_TOP - 0.02), (1.1, DAIS_TOP - 0.02)], s.light)
    prof.add([(1.1, DAIS_TOP - 0.02), (1.05, DAIS_TOP), (0.0, DAIS_TOP)], s.shell)
    ak.seamed_lathe(p, prof, panels=24, sub=2, gap=0.06, depth=0.025)
    z = DAIS_TOP
    ft.lathe(p, [(0.0, z - 0.02), (0.6, z - 0.02), (0.6, z + 0.1), (0.36, z + 0.2), (0.22, z + 0.95), (0.42, z + 1.02),
                 (0.44, z + 1.06), (0.42, z + 1.1), (0.0, z + 1.12)],
             [s.alloy, s.alloy, s.alloy, s.shell, s.shell, s.light, s.shell, s.shell], 6, soft=False,
             matrix=Matrix.Rotation(math.pi / 6, 4, "Z"))
    for k in range(6):
        c = math.radians(30 + 60 * k)
        path = [polar(SEAT_R, c + math.radians(-23 + 46 * i / 10), z) for i in range(11)]
        ft.sweep(p, path, (1.0, 1.0), s.shell, profile=SEAT, soft=False, normal_hint=UP)
        ft.sweep(p, path[1:-1], (1.0, 1.0), s.light, profile=[(0.05, -0.33), (0.1, -0.33), (0.1, -0.29), (0.05, -0.29)],
                 soft=False, normal_hint=UP)


# ---------------------------------------------------------------------------
# 广场家具与人类加装物
# ---------------------------------------------------------------------------

def _near_ramp(q: Vector, path, reach: float = 2.1, below: float = 3.6) -> bool:
    return any(c.z < below and math.hypot(c.x - q.x, c.y - q.y) < reach for c in path)


def furniture(p, s, plaza_r: float, top: float, rng):
    """边缘灯柱（避开坡道）、两组六角凳、坡道脚验收终端、人类加装物。"""
    path = ramp_path()
    apothem = plaza_r * math.cos(math.pi / 6)
    for j in range(6):
        flat = math.radians(30 + 60 * j)
        for off in (-4.4, 4.4):
            q = polar(apothem - 1.35, flat) + polar(off, flat + math.pi / 2)
            if not _near_ramp(q, path):
                ak.bollard(p, s, q.x, q.y, top, 1.15, flat)
    for x, y in ((-2.4, -11.95), (-2.4, -14.4)):
        ak.bollard(p, s, x, y, top + 0.1 if y < -13.4 else top, 1.25, 0.0)
    for flat in (30, 150):
        a = math.radians(flat)
        for off in (-2.3, 2.3):
            q = polar(apothem - 2.6, a) + polar(off, a + math.pi / 2)
            ak.hex_bench(p, s, q.x, q.y, top, 0.72, a)
    # 验收碑：左侧一列五块读数碑，高度按刻度递进，朝向讲台的一面嵌锚光屏与等距刻度。
    for k, h in enumerate((2.3, 2.6, 2.9, 2.6, 2.3)):
        a = math.radians(170 + 5 * k)
        q = polar(12.2, a)
        m = Matrix.Translation((q.x, q.y, top)) @ Matrix.Rotation(a, 4, "Z")
        hd.oblock(p, m, (0.0, 0.0, 0.08), (0.56, 0.96, 0.16), s.alloy)
        hd.oblock(p, m, (0.0, 0.0, 0.16 + h / 2), (0.16, 0.66, h), s.shell)
        hd.oblock(p, m, (-0.085, 0.0, 0.3 + h * 0.55), (0.02, 0.44, h * 0.5), s.light, facet=True)
        for i in range(5):
            hd.oblock(p, m, (-0.085, 0.27, 0.5 + 0.2 * i), (0.02, 0.06 if i % 2 else 0.12, 0.03), s.light, facet=True)
    # 验收终端：收分立柱 + 斜置屏（锚光）+ 读数刻度条。
    tx, ty = TERMINAL
    ft.lathe(p, [(0.0, top - 0.02), (0.36, top - 0.02), (0.36, top + 0.1), (0.2, top + 0.2), (0.13, top + 1.0),
                 (0.2, top + 1.08), (0.0, top + 1.1)], [s.alloy, s.alloy, s.alloy, s.shell, s.shell, s.shell], 6, soft=False,
             matrix=Matrix.Translation((tx, ty, 0.0)))
    m = Matrix.Translation((tx, ty - 0.05, top + 1.2)) @ Matrix.Rotation(math.radians(35), 4, "X")
    hd.oblock(p, m, (0, 0, 0), (0.78, 0.5, 0.07), s.shell, facet=True)
    hd.oblock(p, m, (0, 0.0, 0.04), (0.62, 0.36, 0.02), s.light, facet=True)
    _human_addons(p, s, top, rng)


def _human_addons(p, s, top: float, rng):
    """坡道脚左侧：人类送来的货箱两只（略歪）、横放电缆盘、手焊路牌（弯管 + 空白板 + 扎线）。"""
    for (x, y, z), size in (((-4.2, -12.6, 0.0), (0.9, 0.62, 0.55)), ((-4.15, -12.62, 0.55), (0.7, 0.55, 0.45)),
                            ((-3.2, -13.1, 0.0), (0.66, 0.66, 0.5))):
        yaw = rng.uniform(-0.35, 0.35)
        blk(p, (x, y, top + z + size[2] / 2), size, s.alloy, yaw=yaw)
        blk(p, (x, y, top + z + size[2] - 0.04), (size[0] + 0.03, 0.06, 0.05), s.grate, yaw=yaw)
    m = Matrix.Translation((-5.2, -11.6, top + 0.48)) @ Matrix.Rotation(math.radians(20), 4, "Z") @ \
        Matrix.Rotation(math.pi / 2, 4, "X")
    ft.lathe(p, [(0.0, -0.32), (0.48, -0.32), (0.48, -0.25), (0.3, -0.24), (0.3, 0.24), (0.48, 0.25), (0.48, 0.32), (0.0, 0.32)],
             [s.alloy, s.alloy, s.alloy, s.grate, s.alloy, s.alloy, s.alloy], 12, soft=False, matrix=m)
    base = Vector((-5.4, -13.3, top))
    lean = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 2.3))
    ft.tube(p, base, base + lean, 0.045, s.alloy, 6, soft=False)
    ft.tube(p, base + lean, base + lean + Vector((0.45, 0.05, -0.12)), 0.035, s.alloy, 6, soft=False)
    blk(p, base + lean * 0.78 + Vector((0.0, -0.06, 0.0)), (0.62, 0.04, 0.38), s.grate, yaw=0.1)
    blk(p, base + Vector((0, 0, 0.06)), (0.36, 0.36, 0.12), s.alloy, yaw=0.3)
