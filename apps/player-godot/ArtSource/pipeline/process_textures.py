"""把已下载的 CC0 PBR 贴图整理为引擎材质库的规范命名与通道。

核心职责：读取 sources.json 与下载缓存，把 ambientCG 的 Color/NormalGL/Roughness/AmbientOcclusion/Metalness
          转为 <assetId>_<BC|N|R|AO|M>_<res>.png，并写出材质库来源清单 textures.license.json。
交互契约：输入为 ArtSource/downloads/ambientcg/<sourceId>/；输出到 Player.Godot/Assets/materials/textures/<assetId>/。
约束与禁忌：只做格式转换与重命名，不改变像素内容的语义；法线保持 OpenGL（+Y）约定；只处理清单中声明的条目；
          条目可用 skipChannels 跳过某些通道（如金属度由材质绑定决定时不导出 Metalness）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

PIPELINE_DIR = Path(__file__).resolve().parent
ART_SOURCE_DIR = PIPELINE_DIR.parent
DOWNLOAD_DIR = ART_SOURCE_DIR / "downloads" / "ambientcg"
TEXTURE_DIR = ART_SOURCE_DIR.parent / "Player.Godot" / "Assets" / "materials" / "textures"
CHANNELS = {
    "Color": ("BC", "RGB"),
    "NormalGL": ("N", "RGB"),
    "Roughness": ("R", "L"),
    "AmbientOcclusion": ("AO", "L"),
    "Metalness": ("M", "L"),
}


def main() -> int:
    manifest = json.loads((PIPELINE_DIR / "sources.json").read_text(encoding="utf-8"))
    ledger = []
    for entry in manifest["textures"]:
        source_dir = DOWNLOAD_DIR / entry["sourceId"]
        resolution = entry["resolution"].lower()
        target_dir = TEXTURE_DIR / entry["assetId"]
        target_dir.mkdir(parents=True, exist_ok=True)
        produced = []
        for suffix, (channel, mode) in CHANNELS.items():
            if suffix in entry.get("skipChannels", []):
                continue
            candidates = sorted(source_dir.glob(f"{entry['sourceId']}_{entry['resolution']}-JPG_{suffix}.jpg"))
            if not candidates:
                continue
            output = target_dir / f"{entry['assetId']}_{channel}_{resolution}.png"
            if not output.exists():
                Image.open(candidates[0]).convert(mode).save(output, optimize=True)
            produced.append(output.name)
        if not produced:
            print(f"missing source for {entry['assetId']}")
            return 1
        ledger.append({
            "assetId": entry["assetId"],
            "source": f"https://ambientcg.com/a/{entry['sourceId']}",
            "sourceId": entry["sourceId"],
            "license": manifest["licenses"][entry["license"]]["name"],
            "licenseEvidence": manifest["licenses"][entry["license"]]["evidence"],
            "files": produced,
        })
        print("ok", entry["assetId"], produced)
    (TEXTURE_DIR / "textures.license.json").write_text(json.dumps({"schemaVersion": 1, "textures": ledger}, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
