"""灰港原生 Demo 美术源制作的共享 Blender 工具库。

核心职责：提供场景重置、网格构建、材质槽命名、世界尺度盒式 UV、成因遮罩顶点色、变换应用与 GLB/model.json 导出。
交互契约：由 ArtSource/blender 下的各构建脚本以 `blender -b --factory-startup -P <script>` 运行时导入；
          1 Blender 单位 = 1 米，Z 上、-Y 前，导出时由 glTF 导出器转换为 Y 上、+Z 前。
约束与禁忌：只使用 Blender 内置模块与 numpy；导出前必须应用全部变换且缩放为 1；禁止负缩放、外链贴图与脚本。
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector

ART_SOURCE_DIR = Path(__file__).resolve().parent.parent
PROTOTYPE_DIR = ART_SOURCE_DIR.parent
GODOT_ASSETS_DIR = PROTOTYPE_DIR / "Player.Godot" / "Assets"
MASK_ATTRIBUTE = "Mask"


# ---------------------------------------------------------------------------
# 场景
# ---------------------------------------------------------------------------

def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def link(obj: bpy.types.Object, collection: bpy.types.Collection | None = None) -> bpy.types.Object:
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def new_collection(name: str) -> bpy.types.Collection:
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


# ---------------------------------------------------------------------------
# 网格构建（bmesh）
# ---------------------------------------------------------------------------

class MeshBuilder:
    """在一个 bmesh 中累积几何，每个面带材质槽索引，最后一次性生成对象。"""

    def __init__(self, name: str, slots: Sequence[str]):
        self.name = name
        self.slots = list(slots)
        self.bm = bmesh.new()

    def slot(self, slot_name: str) -> int:
        return self.slots.index(slot_name)

    def _faces(self, verts: list, faces: Iterable[Sequence[int]], slot_name: str) -> list:
        created = []
        index = self.slot(slot_name)
        for face in faces:
            f = self.bm.faces.new([verts[i] for i in face])
            f.material_index = index
            created.append(f)
        return created

    def box(self, center, size, slot_name: str, rotation_z: float = 0.0, skip_bottom: bool = False):
        cx, cy, cz = center
        sx, sy, sz = (s / 2 for s in size)
        rot = Matrix.Rotation(rotation_z, 4, "Z")
        corners = [Vector((x, y, z)) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
        verts = [self.bm.verts.new(rot @ c + Vector((cx, cy, cz))) for c in corners]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        if skip_bottom:
            faces = faces[1:]
        return self._faces(verts, faces, slot_name)

    def oriented_box(self, matrix: Matrix, size, slot_name: str):
        sx, sy, sz = (s / 2 for s in size)
        corners = [Vector((x, y, z)) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
        verts = [self.bm.verts.new(matrix @ c) for c in corners]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        return self._faces(verts, faces, slot_name)

    def cylinder(self, base, radius: float, height: float, slot_name: str, segments: int = 16,
                 cap_top: bool = True, cap_bottom: bool = True, radius_top: float | None = None):
        bx, by, bz = base
        top_radius = radius if radius_top is None else radius_top
        bottom = [self.bm.verts.new((bx + radius * math.cos(a), by + radius * math.sin(a), bz))
                  for a in (2 * math.pi * i / segments for i in range(segments))]
        top = [self.bm.verts.new((bx + top_radius * math.cos(a), by + top_radius * math.sin(a), bz + height))
               for a in (2 * math.pi * i / segments for i in range(segments))]
        index = self.slot(slot_name)
        created = []
        for i in range(segments):
            j = (i + 1) % segments
            f = self.bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
            f.material_index = index
            created.append(f)
        if cap_top:
            f = self.bm.faces.new(top)
            f.material_index = index
            created.append(f)
        if cap_bottom:
            f = self.bm.faces.new(list(reversed(bottom)))
            f.material_index = index
            created.append(f)
        return created

    def tube_between(self, start, end, radius: float, slot_name: str, segments: int = 10, caps: bool = True):
        """两点之间的圆管（管道、栏杆、桁架杆件）。"""
        a, b = Vector(start), Vector(end)
        axis = b - a
        length = axis.length
        if length < 1e-5:
            return []
        rotation = axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        matrix = Matrix.Translation(a) @ rotation
        bottom = [self.bm.verts.new(matrix @ Vector((radius * math.cos(t), radius * math.sin(t), 0)))
                  for t in (2 * math.pi * i / segments for i in range(segments))]
        top = [self.bm.verts.new(matrix @ Vector((radius * math.cos(t), radius * math.sin(t), length)))
               for t in (2 * math.pi * i / segments for i in range(segments))]
        index = self.slot(slot_name)
        for i in range(segments):
            j = (i + 1) % segments
            f = self.bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
            f.material_index = index
        if caps:
            self.bm.faces.new(top).material_index = index
            self.bm.faces.new(list(reversed(bottom))).material_index = index
        return []

    def cone_between(self, start, end, radius_start: float, radius_end: float, slot_name: str, segments: int = 12):
        """两点之间的截锥（喇叭口、漏斗、烟道变径）；终端开口不封顶。"""
        a, b = Vector(start), Vector(end)
        axis = b - a
        length = axis.length
        if length < 1e-5:
            return
        matrix = Matrix.Translation(a) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        ring0 = [self.bm.verts.new(matrix @ Vector((radius_start * math.cos(t), radius_start * math.sin(t), 0)))
                 for t in (2 * math.pi * i / segments for i in range(segments))]
        ring1 = [self.bm.verts.new(matrix @ Vector((radius_end * math.cos(t), radius_end * math.sin(t), length)))
                 for t in (2 * math.pi * i / segments for i in range(segments))]
        index = self.slot(slot_name)
        for i in range(segments):
            j = (i + 1) % segments
            self.bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i])).material_index = index
        self.bm.faces.new(list(reversed(ring0))).material_index = index

    def prism(self, polygon_xy: Sequence[tuple[float, float]], z0: float, z1: float, slot_name: str,
              cap_top: bool = True, cap_bottom: bool = False):
        """沿 Z 拉伸的多边形柱体（墙段、山墙、平台）。"""
        bottom = [self.bm.verts.new((x, y, z0)) for x, y in polygon_xy]
        top = [self.bm.verts.new((x, y, z1)) for x, y in polygon_xy]
        index = self.slot(slot_name)
        count = len(polygon_xy)
        for i in range(count):
            j = (i + 1) % count
            self.bm.faces.new((bottom[i], bottom[j], top[j], top[i])).material_index = index
        if cap_top:
            self.bm.faces.new(top).material_index = index
        if cap_bottom:
            self.bm.faces.new(list(reversed(bottom))).material_index = index

    def quad(self, corners, slot_name: str):
        verts = [self.bm.verts.new(c) for c in corners]
        return self._faces(verts, [(0, 1, 2, 3)], slot_name)

    def build(self, collection: bpy.types.Collection | None = None, smooth_angle_deg: float = 35.0) -> bpy.types.Object:
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, mesh)
        link(obj, collection)
        for slot_name in self.slots:
            obj.data.materials.append(material(slot_name))
        set_auto_smooth(obj, smooth_angle_deg)
        return obj


def set_auto_smooth(obj: bpy.types.Object, angle_deg: float) -> None:
    """按角度设置平滑；硬表面保持锐边，曲面保持连续高光。"""
    mesh = obj.data
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(mesh)
    threshold = math.radians(angle_deg)
    for edge in bm.edges:
        if len(edge.link_faces) == 2 and edge.calc_face_angle(0.0) > threshold:
            edge.smooth = False
        elif len(edge.link_faces) != 2:
            edge.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    if hasattr(mesh, "set_sharp_from_angle"):
        mesh.set_sharp_from_angle(angle=threshold)


# ---------------------------------------------------------------------------
# 材质
# ---------------------------------------------------------------------------

MATERIAL_BINDINGS: dict[str, dict] = {}
MATERIAL_BINDINGS_PATH = GODOT_ASSETS_DIR / "materials" / "material-bindings.json"


def bind_surface(name: str, surface: str, tint=(1.0, 1.0, 1.0), uv_meters: float = 2.0, metallic: float | None = None,
                 shader: str = "standard", **params) -> str:
    """登记材质名到引擎表面族（材质库贴图集）与色调的绑定；返回材质名便于链式使用。"""
    MATERIAL_BINDINGS[name] = {"surface": surface, "tint": [round(c, 4) for c in tint], "uvMeters": uv_meters,
                               "shader": shader, **({"metallic": metallic} if metallic is not None else {}), **params}
    material(name, base_color=(*tint, 1.0))
    return name


def write_material_bindings() -> None:
    """合并写入绑定表：多个构建脚本各自贡献条目，同名条目以本次为准。"""
    existing = {}
    if MATERIAL_BINDINGS_PATH.exists():
        existing = json.loads(MATERIAL_BINDINGS_PATH.read_text(encoding="utf-8")).get("materials", {})
    existing.update(MATERIAL_BINDINGS)
    MATERIAL_BINDINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    MATERIAL_BINDINGS_PATH.write_text(json.dumps({"schemaVersion": 1, "materials": dict(sorted(existing.items()))},
                                                 indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def material(name: str, base_color=(0.6, 0.6, 0.6, 1.0), roughness: float = 0.8, metallic: float = 0.0,
             emission=None) -> bpy.types.Material:
    """按规范名（mat.<asset>.<slot> 或 mat.<surface>）取得材质；运行时由引擎侧材质绑定表替换为正式着色器。"""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    principled = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if principled is not None:
        principled.inputs["Base Color"].default_value = base_color
        principled.inputs["Roughness"].default_value = roughness
        principled.inputs["Metallic"].default_value = metallic
        if emission is not None:
            principled.inputs["Emission Color"].default_value = emission
            principled.inputs["Emission Strength"].default_value = 1.0
    return mat


# ---------------------------------------------------------------------------
# UV 与遮罩
# ---------------------------------------------------------------------------

def box_uv(obj: bpy.types.Object, meters_per_unit: float = 2.0, uv_name: str = "UVMap") -> None:
    """世界尺度盒式投影 UV：按面法线主轴投影，保证全资产纹素密度一致、无拉伸。"""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.new(uv_name)
    world = obj.matrix_world
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            p = world @ loop.vert.co
            if az >= ax and az >= ay:
                u, v = p.x, p.y
            elif ax >= ay:
                u, v = p.y * (1 if n.x > 0 else -1), p.z
            else:
                u, v = p.x * (-1 if n.y > 0 else 1), p.z
            loop[uv_layer].uv = (u / meters_per_unit, v / meters_per_unit)
    bm.to_mesh(mesh)
    bm.free()


def paint_masks(obj: bpy.types.Object, soot_points: Sequence[tuple[float, float, float]] = (), soot_radius: float = 3.0,
                ground_z: float = 0.0, rust_height: float = 1.6, ao_floor: float = 0.55) -> None:
    """写入成因遮罩顶点色：R=烟熏（靠近烟囱口/炉口）、G=锈流与水渍（自地面向上衰减）、B=边缘磨损（凸边）、A=近似遮蔽。"""
    mesh = obj.data
    attribute = mesh.color_attributes.get(MASK_ATTRIBUTE) or mesh.color_attributes.new(MASK_ATTRIBUTE, "BYTE_COLOR", "POINT")
    mesh.color_attributes.active_color = attribute
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    world = obj.matrix_world
    convexity = [0.0] * len(bm.verts)
    for vert in bm.verts:
        if not vert.link_faces:
            continue
        normal_spread = 0.0
        for face in vert.link_faces:
            normal_spread += (1.0 - face.normal.dot(vert.normal))
        convexity[vert.index] = min(1.0, normal_spread / max(1, len(vert.link_faces)) * 3.0)
    heights = [(world @ v.co).z for v in bm.verts]
    max_height = max(heights) if heights else 1.0
    colors = []
    for vert in bm.verts:
        p = world @ vert.co
        soot = 0.0
        for sx, sy, sz in soot_points:
            d = (Vector((sx, sy, sz)) - p).length
            soot = max(soot, max(0.0, 1.0 - d / soot_radius) ** 1.5)
        rel = max(0.0, p.z - ground_z)
        rust = max(0.0, 1.0 - rel / rust_height) ** 1.4
        wear = convexity[vert.index]
        occlusion = ao_floor + (1.0 - ao_floor) * min(1.0, rel / max(0.5, max_height * 0.35))
        if vert.normal.z < -0.5:
            occlusion *= 0.75
        colors.append((soot, rust, wear, occlusion))
    bm.free()
    for index, color in enumerate(colors):
        attribute.data[index].color = color


# ---------------------------------------------------------------------------
# 变换与导出
# ---------------------------------------------------------------------------

def select_only(objects: Iterable[bpy.types.Object]) -> None:
    for obj in bpy.context.scene.objects:
        obj.select_set(False)
    objects = list(objects)
    for obj in objects:
        obj.select_set(True)
    if objects:
        bpy.context.view_layer.objects.active = objects[0]


def apply_transforms(obj: bpy.types.Object) -> None:
    select_only([obj])
    with bpy.context.temp_override(active_object=obj, selected_editable_objects=[obj], selected_objects=[obj]):
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)


def join(objects: Sequence[bpy.types.Object], name: str) -> bpy.types.Object:
    objects = [o for o in objects if o is not None]
    target = objects[0]
    if len(objects) > 1:
        with bpy.context.temp_override(active_object=target, selected_editable_objects=objects, selected_objects=objects):
            bpy.ops.object.join()
    target.name = name
    target.data.name = name
    return target


def triangle_count(obj: bpy.types.Object) -> int:
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def export_glb(objects: Sequence[bpy.types.Object], path: Path, animations: bool = False, copyright_text: str = "",
               embed_images: bool = False) -> None:
    """导出 GLB；自建资产不嵌入贴图（由引擎材质库提供），第三方 CC0 道具嵌入其自带的 1K 贴图。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    select_only(objects)
    kwargs = dict(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_image_format="AUTO" if embed_images else "NONE",
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_animations=animations,
        export_copyright=copyright_text,
    )
    rna = bpy.ops.export_scene.gltf.get_rna_type().properties
    if "export_vertex_color" in rna:
        items = [e.identifier for e in rna["export_vertex_color"].enum_items]
        kwargs["export_vertex_color"] = "ACTIVE" if "ACTIVE" in items else items[0]
    if "export_all_vertex_colors" in rna:
        kwargs["export_all_vertex_colors"] = False
    bpy.ops.export_scene.gltf(**kwargs)
    if embed_images:
        from glb_images import normalize_scalar_images
        normalize_scalar_images(path)


def write_model_json(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def relpath_from_assets(path: Path) -> str:
    return path.relative_to(GODOT_ASSETS_DIR).as_posix()


def env_flag(name: str) -> bool:
    return os.environ.get(name, "") not in ("", "0", "false")
