"""外域据点资产的统一收尾：硬边倒角、分槽世界尺度 UV、成因遮罩、有机/硬表面分组平滑与挂点空物体。

核心职责：把 frontier_kit.Piece 中累积的 bmesh 生成对象；只给硬表面基元之间的硬边倒角（毛石与有机面自带造型不再倒角）；
          未锁定 UV 的面按材质槽 uvMeters 做盒式投影；写 Mask 顶点色（R 烟熏 / G 水渍锈流 / B 恒为 0 / A 近似遮蔽）；
          有机软面按 72°、其余按 32° 设置锐边；最后移除临时面层并生成 socket.* 空物体。
交互契约：finish(piece, ...) 返回 (对象, 挂点列表)；对象名、材质槽与 Piece 一致，Mask 为活动颜色属性以便 glTF 导出 COLOR_0。
约束与禁忌：B 通道是引擎的玻璃窗光标记，此处恒为 0；不改动 wp_blender 与 kit_architecture 的既有行为。
"""

from __future__ import annotations

import math

import bmesh
import bpy

import kit_architecture as kit
import wp_blender as wp
from frontier_kit import LOCKED, SOFT, SOFT_FACE, UV_NAME, Piece, slot_meters


def _box_uv(obj: bpy.types.Object) -> None:
    meters = [slot_meters(m.name) for m in obj.data.materials]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.get(UV_NAME) or bm.loops.layers.uv.new(UV_NAME)
    locked = bm.faces.layers.int.get(LOCKED)
    for face in bm.faces:
        if locked is not None and face[locked]:
            continue
        m = meters[face.material_index] if face.material_index < len(meters) else 2.0
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            q = loop.vert.co
            if az >= ax and az >= ay:
                uu, vv = q.x, q.y
            elif ax >= ay:
                uu, vv = q.y * (1 if n.x > 0 else -1), q.z
            else:
                uu, vv = q.x * (-1 if n.y > 0 else 1), q.z
            loop[uv].uv = (uu / m, vv / m)
    bm.to_mesh(obj.data)
    bm.free()


def _mark_bevel_edges(obj: bpy.types.Object) -> int:
    """只给硬表面基元之间的硬边（>65°）写倒角权重；有机面与自带削角的毛石不重复倒角，省下面数。"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    soft = bm.faces.layers.int.get(SOFT)
    weight = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    limit = math.radians(65)
    marked = 0
    for edge in bm.edges:
        linked = edge.link_faces
        hard = len(linked) == 2 and all(f[soft] == 0 for f in linked) and edge.calc_face_angle(0.0) > limit
        edge[weight] = 1.0 if hard else 0.0
        marked += hard
    bm.to_mesh(obj.data)
    bm.free()
    return marked


def _smooth(obj: bpy.types.Object, soft_angle: float, hard_angle: float) -> None:
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    soft = bm.faces.layers.int.get(SOFT)
    lo, hi = math.radians(hard_angle), math.radians(soft_angle)
    for face in bm.faces:
        face.smooth = True
    for edge in bm.edges:
        linked = edge.link_faces
        if len(linked) != 2:
            edge.smooth = False
            continue
        limit = hi if soft is not None and linked[0][soft] == SOFT_FACE and linked[1][soft] == SOFT_FACE else lo
        edge.smooth = edge.calc_face_angle(0.0) <= limit
    bm.to_mesh(mesh)
    bm.free()


def finish(p: Piece, bevel_width: float = 0.015, ground_z: float = 0.0, rust_height: float = 1.8,
           soft_angle: float = 72.0, hard_angle: float = 32.0):
    """倒角 → 分槽世界尺度 UV → 成因遮罩 → 有机/硬表面分组平滑 → 挂点。返回 (对象, 挂点列表)。"""
    obj = p.builder.build(smooth_angle_deg=hard_angle)
    if bevel_width > 0 and _mark_bevel_edges(obj):
        modifier = obj.modifiers.new("bevel", "BEVEL")
        modifier.width = bevel_width
        modifier.segments = 1
        modifier.limit_method = "WEIGHT"
        modifier.use_clamp_overlap = True
        with bpy.context.temp_override(object=obj, active_object=obj):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    _box_uv(obj)
    kit.paint_building_masks(obj, [], p.soot_points, ground_z, rust_height)
    _smooth(obj, soft_angle, hard_angle)
    mesh = obj.data
    for name in (SOFT, LOCKED, kit.GLASS_LAYER, "bevel_weight_edge"):
        attribute = mesh.attributes.get(name)
        if attribute is not None:
            mesh.attributes.remove(attribute)
    mask = mesh.color_attributes.get(wp.MASK_ATTRIBUTE)
    if mask is not None:
        mesh.color_attributes.active_color = mask
    sockets = []
    for name, location in p.sockets:
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = "SPHERE"
        empty.empty_display_size = 0.4
        empty.location = location
        wp.link(empty)
        empty.parent = obj
        sockets.append(empty)
    return obj, sockets
