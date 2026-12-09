"""灰港地形的侵蚀模拟：在解析出的地形骨架上跑河流冲刷（流功率律）与热侵蚀（崩塌），得到沟壑、山脊与坡脚堆积。

核心职责：远景（20 米格，覆盖 9×8 公里）与主图（5 米格）两级侵蚀：洼地填平后按 D8 汇流，用流功率律隐式下切出
          树枝状沟谷，再用崩塌（热侵蚀）把陡壁修成休止角；输出高度修正量与三张成因图——
          径流（沟谷汇水）、堆积（坡脚冲积扇与倒石堆）、冲刷（被水切开的沟槽），供地表分区与积雪分布使用。
交互契约：delta(x, y) 返回 Blender 坐标下的高度修正（米，主图内为两级之和）；fields(x, y) 返回 0–1 的
          flow / deposit / erosion；结果按 world_layout.py 与本文件内容哈希缓存在 ArtSource/work/。
约束与禁忌：只修正自然地形骨架；地点平台、道路、河道与海由 world_layout 之后的步骤覆盖，侵蚀不改变任何地点高度；
          随机种子固定，结果确定。
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_CACHE_DIR = _HERE.parent / "work"
COARSE_STEP = 20.0
FINE_STEP = 5.0
_GRIDS: dict | None = None


def signature() -> str:
    data = (_HERE / "world_layout.py").read_bytes() + (_HERE / "world_erosion.py").read_bytes()
    return hashlib.sha256(data).hexdigest()[:12]


def _bilinear(grid: np.ndarray, fx: np.ndarray, fy: np.ndarray) -> np.ndarray:
    ny, nx = grid.shape
    fx = np.clip(fx, 0.0, nx - 1.001)
    fy = np.clip(fy, 0.0, ny - 1.001)
    ix = fx.astype(np.int64)
    iy = fy.astype(np.int64)
    tx = fx - ix
    ty = fy - iy
    return ((grid[iy, ix] * (1 - tx) + grid[iy, ix + 1] * tx) * (1 - ty)
            + (grid[iy + 1, ix] * (1 - tx) + grid[iy + 1, ix + 1] * tx) * ty)


def _blur(a: np.ndarray, passes: int = 1) -> np.ndarray:
    for _ in range(passes):
        p = np.pad(a, 1, mode="edge")
        a = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 4.0 * p[1:-1, 1:-1]) / 8.0
    return a


_OFFSETS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _receivers(h: np.ndarray, cell: float) -> tuple[np.ndarray, np.ndarray]:
    """D8 最陡下降：每格的下游邻格（平地与洼地指向自己）与到下游的距离。"""
    ny, nx = h.shape
    p = np.pad(h, 1, mode="edge")
    best = np.zeros_like(h)
    receiver = np.arange(nx * ny).reshape(ny, nx)
    distance = np.full(h.shape, cell)
    rows, cols = np.indices(h.shape)
    for oy, ox in _OFFSETS:
        neighbor = p[1 + oy:1 + oy + ny, 1 + ox:1 + ox + nx]
        length = cell * (1.41421356 if oy and ox else 1.0)
        slope = (h - neighbor) / length
        valid = (rows + oy >= 0) & (rows + oy < ny) & (cols + ox >= 0) & (cols + ox < nx)
        better = valid & (slope > best)
        best = np.where(better, slope, best)
        receiver = np.where(better, (rows + oy) * nx + (cols + ox), receiver)
        distance = np.where(better, length, distance)
    return receiver.ravel(), distance.ravel()


def _fill(h: np.ndarray, epsilon: float = 0.01) -> np.ndarray:
    """洼地填平（Barnes 优先队列法）：从四周边界向内淹没，保证每格都有一条单调下降的出路。"""
    import heapq

    ny, nx = h.shape
    flat = h.ravel().astype(np.float64)
    filled = flat.copy()
    closed = np.zeros(nx * ny, dtype=bool)
    heap: list[tuple[float, int]] = []
    edge = np.concatenate([np.arange(nx), (ny - 1) * nx + np.arange(nx), np.arange(ny) * nx, np.arange(ny) * nx + nx - 1])
    for index in np.unique(edge):
        closed[index] = True
        heap.append((filled[index], int(index)))
    heapq.heapify(heap)
    filled_list = filled.tolist()
    closed_list = closed.tolist()
    while heap:
        value, index = heapq.heappop(heap)
        row, col = divmod(index, nx)
        for oy, ox in _OFFSETS:
            r = row + oy
            c = col + ox
            if r < 0 or r >= ny or c < 0 or c >= nx:
                continue
            j = r * nx + c
            if closed_list[j]:
                continue
            closed_list[j] = True
            if filled_list[j] <= value:
                filled_list[j] = value + epsilon
            heapq.heappush(heap, (filled_list[j], j))
    return np.array(filled_list).reshape(ny, nx)


def stream_power(height: np.ndarray, cell: float, iterations: int, strength: float, max_cut: float, refill_every: int = 5):
    """河流冲刷（流功率律，Braun–Willett 隐式解）：按汇水面积平方根与坡度下切，形成树枝状沟谷，坡面保持原形。

    返回 (修正后高度, 汇水面积（格数）, 下切深度)。下切深度按 max_cut 软限幅，避免把山切成峡谷。
    """
    h0 = height.astype(np.float64)
    h = h0.copy()
    size = h.size
    area = np.ones(size)
    # 极小的随机扰动打破 D8 在平地上的同向并列（否则填平区会刻出一排排平行直沟）。
    jitter = np.random.default_rng(97).uniform(0.0, 0.04, h.shape)
    for iteration in range(iterations):
        if iteration % refill_every == 0:
            routing = _fill(h + jitter)
        receiver, distance = _receivers(routing, cell)
        order = np.argsort(-routing.ravel(), kind="stable")
        area = np.ones(size)
        recv_list = receiver.tolist()
        area_list = area.tolist()
        for index in order.tolist():
            r = recv_list[index]
            if r != index:
                area_list[r] += area_list[index]
        area = np.array(area_list)
        # 只在真正有坡的地方下切：填平的洼地与缓平地（坡度 < 4%）不刻沟，避免平地上出现人工直线。
        dzdy, dzdx = np.gradient(h, cell)
        slope_weight = np.clip((np.hypot(dzdx, dzdy) - 0.04) / 0.12, 0.0, 1.0).ravel()
        factor = (strength * np.sqrt(area * cell * cell) / distance * slope_weight).tolist()
        flat = h.ravel().tolist()
        for index in order[::-1].tolist():
            r = recv_list[index]
            if r == index:
                continue
            f = factor[index]
            flat[index] = (flat[index] + f * flat[r]) / (1.0 + f)
        h = np.array(flat).reshape(h.shape)
        if iteration % refill_every == refill_every - 1:
            routing = _fill(h + jitter)
    cut = h0 - h
    soft = max_cut * np.tanh(np.maximum(cut, 0.0) / max_cut) - np.maximum(-cut, 0.0)
    return h0 - soft, area.reshape(h.shape), np.maximum(soft, 0.0)


def _hash2(ix: np.ndarray, iy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """整数格点 → 两个 [0, 1) 伪随机数（固定种子，结果确定）。"""
    n = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    a = (n & 0xFFFF) / 65536.0
    b = ((n >> 16) & 0xFFFF) / 65536.0
    return a, b


def _gully_octave(px, py, dx, dy):
    """一层冲沟噪声：抖动格点上的余弦条纹沿下坡方向延伸（条纹在垂直于坡向的方向上起伏），按距离高斯加权。

    返回 (值, 对 px 的导数, 对 py 的导数)，值域约 [-1, 1]。
    """
    ix = np.floor(px)
    iy = np.floor(py)
    fx = px - ix
    fy = py - iy
    value = np.zeros_like(px)
    ddx = np.zeros_like(px)
    ddy = np.zeros_like(px)
    total = np.zeros_like(px)
    for i in (-2, -1, 0, 1):
        for j in (-2, -1, 0, 1):
            hx, hy = _hash2(ix - i, iy - j)
            ox = fx + i - hx * 0.5
            oy = fy + j - hy * 0.5
            w = np.exp(-(ox * ox + oy * oy) * 2.0)
            phase = (ox * dx + oy * dy) * 2.0 * np.pi
            value += np.cos(phase) * w
            ddx += -np.sin(phase) * dx * w
            ddy += -np.sin(phase) * dy * w
            total += w
    return value / total, ddx / total, ddy / total


def gully_relief(x: np.ndarray, y: np.ndarray, gx: np.ndarray, gy: np.ndarray, wavelength: float, strength: float,
                 octaves: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """冲沟起伏（Clay John 式侵蚀噪声）：顺坡的条纹逐层细分并随上一层的走向偏转，形成分叉的树枝状冲沟与刀脊；
    只在坡上生效，平地不动。返回 (高度修正（米）, 冲沟强度 0–1)。gx, gy 为地形坡度（米/米）。"""
    slope = np.hypot(gx, gy)
    mask = np.clip((slope - 0.06) / 0.35, 0.0, 1.0)
    relief = np.zeros_like(x)
    bend_x = np.zeros_like(x)
    bend_y = np.zeros_like(x)
    amplitude = 1.0
    frequency = 1.0 / wavelength
    for _ in range(octaves):
        # 条纹方向：垂直于（坡度 + 已累积冲沟的坡度），让细一级的冲沟汇入粗一级的沟谷。
        dir_x = gy + bend_y
        dir_y = -(gx + bend_x)
        norm = np.maximum(np.hypot(dir_x, dir_y), 1e-6)
        value, vdx, vdy = _gully_octave(x * frequency, y * frequency, dir_x / norm, dir_y / norm)
        relief += value * amplitude
        bend_x += vdx * amplitude * frequency * strength * 1.4
        bend_y += vdy * amplitude * frequency * strength * 1.4
        amplitude *= 0.5
        frequency *= 2.0
    height = relief * strength * mask
    gullies = np.clip(-relief, 0.0, 1.0) * mask
    return height, gullies


def thermal(height: np.ndarray, cell: float, talus_degrees: float, iterations: int, rate: float = 0.25) -> np.ndarray:
    """热侵蚀：坡度超过休止角的地方把多出来的土石推给下坡邻格，形成倒石堆与平直的崖脚。"""
    h = height.astype(np.float64).copy()
    talus = np.tan(np.radians(talus_degrees)) * cell
    for _ in range(iterations):
        p = np.pad(h, 1, mode="edge")
        center = p[1:-1, 1:-1]
        moved = np.zeros_like(h)
        for oy, ox in ((0, 1), (2, 1), (1, 0), (1, 2)):
            neighbor = p[oy:oy + h.shape[0], ox:ox + h.shape[1]]
            excess = np.maximum(center - neighbor - talus, 0.0) * rate * 0.25
            moved -= excess
            # 推给下坡邻格：把 excess 平移回邻格位置累加。
            shifted = np.zeros_like(np.pad(h, 1))
            shifted[oy:oy + h.shape[0], ox:ox + h.shape[1]] += excess
            moved += shifted[1:-1, 1:-1]
        h += moved
    return h


def _compute() -> dict:
    import world_layout as wl

    # 远景：20 米格，刻出山环与山脊的大沟谷（主谷最深约 60 米），再用崩塌把陡壁修成休止角。
    cxs = np.arange(wl.FAR_MIN_X, wl.FAR_MAX_X + 0.01, COARSE_STEP)
    cys = np.arange(wl.FAR_MIN_Y, wl.FAR_MAX_Y + 0.01, COARSE_STEP)
    gx, gy = np.meshgrid(cxs, cys)
    shape = wl.shape_height(gx, gy)
    carved, area_c, _ = stream_power(shape, COARSE_STEP, iterations=14, strength=0.010, max_cut=60.0)
    carved = thermal(carved, COARSE_STEP, 40.0, 16)
    coarse = _blur(carved - shape, 1).astype(np.float32)

    # 主图：5 米格，在远景修正后的骨架上加冲沟起伏；崩塌在沟边与崖脚堆出倒石堆。
    fxs = np.arange(wl.TERRAIN_MIN_X, wl.TERRAIN_MAX_X + 0.01, FINE_STEP)
    fys = np.arange(wl.TERRAIN_MIN_Y, wl.TERRAIN_MAX_Y + 0.01, FINE_STEP)
    hx, hy = np.meshgrid(fxs, fys)
    base = wl.shape_height(hx, hy) + _bilinear(coarse, (hx - wl.FAR_MIN_X) / COARSE_STEP, (hy - wl.FAR_MIN_Y) / COARSE_STEP)
    # 细级不再跑 D8 流功率（在 5 米格的平行坡面上会刻出沿格线的直沟），改用冲沟噪声：顺坡分叉的冲沟与刀脊，最深约 6 米。
    # 坡向取 30 米尺度平滑后的坡度，冲沟走向随大坡面缓慢偏转；强度按低频噪声在 0.35–1.15 间起伏，有的坡沟深、有的坡平缓。
    gy_, gx_ = np.gradient(_blur(base, 3), FINE_STEP)
    vary = 0.75 + 0.4 * wl.fbm(hx + 1200.0, hy - 800.0, 3, scale=1 / 520.0) * 2.0
    relief, incision = gully_relief(hx, hy, gx_, gy_, wavelength=95.0, strength=1.0)
    relief = relief * 3.6 * np.clip(vary, 0.35, 1.15)
    carved_f = base + relief
    slumped = thermal(carved_f, FINE_STEP, 36.0, 24)
    fine = slumped - base
    deposit = np.maximum(slumped - carved_f, 0.0)
    # 汇水：取远景流功率的汇水面积（20 米格）插值到细格，再叠加冲沟线。
    area = np.expm1(_bilinear(np.log1p(area_c), (hx - wl.FAR_MIN_X) / COARSE_STEP, (hy - wl.FAR_MIN_Y) / COARSE_STEP))
    # 主图边缘 150 米内把细修正淡出，与远景无缝衔接。
    edge = np.minimum.reduce([hx - wl.TERRAIN_MIN_X, wl.TERRAIN_MAX_X - hx, hy - wl.TERRAIN_MIN_Y, wl.TERRAIN_MAX_Y - hy])
    fine = fine * np.clip(edge / 150.0, 0.0, 1.0)
    # 坡脚堆积：陡坡（崩塌源）下方坡度骤缓、汇水不大的地方——冲积扇与倒石堆。
    dzdy, dzdx = np.gradient(slumped, FINE_STEP)
    slope = np.hypot(dzdx, dzdy)
    upslope = _blur(slope, 6)
    foot = np.clip((upslope - slope) * 3.0, 0.0, 1.0) * np.clip(upslope * 2.5, 0.0, 1.0)

    def normalize(field: np.ndarray, quantile: float, passes: int = 2) -> np.ndarray:
        field = _blur(field, passes)
        top = max(float(np.quantile(field, quantile)), 1e-6)
        return np.clip(field / top, 0.0, 1.0).astype(np.float32)

    return {
        "coarse": coarse,
        "fine": fine.astype(np.float32),
        "flow": np.maximum(normalize(np.log1p(area) - 1.5, 0.997, 1), normalize(incision, 0.99, 1) * 0.6),
        "deposit": normalize(np.maximum(deposit * 4.0, foot), 0.98),
        "erosion": normalize(incision, 0.99),
        "coarse_flow": normalize(np.log1p(area_c), 0.997, 1),
    }


def grids() -> dict:
    global _GRIDS
    if _GRIDS is not None:
        return _GRIDS
    path = _CACHE_DIR / f"erosion-{signature()}.npz"
    if path.exists():
        data = np.load(path)
        _GRIDS = {key: data[key] for key in data.files}
        return _GRIDS
    _GRIDS = _compute()
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for old in _CACHE_DIR.glob("erosion-*.npz"):
        old.unlink()
    np.savez_compressed(path, **_GRIDS)
    return _GRIDS


def delta(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """高度修正（米）：远景修正处处生效，主图内再叠加细修正。"""
    import world_layout as wl

    g = grids()
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    result = _bilinear(g["coarse"], (x - wl.FAR_MIN_X) / COARSE_STEP, (y - wl.FAR_MIN_Y) / COARSE_STEP)
    inside = (x >= wl.TERRAIN_MIN_X) & (x <= wl.TERRAIN_MAX_X) & (y >= wl.TERRAIN_MIN_Y) & (y <= wl.TERRAIN_MAX_Y)
    if np.any(inside):
        fine = _bilinear(g["fine"], (x - wl.TERRAIN_MIN_X) / FINE_STEP, (y - wl.TERRAIN_MIN_Y) / FINE_STEP)
        result = result + np.where(inside, fine, 0.0)
    return result


def fields(x: np.ndarray, y: np.ndarray) -> dict[str, np.ndarray]:
    """主图内的成因图（0–1）：flow 汇水沟谷、deposit 坡脚堆积、erosion 冲刷沟槽；主图外为 0。"""
    import world_layout as wl

    g = grids()
    fx = (np.asarray(x, dtype=np.float64) - wl.TERRAIN_MIN_X) / FINE_STEP
    fy = (np.asarray(y, dtype=np.float64) - wl.TERRAIN_MIN_Y) / FINE_STEP
    return {key: _bilinear(g[key], fx, fy) for key in ("flow", "deposit", "erosion")}
