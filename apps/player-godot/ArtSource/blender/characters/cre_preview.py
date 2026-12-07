"""生物原型的评审预览：3/4 静止视图、行走中帧、1.8 m 人形比例尺、40 m 剪影、逐动作关键帧条与对照拼图。

核心职责：导出完成后在同一场景加入灰色地面与人形剪影（均不进入 GLB），用 Workbench 顶点色（Tint×遮蔽）
          渲染固定机位的检查图，并用 chr_preview.contact_sheet 拼接为条带与总览。
交互契约：`render_all(obj, arm, cid, out_dir, clips)` 返回生成的 PNG 路径列表；clips 为 {动作名: 帧数}；
          机位按网格包围盒自动取景，前向 −Y，3/4 视角自左前上方（与游戏斜俯视相近）；“rest34” 为 idle 首帧
          （无人机的扫描光线在绑定姿态下是展开的，只有动作里才缩起），悬停体的 3/4 视角只框机体。
约束与禁忌：只写 ArtSource/work/previews/creatures；预览用颜色属性与辅助物体在导出之后创建；不改动画数据。
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
from mathutils import Vector

from chr_mesh import Builder, ellipsoid, tube
from chr_preview import _camera, _preview_color, contact_sheet, render, setup
from cre_core import solo


def _flat_object(name: str, verts: list, faces: list, color) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    attr = mesh.color_attributes.new("Preview", "FLOAT_COLOR", "CORNER")
    for d in attr.data:
        d.color = (*color, 1.0)
    mesh.color_attributes.active_color = attr
    mesh.color_attributes.render_color_index = 0
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def ground(size: float = 30.0) -> bpy.types.Object:
    s = size / 2
    return _flat_object("preview_ground", [(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [(0, 1, 2, 3)],
                        (0.42, 0.42, 0.40))


def human(x: float, y: float) -> bpy.types.Object:
    """1.8 m 人形剪影（深灰），面朝 −Y。"""
    b = Builder()
    g = (0.16, 0.16, 0.17)
    for sx in (1, -1):
        tube(b, [(x + 0.1 * sx, y, 0.02), (x + 0.1 * sx, y, 0.5), (x + 0.1 * sx, y, 0.92)], 0.065, "skin", g, {},
             segments=8)
        tube(b, [(x + 0.23 * sx, y, 1.45), (x + 0.27 * sx, y, 1.12), (x + 0.28 * sx, y - 0.03, 0.82)], 0.045, "skin",
             g, {}, segments=8)
    ellipsoid(b, (x, y, 1.2), (0.2, 0.13, 0.34), "skin", g, {}, rings=6, segments=10)
    ellipsoid(b, (x, y, 1.68), (0.09, 0.1, 0.12), "skin", g, {}, rings=6, segments=10)
    return _flat_object("preview_human", [tuple(c) for c in b.co], b.faces, g)


def _bounds(obj) -> tuple:
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    ev.to_mesh_clear()
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def _cam34(name: str, lo: Vector, hi: Vector, az: float = 35.0, el: float = 28.0, scale: float = 1.25):
    mid = (lo + hi) / 2
    size = max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z)
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    return _camera(name, mid + d * 12.0, mid, size * scale)


def _cam_side(name: str, lo: Vector, hi: Vector, scale: float = 1.15, extra: float = 0.0):
    mid = (lo + hi) / 2
    size = max(hi.y - lo.y + extra, (hi.z - lo.z + 0.2) * 1.5)
    target = Vector((0, mid.y, max(mid.z, size / 3.2)))
    return _camera(name, target + Vector((12.0, 0, 0)), target, size * scale)


def _strip(obj, arm, cid: str, out_dir: Path, clip: str, frames: int, cam, count: int) -> Path:
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 384, 256
    solo(arm, clip)
    paths = []
    for i in range(count):
        f = int(round(frames * i / count))
        scene.frame_set(f)
        paths.append(render(out_dir / "frames" / f"{cid}_{clip}_{f:03d}.png", cam))
    solo(arm, None)
    scene.frame_set(0)
    return contact_sheet(paths, 4, out_dir / f"{cid}_{clip}_strip.png")


def render_all(obj, arm, cid: str, out_dir: Path, clips: dict, side_cam_extra: float = 0.0) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "frames").mkdir(exist_ok=True)
    setup()
    scene = bpy.context.scene
    scene.display.shading.show_specular_highlight = False
    _preview_color(obj)
    ground()
    solo(arm, "idle")
    scene.frame_set(0)
    lo, hi = _bounds(obj)
    lo.z = 0.0 if lo.z < 0.6 else lo.z - 0.15  # 悬停体（无人机）只框机体，不框到地面
    scene.render.resolution_x, scene.render.resolution_y = 768, 512
    cam = _cam34("cam_34", lo, hi)
    out = [render(out_dir / f"{cid}_rest34.png", cam)]
    solo(arm, "walk")
    scene.frame_set(int(round(clips["walk"] * 0.375)))
    out.append(render(out_dir / f"{cid}_walk34.png", cam))
    solo(arm, "idle")
    scene.frame_set(0)
    lo.z = 0.0
    man = human(0.0, lo.y - 0.75)
    lo2, hi2 = lo.copy(), hi.copy()
    lo2.y -= 1.05
    hi2.z = max(hi2.z, 1.85)
    out.append(render(out_dir / f"{cid}_scale.png", _cam_side("cam_scale", lo2, hi2, 1.15, side_cam_extra)))
    far = _cam34("cam_far", lo, hi, az=70.0, el=50.0, scale=1.0)
    far.data.ortho_scale = 21.0
    out.append(render(out_dir / f"{cid}_far40m.png", far))
    bpy.data.objects.remove(man)
    side = _cam_side("cam_side", lo, hi, 1.1, side_cam_extra)
    for clip, frames in clips.items():
        count = 8 if clip == "walk" else 8
        out.append(_strip(obj, arm, cid, out_dir, clip, frames, side, count))
    scene.render.resolution_x, scene.render.resolution_y = 768, 512
    out.append(contact_sheet(out[:4], 2, out_dir / f"{cid}_sheet.png"))
    return out
