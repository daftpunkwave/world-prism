"""按 audio-sources.json 重新获取首版音频用到的 CC0 素材，并校验 SHA-256。

核心职责：把 Kenney 素材包（经 kenney.nl 公开的签名下载链接）与 OpenGameArt 文件下载到
ArtSource/downloads/audio/<provider>/<pack>/，解压 zip/7z，与清单中的 SHA-256 比对，写出 fetch-record.json。
交互契约：python fetch_audio.py；已存在且校验通过的文件跳过；校验不符时打印警告并以非零码退出
（Kenney 可能更新素材包，届时需人工复核许可与听感后更新清单）。7z 解压需要 py7zr。
约束与禁忌：只访问清单声明的来源；不需要登录；不修改原始文件；不向 Player.Godot 写任何内容。
"""

from __future__ import annotations

import hashlib
import http.cookiejar
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

AUDIO_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = AUDIO_DIR.parent / "downloads" / "audio"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def opener() -> urllib.request.OpenerDirector:
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", USER_AGENT)]
    return op


def kenney_url(op: urllib.request.OpenerDirector, page: str) -> str:
    html = op.open(page, timeout=120).read().decode("utf-8", "replace")
    match = re.search(r"data-download-id='([0-9a-f]+)'", html)
    if not match:
        raise RuntimeError(f"no download id on {page}")
    request = urllib.request.Request(f"https://kenney.nl/download-link/{match.group(1)}",
                                     headers={"Referer": page, "Accept": "application/json, */*"})
    return json.loads(op.open(request, timeout=120).read())["url"]


def extract(archive: Path, kind: str, target: Path) -> None:
    if kind == "zip":
        with zipfile.ZipFile(archive) as z:
            z.extractall(target)
    elif kind == "7z":
        import py7zr  # 仅在需要解压 7z 时依赖
        with py7zr.SevenZipFile(archive, "r") as z:
            z.extractall(target)


def main() -> int:
    manifest = json.loads((AUDIO_DIR / "audio-sources.json").read_text(encoding="utf-8"))
    op = opener()
    record, mismatches = [], []
    for source in manifest["sources"]:
        pack_dir = DOWNLOAD_DIR / source["id"]
        pack_dir.mkdir(parents=True, exist_ok=True)
        for item in source["files"]:
            provider = source["id"].split("/")[0]
            path = (pack_dir.parent if provider == "kenney" else pack_dir) / item["name"]
            if not path.exists() or sha256_of(path) != item["sha256"]:
                url = kenney_url(op, source["page"]) if item.get("via") == "kenney-download-link" else item["url"]
                print(f"download {source['id']}/{item['name']}")
                request = urllib.request.Request(url, headers={"Referer": source["page"]})
                path.write_bytes(op.open(request, timeout=600).read())
            digest = sha256_of(path)
            if digest != item["sha256"]:
                mismatches.append(f"{path.name}: {digest} != {item['sha256']}")
            if "extract" in item:
                extract(path, item["extract"], pack_dir if provider == "kenney" else pack_dir / "x")
            record.append({"source": source["id"], "file": path.name, "sha256": digest, "license": source["license"],
                           "page": source["page"]})
    (DOWNLOAD_DIR / "fetch-record.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8", newline="\n")
    for m in mismatches:
        print("SHA-256 mismatch:", m)
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
