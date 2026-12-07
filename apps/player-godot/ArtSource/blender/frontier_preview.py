"""外域据点资产的评审预览：单件 3/4 斜视渲染与拼版总览图。

核心职责：用 Workbench（工作室光、腔体描边、投影）按材质色调渲染每件资产的 3/4 斜视图，并在画面左下写资产名与三角面数；
          全部单件图拼成一张总览图，供剪影、层次与磨损评审。
交互契约：render() 只在当前场景临时添加地面、相机与标签，渲染后全部移除，不影响导出；contact_sheet() 读入单件 PNG 拼版。
约束与禁忌：预览图只写入 ArtSource/work/previews/，不进入游戏资源目录；材质视口色仅用于预览，不改变导出的节点材质。
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Sequence

import bpy
import numpy as np
from mathutils import Vector

import wp_blender as wp

WIDTH, HEIGHT = 640, 480


def _preview_colors() -> None:
    for mat in bpy.data.materials:
        binding = wp.MATERIAL_BINDINGS.get(mat.name, {})
        tint = binding.get("tint", (0.6, 0.6, 0.6))
        role = binding.get("role")
        if role == "radiator":
            color = (1.0, 0.45, 0.12)
        elif role in ("anchor-light", "signal"):
            color = (0.35, 0.9, 1.0)
        else:
            color = tuple(tint)
        mat.diffuse_color = (*color, 1.0)


def _bounds(objects: Sequence[bpy.types.Object], ground_z: float):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for obj in objects:
        if obj.type != "MESH":
            continue
        world = obj.matrix_world
        for v in obj.data.vertices:
            q = world @ v.co
            if q.z < ground_z - 0.4:
                continue
            lo = Vector((min(lo.x, q.x), min(lo.y, q.y), min(lo.z, q.z)))
            hi = Vector((max(hi.x, q.x), max(hi.y, q.y), max(hi.z, q.z)))
    return lo, hi


def render(label: str, objects: Sequence[bpy.types.Object], path: Path, ground_z: float = 0.0, hole: float = 0.0) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_shadows = True
    shading.shadow_intensity = 0.55
    scene.display.light_direction = (0.5, -0.45, 0.74)
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("preview")
    world.color = (0.58, 0.64, 0.7)
    scene.world = world
    _preview_colors()

    lo, hi = _bounds(objects, ground_z)
    center = (lo + hi) / 2
    size = hi - lo
    temp = []
    ground_mat = bpy.data.materials.new("preview.ground")
    ground_mat.diffuse_color = (0.8, 0.82, 0.84, 1.0)
    mesh = bpy.data.meshes.new("preview.ground")
    extent = max(size.x, size.y, size.z) * 2.5 + 10.0
    # 地面为圆环：hole > 0 时在原点留出地形开口（深根井竖井），模拟引擎侧的地形下挖。
    segments = 48
    inner = max(hole, 0.01)
    verts = [(math.cos(2 * math.pi * i / segments) * r, math.sin(2 * math.pi * i / segments) * r, ground_z)
             for r in (inner, extent) for i in range(segments)]
    faces = [(i, (i + 1) % segments, segments + (i + 1) % segments, segments + i) for i in range(segments)]
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(ground_mat)
    ground = bpy.data.objects.new("preview.ground", mesh)
    wp.link(ground)
    temp.append(ground)

    azimuth, elevation = math.radians(-38), math.radians(28)
    direction = Vector((math.sin(azimuth) * math.cos(elevation), -math.cos(azimuth) * math.cos(elevation), math.sin(elevation)))
    right = -direction.cross(Vector((0, 0, 1))).normalized()
    up = -right.cross(direction).normalized()
    xs, ys = [], []
    for obj in objects:
        if obj.type != "MESH":
            continue
        for v in obj.data.vertices:
            q = obj.matrix_world @ v.co
            if q.z >= ground_z - 0.4:
                xs.append((q - center).dot(right))
                ys.append((q - center).dot(up))
    # 正交 3/4 斜视：按投影范围紧贴取景，底部留出标签位置。
    span_x, span_y = max(xs) - min(xs), max(ys) - min(ys)
    scale = max(span_x / 0.9, span_y / 0.8 * WIDTH / HEIGHT)
    camera_data = bpy.data.cameras.new("preview")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = scale
    radius = max(size.length, 1.0)
    camera_data.clip_end = radius * 6
    camera = bpy.data.objects.new("preview", camera_data)
    wp.link(camera)
    offset = right * (max(xs) + min(xs)) / 2 + up * ((max(ys) + min(ys)) / 2 - scale * HEIGHT / WIDTH * 0.03)
    camera.location = center + offset + direction * radius * 3
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    temp.append(camera)

    text_data = bpy.data.curves.new("preview.label", "FONT")
    text_data.body = label
    text_data.size = scale * 0.05
    text_mat = bpy.data.materials.new("preview.label")
    text_mat.diffuse_color = (0.05, 0.06, 0.07, 1.0)
    text_data.materials.append(text_mat)
    text = bpy.data.objects.new("preview.label", text_data)
    wp.link(text)
    text.parent = camera
    text.location = (-scale * 0.48, -scale * HEIGHT / WIDTH * 0.47, -radius * 0.5)
    temp.append(text)

    scene.render.filepath = str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    for obj in temp:
        bpy.data.objects.remove(obj)


def contact_sheet(paths: Sequence[Path], out: Path, columns: int = 5) -> None:
    """拼版并 2×2 降采样（单格 320×240），便于整体评审剪影。"""
    images = [bpy.data.images.load(str(p)) for p in paths]
    w, h = images[0].size
    rows = math.ceil(len(images) / columns)
    sheet = np.zeros((rows * h, columns * w, 4), dtype=np.float32)
    sheet[..., :3] = 0.16
    sheet[..., 3] = 1.0
    for index, image in enumerate(images):
        pixels = np.empty(w * h * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        row, col = divmod(index, columns)
        y0 = (rows - 1 - row) * h
        sheet[y0:y0 + h, col * w:(col + 1) * w] = pixels.reshape(h, w, 4)
    sheet = sheet.reshape(rows * h // 2, 2, columns * w // 2, 2, 4).mean(axis=(1, 3))
    result = bpy.data.images.new("frontier-sheet", columns * w // 2, rows * h // 2, alpha=False)
    result.pixels.foreach_set(sheet.ravel())
    out.parent.mkdir(parents=True, exist_ok=True)
    result.filepath_raw = str(out)
    result.file_format = "PNG"
    result.save()
