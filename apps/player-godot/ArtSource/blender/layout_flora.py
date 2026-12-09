"""根庭（暖谷）领地布局：苔庭环岛、深根井温泉台地与暖谷植被。

核心职责：苔庭——中央岛上的大根厅（园护会），五座藤桥跨内外两道环水，中环陆地上一圈根室、菌棚、粮仓、园圃与幼体池，
          外圈小池塘与芦苇睡莲；深根井——井台居中，温泉池间布置根室与幼体池；两地之间的小径沿途有发光路灯；
          暖谷内铺满芦苇、睡莲、蕨、苔垫、树蕨与气根榕（MultiMesh 散布），菌光点光与孢子特效。
交互契约：build_flora(stage) 原地写入 stage；岸线、水位与藤桥方位取自 world_biomes（藤桥沿跨度方向摆放、桥面高度按模型约定写入步行网）；
          资产键见 frontier_hd_catalog_flora_*；植被见 build_vegetation_warmvale.py。
约束与禁忌：根庭的建筑是活的：不放人类道具与灯柱；光只来自菌光；外域据点只是表现，不推导任何关系或结果。
"""

from __future__ import annotations

import math

import world_biomes as wb
import world_layout as wl
from layout_common import RNG, Stage, ground, socket_world, yaw_facing
from layout_frontier_common import CampGraph, asset_path, place_asset, scatter_ring

PEOPLE = ["crowd-flora-keeper-a", "crowd-flora-keeper-b", "crowd-flora-elder-c", "crowd-flora-youth-d"]
GRUB = "crowd-flora-grub-a"
POOL = PEOPLE * 3 + [GRUB]
FACTION = "species-flora"
VEG = "environments/grayharbor/vegetation/env.warmvale."
DECK = lambda x: 0.35 + 2.0 * (1.0 - (x / 10.5) ** 2)  # noqa: E731  藤桥桥面中心线高度（模型约定）


def polar(cx: float, cy: float, radius: float, bearing: float) -> tuple[float, float]:
    a = math.radians(bearing)
    return cx + math.cos(a) * radius, cy + math.sin(a) * radius


def bridge(stage: Stage, g: CampGraph, site: dict, ground_z: float) -> tuple[int, int]:
    """一座藤桥：模型跨度方向（本地 X）沿径向；步行边按桥面剖面写入绝对高度。返回两端节点。"""
    cx, cy = site["center"]
    # Godot 偏航 yaw 让本地 +X 指向 Blender 平面方位角 bearing：yaw = bearing（度；见 layout_common.socket_world 的换算）。
    yaw = site["angle"]
    stage.place(asset_path("flora-root-bridge"), cx, cy, yaw, None, 2.5, "none", 0.0, False, "landmark")
    glow = socket_world(asset_path("flora-root-bridge"), "socket.glow.0", cx, cy, yaw)
    if glow is not None:
        stage.light("bio-glow", glow[0], glow[1], ground_z - ground(glow[0], glow[1]) + glow[2], None)
    a = math.radians(site["angle"])
    deck = []
    for k in range(-10, 11):
        x = k * 1.05
        deck.append((cx + math.cos(a) * x, cy + math.sin(a) * x, ground_z + DECK(x)))
    start = g.node((cx - math.cos(a) * 12.5, cy - math.sin(a) * 12.5))
    end = g.node((cx + math.cos(a) * 12.5, cy + math.sin(a) * 12.5))
    g.link(start, end, deck)
    return start, end


def lagoon_plants(stage: Stage, cx: float, cy: float, r0: float, r1: float, water: float, scale: float = 1.0):
    """水生与岸生植被：浅水里的睡莲、芦苇与根膝，岸上的蕨、苔垫与发光菌簇。"""
    n = lambda k: max(1, int(k * scale))  # noqa: E731；局部参数化采样，不引入全局状态
    scatter_ring(stage, VEG + "gc-lily.a.glb", cx, cy, r0, r1, n(70), (0.7, 1.5), 0.3, 0.0, water, True)
    scatter_ring(stage, VEG + "gc-reeds.a.glb", cx, cy, r0, r1, n(60), (0.8, 1.3), 0.3, 0.0, water + 0.55, True)
    scatter_ring(stage, VEG + "gc-reeds.b.glb", cx, cy, r0, r1, n(40), (0.8, 1.2), 0.3, 0.0, water + 0.55, True)
    scatter_ring(stage, VEG + "gc-root-knee.a.glb", cx, cy, r0, r1, n(30), (0.8, 1.3), 0.3, 0.0, water + 0.3, True)


def bank_plants(stage: Stage, cx: float, cy: float, r0: float, r1: float, water: float, scale: float = 1.0):
    n = lambda k: max(1, int(k * scale))  # noqa: E731；局部参数化采样，不引入全局状态
    scatter_ring(stage, VEG + "gc-fern.a.glb", cx, cy, r0, r1, n(90), (0.8, 1.4), 1.0, 0.05, water)
    scatter_ring(stage, VEG + "gc-fern.b.glb", cx, cy, r0, r1, n(60), (0.8, 1.3), 1.0, 0.05, water)
    scatter_ring(stage, VEG + "gc-moss.a.glb", cx, cy, r0, r1, n(120), (0.8, 1.8), 0.8, 0.05, water)
    scatter_ring(stage, VEG + "gc-glowcap.a.glb", cx, cy, r0, r1, n(26), (0.8, 1.3), 0.8, 0.05, water)
    scatter_ring(stage, VEG + "tree-fern.a.glb", cx, cy, r0, r1, n(22), (0.8, 1.25), 2.5, 0.1, water)
    scatter_ring(stage, VEG + "root-tree.b.glb", cx, cy, r0, r1, n(9), (0.85, 1.2), 4.5, 0.1, water)
    scatter_ring(stage, VEG + "root-tree.a.glb", cx, cy, r0, r1, n(5), (0.85, 1.15), 6.0, 0.1, water)


def glow_posts(stage: Stage, points, every: int = 3):
    for k, (x, y) in enumerate(points):
        if k % every == 0 and not stage.blocked(x, y, 0.6, 0.5):
            stage.place(asset_path("flora-glow-post"), x, y, RNG.uniform(0, 360), None, 0.6, "none", 0.0, False, "prop")
            if k % (every * 2) == 0:
                stage.light("bio-glow", x, y, 2.6, None)


def build_moss_court(stage: Stage):
    """苔庭：中央岛（大根厅）→ 内环水 → 中环陆地（根室、菌棚、粮仓、园圃、幼体池）→ 外环水（三道陆桥）→ 外岸小池塘。"""
    cx, cy = wb.MOSS_CENTER
    ground_z = wb.MOSS_GROUND
    water = wb.MOSS_WATER
    g = CampGraph()
    # 岛上：根厅门廊前的小环。
    g.ring(cx, cy, 16.5, 8, 22.5)
    # 中环陆地：两道环路（内岸 44 米、外岸 70 米）与辐条。
    g.ring(cx, cy, 44.0, 16, 0.0)
    g.ring(cx, cy, 70.0, 18, 10.0)
    for bearing in range(0, 360, 45):
        g.link(g.nearest(*polar(cx, cy, 44.0, bearing)), g.nearest(*polar(cx, cy, 70.0, bearing)))
    # 外岸环（外环水道以外）。
    g.ring(cx, cy, 102.0, 20, 4.0)
    for site in wb.bridge_sites():
        # 先找两岸环路上的接驳点，再建桥端节点（桥端正好落在环路半径上，后建的话 nearest 会找到桥端自己）。
        r_in, r_out = (16.5, 44.0) if site["ring"] == "inner" else (70.0, 102.0)
        near_in = g.nearest(*polar(cx, cy, r_in, site["angle"]))
        near_out = g.nearest(*polar(cx, cy, r_out, site["angle"]))
        start, end = bridge(stage, g, site, ground_z)
        g.link(near_in, start)
        g.link(end, near_out)
    for bearing in wb.CAUSEWAYS:
        g.link(g.nearest(*polar(cx, cy, 70.0, bearing)), g.nearest(*polar(cx, cy, 102.0, bearing)))
    for bearing in (208.1, 299.7):
        g.branch(polar(cx, cy, 102.0, bearing), polar(cx, cy, 128.0, bearing))

    # 中央根厅：入口朝向果园来路（208°）一侧的内环桥。
    hx, hy = cx, cy
    door_bearing = 208.0
    door_x, door_y = polar(cx, cy, 20.0, door_bearing)
    place_asset(stage, g, "flora-great-root", hx, hy, yaw_facing(hx, hy, door_x, door_y), 15.0, kind="landmark", glow_light="bio-glow")
    # 中环：根室成簇、菌棚、粮仓、园圃、幼体池（避开藤桥与陆桥方位）。
    bridges = list(wb.INNER_BRIDGES) + list(wb.OUTER_BRIDGES) + list(wb.CAUSEWAYS)

    def clear(bearing, width=13.0):
        return all(abs((bearing - b + 180.0) % 360.0 - 180.0) > width for b in bridges)

    plan = [(57.0, "flora-root-chamber", 6.2), (57.0, "flora-root-chamber-b", 5.0), (57.0, "flora-fungus-canopy", 6.5),
            (57.0, "flora-nursery-pool", 7.0), (57.0, "flora-root-granary", 7.0), (57.0, "flora-garden-bed", 7.0)]
    bearing = 12.0
    k = 0
    while bearing < 372.0:
        b = bearing % 360.0
        if clear(b):
            key = ["flora-root-chamber", "flora-root-chamber-b", "flora-root-chamber", "flora-fungus-canopy", "flora-nursery-pool",
                   "flora-root-chamber-b", "flora-garden-bed", "flora-root-granary"][k % 8]
            size = {p[1]: p[2] for p in plan}[key]
            x, y = polar(cx, cy, 57.0 + RNG.uniform(-2.0, 2.0), b)
            if not stage.blocked(x, y, size, 1.0) and ground(x, y) > water + 0.4:
                place_asset(stage, g, key, x, y, yaw_facing(x, y, cx, cy), size, glow_light="bio-glow")
                k += 1
        bearing += 21.0
    # 外岸：成片园圃与根室（新苗地），小池塘旁的幼体池。
    for bearing in (40.0, 90.0, 160.0, 250.0, 330.0):
        x, y = polar(cx, cy, 116.0, bearing + RNG.uniform(-5, 5))
        key = "flora-garden-bed" if bearing in (40.0, 160.0, 330.0) else "flora-root-chamber"
        if not stage.blocked(x, y, 7.0, 1.5) and ground(x, y) > water + 0.4:
            g.branch(polar(cx, cy, 102.0, bearing), polar(cx, cy, 109.0, bearing))
            place_asset(stage, g, key, x, y, yaw_facing(x, y, cx, cy), 7.0, glow_light="bio-glow")
    glow_posts(stage, [polar(cx, cy, 44.0, b) for b in range(0, 360, 15)], 2)
    glow_posts(stage, [polar(cx, cy, 102.0, b) for b in range(0, 360, 12)], 3)
    for k in range(9):
        stage.effect("root-spores", *polar(cx, cy, 57.0, 40.0 * k + 15.0), 0.6, None)
    # 植被：岛岸、内外环水、中环陆地、外岸。
    lagoon_plants(stage, cx, cy, 18.0, 46.0, water, 1.0)
    lagoon_plants(stage, cx, cy, 64.0, 112.0, water, 1.3)
    bank_plants(stage, cx, cy, 44.0, 72.0, water, 1.0)
    bank_plants(stage, cx, cy, 104.0, 190.0, water, 2.2)
    g.emit(stage, "moss-court", POOL, 30, 1.0, FACTION)


def build_deep_well(stage: Stage):
    """深根井：井台居中（竖井、根笼、温泉梯池），周围温泉池间是根室与幼体池。"""
    cx, cy = wb.DEEP_CENTER
    water = wb.DEEP_WATER
    g = CampGraph()
    g.ring(cx, cy, 16.5, 8, 0.0)
    g.ring(cx, cy, 30.0, 12, 15.0)
    for bearing in (0.0, 90.0, 180.0, 270.0):
        g.link(g.nearest(*polar(cx, cy, 16.5, bearing)), g.nearest(*polar(cx, cy, 30.0, bearing)))
    g.branch(polar(cx, cy, 30.0, 94.1), polar(cx, cy, 64.0, 94.1))
    place_asset(stage, g, "flora-deep-well", cx, cy, yaw_facing(cx, cy, *polar(cx, cy, 10.0, 94.1)), 12.0, kind="landmark",
                glow_light="bio-glow")
    stage.light("moss-glow", cx, cy, 2.0, None)
    for bearing, key in ((130.0, "flora-nursery-pool"), (250.0, "flora-nursery-pool"), (55.0, "flora-root-chamber"),
                         (195.0, "flora-root-chamber-b"), (320.0, "flora-fungus-canopy"), (285.0, "flora-root-granary"),
                         (5.0, "flora-garden-bed"), (95.0, "flora-root-chamber-b"), (230.0, "flora-garden-bed")):
        x, y = polar(cx, cy, 30.0 + RNG.uniform(-2.0, 3.0), bearing)
        if not stage.blocked(x, y, 6.0, 1.0):
            place_asset(stage, g, key, x, y, yaw_facing(x, y, cx, cy), 6.5, glow_light="bio-glow")
    # 外圈：一圈根室与园圃（幼体保育地的园护住在这里）。
    for bearing in (20.0, 75.0, 150.0, 205.0, 265.0, 335.0):
        x, y = polar(cx, cy, 58.0 + RNG.uniform(-3.0, 3.0), bearing)
        key = "flora-garden-bed" if bearing in (75.0, 205.0, 335.0) else "flora-root-chamber"
        if not stage.blocked(x, y, 6.5, 1.0) and ground(x, y) > water + 0.4:
            g.branch(polar(cx, cy, 30.0, bearing), polar(cx, cy, 50.0, bearing))
            place_asset(stage, g, key, x, y, yaw_facing(x, y, cx, cy), 6.5, glow_light="bio-glow")
    glow_posts(stage, [polar(cx, cy, 30.0, b) for b in range(0, 360, 20)], 2)
    for k in range(4):
        stage.effect("root-spores", *polar(cx, cy, 24.0, 90.0 * k + 45.0), 0.5, None)
    lagoon_plants(stage, cx, cy, 30.0, 70.0, water, 1.2)
    # 井台周围是保育地：近处更密（苔垫、蕨、发光菌簇与树蕨围着温泉池），远处是成片的气根榕林。
    bank_plants(stage, cx, cy, 14.0, 70.0, water, 1.6)
    bank_plants(stage, cx, cy, 70.0, 155.0, water, 1.8)
    g.emit(stage, "deeproot-well", POOL, 18, 1.0, FACTION)


def valley_trail(stage: Stage):
    """苔庭—深根井小径：沿途发光路灯，路两侧暖谷植被；一列园护在两地间来回。"""
    line = wl.trail_polyline("r-ty-sg", 3.0)
    posts = []
    for k, (x, y) in enumerate(line[::6]):
        if k + 1 < len(line[::6]):
            nx, ny = line[::6][k + 1]
            dx, dy = nx - x, ny - y
            length = math.hypot(dx, dy) or 1.0
            side = 3.0 if k % 2 == 0 else -3.0
            posts.append((x - dy / length * side, y + dx / length * side))
    glow_posts(stage, posts, 2)
    trimmed = [p for p in line if math.hypot(p[0] - wb.MOSS_CENTER[0], p[1] - wb.MOSS_CENTER[1]) > 128.0
               and math.hypot(p[0] - wb.DEEP_CENTER[0], p[1] - wb.DEEP_CENTER[1]) > 64.0]
    if len(trimmed) >= 4:
        g = CampGraph()
        g.link(g.node(trimmed[0]), g.node(trimmed[-1]), trimmed[1:-1])
        g.emit(stage, "trail-r-ty-sg", PEOPLE, 0, 0.0, FACTION,
               [{"members": ["crowd-flora-elder-c", "crowd-flora-keeper-a", "crowd-flora-youth-d"], "count": 1, "spacing": 2.6}])


def build_flora(stage: Stage):
    build_moss_court(stage)
    build_deep_well(stage)
    valley_trail(stage)
