"""外域三族领地的地形塑形、地表生境掩码与暖水水体。

核心职责：根庭暖谷——苔庭环岛双环水（内环完整、外环带三道陆桥）、苔庭外圈与深根井周围的温泉池塘、暖谷生境掩码（绿苔、湿土、不积雪）；
          巡裔风隙——长尾洼地西缘与风隙营地西北缘的岩壁（岩洞居所背靠岩壁、洞口朝向营地）、营地踩踏地面；
          泊星者锚区——降落锚区、观测塔与残轨场的焦土与金属板生境掩码。
交互契约：carve(x, y, h) 由 world_layout.terrain_height 在平台融合之后、道路雕刻之前调用（numpy 数组逐元素）；
          fields(x, y) 返回 {"lush", "tech", "trampled"}（0–1）供地表分区图、顶点色与散布使用；
          water_bodies() 返回暖水水体（名称、水位、包围盒、掩码函数）供 build_terrain 生成水面网格；
          MOSS_* / DEEP_* / *_BRIDGES / ESCARPMENTS 常量供外域布局摆放藤桥、根厅、岩洞与步行网络。
约束与禁忌：只改三族领地内的地形；苔庭水位与岸面要与根庭藤桥、根厅模型约定一致（岸面 = 模型 z 0、水面 −0.9、河床 −2.0）；
          藤桥所在方位的水道宽度固定（不加噪声），否则桥墩会落进水里或悬空。
"""

from __future__ import annotations

import math

import numpy as np

import world_layout as wl

# ---------------------------------------------------------------------------
# 根庭：苔庭环岛（角度为 Blender 平面角 atan2(y, x)，度）
# ---------------------------------------------------------------------------
MOSS_CENTER = wl.OUTER_SITES["moss-court"]["center"]
MOSS_GROUND = wl.OUTER_SITES["moss-court"]["height"]
MOSS_WATER = MOSS_GROUND - 0.9
MOSS_BED = MOSS_GROUND - 2.0
ISLAND_R = 20.0          # 中央岛岸（根厅平台半径约 14 米，板根在 17–19.5 米处没入水/土）
INNER_OUT_R = 38.0       # 内环水道外岸（藤桥跨 21 米：两端桥台落在 ≤20 与 ≥38 米的岸上）
OUTER_IN_R = 77.0        # 外环水道内岸
OUTER_OUT_R = 93.0       # 外环水道外岸（小径终点在 0.72 × 135 = 97 米处）
# 两条小径进入苔庭的方位（果园来路约 208°，去深根井约 300°），内外环都在这两个方位架藤桥；内环另在北面架一座。
INNER_BRIDGES = (208.0, 300.0, 80.0)
OUTER_BRIDGES = (208.0, 300.0)
CAUSEWAYS = (28.0, 140.0, 254.0)   # 外环上的天然陆桥（水道断开处）
# 苔庭外圈的小池塘：(方位°, 距中心米, 半长轴, 半短轴, 朝向°)
MOSS_PONDS = ((100.0, 108.0, 11.0, 7.0, 20.0), (170.0, 106.0, 9.0, 6.0, 80.0), (335.0, 110.0, 10.0, 6.5, 150.0),
              (245.0, 112.0, 8.0, 5.5, 40.0))

# 深根井周围的温泉池（水位 = 平台高 − 0.9）
DEEP_CENTER = wl.OUTER_SITES["deeproot-well"]["center"]
DEEP_GROUND = wl.OUTER_SITES["deeproot-well"]["height"]
DEEP_WATER = DEEP_GROUND - 0.9
DEEP_PONDS = ((20.0, 42.0, 10.0, 6.5, 70.0), (160.0, 40.0, 9.0, 6.0, 10.0), (215.0, 47.0, 12.0, 7.0, 120.0),
              (300.0, 41.0, 8.0, 6.0, 30.0), (345.0, 60.0, 7.0, 5.0, 100.0))

# ---------------------------------------------------------------------------
# 巡裔：岩壁（中心, 平台高, 方位°, 半张角°, 起坡半径, 坡顶半径, 抬升米）
# ---------------------------------------------------------------------------
ESCARPMENTS = {
    # 起坡到坡顶只有 9–10 米、抬升 14–16 米：约 55°，地形着色器把它画成裸岩崖面（缓于 40° 会被雪盖成雪坡）。
    "longtail-hollow": (wl.OUTER_SITES["longtail-hollow"]["center"], wl.OUTER_SITES["longtail-hollow"]["height"], 180.0, 62.0, 50.0, 60.0, 16.0),
    "fengxi-camp": (wl.OUTER_SITES["fengxi-camp"]["center"], wl.OUTER_SITES["fengxi-camp"]["height"], 162.0, 46.0, 84.0, 93.0, 14.0),
}

# 泊星者焦土：(地点, 半径, 强度)
TECH_ZONES = (("anchor", 190.0, 1.0), ("observatory", 105.0, 1.0), ("rail-yard", 175.0, 0.7))
# 巡裔营地踩踏地面：(地点, 半径)
TRAMPLED_ZONES = (("fengxi-camp", 100.0), ("longtail-hollow", 82.0), ("greyhorn-ferry", 55.0))


def _angle_delta(a, b):
    """角度差（度），折到 [-180, 180]。"""
    return (a - b + 180.0) % 360.0 - 180.0


def _ring_noise(theta_deg, center, radius: float, seed: float, scale: float = 1 / 30.0):
    """沿圆周取样的平滑噪声（在世界坐标的圆上采样，天然首尾相接）。"""
    t = np.radians(theta_deg)
    return wl.fbm(center[0] + np.cos(t) * radius + seed, center[1] + np.sin(t) * radius - seed, 3, scale=scale)


def _bridge_calm(theta_deg, bridges, inner: float = 5.0, outer: float = 15.0):
    """藤桥方位附近 1、远处 0：桥下水道宽度保持名义值。"""
    calm = np.zeros_like(theta_deg)
    for b in bridges:
        calm = np.maximum(calm, 1.0 - wl.smoothstep(inner, outer, np.abs(_angle_delta(theta_deg, b))))
    return calm


def _channel(r, r_in, r_out):
    """横断面：岸坡 3.5 米，河床平；返回 0（岸上）–1（河床）。"""
    return wl.smoothstep(r_in - 1.5, r_in + 2.0, r) * (1.0 - wl.smoothstep(r_out - 2.0, r_out + 1.5, r))


def _pond(x, y, cx, cy, rx, ry, rot_deg, seed: float):
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    u = ((x - cx) * c + (y - cy) * s) / rx
    v = (-(x - cx) * s + (y - cy) * c) / ry
    e = np.sqrt(u * u + v * v) * (1.0 + 0.18 * wl.fbm(x + seed, y - seed, 3, scale=1 / 9.0))
    return 1.0 - wl.smoothstep(0.7, 1.05, e)


def moss_depth(x, y):
    """苔庭水体深度系数 0–1（乘 2 米即下挖量）：内环、外环（陆桥处断开）与外圈小池塘。"""
    cx, cy = MOSS_CENTER
    dx, dy = x - cx, y - cy
    r = np.hypot(dx, dy)
    theta = np.degrees(np.arctan2(dy, dx)) % 360.0
    calm_in = _bridge_calm(theta, INNER_BRIDGES)
    calm_out = _bridge_calm(theta, OUTER_BRIDGES)
    # 岸线：低频大起伏（水湾与岬角）+ 高频小起伏；外环整体再随低频噪声内外游移，宽窄不一。
    # 中央岛岸只轻微起伏（根厅占满了岛，岸线大幅内收会让板根悬在水上）。
    ri = ISLAND_R + (2.5 * _ring_noise(theta, MOSS_CENTER, ISLAND_R, 11.0, 1 / 16.0)
                     + 0.8 * _ring_noise(theta, MOSS_CENTER, ISLAND_R, 19.0, 1 / 7.0)) * (1.0 - calm_in)
    ro = INNER_OUT_R + (13.0 * _ring_noise(theta, MOSS_CENTER, INNER_OUT_R, 37.0, 1 / 20.0)
                        + 1.0 * _ring_noise(theta, MOSS_CENTER, INNER_OUT_R, 41.0, 1 / 8.0)) * (1.0 - calm_in)
    inner = _channel(r, ri, np.maximum(ro, ri + 9.0))
    drift = 15.0 * _ring_noise(theta, MOSS_CENTER, OUTER_IN_R, 97.0, 1 / 60.0) * (1.0 - calm_out)
    oi = OUTER_IN_R + drift + (8.0 * _ring_noise(theta, MOSS_CENTER, OUTER_IN_R, 53.0, 1 / 22.0)
                               + 1.8 * _ring_noise(theta, MOSS_CENTER, OUTER_IN_R, 59.0, 1 / 7.0)) * (1.0 - calm_out)
    oo = OUTER_OUT_R + drift + (12.0 * _ring_noise(theta, MOSS_CENTER, OUTER_OUT_R, 71.0, 1 / 26.0)
                                + 2.2 * _ring_noise(theta, MOSS_CENTER, OUTER_OUT_R, 79.0, 1 / 8.0)) * (1.0 - calm_out)
    oo = np.maximum(oo, oi + 8.0)
    causeway = np.zeros_like(theta)
    for a in CAUSEWAYS:
        causeway = np.maximum(causeway, 1.0 - wl.smoothstep(5.0, 11.0, np.abs(_angle_delta(theta, a))))
    outer = _channel(r, oi, oo) * (1.0 - causeway)
    depth = np.maximum(inner, outer)
    for k, (a, d, rx, ry, rot) in enumerate(MOSS_PONDS):
        px, py = cx + math.cos(math.radians(a)) * d, cy + math.sin(math.radians(a)) * d
        depth = np.maximum(depth, _pond(x, y, px, py, rx, ry, rot, 91.0 + k * 17))
    return depth


def deep_depth(x, y):
    cx, cy = DEEP_CENTER
    depth = np.zeros_like(np.asarray(x, dtype=np.float64))
    for k, (a, d, rx, ry, rot) in enumerate(DEEP_PONDS):
        px, py = cx + math.cos(math.radians(a)) * d, cy + math.sin(math.radians(a)) * d
        depth = np.maximum(depth, _pond(x, y, px, py, rx, ry, rot, 211.0 + k * 13))
    return depth


def _escarpment(x, y, h, center, ground, a0, half, r0, r1, rise):
    """岩壁：在给定方位扇区内，半径 r0→r1 之间陡升 rise 米，带层理台阶与崩裂起伏；只抬高、不压低原地形。"""
    dx, dy = x - center[0], y - center[1]
    r = np.hypot(dx, dy)
    theta = np.degrees(np.arctan2(dy, dx)) % 360.0
    sector = 1.0 - wl.smoothstep(half * 0.45, half, np.abs(_angle_delta(theta, a0)))
    if not np.any(sector > 0):
        return h
    wobble = 3.0 * wl.fbm(x + 400.0, y - 300.0, 3, scale=1 / 40.0)
    # 岩壁正面 r0→r1 陡升，背后 6–30 米缓降回原地形（是一道岩梁而不是无限高台）。
    t = wl.smoothstep(r0 + wobble, r1 + wobble, r) * (1.0 - wl.smoothstep(r1 + wobble + 6.0, r1 + wobble + 30.0, r))
    # 层理：坡面上三道小台阶（冻裂岩层），再叠一层山脊噪声做崩落起伏。
    strata = t + 0.05 * np.sin(t * math.pi * 6.0)
    rough = 1.8 * wl.ridged(x * 1.3, y * 1.3, 3, scale=1 / 22.0) * t * (1.0 - t) * 4.0
    crest = 3.0 * wl.fbm(x - 77.0, y + 31.0, 3, scale=1 / 60.0) * t
    face = ground + (rise * strata + rough + crest) * sector
    return np.where(sector > 0.0, np.maximum(h, face), h)


def carve(x, y, h):
    """在平台融合后的地形上：抬起巡裔岩壁、挖出根庭水道与温泉池（数组逐元素）。"""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    h = np.array(h, dtype=np.float64, copy=True)
    for center, ground, a0, half, r0, r1, rise in ESCARPMENTS.values():
        box = np.hypot(x - center[0], y - center[1]) < r1 + 40.0
        if np.any(box):
            h[box] = _escarpment(x[box], y[box], h[box], center, ground, a0, half, r0, r1, rise)
    # 根厅岛心压平到平台高（根厅室内地面在 z 0，地形不能从地板里冒出来）；深根井竖井口下挖，免得地面封住井口。
    for center, ground, flat_r, blend_r in ((MOSS_CENTER, MOSS_GROUND, 12.0, 16.0), (DEEP_CENTER, DEEP_GROUND, 8.0, 12.0)):
        d = np.hypot(x - center[0], y - center[1])
        box = d < blend_r
        if np.any(box):
            w = 1.0 - wl.smoothstep(flat_r, blend_r, d[box])
            h[box] = h[box] * (1.0 - w) + (ground - 0.05) * w
    shaft = np.hypot(x - DEEP_CENTER[0], y - DEEP_CENTER[1]) < 1.6
    h[shaft] = DEEP_GROUND - 3.0
    for center, ground, reach, depth_fn in ((MOSS_CENTER, MOSS_GROUND, OUTER_OUT_R + 40.0, moss_depth), (DEEP_CENTER, DEEP_GROUND, 80.0, deep_depth)):
        box = np.hypot(x - center[0], y - center[1]) < reach
        if np.any(box):
            d = depth_fn(x[box], y[box])
            # 断面目标：岸面（平台高）→ 河床（低 2 米）；深度系数很小处平滑过渡回原地面，只往下挖。
            target = ground - 2.0 * d
            w = wl.smoothstep(0.0, 0.2, d)
            h[box] = np.minimum(h[box], h[box] * (1.0 - w) + target * w)
    return h


def _disc(x, y, center, radius: float, seed: float):
    d = np.hypot(x - center[0], y - center[1])
    edge = radius * (1.0 + 0.16 * wl.fbm(x + seed, y - seed, 3, scale=1 / 70.0))
    return 1.0 - wl.smoothstep(edge * 0.62, edge, d)


def fields(x, y, h=None) -> dict:
    """生境掩码：lush 暖谷（绿苔湿土、不积雪）、tech 锚区焦土、trampled 巡裔营地踩踏地。"""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    lush = np.maximum(_disc(x, y, MOSS_CENTER, 215.0, 13.0), _disc(x, y, DEEP_CENTER, 155.0, 29.0))
    trail = wl.trail_polyline("r-ty-sg", 8.0)
    box = wl.near_polyline(x, y, trail, 130.0)
    if np.any(box):
        d = wl.distance_to_polyline(x[box], y[box], trail)
        lush[box] = np.maximum(lush[box], 1.0 - wl.smoothstep(55.0, 105.0, d * (1.0 + 0.2 * wl.fbm(x[box], y[box], 3, scale=1 / 50.0))))
    if h is not None:
        # 暖谷不爬上两侧山墙：比谷底高出 12–24 米处淡出。
        lush *= 1.0 - wl.smoothstep(MOSS_GROUND + 12.0, MOSS_GROUND + 24.0, np.asarray(h, dtype=np.float64))
    tech = np.zeros_like(x)
    for site, radius, strength in TECH_ZONES:
        tech = np.maximum(tech, strength * _disc(x, y, wl.ALL_SITES[site]["center"], radius, 47.0 + radius))
    trampled = np.zeros_like(x)
    for site, radius in TRAMPLED_ZONES:
        trampled = np.maximum(trampled, 0.85 * _disc(x, y, wl.ALL_SITES[site]["center"], radius, 3.0 + radius))
    return {"lush": np.clip(lush, 0.0, 1.0), "tech": np.clip(tech, 0.0, 1.0), "trampled": np.clip(trampled, 0.0, 1.0)}


def cliff_mask(x, y):
    """岩壁崖面 0–1：起坡到坡顶之间（含坡顶后 4 米的崖肩），供顶点色抬高岩石倾向。"""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    out = np.zeros_like(x)
    for center, _ground, a0, half, r0, r1, _rise in ESCARPMENTS.values():
        dx, dy = x - center[0], y - center[1]
        r = np.hypot(dx, dy)
        theta = np.degrees(np.arctan2(dy, dx)) % 360.0
        sector = 1.0 - wl.smoothstep(half * 0.45, half * 0.9, np.abs(_angle_delta(theta, a0)))
        band = wl.smoothstep(r0 - 2.0, r0 + 1.0, r) * (1.0 - wl.smoothstep(r1 + 2.0, r1 + 6.0, r))
        out = np.maximum(out, sector * band)
    return out


def water_bodies() -> list[dict]:
    """暖水水体：苔庭环水与小池（水位 13.1）、深根井温泉池（水位 9.1）。mask(x, y) 为 True 处若地面低于水位就铺水面。"""
    mc, dc = MOSS_CENTER, DEEP_CENTER
    reach = OUTER_OUT_R + 40.0
    return [
        {"name": "env.grayharbor.water-warm-mosscourt", "level": MOSS_WATER,
         "bounds": (mc[0] - reach, mc[1] - reach, mc[0] + reach, mc[1] + reach),
         "mask": lambda x, y: moss_depth(x, y) > 0.02},
        {"name": "env.grayharbor.water-warm-deeproot", "level": DEEP_WATER,
         "bounds": (dc[0] - 80.0, dc[1] - 80.0, dc[0] + 80.0, dc[1] + 80.0),
         "mask": lambda x, y: deep_depth(x, y) > 0.02},
    ]


def ring_point(radius: float, angle_deg: float, center=MOSS_CENTER) -> tuple[float, float]:
    a = math.radians(angle_deg)
    return center[0] + math.cos(a) * radius, center[1] + math.sin(a) * radius


def bridge_sites() -> list[dict]:
    """苔庭藤桥位置：桥心、沿跨度方向的偏航（Blender 平面角，度）与两端岸点；桥心取两岸中点。"""
    out = []
    for ring, (r_in, r_out), angles in (("inner", (ISLAND_R, INNER_OUT_R), INNER_BRIDGES), ("outer", (OUTER_IN_R, OUTER_OUT_R), OUTER_BRIDGES)):
        mid = (r_in + r_out) / 2.0
        for a in angles:
            out.append({"ring": ring, "angle": a, "center": ring_point(mid, a), "a": ring_point(mid - 10.5, a), "b": ring_point(mid + 10.5, a)})
    return out
