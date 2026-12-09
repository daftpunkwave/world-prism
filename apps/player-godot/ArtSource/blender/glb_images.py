"""GLB 标量贴图的跨引擎规范化。

核心职责：将金属度/粗糙度/遮蔽使用的内嵌 JPEG 转成无损 PNG，避免 Godot 的 JPEG 解码器拒绝 Blender 可读取的打包贴图。
交互契约：export_glb 在嵌入图片后调用 normalize_scalar_images；也可用 Blender -P 本脚本 -- --all 修复既有导出资产。
约束与禁忌：只改图片与对应 bufferView，不改顶点、材质语义、许可或场景结构；像素回读误差不得超过 8 位量化误差，写入原子替换。
"""
from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

ASSETS = Path(__file__).resolve().parents[2] / "Player.Godot" / "Assets"


def scalar_image_indices(document: dict) -> set[int]:
    indices: set[int] = set()
    for material in document.get("materials", []):
        pbr = material.get("pbrMetallicRoughness", {})
        for info in (pbr.get("metallicRoughnessTexture"), material.get("occlusionTexture")):
            if info is not None:
                texture = document["textures"][info["index"]]
                if "source" in texture:
                    indices.add(texture["source"])
    return indices


def to_png(content: bytes, directory: Path) -> bytes:
    handle, input_name = tempfile.mkstemp(dir=directory, suffix=".jpg")
    output_name = input_name + ".png"
    original = None
    checked = None
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(content)
        original = bpy.data.images.load(input_name, check_existing=False)
        original.colorspace_settings.name = "Non-Color"
        before = np.empty(len(original.pixels), dtype=np.float32)
        original.pixels.foreach_get(before)
        original.filepath_raw = output_name
        original.file_format = "PNG"
        original.save()
        checked = bpy.data.images.load(output_name, check_existing=False)
        checked.colorspace_settings.name = "Non-Color"
        after = np.empty(len(checked.pixels), dtype=np.float32)
        checked.pixels.foreach_get(after)
        if before.shape != after.shape or not np.allclose(before, after, atol=1.1 / 255, rtol=0):
            raise ValueError("scalar image normalization changed decoded pixel values")
        result = Path(output_name).read_bytes()
        if not result.startswith(bytes.fromhex("89504e470d0a1a0a")):
            raise ValueError("normalized image is not PNG")
        return result
    finally:
        if checked is not None:
            bpy.data.images.remove(checked)
        if original is not None:
            bpy.data.images.remove(original)
        Path(input_name).unlink(missing_ok=True)
        Path(output_name).unlink(missing_ok=True)


def normalize_scalar_images(path: Path) -> int:
    path = path.resolve()
    if not path.is_relative_to(ASSETS.resolve()) or path.suffix != ".glb":
        raise ValueError("only native runtime GLB assets may be normalized")
    source = path.read_bytes()
    magic, version, total = struct.unpack_from("<III", source)
    if magic != 0x46546C67 or version != 2 or total != len(source):
        raise ValueError("invalid GLB header")
    json_size, json_kind = struct.unpack_from("<II", source, 12)
    if json_kind != 0x4E4F534A:
        raise ValueError("GLB JSON chunk is missing")
    document = json.loads(source[20:20 + json_size])
    binary_start = 20 + json_size
    binary_size, binary_kind = struct.unpack_from("<II", source, binary_start)
    if binary_kind != 0x004E4942 or len(document.get("buffers", [])) != 1:
        raise ValueError("only a single embedded GLB buffer is supported")
    binary = bytearray(source[binary_start + 8:binary_start + 8 + binary_size])
    converted = 0
    for index in sorted(scalar_image_indices(document)):
        image = document["images"][index]
        if image.get("mimeType") != "image/jpeg" or "bufferView" not in image:
            continue
        view = document["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        png = to_png(bytes(binary[start:start + view["byteLength"]]), path.parent)
        binary.extend(b"\0" * ((-len(binary)) % 4))
        image["bufferView"] = len(document["bufferViews"])
        image["mimeType"] = "image/png"
        document["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(png)})
        binary.extend(png)
        converted += 1
    if converted == 0:
        return 0
    document["buffers"][0]["byteLength"] = len(binary)
    encoded = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    encoded += b" " * ((-len(encoded)) % 4)
    binary.extend(b"\0" * ((-len(binary)) % 4))
    result = struct.pack("<III", magic, version, 28 + len(encoded) + len(binary))
    result += struct.pack("<II", len(encoded), json_kind) + encoded
    result += struct.pack("<II", len(binary), binary_kind) + binary
    handle, staging = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(result)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(staging, path)
    finally:
        Path(staging).unlink(missing_ok=True)
    return converted


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    paths = sorted(ASSETS.rglob("*.glb")) if arguments == ["--all"] else [Path(value) for value in arguments]
    if not paths:
        raise SystemExit("use --all or explicit native GLB paths")
    changed = [(str(path.relative_to(ASSETS)), normalize_scalar_images(path)) for path in paths]
    changed = [(path, count) for path, count in changed if count]
    print(json.dumps({"normalizedFiles": changed, "convertedImages": sum(count for _, count in changed)}, indent=2))
