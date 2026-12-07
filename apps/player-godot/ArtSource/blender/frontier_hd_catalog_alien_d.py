"""外域高精度资产目录：alien-d 组（泊星者残轨场的回收门式起重机与核心托架）。

核心职责：登记本组 2 件资产的构建模块、预算、占地、材质槽上限、埋深与布局备注，供 build_frontier_hd.py 汇总构建。
交互契约：导出 CATALOG: list[Entry]；构建函数在 frontier_hd_alien_d_crane / frontier_hd_alien_d_core 中，均返回 (obj, attachments)。
约束与禁忌：只放数据，不引入 bpy；键名与其他组不重复（alien-gantry-crane 沿用旧键，旧 build_frontier.py 会自动跳过）。
"""

from __future__ import annotations

from frontier_hd_types import Entry

FACTION = "species-extraterrestrial"
GROUP = "alien-d"

CATALOG = [
    Entry("alien-gantry-crane", GROUP, FACTION, "frontier_hd_alien_d_crane", "gantry_crane", 26000, (20.0, 10.0), 4, 0.6,
          notes="Salvage gantry: span along local X (A-frame legs at x=+-7.6, feet at y=+-3.4 with outrigger pads), twin box "
                "girders on top (~15.6 m), trolley + magnetic lifter at x=+1.2 holding a wreck panel ~3.6-4.5 m above ground "
                "(keep the 4.5 x 3 m area under it free). Front (-Y, glTF +Z): operator-pod ladder at x=-5.6 (socket.work.0) "
                "and hex power unit at x=+5.5 (socket.work.1) with cable drums. Walkway on the back girder. Place along the "
                "rail-yard track with the span parallel to it; 4 m clearance around."),
    Entry("alien-core-cradle", GROUP, FACTION, "frontier_hd_alien_d_core", "core_cradle", 12000, (9.0, 9.0), 4, 0.5,
          notes="Sealed cradle for a recovered orbital core: hex plinth (across flats 5.2 m, deck z=0.62), rib cage to 4.8 m, "
                "ring of low warning posts at r=3.95 m with the monitoring pylon (sensor eye facing outward, left-front). "
                "Inspection spots at the plinth front (socket.work.0, beside the console) and back (socket.work.1). "
                "Put 1-3 of them near the crane in the rail yard; keep paths outside the post ring."),
]
