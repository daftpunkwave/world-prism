"""灰港城的城市肌理：24 块开局地块之外的成排住房、棚屋、后院、围栏与零星树木，让四条环街之间不再是空雪地。

核心职责：沿每条环街的内外两侧排房（正面朝街、退让 2.5 米，让开街灯），再沿放射街两侧各排两列（临街一列朝街、
          背后一列背靠背），填满地块与放射街之间的空当；越往外越稀、越破（核心区多层集合住宅与工坊，
          边环是单层棚屋、废屋与集装箱）；房后的后院放围栏、货堆、帐篷与针叶树；少量烟囱烟与门灯。
交互契约：build_city_fabric(stage) 在地块与街灯落位之后、放射街集市之前调用；返回各类计数。
约束与禁忌：只是表现，不写入 city.occupied（地块之外本来就不能规划）；避开地块（含退让）、放射街与已占位置；固定种子可复现。
"""

from __future__ import annotations

import math

import world_city as wc
from layout_common import RNG, Stage, footprint_record, model_footprint, smoke_at, yaw_facing

SITE = "grayharbor"
B = "buildings/"
VEG = "environments/grayharbor/vegetation/"

# (资产, 宽 X, 深 Z, 权重)：宽沿街、深垂直于街（正面 +Z 朝街）。
HOUSE_A1 = (B + "housing/bld.housing-a.t1.lod0.glb", 10.1, 7.9)
HOUSE_B1 = (B + "housing/bld.housing-b.t1.lod0.glb", 10.1, 7.8)
HOUSE_A2 = (B + "housing/bld.housing-a.t2.lod0.glb", 10.9, 7.9)
HOUSE_B2 = (B + "housing/bld.housing-b.t2.lod0.glb", 10.9, 7.8)
DENSE = (B + "housing-dense/bld.housing-dense.t1.lod0.glb", 14.7, 8.1)
WORKSHOP = (B + "workshop/bld.workshop.t1.lod0.glb", 15.6, 10.2)
SHED = (B + "farm-shed/farm-shed.glb", 10.0, 7.6)
RUIN_A = (B + "ruin-building-a/ruin-building-a.glb", 14.2, 11.5)
RUIN_B = (B + "ruin-building-b/ruin-building-b.glb", 14.4, 11.5)
CONTAINERS = (B + "container-stack/container-stack.glb", 16.7, 10.2)

# 每个环带（两条环街之间）的房型池与密度：核心区最密，边环稀疏且多废屋。
BANDS = [
    {"pool": [(DENSE, 3), (HOUSE_A2, 3), (HOUSE_B2, 3), (WORKSHOP, 1)], "density": 0.96, "gap": (2.0, 3.0)},
    {"pool": [(HOUSE_A2, 3), (HOUSE_B2, 3), (DENSE, 2), (HOUSE_A1, 2), (WORKSHOP, 1)], "density": 0.92, "gap": (2.0, 4.0)},
    {"pool": [(HOUSE_A1, 3), (HOUSE_B1, 3), (HOUSE_A2, 1), (SHED, 2), (WORKSHOP, 1)], "density": 0.86, "gap": (2.5, 5.0)},
    {"pool": [(HOUSE_A1, 2), (HOUSE_B1, 2), (SHED, 3), (RUIN_A, 1), (RUIN_B, 1), (CONTAINERS, 1)], "density": 0.72, "gap": (3.0, 7.0)},
]

YARD_PROPS = [
    ("props/trade/prop.trade.barrel-stack.a.glb", 2.4),
    ("props/life/prop.life.tent.a.glb", 2.8),
    ("props/life/prop.life.tent.b.glb", 2.8),
    ("props/industry/prop.industry.tool-cart.a.glb", 1.0),
    ("props/industry/prop.industry.generator.a.glb", 0.8),
    ("props/life/prop.life.fire-pit.a.glb", 1.0),
]
FENCE = "props/military/prop.military.palisade.a.glb"
CONIFERS = [VEG + "env.grayharbor.conifer.a.glb", VEG + "env.grayharbor.conifer.b.glb", VEG + "env.grayharbor.conifer.c.glb"]

SETBACK = 2.5
PLOT_MARGIN = 2.0
SPACING = 1.6

# 已落位房屋的有向矩形（中心、宽轴、深轴、半宽、半深），用分离轴测试避免房屋互相穿插。
_RECTS: list[tuple[float, float, tuple[float, float], tuple[float, float], float, float]] = []


def _axes_from_yaw(yaw: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """Godot 偏航 → Blender 平面上的宽轴与深轴（正面 +Z 即 Blender -Y）。"""
    heading = math.radians(yaw)
    return (math.cos(heading), math.sin(heading)), (math.sin(heading), -math.cos(heading))


def _overlaps(x: float, y: float, axis_w, axis_d, half_w: float, half_d: float) -> bool:
    for ox, oy, ow, od, ohw, ohd in _RECTS:
        dx, dy = ox - x, oy - y
        if dx * dx + dy * dy > (half_w + half_d + ohw + ohd) ** 2:
            continue
        separated = False
        for ax in (axis_w, axis_d, ow, od):
            distance = abs(dx * ax[0] + dy * ax[1])
            reach_a = half_w * abs(axis_w[0] * ax[0] + axis_w[1] * ax[1]) + half_d * abs(axis_d[0] * ax[0] + axis_d[1] * ax[1])
            reach_b = ohw * abs(ow[0] * ax[0] + ow[1] * ax[1]) + ohd * abs(od[0] * ax[0] + od[1] * ax[1])
            if distance > reach_a + reach_b:
                separated = True
                break
        if not separated:
            return True
    return False


def _place_house(stage: Stage, asset: str, x: float, y: float, yaw: float, width: float, depth: float) -> bool:
    """有向矩形不与已落位房屋相交（含 SPACING 间距）时落位并登记；返回是否落位。"""
    axis_w, axis_d = _axes_from_yaw(yaw)
    half_w, half_d = width / 2 + SPACING / 2, depth / 2 + SPACING / 2
    if _overlaps(x, y, axis_w, axis_d, half_w, half_d):
        return False
    stage.place(asset, x, y, yaw, SITE, min(width, depth) / 2 + 0.6, kind="building")
    stage.footprints.append(footprint_record(asset, x, y, yaw, (width, depth)))
    _RECTS.append((x, y, axis_w, axis_d, half_w, half_d))
    return True


def _pick(pool):
    """按权重抽一种房型；宽深优先取模型真实包围盒（模型重做后自动跟随），读不到时用表内估值。"""
    total = sum(weight for _, weight in pool)
    roll = RNG.uniform(0, total)
    chosen = pool[-1][0]
    for item, weight in pool:
        roll -= weight
        if roll <= 0:
            chosen = item
            break
    asset, width, depth = chosen
    real = model_footprint(asset)
    return (asset, *real) if real != (8.0, 8.0) else (asset, width, depth)


def _near_radial(x: float, y: float, clearance: float) -> bool:
    """点到任一放射街中心线的垂距是否小于 半宽 + clearance（只看街段所在的半径范围）。"""
    r = math.hypot(x, y)
    if r < wc.RING_STREETS[0][0] - 2.0 or r > wc.RING_STREETS[-1][0] + 12.0:
        return False
    angle = math.atan2(y, x)
    for radial in wc.RADIAL_ANGLES:
        delta = (angle - math.radians(radial) + math.pi) % (2 * math.pi) - math.pi
        if abs(delta) < math.pi / 2 and abs(r * math.sin(delta)) < wc.RADIAL_WIDTH / 2 + clearance:
            return True
    return False


def _touches_plot(a: float, r: float, width: float, depth: float) -> bool:
    """环街排房：房屋矩形（沿切向 width、沿径向 depth）的四角与中心是否落进任一地块（含退让）。"""
    radial = (math.cos(a), math.sin(a))
    tangent = (-math.sin(a), math.cos(a))
    return _rect_touches_plot(radial[0] * r, radial[1] * r, tangent, radial, width, depth)


def _rect_touches_plot(cx: float, cy: float, axis_w, axis_d, width: float, depth: float) -> bool:
    for du, dv in ((0, 0), (-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.5, 0.5), (0, -0.5), (0, 0.5), (-0.5, 0), (0.5, 0)):
        x = cx + axis_w[0] * du * width + axis_d[0] * dv * depth
        y = cy + axis_w[1] * du * width + axis_d[1] * dv * depth
        if wc.inside_plot(x, y, PLOT_MARGIN):
            return True
    return False


def _free(stage: Stage, x: float, y: float, radius: float) -> bool:
    for ox, oy, r in stage.occupied:
        if abs(x - ox) < r + radius and abs(y - oy) < r + radius and math.hypot(x - ox, y - oy) < r + radius:
            return False
    return True


def _row(stage: Stage, band: dict, street_radius: float, street_width: float, outward: bool, counts: dict):
    """沿一条环街的一侧排房：outward=False 为环街外侧、正面朝内（朝炉）；outward=True 为下一条环街内侧、正面朝外。"""
    front = street_radius + (street_width / 2 + SETBACK) * (-1 if outward else 1)
    circumference = 2 * math.pi * front
    s = RNG.uniform(0.0, 8.0)
    while s < circumference:
        asset, width, depth = _pick(band["pool"])
        gap = RNG.uniform(*band["gap"])
        center = s + width / 2
        s += width + gap
        if RNG.random() > band["density"]:
            continue
        a = center / front
        r = front + (-depth / 2 if outward else depth / 2)
        x, y = math.cos(a) * r, math.sin(a) * r
        half = max(width, depth) / 2
        if _touches_plot(a, r, width, depth) or _near_radial(x, y, width / 2 + 1.5) or not _free(stage, x, y, min(width, depth) / 2):
            continue
        yaw = (yaw_facing(x, y, 2 * x, 2 * y) if outward else yaw_facing(x, y, 0.0, 0.0)) + RNG.uniform(-1.5, 1.5)
        if not _place_house(stage, asset, x, y, yaw, width, depth):
            continue
        counts["buildings"] += 1
        house = "housing" in asset
        # 门灯与烟囱：只给一部分住房，控制灯光与粒子预算。
        if house and counts["smoke"] < 26 and RNG.random() < 0.14:
            smoke_at(stage, "chimney-smoke", asset, x, y, yaw, 8.5 if "t2" in asset or "dense" in asset else 6.5, SITE)
            counts["smoke"] += 1
        if house and counts["lights"] < 22 and RNG.random() < 0.1:
            fx, fy = math.cos(a) * (front + (1.0 if outward else -1.0) * 0.6), math.sin(a) * (front + (1.0 if outward else -1.0) * 0.6)
            stage.light("flicker", fx, fy, 2.6, SITE)
            counts["lights"] += 1
        _yard(stage, a, r, depth, outward, width, counts)


def _yard(stage: Stage, a: float, r: float, depth: float, outward: bool, width: float, counts: dict):
    """房后的后院：围栏、货堆或帐篷、针叶树（都不占位，可以与其他后院相邻）。"""
    back = r + (depth / 2 + RNG.uniform(2.5, 5.5)) * (-1 if outward else 1)
    tangent = (-math.sin(a), math.cos(a))
    bx, by = math.cos(a) * back, math.sin(a) * back
    if wc.inside_plot(bx, by, 1.0) or _near_radial(bx, by, 2.0):
        return
    roll = RNG.random()
    if roll < 0.3:
        yaw = math.degrees(math.atan2(tangent[0], -tangent[1]))
        stage.place(FENCE, bx, by, yaw, SITE, 1.0, "none", 0.0, False, "prop")
        counts["fences"] += 1
    elif roll < 0.62:
        asset, radius = RNG.choice(YARD_PROPS)
        ox = bx + tangent[0] * RNG.uniform(-width / 3, width / 3)
        oy = by + tangent[1] * RNG.uniform(-width / 3, width / 3)
        stage.prop(asset, ox, oy, RNG.uniform(0, 360), SITE, radius)
        counts["props"] += 1
    if RNG.random() < 0.45:
        tx = bx + tangent[0] * RNG.uniform(-width / 2, width / 2)
        ty = by + tangent[1] * RNG.uniform(-width / 2, width / 2)
        if not wc.inside_plot(tx, ty, 1.0):
            stage.scatter(RNG.choice(CONIFERS), tx, ty, RNG.uniform(0, 360), RNG.uniform(0.55, 0.95), 0.1)
            counts["trees"] += 1


def _radial_columns(stage: Stage, band_index: int, band: dict, counts: dict):
    """沿放射街两侧各排两列：临街一列正面朝街，背后隔一个窄院再排一列背靠背；房宽沿街（径向）。"""
    inner_radius, inner_width = wc.RING_STREETS[band_index]
    outer_radius, outer_width = wc.RING_STREETS[band_index + 1]
    r_start = inner_radius + inner_width / 2 + SETBACK
    r_end = outer_radius - outer_width / 2 - SETBACK
    for radial in wc.RADIAL_ANGLES:
        a = math.radians(radial)
        along = (math.cos(a), math.sin(a))
        for side in (-1, 1):
            perp = (-math.sin(a) * side, math.cos(a) * side)
            for column in (0, 1):
                s = r_start + RNG.uniform(0.0, 3.0)
                offset = wc.RADIAL_WIDTH / 2 + SETBACK
                while s < r_end:
                    asset, width, depth = _pick(band["pool"])
                    gap = RNG.uniform(*band["gap"])
                    center = s + width / 2
                    s += width + gap
                    if center + width / 2 > r_end or RNG.random() > band["density"]:
                        continue
                    o = offset + depth / 2 + (0.0 if column == 0 else depth + RNG.uniform(4.0, 7.0))
                    x = along[0] * center + perp[0] * o
                    y = along[1] * center + perp[1] * o
                    if _rect_touches_plot(x, y, along, perp, width, depth) or not _free(stage, x, y, min(width, depth) / 2):
                        continue
                    # 临街一列朝放射街；背后一列背对它（朝向后院另一侧）。
                    sign = -1 if column == 0 else 1
                    yaw = yaw_facing(x, y, x + perp[0] * sign, y + perp[1] * sign) + RNG.uniform(-1.5, 1.5)
                    if not _place_house(stage, asset, x, y, yaw, width, depth):
                        continue
                    counts["buildings"] += 1
                    if "housing" in asset and counts["smoke"] < 26 and RNG.random() < 0.12:
                        smoke_at(stage, "chimney-smoke", asset, x, y, yaw, 8.5 if "t2" in asset or "dense" in asset else 6.5, SITE)
                        counts["smoke"] += 1
                    if column == 1 and RNG.random() < 0.4:
                        tx = x + perp[0] * (depth / 2 + 3.0) + along[0] * RNG.uniform(-width / 2, width / 2)
                        ty = y + perp[1] * (depth / 2 + 3.0) + along[1] * RNG.uniform(-width / 2, width / 2)
                        if not wc.inside_plot(tx, ty, 1.0):
                            stage.scatter(RNG.choice(CONIFERS), tx, ty, RNG.uniform(0, 360), RNG.uniform(0.55, 0.95), 0.1)
                            counts["trees"] += 1


def _scatter_fill(stage: Stage, band_index: int, band: dict, attempts: int, counts: dict):
    """补空：在环带内随机取点，房屋正面朝最近的街（环街或放射街），只放在离街不远的空当里，避免出现孤零零的空地。"""
    inner_radius, inner_width = wc.RING_STREETS[band_index]
    outer_radius, outer_width = wc.RING_STREETS[band_index + 1]
    lo = inner_radius + inner_width / 2 + SETBACK + 4.0
    hi = outer_radius - outer_width / 2 - SETBACK - 4.0
    for _ in range(attempts):
        r = RNG.uniform(lo, hi)
        a = RNG.uniform(0.0, 2 * math.pi)
        x, y = math.cos(a) * r, math.sin(a) * r
        asset, width, depth = _pick(band["pool"])
        # 最近的街：内环街、外环街或最近的放射街；房屋正面朝它。
        candidates = [(r - inner_radius, (0.0, 0.0)), (outer_radius - r, (2 * x, 2 * y))]
        for radial in wc.RADIAL_ANGLES:
            ra = math.radians(radial)
            delta = (a - ra + math.pi) % (2 * math.pi) - math.pi
            if abs(delta) < math.pi / 2:
                foot = (math.cos(ra) * r * math.cos(delta), math.sin(ra) * r * math.cos(delta))
                candidates.append((abs(r * math.sin(delta)), foot))
        _, target = min(candidates, key=lambda item: item[0])
        yaw = yaw_facing(x, y, target[0], target[1]) + RNG.uniform(-3, 3)
        axis_w, axis_d = _axes_from_yaw(yaw)
        if _rect_touches_plot(x, y, axis_w, axis_d, width + 2.0, depth + 2.0):
            continue
        if stage.route_distance(x, y) < max(width, depth) / 2 + 1.0 or _near_radial(x, y, max(width, depth) / 2 + 1.0):
            continue
        if not _free(stage, x, y, min(width, depth) / 2) or not _place_house(stage, asset, x, y, yaw, width, depth):
            continue
        counts["buildings"] += 1
        counts["fill"] += 1


def build_city_fabric(stage: Stage) -> dict:
    _RECTS.clear()
    counts = {"buildings": 0, "fill": 0, "fences": 0, "props": 0, "trees": 0, "smoke": 0, "lights": 0}
    for index, band in enumerate(BANDS):
        inner_radius, inner_width = wc.RING_STREETS[index]
        outer_radius, outer_width = wc.RING_STREETS[index + 1]
        _row(stage, band, inner_radius, inner_width, False, counts)
        _row(stage, band, outer_radius, outer_width, True, counts)
    for index, band in enumerate(BANDS):
        _radial_columns(stage, index, band, counts)
    for index, band in enumerate(BANDS):
        _scatter_fill(stage, index, band, (200, 500, 800, 1000)[index], counts)
    return counts
