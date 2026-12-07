"""暖谷（根庭）植被批量构建。

核心职责：逐件从空场景生成暖谷植被（香蒲/芦苇、睡莲、蕨、苔垫、菌光树桩、树蕨、根柱树、根膝），检查三角面预算、
          材质槽与泥下裙边，导出 Player.Godot/Assets/environments/grayharbor/vegetation/env.warmvale.<id>.glb，
          汇总写出同目录 warmvale.model.json 并合并材质绑定表；WP_PREVIEW=1 时渲染单件评审图、同屏阵列与斜俯视小园景。
交互契约：blender -b --factory-startup -P ArtSource/blender/build_vegetation_warmvale.py；WP_ONLY=gc-reeds.a,root-tree.a
          只建列出的条目（汇总文件仍保留其余条目的旧记录）；每个 GLB 只含一个网格对象（散布系统只取第一个网格），
          轴心在底面中心（睡莲在水面）。
约束与禁忌：超预算、裙边深于 0.15 米或材质槽多于 3 直接报错退出（不导出）；固定种子可复现；不改动其他构建脚本的产物。
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块
import veg_warmvale_ground as ground  # noqa: E402；脚本先设置导入目录，再加载构建模块
import veg_warmvale_preview as preview  # noqa: E402；脚本先设置导入目录，再加载构建模块
import veg_warmvale_trees as trees  # noqa: E402；脚本先设置导入目录，再加载构建模块
import veg_warmvale_water as water  # noqa: E402；脚本先设置导入目录，再加载构建模块

OUT_DIR = wp.GODOT_ASSETS_DIR / "environments" / "grayharbor" / "vegetation"
SUMMARY = OUT_DIR / "warmvale.model.json"
MAX_SKIRT = 0.15
MAX_SLOTS = 3


@dataclass
class Asset:
    key: str
    factory: Callable
    budget: int
    placement: str
    water: float | None = None
    extra: dict = field(default_factory=dict)

    @property
    def asset_id(self) -> str:
        return f"env.warmvale.{self.key}"


ASSETS = [
    Asset("gc-reeds.a", lambda n: water.reeds(n, 4101, "a"), 1200,
          "Dense cattail clump for lagoon edges: pivot on the mud/bank at the waterline, fine in 0-0.35 m deep water. "
          "Scale 0.8-1.2, random yaw; plant in drifts of 3-8 clumps 0.8-1.5 m apart following the shoreline, mixed 2:1 with gc-reeds.b.", 0.1),
    Asset("gc-reeds.b", lambda n: water.reeds(n, 4117, "b"), 1200,
          "Sparse tall reeds with plumes and three cattails: same placement as gc-reeds.a, slightly further into the water "
          "(0.1-0.45 m deep) or behind it on the bank. Scale 0.85-1.15.", 0.12),
    Asset("gc-lily.a", lambda n: water.lily(n, 4201), 600,
          "Floating lily cluster (~2.9 x 2.3 m, one rimmed giant pad + ~20 notched pads + 2 pale buds): pivot at the WATER "
          "SURFACE (place at water level, not the bed), only in calm warm water (lagoons, pools, channels) at least 0.3 m "
          "deep and 1 m from the shore. Scale 0.7-1.5, random yaw; groups of 2-6 with gaps of open water between them.", 0.0),
    Asset("gc-fern.a", lambda n: ground.fern(n, 4301, "a"), 1200,
          "Low spreading fern clump (~0.8 m high, ~2 m wide): damp ground, tree feet, path edges, shade under root trees. "
          "Scale 0.7-1.4; scatter in loose carpets 1.2-2 m apart, mixed with gc-fern.b and gc-moss.a."),
    Asset("gc-fern.b", lambda n: ground.fern(n, 4319, "b"), 1200,
          "Upright shuttlecock fern (~1.2 m, vase shaped): banks of channels and pools, around rocks and buildings. "
          "Scale 0.8-1.2; small groups of 2-4 about 1 m apart."),
    Asset("gc-moss.a", lambda n: ground.moss(n, 4401), 600,
          "Moss hummock patch (~2.7 x 2.4 m; mounds <= 0.35 m, coral sporophyte stalks to ~0.5 m): carpets the island and "
          "valley floor; overlap freely (spacing 1.5-2.5 m), scale 0.7-1.6, random yaw; fine on slopes up to ~20 degrees."),
    Asset("gc-glowcap.a", lambda n: ground.glowcap(n, 4501), 1200,
          "Mossy stump with glowing fungus caps (bio-glow, teal at night): sparingly, 1 per 150-300 m2 under root trees, "
          "along paths and near nursery pools. Scale 0.8-1.3."),
    Asset("tree-fern.a", lambda n: trees.tree_fern(n, 4601), 3000,
          "Tree fern (~5.1 m, umbrella crown ~5.9 m wide, brown dead-frond skirt): valley floor, pool banks, between root "
          "trees; groups of 2-5 spaced 3-5 m. Scale 0.8-1.25 (1.0-1.25 reaches the 4-6 m range), random yaw, slope up to 25 degrees."),
    Asset("root-tree.a", lambda n: trees.root_tree(n, 4701, 1.0, limbs=5, cage=9, pillars=5, curtains=6, top_clumps=3), 9000,
          "Iconic warm-valley root tree (~11.3 m, crown ~14.5 m): landmark tree on banks and islands; the prop-root cage may "
          "stand half in the water (roots end at -0.12 m). Keep 12-18 m between trees, scale 0.85-1.2, random yaw. "
          "Surround its feet with gc-fern/gc-moss/gc-glowcap; reeds and gc-root-knee.a where the cage meets water."),
    Asset("root-tree.b", lambda n: trees.root_tree(n, 4733, 0.62, limbs=3, cage=4, pillars=2, curtains=3, top_clumps=2), 9000,
          "Young root tree (~7 m): fills between root-tree.a and along channels; spacing 7-10 m, scale 0.85-1.25."),
    Asset("gc-root-knee.a", lambda n: water.root_knee(n, 4801), 1200,
          "Root knees, arching knee-root loops and pencil pneumatophores on half-buried runners (~2.2 x 2.7 m, up to "
          "~0.65 m): lagoon shallows and wet mud near root trees; pivot on the bed in water 0-0.3 m deep or on mud. "
          "Scale 0.8-1.5 (use >= 1.2 in water deeper than 0.2 m), clusters of 2-5 within 3 m.", 0.15),
]


def check(asset: Asset, obj) -> dict:
    if obj.type != "MESH" or len([o for o in bpy.context.scene.objects if o.type == "MESH"]) != 1:
        raise SystemExit(f"{asset.asset_id}: expected exactly one mesh object")
    triangles = wp.triangle_count(obj)
    pts = [v.co for v in obj.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    slots = len(obj.data.materials)
    problems = []
    if triangles > asset.budget:
        problems.append(f"triangles {triangles} > budget {asset.budget}")
    if lo.z < -MAX_SKIRT - 1e-3:
        problems.append(f"skirt {-lo.z:.3f} m > {MAX_SKIRT} m")
    if slots > MAX_SLOTS:
        problems.append(f"material slots {slots} > {MAX_SLOTS}")
    if problems:
        raise SystemExit(f"{asset.asset_id} FAILED: {'; '.join(problems)}")
    materials = []
    for m in obj.data.materials:
        b = wp.MATERIAL_BINDINGS[m.name]
        entry = {"name": m.name, "surface": b["surface"], "tint": b["tint"],
                 "shader": "foliage" if m.name.startswith("mat.env.warmvale.plant") else "standard"}
        if b.get("role"):
            entry["role"] = b["role"]
        materials.append(entry)
    return {
        "file": wp.relpath_from_assets(OUT_DIR / f"{asset.asset_id}.glb"),
        "triangles": triangles,
        "budget": asset.budget,
        "groundCover": ".gc-" in asset.asset_id,
        "heightMeters": round(hi.z, 2),
        "skirtMeters": round(max(0.0, -lo.z), 3),
        "footprintMeters": {"x": round(hi.x - lo.x, 2), "z": round(hi.y - lo.y, 2)},
        "materials": materials,
        "pivot": "water surface at the cluster center" if asset.key.startswith("gc-lily") else "ground center at (0,0,0); geometry below is a skirt",
        "placement": asset.placement,
    }


def build(asset: Asset):
    v = asset.factory(asset.asset_id)
    # 细管（根、茎、枝）只有 5–8 边，阈值放宽到 80° 让它们圆滑；叶片折角远小于此，不受影响。
    return v.build(smooth_deg=80.0, uv_meters=1.0)


def render_asset(asset: Asset, obj) -> None:
    preview.render([obj], preview.PREVIEW_DIR / f"{asset.key}.png", -35, 26, water_z=asset.water)
    preview.render([obj], preview.PREVIEW_DIR / f"{asset.key}.top.png", 25, 55, water_z=asset.water, scale_figure=False)


def _instance(obj, location, yaw: float = 0.0, scale: float = 1.0):
    dup = obj.copy()
    dup.hide_render = False
    dup.location = location
    dup.rotation_euler = (0, 0, yaw)
    dup.scale = (scale, scale, scale)
    return wp.link(dup)


def render_sheets() -> None:
    """同屏阵列（含人形比例尺）+ 斜俯视小园景（透视 60 米与 30 米），检查远看可读性与群落搭配。"""
    wp.reset_scene()
    objs = {a.key: build(a) for a in ASSETS}
    rows = {"trees": ["root-tree.a", "root-tree.b", "tree-fern.a"],
            "ground": ["gc-reeds.b", "gc-reeds.a", "gc-fern.b", "gc-fern.a", "gc-glowcap.a", "gc-root-knee.a", "gc-moss.a", "gc-lily.a"]}
    for row, keys in rows.items():
        x = 0.0
        for index, key in enumerate(keys):
            obj = objs[key]
            if row == "ground":
                # 地被排成 4×2 的格子（后排在 +Y），比一长排更紧凑、看得清。
                obj.location = ((index % 4) * 3.3, (index // 4) * 3.6, 0)
                continue
            lo = min(v.co.x for v in obj.data.vertices)
            hi = max(v.co.x for v in obj.data.vertices)
            obj.location = (x - lo, 0, 0)
            x += hi - lo + 0.6
        for key, obj in objs.items():
            obj.hide_render = key not in keys
        preview.render([objs[k] for k in keys], preview.PREVIEW_DIR / f"sheet.{row}.png", -12, 16 if row == "trees" else 30,
                       zoom=1.15, scale_figure=True)
    for obj in objs.values():
        obj.hide_render = True
    garden = []
    plan = [("root-tree.a", (0, 2, 0), 0.3, 1.0), ("root-tree.b", (13, -4, 0), 1.2, 1.0), ("root-tree.b", (-12, 8, 0), 2.5, 1.15),
            ("tree-fern.a", (-8, -5, 0), 0.0, 1.0), ("tree-fern.a", (-4.5, -9, 0), 2.0, 0.85), ("tree-fern.a", (7, -10, 0), 4.0, 1.1),
            ("gc-glowcap.a", (2.5, -2.5, 0), 0.5, 1.0), ("gc-glowcap.a", (-6, -1, 0), 2.5, 0.9)]
    for i, (px, py) in enumerate(((-3, -4), (3, -6), (-9, -9), (1, -10), (10, -7), (-12, -3), (5, -2), (-2, -13), (13, -11))):
        plan.append(("gc-fern.a" if i % 3 else "gc-fern.b", (px, py, 0), i * 1.7, 0.9 + 0.1 * (i % 3)))
    for i, (px, py) in enumerate(((-6, -7), (0, -7), (6, -8), (-10, -12), (9, -13), (3, -13), (-14, -7), (15, -8))):
        plan.append(("gc-moss.a", (px, py, 0), i * 2.1, 1.0 + 0.15 * (i % 3)))
    for i in range(16):
        px = -16 + i * 2.1
        plan.append(("gc-reeds.a" if i % 3 else "gc-reeds.b", (px, 5.0 + (i % 4) * 0.6, 0), i * 2.3, 0.9 + 0.08 * (i % 4)))
    for i, (px, py) in enumerate(((-9, 11), (-4, 14), (2, 12), (7, 15), (11, 10), (-13, 16), (4, 18))):
        plan.append(("gc-lily.a", (px, py, 0.02), i * 1.9, 0.9 + 0.15 * (i % 3)))
    for i, (px, py) in enumerate(((4, 6.5), (-3, 7), (9, 6))):
        plan.append(("gc-root-knee.a", (px, py, 0), i * 2.0, 1.1))
    for key, loc, yaw, scale in plan:
        garden.append(_instance(objs[key], loc, yaw, scale))
    preview.render(garden, preview.PREVIEW_DIR / "sheet.garden60.png", 20, 48, focus=(0, 2, 2), water_z=0.02,
                   scale_figure=False, distance=60.0, water_min_y=5.6)
    preview.render(garden, preview.PREVIEW_DIR / "sheet.garden30.png", -15, 38, focus=(0, -2, 1.5), water_z=0.02,
                   scale_figure=False, distance=30.0, water_min_y=5.6)


def main() -> None:
    only = {s.strip() for s in os.environ.get("WP_ONLY", "").split(",") if s.strip()}
    preview_on = wp.env_flag("WP_PREVIEW")
    summary = {}
    if SUMMARY.exists():
        summary = json.loads(SUMMARY.read_text(encoding="utf-8")).get("assets", {})
    for asset in ASSETS:
        if only and asset.key not in only:
            continue
        wp.reset_scene()
        obj = build(asset)
        record = check(asset, obj)
        wp.export_glb([obj], OUT_DIR / f"{asset.asset_id}.glb")
        summary[asset.asset_id] = record
        print(f"built {asset.asset_id} tris={record['triangles']}/{asset.budget} h={record['heightMeters']} "
              f"fp={record['footprintMeters']['x']}x{record['footprintMeters']['z']} skirt={record['skirtMeters']}")
        if preview_on:
            render_asset(asset, obj)
    wp.write_model_json(SUMMARY, {
        "schemaVersion": 1,
        "biome": "env.warmvale",
        "license": "original work, procedurally generated by ArtSource/blender scripts",
        "source": "ArtSource/blender/build_vegetation_warmvale.py (+ veg_warmvale_kit/_water/_ground/_trees.py)",
        "coordinates": "meters, glTF/Godot local space (Y up); footprint x/z; one mesh per GLB",
        "assets": summary,
    })
    wp.write_material_bindings()
    if preview_on and not only:
        render_sheets()


if __name__ == "__main__":
    main()
