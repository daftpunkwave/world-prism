"""外域三族领地与人类三派前哨的舞台布局总入口，以及外域节点名牌与人类外站的步行区。

核心职责：依次调用巡裔（layout_fauna）、根庭（layout_flora）、泊星者（layout_alien）的领地布局；
          在隘口（砾火）、果园（地生）、锚区（远星）插派系旗作为前哨标识；输出外域名牌 landmarks；
          给人类外站（水闸、果园、隘口）生成步行区（果园与隘口有来访的外族）。
交互契约：build_frontier(stage) 原地写入 stage；三族资产由 build_frontier_hd.py 生成；外域节点不是服务端节点，实例的 site 为 null，
          名牌只用本地化键；锚区的泊星者步行区由 layout_alien 生成。
约束与禁忌：外域据点只是表现，不推导任何关系、通行或贸易结果；营地布局遵循设定（巡裔不建城、根庭建筑是活的、泊星者自发光只在配件）。
"""

from __future__ import annotations

import world_city as wc
import world_layout as wl
from layout_alien import build_alien
from layout_common import Stage, ground
from layout_fauna import build_fauna
from layout_flora import build_flora


def outposts(stage: Stage):
    """人类三派的前哨：隘口（砾火）、果园（地生）、锚区（远星）各插两面派系旗。"""
    for site, faction, offsets in (("pass", "human-independent", ((22, 6), (-26, -14))),
                                   ("orchard", "human-earth-alliance", ((8, -38), (34, -18))),
                                   ("anchor", "human-alien-accord", ((-34, 26), (44, 36)))):
        cx, cy = wl.SITES[site]["center"]
        for dx, dy in offsets:
            stage.flag("council-flag", faction, cx + dx, cy + dy, 6.0)
            stage.prop("props/life/prop.life.street-lamp.b.glb", cx + dx + 1.4, cy + dy, 0, site)


def landmarks() -> list[dict]:
    out = []
    for key, site in wl.OUTER_SITES.items():
        cx, cy = site["center"]
        out.append({"id": key, "nameKey": site["nameKey"], "factionId": site["faction"],
                    "focus": wl.to_godot(cx, cy, ground(cx, cy) + 4.0),
                    "label": wl.to_godot(cx, cy, ground(cx, cy) + (52.0 if key == "observatory" else 30.0)),
                    "radius": site["radius"]})
    return out


def human_walk_zones(stage: Stage):
    """人类外站：水闸工人；果园里地生与来访的根庭园护；隘口的砾火民兵与巡裔向导；锚区门口的灰港来客（锚区内部由 layout_alien 负责）。"""
    zones = [
        ("watergate", ["crowd-gh-worker-a", "crowd-gh-worker-b"], 4, 20.0, "human-grayharbor"),
        ("orchard", ["crowd-gh-worker-b", "crowd-gh-worker-a", "crowd-flora-keeper-a", "crowd-flora-youth-d"], 8, 28.0, "human-earth-alliance"),
        ("pass", ["crowd-gh-militia-a", "crowd-gh-worker-a", "crowd-fauna-guide-b", "crowd-fauna-herder-a"], 7, 20.0, "human-independent"),
        ("anchor", ["crowd-gh-resident-b", "crowd-gh-worker-a", "crowd-alien-envoy-c"], 5, 40.0, "human-alien-accord"),
    ]
    for key, pool, count, radius, faction in zones:
        cx, cy = wl.ALL_SITES[key]["center"]
        if key == "watergate":
            cx -= 26.0
        if key == "anchor":
            # 锚区门口（灰港来路一侧，人类检查站附近）。
            cx, cy = cx - 26.0, cy + 30.0
            radius = 16.0
        nodes, edges = wc.camp_graph(cx, cy, radius)
        stage.walk_zone(key, pool, count, nodes, edges, 1.6, faction=faction)


def build_frontier(stage: Stage):
    build_fauna(stage)
    build_flora(stage)
    build_alien(stage)
    outposts(stage)
    human_walk_zones(stage)
    stage.landmarks.extend(landmarks())
