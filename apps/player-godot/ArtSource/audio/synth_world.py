"""世界音效 8 条（sfx.*）的取材、拼接与原创合成。

核心职责：建筑放置/拆除、铁门、盖章、雪地脚步以 Kenney 与 OpenGameArt 的 CC0 拟音为素材拼接；
无线电、出发汽笛、中继功率切换用原创合成（无线电与中继叠入 CC0 开关/继电器咔哒），
写入 ArtSource/audio/src/<id>.wav（单声道 48 kHz 浮点）与来源登记 <id>.json。
交互契约：python synth_world.py [id ...]；不带参数生成全部 8 条；固定种子，输出逐样本确定。
首尾静音修剪与峰值归一由 build_audio.py 完成。
约束与禁忌：只读取 audiolib.PACKS 中登记的 CC0 素材；输出一律单声道（空间化由引擎负责）；不写 Player.Godot 目录。
"""

from __future__ import annotations

import sys

import numpy as np
from scipy.signal import fftconvolve

import audiolib as A

SCRIPT = "synth_world.py"
INTERFACE_AUDIO = "kenney/kenney_interface-sounds/Audio/"
R = "kenney/kenney_rpg-audio/Audio/"
M = "kenney/kenney_impact-sounds/Audio/"


def norm(x: np.ndarray) -> np.ndarray:
    return x / (np.abs(x).max() + 1e-12)


def mono_space(x: np.ndarray, rng, t60: float, wet: float, lp_hz: float = 4000.0) -> np.ndarray:
    ir = A.reverb_ir(rng, t60, lp_hz=lp_hz, predelay=0.012, channels=1)[:, 0]
    return np.pad(x, (0, len(ir) - 1)) + wet * fftconvolve(x, ir)


def build_place(rng):
    """金属卡扣咔嗒 + 木料落地的闷响。"""
    src = A.Sources(SCRIPT, synthesized=False)
    out = A.silence(0.8)
    A.place(out, norm(src.load(R + "metalLatch.ogg")), 0.0, 0.8)
    A.place(out, norm(src.load(M + "impactPlank_medium_002.ogg")), 0.07, 1.0)
    A.place(out, norm(A.lowpass(src.load(M + "impactWood_medium_001.ogg"), 1800, 2)), 0.085, 0.5)
    return mono_space(out, rng, 0.6, 0.12)[:int(0.8 * A.SR)], src


def build_remove(rng):
    """撬开（木头吱嘎，降调）→ 崩开一声 → 抽走的摩擦。"""
    src = A.Sources(SCRIPT, synthesized=False)
    out = A.silence(0.95)
    A.place(out, norm(A.varispeed(src.load(R + "creak3.ogg"), 0.85)), 0.0, 0.8)
    A.place(out, norm(src.load(M + "impactWood_light_003.ogg")), 0.3, 0.9)
    slide = A.lowpass(A.varispeed(src.load(R + "drawKnife3.ogg"), 0.62), 3500, 2)
    A.place(out, norm(slide), 0.36, 0.45)
    return mono_space(out, rng, 0.5, 0.1)[:int(0.95 * A.SR)], src


def radio_open(rng):
    """按键咔哒 + 一阵带通静电（带随机爆裂）+ 静噪门收尾的短“嚓”。"""
    src = A.Sources(SCRIPT)
    dur = 0.5
    n = int(dur * A.SR)
    static = A.bandpass(rng.standard_normal(n), 450, 3600, 2)
    crackle = np.zeros(n)
    pos = rng.integers(0, n, 140)
    crackle[pos] = rng.standard_normal(140) * 6
    crackle = A.bandpass(crackle, 800, 6000, 2)
    env = A.env_ar(n, 0.004, 0.32)
    gate = 1 - 0.55 * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 23 * np.arange(n) / A.SR + 1.0)))
    hiss = (static * (0.75 + 0.25 * gate) + 0.5 * crackle) * env
    whistle = np.sin(2 * np.pi * np.cumsum(np.linspace(1900, 1350, n)) / A.SR) * A.env_ar(n, 0.01, 0.12) * 0.12
    out = A.silence(dur + 0.05)
    A.place(out, norm(A.highpass(src.load(INTERFACE_AUDIO + "switch_002.ogg", start=0.0, dur=0.08), 200, 2)), 0.0, 0.7)
    A.place(out, norm(hiss + whistle), 0.012, 0.75)
    tail = rng.standard_normal(int(0.05 * A.SR))
    A.place(out, A.bandpass(tail, 1500, 7000, 2) * A.env_ar(len(tail), 0.002, 0.04), dur - 0.06, 0.3)
    return out, src


def dispatch_horn(rng):
    """远处的出发汽笛：两支低音号（降 E3 与 G3，大三度）略带滑音与颤动，远距离低通 + 长混响。"""
    src = A.Sources(SCRIPT)
    dur = 2.3
    n = int(dur * A.SR)
    t = np.arange(n) / A.SR
    bend = 1 - 0.035 * np.exp(-t / 0.09)
    horn = sum(g * A.additive(f, dur, rng, harmonics=18, rolloff=0.9, cutoff=1100, detune_cents=9, voices=2,
                              vibrato=(4.6, 5.0), bend=bend)
               for f, g in ((155.56, 1.0), (196.0, 0.7)))
    breath = A.bandpass(rng.standard_normal(n), 500, 2500, 2) * 0.04
    horn = (norm(horn) + breath) * A.swell(n, 0.22, 0.55)
    horn = A.lowpass(horn, 1500, 2)
    far = A.reverb_ir(rng, 3.2, lp_hz=2200, predelay=0.06, channels=1)[:, 0]
    out = 0.45 * np.pad(horn, (0, len(far) - 1)) + fftconvolve(horn, far)
    return A.fade(out[:int(3.0 * A.SR)], 0.0, 0.6), src


def relay_shift(rng):
    """中继功率切换：继电器两声咔哒，随后低频嗡鸣先下沉再抬升并稳定（55→47→58→55 Hz）。"""
    src = A.Sources(SCRIPT)
    dur = 1.8
    n = int(dur * A.SR)
    t = np.arange(n) / A.SR
    bend = np.interp(t, [0, 0.15, 0.55, 1.1, dur], [1.0, 0.86, 0.86, 1.06, 1.0])
    hum = A.additive(55.0, dur, rng, harmonics=12, rolloff=1.1, cutoff=600, detune_cents=3, voices=2, bend=bend)
    whine = A.additive(440.0, dur, rng, harmonics=3, rolloff=2.0, cutoff=3000, detune_cents=2, voices=1, bend=bend)
    level = np.interp(t, [0, 0.12, 0.5, 1.0, dur], [0.25, 0.15, 0.6, 1.0, 0.8])
    body = (norm(hum) + 0.08 * norm(whine)) * level * A.swell(n, 0.05, 0.4)
    clicks = norm(A.highpass(src.load(R + "metalClick.ogg"), 300, 2))
    out = A.silence(dur)
    A.place(out, 0.8 * body, 0.0)
    A.place(out, 0.9 * clicks, 0.0)
    return out, src


def step_snow(rng):
    src = A.Sources(SCRIPT, synthesized=False)
    return A.highpass(src.load(M + "footstep_snow_000.ogg"), 70, 2), src


def door_metal(rng):
    """铁门：门闩一响、铰链吱呀（降调）、合上时的铁板撞击与门闩回落。"""
    src = A.Sources(SCRIPT, synthesized=False)
    dur = 1.9
    out = A.silence(dur)
    A.place(out, norm(src.load(R + "metalLatch.ogg")), 0.0, 0.6)
    hinge = A.bandpass(A.varispeed(src.load(R + "creak2.ogg"), 0.8), 250, 5000, 2)
    A.place(out, norm(hinge), 0.08, 0.45)
    A.place(out, norm(src.load(M + "impactMetal_heavy_003.ogg")), 1.02, 0.7)
    A.place(out, norm(A.varispeed(src.load(M + "impactPlate_heavy_002.ogg"), 0.85)), 1.02, 0.6)
    A.place(out, norm(src.load(R + "metalClick.ogg", dur=0.12)), 1.07, 0.35)
    return mono_space(out, rng, 0.9, 0.18)[:int(dur * A.SR)], src


def save_stamp(rng):
    """盖章：橡皮章的闷击 + 纸面拍落。"""
    src = A.Sources(SCRIPT, synthesized=False)
    out = A.silence(0.45)
    A.place(out, norm(A.lowpass(src.load(M + "impactPunch_medium_001.ogg"), 3000, 2)), 0.0, 0.85)
    A.place(out, norm(src.load(R + "bookPlace1.ogg")), 0.004, 0.6)
    return out, src


CUES = {
    "sfx.build.place": (build_place, 3101), "sfx.build.remove": (build_remove, 3102),
    "sfx.radio.open": (radio_open, 3103), "sfx.dispatch.horn": (dispatch_horn, 3104),
    "sfx.relay.shift": (relay_shift, 3105), "sfx.step.snow": (step_snow, 3106),
    "sfx.door.metal": (door_metal, 3107), "sfx.save.stamp": (save_stamp, 3108),
}


def main(ids: list[str]) -> None:
    for cue_id in ids or list(CUES):
        builder, seed = CUES[cue_id]
        audio, src = builder(np.random.default_rng(seed))
        A.save_cue(cue_id, audio, src)


if __name__ == "__main__":
    main(sys.argv[1:])
