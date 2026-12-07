"""外域高精度资产目录（alien-a 组）：泊星者降落锚区的议会、主工坊与观测塔。

核心职责：登记三件资产的构建模块、函数、面数预算、占地上限、材质槽上限与允许埋深，以及布局需要知道的约定。
交互契约：由 build_frontier_hd.py 自动发现并读取 CATALOG；对象名 bld.<key>，构建函数返回 (主对象, 附件)。
约束与禁忌：只放数据，不引入 bpy；预算与占地由总负责人分配，改动需同步布局。
"""

from __future__ import annotations

from frontier_hd_types import Entry

FACTION = "species-extraterrestrial"

CATALOG: list[Entry] = [
    Entry("alien-council", "alien-a", FACTION, "frontier_hd_alien_a_council", "council", 115000, (36.0, 36.0), 4, 0.8,
          notes="Hex plaza (top +0.35 m, 33 m corner-to-corner) under a 22 m lens chamber held ~10-13 m up by three "
                "curved pylons; spiral ramp foot at the front (-Y, glTF +Z) edge of the plaza (socket.door). Leave the "
                "plaza perimeter walkable; keep 8 m clear in front of the ramp foot. Lens top crown reaches ~27 m."),
    Entry("alien-workshop", "alien-a", FACTION, "frontier_hd_alien_a_workshop", "workshop", 85000, (36.0, 24.0), 4, 0.8,
          notes="Telescoping arch-rib shell 28 m wide, open bay faces front (-Y, glTF +Z) and leans back; crane rails "
                "run 5 m out of the bay on two legs - keep ~10 m clear in front of the bay. Annex with heat-exchanger "
                "fins and ground conduits on +X. Floor at +0.15 m."),
    Entry("alien-observation-tower", "alien-a", FACTION, "frontier_hd_alien_a_tower", "observation_tower", 38000,
          (11.0, 11.0), 4, 0.6,
          notes="~37 m spire on a tripod. Child node 'Scanner' (origin on the spire axis) must be rotated slowly about "
                "local Y (glTF up) by the engine; its graduated boom sweeps a circle of radius ~5.3 m at ~27 m height. "
                "Maintenance hatch faces front (-Y, glTF +Z)."),
]
