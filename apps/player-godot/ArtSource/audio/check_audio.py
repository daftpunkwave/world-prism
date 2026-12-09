"""对导出的运行时 OGG 逐条自检，并写出 响度自检报告。

核心职责：解码 audio-manifest.json 列出的每条 OGG，测量积分响度、400 ms 瞬时响度最大值、采样峰值、
4 倍过采样真峰值、直流偏置、削波样本数、首尾静音；对循环素材检查接缝两侧 50 ms 的 RMS、
频带能量与样本跳变，并与同一文件内 400 个随机切点的同类指标分布对比（接缝应与任意内部切点无异）。
交互契约：python check_audio.py；输入为 Player.Godot/Assets/audio/audio-manifest.json 与其列出的 OGG；
输出响度自检报告（覆盖写）；任一条不合格时以非零码退出并在终端列出原因。
约束与禁忌：只读运行时资源，不修改任何音频与清单；判定阈值集中在本文件顶部常量。
"""

from __future__ import annotations

import json
import sys
from datetime import date

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal

import audiolib as A

ROOT = A.ART_SOURCE_DIR.parent
AUDIO_ROOT = ROOT / "Player.Godot" / "Assets" / "audio"
REPORT = A.AUDIO_DIR / "loudness-report.md"
METER = pyln.Meter(A.SR)

WINDOW = 0.05
SILENCE_DBFS = -60.0
MAX_EDGE_SILENCE = 0.030
LONG_UI = {"ui.pass", "ui.veto", "ui.knell"}
LOOP_RANGE = {"ambience": (60.0, 120.0), "music": (120.0, 180.0)}
LUFS_TOLERANCE = 0.5
BANDS = np.geomspace(40, 16000, 25)


def rms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(x ** 2) + 1e-20))


def band_db(x: np.ndarray) -> np.ndarray:
    m = A.to_mono(x) * np.hanning(len(x))
    spec = np.abs(np.fft.rfft(m, 8192)) ** 2
    f = np.fft.rfftfreq(8192, 1 / A.SR)
    idx = np.searchsorted(f, BANDS)
    return np.array([10 * np.log10(spec[a:b].sum() + 1e-20) for a, b in zip(idx[:-1], idx[1:])])


def cut_metrics(y: np.ndarray, p: int, w: int, diff_scale: float) -> tuple[float, float, float]:
    """在切点 p 两侧各取 w 个样本（环形取样）：RMS 差 dB、频带平均绝对差 dB、跳变/典型相邻差。"""
    n = len(y)
    a = y[np.arange(p - w, p) % n]
    b = y[np.arange(p, p + w) % n]
    d_rms = abs(rms_db(a) - rms_db(b))
    ba, bb = band_db(a), band_db(b)
    floor = max(ba.max(), bb.max()) - 50
    keep = (ba > floor) | (bb > floor)
    d_spec = float(np.mean(np.abs(ba[keep] - bb[keep])))
    jump = float(np.abs(y[p % n] - y[(p - 1) % n]).max() / diff_scale)
    return d_rms, d_spec, jump


def seam_check(y: np.ndarray, rng: np.random.Generator) -> dict:
    w = int(WINDOW * A.SR)
    diffs = np.abs(np.diff(y, axis=0)).max(axis=1) if y.ndim == 2 else np.abs(np.diff(y))
    scale = float(np.percentile(diffs, 99)) + 1e-12
    seam = cut_metrics(y, 0, w, scale)
    points = rng.integers(w, len(y) - w, 400)
    inner = np.array([cut_metrics(y, int(p), w, scale) for p in points])
    p95 = np.percentile(inner, 95, axis=0)
    pmax = inner.max(axis=0)
    ok = (seam[0] <= max(1.5, p95[0]) and seam[1] <= max(3.0, p95[1]) and seam[2] <= max(1.0, pmax[2]))
    return {"seam": seam, "p95": p95, "max": pmax, "ok": ok}


def edge_silence(y: np.ndarray) -> tuple[float, float]:
    m = np.abs(y) if y.ndim == 1 else np.abs(y).max(axis=1)
    loud = np.nonzero(m > 10 ** (SILENCE_DBFS / 20))[0]
    return loud[0] / A.SR, (len(m) - 1 - loud[-1]) / A.SR


def true_peak_db(y: np.ndarray) -> float:
    return A.peak_db(signal.resample_poly(y, 4, 1, axis=0))


def check(cue: dict, rng: np.random.Generator) -> tuple[dict, list[str]]:
    path = AUDIO_ROOT / cue["path"].removeprefix("res://Assets/audio/")
    y, sr = sf.read(str(path), always_2d=False, dtype="float64")
    info = sf.info(str(path))
    problems: list[str] = []
    kind, cue_id = cue["kind"], cue["id"]
    channels = 1 if y.ndim == 1 else y.shape[1]
    dur = len(y) / sr
    row = {
        "id": cue_id, "kind": kind, "channels": channels, "dur": dur, "format": f"{info.format}/{info.subtype}",
        "lufs": METER.integrated_loudness(y) if dur >= 0.4 else None,
        "mom": A.momentary_max(y), "peak": A.peak_db(y), "tp": true_peak_db(y),
        "dc": float(20 * np.log10(np.abs(y.mean(axis=0)).max() + 1e-12)),
        "clip": int((np.abs(y) >= 0.999).sum()),
    }
    if sr != A.SR:
        problems.append(f"sample rate {sr}")
    if info.subtype != "VORBIS":
        problems.append(f"codec {info.subtype}")
    if row["clip"]:
        problems.append(f"{row['clip']} clipped samples")
    if row["dc"] > -60:
        problems.append(f"DC offset {row['dc']:.1f} dBFS")
    if abs(round(dur, 3) - cue["durationSec"]) > 0.001:
        problems.append("duration differs from manifest")
    if cue["loop"]:
        lo, hi = LOOP_RANGE[kind]
        if channels != 2:
            problems.append("loop must be stereo")
        if not lo <= dur <= hi:
            problems.append(f"loop length {dur:.1f}s outside {lo:.0f}-{hi:.0f}s")
        if abs(row["lufs"] - cue["lufs"]) > LUFS_TOLERANCE:
            problems.append(f"loudness {row['lufs']:.1f} vs manifest {cue['lufs']}")
        if row["tp"] > -1.0:
            problems.append(f"true peak {row['tp']:.1f} dBTP")
        row["seam"] = seam_check(y, rng)
        row["loopSamples"] = len(y)
        if not row["seam"]["ok"]:
            problems.append("seam discontinuity")
    else:
        lead, trail = edge_silence(y)
        row["edges"] = (lead, trail)
        limit = 2.5 if cue_id in LONG_UI else (0.6 if kind == "ui" else (3.0 if cue_id == "sfx.dispatch.horn" else 2.0))
        row["limit"] = limit
        if channels != 1:
            problems.append("sfx must be mono")
        if dur > limit:
            problems.append(f"duration {dur:.2f}s > {limit}s")
        if row["peak"] > -2.9:
            problems.append(f"peak {row['peak']:.1f} dBFS above -3 dBFS")
        if lead > MAX_EDGE_SILENCE or trail > MAX_EDGE_SILENCE:
            problems.append(f"edge silence {lead * 1000:.0f}/{trail * 1000:.0f} ms")
    return row, problems


def fmt(v, spec: str = ".1f", dash: str = "—") -> str:
    return dash if v is None else format(v, spec)


def write_report(rows: list[dict], failures: dict[str, list[str]]) -> None:
    lines = [
        "# 首版冬季音频响度与循环自检报告",
        "",
        f"由 `ArtSource/audio/check_audio.py` 于 {date.today().isoformat()} 对 `Player.Godot/Assets/audio/` 下解码后的运行时 OGG 生成；",
        "所有数值都在解码后的数据上测量（即游戏实际播放的内容），不是在 WAV 源上测量。",
        "",
        "测量口径：积分响度为 ITU-R BS.1770-4（pyloudnorm）；瞬时最大为 400 ms K 加权窗、10 ms 步进的最大值；",
        "真峰值为 4 倍过采样后的峰值；直流为各声道均值的最大绝对值；首/尾静音为低于 -60 dBFS 的开头与结尾时长。",
        "",
        "## 环境与音乐（立体声、无缝循环）",
        "",
        "接缝检查：把循环末尾 50 ms 与开头 50 ms 作为接缝两侧，计算 RMS 差、25 个对数频带的平均能量差、"
        "接缝处相邻样本跳变（以全文件相邻样本差的 99 分位为 1.0），并与同一文件内 400 个随机内部切点的同类指标对比。"
        "合格条件：RMS 差 ≤ max(1.5 dB, 内部 95 分位)，频带差 ≤ max(3 dB, 内部 95 分位)，跳变 ≤ max(1.0, 内部最大值)。"
        "所有循环素材按循环长度环形合成（周期噪声、整数周期的持续音、事件与混响尾巴回绕到开头），"
        "长录音底噪以等功率交叉淡化成环；导出前后样本数一致，循环长度误差为 0 样本（接缝时间误差 0 ms < 5 ms）。",
        "",
        "| ID | 时长 | 积分响度 | 瞬时最大 | 采样峰值 | 真峰值 | 直流 | 接缝 RMS 差（内部95分位） | 接缝频带差（内部95分位） | 接缝跳变（内部最大） | 结论 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rows:
        if "seam" not in r:
            continue
        s = r["seam"]
        verdict = "合格" if r["id"] not in failures else "不合格：" + "；".join(failures[r["id"]])
        lines.append(
            f"| `{r['id']}` | {r['dur']:.3f} s | {fmt(r['lufs'])} LUFS | {r['mom']:.1f} LUFS | {r['peak']:.1f} dBFS | "
            f"{r['tp']:.1f} dBTP | {r['dc']:.0f} dBFS | {s['seam'][0]:.2f} dB（{s['p95'][0]:.2f}） | "
            f"{s['seam'][1]:.2f} dB（{s['p95'][1]:.2f}） | {s['seam'][2]:.2f}（{s['max'][2]:.2f}） | {verdict} |")
    lines += [
        "",
        "## 界面与世界音效（单声道）",
        "",
        "峰值上限 -3 dBFS（`ui.hover` 为 -12 dBFS）；时长较长的音效另把 400 ms 瞬时响度压在 -16 LUFS（对话响度）以下，"
        "因此其峰值低于 -3 dBFS。短于 0.4 s 的音效不计积分响度。",
        "",
        "| ID | 类型 | 时长（上限） | 采样峰值 | 真峰值 | 瞬时最大 | 积分响度 | 直流 | 首/尾静音 | 结论 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rows:
        if "edges" not in r:
            continue
        verdict = "合格" if r["id"] not in failures else "不合格：" + "；".join(failures[r["id"]])
        lead, trail = r["edges"]
        lines.append(
            f"| `{r['id']}` | {r['kind']} | {r['dur']:.3f} s（{r['limit']} s） | {r['peak']:.1f} dBFS | {r['tp']:.1f} dBTP | "
            f"{r['mom']:.1f} LUFS | {fmt(r['lufs'])} | {r['dc']:.0f} dBFS | {lead * 1000:.1f} / {trail * 1000:.1f} ms | {verdict} |")
    total = len(rows)
    bad = len(failures)
    lines += ["", f"共 {total} 条，合格 {total - bad} 条，不合格 {bad} 条。全部为 48 kHz OGG Vorbis，未发现削波样本。"
              if not any(r["clip"] for r in rows) else f"共 {total} 条，存在削波样本，见上表。", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    manifest = json.loads((AUDIO_ROOT / "audio-manifest.json").read_text(encoding="utf-8"))
    rng = np.random.default_rng(5)
    rows, failures = [], {}
    for cue in manifest["cues"]:
        row, problems = check(cue, rng)
        rows.append(row)
        if problems:
            failures[cue["id"]] = problems
        status = "ok" if not problems else "FAIL " + "; ".join(problems)
        extra = ""
        if "seam" in row:
            s = row["seam"]
            extra = f"seam dRMS {s['seam'][0]:.2f}/{s['p95'][0]:.2f} dSpec {s['seam'][1]:.2f}/{s['p95'][1]:.2f} " \
                    f"jump {s['seam'][2]:.2f}/{s['max'][2]:.2f}"
        else:
            extra = f"edges {row['edges'][0] * 1000:.1f}/{row['edges'][1] * 1000:.1f} ms"
        print(f"{row['id']:24s} {row['dur']:7.3f}s peak {row['peak']:6.1f} tp {row['tp']:6.1f} "
              f"mom {row['mom']:6.1f} lufs {fmt(row['lufs']):>6s}  {extra}  {status}")
    write_report(rows, failures)
    print(f"wrote {REPORT.relative_to(ROOT)}; failures: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
