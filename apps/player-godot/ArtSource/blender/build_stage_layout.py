"""生成灰港与外域的舞台布局：城与五处外站、外域三阵营据点、荒野散布、灯光特效、角色站位、地块网格与步行区。

核心职责：以 world_layout 的高度场为地面，调用 layout_city（灰港四环 24 地块）、layout_frontier（外域据点、前哨、名牌、步行区）
          与 layout_dressing（输电线、管廊、南港旧堤、农地、旧战场、断讯站、废墟村、岩丘雪丘），
          摆放水闸、果园、隘口、档案库、锚区五处服务端外站，按区域规则与地表分区（world_surface）散布植被与岩石，
          输出 Godot 坐标的 stage-layout.json，并同步写出地表分区图 surface-map.png（沙 / 碎石 / 冻原 / 风蚀）。
交互契约：资产以 res://Assets/ 下的相对路径引用；sites 只含服务端 nodeId；city / landmarks / walkZones / playBounds 为表现层数据；
          运行方式：blender -b --factory-startup -P build_stage_layout.py（或任何带 numpy 的 Python）。
约束与禁忌：站位与锚点只决定“画在哪里”，人物与队伍实际所在节点只来自授权投影；随机散布使用固定种子保证可复现。
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world_layout as wl  # noqa: E402；脚本先设置导入目录，再加载构建模块
import world_surface as ws  # noqa: E402；脚本先设置导入目录，再加载构建模块
from layout_city import build_grayharbor, city_record  # noqa: E402；脚本先设置导入目录，再加载构建模块
from layout_common import RNG, Stage, generic_spots, ground, site_record, spot, team_spot, yaw_facing  # noqa: E402；脚本先设置导入目录，再加载构建模块
from layout_dressing import build_dressing  # noqa: E402；脚本先设置导入目录，再加载构建模块
from layout_frontier import build_frontier  # noqa: E402；脚本先设置导入目录，再加载构建模块

ASSETS = Path(__file__).resolve().parents[2] / "Player.Godot" / "Assets"
OUTPUT = ASSETS / "environments" / "grayharbor" / "stage-layout.json"
VEG = "environments/grayharbor/vegetation/"


def build_watergate(stage: Stage) -> dict:
    site = "watergate"
    cx, cy = wl.SITES[site]["center"]
    z = ground(0, wl.DAM_Y - 8)
    stage.instances.append({"asset": "environments/watergate/env.watergate.dam.glb", "position": wl.to_godot(0, wl.DAM_Y, min(z, 2.0)),
                            "yawDeg": 0.0, "site": site, "collision": "mesh", "kind": "landmark"})
    stage.occupied.append((0, wl.DAM_Y, 20.0))
    # 主河从坝下穿过平台中央：泵房在西岸，看闸人的住处在东岸。
    stage.place("buildings/pump-house/bld.pump-house.t1.lod0.glb", cx - 28, cy + 12, yaw_facing(cx - 28, cy + 12, cx, cy + 12), site, 6.0)
    stage.place("buildings/housing/bld.housing-b.t1.lod0.glb", cx + 30, cy - 4, yaw_facing(cx + 30, cy - 4, cx, cy), site, 5.0)
    stage.effect("chimney-smoke", cx + 30, cy - 4, 9.0, site)
    for x, y in ((cx - 18, cy + 30), (cx + 18, cy + 30), (cx - 40, cy + 2)):
        stage.prop("props/life/prop.life.street-lamp.b.glb", x, y, 0, site)
        stage.light("sodium-lamp", x, y, 4.4, site)
    stage.prop("props/industry/prop.industry.utility-box.a.glb", cx - 20, cy + 6, 90, site, 0.8, True)
    stage.effect("spillway-mist", 0.0, wl.DAM_Y - 9.0, 0.5, site)
    stage.effect("leak-drip", 9.0, wl.DAM_Y - 2.6, 3.0, site)
    spots = [spot("spot.watergate.pumphouse", cx - 22, cy + 6, cx, cy + 12, ["npc-guxun"])] + generic_spots(cx - 26, cy - 10, 8.0, 6)
    return site_record(site, 4.0, 26.0, 52.0, spots, [team_spot(cx - 30, cy - 30, 60), team_spot(cx + 32, cy - 28, 300)], (0.0, wl.DAM_Y))


def build_orchard(stage: Stage) -> dict:
    site = "orchard"
    cx, cy = wl.SITES[site]["center"]
    stage.place("buildings/greenhouse/bld.greenhouse.t1.lod0.glb", cx - 20, cy - 24, yaw_facing(cx - 20, cy - 24, cx, cy - 60), site, 10.0)
    stage.light("greenhouse-grow", cx - 20, cy - 24, 2.4, site)
    for i, (dx, dy) in enumerate(((10, -26), (17, -22), (24, -27))):
        stage.place(f"props/life/prop.life.tent.{'ab'[i % 2]}.glb", cx + dx, cy + dy, RNG.uniform(-20, 20), site, 3.0)
    stage.prop("props/medical/prop.medical.supply-box.a.glb", cx + 14, cy - 30, 10, site, 0.6, True)
    stage.prop("props/life/prop.life.lantern.a.glb", cx + 12, cy - 22, 0, site, 0.3)
    stage.light("lantern", cx + 12, cy - 22, 1.2, site)
    trees = [VEG + f"env.orchard.fruit-tree.{k}.glb" for k in "abc"]
    charred = [VEG + f"env.orchard.fruit-tree.{k}.glb" for k in "de"]
    for gx in range(-12, 13):
        for gy in range(-9, 13):
            x = cx + gx * 6.5 + RNG.uniform(-0.8, 0.8)
            y = cy + gy * 6.5 + RNG.uniform(-0.8, 0.8)
            if math.hypot(x - cx, y - cy) > 86 or stage.blocked(x, y, 1.6, 3.0):
                continue
            scorch = (x - cx) < -12 and (y - cy) > 6
            stage.scatter(RNG.choice(charred if scorch and RNG.random() < 0.75 else trees), x, y, RNG.uniform(0, 360), RNG.uniform(0.85, 1.2), 0.05)
    for k in range(7):
        a = 2 * math.pi * k / 7
        x, y = cx + 30 + math.cos(a) * 7, cy + 26 + math.sin(a) * 7
        stage.effect("root-spores", x, y, 0.4, site)
        stage.scatter(VEG + "env.grayharbor.rock-moss.a.glb", x, y, RNG.uniform(0, 360), RNG.uniform(0.6, 1.0), 0.3)
    stage.light("moss-glow", cx + 30, cy + 26, 1.0, site)
    spots = [spot("spot.orchard.root-court", cx + 24, cy + 20, cx + 30, cy + 26, ["species-flora"]),
             spot("spot.orchard.clinic", cx + 13, cy - 19, cx + 17, cy - 22, [])] + generic_spots(cx, cy - 10, 8.0, 6)
    return site_record(site, 3.0, 22.0, 70.0, spots, [team_spot(cx - 6, cy - 44, 0), team_spot(cx + 38, cy - 32, 200)])


def build_pass(stage: Stage) -> dict:
    site = "pass"
    cx, cy = wl.SITES[site]["center"]
    for k in range(5):
        a = math.radians(110 + k * 32)
        x, y = cx + math.cos(a) * 34, cy + math.sin(a) * 34
        stage.place("props/military/prop.military.palisade.a.glb", x, y, yaw_facing(x, y, cx, cy), site, 4.0, "box", 0.0, True, "prop")
    stage.place("buildings/watchtower/bld.watchtower.t1.lod0.glb", cx + 12, cy - 22, yaw_facing(cx + 12, cy - 22, cx, cy), site, 4.0)
    stage.light("searchlight", cx + 12, cy - 22, 12.2, site)
    stage.prop("props/life/prop.life.fire-pit.a.glb", cx - 4, cy + 6, 0, site, 1.4, True)
    stage.effect("campfire", cx - 4, cy + 6, 0.3, site)
    stage.light("campfire", cx - 4, cy + 6, 1.2, site)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.4
        x, y = cx - 4 + math.cos(a) * 11, cy + 6 + math.sin(a) * 11
        stage.place(f"props/life/prop.life.tent.{'ab'[k % 2]}.glb", x, y, yaw_facing(x, y, cx - 4, cy + 6), site, 2.8)
    stage.place("props/military/prop.military.checkpoint.a.glb", cx + 26, cy - 4, 62, site, 6.0, "box", 0.0, True, "checkpoint")
    for i in range(4):
        stage.prop("props/military/prop.military.crate.b.glb", cx + 8 + i * 1.2, cy + 14, RNG.uniform(0, 20), site, 0.0)
    stage.prop("props/life/prop.life.barrel-stove.a.glb", cx + 18, cy + 2, 0, site, 1.0, True)
    stage.effect("brazier-fire", cx + 18, cy + 2, 1.0, site)
    stage.light("brazier", cx + 18, cy + 2, 1.6, site)
    spots = [spot("spot.pass.fire", cx - 8, cy + 2, cx - 4, cy + 6, ["species-fauna"])] + generic_spots(cx - 4, cy + 6, 5.5, 8)
    return site_record(site, 4.0, 24.0, 48.0, spots, [team_spot(cx + 16, cy - 10, 240), team_spot(cx + 8, cy + 22, 120), team_spot(cx - 18, cy - 12, 30)])


def build_archive(stage: Stage) -> dict:
    site = "archive"
    cx, cy = wl.SITES[site]["center"]
    stage.place("buildings/archive-vault/bld.archive-vault.t1.lod0.glb", cx - 8, cy - 10, yaw_facing(cx - 8, cy - 10, cx + 30, cy + 30), site, 14.0)
    stage.prop("props/archive/prop.archive.metal-rack.a.glb", cx + 6, cy + 2, 40, site, 1.0, True)
    stage.prop("props/life/prop.life.street-lamp.b.glb", cx + 4, cy + 6, 0, site)
    stage.light("sodium-lamp-flicker", cx + 4, cy + 6, 4.4, site)
    stage.effect("vault-dust", cx - 2, cy - 2, 1.5, site)
    return site_record(site, 3.0, 20.0, 40.0, generic_spots(cx + 4, cy + 4, 5.0, 6), [team_spot(cx + 16, cy + 12, 220)])


def build_anchor(stage: Stage) -> dict:
    site = "anchor"
    cx, cy = wl.SITES[site]["center"]
    stage.place("buildings/landing-anchor/bld.landing-anchor.t1.lod0.glb", cx + 6, cy - 12, 20, site, 40.0, kind="landmark")
    for k, (dx, dy) in enumerate(((-30, 34), (40, 46))):
        stage.place("props/military/prop.military.checkpoint.a.glb", cx + dx, cy + dy, -40 + k * 80, site, 6.0, "box", 0.0, True, "checkpoint")
    stage.light("anchor-light", cx + 6, cy - 12, 98.0, site)
    stage.light("anchor-light", cx + 6, cy - 12, 8.0, site)
    stage.effect("anchor-aurora", cx + 6, cy - 12, 60.0, site)
    # 人类一侧（检查站旁）堆着远星派运来的气罐；锚区内部是泊星者的甲板广场（见 layout_alien）。
    for k in range(5):
        stage.prop("props/industry/prop.industry.gas-tank.a.glb", cx - 40 + k * 1.6, cy + 40, 0, site, 0.0)
    spots = [spot("spot.anchor.gate", cx - 20, cy + 22, cx + 6, cy - 12, ["species-extraterrestrial"])] + generic_spots(cx - 14, cy + 16, 6.0, 6)
    return site_record(site, 6.0, 104.0, 76.0, spots, [team_spot(cx - 34, cy + 18, 140), team_spot(cx + 30, cy + 30, 220)], (cx + 6, cy - 12))


def _region(x: float, y: float) -> str:
    if x < -880.0:
        return "windgap"
    if x > 900.0 and y > -150.0:
        return "warmvale"
    if y < -560.0 and x > 150.0:
        return "anchorlands"
    if -880.0 <= x < -560.0:
        return "ridge"
    return "lowland"


def scatter_wilds(stage: Stage) -> dict:
    """荒野散布：以林斑噪声组织成片的针叶林与林间空地，山坡岩面、河谷灌丛、暖谷苔石、锚区焦土枯干；
    避开地点、道路与水体。林斑让大片雪原有疏有密，而不是均匀撒点。"""
    import numpy as np
    budgets = {"pine": 6800, "rock": 1800, "shrub": 2600, "trunk": 700, "moss": 700}
    counts = {k: 0 for k in budgets}
    attempts = 0

    def stand(x: float, y: float) -> float:
        """林斑密度 0–1：大尺度噪声决定成片的林地与开阔地。"""
        v = wl.fbm(np.array([x]), np.array([y]), octaves=3, scale=1 / 260.0)[0]
        return float(wl.smoothstep(-0.05, 0.35, v))

    while attempts < 160000 and any(counts[k] < budgets[k] for k in budgets):
        attempts += 1
        x = RNG.uniform(wl.TERRAIN_MIN_X + 20, wl.TERRAIN_MAX_X - 20)
        y = RNG.uniform(wl.TERRAIN_MIN_Y + 20, wl.TERRAIN_MAX_Y - 20)
        if any(math.hypot(x - s["center"][0], y - s["center"][1]) < s["radius"] * 1.05 for s in wl.ALL_SITES.values()):
            continue
        if stage.blocked(x, y, 1.0, 4.0):
            continue
        z = ground(x, y)
        if z < 1.2:
            continue
        slope = abs(ground(x + 2.5, y) - z) + abs(ground(x, y + 2.5) - z)
        region = _region(x, y)
        roll = RNG.random()
        surface = ws.surface_at(x, y)
        # 地表分区：沙地上几乎不长树（只有零星枯干与灌丛），碎石坡上石块更多、树更稀，冻原草甸上以灌丛为主。
        density = stand(x, y) * (1.0 - surface["sand"] * 0.95) * (1.0 - surface["scree"] * 0.6) * (1.0 - surface["tundra"] * 0.5)
        if surface["sand"] > 0.5 and roll < 0.85:
            if roll < 0.12 and counts["trunk"] < budgets["trunk"]:
                stage.scatter(VEG + "env.grayharbor.dead-trunk.a.glb", x, y, RNG.uniform(0, 360), RNG.uniform(0.7, 1.1), 0.1)
                counts["trunk"] += 1
            continue
        if surface["scree"] > 0.5 and roll < 0.35 and counts["rock"] < budgets["rock"]:
            asset = RNG.choice(["env.grayharbor.boulder.a", "env.grayharbor.rock-face.b", "env.grayharbor.boulder.a"])
            stage.scatter(VEG + asset + ".glb", x, y, RNG.uniform(0, 360), RNG.uniform(0.8, 2.4), 0.2)
            counts["rock"] += 1
            continue
        if (slope > 2.4 or (region in ("ridge", "windgap") and roll < 0.3)) and counts["rock"] < budgets["rock"]:
            asset = RNG.choice(["env.grayharbor.rock-face.a", "env.grayharbor.rock-face.b", "env.grayharbor.rock-moss.b"])
            stage.scatter(VEG + asset + ".glb", x, y, RNG.uniform(0, 360), RNG.uniform(1.0, 3.6), 0.4)
            counts["rock"] += 1
        elif region == "warmvale" and roll < 0.45 and counts["moss"] < budgets["moss"]:
            stage.scatter(VEG + RNG.choice(["env.grayharbor.rock-moss.a", "env.grayharbor.rock-moss.b"]) + ".glb", x, y, RNG.uniform(0, 360),
                          RNG.uniform(0.8, 1.8), 0.3)
            counts["moss"] += 1
        elif region == "anchorlands" and roll < 0.35 and counts["trunk"] < budgets["trunk"]:
            stage.scatter(VEG + RNG.choice(["env.grayharbor.dead-trunk.a", "env.grayharbor.tree-stump.a"]) + ".glb", x, y, RNG.uniform(0, 360),
                          RNG.uniform(0.8, 1.2), 0.05)
            counts["trunk"] += 1
        elif region in ("ridge", "lowland", "warmvale", "windgap") and roll < density * (0.95 if region == "ridge" else 0.8) \
                and counts["pine"] < budgets["pine"]:
            # 林中：成团栽植，主树周围 1–3 棵小树，形成树丛而不是孤树。
            asset = RNG.choice(["env.grayharbor.conifer.a", "env.grayharbor.conifer.a", "env.grayharbor.conifer.b", "env.grayharbor.conifer.c"])
            stage.scatter(VEG + asset + ".glb", x, y, RNG.uniform(0, 360), RNG.uniform(0.8, 1.4), 0.1)
            counts["pine"] += 1
            for _ in range(RNG.randint(1, 3)):
                ox, oy = x + RNG.uniform(-7, 7), y + RNG.uniform(-7, 7)
                if counts["pine"] < budgets["pine"] and not stage.blocked(ox, oy, 1.0, 4.0) and ground(ox, oy) > 1.2:
                    stage.scatter(VEG + "env.grayharbor.conifer.c.glb", ox, oy, RNG.uniform(0, 360), RNG.uniform(0.6, 1.0), 0.1)
                    counts["pine"] += 1
        elif roll < 0.55 + (1.0 - density) * 0.3 and counts["shrub"] < budgets["shrub"]:
            stage.scatter(VEG + "env.grayharbor.shrub.a.glb", x, y, RNG.uniform(0, 360), RNG.uniform(0.7, 1.5), 0.0)
            counts["shrub"] += 1
        elif counts["trunk"] < budgets["trunk"]:
            stage.scatter(VEG + RNG.choice(["env.grayharbor.dead-trunk.a", "env.grayharbor.tree-stump.a"]) + ".glb", x, y, RNG.uniform(0, 360),
                          RNG.uniform(0.8, 1.2), 0.05)
            counts["trunk"] += 1
    return counts


def main() -> None:
    stage = Stage()
    sites = {
        "grayharbor": build_grayharbor(stage),
        "watergate": build_watergate(stage),
        "orchard": build_orchard(stage),
        "pass": build_pass(stage),
        "archive": build_archive(stage),
        "anchor": build_anchor(stage),
    }
    for name, data in sites.items():
        cx, cy = wl.SITES[name]["center"]
        data["center"] = wl.to_godot(cx, cy, ground(cx, cy))
        data["platformRadius"] = wl.SITES[name]["radius"]
    build_frontier(stage)
    landforms = build_dressing(stage)
    counts = scatter_wilds(stage)
    counts.update(landforms)
    layout = {
        "schemaVersion": 2,
        "coordinateSystem": "godot",
        "assetRoot": "res://Assets/",
        "waterLevel": wl.WATER_LEVEL,
        "reservoirLevel": wl.RESERVOIR["level"],
        "playBounds": [[round(x, 2), round(-y, 2)] for x, y in wl.PLAY_BOUNDS],
        "sites": sites,
        "landmarks": stage.landmarks,
        "city": city_record(stage),
        "walkZones": stage.walk_zones,
        "instances": stage.instances,
        "multimesh": [{"asset": asset, "transforms": transforms} for asset, transforms in sorted(stage.multimesh.items())],
        "lights": stage.lights,
        "vfx": stage.vfx,
        "flags": stage.flags,
        "cables": stage.cables,
    }
    layout["surface"] = ws.build_surface_map(OUTPUT.parent / "surface-map.png")
    OUTPUT.write_text(json.dumps(layout, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("layout", len(stage.instances), "instances", sum(len(v) for v in stage.multimesh.values()), "scatter", counts,
          len(stage.lights), "lights", len(stage.walk_zones), "walk zones")


if __name__ == "__main__":
    main()
