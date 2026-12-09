"""霜港调度台 UI 套件的预览：贴图联系表 + 1080p 一比一模拟合成（面板、标题条、页签、显示屏、输入框、标签牌、按钮）。

核心职责：用与引擎 StyleBoxTexture 相同的九宫格规则（拉伸 / 平铺适配）把套件拼成一张可评审的界面样张，
          玻璃底板按引擎 glass_panel 着色器的思路近似（背后画面模糊、去饱和、叠冷烟色）。
交互契约：build(images, path) 由 build_ui_kit.py 调用；images 为 {id: (rgba, slice, entry)}；只写出预览 PNG。
约束与禁忌：预览只用于评审，不进入游戏资源目录；文字只用工程内已登记的 OFL 字体；不修改套件像素。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ui_kit_core import ROOT, fbm

FONT_DIR = ROOT / "Player.Godot" / "Assets" / "ui" / "fonts"
TEXT = (236, 239, 240)
DIM = (140, 148, 150)
AMBER = (230, 166, 81)
INK = (28, 19, 8)
PAPER_INK = (38, 32, 25)


@lru_cache(maxsize=None)
def font(kind, size, weight=400):
    f = ImageFont.truetype(str(FONT_DIR / f"ui.font.{kind}.ttf"), size)
    if kind != "mono":
        f.set_variation_by_axes([weight])
    return f


def _fit(piece: Image.Image, w, h, mode):
    if piece.width == 0 or piece.height == 0 or w <= 0 or h <= 0:
        return None
    if mode == "stretch" or (piece.width == w and piece.height == h):
        return piece.resize((w, h), Image.BILINEAR)
    nx = max(1, round(w / piece.width)) if piece.width != w else 1
    ny = max(1, round(h / piece.height)) if piece.height != h else 1
    tile = piece.resize((max(1, round(w / nx)), max(1, round(h / ny))), Image.BILINEAR)
    out = Image.new("RGBA", (w, h))
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            out.paste(tile, (ix * tile.width, iy * tile.height))
    return out


def nine(tex: Image.Image, sl, w, h, mode="stretch", center=True):
    """按九宫格切片把 tex 铺到 w×h（角块原样，边条与中心按 mode 拉伸或平铺适配）。"""
    left_border, top_border, right_border, bottom_border = sl
    sx = [0, left_border, tex.width - right_border, tex.width]
    sy = [0, top_border, tex.height - bottom_border, tex.height]
    dx = [0, left_border, w - right_border, w]
    dy = [0, top_border, h - bottom_border, h]
    out = Image.new("RGBA", (w, h))
    for i in range(3):
        for j in range(3):
            if i == 1 and j == 1 and not center:
                continue
            piece = tex.crop((sx[j], sy[i], sx[j + 1], sy[i + 1]))
            fitted = _fit(piece, dx[j + 1] - dx[j], dy[i + 1] - dy[i], mode)
            if fitted is not None:
                out.paste(fitted, (dx[j], dy[i]))
    return out


def tiled(tex: Image.Image, w, h):
    out = Image.new("RGBA", (w, h))
    for y in range(0, h, tex.height):
        for x in range(0, w, tex.width):
            out.paste(tex, (x, y))
    return out


def backdrop(w, h):
    """冻港夜景的抽象背景：冷色天光渐变、雪地反光与几盏钠灯光斑。"""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = yy / h
    sky = np.array([24, 32, 40], np.float32) * (1 - t)[..., None] + np.array([46, 52, 56], np.float32) * t[..., None]
    n = fbm(h // 4, w // 4, 60, 7, 4)
    n = np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR), np.float32) / 255
    img = sky * (0.8 + 0.4 * n)[..., None]
    for cx, cy, r, col in ((420, 760, 90, (230, 166, 81)), (1500, 640, 70, (230, 166, 81)),
                           (980, 300, 140, (127, 200, 220)), (1750, 900, 120, (230, 150, 70)),
                           (180, 260, 110, (90, 120, 140))):
        g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))
        img += np.array(col, np.float32) * g[..., None] * 0.55
    ridge = (h * 0.72 + 40 * np.sin(xx / 210) + 25 * np.sin(xx / 77)) < yy
    img = np.where(ridge[..., None], img * 0.55 + np.array([30, 34, 38], np.float32), img)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def glass(canvas: Image.Image, box, density=0.72, smoke=(13, 17, 21)):
    """近似引擎玻璃底板：背后画面强模糊、去饱和，再按浓度叠冷烟色，上沿微亮、下沿压暗。"""
    x0, y0, x1, y1 = box
    region = canvas.crop(box).convert("RGB").filter(ImageFilter.GaussianBlur(22))
    a = np.asarray(region, np.float32)
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    a = lum[..., None] + (a - lum[..., None]) * 0.42
    a = a * (1 - density) + np.array(smoke, np.float32) * density
    v = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None, None]
    a = a + 9 * np.clip(1 - v / 0.45, 0, 1) - a * 0.12 * np.clip((v - 0.55) / 0.45, 0, 1)
    canvas.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (x0, y0))


def modulate(img: Image.Image, rgb):
    a = np.asarray(img, np.float32)
    a[..., :3] *= np.array(rgb, np.float32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def with_opacity(img: Image.Image, k):
    a = np.asarray(img, np.float32).copy()
    a[..., 3] *= k
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def centered(draw, box, text, fnt, fill, dy=0):
    x0, y0, x1, y1 = box
    text_left, text_top, text_right, text_bottom = draw.textbbox((0, 0), text, font=fnt)
    draw.text((x0 + (x1 - x0 - (text_right - text_left)) / 2 - text_left,
               y0 + (y1 - y0 - (text_bottom - text_top)) / 2 - text_top + dy), text, font=fnt, fill=fill)


class Kit:
    def __init__(self, images):
        self.tex = {k: Image.fromarray(v[0], "RGBA") for k, v in images.items()}
        self.sl = {k: v[1] for k, v in images.items()}
        self.mode = {k: (v[2]["stretch"] or "stretch") for k, v in images.items()}
        self.center = {k: v[2]["drawCenter"] for k, v in images.items()}

    def draw(self, canvas, key, x, y, w, h, tint=None):
        img = nine(self.tex[key], self.sl[key], w, h, self.mode[key], self.center[key])
        if tint:
            img = modulate(img, tint)
        canvas.alpha_composite(img, (x, y))

    def sprite(self, canvas, key, x, y, flip_x=False, flip_y=False):
        img = self.tex[key]
        if flip_x:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        if flip_y:
            img = img.transpose(Image.FLIP_TOP_BOTTOM)
        canvas.alpha_composite(img, (x, y))


def icon_glyph(draw, cx, cy, kind):
    if kind == "anchor":
        draw.ellipse((cx - 3, cy - 13, cx + 3, cy - 7), outline=TEXT, width=2)
        draw.line((cx, cy - 7, cx, cy + 11), fill=TEXT, width=2)
        draw.line((cx - 7, cy - 3, cx + 7, cy - 3), fill=TEXT, width=2)
        draw.arc((cx - 11, cy - 3, cx + 11, cy + 13), 20, 160, fill=TEXT, width=2)
    else:
        draw.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), outline=TEXT, width=2)
        draw.line((cx, cy - 13, cx, cy + 13), fill=TEXT, width=2)
        draw.line((cx - 13, cy, cx + 13, cy), fill=TEXT, width=2)


def mock(kit: Kit) -> Image.Image:
    W, H = 1920, 1080
    canvas = backdrop(W, H)
    d = ImageDraw.Draw(canvas)
    sans = lambda s, w=500: font("sans-sc", s, w)  # noqa: E731；局部参数化采样，不引入全局状态
    mono = font("mono", 16)

    x, y, w, h = 340, 130, 860, 740
    glass(canvas, (x + 4, y + 4, x + w - 4, y + h - 4))
    canvas.alpha_composite(with_opacity(tiled(kit.tex["grime-overlay"], w - 8, h - 8), 0.45), (x + 4, y + 4))
    kit.draw(canvas, "panel-frame-raised", x, y, w, h)
    d.text((x + 44, y + 6), "霜港调度台 · 泊位调度", font=sans(17, 600), fill=TEXT)
    cx, cy, cw = x + 28, y + 46, w - 56
    kit.draw(canvas, "panel-header", cx, cy, cw, 48)
    d.text((cx + 72, cy + 10), "07 号泊位 · 冷链转运", font=sans(20, 600), fill=TEXT)
    kit.sprite(canvas, "led-amber", cx + cw - 52, cy + 16)
    kit.sprite(canvas, "led-cyan", cx + cw - 36, cy + 16)
    for i, (label, sel) in enumerate((("概览", True), ("货单", False), ("航道", False))):
        tx = cx + i * 134
        kit.draw(canvas, "tab-selected" if sel else "tab-normal", tx, cy + 60, 130, 40)
        centered(d, (tx, cy + 60, tx + 130, cy + 96), label, sans(16, 500), TEXT if sel else DIM)
    dx, dy, dw, dh = cx, cy + 104, cw, 230
    kit.draw(canvas, "display-inset", dx, dy, dw, dh)
    rows = [("泊位温度", "-31.4 °C", AMBER), ("东北风", "14 m/s  阵风 19", TEXT), ("冷链负载", "72 %  ███████░░░", TEXT),
            ("破冰船", "距港 3.2 海里 · 预计 41 分钟", TEXT), ("警报", "3 号吊臂液压压力偏低", AMBER)]
    for i, (k, v, col) in enumerate(rows):
        d.text((dx + 20, dy + 18 + i * 38), k, font=sans(16, 400), fill=DIM)
        tx = dx + 150
        for ch in v:
            f = mono if ord(ch) < 0x2E80 and ch != "·" else sans(16, 500)
            d.text((tx, dy + 18 + i * 38 + (1 if f is mono else 0)), ch, font=f, fill=col)
            tx += f.getlength(ch)
    canvas.alpha_composite(tiled(kit.tex["scanlines"], dw - 16, dh - 16), (dx + 8, dy + 8))
    kit.sprite(canvas, "corner-bracket", dx - 6, dy - 6)
    kit.sprite(canvas, "corner-bracket", dx + dw - 26, dy - 6, flip_x=True)
    kit.sprite(canvas, "corner-bracket", dx - 6, dy + dh - 26, flip_y=True)
    kit.sprite(canvas, "corner-bracket", dx + dw - 26, dy + dh - 26, flip_x=True, flip_y=True)
    iy = dy + dh + 18
    kit.draw(canvas, "input-field-focus", cx, iy, 460, 40)
    d.text((cx + 12, iy + 9), "输入调度指令…", font=sans(16, 400), fill=DIM)
    d.line((cx + 130, iy + 10, cx + 130, iy + 30), fill=AMBER, width=2)
    kit.draw(canvas, "chip", cx + 476, iy + 8, 76, 24, tint=(0.62, 0.46, 0.24))
    d.text((cx + 492, iy + 10), "冷链", font=sans(13, 600), fill=TEXT)
    kit.draw(canvas, "chip", cx + 560, iy + 8, 84, 24, tint=(0.34, 0.50, 0.56))
    d.text((cx + 576, iy + 10), "优先 2", font=sans(13, 600), fill=TEXT)
    kit.draw(canvas, "chip", cx + 652, iy + 8, 90, 24, tint=(0.95, 0.93, 0.88))
    d.text((cx + 668, iy + 10), "已签收", font=sans(13, 600), fill=INK)
    canvas.alpha_composite(tiled(kit.tex["hazard-stripe"], cw, 16), (cx, iy + 58))
    by = iy + 92
    for key, label, bw, ink in (("button-normal", "取消", 150, TEXT), ("button-primary-normal", "确认调度", 190, INK),
                                ("button-danger-normal", "紧急停泊", 190, TEXT)):
        kit.draw(canvas, key, cx, by, bw, 48)
        centered(d, (cx, by, cx + bw, by + 48), label, sans(18, 600), ink)
        cx += bw + 12
    for key, glyph in (("icon-plate", "anchor"), ("icon-plate-hover", "cross")):
        kit.draw(canvas, key, cx, by, 48, 48)
        icon_glyph(d, cx + 24, by + 24, glyph)
        cx += 56
    cx = x + 28
    sy = by + 66
    d.text((cx, sy), "状态样本", font=sans(14, 500), fill=DIM)
    sy += 24
    for key, label, ink in (("button-hover", "悬停", TEXT), ("button-pressed", "按下", TEXT),
                            ("button-disabled", "禁用", (120, 126, 128)), ("button-primary-hover", "主·悬停", INK),
                            ("button-primary-pressed", "主·按下", INK), ("button-danger-hover", "危险·悬停", TEXT)):
        kit.draw(canvas, key, cx, sy, 126, 44)
        centered(d, (cx, sy, cx + 126, sy + 44), label, sans(16, 600), ink, dy=1 if "pressed" in key else 0)
        cx += 134
    cx = x + 28
    sy += 58
    kit.draw(canvas, "icon-plate-pressed", cx, sy, 48, 48)
    icon_glyph(d, cx + 24, sy + 25, "anchor")
    kit.draw(canvas, "input-field", cx + 64, sy + 4, 300, 40)
    d.text((cx + 76, sy + 13), "泊位编号 07", font=sans(16, 400), fill=TEXT)
    kit.draw(canvas, "tab-normal", cx + 380, sy + 4, 130, 40)
    centered(d, (cx + 380, sy + 4, cx + 510, sy + 40), "日志", sans(16, 500), DIM)

    px, py, pw, ph = 1250, 130, 520, 560
    shadow = Image.new("RGBA", (pw + 60, ph + 60), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle((30, 36, pw + 30, ph + 36), fill=(0, 0, 0, 150))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(14)), (px - 30, py - 30))
    canvas.alpha_composite(tiled(kit.tex["paper-texture"], pw, ph), (px, py))
    d.rectangle((px, py, px + pw - 1, py + ph - 1), outline=(120, 104, 80), width=1)
    serif = lambda s, w=500: font("serif-sc", s, w)  # noqa: E731；局部参数化采样，不引入全局状态
    d.text((px + 36, py + 34), "运输契约 · 第 17 号", font=serif(28, 700), fill=PAPER_INK)
    d.line((px + 36, py + 82, px + pw - 36, py + 82), fill=PAPER_INK, width=1)
    body = ["立约双方：霜港调度台与北堤冷链队。", "甲方于封冻期内提供七号泊位、", "破冰引航与夜间钠灯照明；",
            "乙方按期交付冷藏燃料三十桶，", "如遇冰压封航，顺延不计违约。", "", "交付期限：封冻后第十二日日落前",
            "见证人：港务记录员", "", "甲方签章 ____________", "乙方签章 ____________"]
    for i, line in enumerate(body):
        d.text((px + 36, py + 104 + i * 36), line, font=serif(19, 500), fill=PAPER_INK)

    fx, fy, fw, fh = 1250, 730, 520, 240
    glass(canvas, (fx + 4, fy + 4, fx + fw - 4, fy + fh - 4))
    kit.draw(canvas, "panel-frame", fx, fy, fw, fh)
    d.text((fx + 26, fy + 24), "航道状态", font=sans(20, 600), fill=TEXT)
    for i, (txt, led) in enumerate((("北航道 · 通行", "led-cyan"), ("东堤闸门 · 检修中", "led-amber"),
                                    ("破冰船 · 待命", "led-amber"))):
        kit.sprite(canvas, led, fx + 26, fy + 70 + i * 34)
        d.text((fx + 50, fy + 66 + i * 34), txt, font=sans(17, 400), fill=TEXT)
    return canvas


def contact_sheet(kit: Kit, images, width=1920):
    label = font("sans-sc", 14, 500)
    cells = []
    for key, (rgba, sl, _entry) in images.items():
        h, w = rgba.shape[:2]
        scale = 4 if max(w, h) <= 32 else (2 if max(w, h) <= 256 else 0.5)
        img = Image.fromarray(rgba, "RGBA")
        img = img.resize((int(w * scale), int(h * scale)), Image.NEAREST if scale > 1 else Image.LANCZOS)
        cells.append((key, img, f"{key}  {w}×{h}" + (f"  slice {sl[0]}/{sl[1]}/{sl[2]}/{sl[3]}" if sl else "")))
    x, y, row_h, pad = 24, 64, 0, 24
    placed = []
    for key, img, text in cells:
        cw = max(img.width, int(label.getlength(text)))
        if x + cw > width - pad:
            x, y, row_h = 24, y + row_h + pad, 0
        placed.append((key, img, text, x, y))
        x += cw + pad
        row_h = max(row_h, img.height + 24)
    sheet = Image.new("RGBA", (width, y + row_h + pad), (17, 19, 21, 255))
    d = ImageDraw.Draw(sheet)
    d.text((24, 20), "霜港调度台 UI 套件 · 联系表（小件放大 2×/4× 最近邻，512 平铺件缩小 0.5×）", font=font("sans-sc", 20, 600),
           fill=TEXT)
    for key, img, text, px, py in placed:
        if key in ("grime-overlay", "scanlines"):
            d.rectangle((px, py, px + img.width - 1, py + img.height - 1), fill=(92, 96, 92, 255))
        sheet.alpha_composite(img, (px, py))
        d.text((px, py + img.height + 4), text, font=label, fill=DIM)
    return sheet


def build(images, path: Path):
    kit = Kit(images)
    sheet = contact_sheet(kit, images)
    composite = mock(kit)
    title_h = 48
    out = Image.new("RGBA", (1920, sheet.height + title_h + 1080), (17, 19, 21, 255))
    out.alpha_composite(sheet, (0, 0))
    ImageDraw.Draw(out).text((24, sheet.height + 12), "1080p 一比一模拟合成", font=font("sans-sc", 20, 600), fill=TEXT)
    out.alpha_composite(composite, (0, sheet.height + title_h))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.convert("RGB").save(path, optimize=True)
    composite.convert("RGB").save(path.with_name("ui-kit-mock-1080p.png"), optimize=True)
