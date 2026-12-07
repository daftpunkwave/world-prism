"""道具、植被与载具：规范化 Poly Haven CC0 模型，并程序化生成果园冬树与履带运输车。

核心职责：导入下载缓存中的 CC0 glTF，合并为单一网格、轴心落到底面中心、超预算减面、按规范重命名后嵌入 1K 贴图导出；
          生成“灼痕果园”的冬季果树（含焦黑变体）与队伍载具 veh.hauler.tracked（车体/履带/货物三个材质槽、灯与旗杆挂点）。
交互契约：读取 ArtSource/pipeline/sources.json 与 ArtSource/downloads/polyhaven/；输出到 Assets/props/<group>/、
          Assets/environments/grayharbor/vegetation/、Assets/vehicles/hauler/，并写出 props.license.json。
约束与禁忌：只导入清单中登记且许可为 CC0 的模型；源几何超过预算一个数量级的条目在清单中排除而不是硬塞进包体。
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_architecture as kit  # noqa: E402；脚本先设置导入目录，再加载构建模块
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块
from kit_architecture import Building  # noqa: E402；脚本先设置导入目录，再加载构建模块

DOWNLOAD_DIR = wp.ART_SOURCE_DIR / "downloads" / "polyhaven"
SOURCES = json.loads((wp.ART_SOURCE_DIR / "pipeline" / "sources.json").read_text(encoding="utf-8"))
# 散布资产按“同屏数百个实例”计预算：单件面数远低于独立摆放的道具，靠贴图与法线承载细节。
BUDGETS = {"env.grayharbor.dead-trunk": 2500, "env.grayharbor.boulder": 12000,
           "env.grayharbor.rock-face": 1800, "env.grayharbor.rock-moss": 1600,
           "env.grayharbor.shrub": 900, "env.grayharbor.tree-stump": 1200,
           "prop.life.street-lamp": 1500}
DEFAULT_PROP_BUDGET = 4000


def output_path(asset_id: str) -> Path:
    parts = asset_id.split(".")
    if parts[0] == "prop":
        return wp.GODOT_ASSETS_DIR / "props" / parts[1] / f"{asset_id}.glb"
    return wp.GODOT_ASSETS_DIR / "environments" / "grayharbor" / "vegetation" / f"{asset_id}.glb"


def budget_for(asset_id: str) -> int:
    base = asset_id.rsplit(".", 1)[0]
    return BUDGETS.get(base, DEFAULT_PROP_BUDGET)


def normalize_polyhaven(entry: dict) -> dict:
    wp.reset_scene()
    folder = DOWNLOAD_DIR / entry["sourceId"]
    gltf = next(folder.glob("*.gltf"))
    bpy.ops.import_scene.gltf(filepath=str(gltf))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for obj in meshes:
        obj.select_set(False)
    # 源文件可能以实例共享网格：先拆成单用户数据，再把层级变换烘进网格并合并，避免父子缩放残留。
    for obj in meshes:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
    for obj in meshes:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        wp.apply_transforms(obj)
        bpy.ops.object.select_all(action="DESELECT")
    for empty in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(empty)
    obj = wp.join(meshes, entry["assetId"])
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    corners = [Vector(c) for c in obj.bound_box]
    min_z = min(c.z for c in corners)
    center = sum(corners, Vector()) / 8
    obj.data.transform(Matrix.Translation((-center.x, -center.y, -min_z)))
    triangles = wp.triangle_count(obj)
    budget = budget_for(entry["assetId"])
    # 折叠减面对多块分离网格收敛较慢：按实际结果再收紧一到两轮，直到进入预算。
    for _ in range(3):
        current = wp.triangle_count(obj)
        if current <= budget * 1.02:
            break
        modifier = obj.modifiers.new("decimate", "DECIMATE")
        modifier.ratio = budget / current
        modifier.use_collapse_triangulate = True
        # 封闭的扫描网格在 UV 缝处会阻止折叠：允许跨缝合并以达到预算。
        modifier.delimit = set()
        with bpy.context.temp_override(object=obj, active_object=obj):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    for index, slot in enumerate(obj.material_slots):
        if slot.material is not None:
            slot.material.name = f"mat.{entry['assetId']}.part{index}"
    path = output_path(entry["assetId"])
    wp.export_glb([obj], path, embed_images=True, copyright_text="CC0 1.0 (Poly Haven)")
    dims = obj.dimensions
    return {"assetId": entry["assetId"], "source": f"https://polyhaven.com/a/{entry['sourceId']}", "sourceId": entry["sourceId"],
            "license": "CC0 1.0 Universal", "licenseEvidence": "https://polyhaven.com/license",
            "sourceTriangles": triangles, "triangles": wp.triangle_count(obj), "sizeMeters": [round(dims.x, 2), round(dims.y, 2), round(dims.z, 2)],
            "file": wp.relpath_from_assets(path)}


def orchard_tree(name: str, seed: int, charred: bool) -> bpy.types.Object:
    """冬季果树：主干分三到四级枝，低矮宽冠便于斜俯视辨认；焦黑变体断枝更多、色调更深。"""
    rng = random.Random(seed)
    bark = wp.bind_surface(f"mat.env.orchard.tree-{'charred' if charred else 'bark'}", "trim.nature.bark",
                           (0.24, 0.21, 0.19) if charred else (0.5, 0.45, 0.4), 1.2)
    moss = wp.bind_surface("mat.env.orchard.tree-moss", "trim.nature.moss", (0.46, 0.56, 0.42), 1.0)
    builder = wp.MeshBuilder(name, [bark, moss])

    def grow(start: Vector, direction: Vector, length: float, radius: float, depth: int):
        end = start + direction * length
        builder.cone_between(tuple(start), tuple(end), radius, radius * 0.7, bark, 7 if depth < 2 else 5)
        if depth >= 4 or (charred and depth >= 2 and rng.random() < 0.35):
            # 枝梢留一簇积着残雪的枯叶团（焦黑树没有），给冬季树冠一点体量与轮廓。
            if not charred and depth >= 3:
                builder.cylinder(tuple(end), 0.22, 0.12, moss, 6, radius_top=0.05)
            return
        branches = 2 if depth == 0 else rng.choice((2, 3))
        for i in range(branches):
            yaw = rng.uniform(0, 2 * math.pi) if depth == 0 else math.atan2(direction.y, direction.x) + rng.uniform(-1.1, 1.1)
            tilt = rng.uniform(0.55, 0.95) if depth == 0 else rng.uniform(0.35, 0.8)
            new_dir = Vector((math.cos(yaw) * math.sin(tilt), math.sin(yaw) * math.sin(tilt), math.cos(tilt))).normalized()
            grow(end, (direction * 0.35 + new_dir).normalized(), length * rng.uniform(0.7, 0.85), radius * 0.62, depth + 1)

    # 果树按真实尺度：主干 1.8–2.4 米、粗约 0.25 米，冠幅 4–5 米，斜俯视下才读得出“一片果园”。
    trunk_height = rng.uniform(1.8, 2.4)
    grow(Vector((0, 0, -0.2)), Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 1)).normalized(), trunk_height, 0.26, 0)
    builder.cylinder((0, 0, -0.2), 0.3, 0.35, moss, 8, radius_top=0.18)
    obj = builder.build(smooth_angle_deg=70.0)
    wp.box_uv(obj, 1.2)
    return obj


def conifer(name: str, seed: int, height: float) -> bpy.types.Object:
    """针叶树：主干 + 自下而上逐层收窄的下垂枝层；每层枝条带针叶片（双面卡片），剪影为可读的雪松塔形。"""
    rng = random.Random(seed)
    bark = wp.bind_surface("mat.env.conifer.bark", "trim.nature.bark", (0.36, 0.3, 0.26), 1.2)
    needles = wp.bind_surface("mat.env.conifer.needles", "trim.nature.moss", (0.2, 0.27, 0.22), 0.8, role="foliage")
    builder = wp.MeshBuilder(name, [bark, needles])
    builder.cone_between((0, 0, -0.3), (0, 0, height), 0.22 * height / 12, 0.03, bark, 9)
    tiers = int(height * 1.1)
    for tier in range(tiers):
        t = tier / tiers
        z = height * (0.18 + 0.8 * t)
        reach = (1.0 - t) ** 1.1 * height * 0.3 + 0.35
        branches = max(4, int(9 - t * 4))
        phase = rng.uniform(0, math.pi)
        for b in range(branches):
            a = phase + 2 * math.pi * b / branches + rng.uniform(-0.2, 0.2)
            direction = Vector((math.cos(a), math.sin(a), 0))
            droop = 0.18 + 0.22 * (1 - t)
            tip = Vector((0, 0, z)) + direction * reach + Vector((0, 0, -reach * droop))
            builder.tube_between((0, 0, z), tuple(tip), 0.035 + 0.03 * (1 - t), bark, 5)
            side = Vector((-direction.y, direction.x, 0))
            # 针叶卡片：沿枝条两片交叉的梯形面，外端更窄更低。
            for tilt in (0.35, -0.35):
                width0, width1 = reach * 0.55, reach * 0.12
                up = Vector((0, 0, 1)) * tilt * reach * 0.3
                p0 = Vector((0, 0, z + 0.05)) + direction * 0.15
                quad = [p0 - side * width0 * 0.4 + up, p0 + side * width0 * 0.4 - up,
                        tip + side * width1 - up * 0.2, tip - side * width1 + up * 0.2]
                builder.quad([tuple(q) for q in quad], needles)
    obj = builder.build(smooth_angle_deg=80.0)
    wp.box_uv(obj, 0.8)
    return obj


def hauler() -> bpy.types.Object:
    """履带运输车：低矮宽履带、方舱驾驶室、可堆货车斗与排气管；旗杆与车灯以挂点导出。"""
    body = wp.bind_surface("mat.veh.hauler.body", "trim.metal.painted", (0.5, 0.52, 0.5), 1.5, 1.0)
    tracks = wp.bind_surface("mat.veh.hauler.tracks", "trim.metal.dark-plates", (0.36, 0.36, 0.36), 1.0, 1.0)
    cargo = wp.bind_surface("mat.veh.hauler.cargo", "trim.fabric.canvas", (0.55, 0.5, 0.42), 1.0)
    b = Building("veh.hauler.tracked", body, tracks, cargo)
    bb = b.builder
    for side in (-1, 1):
        y = side * 1.15
        bb.box((0, y, 0.55), (5.6, 0.62, 0.9), tracks)
        for x in (-2.75, 2.75):
            bb.cylinder((x, y - 0.32, 0.55), 0.45, 0.64, tracks, 16)
        for i in range(5):
            x = -2.0 + i * 1.0
            bb.oriented_box(Matrix.Translation((x, y - 0.33, 0.42)) @ Matrix.Rotation(math.pi / 2, 4, "X"), (0.55, 0.55, 0.1), tracks)
        for i in range(18):
            x = -2.7 + i * 0.32
            bb.box((x, y, 1.02), (0.16, 0.66, 0.06), tracks)
    bb.box((0, 0, 1.25), (5.4, 2.2, 0.5), body)
    bb.box((-1.9, 0, 2.15), (1.6, 2.0, 1.4), body)
    glass = bb.box((-2.71, 0, 2.35), (0.04, 1.6, 0.6), body)
    b.mark_glass(glass)
    for side in (-1, 1):
        g = bb.box((-1.9, side * 1.01, 2.4), (1.1, 0.04, 0.5), body)
        b.mark_glass(g)
    bb.box((1.0, 0, 1.75), (3.4, 2.2, 0.12), body)
    for side in (-1, 1):
        bb.box((1.0, side * 1.08, 2.05), (3.4, 0.06, 0.5), body)
    bb.box((2.68, 0, 2.05), (0.06, 2.2, 0.5), body)
    bb.box((0.6, 0, 2.2), (1.4, 1.6, 0.8), cargo)
    bb.box((1.9, -0.3, 2.05), (0.9, 1.0, 0.5), cargo)
    bb.cylinder((-1.2, 0.85, 2.85), 0.09, 1.0, tracks, 10)
    b.soot_points.append((-1.2, 0.85, 3.9))
    obj = kit.finalize(b, uv_meters=1.5, bevel_width=0.015, ground_z=0.0, rust_height=1.2)
    # 车头朝 -X；导出前转为朝 -Y（glTF +Z 为正面）。
    obj.data.transform(Matrix.Rotation(-math.pi / 2, 4, "Z"))
    return obj


def main() -> None:
    ledger = []
    excluded = {e["sourceId"] for e in SOURCES.get("excludedModels", [])}
    for entry in SOURCES["models"]:
        if entry["sourceId"] in excluded:
            continue
        folder = DOWNLOAD_DIR / entry["sourceId"]
        if not folder.exists() or not any(folder.glob("*.gltf")):
            print("missing download", entry["assetId"])
            continue
        record = normalize_polyhaven(entry)
        ledger.append(record)
        print("prop", record["assetId"], record["sourceTriangles"], "->", record["triangles"])

    wp.reset_scene()
    vegetation_dir = wp.GODOT_ASSETS_DIR / "environments" / "grayharbor" / "vegetation"
    trees = []
    for index, charred in enumerate((False, False, False, True, True)):
        tree = orchard_tree(f"env.orchard.fruit-tree.{'abcde'[index]}", 2964 + index * 17, charred)
        trees.append(tree)
        wp.export_glb([tree], vegetation_dir / f"{tree.name}.glb")
        ledger.append({"assetId": tree.name, "license": "original work", "triangles": wp.triangle_count(tree),
                       "source": "ArtSource/blender/build_props.py", "file": wp.relpath_from_assets(vegetation_dir / f"{tree.name}.glb")})
        print("tree", tree.name, wp.triangle_count(tree))

    wp.reset_scene()
    for index, height in enumerate((13.0, 9.0, 5.5)):
        tree = conifer(f"env.grayharbor.conifer.{'abc'[index]}", 7000 + index * 31, height)
        wp.export_glb([tree], vegetation_dir / f"{tree.name}.glb")
        ledger.append({"assetId": tree.name, "license": "original work", "triangles": wp.triangle_count(tree),
                       "source": "ArtSource/blender/build_props.py", "file": wp.relpath_from_assets(vegetation_dir / f"{tree.name}.glb")})
        print("conifer", tree.name, wp.triangle_count(tree))

    wp.reset_scene()
    vehicle = hauler()
    vehicle_path = wp.GODOT_ASSETS_DIR / "vehicles" / "hauler" / "veh.hauler.tracked.glb"
    sockets = []
    for name, location in (("socket.banner", (0.9, 2.4, 2.3)), ("socket.headlight.L", (-0.6, -2.75, 2.2)),
                           ("socket.headlight.R", (0.6, -2.75, 2.2)), ("socket.exhaust", (-0.85, -1.2, 3.9))):
        empty = bpy.data.objects.new(name, None)
        empty.location = location
        empty.parent = vehicle
        wp.link(empty)
        sockets.append(empty)
    wp.export_glb([vehicle, *sockets], vehicle_path)
    wp.write_model_json(vehicle_path.with_name("model.json"), {"assetId": "veh.hauler.tracked", "triangles": wp.triangle_count(vehicle),
                                                              "materials": [m.name for m in vehicle.data.materials], "sockets": [s.name for s in sockets],
                                                              "pivot": "track contact center", "forward": "+Z in glTF", "license": "original work",
                                                              "source": "ArtSource/blender/build_props.py"})
    ledger.append({"assetId": "veh.hauler.tracked", "license": "original work", "triangles": wp.triangle_count(vehicle),
                   "source": "ArtSource/blender/build_props.py", "file": wp.relpath_from_assets(vehicle_path)})
    wp.write_material_bindings()
    (wp.GODOT_ASSETS_DIR / "props" / "props.license.json").write_text(
        json.dumps({"schemaVersion": 1, "excluded": sorted(excluded), "assets": ledger}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
