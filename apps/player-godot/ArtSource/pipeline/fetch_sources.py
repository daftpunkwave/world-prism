"""按来源清单下载 CC0 贴图、CC0 模型与 OFL 字体到美术源缓存目录。

核心职责：读取 sources.json，逐项从 ambientCG、Poly Haven 与字体仓库取回原始文件，并写出带校验和的获取记录。
交互契约：输入为同目录的 sources.json；输出到 ArtSource/downloads/<provider>/<sourceId>/ 与 downloads/fetch-record.json。
约束与禁忌：只使用标准库；只访问清单声明的来源；不修改原始文件，不向游戏资源目录写入任何内容。
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
ART_SOURCE_DIR = PIPELINE_DIR.parent
DOWNLOAD_DIR = ART_SOURCE_DIR / "downloads"


def require_https(url: str) -> None:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None:
        raise ValueError("asset downloads require HTTPS without credentials")


class HttpsRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        require_https(new_url)
        return super().redirect_request(request, file, code, message, headers, new_url)


def http_get(url: str, user_agent: str, attempts: int = 3) -> bytes:
    require_https(url)
    opener = urllib.request.build_opener(HttpsRedirectHandler())
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": user_agent})
            with opener.open(request, timeout=120) as response:
                return response.read()
        except Exception as error:  # 网络抖动时按次数重试，最终失败再抛出
            last_error = error
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}: {last_error}")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_ambientcg_texture(entry: dict, user_agent: str) -> list[Path]:
    target = DOWNLOAD_DIR / "ambientcg" / entry["sourceId"]
    target.mkdir(parents=True, exist_ok=True)
    archive_name = f"{entry['sourceId']}_{entry['resolution']}-JPG.zip"
    archive_path = target / archive_name
    if not archive_path.exists():
        url = "https://ambientcg.com/get?file=" + urllib.parse.quote(archive_name)
        archive_path.write_bytes(http_get(url, user_agent))
    with zipfile.ZipFile(archive_path) as archive:
        archive.extractall(target)
    return [archive_path]


def fetch_polyhaven_model(entry: dict, user_agent: str) -> list[Path]:
    target = DOWNLOAD_DIR / "polyhaven" / entry["sourceId"]
    target.mkdir(parents=True, exist_ok=True)
    files_index = json.loads(http_get(f"https://api.polyhaven.com/files/{entry['sourceId']}", user_agent))
    gltf_entry = files_index["gltf"][entry["resolution"]]["gltf"]
    written: list[Path] = []
    gltf_path = target / Path(urllib.parse.urlparse(gltf_entry["url"]).path).name
    if not gltf_path.exists():
        gltf_path.write_bytes(http_get(gltf_entry["url"], user_agent))
    written.append(gltf_path)
    for relative_path, include in gltf_entry.get("include", {}).items():
        include_path = target / relative_path
        include_path.parent.mkdir(parents=True, exist_ok=True)
        if not include_path.exists():
            include_path.write_bytes(http_get(include["url"], user_agent))
        written.append(include_path)
    return written


def fetch_font(entry: dict, user_agent: str) -> list[Path]:
    target = DOWNLOAD_DIR / "fonts"
    target.mkdir(parents=True, exist_ok=True)
    font_path = target / (entry["assetId"] + ".ttf")
    if not font_path.exists():
        font_path.write_bytes(http_get(entry["url"], user_agent))
    return [font_path]


def main() -> int:
    manifest = json.loads((PIPELINE_DIR / "sources.json").read_text(encoding="utf-8"))
    user_agent = manifest["userAgent"]
    record: list[dict] = []
    jobs = (
        [(entry, fetch_ambientcg_texture) for entry in manifest["textures"]]
        + [(entry, fetch_polyhaven_model) for entry in manifest["models"]]
        + [(entry, fetch_font) for entry in manifest["fonts"]]
    )
    failures = 0
    for entry, fetcher in jobs:
        try:
            paths = fetcher(entry, user_agent)
            record.append({
                "assetId": entry["assetId"],
                "provider": entry["provider"],
                "sourceId": entry["sourceId"],
                "license": entry["license"],
                "files": [{"path": p.relative_to(DOWNLOAD_DIR).as_posix(), "sha256": sha256_of(p)} for p in paths],
            })
            print(f"ok {entry['assetId']}", flush=True)
        except Exception as error:
            failures += 1
            print(f"failed {entry['assetId']}: {error}", flush=True)
    (DOWNLOAD_DIR / "fetch-record.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
