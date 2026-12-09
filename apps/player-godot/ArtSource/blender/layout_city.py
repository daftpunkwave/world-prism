"""灰港城舞台布局：中继炉广场、四环 24 地块的开局建筑与院落、空置公地、街灯、城门关卡、五派旗与城区步行网络。

核心职责：按 world_city 的地块表（含附属建筑）把建筑落在弧形地块的极坐标格上（各自正面朝炉），为每块地补院落杂物与烟汽灯光；
          地块之外的成排住房与后院由 layout_fabric 生成；
          计算具名角色站位（随建筑新位置），并输出 city 段（地块中心、朝向、网格、归属、占用格）供引擎绘制网格与规划。
交互契约：build_grayharbor(stage) 返回地点记录；city_record(stage) 返回 stage-layout.json 的 city 段（弧形地块与全部城区建筑占地）；
          坐标为 Blender 世界坐标。
约束与禁忌：地块归属与开局建筑只是表现；杂物不占格（规划时可被覆盖），只有建筑写入 occupied。
"""

from __future__ import annotations

import math

import world_city as wc
import world_layout as wl
from layout_common import RNG, Stage, footprint_record, generic_spots, ground, site_record, smoke_at, spot, team_spot, yaw_facing
from layout_fabric import build_city_fabric

SITE = "grayharbor"
HOUSES = ("housing",)
YARD_PROPS = ["props/trade/prop.trade.crate.a.glb", "props/trade/prop.trade.crate.b.glb", "props/military/prop.military.crate.a.glb",
              "props/trade/prop.trade.barrel-stack.a.glb", "props/industry/prop.industry.utility-box.a.glb"]
RUIN_PROPS = ["props/military/prop.military.palisade.a.glb", "props/trade/prop.trade.barrel-stack.a.glb",
              "props/military/prop.military.crate.b.glb", "props/industry/prop.industry.gas-tank.a.glb"]


def _free_cells(plot: dict) -> list[tuple[int, int]]:
    taken = {tuple(c) for c in plot["occupied"]}
    return [(u, v) for u in range(plot["cellsU"]) for v in range(plot["cellsV"]) if (u, v) not in taken]


def _place_plot(stage: Stage, plot: dict) -> dict[str, tuple[float, float]]:
    """落位一块地的建筑与院落；返回关键点（建筑正门前方）供站位使用。"""
    ring_id, sector = plot["ring"], plot["sector"]
    anchors: dict[str, tuple[float, float]] = {}
    for index, (asset, u0, v0, w, h) in enumerate(plot["placements"]):
        x, y = wc.placement_center(ring_id, sector, u0, v0, w, h)
        # 弧形地块上每座建筑按自己所在的方位朝向中继炉（而不是整块地共用一个朝向）。
        yaw = wc.facing_yaw_at(x, y)
        radius = max(w, h) * wc.CELL * 0.5
        if asset == "tents":
            for k in range(4):
                tx, ty = wc.cell_to_world(ring_id, sector, u0 + 0.5 + k, v0 + 1.0)
                tent = f"props/life/prop.life.tent.{'ab'[k % 2]}.glb"
                tent_yaw = wc.facing_yaw_at(tx, ty) + RNG.uniform(-8, 8)
                stage.place(tent, tx, ty, tent_yaw, SITE, 3.0)
                stage.footprints.append(footprint_record(tent, tx, ty, tent_yaw))
            stage.prop("props/life/prop.life.barrel-stove.a.glb", x, y - 1.0, 0, SITE)
            stage.effect("brazier-fire", x, y - 1.0, 1.0, SITE)
            stage.light("brazier", x, y - 1.0, 1.6, SITE)
        else:
            stage.place(asset, x, y, yaw, SITE, radius * 0.7, kind="landmark" if "alien" in asset else "building")
            stage.footprints.append(footprint_record(asset, x, y, yaw))
        front = wc.cell_to_world(ring_id, sector, u0 + w / 2.0, v0 - 0.45)
        anchors.setdefault(plot["building"] or "lot", front)
        if (any(h in asset for h in HOUSES) or "housing-dense" in asset) and (index == 0 or RNG.random() < 0.5):
            smoke_at(stage, "chimney-smoke", asset, x, y, yaw, 10.0, SITE)
        if any(k in asset for k in ("clinic", "council-hall", "workshop", "greenhouse", "watchtower", "archive/", "embassy", "radio-station")):
            smoke_at(stage, "chimney-smoke", asset, x, y, yaw, 8.0, SITE)
        if "heat-station" in asset:
            smoke_at(stage, "chimney-smoke-heavy", asset, x, y, yaw, 16.5, SITE)
        if "canteen" in asset:
            smoke_at(stage, "kitchen-steam", asset, x, y, yaw, 8.0, SITE, socket="socket.steam.0")
            smoke_at(stage, "chimney-smoke", asset, x, y, yaw, 9.0, SITE)
        if "greenhouse" in asset:
            stage.light("greenhouse-grow", x, y, 2.4, SITE)
    free = _free_cells(plot)
    RNG.shuffle(free)
    if plot["building"] is None:
        # 空置公地：残墙、旧桶、积雪下的杂物，让“可以盖楼”的空地一眼可见。
        for u, v in free[:5]:
            x, y = wc.cell_to_world(ring_id, sector, u + 0.5 + RNG.uniform(-0.2, 0.2), v + 0.5 + RNG.uniform(-0.2, 0.2))
            stage.prop(RNG.choice(RUIN_PROPS), x, y, RNG.uniform(0, 360), SITE)
        for u, v in free[5:9]:
            x, y = wc.cell_to_world(ring_id, sector, u + 0.5, v + 0.5)
            stage.scatter("environments/grayharbor/vegetation/env.grayharbor.dead-trunk.a.glb", x, y, RNG.uniform(0, 360), RNG.uniform(0.7, 1.0), 0.05)
    elif plot["building"] == "plaza":
        for u, v in ((0, 0), (3, 0), (0, 2), (3, 2)):
            x, y = wc.cell_to_world(ring_id, sector, u + 0.5, v + 0.5)
            stage.prop("props/life/prop.life.street-lamp.b.glb", x, y, wc.facing_yaw_at(x, y), SITE)
            stage.light("sodium-lamp", x, y, 4.4, SITE)
        cx, cy = wc.cell_to_world(ring_id, sector, 2.0, 1.5)
        stage.prop("props/life/prop.life.barrel-stove.a.glb", cx, cy, 0, SITE)
        stage.effect("brazier-fire", cx, cy, 1.0, SITE)
        stage.light("brazier", cx, cy, 1.6, SITE)
        anchors["plaza"] = (cx, cy)
    else:
        for u, v in free[:5]:
            x, y = wc.cell_to_world(ring_id, sector, u + 0.5 + RNG.uniform(-0.25, 0.25), v + 0.5 + RNG.uniform(-0.25, 0.25))
            stage.prop(RNG.choice(YARD_PROPS), x, y, RNG.uniform(0, 360), SITE)
    return anchors


def _inside_plot(x: float, y: float, margin: float = 3.0) -> bool:
    return wc.inside_plot(x, y, margin)


def _infill(stage: Stage):
    """放射街两侧、地块之间的城市肌理：集市棚、货堆与火盆，不占地块格。"""
    pieces = ["props/life/prop.life.tent.a.glb", "props/life/prop.life.tent.b.glb", "props/trade/prop.trade.barrel-stack.a.glb",
              "props/trade/prop.trade.crate.a.glb", "props/military/prop.military.crate.a.glb"]
    fires = 0
    for angle in wc.RADIAL_ANGLES:
        a = math.radians(angle)
        for r in range(40, 232, 11):
            if any(abs(r - ring_r) < 7.0 for ring_r, _ in wc.RING_STREETS):
                continue
            for side in (-1, 1):
                offset = side * RNG.uniform(8.5, 11.0)
                x = math.cos(a) * r - math.sin(a) * offset
                y = math.sin(a) * r + math.cos(a) * offset
                if _inside_plot(x, y) or stage.blocked(x, y, 1.6, 0.0) or RNG.random() < 0.25:
                    continue
                piece = RNG.choice(pieces)
                yaw = yaw_facing(x, y, math.cos(a) * r, math.sin(a) * r) + RNG.uniform(-10, 10)
                stage.place(piece, x, y, yaw, SITE, 2.4 if "tent" in piece else 1.2, "none", 0.0, True, "prop")
                if "tent" in piece and fires < 18 and RNG.random() < 0.35:
                    fx, fy = x + math.cos(a) * 3.0, y + math.sin(a) * 3.0
                    stage.prop("props/life/prop.life.barrel-stove.a.glb", fx, fy, 0, SITE)
                    stage.effect("brazier-fire", fx, fy, 1.0, SITE)
                    if fires % 3 == 0:
                        stage.light("brazier", fx, fy, 1.6, SITE)
                    fires += 1


def _streets(stage: Stage):
    for radius, _ in wc.RING_STREETS[1:3]:
        count = int(2 * math.pi * radius / 42.0)
        for k in range(count):
            a = 2 * math.pi * (k + 0.5) / count
            side = 1 if k % 2 == 0 else -1
            r = radius + side * 5.2
            x, y = math.cos(a) * r, math.sin(a) * r
            stage.prop("props/life/prop.life.street-lamp.a.glb", x, y, yaw_facing(x, y, 0, 0), SITE)
            if k % 2 == 0:
                stage.light("sodium-lamp", x, y, 4.6, SITE)
    for angle in wc.RADIAL_ANGLES:
        a = math.radians(angle)
        for i, r in enumerate((58.0, 108.0, 160.0, 212.0)):
            x, y = math.cos(a) * r - math.sin(a) * 5.2, math.sin(a) * r + math.cos(a) * 5.2
            stage.prop("props/life/prop.life.street-lamp.b.glb", x, y, 0, SITE)
            if i % 2 == 0:
                stage.light("sodium-lamp", x, y, 4.4, SITE)
    # 城门：五条出城道路各设一处路障与火盆；南门朝向海岸，只设灯。
    for angle in wc.RADIAL_ANGLES:
        a = math.radians(angle)
        r = wc.RING_STREETS[-1][0] + 2.0
        x, y = math.cos(a) * r, math.sin(a) * r
        for side in (-1, 1):
            gx, gy = x - math.sin(a) * 7.5 * side, y + math.cos(a) * 7.5 * side
            stage.prop("props/military/prop.military.palisade.a.glb", gx, gy, yaw_facing(gx, gy, 0, 0), SITE, 2.0, True)
        bx, by = x - math.sin(a) * 10.5, y + math.cos(a) * 10.5
        stage.prop("props/life/prop.life.barrel-stove.a.glb", bx, by, 0, SITE)
        stage.effect("brazier-fire", bx, by, 1.0, SITE)
        stage.light("brazier", bx, by, 1.6, SITE)


def build_grayharbor(stage: Stage) -> dict:
    stage.place("buildings/relay-furnace/bld.relay-furnace.t1.lod0.glb", 0, 0, 0, SITE, 22.0, kind="landmark")
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        stage.effect("relay-steam", math.cos(a) * 3.6, math.sin(a) * 3.6, ground(0, 0) + 30.6, SITE, absolute=True)
    stage.light("furnace-glow", 0, -8.5, 4.0, SITE)
    stage.light("antenna-beacon", 0, 0, 49.5, SITE)
    for k in range(14):
        a = 2 * math.pi * k / 14 + 0.1
        x, y = math.cos(a) * 21.0, math.sin(a) * 21.0
        stage.prop("props/life/prop.life.street-lamp.a.glb", x, y, yaw_facing(x, y, 0, 0), SITE)
        if k % 2 == 0:
            stage.light("sodium-lamp", x, y, 4.6, SITE)
    anchors: dict[str, tuple[float, float]] = {}
    for plot in wc.plots():
        for key, point in _place_plot(stage, plot).items():
            anchors.setdefault(key, point)
    _streets(stage)
    fabric = build_city_fabric(stage)
    print("[layout] city fabric", fabric)
    _infill(stage)

    council = anchors.get("council-hall", (0.0, 40.0))
    (ccx, ccy), _, (tx, ty) = wc.plot_frame("core", 1)
    for i, faction in enumerate(["human-independent", "human-earth-alliance", "human-neutral", "human-pacifist", "human-alien-accord"]):
        off = (i - 2) * 4.0
        fx, fy = council[0] + tx * off, council[1] + ty * off
        stage.flag("council-flag", faction, fx, fy, 4.2)

    def front(key: str, fallback: tuple[float, float]) -> tuple[float, float]:
        return anchors.get(key, fallback)

    radio, clinic, canteen = front("radio-station", (-30, 40)), front("clinic", (40, 0)), front("canteen", (-50, 0))
    plaza, workshop = front("plaza", (-30, -50)), front("workshop", (-50, 90))
    tower = front("watchtower", (-100, -180))
    spots = [
        spot("spot.grayharbor.council-steps", council[0], council[1], 0, 0, ["npc-wenzhao"]),
        spot("spot.grayharbor.radio", radio[0], radio[1], 0, 0, ["npc-yinuo"]),
        spot("spot.grayharbor.canteen-store", canteen[0] + 3, canteen[1], 0, 0, ["npc-wenyuan"]),
        spot("spot.grayharbor.furnace-door", 2.0, -12.5, 0, 0, ["npc-taoan"]),
        spot("spot.grayharbor.hospital", clinic[0], clinic[1], 0, 0, ["npc-muzhi"]),
        spot("spot.grayharbor.watch", tower[0], tower[1], 0, 0, ["npc-luchen"]),
        spot("spot.grayharbor.canteen-queue", canteen[0] - 3, canteen[1], 0, 0, ["npc-ahe"]),
        spot("spot.grayharbor.records", council[0] + 5, council[1] - 2, 0, 0, ["npc-qilu"]),
        spot("spot.grayharbor.plaza-west", -14.0, 16.0, 0, 0, ["human-independent"]),
        spot("spot.grayharbor.plaza-east", 14.0, 16.0, 0, 0, ["human-earth-alliance"]),
        spot("spot.grayharbor.plaza-south-west", -15.0, -14.0, 0, 0, ["human-pacifist"]),
        spot("spot.grayharbor.plaza-south-east", 15.0, -14.0, 0, 0, ["human-alien-accord"]),
        spot("spot.grayharbor.workshop", workshop[0], workshop[1], 0, 0, []),
        spot("spot.grayharbor.plaza", plaza[0], plaza[1], 0, 0, []),
    ] + generic_spots(0.0, 0.0, 17.0, 10)
    teams = [team_spot(math.cos(math.radians(a)) * 226.0, math.sin(math.radians(a)) * 226.0, a + 90.0) for a in (30.0, 150.0, 330.0)]
    nodes, edges = wc.walk_graph()
    stage.walk_zone("grayharbor", ["crowd-gh-worker-a", "crowd-gh-worker-b", "crowd-gh-resident-a", "crowd-gh-resident-b",
                                   "crowd-gh-militia-a"], 56, nodes, edges, 2.6, faction="human-grayharbor")
    return site_record(SITE, 6.0, 58.0, 150.0, spots, teams)


def city_record(stage: Stage) -> dict:
    """引擎侧的 city 段：弧形地块（内外半径、方位角与半张角，Godot 角度约定）、参考格宽、归属、热级，
    以及城区全部建筑的占地有向矩形（开局建筑与城区肌理），供规划做自由摆放的碰撞校验。"""
    plots = []
    for plot in wc.plots():
        r_in, r_out, half = wc.plot_bounds(plot["ring"])
        (cx, cy), _, _ = wc.plot_frame(plot["ring"], plot["sector"])
        blender_angle = wc.SECTOR_ANGLES[plot["sector"]]
        plots.append({
            "id": plot["id"], "ring": plot["ring"], "sector": plot["sector"], "owner": plot["owner"], "building": plot["building"],
            "heat": plot["heat"], "cellsU": plot["cellsU"], "cellsV": plot["cellsV"],
            "center": wl.to_godot(cx, cy, ground(cx, cy)),
            # Godot XZ 平面的方位角：Blender (x, y) → Godot (x, -y)，因此方位角取负。
            "angleDeg": round(-blender_angle, 3), "halfAngleDeg": round(math.degrees(half), 4),
            "innerRadius": round(r_in, 3), "outerRadius": round(r_out, 3),
            "yawDeg": round(wc.facing_yaw_godot(plot["ring"], plot["sector"]), 3),
        })
    return {"cellSize": wc.CELL, "center": wl.to_godot(0.0, 0.0, ground(0.0, 0.0)), "plazaRadius": wc.PLAZA_RADIUS,
            "rings": [{"id": r["id"], "radius": r["radius"], "heat": r["heat"]} for r in wc.RINGS],
            "streets": [{"radius": radius, "width": width} for radius, width in wc.RING_STREETS],
            "radials": [{"angleDeg": -a, "width": wc.RADIAL_WIDTH} for a in wc.RADIAL_ANGLES],
            "plots": plots, "footprints": stage.footprints}
