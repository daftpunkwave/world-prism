"""暖谷植被的评审渲染：单件 3/4 视图、同屏阵列与“斜俯视 40–80 米”小园景。

核心职责：用工作台渲染出图；预览色 = 材质贴图平均色 × 绑定色调（近似引擎里的最终颜色，而不是只看色调），
          发光槽显示为亮青绿；可加暖谷湿土地面、青绿水面与 1.9 米的人形比例尺。
交互契约：由 build_vegetation_warmvale.py 在 WP_PREVIEW=1 时调用；输出到 ArtSource/work/previews/warmvale/。
约束与禁忌：只做评审用临时物体（地面、水面、人形、相机），渲染后全部删除，不影响导出的资产。
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

import wp_blender as wp

PREVIEW_DIR = wp.ART_SOURCE_DIR / "work" / "previews" / "warmvale"
# 材质库贴图的平均 sRGB 色（由 Player.Godot/Assets/materials/textures/<surface>/<surface>_BC_1k.png 统计）。
TEXTURE_MEAN = {"trim.nature.moss": (0.289, 0.398, 0.097), "trim.nature.bark": (0.475, 0.401, 0.315),
                "trim.fabric.canvas": (0.662, 0.666, 0.684), "env.grayharbor.mud": (0.611, 0.544, 0.43),
                "env.grayharbor.rock": (0.307, 0.332, 0.356)}
GLOW = (0.45, 1.0, 0.72)
SOIL = (0.27, 0.25, 0.18)
WATER = (0.2, 0.33, 0.29)


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _material(name: str, srgb) -> bpy.types.Material:
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*(_lin(c) for c in srgb), 1.0)
    return m


def apply_colors(objects) -> None:
    for obj in objects:
        for m in obj.data.materials:
            binding = wp.MATERIAL_BINDINGS.get(re.sub(r"\.\d{3}$", "", m.name))
            if not binding:
                continue
            if binding.get("role") == "bio-glow":
                srgb = GLOW
            else:
                base = TEXTURE_MEAN.get(binding["surface"], (0.5, 0.5, 0.5))
                srgb = tuple(min(1.0, t * b) for t, b in zip(binding["tint"], base))
            m.diffuse_color = (*(_lin(c) for c in srgb), 1.0)
            m.metallic = 0.0
            m.roughness = 0.8


def _plane(name: str, lo, hi, z: float, color) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(lo[0], lo[1], z), (hi[0], lo[1], z), (hi[0], hi[1], z), (lo[0], hi[1], z)], [], [(0, 1, 2, 3)])
    mesh.materials.append(_material(name, color))
    return wp.link(bpy.data.objects.new(name, mesh))


def figure(location) -> bpy.types.Object:
    """1.9 米人形比例尺（根庭人身高约 1.85–2.0 米）。"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.2, radius2=0.17, depth=1.6,
                          matrix=Matrix.Translation((0, 0, 0.8)))
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.14, matrix=Matrix.Translation((0, 0, 1.76)))
    mesh = bpy.data.meshes.new("preview-figure")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(_material("preview-figure", (0.55, 0.6, 0.75)))
    obj = wp.link(bpy.data.objects.new("preview-figure", mesh))
    obj.location = location
    return obj


def _bounds(objects):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in objects for v in o.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _setup(scene) -> None:
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_shadows = True
    shading.shadow_intensity = 0.55
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.9
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    if scene.world is None:
        scene.world = bpy.data.worlds.new("preview-world")
    scene.world.color = (0.42, 0.46, 0.5)


def render(objects, path: Path, azimuth_deg: float, elevation_deg: float, zoom: float = 1.0, focus=None,
           water_z: float | None = None, scale_figure: bool = True, distance: float | None = None, lens: float = 35.0,
           water_min_y: float | None = None) -> None:
    """distance=None 为正交 3/4 视图（按包围盒取景）；给定 distance 时为透视相机，模拟游戏斜俯视镜头。
    water_min_y 给定时水面只铺在 y ≥ water_min_y 的一侧（岸线）。"""
    scene = bpy.context.scene
    _setup(scene)
    apply_colors(objects)
    lo, hi = _bounds(objects)
    center = Vector(focus) if focus is not None else (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.8)
    temp = []
    extent = max(radius * 8, (distance or 0) * 2.5)
    temp.append(_plane("preview-soil", (center.x - extent, center.y - extent), (center.x + extent, center.y + extent), -0.005, SOIL))
    if water_z is not None:
        y0 = center.y - extent if water_min_y is None else water_min_y
        temp.append(_plane("preview-water", (center.x - extent, y0), (center.x + extent, center.y + extent), water_z, WATER))
    if scale_figure:
        temp.append(figure((hi.x + 0.6, (lo.y + hi.y) / 2, 0.0)))
    cam_data = bpy.data.cameras.new("preview-cam")
    az, el = math.radians(azimuth_deg), math.radians(elevation_deg)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    if distance is None:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = radius * 2.1 / zoom
        offset = direction * radius * 4
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
        offset = direction * distance
    cam_data.clip_end = extent * 4
    cam = wp.link(bpy.data.objects.new("preview-cam", cam_data))
    cam.location = center + offset
    cam.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.filepath = str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    for obj in temp + [cam]:
        data = obj.data
        bpy.data.objects.remove(obj)
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Camera):
            bpy.data.cameras.remove(data)
