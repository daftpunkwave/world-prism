"""霜港调度台 UI 套件的平铺件与小精灵：警示斜纹带、扫描线、污垢覆盖层、旧纸纹理、琥珀/冷青指示灯。

核心职责：生成可无缝平铺的贴图（周期噪声 + 整张缩放的可平铺 CC0 源图 + 回绕绘制的划痕与纤维）
          以及带柔和光晕的指示灯精灵。
交互契约：每个函数返回最终分辨率 uint8 RGBA（直通 alpha）；平铺件在声明的轴向上首尾逐像素连续。
          扫描线与污垢层是“白/黑 + 低 alpha”的叠加层，由引擎以普通 alpha 混合盖在显示区或大面板上。
约束与禁忌：平铺件里不得出现非周期的模糊或采样；纸面亮度必须让墨色 #262019 保持 ≥7:1；
          指示灯光晕在贴图边缘必须衰减到 alpha 0，透明区 RGB 仍保持灯色（便于预乘与过滤）。
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

import ui_kit_parts as p
from ui_kit_core import (SS, Surf, bevel, blur, cover, downsample, fbm, finish, hexc, luminance, sample_tiled,
                         smoothstep, to_linear, to_srgb)


def hazard_stripe(seed=111):
    w, h = 128, 16
    s = Surf(w, h, seed, period=(0, 0, w, None))
    s.alpha[:] = 1
    s.height = bevel(np.minimum(s.yy, h - s.yy), 1.5, 0.8)
    color = p.hazard_field(s, p.HAZARD_BLACK, np.ones_like(s.alpha), period=16.0, salt=3, fade=0.3)
    p.paint(s, color, 112, wear=1.0, wear_bias=0.1)
    p.grime(s, 113, amount=0.8)
    return s.render(shadow=False)


def scanlines(seed=121):
    n = 64
    y = np.arange(n)
    profile = np.array([0.065, 0.03, 0.0, 0.016])[y % 4]
    roll = 0.012 * (0.5 + 0.5 * np.cos(2 * np.pi * y / n))
    grain = fbm(n, n, 2, seed, 2) - 0.5
    alpha = np.clip(profile[:, None] + roll[:, None] + grain * 0.035, 0, 1)
    rgba = np.dstack([np.full((n, n, 3), 255.0), alpha * 255])
    return np.clip(rgba + 0.5, 0, 255).astype(np.uint8)


def _wrapped_lines(size, count, rng, length, width, value):
    """在 size×size 画布上回绕绘制随机短线（每条线在 3×3 邻接位置各画一次以保证无缝）。"""
    img = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(img)
    for _ in range(count):
        x, y = rng.uniform(0, size, 2)
        ang = rng.normal(0.0, 0.35) + (np.pi / 2 if rng.random() < 0.25 else 0.0)
        ln = rng.uniform(*length)
        bend = rng.normal(0, ln * 0.08)
        pts = []
        for t in np.linspace(0, 1, 6):
            px = x + np.cos(ang) * ln * t - np.sin(ang) * bend * np.sin(np.pi * t)
            py = y + np.sin(ang) * ln * t + np.cos(ang) * bend * np.sin(np.pi * t)
            pts.append((px, py))
        v = int(value * rng.uniform(0.4, 1.0))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                draw.line([(a + ox, b + oy) for a, b in pts], fill=v, width=width)
    return np.asarray(img, np.float32) / 255


def grime_overlay(seed=131):
    n = 512
    N = n * SS
    rng = np.random.default_rng(seed)
    blot = fbm(N, N, 220, seed, 5)
    disp = sample_tiled("Rust009", "Displacement", N, N)
    rough = sample_tiled("MetalPlates013", "Roughness", N, N)
    clouds = smoothstep(0.42, 0.82, 0.6 * blot + 0.4 * disp)
    streaks = smoothstep(0.55, 0.85, rough) * smoothstep(0.4, 0.7, fbm(N, N, 90, seed + 3, 3))
    scratches = _wrapped_lines(N, 260, rng, (14, 90), 1, 255)
    specks = np.zeros((N, N), np.float32)
    for _ in range(900):
        x, y = rng.integers(0, N, 2)
        specks[y % N, x % N] = rng.uniform(0.3, 1.0)
    specks = np.clip(blur(specks, 1, True) * 4, 0, 1)
    alpha = clouds * 0.22 + streaks * 0.10 + scratches * 0.30 + specks * 0.35
    alpha = np.clip(alpha * (0.6 + 0.8 * fbm(N, N, 400, seed + 5, 3)), 0, 0.6)
    rgb = np.broadcast_to(hexc("#0C0A08"), (N, N, 3)).copy()
    a = downsample(alpha)
    out = np.dstack([to_srgb(downsample(rgb)), a])
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def paper(seed=141):
    n = 512
    N = n * SS
    rng = np.random.default_rng(seed)
    plaster = luminance(to_linear(sample_tiled("Plaster001", "Color", N, N)))
    plaster = (plaster - plaster.mean()) / (plaster.std() + 1e-6)
    weave = luminance(to_linear(sample_tiled("Fabric086", "Color", N, N)))
    weave = (weave - weave.mean()) / (weave.std() + 1e-6)
    clouds = fbm(N, N, 380, seed, 5) - 0.5
    grain = fbm(N, N, 3, seed + 1, 2) - 0.5
    tone = 1 + 0.035 * plaster + 0.010 * weave + 0.09 * clouds + 0.05 * grain
    base = hexc("#E2D5BB")
    col = base * tone[..., None]
    stain_field = fbm(N, N, 520, seed + 2, 4)
    fill = smoothstep(0.60, 0.66, stain_field)
    tide = np.exp(-((stain_field - 0.66) / 0.006) ** 2) * fill.clip(0.0, 1.0)
    tide += np.exp(-((stain_field - 0.661) / 0.004) ** 2)
    stain = np.clip(fill * 0.35 + tide * 0.55, 0, 1) * smoothstep(0.3, 0.6, fbm(N, N, 200, seed + 4, 3))
    col = p.lerp(col, col * hexc("#C8AE84") / base, stain * 0.55)
    fibers_dark = _wrapped_lines(N, 2600, rng, (8, 40), 1, 255)
    fibers_light = _wrapped_lines(N, 1800, rng, (6, 30), 1, 255)
    col *= (1 - 0.07 * fibers_dark + 0.05 * fibers_light)[..., None]
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    scuff = smoothstep(0.3, 0.8, fbm(N, N, 60, seed + 6, 3))
    for axis_coord, pos in ((yy, 0.37 * N), (xx, 0.62 * N)):
        dist = axis_coord - pos
        crease = np.exp(-(dist / 1.6) ** 2) * 0.06 - np.exp(-((dist - 3.0) / 2.5) ** 2) * 0.025
        col *= (1 - crease * (0.5 + scuff))[..., None]
    fox = np.zeros((N, N), np.float32)
    for _ in range(40):
        x, y = rng.uniform(0, N, 2)
        r, k = rng.uniform(2, 9), rng.uniform(0.3, 1.0)
        dx = (xx - x + N / 2) % N - N / 2
        dy = (yy - y + N / 2) % N - N / 2
        fox = np.maximum(fox, np.exp(-(dx * dx + dy * dy) / (r * r)) * k)
    col = p.lerp(col, col * hexc("#B79466") / base, fox * 0.35)
    return finish(col, np.ones((N, N), np.float32))


def led_sprite(color_hex):
    N = 16 * SS
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    xx, yy = (xx + 0.5) / SS, (yy + 0.5) / SS
    d = np.hypot(xx - 8, yy - 8)
    color = hexc(color_hex)
    hot = p.lerp(color, np.ones(3, np.float32), 0.65)
    lens = cover(d - 2.5)
    core = np.exp(-(d / 1.5) ** 2)
    halo = (0.55 * np.exp(-(d / 2.8) ** 2) + 0.22 * np.exp(-(d / 5.0) ** 2)) * smoothstep(7.9, 5.6, d)
    alpha = np.clip(np.maximum(lens, halo), 0, 1)
    rgb = p.lerp(np.broadcast_to(color, (N, N, 3)), hot, core * lens)
    glint = np.exp(-(np.hypot(xx - 7.1, yy - 7.0) / 0.55) ** 2) * lens
    rgb = p.lerp(rgb, np.ones(3, np.float32), glint * 0.8)
    return finish(rgb, alpha)
