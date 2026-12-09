"""外域高精度资产目录：alien-b 组（泊星者锚区的居住舱、管廊、粮仓、地面甲板、锚桩与天线阵列）。

核心职责：登记本组 6 件资产的构建模块、预算、占地、材质槽上限、埋深与布局备注，供 build_frontier_hd.py 汇总构建。
交互契约：导出 CATALOG: list[Entry]；构建函数分别在 frontier_hd_alien_b_hab / _deck / _granary / _antenna 中，均返回 (obj, attachments)。
约束与禁忌：只放数据，不引入 bpy；键名与其他组不重复；备注写布局必须知道的契约（对接点、拼铺间距、步行面高度）。
"""

from __future__ import annotations

from frontier_hd_types import Entry

FACTION = "species-extraterrestrial"
GROUP = "alien-b"

CATALOG = [
    Entry("alien-module-hab", GROUP, FACTION, "frontier_hd_alien_b_hab", "module_hab", 16000, (12.0, 6.5), 4, 0.5,
          notes="Living pod: capsule 10 m long along local X, axis z=3.2, floor ~2.0 m. Docking collar faces at x=-5.0/+5.0 "
                "(socket.link.0/1 at (+-5, 3.2, 0) in glTF); a tube walkway (10 m) mates face-to-face, so pods chained in a row "
                "are 20 m apart center-to-center along X. Airlock on -Y (glTF +Z) side, fold-down stair runs along +X; "
                "socket.door is at the stair foot. Keep 1.5 m free in front of the stair."),
    Entry("alien-tube-walkway", GROUP, FACTION, "frontier_hd_alien_b_hab", "tube_walkway", 6000, (10.2, 3.2), 3, 0.4,
          notes="Enclosed tube segment x=-5.0..+5.0 exactly, axis z=3.2, outer diameter 2.4, collar faces at the ends mate the "
                "pod collars (socket.link.0/1). Place it so its socket.link.0 coincides with a pod's socket.link.1. Single support "
                "pylon at x=0 (ground contact only there); interior floor z=2.3."),
    Entry("alien-granary", GROUP, FACTION, "frontier_hd_alien_b_granary", "granary", 26000, (14.0, 10.0), 4, 0.6,
          notes="Three sealed silos (8.2 / 10.6 / 13.0 m) on a shared 2.9 m plinth; airlock door on -Y (socket.door); "
                "loading cradle with two sealed cases at front right (socket.work.0); control pedestal left of the door "
                "(socket.work.1). Leave 3 m clear in front (-Y)."),
    Entry("alien-deck", GROUP, FACTION, "frontier_hd_alien_b_deck", "deck", 3500, (14.0, 12.2), 3, 1.0,
          notes="Regular hexagon ground plate: across-flats 12.0 m (circumradius 6.928), vertex on +X, flats facing +-Y; "
                "walking surface flat at z=0.25 (glTF y=0.25); nothing above 0.26 m. Tile on a hex grid with center spacing 12.0 m "
                "(neighbors at bearings 90, 150, 210, 270, 330, 30 deg); rotate by multiples of 60 deg for variety. Skirt to -0.9 m."),
    Entry("alien-pylon", GROUP, FACTION, "frontier_hd_alien_b_deck", "pylon", 9000, (4.5, 4.5), 3, 0.6,
          notes="Anchor/energy pylon 10.75 m. Child node 'Rotor' (origin on the pylon axis at the ground, i.e. the asset origin) "
                "holds three glowing rings with spokes and its sleeve: spin it slowly about the vertical axis (~6-10 deg/s). "
                "socket.glow.0 at the emitter tip. Three cable sockets on the base at bearings 270/30/150 deg (Blender)."),
    Entry("alien-antenna-array", GROUP, FACTION, "frontier_hd_alien_b_antenna", "antenna_array", 16000, (10.0, 8.0), 4, 0.6,
          notes="Phased-array tower + steerable dish on a yoke on a hex base (deck at z=0.45); the dish faces -Y (glTF +Z) and "
                "up; equipment cabinet with status lights at the front (socket.work.0 on the deck in front of it)."),
]
