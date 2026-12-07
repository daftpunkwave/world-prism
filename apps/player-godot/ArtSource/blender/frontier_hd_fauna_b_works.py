"""巡裔营地工事两款：fauna-drying-rack（骨杆人字晾架 + 烟熏沟）与 fauna-stone-wall（干砌野石墙段，8.2 米一段）。

核心职责：晾架——沿 X 一排四副人字架（两端为浮木杆、中间两副为弯曲的鲸肋骨），叉口搁两根搭接的脊杆，两侧绑低横杆；
          西（迎风）端架下挖一条烟熏沟（压沟石 + 余烬发光），西风把烟顺着整排肉条吹过去；中、东两格脊杆下吊绷在弯杆圈上
          的兽皮，后横杆搭一张对折的生皮；架前放篮子、皮卷与刮皮石（器物见 frontier_hd_fauna_b_works_props）。
          石墙——两面逐层错缝的干砌野石（连续碎石芯体保证远景完整）、两端逐层交错伸缩的咬合齿、草皮压顶、
          外侧几块立砌石板、外侧顶沿一排短桩编枝挡雪篱。
交互契约：drying_rack() / stone_wall() 返回 kit_hd.finish_hd 的 (bld.<key>, 附件)。晾架槽 stone / hide / bone / hearth，
          挂点 socket.fire.0（烟熏沟中心地面）、socket.work.0..1（−Y 侧站位）；末尾平移使占地包围盒居中。
          石墙槽 stone / bone，墙段沿局部 X 自 −4.1 到 +4.1（不平移），外侧 = −Y；无挂点。
约束与禁忌：晾架几何 z ≥ −0.4、石墙 z ≥ −0.5；不用锯材、钉子、金属与玻璃；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_fauna_b_kit as fk
import frontier_hd_fauna_b_works_props as rp
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP

RACK, WALL = "fauna-drying-rack", "fauna-stone-wall"
FRAMES = (-3.25, -1.08, 1.08, 3.25)
APEX_Z, SPREAD, RAIL_Z = 2.15, 1.12, 1.3
TRENCH = (-3.0, -1.35)
WALL_L = 8.2


def _recenter(p) -> None:
    pts = [v.co for v in p.bm.verts if v.co.z > -0.25]
    lo = Vector((min(q.x for q in pts), min(q.y for q in pts), 0.0))
    hi = Vector((max(q.x for q in pts), max(q.y for q in pts), 0.0))
    p.transform(Matrix.Translation(-(lo + hi) / 2))


def _at_height(path, z: float) -> Vector:
    """路径上高度为 z 的点（线性插值）；路径须自下而上穿过 z。"""
    for a, b in zip(path[:-1], path[1:]):
        if (a.z - z) * (b.z - z) <= 0 and abs(b.z - a.z) > 1e-6:
            return a.lerp(b, (z - a.z) / (b.z - a.z))
    return min(path, key=lambda q: abs(q.z - z)).copy()


# ---------------------------------------------------------------------------
# 晾架
# ---------------------------------------------------------------------------

def _frames(p, hide, bone, rng):
    """四副人字架：返回 (叉口点列表, 每副架在横杆高度处的 (前腿点, 后腿点))。"""
    crotches, rail_pts = [], []
    for i, x in enumerate(FRAMES):
        top = Vector((x + rng.uniform(-0.05, 0.05), rng.uniform(-0.03, 0.03), APEX_Z + rng.uniform(-0.07, 0.05)))
        legs = {}
        for k in (1, -1):
            foot = Vector((x + rng.uniform(-0.14, 0.14), k * (SPREAD + rng.uniform(-0.06, 0.06)), -0.25))
            tip = top + (top - foot).normalized() * rng.uniform(0.32, 0.45)
            if i in (1, 2):
                mid = foot.lerp(top, 0.48) + Vector((0, k * 0.2, 0.04))
                path = fk.curved(p, [foot, mid, top, tip], bone, 0.09, 0.045, samples=3, segments=7)
            else:
                path = fk.pole(p, foot, tip, bone, 0.07, 0.045, bow=0.035 * k, side=Vector((0, 0, 1)))
            legs[k] = _at_height(path, RAIL_Z)
        ft.lashing(p, top + Vector((0, 0, 0.02)), (1, 0, 0), 0.1, hide, 3, 0.032, 0.01, 8)
        crotches.append(top)
        rail_pts.append((legs[-1], legs[1]))
    return crotches, rail_pts


def _poles(p, crotches, rail_pts, hide, bone, rng):
    """两根搭接的脊杆（叉口内）与两侧低横杆（绑在腿外侧，随腿位略弯）。返回 (脊杆路径, 前横杆路径, 后横杆路径)。"""
    c = [q + Vector((0, 0, 0.1)) for q in crotches]
    west = fk.curved(p, [c[0] + Vector((-0.72, 0.03, 0.04)), c[0] + Vector((0, 0.03, 0)), c[1] + Vector((0, 0.03, 0)),
                         c[1].lerp(c[2], 0.62) + Vector((0, 0.03, 0.0))], bone, 0.075, 0.055, samples=3, segments=7)
    east = fk.curved(p, [c[1].lerp(c[2], 0.38) + Vector((0, -0.04, 0.01)), c[2] + Vector((0, -0.04, 0)),
                         c[3] + Vector((0, -0.04, 0)), c[3] + Vector((0.7, -0.04, 0.05))], bone, 0.07, 0.05, samples=3, segments=7)
    mid = c[1].lerp(c[2], 0.5) + Vector((0, 0, 0.02))
    ft.lashing(p, mid, (1, 0, 0), 0.12, hide, 3, 0.035, 0.012, 8)
    rails = []
    for k, side in ((0, -1), (1, 1)):
        pts = [q[k] + Vector((0, side * 0.075, 0)) for q in rail_pts]
        d0 = (pts[0] - pts[1]).normalized()
        d1 = (pts[-1] - pts[-2]).normalized()
        ctrl = [pts[0] + d0 * 0.32] + pts + [pts[-1] + d1 * 0.32]
        rails.append(fk.curved(p, ctrl, bone, 0.05, 0.042, samples=2, segments=6))
        for q in pts:
            ft.lashing(p, q, (1, 0, 0), 0.07, hide, 2, 0.03, 0.01, 6)
    full = ft.curve([c[0] + Vector((-0.72, 0, 0.04))] + c + [c[3] + Vector((0.7, 0, 0.05))], 4)
    return full, rails[0], rails[1]


_along_x = rp.along_x


def _meat(p, path, x0: float, x1: float, step: float, hide, rng, drop: float = 0.06, skip=None):
    """肉条：沿杆每隔 step 搭一条，顺西风（+X）微飘；对折处略高于杆心。"""
    x = x0 + rng.uniform(0, step * 0.5)
    while x < x1:
        if skip is None or not skip(x):
            q = _along_x(path, x) + Vector((0, rng.uniform(-0.02, 0.02), drop))
            ft.strip(p, q, rng.uniform(0.34, 0.62), rng.uniform(0.09, 0.15), hide, rng, (rng.uniform(-0.04, 0.04), rng.choice((-0.12, 0.12))),
                     0.022, 3)
        x += step * rng.uniform(0.75, 1.25)


def drying_rack():
    p, stone, hide, bone, glow = fk.fauna_piece(RACK)
    rng = random.Random(7501)
    crotches, rail_pts = _frames(p, hide, bone, rng)
    ridge, front, back = _poles(p, crotches, rail_pts, hide, bone, rng)
    bay = [(FRAMES[i] + FRAMES[i + 1]) / 2 for i in range(3)]
    # 西格（烟熏沟上方）挂满肉条；中、东两格脊杆下吊绷皮圈，前横杆只在架边挂几条。
    _meat(p, ridge, FRAMES[0] - 0.55, FRAMES[1] - 0.12, 0.2, hide, rng, 0.08)
    _meat(p, front, FRAMES[0] - 0.25, FRAMES[1] - 0.1, 0.22, hide, rng)
    _meat(p, back, FRAMES[0] - 0.25, FRAMES[1] - 0.1, 0.22, hide, rng)
    _meat(p, front, FRAMES[1] + 0.12, FRAMES[3] + 0.25, 0.24, hide, rng, skip=lambda x: any(abs(x - b) < 0.75 for b in bay[1:]))
    _meat(p, back, FRAMES[2] + 0.12, FRAMES[3] + 0.25, 0.22, hide, rng)
    _meat(p, ridge, FRAMES[3] + 0.12, FRAMES[3] + 0.6, 0.18, hide, rng, 0.08)
    for x, tilt in ((bay[1], 0.05), (bay[2], -0.06)):
        top = _along_x(ridge, x)
        rp.hoop_hide(p, top, Vector((x, 0.0, top.z - 0.82)), 0.66, 0.56, tilt, hide, bone, rng)
    rp.draped_hide(p, back, bay[1] - 0.15, 1.2, hide, rng)
    # 烟熏沟、篮子、刮皮石、皮卷与西端鹿角。
    fire = rp.smoke_trench(p, TRENCH, stone, bone, glow, rng)
    rp.basket(p, Vector((-0.35, -1.3, 0.0)), 0.3, 0.46, bone, hide, rng, meat=True)
    rp.basket(p, Vector((0.25, -1.42, 0.0)), 0.22, 0.3, bone, hide, rng)
    rp.basket(p, Vector((2.75, 1.28, 0.0)), 0.26, 0.4, bone, hide, rng)
    rp.scraping_stone(p, Vector((1.55, -1.32, 0.0)), 0.25, stone, hide, bone, rng)
    fk.bundle(p, (-3.6, 1.2, 0.15), (-2.7, 1.36, 0.17), 0.15, hide, hide, rng)
    for k in (1, -1):
        fk.antler(p, crotches[0] + Vector((-0.06, k * 0.06, 0.12)), Vector((-0.35, k * 0.6, 0.75)), 0.85, bone, rng, 3,
                  up=Vector((-0.2, k * 0.2, 1.0)), r0=0.045)
    p.soot_points.extend([tuple(fire), (fire.x + 0.6, 0.0, 1.4), (fire.x + 1.6, 0.0, 2.0)])
    p.socket("socket.fire.0", fire)
    p.socket("socket.work.0", (-1.85, -1.5, 0.0))
    p.socket("socket.work.1", (1.25, -1.55, 0.0))
    _recenter(p)
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.6)


# ---------------------------------------------------------------------------
# 干砌石墙段
# ---------------------------------------------------------------------------

def _wall_h(s: float) -> float:
    """墙身高度（不含草皮）：两端同高 0.98，便于相邻墙段接平；中段略有起伏。"""
    t = s / WALL_L
    return 0.98 + 0.12 * math.sin(math.pi * t) * math.sin(2.6 * math.pi * t + 0.7) + 0.06 * math.sin(math.pi * t) ** 2


def stone_wall():
    names = hd.materials(WALL, ("stone", "env.grayharbor.rock", fk.ROCK, 2.0), ("bone", "trim.nature.bark", fk.BONE, 1.2))
    stone, bone = names
    p = hd.new_piece(f"bld.{WALL}", [stone, bone, bone])
    rng = random.Random(7601)
    half = WALL_L / 2
    path = fk.Path([(-half + WALL_L * i / 8, 0.05 * math.sin(math.pi * i / 8) * (1 if i % 2 else 0.6), 0.0) for i in range(9)])
    slabs = (1.55 + rng.uniform(-0.2, 0.2), 4.5 + rng.uniform(-0.2, 0.2), 6.85 + rng.uniform(-0.2, 0.2))

    def skip(s, z, side):
        return side == 1 and any(abs(s - q) < 0.36 for q in slabs) and z < 0.95

    fk.drystone(p, path, stone, rng, _wall_h, 1.5, base=-0.45, course_base=-0.22, top=0.55, course=(0.21, 0.36),
                length=(0.36, 0.95), depth=(0.3, 0.5), skip=skip, teeth=0.2, cap="turf", soft_share=0.75, protrude=0.05)
    # 草皮压顶上零星的草皮块（顺墙走向）。
    for s in (0.7, 2.6, 3.4, 5.3, 7.4):
        s += rng.uniform(-0.2, 0.2)
        q, t, out = path.frame(s)
        fk.pillow(p, q + out * rng.uniform(-0.15, 0.15) + Vector((0, 0, _wall_h(s) + 0.15)), (rng.uniform(0.5, 0.75), 0.42, 0.15), stone, rng,
                  math.atan2(t.y, t.x) + rng.uniform(-0.2, 0.2), rng.uniform(-0.05, 0.05), rng.uniform(-0.08, 0.08), soft=True)
    # 外侧立砌石板：下端埋入，上端略向墙身后仰。
    for s in slabs:
        q, t, out = path.frame(s)
        h = rng.uniform(1.05, 1.25)
        fk.slab(p, q + out * 0.6 + Vector((0, 0, h / 2 - 0.32)), (rng.uniform(0.62, 0.8), 0.22, h), stone, rng,
                math.atan2(t.y, t.x) + rng.uniform(-0.08, 0.08), rng.uniform(-0.05, 0.05), -0.2 + rng.uniform(-0.05, 0.05))
    q, t, out = path.frame(3.1)
    fk.slab(p, q - out * 0.6 + Vector((0, 0, 0.3)), (0.7, 0.2, 0.95), stone, rng, math.atan2(t.y, t.x), 0.0, 0.18)
    # 墙脚滚落的野石。
    for s, side, size in ((0.9, 1, 0.4), (3.6, 1, 0.34), (5.8, 1, 0.42), (2.2, -1, 0.36), (7.3, -1, 0.4)):
        q, t, out = path.frame(s)
        fk.cobble(p, q + out * side * (0.8 + rng.uniform(0.0, 0.06)) + Vector((0, 0, size * 0.22)),
                  (size, size * 0.8, size * 0.55), stone, rng, rng.uniform(0, 3), rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))
    _snow_fence(p, path, bone, rng)
    return hd.finish_hd(p, ground_z=0.0, rust_height=0.5)


def _snow_fence(p, path, bone, rng):
    """外侧顶沿挡雪篱：短桩插进草皮、略向外（迎雪）斜，一条编枝矮篱穿桩而过，顶沿参差。"""
    L = path.length
    n = 19
    stakes = []
    for i in range(n + 1):
        s = 0.12 + (L - 0.24) * i / n + rng.uniform(-0.05, 0.05)
        if i == 13:
            continue
        q, t, out = path.frame(s)
        h = _wall_h(s)
        foot = q + out * 0.3 + Vector((0, 0, h + 0.02))
        top = foot + out * rng.uniform(0.07, 0.12) + t * rng.uniform(-0.04, 0.04) + Vector((0, 0, rng.uniform(0.34, 0.42)))
        ft.tube(p, foot - Vector((0, 0, 0.18)), top, 0.03, bone, 5, radius_end=0.022)
        stakes.append(s)
    cols = 42
    tops = [rng.uniform(0.18, 0.3) for _ in range(cols + 1)]
    grid = []
    for r in range(3):
        row = []
        for c in range(cols + 1):
            s = 0.18 + (L - 0.36) * c / cols
            q, t, out = path.frame(s)
            z0 = _wall_h(s) + 0.05
            z = z0 + tops[c] * r / 2
            lean = out * (0.32 + 0.2 * (z - z0))
            row.append(q + lean + out * 0.025 * math.sin(math.pi * c / 2 + math.pi * r) + Vector((0, 0, z)))
        grid.append(row)
    ft.panel(p, grid, 0.05, bone)
