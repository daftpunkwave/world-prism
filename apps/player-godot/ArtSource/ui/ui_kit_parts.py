"""霜港调度台 UI 套件的材质与五金件：漆面、崩漆磨损、锈流、污垢、沉头内六角螺丝、铆钉、指示灯、警示斜纹。

核心职责：在 Surf 上叠加“可信的物理成因”——漆面起伏来自 MetalPlates013，崩漆形状来自 PaintedMetal006，
          露出的亮金属来自 CorrugatedSteel005，锈色与流痕来自 Rust009 / MetalPlates013 / Metal064；
          磨损只出现在凸起棱边，污垢只积在凹角与缝里，锈只从螺丝向下流。
交互契约：所有函数原地修改传入的 Surf；几何（高度场、覆盖率）须先于材质建立，螺丝与指示灯在漆面之后放置，
          锈与污垢最后叠加；颜色参数一律为线性 RGB（用 hexc 转换）。
约束与禁忌：不引入饱和霓虹色；琥珀与冷青只用于自发光件；不读取 CC0 源图以外的任何素材。
"""

from __future__ import annotations

import numpy as np

from ui_kit_core import SS, Surf, blur, cover, hexc, luminance, sd_hex, smoothstep, to_linear

GUNMETAL = hexc("#363A35")
GUNMETAL_DARK = hexc("#272A27")
OLIVE_PLATE = hexc("#424639")
AMBER = hexc("#E6A651")
AMBER_ENAMEL = hexc("#C08A45")
CYAN = hexc("#7FE8FF")
OXIDE = hexc("#62271A")
HAZARD_AMBER = hexc("#B8873C")
HAZARD_BLACK = hexc("#151514")
RUBBER = hexc("#0E0F0F")


def lerp(a, b, t):
    if np.ndim(t) == 2 and (np.ndim(a) in (1, 3) or np.ndim(b) in (1, 3)):
        t = t[..., None]
    return a + (b - a) * t


def convexity(s: Surf, radius=1.4):
    return np.clip((s.height - blur(s.height, radius * SS, s.wrap)) / 0.5, 0, 1) ** 1.3


def cavity(s: Surf, radius=2.5):
    return np.clip((blur(s.height, radius * SS, s.wrap) - s.height) / 0.5, 0, 1)


def _chip_mask(pm):
    """PaintedMetal006 的绿漆之外（锈与裸金属处）即崩漆形状。"""
    return np.clip((0.08 - (pm[..., 1] - np.maximum(pm[..., 0], pm[..., 2]))) / 0.1, 0, 1)


def paint(s: Surf, color, salt, mask=None, wear=1.0, wear_bias=0.0, chip_scale=4.0, detail=0.45,
          variation=1.0, gloss=0.0):
    """在 mask 区域铺漆，并按“凸棱 × 崩漆形状”剥落露出亮钢。color 可为单色或逐像素颜色场。"""
    m = s.alpha if mask is None else mask
    plates = to_linear(s.sample("MetalPlates013", "Color", salt + 1, 1.3))
    lum = luminance(plates)
    var = (lum - lum.mean()) / (lum.std() + 1e-6)
    blotch = s.noise(30, salt + 2, 3) - 0.5
    col = color * np.clip(1 + variation * (0.09 * var + 0.38 * blotch), 0.55, 1.5)[..., None]
    rough = np.clip(0.58 - gloss + 0.4 * (s.sample("PaintedMetal006", "Roughness", salt + 3, 1.6) - 0.5), 0.15, 1)

    chips = np.clip(s.sample("PaintedMetal006", "Color", salt + 4, chip_scale, post=_chip_mask,
                             accept=lambda c: 0.16 < float((c > 0.5).mean()) < 0.34), 0, 1)
    fine = s.noise(1.6, salt + 5, 3)
    edge = convexity(s)
    field = edge * 0.62 * wear + 0.5 * chips + 0.4 * fine + wear_bias
    worn = smoothstep(1.0, 1.05, field) * m
    bare = to_linear(s.sample("CorrugatedSteel005", "Color", salt + 6, 0.9)) * 0.55
    bare_rough = s.sample("CorrugatedSteel005", "Roughness", salt + 7, 0.9) * 0.75
    rim = np.clip(blur(worn, 0.7 * SS, s.wrap) - worn, 0, 1) * 1.6
    polish = np.clip(edge * wear, 0, 1) * (0.35 + 0.65 * fine)
    col = col * (1 + 0.45 * polish)[..., None]
    rough = rough - 0.25 * polish
    new_albedo = lerp(col, bare, worn) * (1 - 0.55 * np.clip(rim, 0, 1))[..., None]
    s.albedo = lerp(s.albedo, new_albedo, m)
    s.rough = lerp(s.rough, lerp(rough, bare_rough, worn), m)
    s.metal = lerp(s.metal, worn, m)
    s.height -= worn * 0.28
    s.add_detail("PaintedMetal006", detail, salt + 8, 1.6, mask=m * (1 - worn))
    s.add_detail("CorrugatedSteel005", 0.45, salt + 9, 0.9, mask=worn)
    return worn


def flat_material(s: Surf, color, mask, rough, metal=0.0, salt=0, grain=0.12, source="MetalPlates013"):
    """无漆的底材（橡胶、暗钢、玻璃底），只叠一层细微起伏。"""
    g = to_linear(s.sample(source, "Color", salt, 1.0))
    lum = luminance(g)
    col = color * np.clip(1 + grain * (lum - lum.mean()) / (lum.std() + 1e-6), 0.5, 1.6)[..., None]
    s.albedo = lerp(s.albedo, col, mask)
    s.rough = lerp(s.rough, rough, mask)
    s.metal = lerp(s.metal, metal, mask)


def hazard_field(s: Surf, base, mask, period=10.0, salt=0, fade=0.35):
    """把警示斜纹（琥珀/黑，45°）以模板喷涂的方式写进颜色场，喷涂边缘与褪色由噪声决定。"""
    f = ((s.xx + s.yy) / period) % 1.0
    tri = np.abs(f - 0.5)
    amber = cover((tri - 0.25) * period / np.sqrt(2))
    faded = smoothstep(0.35, 0.75, s.noise(6, salt, 4) + fade * 0.5)
    stripe = lerp(HAZARD_BLACK, HAZARD_AMBER, amber * (1 - 0.55 * faded))
    over = mask * (1 - 0.35 * smoothstep(0.55, 0.85, s.noise(3, salt + 1, 3)))
    base = np.broadcast_to(base, s.albedo.shape) if np.ndim(base) == 1 else base
    return lerp(base, stripe, over)


def rust(s: Surf, points, salt, amount=1.0):
    """从螺丝向下的锈流与螺丝周围的锈晕。points: (cx, cy, r, length, y_limit)。"""
    streak = s.sample("MetalPlates013", "Color", salt, 1.6, 0.35)
    rb = np.clip((streak[..., 0] - streak[..., 2]) * 5, 0, 1)
    fine = s.noise(1.6, salt + 1, 3, aspect=5)
    m = np.zeros_like(s.height)
    for cx, cy, r, length, y_limit in points:
        dx = (s.xx - cx) / (r * 0.75)
        dy = s.yy - cy
        trail = np.exp(-dx * dx) * np.clip(dy / r, 0, 1) * np.exp(-np.maximum(dy, 0) / length)
        trail *= 0.9 + 2.0 * rb * fine
        if y_limit is not None:
            trail *= smoothstep(y_limit, y_limit - 4, s.yy)
        d = np.hypot(s.xx - cx, s.yy - cy)
        halo = np.exp(-np.abs(d - r - 0.9) / 1.1) * (0.2 + 0.6 * fine) * np.where(d < r, 0.35, 1.0)
        m = np.maximum(m, np.maximum(trail, halo))
    m = np.clip(m * amount, 0, 1) * s.alpha
    rust_col = to_linear(s.sample("Rust009", "Color", salt + 2, 1.0)) * 0.75
    s.albedo = lerp(s.albedo, rust_col, m * 0.8)
    s.rough = lerp(s.rough, 0.85, m)
    s.metal = s.metal * (1 - m)
    return m


def grime(s: Surf, salt, amount=1.0, extra=None, dirt=None):
    """凹角与缝隙积灰：由高度场凹度决定位置，噪声决定浓淡。"""
    cav = cavity(s)
    n = s.noise(9, salt, 4)
    g = cav * 1.3 if extra is None else cav * 1.3 + extra
    g = np.clip(g * (0.3 + n), 0, 1) * amount
    dirt = hexc("#16130F") if dirt is None else dirt
    s.albedo = lerp(s.albedo, dirt, g * 0.55)
    s.rough = lerp(s.rough, 0.92, g)
    s.metal *= 1 - g * 0.6
    s.ao *= 1 - 0.3 * cav


def screw(s: Surf, cx, cy, r, salt):
    """沉头内六角螺丝：沉孔缝、微拱的钢头、倒角的六角孔，钉头带少量锈点。"""
    rng = s.rng(salt)
    ang = rng.uniform(0, np.pi / 3)
    d = np.hypot(s.xx - cx, s.yy - cy)
    base = float(s.height[int(cy * SS), int(cx * SS)])
    head = cover(d - r)
    sink = np.clip(cover(d - (r + 1.0)) - head, 0, 1)
    dome = base + 0.3 + np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)) * r * 0.3
    hexd = sd_hex(s.xx, s.yy, cx, cy, r * 0.46, ang)
    sock = np.clip(-hexd / 0.3, 0, 1)
    head_h = dome - sock * r * 0.5
    s.height = s.height * (1 - head - sink) + head_h * head + (base - 0.9) * sink
    steel = to_linear(s.sample("Metal064", "Color", salt, 0.6))
    steel_grey = luminance(steel)[..., None] * np.array([1.0, 1.0, 1.03], np.float32)
    col = lerp(steel_grey * 0.75, steel * 0.6, 0.25)
    s.albedo = lerp(lerp(s.albedo, col, head), hexc("#060606"), sink)
    s.rough = lerp(s.rough, 0.36, head)
    s.metal = lerp(lerp(s.metal, 0.5, head), 0.0, sink)
    s.ao *= 1 - 0.85 * sock * head - 0.6 * sink
    s.add_detail("Metal064", 0.35, salt + 1, 0.6, mask=head)
    return head


def rivet(s: Surf, cx, cy, r, salt):
    """漆面上的圆头铆钉：顶部被磨亮，根部有接触阴影。"""
    d = np.hypot(s.xx - cx, s.yy - cy)
    base = float(s.height[int(cy * SS), int(cx * SS)])
    head = cover(d - r)
    dome = base + np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)) * r * 0.6
    s.height = s.height * (1 - head) + dome * head
    top = np.clip(1 - d / (r * 0.75), 0, 1) * head
    bare = to_linear(s.sample("CorrugatedSteel005", "Color", salt, 0.6)) * 0.8
    s.albedo = lerp(s.albedo, bare, top * 0.7)
    s.metal = lerp(s.metal, 1.0, top * 0.7)
    s.rough = lerp(s.rough, 0.4, top)
    s.ao *= 1 - 0.45 * np.exp(-np.maximum(d - r, 0) / 0.5) * (d > r)


def led(s: Surf, cx, cy, r, color, on=True):
    """嵌在钢板上的指示灯：深色压圈、玻璃透镜、点亮时的灯芯与向周围钢面的漫射光晕。"""
    d = np.hypot(s.xx - cx, s.yy - cy)
    base = float(s.height[int(cy * SS), int(cx * SS)])
    lens = cover(d - r)
    ring = np.clip(cover(d - (r + 1.1)) - lens, 0, 1)
    ring_h = base + 0.6 * np.clip(1 - np.abs(d - r - 0.55) / 0.8, 0, 1)
    lens_h = base + 0.25 + np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)) * r * 0.25
    s.height = s.height * (1 - lens - ring) + lens_h * lens + ring_h * ring
    s.albedo = lerp(lerp(s.albedo, hexc("#141414"), ring), color * 0.06, lens)
    s.rough = lerp(lerp(s.rough, 0.5, ring), 0.12, lens)
    s.metal = lerp(s.metal, 0.6, ring) * (1 - lens)
    if on:
        core = np.exp(-(d / (r * 0.8)) ** 2)
        s.emissive += color * (lens * (0.35 + 1.6 * core))[..., None]
        spill = np.exp(-np.maximum(d - r, 0) / 2.4) * (1 - lens)
        s.emissive += color * (spill * 0.06)[..., None]
        s.emissive += s.albedo * color * (spill * 1.2)[..., None]


def emit(s: Surf, color, mask, intensity, spill_field=None, spill=0.0, spill_len=2.0):
    """自发光件（灯条、背光缝）：mask 内自发光，spill_field 为到发光体的距离，用于向周围表面投射暖光。"""
    s.emissive += color * (mask * intensity)[..., None]
    if spill_field is not None and spill > 0:
        fall = np.exp(-np.maximum(spill_field, 0) / spill_len) * (1 - mask)
        s.emissive += color * (fall * spill * 0.12)[..., None]
        s.emissive += s.albedo * color * (fall * spill)[..., None]
