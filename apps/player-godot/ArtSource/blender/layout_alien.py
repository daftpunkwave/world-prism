"""泊星者（锚区）领地布局：降落锚区建筑群、观测塔站、残轨场。

核心职责：锚区——半截轨道电梯（已有地标）周围铺六边形金属甲板广场，议会、主工坊、粮仓、两排以管廊相连的居住舱、
          能源锚桩环、天线阵与灯带；观测塔站——主塔、天线阵、两个居住舱与甲板；残轨场——残骸与轨段之间的泊星者工作点与无人机；
          每处一张步行网（甲板环路、管廊下的通道、活动点）。
交互契约：build_alien(stage) 原地写入 stage；资产键见 frontier_hd_catalog_alien_*；居住舱与管廊按挂点 socket.link.* 首尾相接
          （同一排的舱中心相距 20 米、管廊居中）；甲板为对边 12 米的正六边形，按六边形网格平铺（顶点朝 +X）。
约束与禁忌：泊星者建筑群要比人类先进：不放人类道具与钠灯，只用冷青灯带；外域据点只是表现，不推导任何关系或结果。
"""

from __future__ import annotations

import math

import world_layout as wl
from layout_common import RNG, Stage, ground, yaw_facing
from layout_frontier_common import CampGraph, asset_path, place_asset

PEOPLE = ["crowd-alien-tech-a", "crowd-alien-tech-b", "crowd-alien-envoy-c", "crowd-alien-exo-d"]
DRONE = "crowd-alien-drone-a"
POOL = PEOPLE * 3 + [DRONE, DRONE]
FACTION = "species-extraterrestrial"
DECK_FLATS = 12.0


def polar(cx: float, cy: float, radius: float, bearing: float) -> tuple[float, float]:
    a = math.radians(bearing)
    return cx + math.cos(a) * radius, cy + math.sin(a) * radius


def hex_centers(cx: float, cy: float, rings: int) -> list[tuple[float, float]]:
    """顶点朝 +X 的六边形网格（对边 12 米）：相邻中心距 12 米，方位 30°、90°…（平面朝 ±Y）。"""
    out = [(cx, cy)]
    dirs = [(math.cos(math.radians(a)) * DECK_FLATS, math.sin(math.radians(a)) * DECK_FLATS) for a in (30, 90, 150, 210, 270, 330)]
    for ring in range(1, rings + 1):
        x, y = cx + dirs[4][0] * ring, cy + dirs[4][1] * ring
        for side in range(6):
            for _ in range(ring):
                out.append((x, y))
                x, y = x + dirs[side][0], y + dirs[side][1]
    return out


def deck_plaza(stage: Stage, cx: float, cy: float, rings: int, skip=lambda x, y: False) -> int:
    """铺一片六边形甲板（不占位，只是地面）；地面起伏超过 0.6 米的格子跳过（模型裙边只埋 0.9 米）。"""
    placed = 0
    for x, y in hex_centers(cx, cy, rings):
        if skip(x, y):
            continue
        heights = [ground(*polar(x, y, 6.0, a)) for a in range(0, 360, 60)]
        if max(heights) - min(heights) > 0.6 or stage.route_distance(x, y) < 4.0:
            continue
        stage.place(asset_path("alien-deck"), x, y, 0.0, None, 6.0, "none", 0.0, False, "prop")
        placed += 1
    return placed


def hab_row(stage: Stage, g: CampGraph, x0: float, y0: float, bearing: float, pods: int, front_bearing: float):
    """一排居住舱：舱沿 bearing 方向首尾相接（中心距 20 米），舱与舱之间是 10 米管廊；舱门一侧朝 front_bearing。"""
    yaw = bearing
    ux, uy = math.cos(math.radians(bearing)), math.sin(math.radians(bearing))
    walk = []
    for k in range(pods):
        x, y = x0 + ux * 20.0 * k, y0 + uy * 20.0 * k
        # 舱门在模型 −Y（glTF +Z）一侧：偏航 bearing 时正面朝 bearing − 90°；需要朝 front_bearing 时翻转 180°。
        facing = (bearing - 90.0) % 360.0
        flip = abs((facing - front_bearing + 180.0) % 360.0 - 180.0) > 90.0
        place_asset(stage, g, "alien-module-hab", x, y, yaw + (180.0 if flip else 0.0), 5.5, glow_light="alien-strip" if k == 1 else None)
        if k + 1 < pods:
            tx, ty = x + ux * 10.0, y + uy * 10.0
            stage.place(asset_path("alien-tube-walkway"), tx, ty, yaw, None, 1.5, "none", 0.0, True, "prop")
        fx, fy = polar(x, y, 6.5, front_bearing)
        walk.append(g.node((fx, fy)))
    for a, b in zip(walk, walk[1:]):
        g.link(a, b)
    return walk


def pylon(stage: Stage, x: float, y: float, light: bool = False):
    """能源锚桩；只给少数锚桩配点光（自发光圈本身夜里就很显眼，点光只用来照亮脚下的甲板）。"""
    if stage.blocked(x, y, 2.2, 1.5):
        return
    place_asset(stage, None, "alien-pylon", x, y, RNG.uniform(0, 360), 2.2, kind="landmark", glow_light="alien-strip" if light else None)


def build_anchor_zone(stage: Stage):
    """锚区：电梯（cx+6, cy−12）为中心；西北议会、东北主工坊、南侧两排居住舱、西南粮仓、东侧天线阵；锚桩环与甲板广场。"""
    cx, cy = wl.SITES["anchor"]["center"]
    ex, ey = cx + 6.0, cy - 12.0
    g = CampGraph()
    g.ring(ex, ey, 30.0, 12, 0.0)
    g.ring(ex, ey, 64.0, 16, 11.25)
    for bearing in range(0, 360, 60):
        g.link(g.nearest(*polar(ex, ey, 30.0, bearing)), g.nearest(*polar(ex, ey, 64.0, bearing)))
    for bearing in (333.4, 243.4, 144.0, 60.3):
        g.branch(polar(ex, ey, 64.0, bearing), polar(cx, cy, 98.0, bearing))

    # 甲板：电梯基座（本地 X ±36、glTF Z −26…+40 的混凝土台，偏航 20°）之外铺四圈连成一整片金属地坪 + 各建筑前的广场。
    def under_anchor(x: float, y: float) -> bool:
        a = math.radians(20.0)
        dx, dz = x - ex, -(y - ey)
        lx = dx * math.cos(a) - dz * math.sin(a)
        lz = dx * math.sin(a) + dz * math.cos(a)
        return abs(lx) < 36.0 + 5.0 and -26.0 - 5.0 < lz < 40.0 + 5.0

    deck_plaza(stage, ex, ey, 5, under_anchor)
    for bearing, radius in ((128.0, 60.0), (42.0, 62.0), (205.0, 52.0), (277.0, 62.0), (345.0, 52.0)):
        deck_plaza(stage, *polar(ex, ey, radius, bearing), 2)
    council = polar(ex, ey, 64.0, 128.0)
    place_asset(stage, g, "alien-council", *council, yaw_facing(*council, ex, ey), 17.0, kind="landmark", glow_light="alien-strip")
    shop = polar(ex, ey, 66.0, 42.0)
    place_asset(stage, g, "alien-workshop", *shop, yaw_facing(*shop, ex, ey), 17.0, kind="landmark", glow_light="alien-strip")
    silo = polar(ex, ey, 50.0, 205.0)
    place_asset(stage, g, "alien-granary", *silo, yaw_facing(*silo, ex, ey), 7.5, glow_light="alien-strip")
    dish = polar(ex, ey, 50.0, 345.0)
    place_asset(stage, g, "alien-antenna-array", *dish, yaw_facing(*dish, ex, ey), 5.5, glow_light="alien-strip")
    # 两排居住舱（南侧），舱门朝电梯一侧。
    for start_bearing, radius in ((258.0, 66.0), (296.0, 66.0)):
        x0, y0 = polar(ex, ey, radius, start_bearing)
        hook = g.nearest(*polar(ex, ey, 64.0, start_bearing))
        row = hab_row(stage, g, x0, y0, 0.0 if start_bearing > 280.0 else 180.0, 3, 90.0)
        g.link(hook, row[0])
    # 第三排居住舱（西侧，三舱）与一座独立的观察使舱。
    x0, y0 = polar(ex, ey, 74.0, 172.0)
    hook = g.nearest(*polar(ex, ey, 64.0, 172.0))
    row = hab_row(stage, g, x0, y0, 270.0, 3, 0.0)
    g.link(hook, row[0])
    # 能源锚桩环：电梯外 44 米一圈 + 广场外缘。
    for bearing in range(15, 375, 45):
        pylon(stage, *polar(ex, ey, 40.0, bearing), light=bearing % 90 == 15)
    for bearing in range(0, 360, 30):
        pylon(stage, *polar(ex, ey, 100.0, bearing))
    g.emit(stage, "anchor-complex", POOL, 34, 1.2, FACTION,
           [{"members": ["crowd-alien-envoy-c", "crowd-alien-tech-a", "crowd-alien-drone-a"], "count": 1, "spacing": 2.8}])


def build_observatory(stage: Stage):
    cx, cy = wl.OUTER_SITES["observatory"]["center"]
    g = CampGraph()
    g.ring(cx, cy, 16.0, 8, 0.0)
    g.ring(cx, cy, 34.0, 10, 18.0)
    for bearing in (0.0, 120.0, 240.0):
        g.link(g.nearest(*polar(cx, cy, 16.0, bearing)), g.nearest(*polar(cx, cy, 34.0, bearing)))
    g.branch(polar(cx, cy, 34.0, 160.0), polar(cx, cy, 56.0, 160.0))
    deck_plaza(stage, cx, cy, 2)
    place_asset(stage, g, "alien-observation-tower", cx, cy, 0.0, 6.0, kind="landmark", glow_light="anchor-light")
    for bearing in (60.0, 300.0):
        x, y = polar(cx, cy, 30.0, bearing)
        place_asset(stage, g, "alien-module-hab", x, y, yaw_facing(x, y, cx, cy) - 90.0, 5.5, glow_light="alien-strip")
    x, y = polar(cx, cy, 28.0, 200.0)
    place_asset(stage, g, "alien-antenna-array", x, y, yaw_facing(x, y, cx, cy), 5.5)
    for bearing in (130.0, 250.0, 10.0):
        pylon(stage, *polar(cx, cy, 44.0, bearing))
    g.emit(stage, "observatory", POOL, 9, 1.0, FACTION)


def build_rail_yard(stage: Stage):
    """残轨场：坠落的轨道电梯残骸（系缆柱桁架、轨道环壳段、断轨），泊星者用回收的轨梁立起拆解龙门吊，
    把找回的核心部件封进带监测桩的托架（“核心不被盗采”）；甲板小站、居住舱与一圈锚桩围出警戒线。
    残骸与龙门吊的拆解站位、核心托架的检视站位都取自模型挂点。"""
    cx, cy = wl.OUTER_SITES["rail-yard"]["center"]
    g = CampGraph()
    g.ring(cx, cy, 30.0, 10, 0.0)
    g.ring(cx, cy, 78.0, 16, 8.0)
    for bearing in range(0, 360, 72):
        g.link(g.nearest(*polar(cx, cy, 30.0, bearing)), g.nearest(*polar(cx, cy, 78.0, bearing)))
    g.branch(polar(cx, cy, 78.0, 52.1), polar(cx, cy, 112.0, 52.1))
    # 中央拆解线：两座龙门吊沿同一条东西向的作业线（跨度平行于作业线），之间是两座核心托架。
    for dx, dy in ((-30.0, 8.0), (30.0, 4.0)):
        place_asset(stage, g, "alien-gantry-crane", cx + dx, cy + dy, 0.0, 10.5, kind="landmark", collision="mesh",
                    glow_light="alien-strip")
    for dx, dy, yaw in ((-6.0, -14.0, 20.0), (9.0, 16.0, 200.0)):
        place_asset(stage, g, "alien-core-cradle", cx + dx, cy + dy, yaw, 4.8, kind="landmark", glow_light="alien-strip")
    # 残骸：桁架与环壳段交替（随机偏航），断轨沿外圈；都带拆解站位。
    for k, (dx, dy) in enumerate(((-62, 34), (-8, 60), (54, 42), (72, -22), (-50, -40), (14, -52))):
        a_id = "alien-wreck-truss-a" if k % 2 == 0 else "alien-wreck-truss-b"
        place_asset(stage, g, a_id, cx + dx, cy + dy, RNG.uniform(0, 360), 12.5, kind="landmark", collision="mesh",
                    glow_light="alien-strip" if k < 2 else None)
    for dx, dy, yaw in ((-96, -6, 20), (30, 96, 75), (100, 22, 140), (-24, -88, 160)):
        if not stage.blocked(cx + dx, cy + dy, 9.0, 2.0):
            place_asset(stage, g, "alien-rail-segment", cx + dx, cy + dy, yaw, 11.0, kind="landmark", collision="mesh")
    station = polar(cx, cy, 52.0, 210.0)
    deck_plaza(stage, *station, 1)
    place_asset(stage, g, "alien-module-hab", *station, 30.0, 5.5, glow_light="alien-strip")
    for bearing in range(0, 360, 60):
        pylon(stage, *polar(cx, cy, 104.0, bearing + 20.0))
    g.emit(stage, "rail-yard", POOL + ["crowd-gh-worker-a"], 14, 1.4, FACTION)


def build_alien(stage: Stage):
    build_anchor_zone(stage)
    build_observatory(stage)
    build_rail_yard(stage)
