"""外域高精度资产目录（fauna-c 组）：巡裔灰角渡口（冰河上的干砌卵石堤道与绳渡站）。

核心职责：登记 fauna-c 组资产的构建函数、面数预算、占地、材质槽上限、埋深与布局须知，供 build_frontier_hd.py 汇总构建。
交互契约：导出 CATALOG: list[Entry]；构建模块以 frontier_hd_fauna_c_ 为前缀，函数返回 kit_hd.finish_hd 的 (对象, 附件)。
约束与禁忌：只放数据，不引入 bpy；盛行风自西（−X）吹来；渡口的原点在岸边、正面（−Y）朝河心。
"""

from __future__ import annotations

from frontier_hd_types import Entry

GROUP, FACTION = "fauna-c", "species-fauna"

CATALOG = [
    Entry("fauna-ferry-landing", GROUP, FACTION, "frontier_hd_fauna_c_ferry", "ferry_landing", 26000, (14.0, 24.0), 4, 0.8,
          notes="Greyhorn ford station. Origin on the river bank, -Y toward the river: frozen river ice (z~-0.05) from y<-1, "
                "bank rising +Y at ~0.2 (bank props sit on z=0.2*y). Dry-stone boulder causeway along local Y on axis "
                "x~0 (x=+0.05 at y=+4.1 curving to x=-0.95 at y=-11.0), 3.0 m wide on the ice, 4.1 m at the root; walk "
                "surface (paving top) z = 0.80 from y=+3.3 to y=-6.9 (on the bank it follows the slope: 0.2*y+0.14 for "
                "y>3.3, path continues as stepping stones up to socket.door at y=+9.55), then a slipway descending to "
                "z~0.22 at the round head (y=-11...-12.5). Ford gate at y=+2.9: two 3 m poles on the causeway edges with a "
                "strip line between them (lowest strip ~2.1 m above the walk surface). A hide boat lies on the slipway "
                "(y -7.15...-12.2) under a 6.2 m "
                "rope-ferry tripod; the tow rope drops to the ice at y=-12.7 (footprint edge) - continue the ferry line "
                "straight across the river along -Y from x~-0.4. Winter ice-crossing line: rag-flagged stakes with a "
                "lifeline from the bank cairn at (2.5,-0.55) to (5.8,-11.8) - continue it diagonally across the ice. "
                "Keep ~3 m clear around; nothing else on the causeway or slipway."),
]
