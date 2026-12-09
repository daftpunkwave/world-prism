"""巡裔（风隙牧道）领地布局：风隙营地、长尾洼地、灰角渡口，以及三条牧道上的驮队。

核心职责：风隙营地——岩壁下的岩洞居所与岩棚、中央议事场、一圈半地下石屋、背风开口的干石墙与骨门、
          营地外三处氏族帐群（家帐、窝棚、晾肉架、火塘）、兽栏与路标；长尾洼地——冬营：岩洞、岩棚、石屋、帐群、伤兵火塘；
          灰角渡口——渡口栈台、帐篷、兽栏；每处一张步行网（环路、辐条、活动点），牧道上各走一支驮队。
交互契约：build_fauna(stage) 原地写入 stage；资产键见 frontier_hd_catalog_fauna_*；岩壁位置取自 world_biomes.ESCARPMENTS
          （岩洞背靠岩壁、洞口朝向营地中心）；盛行风自西向东，石屋与帐篷的迎风面（模型 −X）朝西、门朝东南。
约束与禁忌：巡裔不建城：不放人类道具与灯柱，只有火光；外域据点只是表现，不推导关系、通行或贸易结果。
"""

from __future__ import annotations

import math

import world_biomes as wb
import world_layout as wl
from layout_common import RNG, Stage, ground, socket_world, yaw_facing
from layout_frontier_common import CampGraph, asset_path, gather_ring, place_asset, scatter_ring

PEOPLE = ["crowd-fauna-herder-a", "crowd-fauna-guide-b", "crowd-fauna-elder-c", "crowd-fauna-youth-d"]
BEASTS = ["crowd-fauna-beast-a", "crowd-fauna-beast-b"]
# 散人权重：人三份、驮兽一份。
POOL = PEOPLE * 3 + BEASTS
CARAVAN = {"members": ["crowd-fauna-guide-b", "crowd-fauna-beast-a", "crowd-fauna-beast-a", "crowd-fauna-herder-a"], "count": 1, "spacing": 3.4}
HERD = {"members": ["crowd-fauna-herder-a", "crowd-fauna-beast-b", "crowd-fauna-youth-d"], "count": 1, "spacing": 3.0}
FACTION = "species-fauna"
VEG = "environments/grayharbor/vegetation/"


def polar(cx: float, cy: float, radius: float, bearing: float) -> tuple[float, float]:
    a = math.radians(bearing)
    return cx + math.cos(a) * radius, cy + math.sin(a) * radius


def windward_yaw(jitter: float = 12.0) -> float:
    """模型 −X 朝西（迎风）、门朝东南：偏航 0 附近随机。"""
    return RNG.uniform(-jitter, jitter)


def hub(graph: CampGraph, x: float, y: float) -> int:
    """在 (x, y) 处建一个步行节点并接到现有网上最近的步行节点（先找接驳点再建节点，避免自环）。"""
    attach = graph.nearest(x, y)
    node = graph.node((x, y))
    graph.link(attach, node)
    return node


def fire_pit(stage: Stage, graph: CampGraph, x: float, y: float, light: bool):
    """火塘：火边先有一个步行节点（围火的人从这里走到各自站位），再挂两处交谈点。"""
    hub(graph, x + 3.6, y)
    stage.prop("props/life/prop.life.fire-pit.a.glb", x, y, RNG.uniform(0, 360), None, 1.4, True)
    stage.effect("campfire", x, y, 0.3, None)
    if light:
        stage.light("campfire", x, y, 1.2, None)
    gather_ring(graph, x, y, 2.4, 2)


def wall_arc(stage: Stage, cx: float, cy: float, radius: float, start: float, end: float, gates: list[float]):
    """干石墙：沿圆弧每 8.2 米一段（模型 X 沿切线、外侧 −Y 朝外），在 gates 方位留出缺口。"""
    step = math.degrees(8.2 / radius)
    bearing = start
    while bearing <= end:
        if all(abs((bearing - g + 180.0) % 360.0 - 180.0) > 7.0 for g in gates):
            x, y = polar(cx, cy, radius, bearing)
            stage.place(asset_path("fauna-stone-wall"), x, y, bearing + 90.0, None, 3.5, "box", 0.0, True, "prop")
        bearing += step


def gate(stage: Stage, cx: float, cy: float, radius: float, bearing: float):
    x, y = polar(cx, cy, radius, bearing)
    stage.place(asset_path("fauna-gate"), x, y, bearing + 90.0, None, 1.0, "none", 0.0, False, "prop")
    for side in (-1, 1):
        px, py = polar(cx, cy, radius + 4.0, bearing + side * math.degrees(4.2 / radius))
        stage.place(asset_path("fauna-route-pole"), px, py, RNG.uniform(0, 360), None, 0.8, "none", 0.0, True, "prop")


def trail_poles(stage: Stage, trail_id: str, every: float = 34.0, skip_ends: float = 60.0):
    line = wl.trail_polyline(trail_id, 2.0)
    run = 0.0
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        run += math.hypot(x1 - x0, y1 - y0)
        if run >= every:
            run = 0.0
            near_site = any(math.hypot(x1 - s["center"][0], y1 - s["center"][1]) < s["radius"] + skip_ends * 0.3 for s in wl.ALL_SITES.values())
            side = 3.2 if RNG.random() < 0.5 else -3.2
            nx, ny = -(y1 - y0), (x1 - x0)
            length = math.hypot(nx, ny) or 1.0
            px, py = x1 + nx / length * side, y1 + ny / length * side
            if not near_site and not stage.blocked(px, py, 0.6, 1.0):
                stage.place(asset_path("fauna-route-pole"), px, py, RNG.uniform(0, 360), None, 0.8, "none", 0.0, False, "prop")


def tent_cluster(stage: Stage, graph: CampGraph, x: float, y: float, families: int, light: bool, link_from: tuple[float, float]):
    """氏族帐群：几顶家帐、一间窝棚（带火）、一副晾肉架；帐群中心是交谈的火塘。link_from 为营地步行网上的接驳点位置。"""
    center = graph.node((x + 3.6, y))
    graph.link(graph.nearest(*link_from), center)
    for k in range(families):
        a = 2 * math.pi * k / families + RNG.uniform(-0.3, 0.3)
        tx, ty = x + math.cos(a) * 8.5, y + math.sin(a) * 8.5
        if not stage.blocked(tx, ty, 3.6, 2.0):
            place_asset(stage, graph, "fauna-hide-tent", tx, ty, windward_yaw(18.0), 3.8)
    lx, ly = x + RNG.uniform(-2.0, 2.0), y - 9.0
    if not stage.blocked(lx, ly, 2.6, 2.0):
        place_asset(stage, graph, "fauna-hide-tent-b", lx, ly, windward_yaw(25.0), 2.6, fire_light=light)
    rx, ry = x + 10.5, y + RNG.uniform(-3.0, 3.0)
    if not stage.blocked(rx, ry, 4.2, 2.0):
        place_asset(stage, graph, "fauna-drying-rack", rx, ry, RNG.uniform(-20, 20), 4.2, fire_light=False)
    fire_pit(stage, graph, x, y, False)


def outcrop_scatter(stage: Stage, cx: float, cy: float, r0: float, r1: float, count: int):
    scatter_ring(stage, VEG + "env.grayharbor.boulder.a.glb", cx, cy, r0, r1, count, (0.7, 2.2), 1.5, 0.2)
    scatter_ring(stage, VEG + "env.grayharbor.shrub.a.glb", cx, cy, r0, r1, count, (0.6, 1.2), 1.0, 0.0)


def build_fengxi(stage: Stage):
    """风隙营地：三氏族会合点。岩壁在西北（ESCARPMENTS），议事场居中，石屋成环，帐群与兽栏在墙外。"""
    cx, cy = wl.OUTER_SITES["fengxi-camp"]["center"]
    cliff = wb.ESCARPMENTS["fengxi-camp"][2]
    gates = [335.2, 69.4, 249.4]
    g = CampGraph()
    # 议事场内圈与两处入口（东、南），中圈、村环、墙外环。
    g.ring(cx, cy, 8.0, 6, 15.0)
    east = g.branch((cx + 8.0, cy), (cx + 14.5, cy))
    south = g.branch((cx, cy - 8.0), (cx, cy - 14.5))
    g.ring(cx, cy, 24.0, 10, 0.0)
    g.link(east, g.nearest(cx + 24.0, cy))
    g.link(south, g.nearest(cx, cy - 24.0))
    g.ring(cx, cy, 47.0, 14, 5.0)
    for bearing in (60.0, 170.0, 250.0, 330.0):
        g.link(g.nearest(*polar(cx, cy, 24.0, bearing)), g.nearest(*polar(cx, cy, 47.0, bearing)))
    # 墙外环（避开岩壁扇区）：门外节点与各帐群相连。
    outside = [b for b in range(210, 480, 18)]
    outer_nodes = [g.node(polar(cx, cy, 68.0, b)) for b in outside]
    for a, b in zip(outer_nodes, outer_nodes[1:]):
        g.link(a, b)
    for bearing in gates:
        outer_near = g.nearest(*polar(cx, cy, 68.0, bearing))
        node = g.branch(polar(cx, cy, 47.0, bearing), polar(cx, cy, 56.0, bearing))
        g.link(node, outer_near)
        trail = g.node(polar(cx, cy, 92.0, bearing))
        g.link(outer_near, trail)
    # 岩壁一侧：村环向岩洞与岩棚门前伸出辐条。
    for bearing, r_front in ((cliff - 22.0, 70.0), (cliff, 64.0), (cliff + 22.0, 70.0)):
        g.branch(polar(cx, cy, 47.0, bearing), polar(cx, cy, r_front, bearing))

    place_asset(stage, g, "fauna-council-ring", cx, cy, 0.0, 13.5, kind="landmark", collision="none")
    # 岩洞居所与岩棚背靠岩壁（岩壁坡脚在 84 米处；模型背面离中心 7–9 米），洞口朝营地中心。
    for bearing, radius, key, size in ((cliff, 78.5, "fauna-cave-dwelling", 17.0), (cliff - 22.0, 81.0, "fauna-rock-shelter", 8.0),
                                       (cliff + 22.0, 81.0, "fauna-rock-shelter", 8.0)):
        x, y = polar(cx, cy, radius, bearing)
        place_asset(stage, g, key, x, y, yaw_facing(x, y, cx, cy), size, kind="landmark", fire_light=key == "fauna-cave-dwelling")
    # 半地下石屋两圈：内圈 8 座、外圈 6 座（避开岩壁扇区与门道）。
    for bearing in (15.0, 45.0, 90.0, 115.0, 212.0, 285.0, 310.0, 355.0):
        x, y = polar(cx, cy, 34.0, bearing + RNG.uniform(-3.0, 3.0))
        place_asset(stage, g, "fauna-stone-hut", x, y, windward_yaw(), 5.6)
    for bearing in (30.0, 100.0, 200.0, 228.0, 270.0, 300.0):
        x, y = polar(cx, cy, 45.5, bearing + RNG.uniform(-3.0, 3.0))
        if not stage.blocked(x, y, 5.4, 1.0):
            place_asset(stage, g, "fauna-stone-hut", x, y, windward_yaw(), 5.6)
    for bearing, light in ((65.0, True), (258.0, True), (330.0, False)):
        fire_pit(stage, g, *polar(cx, cy, 25.0, bearing), light=light)
    # 墙内：两副晾肉架、一顶窝棚（会合期间来客多）。
    for bearing in (140.0, 245.0):
        x, y = polar(cx, cy, 25.0, bearing)
        if not stage.blocked(x, y, 4.2, 1.0):
            place_asset(stage, g, "fauna-drying-rack", x, y, bearing + 90.0, 4.2, fire_light=False)
    wall_arc(stage, cx, cy, 56.0, cliff + 45.0, cliff + 315.0, gates)
    for bearing in gates:
        gate(stage, cx, cy, 56.0, bearing)
    for bearing, families, light in ((20.0, 3, True), (300.0, 3, False), (100.0, 2, False)):
        x, y = polar(cx, cy, 80.0, bearing)
        tent_cluster(stage, g, x, y, families, light, polar(cx, cy, 68.0, bearing))
    for bearing in (42.0, 282.0):
        x, y = polar(cx, cy, 104.0, bearing)
        if not stage.blocked(x, y, 9.0, 3.0):
            gate_node = g.node(polar(cx, cy, 94.0, bearing))
            g.link(g.nearest(*polar(cx, cy, 68.0, bearing)), gate_node)
            place_asset(stage, g, "fauna-pen", x, y, yaw_facing(x, y, cx, cy), 9.5)
    for trail in ("r-ps-fx", "r-fx-hc", "r-fx-lw"):
        trail_poles(stage, trail)
    outcrop_scatter(stage, cx, cy, 60.0, 125.0, 40)
    g.emit(stage, "fengxi-camp", POOL, 40, 1.4, FACTION, [CARAVAN])


def build_longtail(stage: Stage):
    """长尾洼地：冬营（伤兵与幼兽）。岩壁在西，岩洞居所居中靠壁，石屋成环，帐群在东侧。"""
    cx, cy = wl.OUTER_SITES["longtail-hollow"]["center"]
    cliff = wb.ESCARPMENTS["longtail-hollow"][2]
    g = CampGraph()
    g.ring(cx, cy, 12.0, 6, 0.0)
    g.ring(cx, cy, 31.0, 12, 10.0)
    for bearing in (0.0, 120.0, 240.0):
        g.link(g.nearest(*polar(cx, cy, 12.0, bearing)), g.nearest(*polar(cx, cy, 31.0, bearing)))
    for bearing, r_front in ((cliff - 24.0, 39.0), (cliff, 34.0), (cliff + 24.0, 39.0)):
        g.branch(polar(cx, cy, 31.0, bearing), polar(cx, cy, r_front, bearing))
    ring_hooks = {b: g.nearest(*polar(cx, cy, 31.0, b)) for b in (-50.0, 10.0, 70.0)}
    east = [g.node(polar(cx, cy, 54.0, b)) for b in (-50.0, -20.0, 10.0, 40.0, 70.0)]
    for a, b in zip(east, east[1:]):
        g.link(a, b)
    for node, bearing in zip(east, (-50.0, -20.0, 10.0, 40.0, 70.0)):
        if bearing in ring_hooks:
            g.link(ring_hooks[bearing], node)
    g.branch(polar(cx, cy, 54.0, 98.1), polar(cx, cy, 72.0, 98.1))

    for bearing, radius, key, size in ((cliff, 44.5, "fauna-cave-dwelling", 17.0), (cliff - 24.0, 47.0, "fauna-rock-shelter", 8.0),
                                       (cliff + 24.0, 47.0, "fauna-rock-shelter", 8.0)):
        x, y = polar(cx, cy, radius, bearing)
        place_asset(stage, g, key, x, y, yaw_facing(x, y, cx, cy), size, kind="landmark", fire_light=key == "fauna-cave-dwelling")
    for bearing in (30.0, 62.0, 100.0, 256.0, 292.0, 328.0):
        x, y = polar(cx, cy, 22.0, bearing)
        place_asset(stage, g, "fauna-stone-hut", x, y, windward_yaw(), 5.6)
    fire_pit(stage, g, cx, cy, True)
    # 伤兵火塘：岩洞前的院子里（长尾洼地是伤兵与幼兽过冬的地方）。
    fire_pit(stage, g, *polar(cx, cy, 30.0, cliff + 12.0), light=True)
    for bearing in (140.0, 215.0):
        x, y = polar(cx, cy, 33.0, bearing)
        if not stage.blocked(x, y, 4.2, 1.0):
            place_asset(stage, g, "fauna-drying-rack", x, y, bearing + 90.0, 4.2, fire_light=False)
    for bearing, families, lead_tent in ((-35.0, 2, False), (25.0, 3, True), (55.0, 1, False)):
        x, y = polar(cx, cy, 66.0, bearing)
        tent_cluster(stage, g, x, y, families, lead_tent, polar(cx, cy, 54.0, bearing))
    x, y = polar(cx, cy, 70.0, 300.0)
    if not stage.blocked(x, y, 9.0, 3.0):
        hub(g, *polar(cx, cy, 60.0, 300.0))
        place_asset(stage, g, "fauna-pen", x, y, yaw_facing(x, y, cx, cy), 9.5)
    gate(stage, cx, cy, 60.0, 98.1)
    outcrop_scatter(stage, cx, cy, 45.0, 100.0, 26)
    g.emit(stage, "longtail-hollow", POOL, 22, 1.2, FACTION, [HERD])


def ferry_origin() -> tuple[tuple[float, float], tuple[float, float]]:
    """渡口站原点与朝河方向：冰河中心线上离营地最近的一段，沿法线退到冰面与河岸交界处
    （模型约定：原点在岸边、−Y 朝河，冰面比原点低约 0.05 米，岸坡每米升 0.2 米；按冰面高度与岸坡拟合选出这一点）。"""
    cx, cy = wl.OUTER_SITES["greyhorn-ferry"]["center"]
    ice = wl.ice_river_polyline(6.0)
    i = min(range(1, len(ice) - 1), key=lambda k: math.hypot(ice[k][0] - cx, ice[k][1] - cy))
    i = max(1, i - 2)  # 往上游挪两格（约 12 米）：这里的岸坡与冰面高度最贴合模型约定
    tx, ty = ice[i + 1][0] - ice[i - 1][0], ice[i + 1][1] - ice[i - 1][1]
    length = math.hypot(tx, ty)
    nx, ny = -ty / length, tx / length
    if nx * (cx - ice[i][0]) + ny * (cy - ice[i][1]) < 0:
        nx, ny = -nx, -ny
    return (ice[i][0] + nx * 19.5, ice[i][1] + ny * 19.5), (-nx, -ny)


def build_ferry(stage: Stage):
    """灰角渡口：冰河岸边的渡口站（干石堤、绳渡三脚架、皮船、冰上标桩），几顶帐篷与兽栏；驮队在此集散。"""
    cx, cy = wl.OUTER_SITES["greyhorn-ferry"]["center"]
    (ox, oy), (rx, ry) = ferry_origin()
    yaw = yaw_facing(ox, oy, ox + rx, oy + ry)
    g = CampGraph()
    g.ring(cx, cy, 18.0, 8, 20.0)
    g.branch(polar(cx, cy, 18.0, 216.9), polar(cx, cy, 52.0, 216.9))
    # 渡口站：从岸上的到达点（socket.door）经石堤一直走到滑道头（堤面高 0.8 米，按模型给的绝对高度连线）。
    asset = asset_path("fauna-ferry-landing")
    door = socket_world(asset, "socket.door", ox, oy, yaw)
    base = ground(ox, oy)
    arrive = g.branch(polar(cx, cy, 18.0, math.degrees(math.atan2(oy - cy, ox - cx))), (door[0], door[1]))
    last = arrive
    for ly, lz in ((3.3, 0.8), (-2.0, 0.8), (-6.9, 0.8)):
        px, py, _ = _ferry_local(ox, oy, yaw, -0.3, ly)
        node = g.node((px, py, base + lz))
        g.link(last, node)
        last = node
    g.leaf(*_ferry_local(ox, oy, yaw, -0.6, -10.2)[:2], "watch", yaw, base + 0.4, anchor=last)
    place_asset(stage, g, "fauna-ferry-landing", ox, oy, yaw, 9.0, kind="landmark", collision="mesh")
    for k in range(3):
        a = math.radians(300.0 + k * 50.0)
        x, y = cx + math.cos(a) * 30.0, cy + math.sin(a) * 30.0
        if not stage.blocked(x, y, 3.6, 2.0):
            place_asset(stage, g, "fauna-hide-tent", x, y, windward_yaw(18.0), 3.8)
    x, y = polar(cx, cy, 26.0, 160.0)
    place_asset(stage, g, "fauna-hide-tent-b", x, y, windward_yaw(25.0), 2.6, fire_light=True)
    x, y = polar(cx, cy, 34.0, 250.0)
    if not stage.blocked(x, y, 9.0, 3.0):
        place_asset(stage, g, "fauna-pen", x, y, yaw_facing(x, y, cx, cy), 9.5)
    x, y = polar(cx, cy, 24.0, 95.0)
    if not stage.blocked(x, y, 4.2, 2.0):
        place_asset(stage, g, "fauna-drying-rack", x, y, RNG.uniform(-20, 20), 4.2, fire_light=False)
    fire_pit(stage, g, cx + 4.0, cy - 3.0, True)
    gate(stage, cx, cy, 44.0, 216.9)
    g.emit(stage, "greyhorn-ferry", POOL, 9, 1.4, FACTION)


def _ferry_local(ox: float, oy: float, yaw: float, lx: float, ly: float) -> tuple[float, float, float]:
    """渡口站模型本地（Blender：X 右、−Y 朝河）→ 布局坐标；与 socket_world 同一换算（glTF z = −Blender y）。"""
    a = math.radians(yaw)
    gx = lx * math.cos(a) + (-ly) * math.sin(a)
    gz = -lx * math.sin(a) + (-ly) * math.cos(a)
    return ox + gx, oy - gz, 0.0


def trail_caravans(stage: Stage):
    """牧道驮队：沿三条外域小径来回行进（每条一支）；只有一条边，走到尽头掉头。"""
    for trail_id, group in (("r-fx-hc", CARAVAN), ("r-fx-lw", HERD), ("r-ps-fx", CARAVAN)):
        line = wl.trail_polyline(trail_id, 3.0)
        a, b = wl.TRAILS[trail_id]["a"], wl.TRAILS[trail_id]["b"]
        # 去掉两端落在营地平台里的部分（营地内有自己的步行网）。
        trimmed = [p for p in line if all(math.hypot(p[0] - wl.ALL_SITES[s]["center"][0], p[1] - wl.ALL_SITES[s]["center"][1])
                                             > wl.ALL_SITES[s]["radius"] * 0.7 for s in (a, b))]
        if len(trimmed) < 4:
            continue
        g = CampGraph()
        start, end = g.node(trimmed[0]), g.node(trimmed[-1])
        g.link(start, end, trimmed[1:-1])
        g.emit(stage, f"trail-{trail_id}", group["members"], 0, 0.0, FACTION, [dict(group)])


def build_fauna(stage: Stage):
    build_fengxi(stage)
    build_longtail(stage)
    build_ferry(stage)
    trail_caravans(stage)
    _ = ground
