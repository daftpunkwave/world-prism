"""灰港音频管线的共享 DSP 工具。

核心职责：为 synth_*.py、build_audio.py 与 check_audio.py 提供 48 kHz 浮点音频的读写、重采样、滤波、包络、
周期噪声与调制、环形放置、混响、模态（钟/金属）合成、K 加权瞬时响度测量与素材来源登记。
交互契约：音频一律是 numpy float64 数组，(n,) 为单声道、(n, 2) 为立体声，采样率固定 SR=48000；
随机性只来自调用方传入的 numpy Generator，同样的种子得到逐样本相同的结果；外部素材只从
ArtSource/downloads/audio 读取，并经 Sources 登记来源，最终由 save_cue 写入 src/<id>.wav 与 src/<id>.json。
约束与禁忌：只依赖 numpy、scipy、soundfile；不读取仓库 assets、assets.local 与旧原型目录；
只登记 CC0 素材（PACKS 之外的路径直接报错）；本模块不向 Player.Godot 写任何文件。
"""

from __future__ import annotations

import json
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
AUDIO_DIR = Path(__file__).resolve().parent
ART_SOURCE_DIR = AUDIO_DIR.parent
DOWNLOAD_DIR = ART_SOURCE_DIR / "downloads" / "audio"
SRC_DIR = AUDIO_DIR / "src"
ORIGINAL_AUTHOR = "world-prism"

# 下载缓存中的素材包 → (页面 URL, 作者)。全部在页面上核实为 CC0 1.0。
PACKS = {
    "kenney/kenney_interface-sounds": ("https://kenney.nl/assets/interface-sounds", "Kenney"),
    "kenney/kenney_ui-audio": ("https://kenney.nl/assets/ui-audio", "Kenney"),
    "kenney/kenney_impact-sounds": ("https://kenney.nl/assets/impact-sounds", "Kenney"),
    "kenney/kenney_rpg-audio": ("https://kenney.nl/assets/rpg-audio", "Kenney"),
    "opengameart/children-voices": ("https://opengameart.org/content/children-voices", "yaroslavnovikov"),
    "opengameart/crowd-shoutingspeaking-ambience": (
        "https://opengameart.org/content/crowd-shoutingspeaking-ambience", "starninjas"),
    "opengameart/dog-sounds": ("https://opengameart.org/content/dog-sounds", "pauliuw"),
    "opengameart/general-household-sound-effects": (
        "https://opengameart.org/content/general-household-sound-effects", "bretbernhoft"),
    "opengameart/door-open-door-close-set": ("https://opengameart.org/content/door-open-door-close-set", "qubodup"),
    "opengameart/4-dry-snow-steps": ("https://opengameart.org/content/4-dry-snow-steps", "qubodup"),
}


# ---------------------------------------------------------------- 读写与格式

def resample(x: np.ndarray, sr_in: int, sr_out: int = SR) -> np.ndarray:
    if sr_in == sr_out:
        return x
    g = gcd(sr_in, sr_out)
    return signal.resample_poly(x, sr_out // g, sr_in // g, axis=0)


def load(rel: str, mono: bool = True, start: float = 0.0, dur: float | None = None) -> np.ndarray:
    path = DOWNLOAD_DIR / rel
    info = sf.info(str(path))
    first = int(start * info.samplerate)
    frames = -1 if dur is None else int(dur * info.samplerate)
    x, sr = sf.read(str(path), start=first, frames=frames, always_2d=True, dtype="float64")
    x = resample(x, sr)
    if mono:
        return x.mean(axis=1)
    return x if x.shape[1] == 2 else np.repeat(x[:, :1], 2, axis=1)


def varispeed(x: np.ndarray, ratio: float) -> np.ndarray:
    """变速变调：ratio>1 音高升高、时长变短。"""
    pad = 1024
    widths = ((pad, pad), (0, 0)) if x.ndim == 2 else (pad, pad)
    padded = np.pad(x, widths)
    y = signal.resample(padded, max(1, int(round(len(padded) / ratio))), axis=0)
    cut_pad = int(round(pad / ratio))
    return y[cut_pad:len(y) - cut_pad]


def pan(x: np.ndarray, position: float) -> np.ndarray:
    """等功率声像，position ∈ [-1, 1]。"""
    angle = (position + 1.0) * np.pi / 4.0
    return np.stack([x * np.cos(angle), x * np.sin(angle)], axis=1)


def to_mono(x: np.ndarray) -> np.ndarray:
    return x.mean(axis=1) if x.ndim == 2 else x


def silence(seconds: float, channels: int = 1) -> np.ndarray:
    n = int(round(seconds * SR))
    return np.zeros(n) if channels == 1 else np.zeros((n, channels))


def save_cue(cue_id: str, x: np.ndarray, sources: "Sources") -> Path:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    wav = SRC_DIR / f"{cue_id}.wav"
    sf.write(str(wav), x.astype(np.float32), SR, subtype="FLOAT")
    meta = {"id": cue_id, "components": sources.components()}
    (SRC_DIR / f"{cue_id}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8", newline="\n")
    peak = 20 * np.log10(np.abs(x).max() + 1e-12)
    print(f"  {cue_id:24s} {len(x) / SR:7.2f}s peak {peak:6.1f} dBFS")
    return wav


class Sources:
    """登记单条音频用到的外部素材；synthesized 表示是否含原创合成内容。"""

    def __init__(self, script: str, synthesized: bool = True):
        self.script = script
        self.synthesized = synthesized
        self.used: dict[str, set[str]] = {}

    def load(self, rel: str, mono: bool = True, start: float = 0.0, dur: float | None = None) -> np.ndarray:
        pack = "/".join(Path(rel).parts[:2])
        if pack not in PACKS:
            raise KeyError(f"unregistered source pack: {pack}")
        self.used.setdefault(pack, set()).add(Path(rel).name)
        return load(rel, mono, start, dur)

    def components(self) -> list[dict]:
        role = "synthesis" if self.synthesized or not self.used else "edit"
        items = [{"license": "original", "source": f"ArtSource/audio/{self.script}",
                  "author": ORIGINAL_AUTHOR, "role": role}]
        for pack, files in sorted(self.used.items()):
            page, author = PACKS[pack]
            items.append({"license": "CC0-1.0", "source": page, "author": author, "files": sorted(files)})
        return items


# ---------------------------------------------------------------- 滤波与包络

def _sos(kind: str, fc, order: int):
    return signal.butter(order, fc, btype=kind, fs=SR, output="sos")


def lowpass(x: np.ndarray, fc: float, order: int = 4) -> np.ndarray:
    return signal.sosfilt(_sos("lowpass", fc, order), x, axis=0)


def highpass(x: np.ndarray, fc: float, order: int = 4) -> np.ndarray:
    return signal.sosfilt(_sos("highpass", fc, order), x, axis=0)


def bandpass(x: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    return signal.sosfilt(_sos("bandpass", [lo, hi], order), x, axis=0)


def fade(x: np.ndarray, fade_in: float = 0.0, fade_out: float = 0.0) -> np.ndarray:
    y = x.copy()
    for seconds, head in ((fade_in, True), (fade_out, False)):
        k = min(int(seconds * SR), len(y))
        if k <= 0:
            continue
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, k))
        ramp = ramp if head else ramp[::-1]
        if y.ndim == 2:
            ramp = ramp[:, None]
        if head:
            y[:k] *= ramp
        else:
            y[-k:] *= ramp
    return y


def decay(n: int, t60: float) -> np.ndarray:
    return np.exp(-6.907755 * np.arange(n) / SR / t60)


def env_ar(n: int, attack: float, release: float) -> np.ndarray:
    """升余弦起音 + 指数衰减到 -60 dB（release 为 T60）。"""
    env = decay(n, release)
    k = min(n, max(1, int(attack * SR)))
    env[:k] *= 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, k))
    return env


def swell(n: int, attack: float, release: float) -> np.ndarray:
    """缓起缓收的钟形包络：attack 秒升到 1，最后 release 秒降到 0。"""
    env = np.ones(n)
    a, r = min(n, int(attack * SR)), min(n, int(release * SR))
    if a:
        env[:a] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))
    if r:
        env[-r:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r))
    return env


# ---------------------------------------------------------------- 周期（可无缝循环）生成器

def periodic_lfo(n: int, rng: np.random.Generator, kmin: int, kmax: int, tilt: float = 1.0) -> np.ndarray:
    """长度 n 的周期平滑随机曲线，只含第 kmin..kmax 次谐波（每个循环整数周期），归一到 [-1, 1]。"""
    spec = np.zeros(n // 2 + 1, complex)
    k = np.arange(kmin, kmax + 1)
    spec[k] = (rng.standard_normal(k.size) + 1j * rng.standard_normal(k.size)) / k ** tilt
    y = np.fft.irfft(spec, n)
    return y / (np.abs(y).max() + 1e-12)


def periodic_noise(n: int, rng: np.random.Generator, shape, channels: int = 1) -> np.ndarray:
    """频域整形的周期噪声（环形卷积，首尾天然连续），单位标准差。"""
    f = np.fft.rfftfreq(n, 1 / SR)
    spec = np.fft.rfft(rng.standard_normal((n, channels)), axis=0) * shape(f)[:, None]
    y = np.fft.irfft(spec, n, axis=0)
    y /= y.std(axis=0, keepdims=True) + 1e-12
    return y[:, 0] if channels == 1 else y


def circ_filter(x: np.ndarray, shape) -> np.ndarray:
    """对整段做环形频域滤波，保持循环无缝。"""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    h = shape(f)
    spec = np.fft.rfft(x, axis=0)
    spec *= h[:, None] if x.ndim == 2 else h
    return np.fft.irfft(spec, n, axis=0)


def shape_band(fc: float, octaves: float):
    return lambda f: np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / fc) / octaves) ** 2)


def shape_lp(fc: float, order: int = 2):
    return lambda f: 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * order))


def shape_hp(fc: float, order: int = 2):
    return lambda f: 1.0 / np.sqrt(1.0 + (fc / np.maximum(f, 1e-3)) ** (2 * order))


def shape_pink(f_ref: float = 20.0):
    return lambda f: 1.0 / np.sqrt(np.maximum(f, f_ref))


def shape_mul(*shapes):
    def combined(f):
        out = np.ones_like(f)
        for s in shapes:
            out = out * s(f)
        return out
    return combined


def sweep_bandpass(x: np.ndarray, fc: np.ndarray, q: float, block: int = 128) -> np.ndarray:
    """时变二阶带通（0 dB 峰值）。x 与 fc 都应以 len(x) 为周期：先用尾部 1 秒预热，输出即周期稳态。"""
    warm = min(SR, len(x))
    xx = np.concatenate([x[-warm:], x])
    ff = np.concatenate([fc[-warm:], fc])
    y = np.empty_like(xx)
    zi = np.zeros(2)
    for s in range(0, len(xx), block):
        w0 = 2 * np.pi * float(ff[s]) / SR
        alpha = np.sin(w0) / (2 * q)
        a0 = 1 + alpha
        b = np.array([alpha, 0.0, -alpha]) / a0
        a = np.array([1.0, -2 * np.cos(w0) / a0, (1 - alpha) / a0])
        y[s:s + block], zi = signal.lfilter(b, a, xx[s:s + block], zi=zi)
    return y[warm:]


def loop_xfade(x: np.ndarray, seconds: float, xfade: float) -> np.ndarray:
    """非周期素材做循环：取前 seconds 秒，并把其后 xfade 秒以等功率交叉淡化叠回开头。
    播放到末尾 x[n-1] 后回到开头时，开头样本等于原始的 x[n]，接缝样本级连续。"""
    n, k = int(round(seconds * SR)), int(round(xfade * SR))
    if len(x) < n + k:
        raise ValueError("loop_xfade: source shorter than loop + crossfade")
    theta = np.linspace(0, np.pi / 2, k)
    fin, fout = np.sin(theta), np.cos(theta)
    if x.ndim == 2:
        fin, fout = fin[:, None], fout[:, None]
    y = x[:n].copy()
    y[:k] = x[:k] * fin + x[n:n + k] * fout
    return y


def active_regions(x: np.ndarray, rel_db: float = -30.0, hop: float = 0.01, merge_gap: float = 0.08,
                   min_len: float = 0.04) -> list[tuple[float, float]]:
    """按 10 ms 帧 RMS 找出高于（最大帧 RMS + rel_db）的连续区间，返回 (起, 止) 秒。"""
    m = to_mono(x)
    w = max(1, int(hop * SR))
    k = len(m) // w
    rms = np.sqrt((m[:k * w].reshape(k, w) ** 2).mean(axis=1)) + 1e-12
    on = 20 * np.log10(rms / rms.max()) > rel_db
    regions: list[list[float]] = []
    for i in np.nonzero(on)[0]:
        t0, t1 = i * hop, (i + 1) * hop
        if regions and t0 - regions[-1][1] <= merge_gap:
            regions[-1][1] = t1
        else:
            regions.append([t0, t1])
    return [(a, b) for a, b in regions if b - a >= min_len]


def cut(x: np.ndarray, start: float, end: float, fade_in: float = 0.005, fade_out: float = 0.02) -> np.ndarray:
    return fade(x[int(start * SR):int(end * SR)], fade_in, fade_out)


def place(buf: np.ndarray, ev: np.ndarray, pos: float, gain: float = 1.0) -> None:
    """把事件环形叠加到 buf（尾部越过末尾时回绕到开头），pos 以秒计。"""
    n = len(buf)
    start = int(round(pos * SR)) % n
    ev = ev * gain
    if buf.ndim == 2 and ev.ndim == 1:
        ev = np.stack([ev, ev], axis=1)
    offset = 0
    while offset < len(ev):
        k = min(n - start, len(ev) - offset)
        buf[start:start + k] += ev[offset:offset + k]
        offset += k
        start = 0


# ---------------------------------------------------------------- 混响

def reverb_ir(rng: np.random.Generator, t60: float, lp_hz: float = 5000.0, predelay: float = 0.012,
              channels: int = 2, hf_ratio: float = 0.45) -> np.ndarray:
    """指数衰减噪声脉冲响应；高频衰减更快（hf_ratio × T60），逐声道独立以得到去相关的空间感。"""
    n = int(t60 * 1.1 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal((n, channels))
    low = lowpass(noise, 1200, 2) * np.exp(-6.907755 * t / t60)[:, None]
    high = highpass(noise, 1200, 2) * np.exp(-6.907755 * t / (t60 * hf_ratio))[:, None]
    ir = lowpass(low + high, lp_hz, 2)
    ir = fade(ir, 0.006, 0.05)
    ir = np.vstack([np.zeros((int(predelay * SR), channels)), ir])
    return ir / np.sqrt((ir ** 2).sum(axis=0, keepdims=True))


def convolve(x: np.ndarray, ir: np.ndarray, circular: bool = False) -> np.ndarray:
    """单声道或立体声输入与立体声 IR 卷积；circular=True 时把尾部回绕到开头（循环素材用）。"""
    xs = np.stack([x, x], axis=1) if x.ndim == 1 else x
    out = np.stack([signal.fftconvolve(xs[:, c], ir[:, c % ir.shape[1]]) for c in range(2)], axis=1)
    if not circular:
        return out
    n = len(xs)
    looped = out[:n].copy()
    tail = out[n:]
    offset = 0
    while offset < len(tail):
        k = min(n, len(tail) - offset)
        looped[:k] += tail[offset:offset + k]
        offset += k
    return looped


# ---------------------------------------------------------------- 模态合成（钟、金属板、弦泛音）

BELL_PARTIALS = [  # (频率比, 幅度, T60 秒) —— 小三度教堂钟的典型分音
    (0.5, 0.55, 9.0), (1.0, 0.45, 6.5), (1.183, 0.35, 4.5), (1.506, 0.18, 3.2), (2.0, 0.40, 3.0),
    (2.514, 0.12, 2.0), (2.662, 0.14, 1.8), (3.011, 0.10, 1.4), (4.166, 0.06, 0.9), (5.433, 0.04, 0.6),
]
PLATE_PARTIALS = [(1.0, 1.0, 1.2), (1.59, 0.6, 0.9), (2.14, 0.5, 0.7), (2.65, 0.35, 0.5), (3.16, 0.25, 0.4),
                  (4.15, 0.18, 0.3), (5.18, 0.12, 0.22)]


def modal(f0: float, partials, dur: float, rng: np.random.Generator, t60_scale: float = 1.0,
          beat_hz: float = 0.0, strike: float = 0.0, brightness: float = 1.0) -> np.ndarray:
    """按分音表叠加衰减正弦；beat_hz>0 时每个分音成对略失谐产生钟的“颤音”；strike 为敲击噪声强度。"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for ratio, amp, t60 in partials:
        f = f0 * ratio
        if f >= SR * 0.45:
            continue
        a = amp * (ratio ** (brightness - 1.0))
        env = np.exp(-6.907755 * t / (t60 * t60_scale))
        pair = (0.0,) if beat_hz <= 0 else (-beat_hz * ratio / 2, beat_hz * ratio / 2)
        for d in pair:
            y += a / len(pair) * env * np.sin(2 * np.pi * (f + d) * t + rng.uniform(0, 2 * np.pi))
    y = fade(y, 0.0015, 0.0)
    if strike > 0:
        k = int(0.03 * SR)
        hit = rng.standard_normal(k) * decay(k, 0.012)
        hit = bandpass(hit, min(f0 * 2, 4000), min(f0 * 12, 16000), 2)
        y[:k] += strike * hit / (np.abs(hit).max() + 1e-12) * np.abs(y).max()
    return y


def additive(freq: float, dur: float, rng: np.random.Generator, harmonics: int = 10, rolloff: float = 1.5,
             cutoff: float = 2000.0, detune_cents: float = 6.0, voices: int = 3, odd_only: bool = False,
             vibrato: tuple[float, float] = (0.0, 0.0), bend: np.ndarray | None = None) -> np.ndarray:
    """带失谐合唱的加法音色（无包络）：谐波按 1/h^rolloff 衰减并经软低通，烘焙成单周期波表后按相位查表。
    vibrato=(速率 Hz, 深度 音分)；bend 为逐样本的音高倍率曲线（长度 = dur*SR）。"""
    n = int(dur * SR)
    size = 4096
    phase_axis = np.arange(size + 1) / size
    table = np.zeros(size + 1)
    for h in range(1, harmonics + 1):
        if (odd_only and h % 2 == 0) or freq * h > SR * 0.45:
            continue
        g = 1.0 / h ** rolloff / np.sqrt(1 + (freq * h / cutoff) ** 4)
        table += g * np.sin(2 * np.pi * h * phase_axis + rng.uniform(0, 2 * np.pi))
    t = np.arange(n) / SR
    rate, depth = vibrato
    y = np.zeros(n)
    for v in range(voices):
        cents = (v - (voices - 1) / 2) * detune_cents
        f = freq * 2 ** (cents / 1200)
        if depth > 0 or bend is not None:
            inst = f * 2 ** (depth / 1200 * np.sin(2 * np.pi * rate * t + rng.uniform(0, 2 * np.pi)))
            if bend is not None:
                inst = inst * bend
            phase = np.cumsum(inst) / SR + rng.uniform()
        else:
            phase = f * t + rng.uniform()
        y += np.interp(np.mod(phase, 1.0), phase_axis, table)
    return y / voices


# ---------------------------------------------------------------- 测量

K_SHELF = ([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
K_HIGHPASS = ([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])


def momentary_max(x: np.ndarray) -> float:
    """ITU-R BS.1770 K 加权 400 ms 瞬时响度的最大值（LUFS），短于 400 ms 的素材补零计算。"""
    xs = x[:, None] if x.ndim == 1 else x
    y = signal.lfilter(*K_HIGHPASS, signal.lfilter(*K_SHELF, xs, axis=0), axis=0)
    w = int(0.4 * SR)
    if len(y) < w:
        y = np.vstack([y, np.zeros((w - len(y), y.shape[1]))])
    power = np.cumsum(np.vstack([np.zeros((1, y.shape[1])), y ** 2]), axis=0)
    hop = int(0.01 * SR)
    starts = np.arange(0, len(y) - w + 1, hop)
    ms = ((power[starts + w] - power[starts]) / w).sum(axis=1)
    return float(-0.691 + 10 * np.log10(ms.max() + 1e-20))


def peak_db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.abs(x).max() + 1e-12))
