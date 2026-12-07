"""批量生成并导出城建高精度（HD）建筑：地标、核心环与“五个常去地方”、以及第一批低细节建筑的重建版本。

核心职责：按 CATALOG 调用 buildings_hd_* 模块的类型函数（返回 (对象, 挂点)），逐个从空场景构建、检查面数预算与占地、
          导出 GLB（含 socket.* 挂点空物体与小细节子网格 Detail）与 model.json，合并写入材质绑定表；可选渲染三张工作台预览（正面 3/4、背面 3/4、近景）。
交互契约：输出 Player.Godot/Assets/buildings/<folder>/<对象名>.glb；WP_ONLY=council-hall,clinic 只构建列出的条目（按条目 key）；
          WP_PREVIEW=1 时预览写到 ArtSource/work/previews/buildings-hd/；面数超预算或占地超格直接报错，不导出带病资产。
约束与禁忌：每个资产从空场景开始构建以保证可复现；预览只用于评审，不进入游戏资源目录；预算取《建模规格》4.1 的上限。
"""

from __future__ import annotations

import importlib
import math
import os
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块

PREVIEW_DIR = wp.ART_SOURCE_DIR / "work" / "previews" / "buildings-hd"
CELL = 8.0
# 《建模规格》4.1：按占地格数的 LOD0 上限；居所实例最多（全城 140 栋），另设更紧的性能预算。
BUDGET = {"1x1": 12000, "2x1": 25000, "2x2": 45000, "2x3": 45000, "3x1": 25000, "3x2": 60000, "3x3": 60000, "landmark": 120000}

# key, 输出目录, 模块, 函数, 参数, 占地格 (u, v) 或 "landmark", 预算覆盖（None 用规格表）
CATALOG = [
    ("council-hall", "council-hall", "buildings_hd_council", "council_hall", {}, (3, 3), BUDGET["landmark"]),
    ("relay-furnace", "relay-furnace", "buildings_hd_relay", "relay_furnace", {}, "landmark", BUDGET["landmark"]),
    ("clinic", "clinic", "buildings_hd_clinic", "clinic", {}, (3, 2), None),
    ("canteen", "canteen", "buildings_hd_canteen", "canteen", {}, (2, 2), None),
    ("radio-station", "radio-station", "buildings_hd_radio", "radio_station", {}, (2, 1), None),
    ("watchtower", "watchtower", "buildings_hd_watch", "watchtower", {}, (1, 1), None),
    ("heat-station", "heat-station", "buildings_hd_heat", "heat_station", {}, (2, 1), None),
    ("archive-vault", "archive-vault", "buildings_hd_archive", "archive_vault", {}, (3, 3), None),
    ("archive", "archive", "buildings_hd_archive", "archive", {}, (3, 3), None),
    ("embassy", "embassy", "buildings_hd_embassy", "embassy", {}, (2, 1), None),
    ("housing-a.t1", "housing", "buildings_hd_housing", "housing", {"variant": "a", "tier": 1}, (2, 1), 11000),
    ("housing-a.t2", "housing", "buildings_hd_housing", "housing", {"variant": "a", "tier": 2}, (2, 1), 16000),
    ("housing-b.t1", "housing", "buildings_hd_housing", "housing", {"variant": "b", "tier": 1}, (2, 1), 11000),
    ("housing-b.t2", "housing", "buildings_hd_housing", "housing", {"variant": "b", "tier": 2}, (2, 1), 16000),
    ("greenhouse", "greenhouse", "buildings_hd_works", "greenhouse", {}, (3, 1), None),
    ("workshop", "workshop", "buildings_hd_works", "workshop", {}, (2, 2), None),
    ("warehouse", "warehouse", "buildings_hd_store", "warehouse", {}, (2, 3), None),
    ("pump-house", "pump-house", "buildings_hd_store", "pump_house", {}, (2, 1), None),
]


def footprint_limit(cells) -> tuple[float, float] | None:
    """占地上限：格宽减去两侧各 0.75 米的退界（与开局布局、规划吸附一致）。地标不限。"""
    if cells == "landmark":
        return None
    u, v = cells
    return u * CELL - 1.5, v * CELL - 1.5


def bounds(objects) -> tuple[Vector, Vector]:
    pts = [o.matrix_world @ v.co for o in objects if o.type == "MESH" for v in o.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def render_preview(obj: bpy.types.Object, path: Path, azimuth_deg: float, elevation_deg: float = 34, zoom: float = 1.0,
                   focus: Vector | None = None) -> None:
    """工作台渲染：材质视口色取绑定表色调，开腔体与阴影以便看清细部。"""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_shadows = True
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    for mat in obj.data.materials:
        binding = wp.MATERIAL_BINDINGS.get(mat.name)
        if binding:
            mat.diffuse_color = (*binding["tint"], 1.0)
            mat.metallic = 0.0
    lo, hi = bounds([obj, *obj.children])
    center = focus if focus is not None else (lo + hi) / 2
    radius = (hi - lo).length / 2
    camera_data = bpy.data.cameras.new("preview")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = radius * 2.05 / zoom
    camera = bpy.data.objects.new("preview", camera_data)
    wp.link(camera)
    azimuth, elevation = math.radians(azimuth_deg), math.radians(elevation_deg)
    offset = Vector((math.sin(azimuth) * math.cos(elevation), -math.cos(azimuth) * math.cos(elevation), math.sin(elevation))) * radius * 4
    camera.location = center + offset
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    scene.render.filepath = str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera)


def main() -> None:
    preview = wp.env_flag("WP_PREVIEW")
    only = {s.strip() for s in os.environ.get("WP_ONLY", "").split(",") if s.strip()}
    summary, failures = [], []
    for key, folder, module_name, function_name, kwargs, cells, budget_override in CATALOG:
        if only and key not in only:
            continue
        started = time.time()
        wp.reset_scene()
        module = importlib.import_module(module_name)
        obj, sockets = getattr(module, function_name)(**kwargs)
        meshes = [obj, *(s for s in sockets if s.type == "MESH")]
        triangles = sum(wp.triangle_count(m) for m in meshes)
        detail_triangles = triangles - wp.triangle_count(obj)
        budget = budget_override or BUDGET[f"{cells[0]}x{cells[1]}"]
        lo, hi = bounds(meshes)
        size = hi - lo
        limit = footprint_limit(cells)
        problems = []
        if triangles > budget:
            problems.append(f"triangles {triangles} > budget {budget}")
        if lo.z < -1e-3 and key != "archive-vault":
            problems.append(f"below ground {lo.z:.3f}")
        if limit and (size.x > limit[0] + 0.05 or size.y > limit[1] + 0.05):
            problems.append(f"footprint {size.x:.2f}x{size.y:.2f} > {limit[0]:.1f}x{limit[1]:.1f}")
        if len(obj.data.materials) > (4 if cells == "landmark" or key == "council-hall" else 3):
            problems.append(f"material slots {len(obj.data.materials)}")
        if problems:
            failures.append((key, problems))
            print(f"FAILED {key}: {'; '.join(problems)}")
            continue
        asset_dir = wp.GODOT_ASSETS_DIR / "buildings" / folder
        wp.export_glb([obj, *sockets], asset_dir / f"{obj.name}.glb")
        record = {
            "assetId": obj.name.removesuffix(".lod0"),
            "triangles": triangles,
            "budget": budget,
            "materials": [m.name for m in obj.data.materials],
            "materialSlots": len(obj.data.materials),
            "sockets": sorted(s.name for s in sockets if s.type == "EMPTY"),
            "detailTriangles": detail_triangles,
            "detail": "child mesh 'Detail' = islands < 0.9 m (tiles, voussoirs, rivets, fixtures, clutter); engine fades it by quality",
            "footprintCells": cells if cells == "landmark" else list(cells),
            "pivot": "base center at (0,0,0)",
            "forward": "+Z in glTF (front faces the relay furnace in the layout)",
            "lod": "lod0; engine auto-LOD on import",
            "collision": "box proxy generated by the engine stage builder",
            "license": "original work generated by ArtSource/blender scripts",
            "source": f"ArtSource/blender/{module_name}.py via build_buildings_hd.py",
        }
        wp.write_model_json(asset_dir / f"{obj.name}.model.json", record)
        if (asset_dir / "model.json").exists():
            # 目录级 model.json（会打进导出包，供运行时读取）只在已存在时刷新，避免旧版记录与新模型不一致。
            wp.write_model_json(asset_dir / "model.json", record)
        summary.append((obj.name, triangles, budget, len(obj.data.materials), size, lo.z, time.time() - started, detail_triangles))
        if preview:
            render_preview(obj, PREVIEW_DIR / f"{obj.name}.png", -35)
            render_preview(obj, PREVIEW_DIR / f"{obj.name}.back.png", 145)
            close = Vector(((lo.x + hi.x) / 2, lo.y, lo.z + min(size.z, 6.0) * 0.45))
            render_preview(obj, PREVIEW_DIR / f"{obj.name}.close.png", -20, 18, 2.6, close)
    wp.write_material_bindings()
    for name, triangles, budget, slots, size, min_z, seconds, detail in summary:
        # Blender X/Y/Z 对应 glTF X/Z/Y：按 X(宽)×Y(高)×Z(进深) 的引擎口径输出。
        print(f"built {name} tris={triangles}/{budget} detail={detail} slots={slots} size(XxYxZ)={size.x:.2f}x{size.z:.2f}x{size.y:.2f} "
              f"minZ={min_z:.3f} {seconds:.1f}s")
    if failures:
        raise SystemExit(f"{len(failures)} asset(s) failed: {failures}")


if __name__ == "__main__":
    main()
