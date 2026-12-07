"""冬季氛围乐 mus.winter.theme 的原创合成。

核心职责：用 D 音持续低音、八个调式和声块的慢起慢收垫音、稀疏的金属棒/钟击、弓弦泛音与低频金属共鸣，
合成一首 150 秒、无旋律钩子的冷峻氛围乐，写入 ArtSource/audio/src/mus.winter.theme.wav 与来源登记 json。
交互契约：python synth_music.py；固定种子，输出逐样本确定。持续低音的频率量化到 1/150 Hz 的整数倍
（每循环整数周期），所有音符作为事件环形放置，混响环形卷积，因此循环接缝样本级连续。
约束与禁忌：不使用外部素材；不写可识别的旋律动机（击音只取当前和声的和弦音、随机间隔、最多两音一组）；
不做最终响度归一（由 build_audio.py 统一到 -20 LUFS）；不写 Player.Godot 目录。
"""

from __future__ import annotations

import numpy as np
import pyloudnorm as pyln

import audiolib as A

SCRIPT = "synth_music.py"
CUE_ID = "mus.winter.theme"
L = 150.0
SECTION = L / 8
METER = pyln.Meter(A.SR)
SEMITONE = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
# (低音, 上方声部) —— 全部取自 D 多利亚调式，D 持续音贯穿
CHORDS = [
    ("D2", ["A2", "E3", "F3", "C4"]),
    ("D2", ["G2", "D3", "A3", "C4"]),
    ("C2", ["G2", "E3", "A3", "D4"]),
    ("D2", ["A2", "F3", "C4", "E4"]),
    ("Bb1", ["F2", "D3", "A3", "C4"]),
    ("G1", ["D2", "Bb2", "F3", "A3"]),
    ("A1", ["E2", "G2", "D3", "E3"]),
    ("D2", ["A2", "D3", "E3", "A3"]),
]
BAR_PARTIALS = [(1.0, 1.0, 5.0), (2.756, 0.45, 3.0), (5.404, 0.2, 1.6), (8.933, 0.08, 0.9)]


def hz(note: str) -> float:
    letter, rest = note[0], note[1:]
    semi = SEMITONE[letter]
    if rest.startswith("b"):
        semi, rest = semi - 1, rest[1:]
    return 440.0 * 2 ** ((semi + 12 * (int(rest) - 4)) / 12)


def at_lufs(x: np.ndarray, lufs: float) -> np.ndarray:
    return x * 10 ** ((lufs - METER.integrated_loudness(x)) / 20)


def at_momentary(x: np.ndarray, lufs: float) -> np.ndarray:
    return x * 10 ** ((lufs - A.momentary_max(x)) / 20)


def chord_at(seconds: float) -> tuple[str, list[str]]:
    return CHORDS[int((seconds % L) // SECTION)]


def drone(n: int, rng) -> np.ndarray:
    t = np.arange(n) / A.SR
    out = np.zeros((n, 2))
    for note, gain in (("D1", 1.0), ("D2", 0.55), ("A2", 0.18)):
        f = round(hz(note) * L) / L
        am = 1 + 0.2 * A.periodic_lfo(n, rng, 1, 5)
        for ch in range(2):
            ph = rng.uniform(0, 2 * np.pi)
            out[:, ch] += gain * am * (np.sin(2 * np.pi * f * t + ph) + 0.12 * np.sin(4 * np.pi * f * t + ph))
    return out


def pad(n: int, rng) -> np.ndarray:
    out = np.zeros((n, 2))
    dur = SECTION + 8.0
    for i, (bass, upper) in enumerate(CHORDS):
        cutoff = rng.uniform(650, 1250)
        notes = [(bass, 0.55, 0.0)] + [(u, 0.8 - 0.08 * k, (k - 1.5) * 0.45) for k, u in enumerate(upper)]
        for note, gain, position in notes:
            tone = A.additive(hz(note), dur, rng, harmonics=10, rolloff=1.6, cutoff=cutoff, detune_cents=7.0)
            tone *= A.swell(len(tone), 7.0, 8.0)
            A.place(out, A.pan(tone, position), i * SECTION - 2.0 + rng.uniform(0, 1.5), gain)
    return out


def bells(n: int, rng) -> np.ndarray:
    out = np.zeros((n, 2))
    t = rng.uniform(0, 4)
    while t < L - 3:
        _, upper = chord_at(t)
        pcs = sorted({u[:-1] for u in upper})
        note = f"{pcs[int(rng.integers(0, len(pcs)))]}{int(rng.choice([5, 5, 6]))}"
        hit = A.modal(hz(note), BAR_PARTIALS, 7.0, rng, t60_scale=rng.uniform(0.8, 1.3), beat_hz=0.6,
                      strike=0.15, brightness=0.8)
        A.place(out, A.pan(hit, rng.uniform(-0.7, 0.7)), t, rng.uniform(0.35, 1.0))
        if rng.random() < 0.3:
            other = f"{pcs[int(rng.integers(0, len(pcs)))]}{5}"
            echo = A.modal(hz(other), BAR_PARTIALS, 7.0, rng, beat_hz=0.6, strike=0.1, brightness=0.8)
            A.place(out, A.pan(echo, rng.uniform(-0.7, 0.7)), t + rng.uniform(0.0, 0.25), rng.uniform(0.25, 0.6))
        t += rng.uniform(6.0, 15.0)
    return out


def bowed(n: int, rng) -> np.ndarray:
    out = np.zeros((n, 2))
    for i in range(6):
        t0 = L * (i + rng.uniform(0, 0.6)) / 6
        _, upper = chord_at(t0 + 4.0)
        note = upper[int(rng.integers(1, len(upper)))][:-1] + str(int(rng.choice([5, 6])))
        tone = A.additive(hz(note), 13.0, rng, harmonics=4, rolloff=3.0, cutoff=4000, detune_cents=3.0,
                          voices=2, vibrato=(4.8, 6.0))
        A.place(out, A.pan(tone * A.swell(len(tone), 4.5, 5.5), rng.uniform(-0.8, 0.8)), t0)
    return out


def metal_swell(n: int, rng) -> np.ndarray:
    """低频金属共鸣：板的非谐分音持续发声，缓起缓收，像远处被风“弓擦”的铁板。"""
    out = np.zeros((n, 2))
    for i in range(3):
        dur = rng.uniform(9, 13)
        m = int(dur * A.SR)
        tt = np.arange(m) / A.SR
        f0 = hz("D3") * rng.choice([1.0, 1.5, 0.75])
        tone = sum(a * np.sin(2 * np.pi * f0 * r * tt + rng.uniform(0, 2 * np.pi))
                   * (1 + 0.3 * np.sin(2 * np.pi * rng.uniform(0.1, 0.4) * tt))
                   for r, a, _ in A.PLATE_PARTIALS[:5])
        A.place(out, A.pan(tone * A.swell(m, dur * 0.45, dur * 0.45), rng.uniform(-0.5, 0.5)),
                L * (i + rng.uniform(0.1, 0.7)) / 3)
    return out


def main() -> None:
    rng = np.random.default_rng(2964)
    n = int(L * A.SR)
    src = A.Sources(SCRIPT)
    low = at_lufs(drone(n, rng), -31)
    body = at_lufs(pad(n, rng), -25)
    hits = at_momentary(bells(n, rng), -27)
    strings = at_momentary(bowed(n, rng), -31)
    metal = at_momentary(metal_swell(n, rng), -35)
    air = A.periodic_noise(n, rng, A.shape_mul(A.shape_hp(1800, 2), A.shape_lp(5500, 2)), 2)
    air = at_lufs(air * (0.5 + 0.5 * A.periodic_lfo(n, rng, 2, 8))[:, None], -43)
    ir = A.reverb_ir(rng, 6.0, lp_hz=5200, predelay=0.03, hf_ratio=0.5)
    send = 0.35 * body + 0.9 * hits + 0.7 * strings + 0.7 * metal
    wet = A.convolve(send, ir, circular=True)
    mix = low + 0.8 * body + 0.35 * hits + 0.4 * strings + 0.4 * metal + air + 0.9 * wet
    mix *= (10 ** (1.5 * A.periodic_lfo(n, rng, 1, 3) / 20))[:, None]
    power = (mix ** 2).mean(axis=0)
    mix *= np.sqrt(power.mean() / power)  # 随机声像造成的左右总功率偏差拉平
    A.save_cue(CUE_ID, mix, src)


if __name__ == "__main__":
    main()
