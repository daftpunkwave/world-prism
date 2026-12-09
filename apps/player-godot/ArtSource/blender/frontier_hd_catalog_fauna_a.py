"""外域高精度资产目录：巡裔 A 组（岩洞聚居、岩棚、议事场、营门、路标杆）。

核心职责：登记 fauna-a 组五件资产的构建模块、函数、面数预算、占地上限、材质槽上限、允许埋深与布局约定。
交互契约：build_frontier_hd.py 自动发现本模块并读取 CATALOG；各构建函数返回 (bld.<key> 对象, 附件)。
约束与禁忌：只放数据，不引入 bpy；键名全局唯一；布局约定写在 notes 里随 model.json 导出。
"""

from __future__ import annotations

from frontier_hd_types import Entry

GROUP = "fauna-a"
FACTION = "species-fauna"

CATALOG = [
    Entry("fauna-cave-dwelling", GROUP, FACTION, "frontier_hd_fauna_a_cave", "cave_dwelling", 95000, (36.0, 20.0), 4, 2.0,
          notes="natural rock massif (tor) with 3 lived-in caves on its front (-Y local / +Z glTF): main cave 4.5x3.2 m with "
                "hide porch and tusk arch, small east cave, upper cave on a west ledge reached by a notched-log ladder. "
                "Back (+Y local) and both ends step down to ground: can stand free or have its back pushed into a rising slope "
                "(keep the front 8 m clear). Massif is highest/thickest at local -X: orient local -X toward the prevailing "
                "west wind (front facing south/south-east) so windbreak walls sit on the windward side. Hearth slot glows at "
                "cave backs, an inner ember bed and the two smoke clefts; fire pit at socket.fire.0 in the lee yard."),
    Entry("fauna-rock-shelter", GROUP, FACTION, "frontier_hd_fauna_a_shelter", "rock_shelter", 32000, (16.0, 11.0), 4, 1.5,
          notes="undercut layered boulder (5.6 m high) with one shallow cave (3 m wide, 2.5 m high, 2.6 m deep) under a 1.2 m "
                "rock brow on its front (-Y local / +Z glTF). Back (+Y) is buried in a gravel slope and can lean into terrain. "
                "Thickest side and the curved windbreak wall are at local -X: orient -X toward the prevailing west wind. "
                "Keep ~4 m clear in front (fire ring at socket.fire.0). Usable alone along trails or in groups of 2-3 "
                "(vary yaw +-20 deg); hearth slot = cave back wall, ember bed and the smoke cleft in the brow."),
    Entry("fauna-council-ring", GROUP, FACTION, "frontier_hd_fauna_a_council", "council_ring", 42000, (28.0, 28.0), 4, 0.6,
          notes="enclosed council ground of the three clans: 18 leaning standing stones on a 12 m radius (portal stones and the "
                "two behind the elders carry carved route grooves), low dry-stone windbreak bank on the local -X half, entrances "
                "at local +X (socket.door.0) and local -Y (socket.door.1) marked by bone poles with wind-strip lines. Elders' fur "
                "seats (socket.seat.0..2: grey-horn skull, long-tail plaited cords, broken-wind feather strips) under a hide "
                "awning on the -X/+Y side; 5 more seats around the central fire (socket.fire.0, embers = hearth slot) and a "
                "speaking stone. Orient local -X toward the prevailing west wind; keep paths to both entrances open."),
    Entry("fauna-gate", GROUP, FACTION, "frontier_hd_fauna_a_markers", "gate", 12000, (8.5, 3.5), 3, 0.6,
          notes="camp gateway: two whale-like ribs rising from cairns at local x=+-2.95, crossing and lashed at ~5.2 m; "
                "walkable passage 4.4 m wide x 3.5 m clear along local Y through the origin (socket.door). Place across the "
                "path into the camp with the passage axis along the path; pairs well with two fauna-route-pole 3-5 m outside."),
    Entry("fauna-route-pole", GROUP, FACTION, "frontier_hd_fauna_a_markers", "route_pole", 4500, (2.4, 2.4), 3, 0.4,
          notes="route marker (路标): cairn, driftwood pole extended with a lashed bone, antler crown at ~5 m, two cross-bars "
                "with hide bags, bells, knotted route cords and wind strips (blow toward local +X = east). Place in pairs at "
                "gates and singly along trails every 25-40 m; any yaw (keep +X roughly downwind for the strips)."),
]
