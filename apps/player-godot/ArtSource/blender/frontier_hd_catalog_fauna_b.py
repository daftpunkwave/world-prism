"""外域高精度资产目录（fauna-b 组）：巡裔半地下石屋、迁徙皮帐（两款）、椭圆畜栏、肉干晾架、干砌石墙段。

核心职责：登记 fauna-b 组各资产的构建函数、面数预算、占地、材质槽上限、埋深与布局须知，供 build_frontier_hd.py 汇总构建。
交互契约：导出 CATALOG: list[Entry]；构建模块均以 frontier_hd_fauna_b_ 为前缀，函数返回 kit_hd.finish_hd 的 (对象, 附件)。
约束与禁忌：只放数据，不引入 bpy；盛行风自西（−X）吹来，入口/开口一律在背风的东或东南侧；正面朝 −Y。
"""

from __future__ import annotations

from frontier_hd_types import Entry

GROUP, FACTION = "fauna-b", "species-fauna"

CATALOG = [
    Entry("fauna-stone-hut", GROUP, FACTION, "frontier_hd_fauna_b_hut", "stone_hut", 20000, (11.0, 11.0), 4, 1.2,
          notes="semi-subterranean winter house; pit floor at -0.9 m, sunken entry passage on the south-east (lee) side with "
                "steps from ground level down to -0.8 m at socket.door (tunnel mouth threshold); if the terrain can be cut, "
                "lower it inside the stair trench, otherwise the parapets + hide tunnel still read as the entrance. "
                "Windward (west, -X) side is banked with earth and shielded by a curved windbreak wall; keep -X toward the "
                "prevailing wind when possible. Spacing >= 3 m between huts; hearth glow = inner doorway, smoke-hole rim, "
                "embers inside."),
    Entry("fauna-hide-tent", GROUP, FACTION, "frontier_hd_fauna_b_tent", "hide_tent", 9000, (7.5, 7.5), 4, 0.4,
          notes="family migratory tent (~6 m), wind-shaped: long low windward tail toward -X, steep lee end with the door "
                "facing ESE (about -32 deg from +X) under a two-pole hide awning; guy ropes reach ~1 m beyond the hide skirt. "
                "Hearth glow = embers + lit inner wall seen through the door; smoke from the top vent."),
    Entry("fauna-hide-tent-b", GROUP, FACTION, "frontier_hd_fauna_b_tent", "hide_tent_b", 6000, (5.0, 5.0), 4, 0.4,
          notes="improvised two-person ridge lean-to (~4 m): ridge pole grounded at -X, open high end at +X on a crossed "
                "bipod with a propped hide flap; small open campfire in front (socket.fire.0, embers glow), bone sled beside. "
                "Place 2-5 m from family tents, opening away from the wind."),
    Entry("fauna-pen", GROUP, FACTION, "frontier_hd_fauna_b_pen", "pen", 20000, (20.0, 14.0), 3, 0.5,
          notes="oval pack-beast enclosure (~18 x 12 m): low dry-stone wall topped with wattle and lashed rails; hide-lashed "
                "pole gate in the -Y wall at socket.door (outside); turf-roofed windbreak shelter built into the west (-X) "
                "wall, open toward the interior, its turf banked down the outside of the wall - keep -X toward the "
                "prevailing wind. Interior is open walkable ground: socket.beast.0..3 = where pack beasts stand "
                "(0,1 under the shelter), socket.work.0 = water trough, socket.work.1 = covered fodder pile."),
    Entry("fauna-drying-rack", GROUP, FACTION, "frontier_hd_fauna_b_works", "drying_rack", 8000, (8.5, 3.5), 4, 0.4,
          notes="~7.5 m row of bone-and-pole A-frames along local X: smoke trench with embers under the west (-X) end "
                "(socket.fire.0) so the west wind carries smoke along the meat strips; stretched hides on bent hoops in "
                "the middle/east bays; baskets and work spots on the -Y side (socket.work.0 smoking end, socket.work.1 hides). "
                "Keep -X upwind when possible; leave ~1.5 m free on the -Y side."),
    Entry("fauna-stone-wall", GROUP, FACTION, "frontier_hd_fauna_b_works", "stone_wall", 5000, (8.7, 2.2), 2, 0.5,
          notes="one 8.2 m dry-stone segment centred on the pivot along local X (outer side = -Y): turf cap, a few upright "
                "slabs, short-stake brush snow fence along the outer top edge. Ends are toothed by alternating courses "
                "(+-0.2 m) so identical segments placed every 8.2 m (tangent to a circle) interlock; height ~1.25 m "
                "with turf, ~1.55 m with the fence; base 1.5 m thick."),
]
