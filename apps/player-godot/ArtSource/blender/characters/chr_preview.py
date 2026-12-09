"""角色预览渲染与拼图。

核心职责：在导出完成后的同一场景里，用 Workbench 顶点色着色（Tint 的 RGB×遮蔽 A）渲染正面与 45° 俯视
          斜视图、行走关键帧检查图，并把多张 PNG 拼成对照表。
交互契约：`render_views(obj, arm, out_dir, char_id)` 返回生成的 PNG 路径列表；`contact_sheet(paths, cols, out)`
          以 numpy 拼接同尺寸图片。只写入 ArtSource/work 下的预览目录。
约束与禁忌：预览专用的颜色属性只在导出之后创建，绝不进入 GLB；不修改材质与骨骼动画数据。
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


def _preview_color(obj: bpy.types.Object) -> None:
    mesh = obj.data
    src = mesh.color_attributes["Tint"]
    dst = mesh.color_attributes.get("Preview") or mesh.color_attributes.new("Preview", "FLOAT_COLOR", "CORNER")
    data = np.empty(len(src.data) * 4, dtype=np.float32)
    src.data.foreach_get("color", data)
    data = data.reshape(-1, 4)
    a = data[:, 3:4]
    data[:, :3] = data[:, :3] * (0.35 + 0.65 * a)
    data[:, 3] = 1.0
    dst.data.foreach_set("color", data.ravel())
    mesh.color_attributes.active_color = dst
    mesh.color_attributes.render_color_index = mesh.color_attributes.find("Preview")


def setup(resolution: int = 512) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.film_transparent = False
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "VERTEX"
    shading.show_backface_culling = True
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_shadows = True
    shading.shadow_intensity = 0.35
    scene.display.render_aa = "8"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("preview")
    scene.world.color = (0.32, 0.34, 0.36)
    scene.view_settings.view_transform = "Standard"


def _camera(name: str, loc: Vector, target: Vector, ortho: float) -> bpy.types.Object:
    cam_data = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho
    cam = bpy.data.objects.get(name) or bpy.data.objects.new(name, cam_data)
    if cam.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
    return cam


def _set_track(arm: bpy.types.Object, name: str | None) -> None:
    for tr in arm.animation_data.nla_tracks:
        tr.mute = tr.name != name
    if name is None:
        # 全部轨道静音后姿态骨仍保留上次求值结果，需显式归零才能得到静止姿态
        for pb in arm.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)


def render(path: Path, cam: bpy.types.Object) -> Path:
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return path


def render_views(obj, arm, out_dir: Path, char_id: str, height: float, closeup: bool = False) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    setup()
    _preview_color(obj)
    _set_track(arm, None)
    bpy.context.scene.frame_set(0)
    mid = Vector((0, 0, height * 0.52))
    ortho = height * 1.18
    front = _camera("cam_front", Vector((0, -6, height * 0.52)), mid, ortho)
    a = math.radians(30)
    oblique = _camera("cam_oblique", Vector((math.sin(a) * 4.2, -math.cos(a) * 4.2, height * 0.5 + 4.2)), mid, ortho)
    side = _camera("cam_side", Vector((6, 0, height * 0.52)), mid, ortho)
    out = [render(out_dir / f"{char_id}_front.png", front), render(out_dir / f"{char_id}_oblique.png", oblique),
           render(out_dir / f"{char_id}_side.png", side)]
    if closeup:
        top = Vector((0, 0, height - 0.2))
        out.append(render(out_dir / f"{char_id}_face.png", _camera("cam_face", top + Vector((0.25, -1.5, 0.05)), top, 0.55)))
    return out


def render_anim_frames(obj, arm, out_dir: Path, char_id: str, height: float, track: str, frames: list,
                       view: str = "front") -> list:
    _set_track(arm, track)
    mid = Vector((0, 0, height * 0.52))
    if view == "side":
        cam = _camera("cam_side", Vector((6, 0, height * 0.52)), mid, height * 1.18)
    elif view == "oblique":
        a = math.radians(35)
        cam = _camera("cam_oblique", Vector((math.sin(a) * 4.2, -math.cos(a) * 4.2, height * 0.5 + 4.2)), mid,
                      height * 1.18)
    else:
        cam = _camera("cam_front", Vector((0, -6, height * 0.52)), mid, height * 1.18)
    out = []
    for f in frames:
        bpy.context.scene.frame_set(f)
        out.append(render(out_dir / f"{char_id}_{track}_{view}_{f:02d}.png", cam))
    _set_track(arm, None)
    bpy.context.scene.frame_set(0)
    return out


def contact_sheet(paths: list, cols: int, out: Path, label_gap: int = 4, half: bool = False) -> Path:
    imgs = []
    for p in paths:
        img = bpy.data.images.load(str(p), check_existing=False)
        w, h = img.size
        arr = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        imgs.append(arr.reshape(h, w, 4))
        bpy.data.images.remove(img)
    h, w = imgs[0].shape[:2]
    rows = (len(imgs) + cols - 1) // cols
    sheet = np.full(((h + label_gap) * rows, (w + label_gap) * cols, 4), 0.12, dtype=np.float32)
    sheet[..., 3] = 1.0
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * (h + label_gap)
        x0 = c * (w + label_gap)
        sheet[y0:y0 + h, x0:x0 + w] = im[:h, :w]
    if half:
        sheet = sheet[: sheet.shape[0] // 2 * 2, : sheet.shape[1] // 2 * 2]
        sheet = 0.25 * (sheet[0::2, 0::2] + sheet[1::2, 0::2] + sheet[0::2, 1::2] + sheet[1::2, 1::2])
    H, W = sheet.shape[:2]
    img = bpy.data.images.new("sheet", W, H, alpha=False)
    img.pixels.foreach_set(sheet.ravel())
    img.filepath_raw = str(out)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return out


def lineup(glbs: list, out: Path, spacing: float = 0.95, small_scale: float = 0.25, clip: str | None = None,
           frame: int = 0) -> list:
    """把导出的 GLB 重新导入同一场景排成一行，用 45° 俯视正交相机渲染全尺寸与 25% 缩略两张图；
    clip 给定时每个骨架只保留同名 NLA 轨道并停在 frame 帧（检查坐姿/劳作等姿态的整体剪影）。"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup()
    x0 = -spacing * (len(glbs) - 1) / 2
    for i, path in enumerate(glbs):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(path))
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.parent is None:
                o.location.x += x0 + spacing * i
            if o.type == "MESH" and o.data.color_attributes:
                attr = o.data.color_attributes[0]
                o.data.color_attributes.active_color = attr
                o.data.color_attributes.render_color_index = 0
            if clip and o.type == "ARMATURE" and o.animation_data:
                o.animation_data.action = None
                for tr in o.animation_data.nla_tracks:
                    tr.mute = tr.name != clip
    if clip:
        bpy.context.scene.frame_set(frame)
    width = spacing * len(glbs) + 0.4
    scene = bpy.context.scene
    target = Vector((0, 0, 0.85))
    cam = _camera("cam_lineup", target + Vector((0, -6, 6)), target, width)
    scene.render.resolution_x = 2400
    scene.render.resolution_y = int(2400 * 2.6 / width)
    full = render(out, cam)
    scene.render.resolution_x = int(2400 * small_scale)
    scene.render.resolution_y = int(scene.render.resolution_y * small_scale)
    small = render(out.with_name(out.stem + "-25pct.png"), cam)
    return [full, small]
