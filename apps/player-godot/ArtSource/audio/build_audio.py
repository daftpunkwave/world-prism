"""把 ArtSource/audio/src 的 WAV 源母带处理并导出为运行时 OGG Vorbis，生成 audio-manifest.json。

核心职责：对 25 条首版冬季音频逐条做声道规整、响度/峰值归一、音效首尾静音修剪与短淡出、
OGG Vorbis 编码与解码回读校正，并写出 Player.Godot/Assets/audio/audio-manifest.json。
交互契约：python build_audio.py；输入为 src/<id>.wav（48 kHz 浮点）与 src/<id>.json（来源登记，由 synth_*.py 写出）；
输出到 Player.Godot/Assets/audio/{ambience,music,sfx}/<id>.ogg 与 audio-manifest.json（res:// 路径）。
环境层与音乐只做整体增益（源已按循环长度环形合成，增益不改变接缝）；音效以 -3 dBFS 采样峰值为上限，
并把 400 ms 瞬时响度上限压在 -16 LUFS（对话响度）以免长音效抢对话，ui.hover 另设 -12 dBFS 峰值。
约束与禁忌：可重复运行、结果确定；不修改 src；清单 ID 与路径固定，缺任何一条即失败退出；
不写 C#、project.godot 或其他运行时资源。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

import audiolib as A

ROOT = A.ART_SOURCE_DIR.parent
OUT_DIR = ROOT / "Player.Godot" / "Assets" / "audio"
MANIFEST = OUT_DIR / "audio-manifest.json"
METER = pyln.Meter(A.SR)

LOOP_LUFS = {
    "amb.winter.base": -23.0,
    "amb.winter.city": -23.0,
    "amb.winter.life": -24.0,
    "amb.weather.blizzard": -22.0,
    "mus.winter.theme": -20.0,
}
SFX_IDS = [
    "ui.click", "ui.hover", "ui.toggle", "ui.confirm", "ui.cancel", "ui.warning", "ui.pass", "ui.veto",
    "ui.knell", "ui.page", "ui.coin", "ui.notify",
    "sfx.build.place", "sfx.build.remove", "sfx.radio.open", "sfx.dispatch.horn", "sfx.relay.shift",
    "sfx.step.snow", "sfx.door.metal", "sfx.save.stamp",
]
SFX_PEAK_DB = {"ui.hover": -12.0}
SFX_DEFAULT_PEAK_DB = -3.0
SFX_MOMENTARY_CAP = -16.0
SILENCE_DBFS = -60.0
OGG_LEVEL = {"ambience": 0.5, "music": 0.4, "ui": 0.3, "sfx": 0.3}  # libsndfile 压缩级别：0=最高质量


def kind_of(cue_id: str) -> str:
    return {"amb": "ambience", "mus": "music", "ui": "ui", "sfx": "sfx"}[cue_id.split(".")[0]]


def subdir_of(kind: str) -> str:
    return {"ambience": "ambience", "music": "music", "ui": "sfx", "sfx": "sfx"}[kind]


def trim_sfx(x: np.ndarray) -> np.ndarray:
    """按 -60 dBFS 修剪首尾（1 ms 分辨率），起点前留 1 ms，末尾 12 ms 升余弦淡出。"""
    thr = 10 ** (SILENCE_DBFS / 20)
    loud = np.nonzero(np.abs(x) > thr)[0]
    start = max(0, loud[0] - int(0.001 * A.SR))
    end = min(len(x), loud[-1] + int(0.004 * A.SR))
    y = x[start:end].copy()
    k = int(0.0004 * A.SR)
    y[:k] *= np.linspace(0, 1, k)
    return A.fade(y, 0.0, 0.012)


def encode(path: Path, x: np.ndarray, kind: str) -> np.ndarray:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = x.astype(np.float32)
    channels = 1 if data.ndim == 1 else data.shape[1]
    with sf.SoundFile(str(path), "w", A.SR, channels, subtype="VORBIS", format="OGG",
                      compression_level=OGG_LEVEL[kind]) as handle:
        for s in range(0, len(data), 8192):  # libsndfile 的 Vorbis 编码一次写入过多帧会栈溢出，分块写
            handle.write(data[s:s + 8192])
    y, sr = sf.read(str(path), always_2d=False, dtype="float64")
    assert sr == A.SR, f"{path}: sample rate {sr}"
    return y


def master_loop(cue_id: str, x: np.ndarray, path: Path) -> tuple[np.ndarray, dict]:
    if x.ndim != 2 or x.shape[1] != 2:
        raise ValueError(f"{cue_id}: loop sources must be stereo")
    target = LOOP_LUFS[cue_id]
    y = x * 10 ** ((target - METER.integrated_loudness(x)) / 20)
    if A.peak_db(y) > -1.0:
        raise ValueError(f"{cue_id}: peak {A.peak_db(y):.1f} dBFS above -1 dBFS at {target} LUFS")
    decoded = encode(path, y, kind_of(cue_id))
    lufs = METER.integrated_loudness(decoded)
    if abs(lufs - target) > 0.1:  # 有损编码后的响度偏差回调一次（整体增益不影响接缝）
        y = y * 10 ** ((target - lufs) / 20)
        decoded = encode(path, y, kind_of(cue_id))
        lufs = METER.integrated_loudness(decoded)
    if len(decoded) != len(y):
        raise ValueError(f"{cue_id}: decoded length {len(decoded)} != {len(y)}")
    return decoded, {"lufs": round(lufs, 1), "peakDb": round(A.peak_db(decoded), 1)}


def master_sfx(cue_id: str, x: np.ndarray, path: Path) -> tuple[np.ndarray, dict]:
    mono = A.highpass(A.to_mono(x), 25, 2)  # 去直流与次声
    peak_target = SFX_PEAK_DB.get(cue_id, SFX_DEFAULT_PEAK_DB)
    gain_db = peak_target - A.peak_db(mono)
    gain_db = min(gain_db, SFX_MOMENTARY_CAP - A.momentary_max(mono))
    y = trim_sfx(mono * 10 ** (gain_db / 20))
    decoded = encode(path, y, kind_of(cue_id))
    for _ in range(3):  # Vorbis 有损编码会让峰值略有偏移，按解码结果回调增益
        over = A.peak_db(decoded) - min(peak_target, A.peak_db(y))
        if abs(over) <= 0.1:
            break
        y = y * 10 ** (-over / 20)
        decoded = encode(path, y, kind_of(cue_id))
    return decoded, {"peakDb": round(A.peak_db(decoded), 1)}


def provenance(meta: dict) -> dict:
    comps = meta["components"]
    cc0 = [c for c in comps if c["license"] == "CC0-1.0"]
    synth = [c for c in comps if c["license"] == "original" and (c.get("role") == "synthesis" or not cc0)]
    sources = [c["source"] for c in synth] + [c["source"] for c in cc0]
    authors: list[str] = []
    for c in synth + cc0:
        if c["author"] not in authors:
            authors.append(c["author"])
    return {
        "license": "CC0-1.0" if cc0 else "original",
        "source": "; ".join(sources),
        "author": ", ".join(authors),
        "components": comps,
    }


def main() -> int:
    ids = list(LOOP_LUFS) + SFX_IDS
    missing = [i for i in ids if not (A.SRC_DIR / f"{i}.wav").exists()]
    if missing:
        print("missing sources:", ", ".join(missing))
        return 1
    cues = []
    for cue_id in ids:
        x, sr = sf.read(str(A.SRC_DIR / f"{cue_id}.wav"), always_2d=False, dtype="float64")
        if sr != A.SR:
            x = A.resample(x, sr)
        meta = json.loads((A.SRC_DIR / f"{cue_id}.json").read_text(encoding="utf-8"))
        kind = kind_of(cue_id)
        rel = f"{subdir_of(kind)}/{cue_id}.ogg"
        loop = kind in ("ambience", "music")
        decoded, level = (master_loop if loop else master_sfx)(cue_id, x, OUT_DIR / rel)
        channels = 1 if decoded.ndim == 1 else decoded.shape[1]
        entry = {"id": cue_id, "path": f"res://Assets/audio/{rel}", "kind": kind, "loop": loop, **level,
                 "durationSec": round(len(decoded) / A.SR, 3), "channels": channels, "sampleRate": A.SR,
                 **provenance(meta)}
        cues.append(entry)
        lvl = f"{level['lufs']:6.1f} LUFS" if "lufs" in level else f"{level['peakDb']:6.1f} dBFS"
        print(f"{cue_id:24s} {entry['durationSec']:8.3f}s ch={channels} {lvl}  {entry['license']}")
    manifest = {"schemaVersion": 1, "cues": cues}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {MANIFEST.relative_to(ROOT)} ({len(cues)} cues)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
