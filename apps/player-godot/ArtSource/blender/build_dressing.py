"""灰港城郊、旧战场与荒野的世界装点资产批量构建（输电塔、管廊、旧堤、码头、沉船、集装箱、油罐、风泵、温室、棚屋、残车、
地堡、堑壕、坦克残骸、断讯站、废楼、纪念石堆、无线电桅杆、岩丘、雪丘、冰脊）。

核心职责：按目录逐件生成 GLB（每件从空场景开始，可复现），写出 model.json（面数、占地、高度、材质、子节点、挂点、导线挂点、
          拼接轴与碰撞建议）与材质绑定表；设置 WP_PREVIEW=1 时渲染单件 3/4 斜视图与拼版 ArtSource/work/previews/dressing-sheet.png。
交互契约：输出 Player.Godot/Assets/buildings/<id>/<id>.glb 与同目录 model.json；运行方式
          blender -b --factory-startup -P ArtSource/blender/build_dressing.py；环境变量 WP_DRESSING_ONLY=<id,id> 只构建子集。
约束与禁忌：只写本批装点资产与其 mat.bld.<id>.* 材质条目，不改动既有资产与既有材质绑定；轴心在底面中心、+Z（glTF）为正面。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_frontier as bf  # noqa: E402；脚本先设置导入目录，再加载构建模块
import dressing_battle as battle  # noqa: E402；脚本先设置导入目录，再加载构建模块
import dressing_harbor as harbor  # noqa: E402；脚本先设置导入目录，再加载构建模块
import dressing_lines as lines  # noqa: E402；脚本先设置导入目录，再加载构建模块
import dressing_nature as nature  # noqa: E402；脚本先设置导入目录，再加载构建模块
import dressing_rural as rural  # noqa: E402；脚本先设置导入目录，再加载构建模块
import dressing_ruins as ruins  # noqa: E402；脚本先设置导入目录，再加载构建模块
import dressing_yard as yard  # noqa: E402；脚本先设置导入目录，再加载构建模块
import frontier_preview as preview  # noqa: E402；脚本先设置导入目录，再加载构建模块
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块

PREVIEW_DIR = wp.ART_SOURCE_DIR / "work" / "previews"
CABLE = "socket.cable."

CATALOG = [
    ("pylon-lattice", "town", "dressing_lines.py", lines.pylon_lattice),
    ("pylon-wood", "town", "dressing_lines.py", lines.pylon_wood),
    ("pipe-run", "town", "dressing_lines.py", lines.pipe_run),
    ("signal-mast", "battlefield", "dressing_lines.py", lines.signal_mast),
    ("dyke-wall", "town", "dressing_harbor.py", harbor.dyke_wall),
    ("harbor-pier", "town", "dressing_harbor.py", harbor.harbor_pier),
    ("trawler-wreck", "town", "dressing_harbor.py", harbor.trawler_wreck),
    ("container-stack", "town", "dressing_yard.py", yard.container_stack),
    ("fuel-tank-farm", "town", "dressing_yard.py", yard.fuel_tank_farm),
    ("windmill-pump", "town", "dressing_yard.py", yard.windmill_pump),
    ("greenhouse-tunnel", "town", "dressing_rural.py", rural.greenhouse_tunnel),
    ("farm-shed", "town", "dressing_rural.py", rural.farm_shed),
    ("cart-wreck", "town", "dressing_rural.py", rural.cart_wreck),
    ("memorial-cairn", "battlefield", "dressing_rural.py", rural.memorial_cairn),
    ("bunker-ruin", "battlefield", "dressing_battle.py", battle.bunker_ruin),
    ("trench-segment", "battlefield", "dressing_battle.py", battle.trench_segment),
    ("tank-hulk", "battlefield", "dressing_battle.py", battle.tank_hulk),
    ("relay-substation-ruin", "battlefield", "dressing_ruins.py", ruins.relay_substation_ruin),
    ("ruin-building-a", "battlefield", "dressing_ruins.py", ruins.ruin_building_a),
    ("ruin-building-b", "battlefield", "dressing_ruins.py", ruins.ruin_building_b),
    ("rock-outcrop-a", "nature", "dressing_nature.py", nature.rock_outcrop_a),
    ("rock-outcrop-b", "nature", "dressing_nature.py", nature.rock_outcrop_b),
    ("snowdrift-a", "nature", "dressing_nature.py", nature.snowdrift_a),
    ("snowdrift-b", "nature", "dressing_nature.py", nature.snowdrift_b),
    ("ice-ridge", "nature", "dressing_nature.py", nature.ice_ridge),
]


def cable_anchors(sockets) -> dict:
    """导线挂点按侧分组并按序号排列：-X 侧为 socket.cable.w<i>，+X 侧为 socket.cable.e<i>；同序号两侧为同一根导线。"""
    sides = {"-X": [], "+X": []}
    for s in sorted((s for s in sockets if s.name.startswith(CABLE)), key=lambda s: (s.name[len(CABLE)], int(s.name[len(CABLE) + 1:]))):
        sides["-X" if s.name[len(CABLE)] == "w" else "+X"].append(bf.to_gltf(s.matrix_world.translation))
    return sides


def build_one(asset_id: str, category: str, module: str, factory) -> tuple[dict, list]:
    wp.reset_scene()
    obj, extra = factory()
    bpy.context.view_layer.update()
    children = extra.pop("children", [])
    sockets = extra.pop("sockets", [])
    meshes = [obj, *children]
    folder = wp.GODOT_ASSETS_DIR / "buildings" / asset_id
    glb = folder / f"{asset_id}.glb"
    wp.export_glb([obj, *children, *sockets], glb)
    lo, hi, bottom = bf.measure(meshes, min(0.0, extra.get("waterLevel", 0.0)))
    materials = list(dict.fromkeys(m.name for o in meshes for m in o.data.materials))
    triangles = sum(wp.triangle_count(o) for o in meshes)
    record = {
        "assetId": f"bld.{asset_id}",
        "category": category,
        "file": wp.relpath_from_assets(glb),
        "triangles": triangles,
        "footprintMeters": {"x": round(hi.x - lo.x, 2), "z": round(hi.y - lo.y, 2)},
        "heightMeters": round(hi.z, 2),
        "buriedDepthMeters": round(-bottom, 2),
        "materials": materials,
        "materialSlots": len(materials),
        "nodes": {o.name: {"triangles": wp.triangle_count(o), "parent": o.parent.name if o.parent else None,
                           "origin": bf.to_gltf(o.matrix_world.translation)} for o in meshes},
        "sockets": {s.name: bf.to_gltf(s.matrix_world.translation) for s in sockets},
        "pivot": "ground center at (0,0,0); geometry below y=0 is meant to sit inside the terrain",
        "forward": "+Z in glTF (front faces south in the layout)",
        "coordinates": "positions in glTF/Godot local space, meters, Y up",
        "lod": "lod0; engine auto-LOD on import",
        "license": bf.LICENSE,
        "source": f"ArtSource/blender/build_dressing.py ({module}, dressing_kit.py, frontier_kit.py, frontier_finish.py)",
        **extra,
    }
    anchors = cable_anchors(sockets)
    if anchors["-X"]:
        record["cableAnchors"] = anchors["-X"] + anchors["+X"]
        record["cableAnchorsBySide"] = anchors
        record["cableNote"] = ("conductors run along glTF X; connect the +X anchor i of one support to the -X anchor i of the next; "
                               "cableAnchors lists the -X side first, then the +X side")
    wp.write_model_json(folder / "model.json", record)
    return record, meshes


def main() -> None:
    only = {s.strip() for s in os.environ.get("WP_DRESSING_ONLY", "").split(",") if s.strip()}
    show = wp.env_flag("WP_PREVIEW")
    rendered = []
    for asset_id, category, module, factory in CATALOG:
        if only and asset_id not in only:
            continue
        record, meshes = build_one(asset_id, category, module, factory)
        footprint = record["footprintMeters"]
        print(f"built {asset_id} tris={record['triangles']} footprint={footprint['x']}x{footprint['z']} "
              f"height={record['heightMeters']} materials={record['materialSlots']}")
        if show:
            path = PREVIEW_DIR / "dressing" / f"{asset_id}.png"
            preview.render(f"{asset_id}  {record['triangles']} tris", meshes, path, min(0.0, record.get("waterLevel", 0.0)))
            rendered.append(path)
    wp.write_material_bindings()
    if show and rendered and not only:
        wp.reset_scene()
        preview.contact_sheet(rendered, PREVIEW_DIR / "dressing-sheet.png")


if __name__ == "__main__":
    main()
