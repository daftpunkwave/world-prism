"""flora-a 组（根庭苔庭中枢与深根井）HD 资产目录：大根厅、藤桥、深根井、幼体池。

核心职责：登记本组四件资产的构建模块、面数预算、占地、材质槽上限、允许埋深与布局约定（notes 写入 model.json）。
交互契约：build_frontier_hd.py 自动发现本模块并读取 CATALOG；构建函数均返回 (bld.<key> 对象, 附件)。
约束与禁忌：只放数据，不引入 bpy；不改其他组目录；藤桥桥面剖面为布局与地形的硬约定，改动须同步通知布局。
"""

from frontier_hd_types import Entry

GROUP = "flora-a"
FACTION = "species-flora"

CATALOG = [
    Entry("flora-great-root", GROUP, FACTION, "frontier_hd_flora_a_hall", "great_root", 115000, (40.0, 40.0), 4, 2.2,
          notes="Root-network hub and gardeners' council (园护会) at the center of the moss-court island. Entrance faces -Y "
                "(glTF +Z): pointed root-arch porch 3 arches deep, door opening ~3.6 m wide x 5.7 m, porch mouth at y=-13.9. "
                "Island plateau radius ~14 m at z=0; buttress and stilt roots cross the shore at r 14-15 and dip into the "
                "lagoon to z -2.0 at r 17-19.5 (water surface z -0.9, channel bed z -2.0). Hall is a 21 m wide bulb, "
                "oculus ring at z 20, frond crown peak ~24 m. Four ground conduits (at -22.5, -157.5, 45, 135 deg from +X) "
                "run to node posts at r 12.6 and continue into the water. Interior floor is modeled (z 0.06-0.08); keep "
                "terrain inside r 8.5 at or below z 0. socket.seat.0-3 under the porch, 4-5 on benches flanking the porch mouth."),
    Entry("flora-root-bridge", GROUP, FACTION, "frontier_hd_flora_a_bridge", "root_bridge", 26000, (24.0, 5.5), 3, 2.2,
          notes="Living root bridge (藤桥). Span along local X (glTF X); abutment root masses at |x| 9-11.5 sit on banks at z 0. "
                "Walking surface centerline z(x) = 0.35 + 2.0*(1-(x/10.5)^2) for |x| <= 10.5 (+-5 cm), i.e. 0.35 m at the "
                "bank ends and 2.35 m at midspan; moss tread walkable width 2.1 m (y -1.05..1.05); handrail roots ~1.0 m "
                "above the deck at y +-1.3. Aerial roots drop from the arch to z -2.2 (channel bed z -2.0, water z -0.9); "
                "clear water under the deck for |x| < 7. Banks should be at z 0 for |x| >= 9."),
    Entry("flora-deep-well", GROUP, FACTION, "frontier_hd_flora_a_well", "deep_well", 60000, (26.0, 26.0), 4, 3.0,
          notes="Geothermal deep-root well (深根井) and nursery. Steaming shaft inner radius ~2.25 m, dark walls down to "
                "z -3.0; the shaft mouth sits on a cream mineral mound (rim z ~1.4). Terrain inside r 2.3 must be lowered "
                "below z -0.5 or hidden, otherwise it caps the shaft. Terraced warm pools step down toward the front (-Y) "
                "and the east; the cool side (+Y) carries fungus shelves. Root cage arches over the shaft to ~13.5 m."),
    Entry("flora-nursery-pool", GROUP, FACTION, "frontier_hd_flora_a_pool", "nursery_pool", 26000, (14.0, 12.0), 4, 0.6,
          notes="Nursery pool (幼体池): round warm pool ~10 m across, water surface z 0.3 held above local ground by a "
                "raised root rim (rim top ~0.6). Root canopy arches over the back (+Y) half; open front (-Y) with the "
                "keeper's bench at the front-right outside the rim. Place on flat ground (pool floor reaches z -0.55)."),
]
