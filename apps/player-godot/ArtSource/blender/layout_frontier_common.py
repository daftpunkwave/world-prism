"""外域三族领地布局的共用工具：营地步行网构建（环路、辐条、活动点叶节点、桥面高度点）与按模型挂点生成活动点、火光与烟汽。

核心职责：CampGraph 累积节点与带折线的边，提供环路、辐条、连线与“挂叶子”（活动点）操作，最后写成舞台步行区；
          place_asset() 摆放一件外域资产并按其 GLB 挂点登记活动点（坐、劳作、进门、驮兽、幼体）、火光、烟汽、孢子与发光点；
          asset_path() 统一外域资产路径。
交互契约：坐标为 Blender 平面坐标（米）；活动点偏航为 Godot 偏航（度），由挂点相对模型中心的方位或指定朝向算出；
          挂点约定见 build_frontier_hd.py：socket.door[.n] / seat.n / work.n / fire.n / smoke.n / steam.n / glow.n / spore.n / beast.n / grub.n。
约束与禁忌：只是表现层布局，不推导关系、通行或贸易结果；步行网只连到营地内部，叶节点（活动点）只由一条短边接入。
"""

from __future__ import annotations

import math

import world_layout as wl
from layout_common import RNG, Stage, ground, model_sockets, socket_world, yaw_facing


def asset_path(key: str) -> str:
    return f"buildings/{key}/{key}.glb"


class CampGraph:
    """营地步行网：节点 (x, y[, z])、边 (a, b, 折线点)、活动点 {node, kind, yawDeg}。"""

    def __init__(self):
        self.nodes: list[tuple] = []
        self.edges: list[tuple[int, int, list[tuple]]] = []
        self.spots: list[dict] = []

    def node(self, point) -> int:
        self.nodes.append(tuple(point))
        return len(self.nodes) - 1

    def link(self, a: int, b: int, via: list | None = None, step: float = 4.0):
        """连两节点；via 为中间点（可带 z）；无 via 时按 step 米细分直线：两端都有绝对高度（栈台、桥面）时按高度线性插值，
        否则贴地。自环直接忽略。"""
        if a == b:
            return
        pa, pb = self.nodes[a], self.nodes[b]
        if via is None:
            length = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
            count = max(1, int(length / step))
            raised = len(pa) == 3 and len(pb) == 3
            via = [tuple(pa[i] + (pb[i] - pa[i]) * k / count for i in range(3 if raised else 2)) for k in range(1, count)]
        self.edges.append((a, b, [pa, *via, pb]))

    def ring(self, cx: float, cy: float, radius: float, count: int, start_deg: float = 0.0, skip: set[int] | None = None) -> list[int]:
        """一圈环路：count 个节点、相邻相连（skip 中的段不连，留出缺口）。返回节点下标。"""
        ids = [self.node((cx + math.cos(math.radians(start_deg + 360.0 * k / count)) * radius,
                          cy + math.sin(math.radians(start_deg + 360.0 * k / count)) * radius)) for k in range(count)]
        for k in range(count):
            if skip and k in skip:
                continue
            a0 = math.radians(start_deg + 360.0 * k / count)
            a1 = math.radians(start_deg + 360.0 * (k + 1) / count)
            steps = max(2, int(radius * (a1 - a0) / 4.0))
            arc = [(cx + math.cos(a0 + (a1 - a0) * s / steps) * radius, cy + math.sin(a0 + (a1 - a0) * s / steps) * radius)
                   for s in range(1, steps)]
            self.link(ids[k], ids[(k + 1) % count], arc)
        return ids

    def branch(self, from_point, to_point) -> int:
        """从网上离 from_point 最近的步行节点伸出一条支路到新节点 to_point（先找接驳点、再建节点，不会自连）。"""
        attach = self.nearest(*from_point[:2])
        node = self.node(to_point)
        self.link(attach, node)
        return node

    def nearest(self, x: float, y: float, exclude_spots: bool = True, exclude: set[int] | None = None) -> int:
        spot_nodes = {s["node"] for s in self.spots} if exclude_spots else set()
        if exclude:
            spot_nodes |= exclude
        best, index = 1e18, 0
        for i, q in enumerate(self.nodes):
            if i in spot_nodes:
                continue
            d = (q[0] - x) ** 2 + (q[1] - y) ** 2
            if d < best:
                best, index = d, i
        return index

    def leaf(self, x: float, y: float, kind: str, yaw_deg: float, z: float | None = None, anchor: int | None = None):
        """活动点：新叶节点（可给绝对高度 z），由短边接到最近的步行节点（或指定 anchor）。"""
        attach = self.nearest(x, y) if anchor is None else anchor
        node = self.node((x, y) if z is None else (x, y, z))
        self.link(attach, node)
        self.spots.append({"node": node, "kind": kind, "yawDeg": yaw_deg})
        return node

    def check(self, zone_id: str):
        """连通性：所有非活动点节点必须连成一张网，且每个活动点都能经由非活动点节点走到（否则行人会被困住）。"""
        adjacency: dict[int, list[int]] = {i: [] for i in range(len(self.nodes))}
        for a, b, _ in self.edges:
            adjacency[a].append(b)
            adjacency[b].append(a)
        spot_nodes = {s["node"] for s in self.spots}
        walkable = [i for i in range(len(self.nodes)) if i not in spot_nodes]
        if not walkable:
            return
        seen, stack = {walkable[0]}, [walkable[0]]
        while stack:
            v = stack.pop()
            for w in adjacency[v]:
                if w not in seen:
                    seen.add(w)
                    if w not in spot_nodes:
                        stack.append(w)
        stranded = [i for i in range(len(self.nodes)) if i not in seen]
        if stranded:
            raise SystemExit(f"walk zone {zone_id}: {len(stranded)} unreachable nodes, e.g. {[self.nodes[i] for i in stranded[:3]]}")

    def emit(self, stage: Stage, zone_id: str, archetypes: list[str], count: int, lane: float, faction: str,
             groups: list[dict] | None = None):
        self.check(zone_id)
        stage.walk_zone(zone_id, archetypes, count, self.nodes, self.edges, lane, self.spots, groups, faction)


SPOT_KINDS = {"door": "door", "seat": "seat", "work": "work", "beast": "beast", "grub": "grub"}


def place_asset(stage: Stage, graph: CampGraph | None, key: str, x: float, y: float, yaw: float, radius: float,
                kind: str = "building", fire: str = "campfire", fire_light: bool = True, smoke: str = "chimney-smoke",
                glow_light: str | None = None, collision: str = "box", reserve: bool = True, spots: bool = True) -> dict:
    """摆放外域资产，并按挂点自动登记活动点、火（特效 + 光）、烟、汽、孢子与发光点光源。返回实例记录。"""
    asset = asset_path(key)
    record = stage.place(asset, x, y, yaw, None, radius, collision, 0.0, reserve, kind)
    sockets = model_sockets(asset)
    for name in sorted(sockets):
        point = socket_world(asset, name, x, y, yaw)
        if point is None:
            continue
        px, py, pz = point
        parts = name.split(".")
        role = parts[1] if len(parts) > 1 else ""
        if role == "fire":
            stage.effect(fire, px, py, pz + 0.25, None, absolute=False)
            if fire_light:
                stage.light("campfire", px, py, 1.2, None)
        elif role == "smoke":
            stage.effect(smoke, px, py, pz + 0.3, None)
        elif role == "steam":
            stage.effect("well-steam" if "well" in key or "pool" in key else "kitchen-steam", px, py, pz + 0.2, None)
        elif role == "spore":
            stage.effect("root-spores", px, py, pz + 0.2, None)
        elif role == "glow" and glow_light:
            stage.light(glow_light, px, py, pz, None)
        elif graph is not None and spots and role in SPOT_KINDS:
            # 活动点朝向：门口面朝外（背对模型中心），座位与劳作面向模型中心（火、工作台、池子都在内侧）。
            facing = yaw_facing(px, py, x, y)
            if role == "door":
                facing = (facing + 180.0) % 360.0
            # 模型把站位放在自身底面以上 0.25 米多（栈台、平台、池台）时用模型给的绝对高度（不低于脚下地形），否则贴地；
            # 座位挂点在座面上而不是脚下，一律贴地。
            # 高于底面 2.2 米的站位（岩台上的上层洞口）没有可走的路，不登记。
            if role != "seat" and pz > 2.2:
                continue
            raised = role != "seat" and pz > 0.25
            graph.leaf(px, py, SPOT_KINDS[role], facing, max(ground(x, y) + pz, ground(px, py)) if raised else None)
    return record


def gather_ring(graph: CampGraph, x: float, y: float, radius: float = 2.4, count: int = 2):
    """围火交谈点：火堆周围 count 处（每处可容 4 人分站一圈），面向火。"""
    for k in range(count):
        a = 2 * math.pi * (k + 0.3) / count
        gx, gy = x + math.cos(a) * radius, y + math.sin(a) * radius
        graph.leaf(gx, gy, "gather", yaw_facing(gx, gy, x, y))


def scatter_ring(stage: Stage, asset: str, cx: float, cy: float, r0: float, r1: float, count: int, scale=(0.8, 1.3),
                 clearance: float = 1.0, sink: float = 0.05, water: float | None = None, below: bool = False):
    """在环带内散布植被/石块；water 给定时 below=True 只放在水面以下（水生），否则只放在高出水面处。"""
    placed = 0
    for _ in range(count * 6):
        if placed >= count:
            break
        a, r = RNG.uniform(0, 2 * math.pi), RNG.uniform(r0, r1)
        px, py = cx + math.cos(a) * r, cy + math.sin(a) * r
        if stage.blocked(px, py, clearance, 1.5):
            continue
        z = ground(px, py)
        if water is not None:
            if below and not (water - 1.4 < z < water - 0.05):
                continue
            if not below and z < water + 0.15:
                continue
        if below:
            stage.multimesh.setdefault(asset, []).append([*wl.to_godot(px, py, water), round(RNG.uniform(0, 6.28), 3),
                                                          round(RNG.uniform(*scale), 3)])
        else:
            stage.scatter(asset, px, py, RNG.uniform(0, 360), RNG.uniform(*scale), sink)
        placed += 1
    return placed
