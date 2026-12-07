"""灰港城的环带、地块、8 米摆放网格、街道与步行网络定义。

核心职责：按《灰港城与地图》的四环 × 六地块（共 24 块）与开局归属，给出每块地的弧形边界、极坐标参考网格与开局建筑；
          给出环街、放射街的中心线与城市步行网络（供群众沿街行走）；所有坐标为 Blender 世界坐标（米）。
交互契约：地块是沿环街的弧形街区——径向夹在两条环街之间（各退让 PLOT_SETBACK），切向按格数取中线弧长；
          地块本地坐标 u 沿弧（逆时针为正，每格对应中线上 CELL 米弧长）、v 沿径向（向外为正，每格 CELL 米），原点在内弧起点；
          建筑正面朝向中继炉。build_stage_layout 读取本模块输出摆放与 city JSON，build_roads 读取街道中心线。
约束与禁忌：地块与归属只描述开局表现；建造、征用与许可由服务端规则裁决，客户端的规划只是本地预览。
"""

from __future__ import annotations

import math

CELL = 8.0
CENTER = (0.0, 0.0)
PLAZA_RADIUS = 26.0

# 环带：地块中线半径、切向格数 u（中线弧长 = u × CELL）、径向格数 v、热级修正（文档表）。
# 径向五格 = 40 米，正好填满两条环街之间（扣除街宽与退让）的进深。
RINGS = [
    {"id": "core", "radius": 56.0, "u": 5, "v": 5, "heat": 2},
    {"id": "inner", "radius": 108.0, "u": 8, "v": 5, "heat": 1},
    {"id": "outer", "radius": 160.0, "u": 10, "v": 5, "heat": 0},
    {"id": "edge", "radius": 212.0, "u": 12, "v": 5, "heat": -1},
]
PLOT_SETBACK = 2.5
RING_STREETS = [(30.0, 7.0), (82.0, 7.0), (134.0, 7.0), (186.0, 7.0), (240.0, 9.0)]
RADIAL_ANGLES = [30.0, 90.0, 150.0, 210.0, 270.0, 330.0]
RADIAL_WIDTH = 7.0
SECTOR_ANGLES = [0.0, 60.0, 120.0, 180.0, 240.0, 300.0]

COMMONS = "commons"

# 开局地块表：(环, 扇区, 归属派系, 建筑 ID 或 None, [(资产, u0, v0, 宽格, 深格)])。
# 归属计数与文档一致：核心 公地3/公社2/地生1；内环 公社2/砾火2/地生1/远星1；外环 砾火2/公社1/地生1/止戈1/远星1；边环 公地5/止戈1。
B = "buildings/"
PLOT_TABLE = [
    ("core", 0, "human-earth-alliance", "clinic", [(B + "clinic/bld.clinic.t1.lod0.glb", 1, 0, 3, 2)]),
    ("core", 1, COMMONS, "council-hall", [(B + "council-hall/bld.council-hall.t1.lod0.glb", 1, 0, 3, 3)]),
    ("core", 2, "human-neutral", "radio-station", [(B + "radio-station/bld.radio-station.t1.lod0.glb", 1, 0, 2, 1)]),
    ("core", 3, COMMONS, "canteen", [(B + "canteen/bld.canteen.t1.lod0.glb", 1, 0, 2, 2)]),
    ("core", 4, COMMONS, "plaza", [(B + "plaza/bld.plaza.t1.lod0.glb", 1, 1, 2, 2)]),
    ("core", 5, "human-neutral", "heat-station", [(B + "heat-station/bld.heat-station.t1.lod0.glb", 1, 1, 2, 1)]),
    ("inner", 0, "human-earth-alliance", "greenhouse", [(B + "greenhouse/bld.greenhouse.t1.lod0.glb", 2, 1, 3, 1)]),
    ("inner", 1, "human-neutral", "housing", [(B + "housing/bld.housing-a.t2.lod0.glb", 3, 1, 2, 1)]),
    ("inner", 2, "human-neutral", "workshop", [(B + "workshop/bld.workshop.t1.lod0.glb", 3, 1, 2, 2)]),
    ("inner", 3, "human-independent", "housing", [(B + "housing/bld.housing-b.t2.lod0.glb", 3, 1, 2, 1)]),
    ("inner", 4, "human-independent", "housing", [(B + "housing/bld.housing-b.t1.lod0.glb", 3, 1, 2, 1)]),
    ("inner", 5, "human-alien-accord", "embassy", [(B + "embassy/bld.embassy.t1.lod0.glb", 3, 1, 2, 1)]),
    ("outer", 0, "human-earth-alliance", "pump-house", [(B + "pump-house/bld.pump-house.t1.lod0.glb", 4, 1, 2, 1)]),
    ("outer", 1, "human-neutral", "housing-dense", [(B + "housing-dense/bld.housing-dense.t1.lod0.glb", 4, 1, 2, 1)]),
    ("outer", 2, "human-independent", "warehouse", [(B + "warehouse/bld.warehouse.t1.lod0.glb", 4, 0, 2, 3)]),
    ("outer", 3, "human-independent", "housing-dense", [(B + "housing-dense/bld.housing-dense.t1.lod0.glb", 4, 1, 2, 1)]),
    ("outer", 4, "human-pacifist", "shelter", [(B + "shelter/bld.shelter.t1.lod0.glb", 4, 2, 2, 1), ("tents", 3, 0, 4, 1)]),
    ("outer", 5, "human-alien-accord", "heat-station", [(B + "heat-station/bld.heat-station.t1.lod0.glb", 4, 1, 2, 1)]),
    ("edge", 0, COMMONS, None, []),
    ("edge", 1, COMMONS, None, []),
    ("edge", 2, COMMONS, None, []),
    ("edge", 3, COMMONS, None, []),
    ("edge", 4, "human-pacifist", "watchtower", [(B + "watchtower/bld.watchtower.t1.lod0.glb", 5, 2, 1, 1)]),
    ("edge", 5, COMMONS, None, []),
]

# 附属建筑：开局地块上主建筑之外的住房、棚屋与温室（只是表现，占格写入 occupied，规划时不可覆盖）。
# 每块地至少保留四成空格给规划；公地与边环空地不加附属，留作“可以盖楼”的空地。
D = "buildings/"
ANNEXES = {
    ("core", 0): [(B + "housing/bld.housing-b.t1.lod0.glb", 3, 2, 2, 1)],
    ("core", 2): [(B + "housing/bld.housing-a.t2.lod0.glb", 3, 1, 2, 1)],
    ("core", 5): [(B + "pump-house/bld.pump-house.t1.lod0.glb", 3, 1, 2, 1)],
    ("inner", 0): [(D + "greenhouse-tunnel/greenhouse-tunnel.glb", 5, 1, 3, 1)],
    ("inner", 1): [(B + "housing/bld.housing-a.t1.lod0.glb", 0, 1, 2, 1), (B + "housing/bld.housing-b.t1.lod0.glb", 6, 1, 2, 1)],
    # 档案室（内环典型建筑）：工坊东侧，三格见方；开局即在，供“档案室研究 +2/日”有个看得见的去处。
    ("inner", 2): [(B + "archive/bld.archive.t1.lod0.glb", 5, 1, 3, 3)],
    ("inner", 3): [(B + "housing/bld.housing-a.t1.lod0.glb", 0, 1, 2, 1), (B + "housing/bld.housing-a.t2.lod0.glb", 6, 2, 2, 1)],
    ("inner", 4): [(B + "housing/bld.housing-b.t2.lod0.glb", 0, 2, 2, 1), (B + "housing/bld.housing-a.t1.lod0.glb", 6, 1, 2, 1)],
    ("outer", 0): [(D + "greenhouse-tunnel/greenhouse-tunnel.glb", 0, 2, 3, 1), (D + "farm-shed/farm-shed.glb", 7, 1, 2, 1)],
    ("outer", 1): [(B + "housing/bld.housing-a.t2.lod0.glb", 1, 1, 2, 1), (B + "housing/bld.housing-b.t2.lod0.glb", 7, 1, 2, 1)],
    ("outer", 2): [(D + "container-stack/container-stack.glb", 7, 1, 3, 2), (D + "farm-shed/farm-shed.glb", 0, 1, 2, 1)],
    ("outer", 3): [(B + "housing/bld.housing-b.t1.lod0.glb", 1, 1, 2, 1), (B + "housing/bld.housing-a.t1.lod0.glb", 7, 2, 2, 1)],
    ("outer", 5): [(B + "pump-house/bld.pump-house.t1.lod0.glb", 7, 1, 2, 1)],
    ("edge", 4): [(D + "farm-shed/farm-shed.glb", 2, 2, 2, 1)],
}


def ring(ring_id: str) -> dict:
    return next(r for r in RINGS if r["id"] == ring_id)


def plot_bounds(ring_id: str) -> tuple[float, float, float]:
    """弧形地块的内半径、外半径与半张角（弧度）：径向夹在两条环街之间并居中，张角由中线弧长决定。"""
    r = ring(ring_id)
    index = [x["id"] for x in RINGS].index(ring_id)
    inner_street, inner_width = RING_STREETS[index]
    outer_street, outer_width = RING_STREETS[index + 1]
    lo = inner_street + inner_width / 2.0 + PLOT_SETBACK
    hi = outer_street - outer_width / 2.0 - PLOT_SETBACK
    depth = r["v"] * CELL
    r_in = lo + max(0.0, (hi - lo - depth) / 2.0)
    return r_in, r_in + depth, r["u"] * CELL / r["radius"] / 2.0


def plot_frame(ring_id: str, sector: int):
    """地块中线中点 (x, y)、该处的径向单位向量与切向单位向量（Blender）。"""
    r_in, r_out, _ = plot_bounds(ring_id)
    a = math.radians(SECTOR_ANGLES[sector])
    radial = (math.cos(a), math.sin(a))
    tangent = (-math.sin(a), math.cos(a))
    mid = (r_in + r_out) / 2.0
    center = (CENTER[0] + radial[0] * mid, CENTER[1] + radial[1] * mid)
    return center, radial, tangent


def cell_to_world(ring_id: str, sector: int, u: float, v: float) -> tuple[float, float]:
    """弧形地块的极坐标格（可为小数）→ 世界坐标：u 沿弧（每格对应中线上 CELL 米），v 沿径向（每格 CELL 米）。"""
    r = ring(ring_id)
    r_in, _, half = plot_bounds(ring_id)
    angle = math.radians(SECTOR_ANGLES[sector]) - half + u * CELL / r["radius"]
    radius = r_in + v * CELL
    return (CENTER[0] + math.cos(angle) * radius, CENTER[1] + math.sin(angle) * radius)


def facing_yaw_at(x: float, y: float) -> float:
    """Godot 偏航角（度），使位于 (x, y) 的模型正面（glTF +Z）朝向中继炉。"""
    return math.degrees(math.atan2(CENTER[0] - x, -(CENTER[1] - y)))


def plots() -> list[dict]:
    out = []
    for ring_id, sector, owner, building, placements in PLOT_TABLE:
        placements = placements + ANNEXES.get((ring_id, sector), [])
        r = ring(ring_id)
        occupied = []
        for _, u0, v0, w, h in placements:
            occupied.extend([u, v] for u in range(u0, u0 + w) for v in range(v0, v0 + h))
        out.append({"id": f"plot-{ring_id}-{sector}", "ring": ring_id, "sector": sector, "owner": owner, "building": building,
                    "cellsU": r["u"], "cellsV": r["v"], "heat": r["heat"], "occupied": occupied, "placements": placements})
    return out


def inside_plot(x: float, y: float, margin: float = 3.0) -> bool:
    """点是否落在任一弧形地块内（径向与弧向各外扩 margin 米）。"""
    radius = math.hypot(x - CENTER[0], y - CENTER[1])
    if radius < 1.0:
        return False
    angle = math.atan2(y - CENTER[1], x - CENTER[0])
    for ring_id, sector, *_ in PLOT_TABLE:
        r_in, r_out, half = plot_bounds(ring_id)
        if not (r_in - margin <= radius <= r_out + margin):
            continue
        delta = (angle - math.radians(SECTOR_ANGLES[sector]) + math.pi) % (2 * math.pi) - math.pi
        if abs(delta) * radius <= half * radius + margin:
            return True
    return False


def placement_center(ring_id: str, sector: int, u0: int, v0: int, w: int, h: int) -> tuple[float, float]:
    return cell_to_world(ring_id, sector, u0 + w / 2.0, v0 + h / 2.0)


def facing_yaw_godot(ring_id: str, sector: int) -> float:
    """Godot 偏航角（度），使位于地块中线中点的模型正面（glTF +Z）朝向中继炉。"""
    (cx, cy), _, _ = plot_frame(ring_id, sector)
    return facing_yaw_at(cx, cy)


# ---------------------------------------------------------------------------
# 街道与步行网络
# ---------------------------------------------------------------------------

def ring_street(radius: float, segments: int = 96) -> list[tuple[float, float]]:
    return [(CENTER[0] + math.cos(2 * math.pi * i / segments) * radius, CENTER[1] + math.sin(2 * math.pi * i / segments) * radius)
            for i in range(segments + 1)]


def radial_street(angle_deg: float) -> list[tuple[float, float]]:
    a = math.radians(angle_deg)
    r0, r1 = RING_STREETS[0][0], RING_STREETS[-1][0]
    steps = 24
    return [(math.cos(a) * (r0 + (r1 - r0) * i / steps), math.sin(a) * (r0 + (r1 - r0) * i / steps)) for i in range(steps + 1)]


def street_lines() -> dict[str, tuple[list[tuple[float, float]], float]]:
    lines = {f"ring-{i}": (ring_street(r), w) for i, (r, w) in enumerate(RING_STREETS)}
    lines.update({f"radial-{int(a)}": (radial_street(a), RADIAL_WIDTH) for a in RADIAL_ANGLES})
    return lines


def walk_graph() -> tuple[list[tuple[float, float]], list[tuple[int, int, list[tuple[float, float]]]]]:
    """城市步行网络：环街 × 放射街的交叉口为节点，相邻交叉口之间的街段为边（含沿弧采样点）。"""
    nodes: list[tuple[float, float]] = []
    index: dict[tuple[int, int], int] = {}
    radii = [r for r, _ in RING_STREETS]
    for ri, r in enumerate(radii):
        for ai, a in enumerate(RADIAL_ANGLES):
            index[(ri, ai)] = len(nodes)
            nodes.append((math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r))
    edges: list[tuple[int, int, list[tuple[float, float]]]] = []
    for ri, r in enumerate(radii):
        for ai, a in enumerate(RADIAL_ANGLES):
            b = RADIAL_ANGLES[(ai + 1) % len(RADIAL_ANGLES)] + (360.0 if ai + 1 == len(RADIAL_ANGLES) else 0.0)
            steps = max(2, int(math.radians(b - a) * r / 6.0))
            arc = [(math.cos(math.radians(a + (b - a) * s / steps)) * r, math.sin(math.radians(a + (b - a) * s / steps)) * r)
                   for s in range(steps + 1)]
            edges.append((index[(ri, ai)], index[(ri, (ai + 1) % len(RADIAL_ANGLES))], arc))
    for ri in range(len(radii) - 1):
        for ai, a in enumerate(RADIAL_ANGLES):
            r0, r1 = radii[ri], radii[ri + 1]
            steps = max(2, int((r1 - r0) / 6.0))
            line = [(math.cos(math.radians(a)) * (r0 + (r1 - r0) * s / steps), math.sin(math.radians(a)) * (r0 + (r1 - r0) * s / steps))
                    for s in range(steps + 1)]
            edges.append((index[(ri, ai)], index[(ri + 1, ai)], line))
    return nodes, edges


def camp_graph(cx: float, cy: float, radius: float, spokes: int = 6) -> tuple[list[tuple[float, float]], list[tuple[int, int, list[tuple[float, float]]]]]:
    """营地与前哨的步行环：一圈环路加若干条通往中心的小径。"""
    nodes = [(cx, cy)]
    for i in range(spokes):
        a = 2 * math.pi * i / spokes + 0.35
        nodes.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius))
    edges = []
    for i in range(spokes):
        a0 = 2 * math.pi * i / spokes + 0.35
        a1 = a0 + 2 * math.pi / spokes
        steps = max(2, int(radius * (a1 - a0) / 5.0))
        arc = [(cx + math.cos(a0 + (a1 - a0) * s / steps) * radius, cy + math.sin(a0 + (a1 - a0) * s / steps) * radius) for s in range(steps + 1)]
        edges.append((1 + i, 1 + (i + 1) % spokes, arc))
        if i % 2 == 0:
            spoke = [(cx + (nodes[1 + i][0] - cx) * s / 4, cy + (nodes[1 + i][1] - cy) * s / 4) for s in range(5)]
            edges.append((0, 1 + i, spoke))
    return nodes, edges
