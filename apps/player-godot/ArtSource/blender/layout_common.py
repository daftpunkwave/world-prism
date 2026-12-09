"""舞台布局的公共工具：摆放记录器、避让栅格、地面查询、朝向与站位构造。

核心职责：Stage 记录实例、散布、灯光、特效、旗帜与步行区；用一次性栅格化的“到道路/街道/河流最近距离”图把
          逐点避让查询降到 O(1)，使数平方公里的散布与摆放可以在一分钟内完成。
交互契约：坐标为 Blender 世界坐标（米），写出时经 world_layout.to_godot 转为 Godot 坐标；资产路径相对 res://Assets/。
约束与禁忌：随机数使用固定种子保证可复现；站位与锚点只决定“画在哪里”，人物实际所在节点只来自授权投影。
"""

from __future__ import annotations

import math
import random

import numpy as np

import world_city as wc
import world_layout as wl

RNG = random.Random(2964)
ROUTE_STEP = 5.0


def ground(x: float, y: float) -> float:
    return wl.ground(x, y)


def yaw_facing(x: float, y: float, tx: float, ty: float) -> float:
    """返回 Godot 绕 Y 轴的偏航角（度），使模型正面（glTF +Z，即 Blender -Y）朝向目标点。"""
    return math.degrees(math.atan2(tx - x, -(ty - y)))


class Stage:
    def __init__(self):
        self.instances: list[dict] = []
        self.multimesh: dict[str, list] = {}
        self.lights: list[dict] = []
        self.vfx: list[dict] = []
        self.flags: list[dict] = []
        self.walk_zones: list[dict] = []
        self.landmarks: list[dict] = []
        self.cables: list[dict] = []
        # 城区建筑占地（有向矩形，Godot 坐标）：规划校验用来判断新建筑与现有建筑是否重叠。
        self.footprints: list[dict] = []
        self.occupied: list[tuple[float, float, float]] = []
        self.road_lines = {rid: wl.road_polyline(rid, 6.0) for rid in wl.ROADS}
        self._route_distance = self._rasterize_routes()

    @staticmethod
    def _rasterize_routes() -> np.ndarray:
        """主图 5 米栅格：每格到最近道路、小径、街道、河流、冰河、水渠中心线的距离（米，已减去半宽）。"""
        xs = np.arange(wl.TERRAIN_MIN_X, wl.TERRAIN_MAX_X + 0.01, ROUTE_STEP)
        ys = np.arange(wl.TERRAIN_MIN_Y, wl.TERRAIN_MAX_Y + 0.01, ROUTE_STEP)
        gx, gy = np.meshgrid(xs, ys)
        best = np.full(gx.shape, 1e9)
        lines = [(wl.road_polyline(r, 8.0), wl.ROAD_WIDTH / 2) for r in wl.ROADS]
        lines += [(wl.trail_polyline(t, 8.0), wl.TRAIL_WIDTH / 2) for t in wl.TRAILS]
        lines += [(line, width / 2) for line, width in wc.street_lines().values()]
        lines += [(wl.river_polyline(8.0), wl.RIVER_WIDTH / 2), (wl.ice_river_polyline(10.0), wl.ICE_RIVER_WIDTH / 2),
                  (wl.canal_polyline(6.0), wl.CANAL_WIDTH / 2)]
        for line, half in lines:
            box = wl.near_polyline(gx, gy, line, 40.0)
            if np.any(box):
                best[box] = np.minimum(best[box], wl.distance_to_polyline(gx[box], gy[box], line) - half)
        return best

    def route_distance(self, x: float, y: float) -> float:
        ix = int(round((x - wl.TERRAIN_MIN_X) / ROUTE_STEP))
        iy = int(round((y - wl.TERRAIN_MIN_Y) / ROUTE_STEP))
        if not (0 <= iy < self._route_distance.shape[0] and 0 <= ix < self._route_distance.shape[1]):
            return 1e9
        return float(self._route_distance[iy, ix])

    def blocked(self, x: float, y: float, radius: float, road_clearance: float = 7.0) -> bool:
        for ox, oy, r in self.occupied:
            if abs(x - ox) < r + radius and abs(y - oy) < r + radius and math.hypot(x - ox, y - oy) < r + radius:
                return True
        return self.route_distance(x, y) < radius + road_clearance

    def place(self, asset: str, x: float, y: float, yaw: float, site: str | None, radius: float, collision: str = "box",
              z_offset: float = 0.0, reserve: bool = True, kind: str = "building") -> dict:
        z = ground(x, y) + z_offset
        record = {"asset": asset, "position": wl.to_godot(x, y, z), "yawDeg": round(yaw, 2), "site": site,
                  "collision": collision, "kind": kind}
        self.instances.append(record)
        if reserve:
            self.occupied.append((x, y, radius))
        return record

    def prop(self, asset: str, x: float, y: float, yaw: float, site: str | None, radius: float = 0.8, reserve: bool = False) -> dict:
        return self.place(asset, x, y, yaw, site, radius, "none", 0.0, reserve, "prop")

    def scatter(self, asset: str, x: float, y: float, yaw: float, scale: float, sink: float = 0.0):
        z = ground(x, y) - sink
        self.multimesh.setdefault(asset, []).append([*wl.to_godot(x, y, z), round(math.radians(yaw), 3), round(scale, 3)])

    def light(self, kind: str, x: float, y: float, height: float, site: str | None):
        self.lights.append({"kind": kind, "position": wl.to_godot(x, y, ground(x, y) + height), "site": site})

    def effect(self, kind: str, x: float, y: float, height: float, site: str | None, absolute: bool = False):
        z = height if absolute else ground(x, y) + height
        self.vfx.append({"kind": kind, "position": wl.to_godot(x, y, z), "site": site})

    def flag(self, kind: str, faction: str, x: float, y: float, height: float):
        self.flags.append({"kind": kind, "factionId": faction, "position": wl.to_godot(x, y, ground(x, y) + height)})

    def walk_zone(self, zone_id: str, archetypes: list[str], count: int, nodes, edges, lane: float,
                  spots: list[dict] | None = None, groups: list[dict] | None = None, faction: str = ""):
        """步行区：节点与边（含折线点）都写成 Godot 坐标；点为 (x, y) 时贴地，为 (x, y, z) 时用给定的绝对高度（桥面、台地）。
        lane 为行人相对中心线的最大侧移（米）；spots 为活动点 {node, kind, yawDeg}（Godot 偏航）；groups 为队列 {members, count, spacing}。"""
        def p(point):
            if len(point) == 3:
                return wl.to_godot(point[0], point[1], point[2] + 0.02)
            return wl.to_godot(point[0], point[1], ground(point[0], point[1]) + 0.02)
        record = {
            "id": zone_id, "archetypes": archetypes, "count": count, "lane": lane,
            "nodes": [p(q) for q in nodes],
            "edges": [{"a": a, "b": b, "points": [p(q) for q in points]} for a, b, points in edges],
        }
        if spots:
            record["spots"] = [{"node": s["node"], "kind": s["kind"], "yawDeg": round(s.get("yawDeg", 0.0), 1)} for s in spots]
        if groups:
            record["groups"] = groups
        if faction:
            record["faction"] = faction
        self.walk_zones.append(record)


_ASSET_ROOT = __import__("pathlib").Path(__file__).resolve().parents[2] / "Player.Godot" / "Assets"
_FOOTPRINTS: dict[str, tuple[float, float]] = {}


def model_footprint(asset: str) -> tuple[float, float]:
    """读取 GLB 的场景包围盒，返回模型本地 X（宽）与 Z（深）方向的尺寸（米）；读不到时返回 (8, 8)。"""
    if asset in _FOOTPRINTS:
        return _FOOTPRINTS[asset]
    import json
    import struct
    size = (8.0, 8.0)
    path = _ASSET_ROOT / asset
    if path.exists():
        data = path.read_bytes()
        length = struct.unpack("<I", data[12:16])[0]
        gltf = json.loads(data[20:20 + length])
        lo = np.full(3, 1e9)
        hi = np.full(3, -1e9)

        def matrix(node):
            if "matrix" in node:
                return np.array(node["matrix"]).reshape(4, 4).T
            x, y, z, w = node.get("rotation", [0, 0, 0, 1])
            rot = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            m = np.eye(4)
            m[:3, :3] = rot @ np.diag(node.get("scale", [1, 1, 1]))
            m[:3, 3] = node.get("translation", [0, 0, 0])
            return m

        def walk(index, parent):
            nonlocal lo, hi
            node = gltf["nodes"][index]
            m = parent @ matrix(node)
            # 碰撞代理（UCX_）不计入外形。
            if "mesh" in node and not node.get("name", "").startswith("UCX_"):
                for primitive in gltf["meshes"][node["mesh"]]["primitives"]:
                    accessor = gltf["accessors"][primitive["attributes"]["POSITION"]]
                    mn, mx = accessor["min"], accessor["max"]
                    for cx in (mn[0], mx[0]):
                        for cz in (mn[2], mx[2]):
                            for cy in (mn[1], mx[1]):
                                v = m @ np.array([cx, cy, cz, 1.0])
                                lo = np.minimum(lo, v[:3])
                                hi = np.maximum(hi, v[:3])
            for child in node.get("children", []):
                walk(child, m)

        for root in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
            walk(root, np.eye(4))
        if hi[0] > lo[0]:
            size = (round(float(hi[0] - lo[0]), 2), round(float(hi[2] - lo[2]), 2))
    _FOOTPRINTS[asset] = size
    return size


_SOCKETS: dict[str, dict[str, tuple[float, float, float]]] = {}


def model_sockets(asset: str) -> dict[str, tuple[float, float, float]]:
    """读取 GLB 中 socket.* 挂点空物体的模型本地坐标（glTF：X 右、Y 上、+Z 正面）；没有挂点时返回空表。"""
    if asset in _SOCKETS:
        return _SOCKETS[asset]
    import json
    import struct
    found: dict[str, tuple[float, float, float]] = {}
    path = _ASSET_ROOT / asset
    if path.exists():
        data = path.read_bytes()
        length = struct.unpack("<I", data[12:16])[0]
        gltf = json.loads(data[20:20 + length])

        def walk(index, offset):
            node = gltf["nodes"][index]
            t = np.array(node.get("translation", [0.0, 0.0, 0.0])) + offset
            if node.get("name", "").startswith("socket.") and "mesh" not in node:
                found[node["name"]] = (float(t[0]), float(t[1]), float(t[2]))
            for child in node.get("children", []):
                walk(child, t)

        # 建筑导出时根节点只有平移（规格：不旋转、不缩放），挂点为根的子节点。
        for root in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
            walk(root, np.zeros(3))
    _SOCKETS[asset] = found
    return found


def socket_world(asset: str, name: str, x: float, y: float, yaw: float) -> tuple[float, float, float] | None:
    """挂点 → 布局坐标 (x, y, 相对地面高度)：按 Godot 偏航 yaw（度）绕竖轴旋转模型本地坐标。"""
    local = model_sockets(asset).get(name)
    if local is None:
        return None
    lx, ly, lz = local
    a = math.radians(yaw)
    # Godot 绕 +Y 旋转 a：x' = x cos a + z sin a，z' = -x sin a + z cos a；布局 y = -Godot z。
    gx = lx * math.cos(a) + lz * math.sin(a)
    gz = -lx * math.sin(a) + lz * math.cos(a)
    return x + gx, y - gz, ly


def smoke_at(stage: "Stage", kind: str, asset: str, x: float, y: float, yaw: float, fallback_height: float, site: str | None,
             socket: str = "socket.smoke.0") -> None:
    """在模型的烟囱挂点放烟（随朝向旋转）；模型没有该挂点时退回建筑中心 + fallback_height。"""
    point = socket_world(asset, socket, x, y, yaw)
    if point is None:
        stage.effect(kind, x, y, fallback_height, site)
    else:
        stage.effect(kind, point[0], point[1], point[2] + 0.3, site)


def footprint_record(asset: str, x: float, y: float, yaw: float, size: tuple[float, float] | None = None) -> dict:
    """占地记录（Godot 坐标）：中心 XZ、偏航（度）与模型本地宽深；规划校验用它做有向矩形碰撞。"""
    w, d = size or model_footprint(asset)
    gx, _, gz = wl.to_godot(x, y, 0.0)
    return {"center": [gx, gz], "yawDeg": round(yaw, 2), "size": [w, d], "asset": asset.split("/")[-1]}


def spot(spot_id: str, x: float, y: float, tx: float, ty: float, agents: list[str]) -> dict:
    return {"id": spot_id, "position": wl.to_godot(x, y, ground(x, y)), "yawDeg": round(yaw_facing(x, y, tx, ty), 2), "preferredAgents": agents}


def generic_spots(cx: float, cy: float, radius: float, count: int, start: float = 0.3, prefix: str = "spot.generic") -> list[dict]:
    spots = []
    for k in range(count):
        a = start + 2 * math.pi * k / count
        x, y = cx + math.cos(a) * radius, cy + math.sin(a) * radius
        spots.append({"id": f"{prefix}.{k}", "position": wl.to_godot(x, y, ground(x, y)), "yawDeg": round(yaw_facing(x, y, cx, cy), 2),
                      "preferredAgents": []})
    return spots


def team_spot(x: float, y: float, yaw: float) -> dict:
    return {"position": wl.to_godot(x, y, ground(x, y)), "yawDeg": yaw}


def site_record(name: str, focus_height: float, label_height: float, hit_radius: float, spots: list[dict], teams: list[dict],
                label_at: tuple[float, float] | None = None) -> dict:
    cx, cy = wl.SITES[name]["center"]
    lx, ly = label_at or (cx, cy)
    return {"focus": wl.to_godot(cx, cy, ground(cx, cy) + focus_height), "label": wl.to_godot(lx, ly, ground(lx, ly) + label_height),
            "hitRadius": hit_radius, "characterSpots": spots, "teamSpots": teams}
