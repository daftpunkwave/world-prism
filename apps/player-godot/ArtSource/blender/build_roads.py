"""生成九条道路、七条外域小径与灰港城内街道的路面、过河桥与路标，并导出道路路径数据。

核心职责：沿 world_layout 的平滑纵断面生成带路肩的路面带，在跨河段生成混凝土桥，沿路布置界桩；城内按 world_city 生成环街与放射街；
          导出每条服务端道路的中心线（Godot 坐标）供车队沿已知路线插值展示。
交互契约：输出 Assets/environments/grayharbor/env.grayharbor.roads.glb（对象名 env.grayharbor.road.<roadId>、
          env.grayharbor.trail.<trailId>、env.grayharbor.street.<streetId>、env.grayharbor.bridge.<roadId>.<n>）与 road-paths.json；
          只有 road.* 对应服务端道路并接受路面状态，trail.* 与 street.* 只是表现；路面 UV 的 u 横跨路宽 0–1，v 沿路每 8 米一个单位。
约束与禁忌：路面状态（开放/受限/关闭）只由引擎着色器参数表达，禁止把状态画进网格；路径数据只用于展示插值。
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world_city as wc  # noqa: E402；脚本先设置导入目录，再加载构建模块
import world_layout as wl  # noqa: E402；脚本先设置导入目录，再加载构建模块
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块

OUTPUT_DIR = wp.GODOT_ASSETS_DIR / "environments" / "grayharbor"
SHOULDER = 1.6


def road_ribbon(road_id: str, profile, width: float = wl.ROAD_WIDTH, prefix: str = "road", shoulder: float = SHOULDER):
    pts = np.array([(p[0], p[1]) for p in profile])
    heights = np.array([p[2] for p in profile])
    tangents = np.gradient(pts, axis=0)
    tangents /= np.linalg.norm(tangents, axis=1)[:, None] + 1e-9
    normals = np.stack([-tangents[:, 1], tangents[:, 0]], axis=1)
    distance = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    builder = wp.MeshBuilder(f"env.grayharbor.{prefix}.{road_id}", ["mat.env.grayharbor.road"])
    bm = builder.bm
    uv = bm.loops.layers.uv.new("UVMap")
    color = bm.loops.layers.color.new(wp.MASK_ATTRIBUTE)
    # 横断面：外路肩（透明融入地表）- 路面 - 外路肩；路面略拱起便于排水与高光。
    offsets = [-(width / 2 + shoulder), -width / 2, 0.0, width / 2, width / 2 + shoulder]
    lift = [0.02, 0.16, 0.24, 0.16, 0.02]
    alpha = [0.0, 1.0, 1.0, 1.0, 0.0]
    u_coords = [-0.25, 0.0, 0.5, 1.0, 1.25]
    rows = []
    for p, n, h in zip(pts, normals, heights):
        rows.append([bm.verts.new((float(p[0] + n[0] * offset), float(p[1] + n[1] * offset), float(h + lift_height)))
                     for offset, lift_height in zip(offsets, lift)])
    for i in range(len(rows) - 1):
        for k in range(len(offsets) - 1):
            face = bm.faces.new((rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]))
            corners = ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))
            for loop, (kk, ii) in zip(face.loops, corners):
                loop[uv].uv = (u_coords[kk], distance[ii] / 8.0)
                loop[color] = (0.0, 0.0, 0.0, alpha[kk])
    obj = builder.build(smooth_angle_deg=60.0)
    obj.data.color_attributes.active_color = obj.data.color_attributes[wp.MASK_ATTRIBUTE]
    return obj


def bridge_spans(profile):
    """找出路面高出地表较多的跨河段，返回（起点索引, 终点索引）。"""
    pts = np.array(profile)
    ground = wl.terrain_height(pts[:, 0], pts[:, 1], with_roads=False)
    river = wl.distance_to_polyline(pts[:, 0], pts[:, 1], wl.river_polyline())
    over = (river < wl.RIVER_WIDTH * 1.3) & (pts[:, 2] - ground > 1.2)
    spans, start = [], None
    for i, flag in enumerate(over):
        if flag and start is None:
            start = i
        if not flag and start is not None:
            spans.append((max(0, start - 2), min(len(pts) - 1, i + 1)))
            start = None
    if start is not None:
        spans.append((max(0, start - 2), len(pts) - 1))
    return spans


def bridge_mesh(road_id: str, index: int, profile, span):
    builder = wp.MeshBuilder(f"env.grayharbor.bridge.{road_id}.{index}",
                             ["mat.env.grayharbor.bridge-concrete", "mat.env.grayharbor.bridge-steel"])
    pts = np.array(profile[span[0]:span[1] + 1])
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        direction = (b - a)
        flat = Vector((direction.x, direction.y, 0)).normalized()
        side = Vector((-flat.y, flat.x, 0))
        center = (a + b) / 2
        length = direction.length + 0.05
        yaw = math.atan2(flat.y, flat.x)
        deck = Matrix.Translation(center + Vector((0, 0, -0.25))) @ Matrix.Rotation(yaw, 4, "Z")
        builder.oriented_box(deck, (length, wl.ROAD_WIDTH + 1.4, 0.7), "mat.env.grayharbor.bridge-concrete")
        for sign in (-1, 1):
            curb = Matrix.Translation(center + side * sign * (wl.ROAD_WIDTH / 2 + 0.45) + Vector((0, 0, 0.35))) @ Matrix.Rotation(yaw, 4, "Z")
            builder.oriented_box(curb, (length, 0.4, 0.5), "mat.env.grayharbor.bridge-concrete")
            rail_a = a + side * sign * (wl.ROAD_WIDTH / 2 + 0.5) + Vector((0, 0, 1.25))
            rail_b = b + side * sign * (wl.ROAD_WIDTH / 2 + 0.5) + Vector((0, 0, 1.25))
            builder.tube_between(rail_a, rail_b, 0.05, "mat.env.grayharbor.bridge-steel", 8)
            builder.tube_between(rail_a + Vector((0, 0, -0.45)), rail_b + Vector((0, 0, -0.45)), 0.035, "mat.env.grayharbor.bridge-steel", 8)
            builder.tube_between(rail_a + Vector((0, 0, -0.65)), rail_a + Vector((0, 0, 0.05)), 0.045, "mat.env.grayharbor.bridge-steel", 8)
        if i % 4 == 2:
            ground = float(wl.terrain_height(np.array([center.x]), np.array([center.y]), with_roads=False)[0])
            for sign in (-1, 1):
                pier_base = center + side * sign * 2.2
                height = center.z - 0.6 - (ground - 2.0)
                if height > 0.5:
                    builder.cylinder((pier_base.x, pier_base.y, ground - 2.0), 0.55, height, "mat.env.grayharbor.bridge-concrete", 12)
    obj = builder.build(smooth_angle_deg=40.0)
    wp.box_uv(obj, 2.5)
    wp.paint_masks(obj, ground_z=float(pts[:, 2].min()) - 3.0, rust_height=2.5)
    return obj


def road_posts(road_id: str, profile, every: float = 48.0):
    builder = wp.MeshBuilder(f"env.grayharbor.road-posts.{road_id}", ["mat.env.grayharbor.post-wood", "mat.env.grayharbor.post-reflector"])
    pts = np.array(profile)
    distance = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1))])
    next_mark = every * 0.5
    for i in range(1, len(pts)):
        if distance[i] < next_mark:
            continue
        next_mark += every
        p, q = pts[i - 1], pts[i]
        flat = Vector((q[0] - p[0], q[1] - p[1], 0)).normalized()
        side = Vector((-flat.y, flat.x, 0))
        for sign in (-1, 1):
            base = Vector(q) + side * sign * (wl.ROAD_WIDTH / 2 + 1.1)
            ground = wl.ground(base.x, base.y)
            builder.box((base.x, base.y, ground + 0.75), (0.14, 0.14, 1.6), "mat.env.grayharbor.post-wood")
            builder.box((base.x, base.y, ground + 1.35), (0.16, 0.16, 0.18), "mat.env.grayharbor.post-reflector")
    obj = builder.build()
    wp.box_uv(obj, 1.0)
    return obj


def main() -> None:
    wp.reset_scene()
    terrain_fn = lambda px, py: wl.site_blend(px, py, wl.base_height(px, py))  # noqa: E731；局部参数化采样，不引入全局状态
    profiles = wl.road_profiles(terrain_fn)
    objects = []
    paths = {}
    for trail_id, profile in wl.trail_profiles(terrain_fn).items():
        objects.append(road_ribbon(trail_id, profile, wl.TRAIL_WIDTH, "trail", 1.2))
    for street_id, (line, width) in wc.street_lines().items():
        objects.append(road_ribbon(street_id, [(x, y, wl.ground(x, y) + 0.02) for x, y in line], width, "street", 1.0))
    for road_id, profile in profiles.items():
        objects.append(road_ribbon(road_id, profile))
        objects.append(road_posts(road_id, profile))
        for index, span in enumerate(bridge_spans(profile)):
            objects.append(bridge_mesh(road_id, index, profile, span))
        road = wl.ROADS[road_id]
        sampled = profile[::2] + ([profile[-1]] if len(profile) % 2 == 0 else [])
        paths[road_id] = {
            "fromNodeId": road["a"],
            "toNodeId": road["b"],
            "points": [wl.to_godot(x, y, z + 0.3) for x, y, z in sampled],
        }
    output = OUTPUT_DIR / "env.grayharbor.roads.glb"
    wp.export_glb(objects, output)
    (OUTPUT_DIR / "road-paths.json").write_text(json.dumps({"schemaVersion": 1, "coordinateSystem": "godot", "roads": paths}, indent=1) + "\n", encoding="utf-8")
    wp.write_model_json(OUTPUT_DIR / "roads.model.json", {
        "assetId": "env.grayharbor.roads",
        "kind": "environment",
        "objects": {o.name: wp.triangle_count(o) for o in objects},
        "materials": sorted({m.name for o in objects for m in o.data.materials}),
        "uv": "road: u across width (0..1 on pavement, shoulders beyond), v = meters / 8 along the road",
        "vertexColor": "road alpha in A (shoulders fade into terrain); bridges use cause masks",
        "license": "original work generated by ArtSource/blender/build_roads.py",
        "source": "ArtSource/blender/build_roads.py",
    })
    print("roads exported", len(objects))


if __name__ == "__main__":
    main()
