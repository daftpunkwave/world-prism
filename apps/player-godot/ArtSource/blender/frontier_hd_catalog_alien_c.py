"""外域高精度资产目录：alien-c 组（泊星者残轨场的轨道残骸：坠落系索桁柱、环壳弧段、断轨）。

核心职责：登记本组 3 件资产的构建模块、预算、占地、材质槽上限、埋深与布局备注，供 build_frontier_hd.py 汇总构建。
交互契约：导出 CATALOG: list[Entry]；构建函数在 frontier_hd_alien_c_truss / _ring / _rail 中，均返回 (obj, attachments)。
          键名沿用旧布局（layout_alien.py 以随机朝向放在起伏地面上，碰撞取自网格）。
约束与禁忌：只放数据，不引入 bpy；键名与其他组不重复；备注写布局必须知道的契约。
"""

from __future__ import annotations

from frontier_hd_types import Entry

FACTION = "species-extraterrestrial"
GROUP = "alien-c"

CATALOG = [
    Entry("alien-wreck-truss-a", GROUP, FACTION, "frontier_hd_alien_c_truss", "wreck_truss_a", 22000, (26.0, 16.0), 4, 1.5,
          notes="Fallen hexagonal tether-column section (~22 m) lying along X at ~11 deg: -X end ploughed into an impact berm "
                "(earth to ~2 m), +X torn end raised on a detached core chunk with a cable fan spilling to the ground. "
                "Removed fairing panels stacked on cribbing on the -Y side (socket.work.1). Any yaw works; keep 3 m clear "
                "around the torn end for salvage walkers (socket.work.0). Ground contact is broad (berm + chunk + cables)."),
    Entry("alien-wreck-truss-b", GROUP, FACTION, "frontier_hd_alien_c_ring", "wreck_truss_b", 24000, (31.0, 12.0), 4, 1.5,
          notes="Curved hull segment of an orbital ring standing on edge (leaning), one end buried in a berm, the torn end "
                "resting on the ground; radial ribs face -Y/down, salvage cut window and panel stacks on the -Y side. "
                "Landmark-sized: give it ~6 m of clear ground around; the arch can be walked under near its middle."),
    Entry("alien-rail-segment", GROUP, FACTION, "frontier_hd_alien_c_rail", "rail_segment", 12000, (25.0, 7.0), 4, 1.0,
          notes="Snapped climber-rail beam (1.6 x 1.2 m) along X on hex cribbing; the short part is jack-knifed up onto the "
                "long part at the break (socket.work.0 beside the break). Clean starfarer cut faces at both far ends, a cut "
                "section lies on cribbing on the -Y side."),
]
