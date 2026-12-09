"""批量生成并导出第二批外环/边环生产建筑：预制件厂、采石场、矿井、猎棚、废墟回收场、水站、车库。

核心职责：调用 buildings_works2（矿井）/ _plant / _quarry / _yard / _small / _utility 的各类型函数，每个资产从空场景开始单独导出 GLB
          （根节点 bld.<id>.t1.lod0，连同子节点与 socket.* 挂点），写出 model.json（面数、材质、占地、高度、子节点、挂点、旋转轴、
          地形开挖与来源），最后合并写入材质绑定表；设置 WP_PREVIEW=1 时渲染正面与背面 3/4 斜视预览。
交互契约：输出 Player.Godot/Assets/buildings/<id>/bld.<id>.t1.lod0.glb 与同名 .model.json；预览写到 ArtSource/work/previews/buildings/；
          运行方式 blender -b --factory-startup -P ArtSource/blender/build_buildings_works2.py；WP_WORKS2_ONLY=<id,id> 只构建子集。
约束与禁忌：只写本批七类资产与其 mat.bld.<id>.* 材质条目；不改动既有建筑脚本、台账与引擎代码；预览不进入游戏资源目录。
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import buildings_works2 as works2  # noqa: E402；脚本先设置导入目录，再加载构建模块
import buildings_works2_plant as plant  # noqa: E402；脚本先设置导入目录，再加载构建模块
import buildings_works2_quarry as quarry  # noqa: E402；脚本先设置导入目录，再加载构建模块
import buildings_works2_small as small  # noqa: E402；脚本先设置导入目录，再加载构建模块
import buildings_works2_utility as utility  # noqa: E402；脚本先设置导入目录，再加载构建模块
import buildings_works2_yard as yard  # noqa: E402；脚本先设置导入目录，再加载构建模块
import frontier_preview as preview  # noqa: E402；脚本先设置导入目录，再加载构建模块
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块

PREVIEW_DIR = wp.ART_SOURCE_DIR / "work" / "previews" / "buildings"
SOURCE = "ArtSource/blender/build_buildings_works2.py"

CATALOG = [
    ("prefab-plant", plant.prefab_plant, "buildings_works2_plant.py"),
    ("quarry", quarry.quarry, "buildings_works2_quarry.py"),
    ("mine", works2.mine, "buildings_works2.py"),
    ("hunting-hut", small.hunting_hut, "buildings_works2_small.py"),
    ("salvage-yard", yard.salvage_yard, "buildings_works2_yard.py"),
    ("water-station", utility.water_station, "buildings_works2_utility.py"),
    ("garage", utility.garage, "buildings_works2_utility.py"),
]


def to_gltf(location) -> list[float]:
    x, y, z = location
    return [round(x, 3) + 0.0, round(z, 3) + 0.0, round(-y, 3) + 0.0]


def measure(meshes):
    """占地取地面以上（z ≥ −0.25）顶点的包围盒；埋深为最低点。坐标为 Blender 世界系。"""
    lo, hi, bottom = Vector((1e9,) * 3), Vector((-1e9,) * 3), 0.0
    for obj in meshes:
        for v in obj.data.vertices:
            q = obj.matrix_world @ v.co
            bottom = min(bottom, q.z)
            if q.z >= -0.25:
                lo = Vector(map(min, lo, q))
                hi = Vector(map(max, hi, q))
    return lo, hi, bottom


def render_high(meshes, path: Path, elevation_deg: float = 56.0) -> None:
    """游戏斜俯视角（约 56°）的评审图：与 frontier_preview 同一套 Workbench 设置，不加地面，便于看清下挖与屋面。"""
    scene = bpy.context.scene
    corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    center = sum(corners, Vector()) / len(corners)
    radius = max((c - center).length for c in corners)
    az, el = math.radians(-38), math.radians(elevation_deg)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    data = bpy.data.cameras.new("preview.high")
    data.type = "ORTHO"
    data.ortho_scale = radius * 2.5
    data.clip_end = radius * 8
    camera = bpy.data.objects.new("preview.high", data)
    wp.link(camera)
    camera.location = center + direction * radius * 3
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera)


def render_views(obj, meshes, label: str, hole: float) -> list[Path]:
    """正面（−Y 前方偏左）与背面两张 3/4 斜视 + 一张高角度斜俯视；背面图通过临时绕 Z 转 180° 得到，渲染后复原。"""
    paths = []
    preview.WIDTH, preview.HEIGHT = 1280, 960
    for suffix, yaw in (("", 0.0), ("-back", math.pi)):
        obj.matrix_world = Matrix.Rotation(yaw, 4, "Z")
        bpy.context.view_layer.update()
        path = PREVIEW_DIR / f"{obj.name}{suffix}.png"
        preview.render(label, meshes, path, 0.0, hole)
        paths.append(path)
    obj.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    paths.append(PREVIEW_DIR / f"{obj.name}-high.png")
    render_high(meshes, paths[-1])
    return paths


def build_one(asset_id: str, factory, module: str, show: bool) -> dict:
    wp.reset_scene()
    obj, extra = factory()
    bpy.context.view_layer.update()
    children = extra.pop("children", [])
    sockets = extra.pop("sockets", [])
    meshes = [obj, *children]
    folder = wp.GODOT_ASSETS_DIR / "buildings" / asset_id
    glb = folder / f"{obj.name}.glb"
    wp.export_glb([obj, *children, *sockets], glb)
    lo, hi, bottom = measure(meshes)
    materials = list(dict.fromkeys(m.name for o in meshes for m in o.data.materials))
    triangles = sum(wp.triangle_count(o) for o in meshes)
    record = {
        "assetId": obj.name.removesuffix(".lod0"),
        "file": wp.relpath_from_assets(glb),
        "triangles": triangles,
        "materials": materials,
        "materialSlots": len(materials),
        "footprintMeters": {"x": round(hi.x - lo.x, 2), "z": round(hi.y - lo.y, 2)},
        "boundsMeters": {"min": to_gltf((lo.x, hi.y, bottom)), "max": to_gltf((hi.x, lo.y, hi.z))},
        "heightMeters": round(hi.z, 2),
        "buriedDepthMeters": round(-bottom, 2),
        "nodes": {o.name: {"triangles": wp.triangle_count(o), "parent": o.parent.name if o.parent else None,
                           "origin": to_gltf(o.matrix_world.translation)} for o in meshes},
        "sockets": {s.name: to_gltf(s.matrix_world.translation) for s in sockets},
        "pivot": "base center at (0,0,0)",
        "forward": "+Z in glTF (front faces south in the layout)",
        "coordinates": "positions in glTF/Godot local space, meters, Y up",
        "lod": "lod0; engine auto-LOD on import",
        "collision": "box proxy generated by the engine stage builder",
        "license": "original work generated by ArtSource/blender scripts",
        "source": f"{SOURCE} ({module}, buildings_works2_kit.py)",
    }
    record.update(extra)
    wp.write_model_json(folder / f"{obj.name}.model.json", record)
    if show:
        hole = record.get("terrainCutout", {}).get("previewHole", 0.0)
        render_views(obj, meshes, f"{asset_id}  {triangles} tris", hole)
    return record


def main() -> None:
    only = {s.strip() for s in os.environ.get("WP_WORKS2_ONLY", "").split(",") if s.strip()}
    show = wp.env_flag("WP_PREVIEW")
    summary = []
    for asset_id, factory, module in CATALOG:
        if only and asset_id not in only:
            continue
        record = build_one(asset_id, factory, module, show)
        summary.append(record)
    wp.write_material_bindings()
    for r in summary:
        f = r["footprintMeters"]
        print(f"built {r['assetId']} tris={r['triangles']} footprint={f['x']}x{f['z']} height={r['heightMeters']} "
              f"buried={r['buriedDepthMeters']} slots={r['materialSlots']}")


if __name__ == "__main__":
    main()
