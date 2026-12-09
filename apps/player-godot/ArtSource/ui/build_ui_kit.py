"""生成“霜港调度台 · 废土未来”界面贴图套件与九宫格切片规格。

核心职责：按固定清单调用各配方，输出 Player.Godot/Assets/ui/kit/*.png（直通 alpha RGBA）与 ui-kit.json
          （尺寸、九宫格边距、1080p 下的内容边距、拉伸方式、用途、对比度实测），并生成预览联系表与 1080p 模拟合成图。
交互契约：用法 `python ArtSource/ui/build_ui_kit.py`；文件名与切片边距是引擎侧约定，改名或改边距须同步引擎；
          贴图以 1 像素 = 1080p 下 1 屏幕像素设计；同一版本脚本重复运行输出逐字节相同。
约束与禁忌：材质只来自 ArtSource/downloads/ambientcg 下已登记的 CC0 源图，不使用生成式图像；
          面板框中心 alpha 必须为 0；对比度不达标时直接报错退出而不是写出贴图；套件总体积须小于 6 MB。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ui_kit_recipes as r  # noqa: E402；脚本先设置导入目录，再加载构建模块
import ui_kit_tiles as t  # noqa: E402；脚本先设置导入目录，再加载构建模块
from ui_kit_core import ROOT, contrast, save_png, to_linear  # noqa: E402；脚本先设置导入目录，再加载构建模块

KIT_DIR = ROOT / "Player.Godot" / "Assets" / "ui" / "kit"
PREVIEW = ROOT / "ArtSource" / "work" / "previews" / "ui-kit-sheet.png"
TEXT_LIGHT, INK_DARK, PAPER_INK = "#ECEFF0", "#1C1308", "#262019"
FAILURES: list[str] = []
SOURCES = ["PaintedMetal006", "MetalPlates013", "CorrugatedSteel005", "Metal064", "Metal035", "Rust009",
           "Plaster001", "Fabric086"]


def nine(id_, make, content, use, stretch="stretch", center=True, probe=None):
    return dict(id=id_, make=make, kind="nine-slice", content=content, use=use, stretch=stretch,
                drawCenter=center, probe=probe)


def flat(id_, make, kind, use, probe=None):
    return dict(id=id_, make=make, kind=kind, content=None, use=use, stretch=None, drawCenter=True, probe=probe)


# probe = (x0, y0, x1, y1, 墨色, 最低对比度或 None)：在内容区实测底色亮度并与文字色计算对比度。
KIT = [
    nine("panel-frame", lambda: r.panel_frame(False), (24, 24, 24, 24),
         "主面板钢框：中心全透明，叠在引擎绘制的模糊烟玻璃底板之上；四角沉头螺丝与加强角片。", "tile_fit", False),
    nine("panel-frame-raised", lambda: r.panel_frame(True), (28, 46, 28, 28),
         "加重型面板钢框：顶部 30px 标题唇板可放标题文字，右上两颗琥珀指示灯；中心全透明。", "tile_fit", False),
    nine("panel-header", r.panel_header, (72, 10, 30, 10),
         "横向标题条：左端模板喷涂警示斜纹块，两端螺丝；标题文字放在斜纹块右侧。", "tile_fit",
         probe=(72, 12, 228, 36, TEXT_LIGHT, 7.0)),
    nine("display-inset", r.display_inset, (12, 12, 12, 12),
         "内嵌显示屏框：凹陷暗玻璃、内阴影与细扫描线，放读数、日志与输入类内容；不透明。", "tile_fit",
         probe=(20, 20, 108, 108, TEXT_LIGHT, 7.0)),
    nine("button-normal", lambda: r.button("steel", "normal"), (16, 8, 16, 8),
         "普通按钮常态：钢压板凸起倒角，坐在深色壳槽里。", probe=(18, 16, 78, 32, TEXT_LIGHT, 7.0)),
    nine("button-hover", lambda: r.button("steel", "hover", 42), (16, 8, 16, 8),
         "普通按钮悬停：压板与壳槽之间的缝透出琥珀背光。", probe=(18, 16, 78, 32, TEXT_LIGHT, 7.0)),
    nine("button-pressed", lambda: r.button("steel", "pressed", 43), (16, 9, 16, 7),
         "普通按钮按下：压板下沉、倒角反向、面色压暗（内容建议下移 1px）。", probe=(18, 16, 78, 32, TEXT_LIGHT, 7.0)),
    nine("button-disabled", lambda: r.button("steel", "disabled", 44), (16, 8, 16, 8),
         "普通按钮禁用：去色、低起伏、哑光。", probe=(18, 16, 78, 32, TEXT_LIGHT, None)),
    nine("button-primary-normal", lambda: r.button("primary", "normal", 45), (16, 8, 16, 8),
         "主操作按钮常态：琥珀搪瓷压板，边缘崩漆；文字用深墨 #1C1308。", probe=(18, 16, 78, 32, INK_DARK, 4.5)),
    nine("button-primary-hover", lambda: r.button("primary", "hover", 46), (16, 8, 16, 8),
         "主操作按钮悬停：搪瓷提亮并带背光缝微光。", probe=(18, 16, 78, 32, INK_DARK, 4.5)),
    nine("button-primary-pressed", lambda: r.button("primary", "pressed", 47), (16, 9, 16, 7),
         "主操作按钮按下：压板下沉、搪瓷压暗。", probe=(18, 16, 78, 32, INK_DARK, 4.5)),
    nine("button-danger-normal", lambda: r.button("danger", "normal", 48), (24, 8, 24, 8),
         "危险操作按钮常态：旧红丹漆压板，两端警示斜纹（位于切片边距内）。", probe=(24, 16, 72, 32, TEXT_LIGHT, 7.0)),
    nine("button-danger-hover", lambda: r.button("danger", "hover", 49), (24, 8, 24, 8),
         "危险操作按钮悬停：背光缝透出橙色光。", probe=(24, 16, 72, 32, TEXT_LIGHT, 7.0)),
    nine("icon-plate", lambda: r.icon_plate("normal"), (14, 14, 14, 14),
         "图标按钮底座常态：方形凹槽钢座，四角小铆钉；图标放在凹槽内（建议 ≤36px）。",
         probe=(18, 18, 46, 46, TEXT_LIGHT, 7.0)),
    nine("icon-plate-hover", lambda: r.icon_plate("hover", 62), (14, 14, 14, 14),
         "图标按钮底座悬停：凹槽底缘一圈琥珀背光。", probe=(18, 18, 46, 46, TEXT_LIGHT, 7.0)),
    nine("icon-plate-pressed", lambda: r.icon_plate("pressed", 63), (14, 15, 14, 13),
         "图标按钮底座按下：凹槽更深更暗，背光减弱。", probe=(18, 18, 46, 46, TEXT_LIGHT, 7.0)),
    nine("tab-normal", lambda: r.tab(False), (14, 8, 14, 10),
         "页签常态：上沿切角钢片，底部灯槽熄灭；页签底边与面板相接。", probe=(16, 10, 96, 30, TEXT_LIGHT, 7.0)),
    nine("tab-selected", lambda: r.tab(True, 72), (14, 8, 14, 10),
         "页签选中：面色提亮，底部琥珀灯条点亮。", probe=(16, 10, 96, 30, TEXT_LIGHT, 7.0)),
    nine("chip", r.chip, (15, 3, 8, 3),
         "小标签牌：中性灰，左端穿孔；用 modulate 染色（深色染色配浅字，浅色染色配深字）。"),
    nine("input-field", lambda: r.input_field(False), (12, 8, 12, 8),
         "输入框常态：凹陷暗色字段，钢边框。", "tile_fit", probe=(12, 10, 116, 30, TEXT_LIGHT, 7.0)),
    nine("input-field-focus", lambda: r.input_field(True, 92), (12, 8, 12, 8),
         "输入框聚焦：内缘一圈琥珀灯边。", "tile_fit", probe=(14, 12, 114, 28, TEXT_LIGHT, 7.0)),
    flat("hazard-stripe", t.hazard_stripe, "tile-x",
         "警示斜纹带：横向无缝平铺（琥珀/黑 45° 斜纹，带磨损），用于危险区分隔条，克制使用。"),
    flat("scanlines", t.scanlines, "tile",
         "扫描线叠加层：白色低 alpha，双向无缝；以普通 alpha 混合平铺在显示区之上。"),
    flat("grime-overlay", t.grime_overlay, "tile",
         "污垢划痕叠加层：黑色带 alpha，双向无缝；以 30–60% 不透明度平铺在大面板上增加质感。"),
    flat("corner-bracket", r.corner_bracket, "sprite",
         "装饰角码（左上朝向，引擎镜像得到其余三角）：L 形钢角片带螺丝与对称接触暗影。"),
    flat("led-amber", lambda: t.led_sprite("#E6A651"), "sprite", "琥珀指示灯：16×16 发光点与柔和光晕（直通 alpha）。"),
    flat("led-cyan", lambda: t.led_sprite("#7FE8FF"), "sprite", "冷青指示灯：16×16 发光点与柔和光晕，少量使用。"),
    flat("paper-texture", t.paper, "tile",
         "旧纸纹理：暖色纸纤维、水渍、折痕与霉点，双向无缝；用于契约/档案纸面层，墨色 #262019。",
         probe=(0, 0, 512, 512, PAPER_INK, 7.0)),
]


def lum_of(rgba, box):
    x0, y0, x1, y1 = box
    region = to_linear(rgba[y0:y1, x0:x1, :3].astype(np.float32) / 255)
    return region[..., 0] * 0.2126 + region[..., 1] * 0.7152 + region[..., 2] * 0.0722


def measure(entry, rgba):
    x0, y0, x1, y1, ink, minimum = entry["probe"]
    lum = lum_of(rgba, (x0, y0, x1, y1))
    ink_l = float(lum_of(np.array([[[int(ink[i:i + 2], 16) for i in (1, 3, 5)] + [255]]], np.uint8), (0, 0, 1, 1))[0, 0])
    worst = float(np.percentile(lum, 98 if ink_l > 0.5 else 0.5))
    ratio = round(contrast(worst, ink_l), 2)
    if minimum is not None and ratio < minimum:
        FAILURES.append(f"{entry['id']}: 对比度 {ratio} 低于 {minimum}（墨色 {ink}）")
    return {"ink": ink, "ratio": ratio, "minimum": minimum, "region": [x0, y0, x1, y1]}


def margins(v):
    return None if v is None else dict(zip(("left", "top", "right", "bottom"), (int(x) for x in v)))


def check_center(entry, rgba, sl):
    left_border, top_border, right_border, bottom_border = sl
    h, w = rgba.shape[:2]
    if not entry["drawCenter"] and rgba[top_border:h - bottom_border, left_border:w - right_border, 3].max() != 0:
        raise SystemExit(f"{entry['id']}: 九宫格中心不是完全透明")


def main() -> int:
    KIT_DIR.mkdir(parents=True, exist_ok=True)
    textures, images, total = [], {}, 0
    for entry in KIT:
        result = entry["make"]()
        rgba, meta = result if isinstance(result, tuple) else (result, {})
        sl = meta.pop("slice", None) if meta else None
        h, w = rgba.shape[:2]
        if sl is not None:
            check_center(entry, rgba, sl)
        path = KIT_DIR / f"{entry['id']}.png"
        save_png(rgba, path)
        size = path.stat().st_size
        total += size
        images[entry["id"]] = (rgba, sl, entry)
        item = {
            "id": entry["id"], "file": path.name, "size": {"width": w, "height": h},
            "kind": entry["kind"],
            "sliceMargins": margins(sl), "contentMargins": margins(entry["content"]),
            "axisStretch": None if sl is None else {"horizontal": entry["stretch"], "vertical": entry["stretch"]},
            "drawCenter": entry["drawCenter"], "use": entry["use"], "bytes": size,
        }
        if entry["kind"] == "tile-x":
            item["tileAxes"] = ["x"]
        elif entry["kind"] == "tile":
            item["tileAxes"] = ["x", "y"]
        item.update(meta)
        if entry["probe"]:
            item["contrast"] = measure(entry, rgba)
        textures.append(item)
        print(f"{path.name:32s} {w}x{h}  slice={sl}  {size / 1024:.1f} KiB")
    if FAILURES:
        raise SystemExit("\n".join(FAILURES))
    if total > 6 * 1024 * 1024:
        raise SystemExit(f"套件体积 {total / 1048576:.2f} MB 超过 6 MB")
    spec = {
        "schemaVersion": 1,
        "kit": "frost-harbor-dispatch",
        "generator": "ArtSource/ui/build_ui_kit.py",
        "referenceResolution": {"width": 1920, "height": 1080},
        "pixelScale": "1 texture px = 1 screen px at 1080p; margins and content margins are in those pixels",
        "alpha": "straight",
        "stretchModes": "Godot StyleBoxTexture axis_stretch: stretch | tile | tile_fit",
        "palette": {"textLight": TEXT_LIGHT, "inkOnAmber": INK_DARK, "inkOnPaper": PAPER_INK,
                    "amber": "#E6A651", "cyan": "#7FE8FF"},
        "license": "original work derived from ambientCG CC0 1.0 sources",
        "sources": [f"https://ambientcg.com/view?id={s}" for s in SOURCES],
        "totalBytes": total,
        "textures": textures,
    }
    (KIT_DIR / "ui-kit.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                         newline="\n")
    print(f"total {total / 1048576:.2f} MB")
    import ui_kit_preview  # noqa: E402；脚本先设置导入目录，再加载构建模块
    ui_kit_preview.build(images, PREVIEW)
    print(f"preview {PREVIEW}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
