"""外域高精度资产目录 · flora-b 组（根庭苔庭：根室两种、菌棚、根拱门、粮仓、园圃、路边发光根灯）。

核心职责：登记本组资产的构建模块、函数、面数预算、占地、材质槽上限与埋深，并写明布局需要知道的约定。
交互契约：build_frontier_hd.py 自动发现本模块的 CATALOG；WP_GROUP=flora-b 只建本组；各构建函数返回 (bld.<key> 对象, 附件)。
约束与禁忌：只放数据，不引入 bpy；键名全局唯一；预算与占地按设计任务书，不随意放宽。
"""

from __future__ import annotations

from frontier_hd_types import Entry

GROUP = "flora-b"
FACTION = "species-flora"

CATALOG = [
    Entry("flora-root-chamber", GROUP, FACTION, "frontier_hd_flora_b_chamber", "root_chamber", 20000, (12.0, 12.0), slots=4, bury=1.0,
          notes="half-buried living root house, door porch faces +Z (front); interior floor sunk ~0.8 m below ground; "
                "spore puffs at socket.spore.0 (breathing vent); shelf-fungus steps climb the -X flank; space 3 m clear around"),
    Entry("flora-root-chamber-b", GROUP, FACTION, "frontier_hd_flora_b_chamber", "root_chamber_b", 15000, (9.0, 9.0), slots=4,
          bury=1.0,
          notes="taller, narrower root house with a fused side lobe at back-right (+X, -Z in glTF); door porch faces +Z; "
                "mix with flora-root-chamber in rings around the moss court"),
    Entry("flora-fungus-canopy", GROUP, FACTION, "frontier_hd_flora_b_fungus", "fungus_canopy", 22000, (13.0, 13.0), slots=4,
          bury=0.5,
          notes="giant-fungus drying/harvest grove; open on all sides, work area under the caps faces +Z; "
                "socket.glow.0 under the big parasol gills, spores fall at socket.spore.*"),
    Entry("flora-root-arch", GROUP, FACTION, "frontier_hd_flora_b_arch", "root_arch", 11000, (10.0, 4.5), slots=4, bury=0.6,
          notes="living gateway: walk axis along Z through socket.door, clear passage 3.5 m wide x >= 5 m high; "
                "span along X; place across a path, columns need 1 m clear on both sides"),
    Entry("flora-root-granary", GROUP, FACTION, "frontier_hd_flora_b_granary", "root_granary", 22000, (13.0, 11.0), slots=4,
          bury=0.6,
          notes="cluster of storage tubers held in a root net; root ramp rises from the front (+Z) to the hatch of the largest tuber; "
                "produce baskets at the base (+Z side)"),
    Entry("flora-garden-bed", GROUP, FACTION, "frontier_hd_flora_b_garden", "garden_bed", 14000, (14.0, 8.0), slots=4, bury=0.4,
          notes="curving root-rimmed planting terraces stepping up toward -Z (back); runnels run along X; "
                "keeper's bench at the +X end; place on flat wet ground, may sit next to water"),
    Entry("flora-glow-post", GROUP, FACTION, "frontier_hd_flora_b_arch", "glow_post", 2500, (1.6, 1.6), slots=3, bury=0.3,
          notes="path lantern grown from a root; pod hangs toward +Z (front) - turn the front toward the path; spacing 6-9 m"),
]
