"""世界加密：按《背景》《外域》《灰港城与地图》在主图上布置符合设定的人造景观与地物，消除空旷的雪原。

核心职责：输电线（钢塔干线 + 城郊木杆支线，引擎沿 cables 连线）、城郊供热管廊、旧堤与南港（码头、冰封渔船、集装箱、油罐）、
          城郊农地（暖棚、农舍、风力水泵）、旧战场（地堡、堑壕、坦克残骸、纪念石堆）、断讯站（废弃中继分站与废墟）、
          战前废墟村、信号塔、雪丘与岩丘；各处补营火与灯光，并为港口与农地添加群众步行区。
交互契约：build_dressing(stage) 原地写入 stage；资产路径为 buildings/<id>/<id>.glb（由 build_dressing.py 生成），缺失的资产由引擎记录后跳过；
          stage.cables 记录电线（每条为两端塔的实例索引与挂点组）；坐标为 Blender 世界坐标。
约束与禁忌：全部为表现层（序章投影没有这些节点），不推导任何规则结果；遗址名与用途只来自设计文档（旧战场、断讯站、旧堤）。
"""

from __future__ import annotations

import math

import numpy as np

import world_city as wc
import world_layout as wl
import world_surface as ws
from layout_common import RNG, Stage, ground, yaw_facing

BATTLEFIELD = (-230.0, -610.0)
SUBSTATION = (-410.0, -170.0)
HARBOR = (110.0, -905.0)
TANK_FARM = (470.0, -200.0)
FARMLAND = [(-250.0, 330.0), (300.0, 40.0), (-330.0, -330.0)]
RUIN_VILLAGES = [(330.0, 700.0), (-960.0, -260.0), (880.0, 260.0)]
SIGNAL_MASTS = [(-560.0, 140.0), (980.0, -60.0)]


def asset(asset_id: str) -> str:
    return f"buildings/{asset_id}/{asset_id}.glb"


def _clear(stage: Stage, x: float, y: float, radius: float, road: float = 4.0) -> bool:
    if stage.blocked(x, y, radius, road) or ground(x, y) < 1.4:
        return False
    return not any(math.hypot(x - s["center"][0], y - s["center"][1]) < s["radius"] * 0.95 for s in wl.ALL_SITES.values())


def _try_place(stage: Stage, asset_id: str, x: float, y: float, yaw: float, radius: float, kind: str = "landmark",
               collision: str = "box", jitter: float = 0.0, tries: int = 6) -> int | None:
    """在 (x, y) 附近找一个不冲突的位置放下资产；返回实例索引或 None。"""
    for k in range(tries):
        px = x + (RNG.uniform(-jitter, jitter) if k else 0.0)
        py = y + (RNG.uniform(-jitter, jitter) if k else 0.0)
        if _clear(stage, px, py, radius):
            stage.place(asset(asset_id), px, py, yaw, None, radius, collision, 0.0, True, kind)
            return len(stage.instances) - 1
    return None


# ---------------------------------------------------------------------------
# 输电与供热
# ---------------------------------------------------------------------------

def power_line(stage: Stage, points: list[tuple[float, float]], pylon: str, spacing: float, radius: float):
    """沿折线每隔 spacing 立一座塔，塔身朝线路方向，相邻两塔之间记一条电缆。"""
    line = wl.resample(points, spacing)
    previous = None
    for i, (x, y) in enumerate(line):
        nx, ny = line[min(i + 1, len(line) - 1)] if i + 1 < len(line) else line[i - 1]
        yaw = math.degrees(math.atan2(nx - x, -(ny - y))) + 90.0
        index = _try_place(stage, pylon, x, y, yaw, radius, "landmark", "none", jitter=6.0, tries=4)
        if index is not None and previous is not None:
            stage.cables.append({"from": previous, "to": index})
        previous = index if index is not None else previous


def power_grid(stage: Stage):
    # 干线：自北岭经水闸、灰港，向南直到南港；自锚区向东延伸到观测丘。战前的钢塔，有些已经歪斜。
    power_line(stage, [(-560.0, 980.0), (-260.0, 760.0), (-120.0, 520.0), (-150.0, 260.0)], "pylon-lattice", 95.0, 4.0)
    power_line(stage, [(150.0, -260.0), (190.0, -520.0), (150.0, -760.0), (120.0, -860.0)], "pylon-lattice", 95.0, 4.0)
    power_line(stage, [(560.0, -440.0), (760.0, -560.0), (980.0, -660.0)], "pylon-lattice", 95.0, 4.0)
    # 城郊木杆支线：从城门沿道路通向果园、隘口与档案库。
    for road_id in ("r-gh-or", "r-gh-ps", "r-gh-ar", "r-gh-wg"):
        line = wl.road_polyline(road_id, 4.0)
        cut = [p for p in line if math.hypot(*p) > 250.0][:-20]
        if len(cut) < 4:
            continue
        side = []
        for i, (x, y) in enumerate(cut):
            nx, ny = cut[min(i + 1, len(cut) - 1)] if i + 1 < len(cut) else cut[i - 1]
            dx, dy = nx - x, ny - y
            length = math.hypot(dx, dy) or 1.0
            side.append((x - dy / length * 9.0, y + dx / length * 9.0))
        power_line(stage, side, "pylon-wood", 42.0, 1.2)


def heating_pipes(stage: Stage):
    """城郊管廊：从热站方向沿两条放射街外延到外环外的温室与农地。"""
    for angle in (90.0, 210.0):
        a = math.radians(angle + 9.0)
        for r in range(252, 340, 12):
            x, y = math.cos(a) * r, math.sin(a) * r
            yaw = math.degrees(math.atan2(math.cos(a), -math.sin(a)))
            _try_place(stage, "pipe-run", x, y, yaw, 2.0, "prop", "none")


# ---------------------------------------------------------------------------
# 港口、旧堤与工业区
# ---------------------------------------------------------------------------

def harbor(stage: Stage):
    hx, hy = HARBOR
    coast = float(wl.coast_y(np.array([hx]))[0])
    # 旧堤：沿海岸线排一长段（每段 16 米，首尾相接）。
    for k in range(-9, 10):
        x = hx + k * 15.8
        y = float(wl.coast_y(np.array([x]))[0]) + 14.0
        nx = x + 4.0
        ny = float(wl.coast_y(np.array([nx]))[0]) + 14.0
        yaw = math.degrees(math.atan2(nx - x, -(ny - y))) + 90.0
        if ground(x, y) > 0.6 and not stage.blocked(x, y, 3.0, 1.0):
            stage.place(asset("dyke-wall"), x, y, yaw, None, 3.0, "none", 0.0, True, "prop")
    for k, dx in enumerate((-60.0, 10.0, 78.0)):
        x = hx + dx
        y = float(wl.coast_y(np.array([x]))[0]) - 4.0
        stage.place(asset("harbor-pier"), x, y, 180.0, None, 6.0, "none", 0.0, True, "landmark")
        stage.light("sodium-lamp", x, y + 10.0, 5.0, None)
        if k == 1:
            stage.place(asset("trawler-wreck"), x + 26.0, y - 34.0, 160.0, None, 10.0, "none", 0.0, False, "landmark")
    for dx, dy in ((-40.0, 40.0), (-20.0, 52.0), (30.0, 46.0), (52.0, 60.0), (-70.0, 62.0)):
        _try_place(stage, "container-stack", hx + dx, coast + dy, RNG.uniform(-15, 15), 7.0, jitter=8.0)
    _try_place(stage, "fuel-tank-farm", hx + 120.0, coast + 70.0, 10.0, 12.0, jitter=10.0)
    _try_place(stage, "farm-shed", hx - 110.0, coast + 60.0, 200.0, 5.0, jitter=10.0)
    for dx in (-30.0, 40.0, 100.0):
        stage.light("sodium-lamp", hx + dx, coast + 36.0, 5.0, None)
        stage.prop("props/life/prop.life.street-lamp.b.glb", hx + dx, coast + 36.0, 0, None)
    for k in range(10):
        x = hx + RNG.uniform(-140, 160)
        y = float(wl.coast_y(np.array([x]))[0]) - RNG.uniform(30, 160)
        stage.place(asset("ice-ridge"), x, y, RNG.uniform(0, 360), None, 6.0, "none", 0.0, False, "prop")
    nodes = [(hx - 80, coast + 40), (hx - 20, coast + 36), (hx + 40, coast + 38), (hx + 110, coast + 50), (hx + 10, coast + 6)]
    edges = [(0, 1, [nodes[0], nodes[1]]), (1, 2, [nodes[1], nodes[2]]), (2, 3, [nodes[2], nodes[3]]), (1, 4, [nodes[1], nodes[4]])]
    stage.walk_zone("harbor", ["crowd-gh-worker-a", "crowd-gh-worker-b", "crowd-gh-resident-b"], 9, nodes, edges, 2.0, faction="human-grayharbor")


def tank_farm(stage: Stage):
    tx, ty = TANK_FARM
    for dx, dy in ((0.0, 0.0), (34.0, 18.0)):
        _try_place(stage, "fuel-tank-farm", tx + dx, ty + dy, 25.0, 12.0, jitter=8.0)
    for dx, dy in ((-30.0, 30.0), (52.0, -16.0), (-10.0, -40.0)):
        _try_place(stage, "container-stack", tx + dx, ty + dy, RNG.uniform(0, 90), 7.0, jitter=6.0)
    _try_place(stage, "cart-wreck", tx + 20.0, ty - 30.0, 70.0, 4.0, "prop", jitter=6.0)
    stage.light("sodium-lamp", tx + 10.0, ty + 10.0, 6.0, None)


# ---------------------------------------------------------------------------
# 城郊农地与废墟村
# ---------------------------------------------------------------------------

def farmland(stage: Stage):
    for k, (fx, fy) in enumerate(FARMLAND):
        yaw = yaw_facing(fx, fy, 0, 0)
        for row in range(3):
            for col in range(-1, 2):
                a = math.atan2(fy, fx)
                ox = -math.sin(a) * col * 10.0 + math.cos(a) * row * 22.0
                oy = math.cos(a) * col * 10.0 + math.sin(a) * row * 22.0
                _try_place(stage, "greenhouse-tunnel", fx + ox, fy + oy, yaw + 90.0, 8.0, jitter=3.0, tries=3)
        _try_place(stage, "farm-shed", fx + 36.0, fy - 24.0, yaw, 5.0, jitter=8.0)
        _try_place(stage, "windmill-pump", fx - 30.0, fy + 28.0, RNG.uniform(0, 360), 3.0, jitter=8.0)
        stage.light("greenhouse-grow", fx, fy, 2.2, None)
        stage.prop("props/life/prop.life.barrel-stove.a.glb", fx + 30.0, fy - 14.0, 0, None)
        stage.effect("brazier-fire", fx + 30.0, fy - 14.0, 1.0, None)
        nodes = [(fx - 30, fy), (fx + 30, fy - 14), (fx, fy + 30), (fx + 10, fy - 30)]
        edges = [(0, 1, [nodes[0], nodes[1]]), (1, 2, [nodes[1], nodes[2]]), (2, 0, [nodes[2], nodes[0]]), (1, 3, [nodes[1], nodes[3]])]
        stage.walk_zone(f"farm-{k}", ["crowd-gh-worker-b", "crowd-gh-resident-a", "crowd-gh-worker-a"], 4, nodes, edges, 1.4,
                        faction="human-grayharbor")


def ruin_village(stage: Stage, cx: float, cy: float, count: int):
    for k in range(count):
        a, r = RNG.uniform(0, 2 * math.pi), RNG.uniform(8, 46)
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        _try_place(stage, RNG.choice(["ruin-building-a", "ruin-building-b"]), x, y, RNG.uniform(0, 360), 8.0, jitter=6.0, tries=4)
    for k in range(3):
        a, r = RNG.uniform(0, 2 * math.pi), RNG.uniform(10, 50)
        _try_place(stage, RNG.choice(["snowdrift-a", "snowdrift-b"]), cx + math.cos(a) * r, cy + math.sin(a) * r, RNG.uniform(0, 360), 6.0, "prop", "none")
    _try_place(stage, "cart-wreck", cx + RNG.uniform(-30, 30), cy + RNG.uniform(-30, 30), RNG.uniform(0, 360), 4.0, "prop", jitter=10.0)


# ---------------------------------------------------------------------------
# 旧战场与断讯站
# ---------------------------------------------------------------------------

def battlefield(stage: Stage):
    bx, by = BATTLEFIELD
    # 两道错开的堑壕线横贯山坡，前面是地堡与残骸。
    for line, offset in ((0, 0.0), (1, 70.0)):
        for k in range(-5, 6):
            x = bx + k * 15.6 + (8.0 if line else 0.0)
            y = by + offset + math.sin(k * 0.7) * 6.0
            if _clear(stage, x, y, 3.0, 2.0):
                stage.place(asset("trench-segment"), x, y, 90.0 + RNG.uniform(-6, 6), None, 3.0, "none", 0.0, True, "prop")
    for dx, dy in ((-60.0, 30.0), (40.0, 40.0), (100.0, 100.0), (-120.0, 110.0)):
        _try_place(stage, "bunker-ruin", bx + dx, by + dy, RNG.uniform(160, 200), 7.0, jitter=8.0)
    for dx, dy in ((-20.0, 120.0), (70.0, 160.0), (-90.0, -40.0), (140.0, 40.0)):
        _try_place(stage, "tank-hulk", bx + dx, by + dy, RNG.uniform(0, 360), 5.0, jitter=10.0)
    _try_place(stage, "memorial-cairn", bx + 10.0, by - 40.0, 0.0, 2.0, "landmark", jitter=6.0)
    stage.light("lantern", bx + 10.0, by - 40.0, 1.2, None)
    for k in range(18):
        a, r = RNG.uniform(0, 2 * math.pi), RNG.uniform(20, 170)
        x, y = bx + math.cos(a) * r, by + 60.0 + math.sin(a) * r
        if _clear(stage, x, y, 1.0, 2.0):
            stage.prop(RNG.choice(["props/military/prop.military.crate.b.glb", "props/military/prop.military.palisade.a.glb",
                                   "props/industry/prop.industry.barrel.b.glb"]), x, y, RNG.uniform(0, 360), None)


def substation(stage: Stage):
    sx, sy = SUBSTATION
    _try_place(stage, "relay-substation-ruin", sx, sy, 20.0, 9.0, "landmark", "mesh", jitter=10.0)
    for dx, dy in ((-36.0, 20.0), (28.0, -30.0), (40.0, 26.0)):
        _try_place(stage, RNG.choice(["ruin-building-a", "ruin-building-b"]), sx + dx, sy + dy, RNG.uniform(0, 360), 8.0, jitter=6.0)
    _try_place(stage, "pylon-lattice", sx - 40.0, sy - 40.0, 30.0, 4.0, "landmark", "none", jitter=6.0)
    stage.light("sodium-lamp-flicker", sx + 6.0, sy + 6.0, 4.0, None)


# ---------------------------------------------------------------------------
# 自然地物：岩丘与雪丘
# ---------------------------------------------------------------------------

def landforms(stage: Stage):
    placed = {"rock-outcrop": 0, "snowdrift": 0}
    attempts = 0
    while attempts < 6000 and (placed["rock-outcrop"] < 120 or placed["snowdrift"] < 160):
        attempts += 1
        x = RNG.uniform(wl.TERRAIN_MIN_X + 80, wl.TERRAIN_MAX_X - 80)
        y = RNG.uniform(wl.TERRAIN_MIN_Y + 80, wl.TERRAIN_MAX_Y - 80)
        if not wl.in_play_bounds(x, y) or math.hypot(x, y) < wc.RING_STREETS[-1][0] + 40.0 or not _clear(stage, x, y, 6.0, 8.0):
            continue
        z = ground(x, y)
        slope = abs(ground(x + 4, y) - z) + abs(ground(x, y + 4) - z)
        surface = ws.surface_at(x, y)
        # 雪丘只堆在积雪处（避开沙地、风蚀与冻原）；岩丘偏爱碎石坡。
        if slope <= 1.6 and (surface["sand"] > 0.3 or surface["scour"] > 0.45 or surface["tundra"] > 0.5):
            if surface["scree"] < 0.4 or placed["rock-outcrop"] >= 120:
                continue
            slope = 2.0
        if slope > 1.6 and placed["rock-outcrop"] < 120:
            stage.place(asset(RNG.choice(["rock-outcrop-a", "rock-outcrop-b"])), x, y, RNG.uniform(0, 360), None, 6.0, "none", -0.6, True, "prop")
            placed["rock-outcrop"] += 1
        elif slope <= 1.6 and placed["snowdrift"] < 160:
            stage.place(asset(RNG.choice(["snowdrift-a", "snowdrift-b"])), x, y, RNG.uniform(0, 360) if RNG.random() < 0.3 else 62.0 + RNG.uniform(-12, 12),
                        None, 6.0, "none", -0.2, True, "prop")
            placed["snowdrift"] += 1
    return placed


def build_dressing(stage: Stage) -> dict:
    power_grid(stage)
    heating_pipes(stage)
    harbor(stage)
    tank_farm(stage)
    farmland(stage)
    for k, (x, y) in enumerate(RUIN_VILLAGES):
        ruin_village(stage, x, y, 6 if k == 0 else 4)
    battlefield(stage)
    substation(stage)
    for x, y in SIGNAL_MASTS:
        if _try_place(stage, "signal-mast", x, y, 0.0, 3.0, "landmark", "none", jitter=20.0) is not None:
            stage.light("antenna-beacon", x, y, 30.0, None)
    return landforms(stage)
