"""使节馆的三处外族礼遇构件：巡裔叠涩石屋与路标杆、泊星者嫁接舱段、根庭石花槽与根椅。

核心职责：在人类石砌主馆两侧与门前，用克制的体量表达对三族的礼遇——
          巡裔（游牧兽族）：干砌叠涩蜂巢石屋（石屋母题）、过梁门道与半掀的浅色皮帘、石堆底座的路标杆（横档、皮条、角饰）、
          给坐骑饮水的石槽；泊星者（星舰族）：浅色金属胶囊舱（接缝环、发光带、圆舱门与舷窗、着陆腿）由人类石鞍座托起，
          以短接口管嫁接在主馆右墙；根庭（植物族）：门前石花槽里的苔丘与活根，根系翻出槽沿缠住石椅腿并爬上墙面。
交互契约：各函数把几何写入同一 Piece；槽由调用方传入（stone=石块、copper=铜绿铜、paint=浅色漆面金属）；
          铜绿铜同时用来表现苔与活根（绿色斑驳读作苔藓）；发光带与舷窗标记为玻璃，由引擎夜间点亮。
约束与禁忌：几何 z ≥ 0、x ∈ [-7.25, 7.25]、y ∈ [-3.25, 3.25]；不写文字；随机数只用调用方的固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_stonework import box, cols, glass_lathe, member
from frontier_kit import UP


# ---------------------------------------------------------------------------
# 巡裔：叠涩石屋与路标杆
# ---------------------------------------------------------------------------

def nomad_hut(p, stone, paint, rng: random.Random, cx: float = -5.68, cy: float = 0.45):
    """干砌蜂巢石屋：外表逐层退台（叠涩），顶部压石与烟孔；正面过梁门道，浅色皮帘半掀。"""
    radius, courses, course_h = 1.42, 10, 0.25

    def r_at(t):
        return max(0.3, radius * (1 - t ** 1.8) ** 0.7)

    prof = [(0.0, 0.0), (radius + 0.1, 0.0), (radius + 0.1, 0.22)]
    for k in range(courses):
        r0, r1 = r_at(k / courses), r_at((k + 1) / courses)
        z = 0.22 + k * course_h
        prof += [(r0, z), ((r0 + r1) / 2 + 0.03, z + course_h * 0.6), (r1 + 0.035, z + course_h)]
    top = 0.22 + courses * course_h
    prof += [(0.0, top)]
    ft.lathe(p, prof, stone, 12, center=(cx, cy, 0), soft=False)
    ft.lathe(p, [(0.0, top - 0.05), (0.5, top - 0.05), (0.46, top + 0.12), (0.22, top + 0.16), (0.22, top + 0.34),
                 (0.16, top + 0.34), (0.0, top + 0.2)], stone, 8, center=(cx, cy, 0), soft=False)
    p.soot_points.append((cx, cy, top + 0.4))
    # 门道：两侧立石、过梁、门槛石；门洞后退的暗面与半掀皮帘。
    y0, y1 = cy - radius - 0.45, cy - radius + 0.45
    for s in (-1, 1):
        ft.stone(p, (cx + s * 0.5, (y0 + y1) / 2, 0.72), (0.36, 0.9, 1.36), stone, rng, chamfer=0.12, jitter=0.02)
    ft.stone(p, (cx, (y0 + y1) / 2 - 0.05, 1.48), (1.5, 0.95, 0.26), stone, rng, chamfer=0.1, jitter=0.02)
    box(p, (cx, y0 + 0.1, 0.05), (0.8, 0.4, 0.1), stone)
    box(p, (cx, y1 - 0.05, 0.68), (0.66, 0.12, 1.3), stone)
    member(p, (cx - 0.05, y0 + 0.32, 1.33), (cx - 0.12, y0 + 0.2, 0.5), 0.5, 0.025, paint, up=(0, 1, 0))
    box(p, (cx + 0.24, y0 + 0.3, 0.75), (0.08, 0.06, 0.5), paint)
    # 门前石凳。
    box(p, (cx + 1.05, y0 + 0.05, 0.42), (0.9, 0.38, 0.1), stone, yaw=0.15, facet=False)
    for dx in (-0.3, 0.3):
        box(p, (cx + 1.05 + dx, y0 + 0.05 + dx * 0.15, 0.19), (0.2, 0.3, 0.38), stone, yaw=0.15)


def route_pole(p, x: float, y: float, height: float, lean, stone, paint, rng: random.Random):
    """路标杆：石堆底座 + 略斜木杆（漆面）+ 两道横档与绑扎 + 下垂皮条 + 顶端双角饰与环。"""
    for k in range(3):
        a = 2 * math.pi * k / 3 + rng.uniform(-0.3, 0.3)
        s = rng.uniform(0.3, 0.42)
        ft.stone(p, (x + math.cos(a) * 0.2, y + math.sin(a) * 0.2, s * 0.3 + 0.03), (s, s * 0.8, s * 0.6), stone, rng,
                 yaw=a, chamfer=0.3, jitter=0.04)
    ft.stone(p, (x, y, 0.42), (0.34, 0.3, 0.26), stone, rng, chamfer=0.3)
    base = Vector((x, y, 0.02))
    tip = Vector((x + lean[0], y + lean[1], height))
    ft.tube(p, base, tip, 0.055, paint, 6, radius_end=0.035)
    d = (tip - base).normalized()
    side = d.cross(Vector((0.3, -1.0, 0.0))).normalized()
    fwd = side.cross(d).normalized()
    q = base.lerp(tip, 0.8)
    ft.tube(p, q - side * 0.45, q + side * 0.45, 0.028, paint, 5)
    ft.lashing(p, q, d, 0.065, paint, bands=2, width=0.035, gap=0.012, segments=6)
    for k, u in enumerate((-0.38, -0.12, 0.2, 0.4)):
        ft.strip(p, q + side * u, rng.uniform(0.45, 0.9), 0.06, paint, rng, wind=(0.15, 0.05), steps=4)
    for t in (0.55, 0.6):
        dk.ring(p, base.lerp(tip, t), d, 0.068, 0.016, paint, 8, 4)
    # 顶饰：兽角（向两侧外翻后下卷）。
    for s in (-1, 1):
        horn = [tip, tip + side * s * 0.16 + d * 0.1, tip + side * s * 0.32 + d * 0.02 + fwd * 0.05,
                tip + side * s * 0.36 - d * 0.16 + fwd * 0.08]
        ft.sweep(p, ft.curve(horn, 2), [0.045, 0.04, 0.034, 0.027, 0.02, 0.013, 0.006], paint, 5)


def mount_trough(p, x: float, y: float, stone):
    """坐骑饮水石槽：槽底 + 四壁（槽壁顶面倒角读作石作）。"""
    w, d, h = 1.5, 0.55, 0.5
    box(p, (x, y, 0.08), (w, d, 0.16), stone, facet=False)
    for s in (-1, 1):
        box(p, (x, y + s * (d / 2 - 0.06), h / 2), (w, 0.12, h), stone, facet=False)
        box(p, (x + s * (w / 2 - 0.06), y, h / 2), (0.12, d - 0.24, h), stone, facet=False)


# ---------------------------------------------------------------------------
# 泊星者：嫁接舱段
# ---------------------------------------------------------------------------

def starfarer_annex(p, stone, paint, copper, cx: float = 5.85, nose_y: float = -1.85):
    """浅色金属胶囊舱：沿 Y 横卧，接缝环 + 一圈发光带 + 顶部纵向发光条；舱首圆舱门、舷窗与把手；四条着陆腿；
    人类砌的两座石鞍座托起舱体；接口管嫁接到主馆右墙；舱首三级漆面钢踏步。"""
    length, r, cz = 4.5, 1.1, 1.6
    m = dk.axis((cx, nose_y, cz), (0, 1, 0))
    seam = []
    for z0 in (1.5, 2.95):
        seam += [(r, z0), (r + 0.025, z0 + 0.02), (r + 0.025, z0 + 0.1), (r, z0 + 0.12)]
    prof = ([(0.0, 0.0), (0.46, 0.02), (0.78, 0.1), (0.98, 0.28), (r, 0.58)] + seam +
            [(r, length - 0.58), (0.98, length - 0.28), (0.78, length - 0.1), (0.46, length - 0.02), (0.0, length)])
    ft.lathe(p, prof, paint, 16, matrix=m, soft=True)
    glass_lathe(p, [(r - 0.01, 2.22), (r + 0.02, 2.22), (r + 0.02, 2.28), (r - 0.01, 2.28)], paint, 16, matrix=m, soft=False, loop=True)
    for ang in (0.62, -0.62):
        radial = Vector((math.sin(ang), 0.0, math.cos(ang)))
        tangent = Vector((math.cos(ang), 0.0, -math.sin(ang)))
        c = Vector((cx, nose_y + 0.9 + 1.35, cz)) + radial * (r + 0.005)
        p.mark_glass(hd.oblock(p, cols(c, tangent, (0, 1, 0), radial), (0, 0, 0), (0.06, 2.7, 0.025), paint, facet=True))
    # 舱首圆舱门：门圈、门板、舷窗、把手与铰链。
    ft.lathe(p, [(0.4, -0.04), (0.52, -0.04), (0.52, 0.04), (0.4, 0.04)], paint, 14, matrix=m, soft=False, loop=True)
    ft.lathe(p, [(0.0, -0.07), (0.42, -0.07), (0.42, 0.0), (0.0, 0.0)], paint, 14, matrix=m, soft=False)
    glass_lathe(p, [(0.0, -0.1), (0.15, -0.1), (0.15, -0.07), (0.0, -0.07)], paint, 10, matrix=m, soft=False)
    ft.lathe(p, [(0.15, -0.11), (0.2, -0.11), (0.2, -0.07), (0.15, -0.07)], paint, 10, matrix=m, soft=False, loop=True)
    hd.oblock(p, m, (0.28, 0.0, -0.1), (0.04, 0.3, 0.04), paint, facet=True)
    for s in (-1, 1):
        hd.oblock(p, m, (-0.46, s * 0.22, -0.06), (0.12, 0.1, 0.06), paint, facet=True)
    # 着陆腿 + 脚垫；石鞍座。
    for y in (nose_y + 0.95, nose_y + length - 0.95):
        for s in (-1, 1):
            top = Vector((cx + s * r * 0.72, y, cz - r * 0.62))
            foot = Vector((cx + s * 1.18, y, 0.1))
            ft.tube(p, top, foot, 0.06, paint, 6)
            ft.tube(p, top.lerp(foot, 0.5), Vector((cx + s * 0.3, y, cz - r * 0.95)), 0.035, paint, 5)
            ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.2, 0.06), (0.08, 0.12), (0.0, 0.12)], paint, 8, center=(foot.x, foot.y, 0), soft=False)
    for y in (nose_y + 1.75, nose_y + 2.75):
        box(p, (cx, y, 0.27), (1.3, 0.45, 0.54), stone, facet=False)
        for s in (-1, 1):
            box(p, (cx + s * 0.52, y, 0.62), (0.36, 0.45, 0.3), stone, facet=False)
    # 接口管：自主馆右墙伸出，铜箍法兰；舱顶短桅与圆盘。
    ft.lathe(p, [(0.0, 0.0), (0.66, 0.0), (0.66, 0.1), (0.56, 0.12), (0.56, 0.52), (0.62, 0.54), (0.62, 0.62), (0.0, 0.62)],
             paint, 12, matrix=dk.axis((4.2, 0.55, 1.75), (1, 0, 0)), soft=False)
    ft.lathe(p, [(0.56, 0.28), (0.6, 0.28), (0.6, 0.36), (0.56, 0.36)], copper, 12, matrix=dk.axis((4.2, 0.55, 1.75), (1, 0, 0)),
             soft=False, loop=True)
    mast = Vector((cx + 0.25, nose_y + 3.4, cz + r - 0.02))
    ft.tube(p, mast, mast + UP * 0.95, 0.03, paint, 6, radius_end=0.018)
    ft.lathe(p, [(0.0, 0.0), (0.2, 0.0), (0.2, 0.025), (0.0, 0.05)], paint, 10, center=(mast.x, mast.y, mast.z + 0.7), soft=False)
    # 舱首踏步：两侧斜梁 + 三级踏板 + 扶手。
    for s in (-1, 1):
        member(p, (cx + s * 0.42, nose_y - 1.15, 0.08), (cx + s * 0.42, nose_y - 0.25, 1.08), 0.14, 0.05, paint, up=(1, 0, 0))
        ft.tube(p, (cx + s * 0.46, nose_y - 1.1, 0.95), (cx + s * 0.46, nose_y - 0.3, 1.95), 0.025, paint, 5)
        ft.tube(p, (cx + s * 0.46, nose_y - 1.1, 0.06), (cx + s * 0.46, nose_y - 1.1, 0.95), 0.025, paint, 5)
    for k in range(3):
        t = (k + 1) / 3.6
        box(p, (cx, nose_y - 1.15 + 0.9 * t, 1.08 * t), (0.82, 0.26, 0.04), paint)


# ---------------------------------------------------------------------------
# 根庭：石花槽、苔丘、活根与根椅
# ---------------------------------------------------------------------------

def root_planter(p, stone, copper, rng: random.Random, x0: float = -4.1, x1: float = -2.35, y0: float = -2.45, y1: float = -1.8):
    """门前左侧：石花槽（压顶石）里隆起的苔丘与活根；根系翻出槽沿落地，缠住槽前石椅两腿，并有两股沿墙爬上勒脚。"""
    cx, cy, w, d, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0.62
    for s in (-1, 1):
        box(p, (cx, cy + s * (d / 2 - 0.08), h / 2), (w, 0.16, h), stone, facet=False)
        box(p, (cx + s * (w / 2 - 0.08), cy, h / 2), (0.16, d - 0.32, h), stone, facet=False)
    hd.band(p, hd.outline_rect(w, d, (cx, cy)), [(-0.16, 0.0), (0.05, 0.0), (0.05, 0.08), (-0.16, 0.08)], stone, z=h)
    dk.mound(p, (cx, cy, h - 0.12), w / 2 - 0.12, d / 2 - 0.1, 0.42, copper, rng, segments=12, lumps=0.18)
    # 石椅：槽前，椅背即花槽。
    by = y0 - 0.42
    box(p, (cx, by, 0.44), (w - 0.1, 0.4, 0.09), stone, facet=False)
    legs = (cx - w / 2 + 0.3, cx + w / 2 - 0.3)
    for x in legs:
        box(p, (x, by, 0.2), (0.24, 0.32, 0.4), stone)
    roots = [
        [(cx - 0.4, cy, h + 0.15), (cx - 0.5, y0 + 0.05, h + 0.12), (cx - 0.55, y0 - 0.1, 0.35), (legs[0] + 0.1, by + 0.05, 0.05)],
        [(cx + 0.3, cy, h + 0.2), (cx + 0.35, y0, h + 0.1), (legs[1], y0 - 0.15, 0.3), (legs[1] + 0.2, by - 0.3, 0.04)],
        [(cx - 0.75, cy + 0.1, h + 0.05), (x0 - 0.05, cy, h + 0.05), (x0 - 0.2, cy - 0.3, 0.2), (x0 - 0.35, cy - 0.7, 0.03)],
        [(cx + 0.7, cy, h + 0.12), (x1 + 0.05, cy + 0.1, h), (x1 + 0.2, cy + 0.2, 0.25), (x1 + 0.3, y1 + 0.05, 0.04)],
        [(cx - 0.4, cy + 0.15, h + 0.2), (x0 + 0.25, y1 - 0.02, h + 0.4), (x0 + 0.15, y1 + 0.08, 1.4), (x0 + 0.35, y1 + 0.08, 2.3),
         (x0 + 0.2, y1 + 0.08, 2.9)],
        [(cx - 0.6, cy + 0.1, h + 0.2), (x0 + 0.4, y1 - 0.02, h + 0.5), (x0 + 0.42, y1 + 0.08, 1.2), (x0 + 0.25, y1 + 0.08, 1.9)],
    ]
    for k, ctrl in enumerate(roots):
        ft.root(p, ctrl, 0.075 if k < 4 else 0.06, 0.018, copper, samples=4, segments=5, rng=rng, knot=0.12)
    for x in legs:
        coil = [Vector((x + math.cos(a) * 0.19, by + math.sin(a) * 0.2, 0.04 + 0.32 * a / (3 * math.pi))) for a in
                (3 * math.pi * i / 14 for i in range(15))]
        ft.sweep(p, coil, [0.035 - 0.02 * i / 14 for i in range(15)], copper, 5)
