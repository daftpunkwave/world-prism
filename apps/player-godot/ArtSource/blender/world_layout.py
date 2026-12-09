"""灰港与外域 3D 世界布局与地形高度场的唯一定义（第二版：3.0 × 2.6 公里主图 + 9 × 8 公里远景）。

核心职责：给出六处服务端地点与七处外域节点的世界坐标与平台、九条道路与七条外域小径的控制点、主河/水渠/冰河/水库/海岸，
          以及确定性的地形高度场函数（含缓存），供地形、道路、摆放与引擎侧锚点共同派生。
交互契约：坐标单位为米，Blender 轴向（X 东、Y 北、Z 上）；Godot 坐标为 (x, z, -y)。服务端地点与道路以公开的 nodeId/roadId 为键；
          外域节点与小径只用于表现（序章投影不含它们），键名为本地表现 ID。城市环带、地块与街道见 world_city.py。
约束与禁忌：本文件只描述表现层布局；距离、行程与可达性由服务端规则决定，禁止据此推导任何玩法结果。
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np

# 主图（可玩区域与精细地形）与远景（只提供地平线与海面）的范围。
TERRAIN_MIN_X, TERRAIN_MAX_X = -1500.0, 1500.0
TERRAIN_MIN_Y, TERRAIN_MAX_Y = -1300.0, 1300.0
FAR_MIN_X, FAR_MAX_X = -4500.0, 4500.0
FAR_MIN_Y, FAR_MAX_Y = -4000.0, 4000.0
TERRAIN_STEP = 2.5
WATER_LEVEL = 0.0

# 镜头可活动的不规则边界（顺时针，米）：北侧沿冰河谷、西侧越过风隙、东侧含暖谷、南侧止于海岸。
PLAY_BOUNDS = [(-1330.0, 760.0), (-1180.0, 1080.0), (-820.0, 1160.0), (-360.0, 1010.0), (60.0, 960.0), (520.0, 1040.0),
               (980.0, 900.0), (1330.0, 700.0), (1380.0, 260.0), (1260.0, -380.0), (1180.0, -840.0), (760.0, -1000.0),
               (260.0, -1010.0), (-260.0, -880.0), (-760.0, -760.0), (-1140.0, -420.0), (-1360.0, 120.0)]

# 服务端地点：中心、平台半径、平台高度（entry 为道路进入平台的半径；gates 为固定城门方位角，度）。
SITES = {
    "grayharbor": {"center": (0.0, 0.0), "radius": 285.0, "height": 8.0, "entry": 240.0,
                   "gates": [30.0, 90.0, 150.0, 210.0, 270.0, 330.0], "flat": 0.06},
    "watergate": {"center": (0.0, 600.0), "radius": 62.0, "height": 6.0},
    "orchard": {"center": (620.0, 330.0), "radius": 105.0, "height": 12.0},
    "pass": {"center": (-700.0, 400.0), "radius": 72.0, "height": 52.0},
    "archive": {"center": (-560.0, -430.0), "radius": 62.0, "height": 22.0},
    "anchor": {"center": (640.0, -480.0), "radius": 125.0, "height": 5.0},
}

# 外域节点（表现层）：faction 为阵营 ID，nameKey 为本地化键。
OUTER_SITES = {
    "fengxi-camp": {"center": (-1120.0, 620.0), "radius": 125.0, "height": 40.0, "faction": "species-fauna", "nameKey": "world.site.fengxi-camp"},
    "greyhorn-ferry": {"center": (-860.0, 975.0), "radius": 70.0, "height": 16.0, "faction": "species-fauna", "nameKey": "world.site.greyhorn-ferry"},
    "longtail-hollow": {"center": (-1180.0, 160.0), "radius": 100.0, "height": 26.0, "faction": "species-fauna", "nameKey": "world.site.longtail-hollow"},
    "moss-court": {"center": (1100.0, 640.0), "radius": 135.0, "height": 14.0, "faction": "species-flora", "nameKey": "world.site.moss-court"},
    "deeproot-well": {"center": (1240.0, 220.0), "radius": 82.0, "height": 10.0, "faction": "species-flora", "nameKey": "world.site.deeproot-well"},
    "observatory": {"center": (1060.0, -700.0), "radius": 62.0, "height": 44.0, "faction": "species-extraterrestrial", "nameKey": "world.site.observatory"},
    "rail-yard": {"center": (400.0, -840.0), "radius": 135.0, "height": 3.0, "faction": "species-extraterrestrial", "nameKey": "world.site.rail-yard"},
}
ALL_SITES = {**SITES, **OUTER_SITES}

# 道路：端点为地点名，中间为控制点（米）。灰港一侧从最近的城门出城。
ROADS = {
    "r-gh-wg": {"a": "grayharbor", "b": "watergate", "via": [(0.0, 300.0), (-12.0, 420.0), (-10.0, 520.0)]},
    "r-gh-or": {"a": "grayharbor", "b": "orchard", "via": [(290.0, 175.0), (420.0, 245.0), (520.0, 295.0)]},
    "r-gh-ps": {"a": "grayharbor", "b": "pass", "via": [(-262.0, 152.0), (-420.0, 250.0), (-585.0, 345.0)]},
    "r-gh-ar": {"a": "grayharbor", "b": "archive", "via": [(-255.0, -150.0), (-385.0, -262.0), (-480.0, -360.0)]},
    "r-gh-an": {"a": "grayharbor", "b": "anchor", "via": [(262.0, -152.0), (405.0, -282.0), (530.0, -400.0)]},
    "r-wg-or": {"a": "watergate", "b": "orchard", "via": [(150.0, 610.0), (350.0, 540.0), (520.0, 420.0)]},
    "r-wg-ps": {"a": "watergate", "b": "pass", "via": [(-180.0, 620.0), (-400.0, 590.0), (-600.0, 480.0)]},
    "r-ps-ar": {"a": "pass", "b": "archive", "via": [(-640.0, 230.0), (-625.0, -40.0), (-600.0, -290.0)]},
    "r-or-an": {"a": "orchard", "b": "anchor", "via": [(720.0, 180.0), (765.0, -100.0), (720.0, -340.0)]},
}
ROAD_WIDTH = 6.0

# 外域小径（表现层；开放世界的七条外域道路）：较窄、无路面状态。
TRAILS = {
    "r-ps-fx": {"a": "pass", "b": "fengxi-camp", "via": [(-860.0, 470.0), (-990.0, 560.0)]},
    "r-fx-hc": {"a": "fengxi-camp", "b": "greyhorn-ferry", "via": [(-1060.0, 780.0), (-960.0, 900.0)]},
    "r-fx-lw": {"a": "fengxi-camp", "b": "longtail-hollow", "via": [(-1180.0, 460.0), (-1200.0, 300.0)]},
    "r-or-ty": {"a": "orchard", "b": "moss-court", "via": [(780.0, 420.0), (950.0, 560.0)]},
    "r-ty-sg": {"a": "moss-court", "b": "deeproot-well", "via": [(1180.0, 500.0), (1230.0, 360.0)]},
    "r-an-ob": {"a": "anchor", "b": "observatory", "via": [(800.0, -560.0), (950.0, -660.0)]},
    "r-an-rl": {"a": "anchor", "b": "rail-yard", "via": [(560.0, -640.0), (470.0, -750.0)]},
}
TRAIL_WIDTH = 4.0

# 主河：自水闸下游向南，经灰港东侧注入南海湾。
RIVER = [(0.0, 636.0), (6.0, 560.0), (60.0, 470.0), (180.0, 380.0), (300.0, 250.0), (335.0, 60.0), (320.0, -200.0), (300.0, -480.0),
         (270.0, -760.0), (250.0, -1000.0), (240.0, -1180.0)]
RIVER_WIDTH = 22.0
# 果园水渠：自水闸东侧沿等高线通往果园。
CANAL = [(48.0, 612.0), (200.0, 580.0), (360.0, 500.0), (480.0, 420.0), (560.0, 370.0)]
CANAL_WIDTH = 5.0
# 冰河：自西北高地流下，经灰角渡口汇入水库西岸（冰面，不参与水位）。
ICE_RIVER = [(-1560.0, 1180.0), (-1300.0, 1090.0), (-1060.0, 1040.0), (-860.0, 1010.0), (-640.0, 940.0), (-420.0, 860.0),
             (-240.0, 780.0), (-120.0, 735.0)]
ICE_RIVER_WIDTH = 26.0
# 水库位于水闸北侧，大坝横跨水库南口。
RESERVOIR = {"center": (0.0, 745.0), "radius_x": 240.0, "radius_y": 92.0, "level": 8.5}
DAM_Y = 652.0
# 南海：海岸线 y = coast(x)，以南为海面；BAY 保留给旧脚本作海湾近景水面。
SEA_LEVEL = 0.0
BAY = {"center": (250.0, -1060.0), "radius_x": 520.0, "radius_y": 160.0, "level": 0.0}


def coast_y(x):
    """海岸线：随经度起伏的不规则曲线（米）。"""
    x = np.asarray(x, dtype=np.float64)
    return -1000.0 + 90.0 * np.sin(x / 350.0 + 0.7) + 45.0 * np.sin(x / 140.0 + 2.1)


def to_godot(x: float, y: float, z: float) -> tuple[float, float, float]:
    return (round(x, 3), round(z, 3), round(-y, 3))


# ---------------------------------------------------------------------------
# 噪声
# ---------------------------------------------------------------------------

_RNG = np.random.default_rng(2964)
_PERM = np.concatenate([_RNG.permutation(256)] * 2)
_GRAD = np.array([(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)])


def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def perlin(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    xi = np.floor(x).astype(np.int64) & 255
    yi = np.floor(y).astype(np.int64) & 255
    xf = x - np.floor(x)
    yf = y - np.floor(y)
    u, v = _fade(xf), _fade(yf)

    def grad(ix, iy, dx, dy):
        g = _GRAD[_PERM[_PERM[ix] + iy] & 15]
        return g[..., 0] * dx + g[..., 1] * dy

    n00 = grad(xi, yi, xf, yf)
    n10 = grad(xi + 1, yi, xf - 1, yf)
    n01 = grad(xi, yi + 1, xf, yf - 1)
    n11 = grad(xi + 1, yi + 1, xf - 1, yf - 1)
    return (n00 * (1 - u) + n10 * u) * (1 - v) + (n01 * (1 - u) + n11 * u) * v


def fbm(x, y, octaves=5, lacunarity=2.0, gain=0.5, scale=1.0):
    total = np.zeros_like(x, dtype=np.float64)
    amplitude, frequency = 1.0, scale
    for _ in range(octaves):
        total += amplitude * perlin(x * frequency, y * frequency)
        amplitude *= gain
        frequency *= lacunarity
    return total


def ridged(x, y, octaves=5, scale=1.0):
    total = np.zeros_like(x, dtype=np.float64)
    amplitude, frequency = 1.0, scale
    for _ in range(octaves):
        n = 1.0 - np.abs(perlin(x * frequency, y * frequency))
        total += amplitude * n * n
        amplitude *= 0.5
        frequency *= 2.0
    return total


# ---------------------------------------------------------------------------
# 几何工具
# ---------------------------------------------------------------------------

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def catmull_rom(points: list[tuple[float, float]], samples_per_segment: int = 12) -> list[tuple[float, float]]:
    pts = [points[0]] + list(points) + [points[-1]]
    out: list[tuple[float, float]] = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = (np.array(p) for p in pts[i - 1:i + 3])
        for s in range(samples_per_segment):
            t = s / samples_per_segment
            t2, t3 = t * t, t * t * t
            p = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append((float(p[0]), float(p[1])))
    out.append(tuple(points[-1]))
    return out


def resample(polyline: list[tuple[float, float]], spacing: float) -> list[tuple[float, float]]:
    pts = np.array(polyline)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(seg)])
    count = max(2, int(cumulative[-1] / spacing) + 1)
    targets = np.linspace(0.0, cumulative[-1], count)
    xs = np.interp(targets, cumulative, pts[:, 0])
    ys = np.interp(targets, cumulative, pts[:, 1])
    return list(zip(xs.tolist(), ys.tolist()))


def distance_to_polyline(px: np.ndarray, py: np.ndarray, polyline: list[tuple[float, float]]) -> np.ndarray:
    pts = np.array(polyline)
    best = np.full(np.shape(px), np.inf)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        t = np.clip(((px - ax) * dx + (py - ay) * dy) / max(length2, 1e-9), 0.0, 1.0)
        best = np.minimum(best, np.hypot(px - (ax + t * dx), py - (ay + t * dy)))
    return best


def near_polyline(px: np.ndarray, py: np.ndarray, polyline, margin: float):
    """返回包围盒内的布尔掩码，用于把逐段距离计算限制在折线附近。"""
    pts = np.array(polyline)
    return ((px > pts[:, 0].min() - margin) & (px < pts[:, 0].max() + margin)
            & (py > pts[:, 1].min() - margin) & (py < pts[:, 1].max() + margin))


def site_entry(site: str, toward: tuple[float, float]) -> tuple[float, float]:
    """道路进入地点平台边缘的位置：有城门的地点取最近城门方位，其余取指向下一控制点方向上 0.72 倍半径处。"""
    info = ALL_SITES[site]
    cx, cy = info["center"]
    dx, dy = toward[0] - cx, toward[1] - cy
    if "gates" in info:
        heading = math.degrees(math.atan2(dy, dx)) % 360.0
        gate = min(info["gates"], key=lambda g: abs((heading - g + 180.0) % 360.0 - 180.0))
        r = info["entry"]
        return (cx + math.cos(math.radians(gate)) * r, cy + math.sin(math.radians(gate)) * r)
    length = math.hypot(dx, dy) or 1.0
    r = info["radius"] * 0.72
    return (cx + dx / length * r, cy + dy / length * r)


def _route_polyline(route: dict, spacing: float) -> list[tuple[float, float]]:
    via = route["via"]
    start = site_entry(route["a"], via[0])
    end = site_entry(route["b"], via[-1])
    return resample(catmull_rom([start] + via + [end], 16), spacing)


def road_polyline(road_id: str, spacing: float = 3.0) -> list[tuple[float, float]]:
    return _route_polyline(ROADS[road_id], spacing)


def trail_polyline(trail_id: str, spacing: float = 3.0) -> list[tuple[float, float]]:
    return _route_polyline(TRAILS[trail_id], spacing)


def river_polyline(spacing: float = 4.0):
    return resample(catmull_rom(RIVER, 16), spacing)


def canal_polyline(spacing: float = 3.0):
    return resample(catmull_rom(CANAL, 16), spacing)


def ice_river_polyline(spacing: float = 5.0):
    return resample(catmull_rom(ICE_RIVER, 16), spacing)


def in_play_bounds(x: float, y: float) -> bool:
    inside = False
    pts = PLAY_BOUNDS
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            inside = not inside
    return inside


# ---------------------------------------------------------------------------
# 高度场
# ---------------------------------------------------------------------------

def _blob(x, y, cx, cy, rx, ry):
    return np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2))


def base_height(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """不含平台、道路与水体雕刻的自然地形：地形骨架 + 侵蚀修正（沟壑、山脊、坡脚堆积，见 world_erosion）。"""
    import world_erosion

    return shape_height(x, y) + world_erosion.delta(x, y)


def shape_height(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """地形骨架：山脊、丘陵、高原与山环的大形（未侵蚀）。"""
    h = 6.0 + 9.0 * fbm(x, y, octaves=5, scale=1 / 320.0) + 2.5 * fbm(x + 300, y - 120, octaves=4, scale=1 / 55.0)
    # 域扭曲：让山脊与丘陵的走向弯曲、分叉，而不是规则的噪声团块（侵蚀再在这上面刻出沟谷）。
    wx = x + 170.0 * fbm(x + 913.0, y - 377.0, 3, scale=1 / 700.0)
    wy = y + 170.0 * fbm(x - 241.0, y + 659.0, 3, scale=1 / 700.0)
    relief = 0.72 + 0.56 * ridged(wx, wy, octaves=3, scale=1 / 240.0)
    # 西部山脊：把灰港与风隙牧道隔开，隘口是两段山脊之间的鞍部；北端在冰河谷前收住。
    ridge_band = np.exp(-(((x + 760.0) / 165.0) ** 2)) * (1.0 - smoothstep(780.0, 940.0, y)) * smoothstep(-1150.0, -900.0, y)
    saddle = np.exp(-(((y - 400.0) / 120.0) ** 2))
    h += ridge_band * (95.0 + 85.0 * ridged(wx, wy, octaves=4, scale=1 / 260.0)) * (1.0 - 0.72 * saddle)
    # 风隙高原与长尾洼地。
    h += smoothstep(-860.0, -1040.0, x) * (30.0 + 10.0 * fbm(x - 500, y, 4, scale=1 / 180.0))
    h -= 14.0 * _blob(x, y, -1180.0, 160.0, 150.0, 120.0)
    # 北部：坝址两侧丘陵与冰河谷以北的高地。
    for hx in (-170.0, 170.0):
        h += 40.0 * _blob(wx, wy, hx, 650.0, 85.0, 90.0) * relief
    h += 32.0 * smoothstep(900.0, 1150.0, y) * (0.6 + 0.4 * fbm(x, y, 3, scale=1 / 150.0))
    # 档案库山丘、果园与暖谷之间的低岭、观测丘。
    h += 45.0 * _blob(wx, wy, -600.0, -470.0, 110.0, 90.0) * relief
    h += 20.0 * np.exp(-(((x - 870.0) / 85.0) ** 2)) * smoothstep(-250.0, 80.0, y) * (1.0 - smoothstep(880.0, 1040.0, y))
    h += 52.0 * _blob(wx, wy, 1060.0, -700.0, 140.0, 120.0) * relief
    h += 10.0 * smoothstep(300.0, 1200.0, x) * (0.5 + 0.5 * fbm(x, y, 3, scale=1 / 120.0))
    # 东半部的丘陵与暖谷两侧的山墙，避免大片平地；暖谷本身由苔庭平台压出谷底。
    h += 34.0 * _blob(wx, wy, 430.0, 780.0, 170.0, 110.0) * relief
    h += 30.0 * _blob(wx, wy, 930.0, -230.0, 150.0, 140.0) * relief
    h += 26.0 * _blob(wx, wy, -300.0, -690.0, 210.0, 120.0) * relief
    h += 26.0 * _blob(wx, wy, 1330.0, 650.0, 130.0, 260.0) * relief
    h += 22.0 * _blob(wx, wy, 1010.0, 900.0, 190.0, 95.0) * relief
    h += 7.0 * smoothstep(200.0, 600.0, x) * fbm(x - 90, y + 40, 4, scale=1 / 140.0)
    # 主图之外的山环（南侧除外，南侧是海）：让地平线是山而不是方形边缘。
    rim = np.sqrt((x / 1480.0) ** 2 + ((y - 80.0) / 1260.0) ** 2)
    landward = 1.0 - smoothstep(-450.0, -900.0, y)
    h += smoothstep(1.02, 1.4, rim) * landward * (110.0 + 190.0 * ridged(wx * 0.8, wy * 0.8, octaves=4, scale=1 / 430.0))
    # 向南缓降到海岸。
    h -= 10.0 * smoothstep(-600.0, -950.0, y)
    return h


def site_blend(x: np.ndarray, y: np.ndarray, h: np.ndarray, sites: dict | None = None) -> np.ndarray:
    for site in (sites or ALL_SITES).values():
        cx, cy = site["center"]
        d = np.hypot(x - cx, y - cy)
        w = 1.0 - smoothstep(site["radius"] * 0.85, site["radius"] * 1.6, d)
        target = site["height"] + site.get("flat", 0.6) * fbm(x, y, 3, scale=1 / 30.0)
        h = h * (1 - w) + target * w
    return h


def _profile(line, height_fn) -> list[tuple[float, float, float]]:
    xs = np.array([p[0] for p in line])
    ys = np.array([p[1] for p in line])
    hs = height_fn(xs, ys)
    kernel = np.ones(9) / 9.0
    smooth = np.convolve(np.pad(hs, 4, mode="edge"), kernel, mode="valid")
    smooth = np.maximum(smooth, WATER_LEVEL + 1.2)
    return [(float(px), float(py), float(pz)) for px, py, pz in zip(xs, ys, smooth)]


def _natural(px, py):
    return site_blend(px, py, base_height(px, py))


def road_profiles(height_fn=None) -> dict[str, list[tuple[float, float, float]]]:
    """沿路采样地形并平滑，得到可行车的纵断面（含过河时的桥面高度）。"""
    fn = height_fn or _natural
    return {road_id: _profile(road_polyline(road_id), fn) for road_id in ROADS}


def trail_profiles(height_fn=None) -> dict[str, list[tuple[float, float, float]]]:
    fn = height_fn or _natural
    return {trail_id: _profile(trail_polyline(trail_id), fn) for trail_id in TRAILS}


def _carve_routes(x, y, h, profiles: dict, width: float):
    for profile in profiles.values():
        pts = np.array(profile)
        line = [(p[0], p[1]) for p in profile]
        box = near_polyline(x, y, line, width * 3.0)
        if not np.any(box):
            continue
        bx, by = x[box], y[box]
        d = distance_to_polyline(bx, by, resample(line, 6.0))
        near = d < width * 2.6
        if not np.any(near):
            continue
        nx, ny = bx[near], by[near]
        idx = np.empty(len(nx), dtype=np.int64)
        for s in range(0, len(nx), 4096):
            sl = slice(s, s + 4096)
            dist2 = (nx[sl, None] - pts[None, :, 0]) ** 2 + (ny[sl, None] - pts[None, :, 1]) ** 2
            idx[sl] = np.argmin(dist2, axis=1)
        w = 1.0 - smoothstep(width * 0.6, width * 2.6, d[near])
        sub = h[box]
        sub[near] = sub[near] * (1 - w) + (pts[idx, 2] - 0.08) * w
        h[box] = sub
    return h


def water_carve(x: np.ndarray, y: np.ndarray, h: np.ndarray) -> np.ndarray:
    for line, width, bed in ((river_polyline(6.0), RIVER_WIDTH, WATER_LEVEL - 2.4), (ice_river_polyline(8.0), ICE_RIVER_WIDTH, None)):
        box = near_polyline(x, y, line, width * 2.0)
        if not np.any(box):
            continue
        d = distance_to_polyline(x[box], y[box], line)
        channel = 1.0 - smoothstep(width * 0.35, width * 1.1, d)
        sub = h[box]
        # 冰河只在原地形上下切 3 米，形成封冻的河槽；主河压到海平面以下。
        target = sub - 3.0 if bed is None else np.full_like(sub, bed)
        sub = np.minimum(sub, sub * (1 - channel) + target * channel)
        h[box] = sub
    canal = canal_polyline()
    box = near_polyline(x, y, canal, CANAL_WIDTH * 2.0)
    if np.any(box):
        d = distance_to_polyline(x[box], y[box], canal)
        h[box] = h[box] - (1.0 - smoothstep(CANAL_WIDTH * 0.4, CANAL_WIDTH * 1.2, d)) * 1.6
    cx, cy = RESERVOIR["center"]
    e = ((x - cx) / RESERVOIR["radius_x"]) ** 2 + ((y - cy) / RESERVOIR["radius_y"]) ** 2
    w = 1.0 - smoothstep(0.55, 1.15, e)
    h = np.minimum(h, h * (1 - w) + (RESERVOIR["level"] - 4.0) * w)
    # 海：海岸线以南压到海平面以下，越远越深。
    sea = smoothstep(0.0, -120.0, y - coast_y(x))
    deep = smoothstep(-120.0, -900.0, y - coast_y(x))
    return h * (1 - sea) + (SEA_LEVEL - 4.0 - 26.0 * deep) * sea


def terrain_height(x: np.ndarray, y: np.ndarray, with_roads: bool = True) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    # 非水域地表保持在水面之上，只有河道、水渠、水库与海由雕刻压低。
    h = np.maximum(_natural(x, y), WATER_LEVEL + 1.5)
    # 外域三族领地：巡裔岩壁、根庭环水与温泉池（见 world_biomes）。
    import world_biomes
    h = world_biomes.carve(x, y, h)
    if with_roads:
        h = _carve_routes(x, y, h, road_profiles(), ROAD_WIDTH)
        h = _carve_routes(x, y, h, trail_profiles(), TRAIL_WIDTH)
    return water_carve(x, y, h)


# ---------------------------------------------------------------------------
# 高度场缓存：主图 2.5 米烘焙网格，供道路、摆放与站位做双线性查询。
# ---------------------------------------------------------------------------

_CACHE_DIR = Path(__file__).resolve().parents[1] / "work"
_GRID: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None


def _layout_signature() -> str:
    here = Path(__file__).parent
    source = Path(__file__).read_bytes() + (here / "world_erosion.py").read_bytes() + (here / "world_biomes.py").read_bytes()
    return hashlib.sha256(source).hexdigest()[:12]


def height_grid() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """返回 (xs, ys, z[iy, ix])；按本文件内容哈希缓存在 ArtSource/work/，布局改动后自动重算。"""
    global _GRID
    if _GRID is not None:
        return _GRID
    path = _CACHE_DIR / f"heightfield-{_layout_signature()}.npz"
    xs = np.arange(TERRAIN_MIN_X, TERRAIN_MAX_X + 0.01, TERRAIN_STEP)
    ys = np.arange(TERRAIN_MIN_Y, TERRAIN_MAX_Y + 0.01, TERRAIN_STEP)
    if path.exists():
        z = np.load(path)["z"]
    else:
        gx, gy = np.meshgrid(xs, ys)
        z = terrain_height(gx, gy, with_roads=True).astype(np.float32)
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for old in _CACHE_DIR.glob("heightfield-*.npz"):
            old.unlink()
        np.savez_compressed(path, z=z)
    _GRID = (xs, ys, z)
    return _GRID


def ground(x: float, y: float) -> float:
    """在烘焙网格上双线性插值的地面高度（主图之外退回解析高度场）。"""
    xs, ys, z = height_grid()
    if not (TERRAIN_MIN_X <= x <= TERRAIN_MAX_X and TERRAIN_MIN_Y <= y <= TERRAIN_MAX_Y):
        return float(terrain_height(np.array([x]), np.array([y]), with_roads=False)[0])
    fx = min((x - TERRAIN_MIN_X) / TERRAIN_STEP, len(xs) - 1.001)
    fy = min((y - TERRAIN_MIN_Y) / TERRAIN_STEP, len(ys) - 1.001)
    ix, iy = int(fx), int(fy)
    tx, ty = fx - ix, fy - iy
    z00, z10 = z[iy, ix], z[iy, ix + 1]
    z01, z11 = z[iy + 1, ix], z[iy + 1, ix + 1]
    return float((z00 * (1 - tx) + z10 * tx) * (1 - ty) + (z01 * (1 - tx) + z11 * tx) * ty)
