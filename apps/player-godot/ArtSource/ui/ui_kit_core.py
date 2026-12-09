"""霜港调度台 UI 套件的核心渲染件：CC0 材质采样、周期噪声、距离场、高度场光照与输出。

核心职责：把 ambientCG 的 CC0 颜色/法线/粗糙度贴图当作“材料”，与程序化的倒角高度场、磨损遮罩、锈迹与污垢
          组合成一块有体积的金属件，在左上主光下按 2 倍超采样渲染，再降采样为直通 alpha 的 RGBA 像素。
交互契约：几何一律以“最终像素”为单位描述（Surf.xx / Surf.yy 为像素中心坐标）；Surf.render() 返回最终分辨率的
          uint8 RGBA；所有随机性来自显式 seed，相同输入得到逐字节相同的输出。
约束与禁忌：只读取 ArtSource/downloads/ambientcg 下的 CC0 源图，不读任何其他目录；不调用任何生成式模型；
          不依赖 scipy，模糊与插值全部用 numpy 实现。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = ROOT / "ArtSource" / "downloads" / "ambientcg"
SS = 2  # 超采样倍率

LIGHT = np.array([-0.42, -0.62, 0.66], dtype=np.float32)
LIGHT /= np.linalg.norm(LIGHT)
FILL = np.array([0.55, 0.62, 0.56], dtype=np.float32)
FILL /= np.linalg.norm(FILL)
HALF = LIGHT + np.array([0.0, 0.0, 1.0], dtype=np.float32)
HALF /= np.linalg.norm(HALF)
KEY_COLOR = np.array([1.00, 0.95, 0.88], dtype=np.float32) * 1.55
FILL_COLOR = np.array([0.10, 0.17, 0.21], dtype=np.float32)
SKY_COLOR = np.array([0.30, 0.32, 0.34], dtype=np.float32)
GROUND_COLOR = np.array([0.12, 0.11, 0.10], dtype=np.float32)

_maps: dict[tuple[str, str], np.ndarray] = {}


# ---------- 颜色 ----------

def to_linear(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055).astype(np.float32)


def hexc(code: str) -> np.ndarray:
    code = code.lstrip("#")
    return to_linear([int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def luminance(lin_rgb):
    return lin_rgb[..., 0] * 0.2126 + lin_rgb[..., 1] * 0.7152 + lin_rgb[..., 2] * 0.0722


def contrast(l1, l2):
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


# ---------- 源贴图采样 ----------

def load_map(source_id: str, channel: str) -> np.ndarray:
    key = (source_id, channel)
    if key not in _maps:
        path = sorted((SOURCE_DIR / source_id).glob(f"{source_id}_*-JPG_{channel}.jpg"))[0]
        mode = "RGB" if channel in ("Color", "NormalGL") else "L"
        _maps[key] = np.asarray(Image.open(path).convert(mode), dtype=np.float32) / 255.0
    return _maps[key]


def bilinear_wrap(arr, ys, xs):
    """在可平铺源图上按浮点坐标双线性取样（坐标自动取模回绕）。"""
    sh, sw = arr.shape[:2]
    y0 = np.floor(ys).astype(np.int64)
    x0 = np.floor(xs).astype(np.int64)
    fy = (ys - y0).astype(np.float32)
    fx = (xs - x0).astype(np.float32)
    y0 %= sh
    x0 %= sw
    y1 = (y0 + 1) % sh
    x1 = (x0 + 1) % sw
    if arr.ndim == 3:
        fy = fy[..., None]
        fx = fx[..., None]
    top = arr[y0, x0] * (1 - fx) + arr[y0, x1] * fx
    bot = arr[y1, x0] * (1 - fx) + arr[y1, x1] * fx
    return (top * (1 - fy) + bot * fy).astype(np.float32)


def sample(source_id, channel, h, w, seed, scale=1.0, scale_y=None):
    """从源图随机偏移处裁一块 h×w（最终像素 × SS）；scale 为每个输出像素跨过的源像素数。"""
    rng = np.random.default_rng(seed)
    arr = load_map(source_id, channel)
    oy, ox = rng.uniform(0, arr.shape[0]), rng.uniform(0, arr.shape[1])
    sy = scale if scale_y is None else scale_y
    ys = oy + np.arange(h, dtype=np.float32)[:, None] * sy + np.zeros((1, w), np.float32)
    xs = ox + np.arange(w, dtype=np.float32)[None, :] * scale + np.zeros((h, 1), np.float32)
    return bilinear_wrap(arr, ys, xs)


def sample_tiled(source_id, channel, h, w):
    """把整张可平铺源图缩放到 h×w，结果仍然无缝。"""
    arr = load_map(source_id, channel)
    ys = (np.arange(h, dtype=np.float32)[:, None] + 0.5) * arr.shape[0] / h - 0.5 + np.zeros((1, w), np.float32)
    xs = (np.arange(w, dtype=np.float32)[None, :] + 0.5) * arr.shape[1] / w - 0.5 + np.zeros((h, 1), np.float32)
    return bilinear_wrap(arr, ys, xs)


# ---------- 噪声与模糊 ----------

def value_noise(h, w, cells_y, cells_x, seed):
    """周期为 (h, w) 的值噪声，适合做可平铺贴图。"""
    rng = np.random.default_rng(seed)
    lattice = rng.random((cells_y, cells_x)).astype(np.float32)
    ys = (np.arange(h, dtype=np.float32)[:, None] + 0.5) * cells_y / h + np.zeros((1, w), np.float32)
    xs = (np.arange(w, dtype=np.float32)[None, :] + 0.5) * cells_x / w + np.zeros((h, 1), np.float32)
    y0 = np.floor(ys).astype(np.int64)
    x0 = np.floor(xs).astype(np.int64)
    fy, fx = ys - y0, xs - x0
    fy = fy * fy * (3 - 2 * fy)
    fx = fx * fx * (3 - 2 * fx)
    y0 %= cells_y
    x0 %= cells_x
    y1, x1 = (y0 + 1) % cells_y, (x0 + 1) % cells_x
    top = lattice[y0, x0] * (1 - fx) + lattice[y0, x1] * fx
    bot = lattice[y1, x0] * (1 - fx) + lattice[y1, x1] * fx
    return top * (1 - fy) + bot * fy


def fbm(h, w, feature, seed, octaves=4, aspect=1.0):
    """周期为 (h, w) 的分形噪声，值域约 0..1；feature 为最粗一层的特征尺寸（数组像素），aspect>1 沿竖向拉长。"""
    total = np.zeros((h, w), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        cx = max(1, int(round(w / feature * 2 ** o)))
        cy = max(1, int(round(h / (feature * aspect) * 2 ** o)))
        total += amp * value_noise(h, w, cy, cx, seed + o * 101)
        norm += amp
        amp *= 0.5
    return total / norm


def periodize(m, axis):
    """半周期错位交叉淡化，把任意图块变成沿 axis 首尾相接的可平铺图块（保持方差）。"""
    n = m.shape[axis]
    shifted = np.roll(m, n // 2, axis=axis)
    t = (np.arange(n, dtype=np.float32) + 0.5) / n
    a = 1 - np.abs(2 * t - 1)
    shape = [1] * m.ndim
    shape[axis] = n
    a = a.reshape(shape)
    mean = m.mean(axis=(0, 1), keepdims=True)
    mixed = a * (m - mean) + (1 - a) * (shifted - mean)
    return (mean + mixed / np.sqrt(a * a + (1 - a) ** 2)).astype(np.float32)


def _box(a, r, axis, wrap):
    if r < 1:
        return a
    n = a.shape[axis]
    if wrap:
        pad = np.take(a, np.r_[np.arange(n - r - 1, n), np.arange(n), np.arange(0, r)] % n, axis=axis)
    else:
        idx = np.clip(np.r_[np.full(r + 1, 0), np.arange(n), np.full(r, n - 1)], 0, n - 1)
        pad = np.take(a, idx, axis=axis)
    c = np.cumsum(pad, axis=axis, dtype=np.float64)
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def blur(a, radius, wrap=False):
    """三次盒式模糊近似高斯；radius 为数组像素下的盒半径；wrap 可为布尔或 (纵向, 横向) 二元组。"""
    r = max(0, int(round(radius)))
    wy, wx = wrap if isinstance(wrap, tuple) else (wrap, wrap)
    out = np.asarray(a, dtype=np.float32)
    for _ in range(3):
        out = _box(_box(out, r, 0, wy), r, 1, wx)
    return out


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---------- 距离场（单位：最终像素，内部为负） ----------

def sd_box(xx, yy, x0, y0, x1, y1, chamfer=(0, 0, 0, 0), radius=0.0):
    """矩形距离场；chamfer 依次为左上、右上、右下、左下的 45° 切角尺寸，radius 为圆角。"""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    bx, by = (x1 - x0) / 2 - radius, (y1 - y0) / 2 - radius
    px, py = xx - cx, yy - cy
    qx, qy = np.abs(px) - bx, np.abs(py) - by
    d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius
    tl, tr, br, bl = chamfer
    c = np.where(py < 0, np.where(px < 0, tl, tr), np.where(px < 0, bl, br)).astype(np.float32)
    dc = (np.abs(px) + np.abs(py) - (bx + by + 2 * radius - c)) / np.sqrt(2)
    return np.where(c > 0, np.maximum(d, dc), d).astype(np.float32)


def sd_circle(xx, yy, cx, cy, r):
    return (np.hypot(xx - cx, yy - cy) - r).astype(np.float32)


def sd_hex(xx, yy, cx, cy, r, angle):
    px, py = xx - cx, yy - cy
    d = None
    for k in range(3):
        a = angle + k * np.pi / 3
        v = np.abs(px * np.cos(a) + py * np.sin(a)) - r * np.sqrt(3) / 2
        d = v if d is None else np.maximum(d, v)
    return d.astype(np.float32)


def cover(d):
    """距离场转覆盖率（在超采样网格上抗锯齿）。"""
    return np.clip(0.5 - d * SS, 0.0, 1.0).astype(np.float32)


def bevel(t, width, height, profile="round"):
    u = np.clip(t / width, 0.0, 1.0)
    shape = 1 - (1 - u) ** 2 if profile == "round" else u
    return (height * shape).astype(np.float32)


# ---------- 渲染表面 ----------

class Surf:
    """一块待渲染的表面：高度场 + 材质通道 + 自发光，最后统一打光与降采样。"""

    def __init__(self, w: int, h: int, seed: int, period=None):
        """period=(x0, y0, nx, ny)：让材质输入沿九宫格中段以 nx/ny 像素为周期重复（None 表示该轴不重复），
        这样边条与中心在“平铺”模式下无缝，且与角块衔接处连续。"""
        self.w, self.h, self.seed = w, h, seed
        self.period = period
        full = period is not None and period[0] == 0 and period[1] == 0
        self.wrap = (bool(full and period[3] == h), bool(full and period[2] == w))
        self.height_px, self.width_px = h * SS, w * SS
        self.yy, self.xx = np.mgrid[0:self.height_px, 0:self.width_px].astype(np.float32)
        self.xx = (self.xx + 0.5) / SS
        self.yy = (self.yy + 0.5) / SS
        self.height = np.zeros((self.height_px, self.width_px), np.float32)
        self.alpha = np.zeros((self.height_px, self.width_px), np.float32)
        self.albedo = np.zeros((self.height_px, self.width_px, 3), np.float32)
        self.rough = np.full((self.height_px, self.width_px), 0.6, np.float32)
        self.metal = np.zeros((self.height_px, self.width_px), np.float32)
        self.ao = np.ones((self.height_px, self.width_px), np.float32)
        self.emissive = np.zeros((self.height_px, self.width_px, 3), np.float32)
        self.detail = np.zeros((self.height_px, self.width_px, 2), np.float32)
        self.shadow_strength = 0.75

    def rng(self, salt: int):
        return np.random.default_rng(self.seed * 7919 + salt)

    def _field(self, make, native_periodic):
        if self.period is None:
            return make(self.height_px, self.width_px)
        x0, y0, nx, ny = self.period
        ph = ny * SS if ny else self.height_px
        pw = nx * SS if nx else self.width_px
        m = make(ph, pw)
        if not native_periodic:
            if nx:
                m = periodize(m, 1)
            if ny:
                m = periodize(m, 0)
        ys = (np.arange(self.height_px) - (y0 * SS if ny else 0)) % ph
        xs = (np.arange(self.width_px) - (x0 * SS if nx else 0)) % pw
        return m[ys][:, xs]

    def sample(self, source, channel, salt, scale=1.0, scale_y=None, post=None, accept=None):
        """裁取源图；post 在周期化之前对裁块做变换（如由颜色求崩漆遮罩），accept 用于挑选合格的裁块位置。"""
        seed = self.seed * 31 + salt
        sy = None if scale_y is None else scale_y / SS

        def make(h, w):
            for k in range(24):
                crop = sample(source, channel, h, w, seed + k * 977, scale / SS, sy)
                crop = crop if post is None else post(crop)
                if accept is None or accept(crop):
                    break
            return crop

        return self._field(make, False)

    def noise(self, feature, salt, octaves=4, aspect=1.0):
        """feature 为最终像素下的特征尺寸。"""
        seed = self.seed * 53 + salt
        return self._field(lambda h, w: fbm(h, w, feature * SS, seed, octaves, aspect), True)

    def add_detail(self, source, strength, salt, scale=1.0, mask=None):
        """叠加源法线贴图（OpenGL 约定，+Y 向上 → 图像坐标需翻转 Y）。"""
        n = self.sample(source, "NormalGL", salt, scale) * 2 - 1
        d = np.stack([n[..., 0], -n[..., 1]], axis=-1) * strength
        if mask is not None:
            d *= mask[..., None]
        self.detail += d

    def normals(self):
        gy, gx = np.gradient(self.height)
        gx, gy = gx * SS, gy * SS
        nx = -gx + self.detail[..., 0]
        ny = -gy + self.detail[..., 1]
        nz = np.ones_like(nx)
        inv = 1 / np.sqrt(nx * nx + ny * ny + nz * nz)
        return np.stack([nx * inv, ny * inv, nz * inv], axis=-1)

    def cast_shadow(self, reach=10.0, soft=0.9):
        """沿主光方向的高度场遮挡，得到接触阴影。"""
        dxy = np.hypot(LIGHT[0], LIGHT[1])
        dx, dy = LIGHT[0] / dxy, LIGHT[1] / dxy
        rise = LIGHT[2] / dxy
        occ = np.zeros_like(self.height)
        steps = int(reach * SS)
        pad = steps + 2
        hp = np.pad(self.height, pad, mode="edge")
        for k in range(1, steps + 1):
            sx, sy = int(round(k * dx)), int(round(k * dy))
            shifted = hp[pad + sy:pad + sy + self.height_px, pad + sx:pad + sx + self.width_px]
            occ = np.maximum(occ, shifted - self.height - (k / SS) * rise)
        return 1 - self.shadow_strength * np.clip(occ / soft, 0, 1)

    def render(self, shadow=True):
        n = self.normals()
        ndl = np.clip(n @ LIGHT, 0, 1)
        ndf = np.clip(n @ FILL, 0, 1)
        ndh = np.clip(n @ HALF, 0, 1)
        sh = self.cast_shadow() if shadow else np.ones_like(ndl)
        up = np.clip(0.5 - 0.5 * n[..., 1], 0, 1)[..., None]
        amb = SKY_COLOR * up + GROUND_COLOR * (1 - up)
        a, m = self.albedo, self.metal[..., None]
        key = KEY_COLOR * (ndl * sh)[..., None]
        diffuse = a * (1 - 0.8 * m) * (key + amb + FILL_COLOR * ndf[..., None])
        env = a * m * (0.32 + 0.55 * up)
        shin = 6 + (1 - self.rough) ** 2 * 110
        f0 = 0.05 * (1 - m) + a * m
        spec_term = ((shin + 8) / 25.0 * ndh ** shin * ndl * sh)[..., None]
        spec = f0 * spec_term * KEY_COLOR * 0.35
        lit = (diffuse + env + spec) * self.ao[..., None] + self.emissive
        knee = 0.82
        lit = np.where(lit > knee, knee + (1 - knee) * (1 - np.exp(-(lit - knee) / (1 - knee))), lit)
        return finish(lit, self.alpha)


def downsample(a):
    """2×2 盒式降采样（作用于预乘后的线性值）。"""
    h, w = a.shape[0] // SS, a.shape[1] // SS
    return a.reshape(h, SS, w, SS, *a.shape[2:]).mean(axis=(1, 3))


def finish(lin_rgb, alpha):
    """线性 RGB + 覆盖率（超采样网格）→ 最终分辨率直通 alpha 的 uint8 RGBA，透明区以邻近颜色填充。"""
    pre = downsample(lin_rgb * alpha[..., None])
    a = downsample(alpha)
    rgb = np.where(a[..., None] > 1e-4, pre / np.maximum(a, 1e-4)[..., None], 0)
    rgb = bleed(rgb, a)
    out = np.dstack([to_srgb(rgb), a])
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def bleed(rgb, a):
    """把不透明区的颜色向透明区外推，避免引擎过滤时出现黑边。"""
    known = (a > 0.02).astype(np.float32)
    if known.all() or not known.any():
        return rgb
    out = rgb.copy()
    filled = known.copy()
    for r in (1, 2, 4, 8, 16, 32):
        num = blur(out * filled[..., None], r)
        den = blur(filled, r)
        grow = (filled == 0) & (den > 1e-3)
        out[grow] = num[grow] / den[grow][..., None]
        filled[grow] = 1
        if filled.all():
            break
    out[filled == 0] = (rgb * known[..., None]).sum((0, 1)) / max(known.sum(), 1)
    return out


def save_png(rgba: np.ndarray, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(path, optimize=True)
