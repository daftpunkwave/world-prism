"""生成灰港主图与远景地形、碰撞代理与水体（主河、水渠、水库、冰河、外海），导出为 GLB。

核心职责：按 world_layout 的确定性高度场分块构建地形——灰港城区 2.5 米、主图其余 5 米、远景 25 米；
          每块带下垂裙边遮住分辨率交界的细缝，法线取自全局高度场梯度保证块间光照连续；写入地表成因顶点色。
交互契约：输出 Player.Godot/Assets/environments/grayharbor/env.grayharbor.terrain.glb 与同目录 model.json；
          顶点色 RGBA = 岩石倾向 / 湿泥 / 苔与植被 / 暖区（炉热与地热融雪），由引擎地形着色器解释；
          水体对象名含 water-river / water-canal / water-reservoir / water-sea / water-ice / water-warm（根庭暖水），引擎按名选择水面参数；
          外域三族营地周围（苔庭、深根井、风隙营地、长尾洼地）同城区一样用 2.5 米网格，岩壁与水岸不至于糊成一片。
约束与禁忌：碰撞网格命名为 UCX_<资产名>，由引擎侧转换为静态碰撞；禁止在网格中烘死积雪，积雪由着色器参数控制。
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world_biomes as wb  # noqa: E402；脚本先设置导入目录，再加载构建模块
import world_layout as wl  # noqa: E402；脚本先设置导入目录，再加载构建模块
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块

import bpy  # noqa: E402；脚本先设置导入目录，再加载构建模块

OUTPUT = wp.GODOT_ASSETS_DIR / "environments" / "grayharbor" / "env.grayharbor.terrain.glb"
CHUNK = 250.0
FINE_RADIUS = 330.0
FAR_STEP = 25.0
FAR_TILE = 1500.0
# 外域细网格区：(地点, 半径米)。
FINE_SITES = (("moss-court", 150.0), ("deeproot-well", 95.0), ("fengxi-camp", 135.0), ("longtail-hollow", 115.0))


def build_mesh(name: str, gx, gy, gz, normals, colors, material_name: str, skirt: float):
    """规则网格 + 四周裙边；法线逐顶点指定（自定义分裂法线），顶点色写入 Mask 属性。"""
    rows, cols = gx.shape
    verts = np.stack([gx.ravel(), gy.ravel(), gz.ravel()], axis=1)
    nrm = normals.reshape(-1, 3)
    col = None if colors is None else colors.reshape(-1, 4)
    r, c = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
    i0 = (r * cols + c).ravel()
    quads = [np.stack([i0, i0 + 1, i0 + cols + 1, i0 + cols], axis=1)]
    if skirt > 0:
        ring = ([(0, j) for j in range(cols)] + [(i, cols - 1) for i in range(1, rows)]
                + [(rows - 1, j) for j in range(cols - 2, -1, -1)] + [(i, 0) for i in range(rows - 2, 0, -1)])
        top = np.array([i * cols + j for i, j in ring])
        base = len(verts)
        skirt_top = verts[top]
        skirt_bottom = skirt_top - np.array([0.0, 0.0, skirt])
        verts = np.concatenate([verts, skirt_top, skirt_bottom])
        nrm = np.concatenate([nrm, nrm[top], nrm[top]])
        if col is not None:
            col = np.concatenate([col, col[top], col[top]])
        n = len(top)
        k = np.arange(n)
        a, b = base + k, base + (k + 1) % n
        quads.append(np.stack([a, b, b + n, a + n], axis=1))
    quads = np.concatenate(quads)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set("loop_start", (np.arange(len(quads)) * 4).astype(np.int32))
    mesh.polygons.foreach_set("loop_total", np.full(len(quads), 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.validate()
    mesh.polygons.foreach_set("use_smooth", np.ones(len(quads), dtype=bool))
    mesh.normals_split_custom_set_from_vertices([tuple(v) for v in nrm.astype(np.float32)])
    if col is not None:
        attribute = mesh.color_attributes.new(wp.MASK_ATTRIBUTE, "BYTE_COLOR", "POINT")
        attribute.data.foreach_set("color", col.astype(np.float32).ravel())
        mesh.color_attributes.active_color = attribute
    obj = bpy.data.objects.new(name, mesh)
    wp.link(obj)
    obj.data.materials.append(wp.material(material_name))
    return obj


def grid_normals(z: np.ndarray, step: float) -> np.ndarray:
    dzdy, dzdx = np.gradient(z, step)
    n = np.stack([-dzdx, -dzdy, np.ones_like(z)], axis=-1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def surface_weights(gx, gy, gz, normals):
    slope = np.sqrt(np.maximum(0.0, 1.0 / np.clip(normals[..., 2], 0.05, 1.0) ** 2 - 1.0))
    rock = wl.smoothstep(0.45, 0.95, slope) + 0.35 * wl.smoothstep(55.0, 110.0, gz)
    rock = np.clip(rock + 0.25 * wl.fbm(gx, gy, 3, scale=1 / 25.0), 0, 1)
    # 巡裔岩壁：崖面与崖肩是裸岩（岩洞居所背靠的就是它）。
    rock = np.maximum(rock, wb.cliff_mask(gx, gy) * 0.95)
    mud = np.zeros_like(gz)
    routes = [(wl.road_polyline(rid, 8.0), wl.ROAD_WIDTH) for rid in wl.ROADS]
    routes += [(wl.trail_polyline(tid, 8.0), wl.TRAIL_WIDTH) for tid in wl.TRAILS]
    routes += [(wl.river_polyline(8.0), wl.RIVER_WIDTH * 0.9)]
    for line, width in routes:
        box = wl.near_polyline(gx, gy, line, width * 3.0)
        if np.any(box):
            d = wl.distance_to_polyline(gx[box], gy[box], line)
            mud[box] = np.maximum(mud[box], 1.0 - wl.smoothstep(width * 0.5, width * 2.2, d))
    for site in wl.ALL_SITES.values():
        cx, cy = site["center"]
        d = np.hypot(gx - cx, gy - cy)
        mud = np.maximum(mud, 0.5 * (1.0 - wl.smoothstep(site["radius"] * 0.45, site["radius"] * 1.05, d)))
    # 巡裔营地：人与驮兽踩出的泥地，斑块状（不是满铺）。
    trampled = wb.fields(gx, gy)["trampled"]
    mud = np.maximum(mud, trampled * wl.smoothstep(-0.25, 0.35, wl.fbm(gx - 130, gy + 60, 3, scale=1 / 16.0)) * 0.85)
    mud = np.clip(mud * (0.75 + 0.25 * wl.fbm(gx + 50, gy, 3, scale=1 / 12.0)), 0, 1)
    moss = np.zeros_like(gz)
    for key, reach in (("orchard", 160.0), ("moss-court", 260.0), ("deeproot-well", 170.0)):
        cx, cy = wl.ALL_SITES[key]["center"]
        moss = np.maximum(moss, 1.0 - wl.smoothstep(reach * 0.35, reach, np.hypot(gx - cx, gy - cy)))
    moss = np.clip(moss * (0.6 + 0.6 * wl.fbm(gx - 70, gy + 20, 4, scale=1 / 18.0)), 0, 1) * (1 - rock)
    warm = 1.0 - wl.smoothstep(18.0, 78.0, np.hypot(gx, gy))
    for key, reach in (("deeproot-well", 120.0), ("moss-court", 150.0)):
        cx, cy = wl.ALL_SITES[key]["center"]
        warm = np.maximum(warm, 0.8 * (1.0 - wl.smoothstep(reach * 0.3, reach, np.hypot(gx - cx, gy - cy))))
    warm = np.clip(warm * (0.85 + 0.3 * wl.fbm(gx, gy - 40, 3, scale=1 / 14.0)), 0, 1)
    return np.stack([rock, mud, moss, warm], axis=-1)


def main_chunks() -> list:
    xs, ys, z = wl.height_grid()
    normals = grid_normals(z, wl.TERRAIN_STEP)
    per = int(CHUNK / wl.TERRAIN_STEP)
    chunks = []
    for r0 in range(0, len(ys) - 1, per):
        for c0 in range(0, len(xs) - 1, per):
            r1, c1 = min(r0 + per, len(ys) - 1), min(c0 + per, len(xs) - 1)
            cx = 0.5 * (xs[c0] + xs[c1])
            cy = 0.5 * (ys[r0] + ys[r1])
            # 灰港城区用 2.5 米；其余 5 米（平台本身平整，近景只在城区需要细节）。
            dx = max(abs(cx) - CHUNK / 2, 0.0)
            dy = max(abs(cy) - CHUNK / 2, 0.0)
            stride = 1 if math.hypot(dx, dy) < FINE_RADIUS or _near_fine_site(cx, cy) else 2
            rr = np.arange(r0, r1 + 1, stride)
            cc = np.arange(c0, c1 + 1, stride)
            if rr[-1] != r1:
                rr = np.append(rr, r1)
            if cc[-1] != c1:
                cc = np.append(cc, c1)
            gx, gy = np.meshgrid(xs[cc], ys[rr])
            gz = z[np.ix_(rr, cc)].astype(np.float64)
            nr = normals[np.ix_(rr, cc)]
            colors = surface_weights(gx, gy, gz, nr)
            name = f"env.grayharbor.terrain.{r0 // per:02d}-{c0 // per:02d}"
            chunks.append(build_mesh(name, gx, gy, gz, nr, colors, "mat.env.grayharbor.terrain", 4.0 if stride == 1 else 6.0))
    return chunks


def _near_fine_site(cx: float, cy: float) -> bool:
    for key, radius in FINE_SITES:
        sx, sy = wl.ALL_SITES[key]["center"]
        dx = max(abs(sx - cx) - CHUNK / 2, 0.0)
        dy = max(abs(sy - cy) - CHUNK / 2, 0.0)
        if math.hypot(dx, dy) < radius:
            return True
    return False


def warm_water(body: dict):
    """暖水水面：在烘焙高度场上取掩码内、地面低于水位的格子（含与岸相交的一圈），铺成水位高度的平面网格。"""
    xs, ys, z = wl.height_grid()
    x0, y0, x1, y1 = body["bounds"]
    c0 = max(0, int((x0 - wl.TERRAIN_MIN_X) / wl.TERRAIN_STEP))
    c1 = min(len(xs) - 1, int((x1 - wl.TERRAIN_MIN_X) / wl.TERRAIN_STEP) + 1)
    r0 = max(0, int((y0 - wl.TERRAIN_MIN_Y) / wl.TERRAIN_STEP))
    r1 = min(len(ys) - 1, int((y1 - wl.TERRAIN_MIN_Y) / wl.TERRAIN_STEP) + 1)
    gx, gy = np.meshgrid(xs[c0:c1 + 1], ys[r0:r1 + 1])
    wet = (z[r0:r1 + 1, c0:c1 + 1] < body["level"]) & body["mask"](gx, gy)
    cells = wet[:-1, :-1] | wet[1:, :-1] | wet[:-1, 1:] | wet[1:, 1:]
    builder = wp.MeshBuilder(body["name"], ["mat.env.grayharbor.water"])
    bm = builder.bm
    verts: dict[tuple[int, int], object] = {}

    def vert(i: int, j: int):
        key = (i, j)
        if key not in verts:
            verts[key] = bm.verts.new((float(gx[i, j]), float(gy[i, j]), body["level"]))
        return verts[key]

    for i, j in zip(*np.nonzero(cells)):
        bm.faces.new((vert(i, j), vert(i, j + 1), vert(i + 1, j + 1), vert(i + 1, j)))
    return builder.build(smooth_angle_deg=80.0) if cells.any() else None


def far_tiles() -> list:
    """远景：主图之外的山环与海底，25 米网格，只为地平线剪影与雾中层次服务。"""
    xs = np.arange(wl.FAR_MIN_X, wl.FAR_MAX_X + 0.01, FAR_STEP)
    ys = np.arange(wl.FAR_MIN_Y, wl.FAR_MAX_Y + 0.01, FAR_STEP)
    gx, gy = np.meshgrid(xs, ys)
    gz = wl.terrain_height(gx, gy, with_roads=False)
    normals = grid_normals(gz, FAR_STEP)
    x_edges = [wl.FAR_MIN_X, -3000.0, wl.TERRAIN_MIN_X, 0.0, wl.TERRAIN_MAX_X, 3000.0, wl.FAR_MAX_X]
    y_edges = [wl.FAR_MIN_Y, -2650.0, wl.TERRAIN_MIN_Y, 0.0, wl.TERRAIN_MAX_Y, 2650.0, wl.FAR_MAX_Y]
    tiles = []
    for yi in range(len(y_edges) - 1):
        for xi in range(len(x_edges) - 1):
            x0, x1, y0, y1 = x_edges[xi], x_edges[xi + 1], y_edges[yi], y_edges[yi + 1]
            if x0 >= wl.TERRAIN_MIN_X and x1 <= wl.TERRAIN_MAX_X and y0 >= wl.TERRAIN_MIN_Y and y1 <= wl.TERRAIN_MAX_Y:
                continue
            cc = np.nonzero((xs >= x0 - 0.01) & (xs <= x1 + 0.01))[0]
            rr = np.nonzero((ys >= y0 - 0.01) & (ys <= y1 + 0.01))[0]
            sub = (np.ix_(rr, cc))
            tx, ty, tz = gx[sub], gy[sub], gz[sub]
            colors = surface_weights(tx, ty, tz, normals[sub])
            tiles.append(build_mesh(f"env.grayharbor.terrain-far.{yi}-{xi}", tx, ty, tz, normals[sub], colors,
                                    "mat.env.grayharbor.terrain", 12.0))
    return tiles


def ribbon(name: str, polyline, width: float, heights, material_name: str, uv_scale: float = 6.0):
    pts = np.array(polyline)
    tangents = np.gradient(pts, axis=0)
    tangents /= np.linalg.norm(tangents, axis=1)[:, None] + 1e-9
    normals = np.stack([-tangents[:, 1], tangents[:, 0]], axis=1)
    left = pts + normals * width / 2
    right = pts - normals * width / 2
    builder = wp.MeshBuilder(name, [material_name])
    bm = builder.bm
    uv = bm.loops.layers.uv.new("UVMap")
    distance = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    lv = [bm.verts.new((float(left_point[0]), float(left_point[1]), float(h)))
          for left_point, h in zip(left, heights)]
    rv = [bm.verts.new((float(r[0]), float(r[1]), float(h))) for r, h in zip(right, heights)]
    for i in range(len(pts) - 1):
        face = bm.faces.new((lv[i], rv[i], rv[i + 1], lv[i + 1]))
        for loop, (u, d) in zip(face.loops, ((0.0, distance[i]), (1.0, distance[i]), (1.0, distance[i + 1]), (0.0, distance[i + 1]))):
            loop[uv].uv = (u, d / uv_scale)
    return builder.build(smooth_angle_deg=80.0)


def ellipse_water(name: str, basin: dict, material_name: str, clip_min_y: float | None = None, rings: int = 10, segments: int = 72):
    import bmesh
    cx, cy = basin["center"]
    builder = wp.MeshBuilder(name, [material_name])
    bm = builder.bm
    center = bm.verts.new((cx, cy, basin["level"]))
    ring_verts = []
    for r in range(1, rings + 1):
        t = r / rings
        ring = []
        for s in range(segments):
            a = 2 * math.pi * s / segments
            x = cx + math.cos(a) * basin["radius_x"] * 1.25 * t
            y = cy + math.sin(a) * basin["radius_y"] * 1.25 * t
            if clip_min_y is not None:
                y = max(y, clip_min_y)
            ring.append(bm.verts.new((x, y, basin["level"])))
        ring_verts.append(ring)
    for s in range(segments):
        bm.faces.new((center, ring_verts[0][s], ring_verts[0][(s + 1) % segments]))
    for r in range(rings - 1):
        for s in range(segments):
            n = (s + 1) % segments
            bm.faces.new((ring_verts[r][s], ring_verts[r + 1][s], ring_verts[r + 1][n], ring_verts[r][n]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.05)
    return builder.build(smooth_angle_deg=80.0)


def sea_plane(name: str, material_name: str):
    """外海：从海岸以北 250 米一直铺到远景南缘的海面（陆地处被地形遮住）。"""
    builder = wp.MeshBuilder(name, [material_name])
    bm = builder.bm
    xs = np.linspace(wl.FAR_MIN_X, wl.FAR_MAX_X, 37)
    ys = np.linspace(wl.FAR_MIN_Y, -560.0, 25)
    grid = [[bm.verts.new((float(x), float(y), wl.SEA_LEVEL)) for x in xs] for y in ys]
    for i in range(len(ys) - 1):
        for j in range(len(xs) - 1):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    return builder.build(smooth_angle_deg=80.0)


def main() -> None:
    wp.reset_scene()
    chunks = main_chunks()
    far = far_tiles()
    xs, ys, z = wl.height_grid()
    collision = build_mesh("UCX_env.grayharbor.terrain", *np.meshgrid(xs[::4], ys[::4]), z[::4, ::4] - 0.15,
                           grid_normals(z[::4, ::4], wl.TERRAIN_STEP * 4), None, "mat.env.grayharbor.collision", 0.0)

    river = [p for p in wl.river_polyline(4.0) if p[1] < wl.DAM_Y - 30.0]
    river_obj = ribbon("env.grayharbor.water-river", river, wl.RIVER_WIDTH + 10.0, [wl.WATER_LEVEL] * len(river),
                       "mat.env.grayharbor.water", 24.0)
    canal = wl.canal_polyline(3.0)
    canal_bed = [wl.ground(x, y) for x, y in canal]
    canal_obj = ribbon("env.grayharbor.water-canal", canal, wl.CANAL_WIDTH + 2.0, [h + 1.0 for h in canal_bed],
                       "mat.env.grayharbor.water-canal", 12.0)
    ice = wl.ice_river_polyline(6.0)
    ice_bed = np.array([wl.ground(x, y) for x, y in ice])
    ice_surface = np.convolve(np.pad(ice_bed, 6, mode="edge"), np.ones(13) / 13.0, mode="valid") + 1.6
    ice_obj = ribbon("env.grayharbor.water-ice", ice, wl.ICE_RIVER_WIDTH + 6.0, ice_surface.tolist(), "mat.env.grayharbor.water-ice", 30.0)
    reservoir = ellipse_water("env.grayharbor.water-reservoir", wl.RESERVOIR, "mat.env.grayharbor.water", clip_min_y=wl.DAM_Y + 1.5)
    sea = sea_plane("env.grayharbor.water-sea", "mat.env.grayharbor.water")
    warm = [obj for obj in (warm_water(body) for body in wb.water_bodies()) if obj is not None]

    objects = [*chunks, *far, collision, river_obj, canal_obj, ice_obj, reservoir, sea, *warm]
    wp.export_glb(objects, OUTPUT)
    wp.write_model_json(OUTPUT.with_name("model.json"), {
        "assetId": "env.grayharbor.terrain",
        "kind": "environment",
        "triangleTotal": int(sum(wp.triangle_count(o) for o in objects)),
        "materials": sorted({m.name for o in objects for m in o.data.materials}),
        "extentMeters": {"minX": wl.TERRAIN_MIN_X, "maxX": wl.TERRAIN_MAX_X, "minY": wl.TERRAIN_MIN_Y, "maxY": wl.TERRAIN_MAX_Y},
        "farExtentMeters": {"minX": wl.FAR_MIN_X, "maxX": wl.FAR_MAX_X, "minY": wl.FAR_MIN_Y, "maxY": wl.FAR_MAX_Y},
        "gridStepMeters": {"city": wl.TERRAIN_STEP, "main": wl.TERRAIN_STEP * 2, "far": FAR_STEP},
        "chunks": f"{len(chunks)} main chunks of {CHUNK:.0f} m (env.grayharbor.terrain.<row>-<col>) + {len(far)} far tiles, all skirted",
        "vertexColor": "RGBA = rock bias, wet mud, moss/vegetation, warm zone (relay furnace and geothermal snow melt)",
        "collision": "UCX_env.grayharbor.terrain (10 m grid over the main map, engine converts to static trimesh)",
        "lod": "lod0 only; engine auto-LOD on import",
        "pivot": "world origin = Grayharbor relay furnace",
        "forward": "+Z in glTF",
        "license": "original work generated by ArtSource/blender/build_terrain.py",
        "source": "ArtSource/blender/build_terrain.py",
    })
    print("terrain exported", OUTPUT, "objects", len(objects))


if __name__ == "__main__":
    main()
