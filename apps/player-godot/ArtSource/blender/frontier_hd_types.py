"""外域三族领地高精度资产的目录条目类型（供 frontier_hd_catalog_*.py 与 build_frontier_hd.py 共用）。

核心职责：定义 Entry——资产键、所属组与阵营、构建模块与函数、面数预算、占地上限、材质槽上限与允许埋深。
交互契约：各组目录模块导出 CATALOG: list[Entry]；构建函数返回 (主对象, 附件列表)，附件为 socket.* 空物体与可选 Detail 子网格。
约束与禁忌：只放数据定义，不引入 bpy，便于在普通 Python 中读取目录做布局估算。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entry:
    key: str                      # 资产键：输出 buildings/<key>/<key>.glb，对象名 bld.<key>
    group: str                    # 构建组（fauna-a / fauna-b / flora-a / flora-b / alien-a / alien-b）
    faction: str                  # 派系身份：species-fauna / species-flora / species-extraterrestrial
    module: str                   # 构建模块名（ArtSource/blender/<module>.py）
    function: str                 # 构建函数名，返回 (obj, attachments)
    budget: int                   # LOD0 三角面上限（含 Detail）
    footprint: tuple[float, float]  # 地面 0.25 米以上部分的 X×Y 上限（米）
    slots: int = 3                # 材质槽上限（含发光槽）
    bury: float = 0.6             # 允许埋入地下的最大深度（米），用于不平地面上的裙边、池底、洞底
    kwargs: dict = field(default_factory=dict)
    notes: str = ""               # 布局需要知道的约定（桥面剖面、洞口、步行面高度等），写入 model.json
