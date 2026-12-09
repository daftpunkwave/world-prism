"""外域三族领地的高精度资产批量构建：巡裔岩洞与半地穴、根庭根厅与藤桥、泊星者议会与工坊等。

核心职责：汇总 frontier_hd_catalog_*.py 各组目录，逐件从空场景构建，检查面数预算、占地、埋深与材质槽，
          导出 GLB（含 socket.* 挂点空物体与小细节子网格 Detail）与 model.json，合并写入材质绑定表；
          WP_PREVIEW=1 时渲染三张评审图（正面 3/4、背面 3/4、近景），地面以灰白平面代替积雪地表。
交互契约：blender -b --factory-startup -P ArtSource/blender/build_frontier_hd.py；
          输出 Player.Godot/Assets/buildings/<key>/<key>.glb 与同目录 model.json；WP_ONLY=key1,key2 只建列出的条目，
          WP_GROUP=fauna-a 只建某一组；预览写到 ArtSource/work/previews/frontier-hd/<key>[.back|.close].png。
约束与禁忌：每件从空场景开始以保证可复现；超预算、超占地、超埋深、超槽数直接报错且不导出；不改动 build_frontier.py 的旧资产。
"""

from __future__ import annotations

import importlib
import math
import os
import pkgutil
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块
from frontier_hd_types import Entry  # noqa: E402；脚本先设置导入目录，再加载构建模块

PREVIEW_DIR = wp.ART_SOURCE_DIR / "work" / "previews" / "frontier-hd"
# 预览里按角色给发光槽上色，便于一眼看出发光部件落在哪里。
ROLE_PREVIEW = {"radiator": (1.0, 0.45, 0.12), "hearth": (1.0, 0.55, 0.2), "anchor-light": (0.35, 0.9, 1.0), "signal": (0.35, 0.9, 1.0),
                "bio-glow": (0.35, 1.0, 0.7)}


def catalog() -> list[Entry]:
    entries: list[Entry] = []
    for info in sorted(pkgutil.iter_modules([str(HERE)]), key=lambda m: m.name):
        if info.name.startswith("frontier_hd_catalog_"):
            entries.extend(importlib.import_module(info.name).CATALOG)
    keys = [e.key for e in entries]
    duplicates = {k for k in keys if keys.count(k) > 1}
    if duplicates:
        raise SystemExit(f"duplicate frontier-hd keys: {sorted(duplicates)}")
    return entries


def bounds(objects, floor: float | None = None) -> tuple[Vector, Vector]:
    """包围盒；给定 floor 时只计 floor 以上的顶点（地下裙边、池底不算占地）。"""
    pts = [o.matrix_world @ v.co for o in objects if o.type == "MESH" for v in o.data.vertices]
    if floor is not None:
        pts = [p for p in pts if p.z >= floor] or pts
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _preview_colors(meshes) -> None:
    for obj in meshes:
        for mat in obj.data.materials:
            binding = wp.MATERIAL_BINDINGS.get(mat.name)
            if not binding:
                continue
            color = ROLE_PREVIEW.get(binding.get("role"), tuple(binding["tint"]))
            if binding.get("shader") == "water":
                color = (0.25, 0.42, 0.45)
            mat.diffuse_color = (*color, 1.0)
            mat.metallic = 0.0


def render_preview(meshes, path: Path, azimuth_deg: float, elevation_deg: float = 32, zoom: float = 1.0,
                   focus: Vector | None = None) -> None:
    """工作台渲染：材质视口色取绑定表色调（发光槽按角色上色），开腔体与阴影；临时加一块地面平面。"""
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
    _preview_colors(meshes)
    lo, hi = bounds(meshes, -0.25)
    center = focus if focus is not None else (lo + hi) / 2
    radius = max((hi - lo).length / 2, 1.0)
    ground_mesh = bpy.data.meshes.new("preview-ground")
    r = radius * 6
    ground_mesh.from_pydata([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [], [(0, 1, 2, 3)])
    ground_mat = bpy.data.materials.new("preview-ground")
    ground_mat.diffuse_color = (0.78, 0.79, 0.8, 1.0)
    ground_mesh.materials.append(ground_mat)
    ground = bpy.data.objects.new("preview-ground", ground_mesh)
    ground.location = (center.x, center.y, -0.01)
    wp.link(ground)
    camera_data = bpy.data.cameras.new("preview")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = radius * 2.05 / zoom
    camera_data.clip_end = radius * 20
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
    bpy.data.objects.remove(ground)
    bpy.data.meshes.remove(ground_mesh)
    bpy.data.materials.remove(ground_mat)


def build(entry: Entry, preview: bool) -> tuple[list[str], tuple]:
    started = time.time()
    wp.reset_scene()
    module = importlib.import_module(entry.module)
    obj, attachments = getattr(module, entry.function)(**entry.kwargs)
    # 刚挂父级、设了位置的子对象（Scanner、Rotor）世界矩阵要刷新后才对，否则包围盒与埋深会按原点计算。
    bpy.context.view_layer.update()
    meshes = [obj, *(a for a in attachments if a.type == "MESH")]
    triangles = sum(wp.triangle_count(m) for m in meshes)
    detail = triangles - wp.triangle_count(obj)
    lo_all, _ = bounds(meshes)
    lo, hi = bounds(meshes, -0.25)
    size = hi - lo
    slots = len({m.name for o in meshes for m in o.data.materials})
    problems = []
    if obj.name != f"bld.{entry.key}":
        problems.append(f"object name {obj.name} != bld.{entry.key}")
    if triangles > entry.budget:
        problems.append(f"triangles {triangles} > budget {entry.budget}")
    if lo_all.z < -entry.bury - 1e-3:
        problems.append(f"buried {-lo_all.z:.2f} m > {entry.bury:.2f} m")
    if size.x > entry.footprint[0] + 0.05 or size.y > entry.footprint[1] + 0.05:
        problems.append(f"footprint {size.x:.2f}x{size.y:.2f} > {entry.footprint[0]:.1f}x{entry.footprint[1]:.1f}")
    if slots > entry.slots:
        problems.append(f"material slots {slots} > {entry.slots}")
    if problems:
        return problems, ()
    folder = wp.GODOT_ASSETS_DIR / "buildings" / entry.key
    wp.export_glb([obj, *attachments], folder / f"{entry.key}.glb")
    sockets = {a.name: [round(a.matrix_world.translation.x, 3), round(a.matrix_world.translation.z, 3), round(-a.matrix_world.translation.y, 3)]
               for a in attachments if a.type == "EMPTY"}
    record = {
        "assetId": f"bld.{entry.key}",
        "faction": entry.faction,
        "group": entry.group,
        "triangles": triangles,
        "detailTriangles": detail,
        "budget": entry.budget,
        "footprintMeters": {"x": round(size.x, 2), "z": round(size.y, 2)},
        "heightMeters": round(hi.z, 2),
        "buriedDepthMeters": round(max(0.0, -lo_all.z), 2),
        "materials": sorted({m.name for o in meshes for m in o.data.materials}),
        "materialSlots": slots,
        "sockets": sockets,
        "notes": entry.notes,
        "pivot": "ground center at (0,0,0); geometry below y=0 is a skirt meant to sit inside the terrain",
        "forward": "+Z in glTF (entrance/front faces the site center or path in the layout)",
        "coordinates": "socket positions in glTF/Godot local space, meters, Y up",
        "detail": "child mesh 'Detail' = islands < 0.9 m; engine fades it by quality",
        "lod": "lod0; engine auto-LOD on import",
        "license": "original work, procedurally generated by ArtSource/blender scripts",
        "source": f"ArtSource/blender/{entry.module}.py via build_frontier_hd.py",
    }
    wp.write_model_json(folder / "model.json", record)
    if preview:
        render_preview(meshes, PREVIEW_DIR / f"{entry.key}.png", -35)
        render_preview(meshes, PREVIEW_DIR / f"{entry.key}.back.png", 145)
        close = Vector(((lo.x + hi.x) / 2, lo.y, max(lo.z, 0.0) + min(size.z, 6.0) * 0.45))
        render_preview(meshes, PREVIEW_DIR / f"{entry.key}.close.png", -20, 16, 2.6, close)
    return [], (entry.key, triangles, entry.budget, detail, slots, size, lo_all.z, time.time() - started)


def main() -> None:
    preview = wp.env_flag("WP_PREVIEW")
    only = {s.strip() for s in os.environ.get("WP_ONLY", "").split(",") if s.strip()}
    group = os.environ.get("WP_GROUP", "").strip()
    summary, failures = [], []
    for entry in catalog():
        if (only and entry.key not in only) or (group and entry.group != group):
            continue
        problems, row = build(entry, preview)
        if problems:
            failures.append((entry.key, problems))
            print(f"FAILED {entry.key}: {'; '.join(problems)}")
        else:
            summary.append(row)
    wp.write_material_bindings()
    for key, triangles, budget, detail, slots, size, min_z, seconds in summary:
        print(f"built {key} tris={triangles}/{budget} detail={detail} slots={slots} "
              f"size(XxYxZ)={size.x:.2f}x{size.z:.2f}x{size.y:.2f} minZ={min_z:.2f} {seconds:.1f}s")
    if failures:
        raise SystemExit(f"{len(failures)} asset(s) failed: {failures}")


if __name__ == "__main__":
    main()
