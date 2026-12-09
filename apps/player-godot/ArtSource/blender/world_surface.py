"""地表分区：在同一张高度场上按地貌成因算出沙地、碎石、冻原草甸、风蚀与积雪偏置，打破“一整片白雪”。

核心职责：surface_masks() 按海岸距离、河湖岸、坡度、海拔、坡向、地形位置（山脊/洼地）、侵蚀成因（坡脚堆积、冲沟）给出权重：
          sand（海岸沙丘、河滩、水库岸、锚区焦土与风隙高原的风积沙）、scree（坡脚倒石堆与冲积扇、凸起的坡肩与石脊、高地石滩）、
          tundra（排水好的缓坡与小丘上露出的枯黄冻原草甸，洼地里没有）、scour（迎风坡、山脊、向阳坡与裸地：积雪被吹薄）、
          snow（积雪偏置：洼地、背风坡与冲沟里雪厚，凸脊与迎风坡雪薄）、gully（冲沟与汇水线）、crest（裸露的山脊石棱）；
          surface_at() 供散布查询单点权重；build_surface_map() 写出两张引擎用的分区图：
          surface-map.png（R 沙、G 碎石、B 冻原、A 风蚀）与 surface-map-b.png（R 积雪偏置 0.5 为中性、G 冲沟、B 山脊石棱、
          A 生境：0.5 中性，>0.5 根庭暖谷 lush（绿苔湿土、不积雪），<0.5 泊星者锚区 tech（焦土））；生境与踩踏掩码来自 world_biomes。
交互契约：坐标为 Blender 世界坐标（米）；分区图覆盖主图（与高度场同一 2.5 米网格），图像行按 Godot Z 递增排列（Z = −y）；
          盛行风自西向东（与天气功能的风向一致），迎风坡朝西、背风坡朝东。
约束与禁忌：只决定地表材质、积雪分布与散布倾向，不改变高度场、道路与任何规则数据；固定种子可复现。
"""

from __future__ import annotations

import numpy as np

import world_biomes as wb
import world_erosion as we
import world_layout as wl

_CACHE: tuple[np.ndarray, ...] | None = None


def _slope_and_facing(z: np.ndarray, step: float) -> tuple[np.ndarray, np.ndarray]:
    dzdy, dzdx = np.gradient(z, step)
    slope = np.hypot(dzdx, dzdy)
    # 朝南的坡（法线指向 −y）在午后受光，积雪更薄。
    south = np.clip(dzdy / np.maximum(slope, 1e-4), 0.0, 1.0) * wl.smoothstep(0.06, 0.25, slope)
    return slope, south


def _near_line(gx, gy, line, width_inner, width_outer):
    out = np.zeros_like(gx)
    box = wl.near_polyline(gx, gy, line, width_outer * 1.2)
    if np.any(box):
        d = wl.distance_to_polyline(gx[box], gy[box], line)
        out[box] = 1.0 - wl.smoothstep(width_inner, width_outer, d)
    return out


def _box_blur(a: np.ndarray, radius: int) -> np.ndarray:
    """可分离的方框模糊（积分图实现），半径以格计。"""
    if radius <= 0:
        return a
    k = 2 * radius + 1
    p = np.pad(a, radius, mode="edge")
    c = np.cumsum(np.cumsum(p, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    total = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return total / (k * k)


def _smooth(a: np.ndarray, radius: int) -> np.ndarray:
    return _box_blur(_box_blur(a, radius), radius)


def surface_masks(gx: np.ndarray, gy: np.ndarray, gz: np.ndarray, step: float) -> tuple[np.ndarray, ...]:
    slope, south = _slope_and_facing(gz, step)
    flat = 1.0 - wl.smoothstep(0.22, 0.42, slope)
    dzdy, dzdx = np.gradient(_smooth(gz, 2), step)
    steep = wl.smoothstep(0.06, 0.25, slope)
    # 坡向：盛行西风，朝西的坡迎风（高度向东升高）、朝东的坡背风。
    windward = np.clip(dzdx / np.maximum(slope, 1e-4), 0.0, 1.0) * steep
    lee = np.clip(-dzdx / np.maximum(slope, 1e-4), 0.0, 1.0) * steep
    # 地形位置：比周围 60 米与 15 米平均高出多少（正为山脊/小丘，负为洼地/沟谷）。
    tpi_wide = gz - _smooth(gz, 12)
    tpi_near = gz - _smooth(gz, 6)
    ridge = wl.smoothstep(0.6, 3.5, tpi_wide) * 0.7 + wl.smoothstep(0.15, 0.9, tpi_near) * 0.5
    hollow = wl.smoothstep(0.6, 3.5, -tpi_wide) * 0.7 + wl.smoothstep(0.15, 0.9, -tpi_near) * 0.5
    erosion = we.fields(gx, gy)

    # 沙地：海岸沙丘带（离海岸 0–170 米、海拔低）、河滩、水库岸，加上锚区焦土与风隙高原的风积沙斑。
    inland = gy - wl.coast_y(gx)
    # 沙丘带宽度沿海岸起伏（40–200 米），带内再按噪声断成沙丘与雪洼相间。
    reach = 40.0 + 160.0 * wl.smoothstep(-0.4, 0.4, wl.fbm(gx * 0.5, 0 * gy + 11.0, 3, scale=1 / 260.0))
    dunes = (1.0 - wl.smoothstep(reach * 0.45, reach, inland)) * (inland > -6.0) * (1.0 - wl.smoothstep(5.0, 18.0, gz))
    dunes *= wl.smoothstep(-0.25, 0.2, wl.fbm(gx, gy, 4, scale=1 / 70.0))
    banks = _near_line(gx, gy, wl.river_polyline(8.0), wl.RIVER_WIDTH * 0.55, wl.RIVER_WIDTH * 1.9)
    banks *= wl.smoothstep(-0.3, 0.2, wl.fbm(gx + 40, gy, 3, scale=1 / 45.0))
    cx, cy = wl.RESERVOIR["center"]
    e = np.sqrt(((gx - cx) / wl.RESERVOIR["radius_x"]) ** 2 + ((gy - cy) / wl.RESERVOIR["radius_y"]) ** 2)
    shore = wl.smoothstep(0.92, 1.0, e) * (1.0 - wl.smoothstep(1.06, 1.3, e)) * wl.smoothstep(-0.3, 0.15, wl.fbm(gx, gy + 70, 3, scale=1 / 40.0))
    anchor = wl.smoothstep(-520.0, -640.0, gy) * wl.smoothstep(120.0, 260.0, gx)
    windgap = wl.smoothstep(-860.0, -980.0, gx)
    drift = wl.smoothstep(0.05, 0.35, wl.fbm(gx - 210, gy + 90, 4, scale=1 / 140.0))
    sand = np.maximum.reduce([dunes, banks, shore, anchor * drift * 0.75, windgap * drift * 0.55]) * flat
    sand = np.clip(sand, 0.0, 1.0)

    # 碎石：按成因落位——崩塌与冲沟带下来的坡脚倒石堆与冲积扇、凸起的坡肩与石脊、中陡坡上的石质斑块、高地石滩。
    stony = wl.smoothstep(-0.05, 0.35, wl.fbm(gx + 330, gy - 260, 4, scale=1 / 110.0))
    fine = wl.smoothstep(-0.2, 0.3, wl.fbm(gx - 60, gy + 140, 3, scale=1 / 28.0))
    fans = erosion["deposit"] * wl.smoothstep(0.05, 0.16, slope) * (0.7 + 0.3 * fine)
    spurs = ridge * wl.smoothstep(0.16, 0.34, slope) * (0.55 + 0.45 * stony)
    mid_slope = wl.smoothstep(0.2, 0.38, slope) * (1.0 - wl.smoothstep(0.7, 1.0, slope)) * stony * 0.8
    highland = wl.smoothstep(45.0, 90.0, gz) * (0.5 * stony + 0.5 * ridge) * (0.6 + 0.4 * fine)
    # 低地只有小丘顶上冻胀翻出的砾石（风把雪吹走的地方），不再是随机斑块。
    knolls = wl.smoothstep(0.35, 1.3, tpi_near) * flat * (0.5 + 0.5 * fine) * wl.smoothstep(0.2, 0.6, stony)
    scree = np.maximum.reduce([fans, spurs, mid_slope, highland * 0.85, windgap * stony * fine * 0.8, anchor * stony * 0.5, knolls * 0.45])
    scree = np.clip(scree * (1.0 - sand * 0.8), 0.0, 1.0)

    # 冻原草甸：排水好的缓坡与小丘、向阳面；洼地与沟底积雪，没有草甸；林斑稀处更容易露出。
    stand = wl.smoothstep(-0.05, 0.35, wl.fbm(gx, gy, 3, scale=1 / 260.0))
    meadow = wl.smoothstep(-0.3, 0.2, wl.fbm(gx - 520, gy + 410, 4, scale=1 / 170.0))
    lowland = (1.0 - wl.smoothstep(30.0, 60.0, gz)) * wl.smoothstep(1.5, 4.0, gz)
    drained = np.clip(0.62 + 0.6 * ridge + 0.35 * south - 0.9 * hollow - 0.5 * erosion["flow"], 0.0, 1.0)
    tundra = meadow * (1.0 - stand * 0.45) * lowland * flat * drained
    tundra = np.clip(tundra * (1.0 - sand) * (1.0 - scree * 0.7), 0.0, 1.0)

    # 风蚀：迎风坡、山脊与小丘顶、向阳坡、沙地与石滩上的积雪被吹薄；城郊踩踏也算在内。洼地与背风坡不吹。
    crest = wl.smoothstep(55.0, 110.0, gz) * wl.smoothstep(0.1, 0.3, slope)
    near_city = 1.0 - wl.smoothstep(260.0, 420.0, np.hypot(gx, gy))
    scour = (0.85 * sand + 0.5 * scree + 0.45 * tundra + 0.35 * south + 0.45 * windgap + 0.35 * crest + 0.3 * near_city
             + 0.55 * windward + 0.5 * ridge)
    scour = np.clip(scour * (1.0 - 0.7 * hollow) * (1.0 - 0.5 * lee), 0.0, 1.0)

    # 积雪偏置：洼地、背风坡与冲沟里雪厚（风把雪卸在这里），凸脊、迎风坡与向阳坡雪薄。0.5 为中性。
    snow = 0.5 + 0.5 * np.clip(0.65 * hollow + 0.55 * lee + 0.35 * erosion["flow"] - 0.6 * ridge - 0.5 * windward - 0.3 * south, -1.0, 1.0)
    gully = np.clip(erosion["erosion"] * 0.8 + erosion["flow"] * 0.5 * steep, 0.0, 1.0)
    rock_crest = np.clip(ridge * wl.smoothstep(0.22, 0.5, slope) * (0.6 + 0.4 * stony), 0.0, 1.0)

    # 三族生境：暖谷里没有沙丘与枯黄冻原（地热下是绿苔湿地）；锚区焦土上不长草甸；巡裔营地踩出的地面没有草甸。
    biome = wb.fields(gx, gy, gz)
    lush, tech, trampled = biome["lush"], biome["tech"], biome["trampled"]
    sand = sand * (1.0 - lush) * (1.0 - 0.5 * tech)
    scree = scree * (1.0 - 0.8 * lush)
    tundra = tundra * (1.0 - lush) * (1.0 - tech) * (1.0 - 0.7 * trampled)
    scour = np.clip(scour + 0.25 * trampled, 0.0, 1.0)
    return sand, scree, tundra, scour, snow, gully, rock_crest, lush, tech, trampled


def _grid() -> tuple[np.ndarray, ...]:
    global _CACHE
    if _CACHE is None:
        xs, ys, z = wl.height_grid()
        gx, gy = np.meshgrid(xs, ys)
        _CACHE = (xs, ys, *surface_masks(gx, gy, z.astype(np.float64), wl.TERRAIN_STEP))
    return _CACHE


def surface_at(x: float, y: float) -> dict[str, float]:
    """单点分区权重（最近格），供散布按地表选择植被与石块。"""
    xs, ys, sand, scree, tundra, scour, snow, gully, crest, lush, tech, trampled = _grid()
    ix = int(np.clip(round((x - wl.TERRAIN_MIN_X) / wl.TERRAIN_STEP), 0, len(xs) - 1))
    iy = int(np.clip(round((y - wl.TERRAIN_MIN_Y) / wl.TERRAIN_STEP), 0, len(ys) - 1))
    return {"sand": float(sand[iy, ix]), "scree": float(scree[iy, ix]), "tundra": float(tundra[iy, ix]), "scour": float(scour[iy, ix]),
            "snow": float(snow[iy, ix]), "gully": float(gully[iy, ix]), "crest": float(crest[iy, ix]), "lush": float(lush[iy, ix]),
            "tech": float(tech[iy, ix]), "trampled": float(trampled[iy, ix])}


def build_surface_map(path) -> dict:
    """写出 RGBA 分区图（与高度场同一网格，行按 Godot Z 递增），返回引擎需要的映射参数。"""
    from pathlib import Path

    from PIL import Image
    xs, ys, sand, scree, tundra, scour, snow, gully, crest, lush, tech, trampled = _grid()
    rgba = np.stack([sand, scree, tundra, scour], axis=-1)[::-1]
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path, optimize=True)
    second = np.stack([snow, gully, crest, 0.5 + 0.5 * lush - 0.5 * tech], axis=-1)[::-1]
    path_b = Path(path).with_name("surface-map-b.png")
    Image.fromarray((np.clip(second, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path_b, optimize=True)
    coverage = {name: round(float((mask > 0.5).mean()), 3) for name, mask in (("sand", sand), ("scree", scree), ("tundra", tundra), ("scour", scour),
                                                                              ("snow+", snow - 0.25), ("gully", gully), ("crest", crest),
                                                                              ("lush", lush), ("tech", tech), ("trampled", trampled))}
    return {"min": [wl.TERRAIN_MIN_X, -wl.TERRAIN_MAX_Y], "step": wl.TERRAIN_STEP, "size": [len(xs), len(ys)], "coverage": coverage}
