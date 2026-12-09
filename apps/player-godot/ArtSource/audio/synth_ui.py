"""界面音效 12 条（ui.*）的取材、剪辑与原创合成。

核心职责：机械类界面音（点击、悬停、开关、翻页、钱币）取自 Kenney CC0 素材并做滤波/变速；音调类界面音
（确认、取消、警告、通知）与仪式音（通过、否决、丧钟）用模态合成原创，部分叠入 CC0 木槌/撞击声，
写入 ArtSource/audio/src/<id>.wav（单声道 48 kHz 浮点）与来源登记 <id>.json。
交互契约：python synth_ui.py [id ...]；不带参数生成全部 12 条；固定种子，输出逐样本确定。
首尾静音修剪、峰值归一与时长检查由 build_audio.py 完成，本脚本只保证声音内容与大致长度
（普通界面音 ≤ 0.6 s，ui.pass / ui.veto / ui.knell ≤ 2.5 s）。
约束与禁忌：只读取 audiolib.PACKS 中登记的 CC0 素材；输出一律单声道；不写 Player.Godot 目录。
"""

from __future__ import annotations

import sys

import numpy as np
from scipy.signal import fftconvolve

import audiolib as A

SCRIPT = "synth_ui.py"
INTERFACE_AUDIO = "kenney/kenney_interface-sounds/Audio/"
U = "kenney/kenney_ui-audio/Audio/"
R = "kenney/kenney_rpg-audio/Audio/"
M = "kenney/kenney_impact-sounds/Audio/"
STEEL = [(1.0, 1.0, 0.45), (2.756, 0.35, 0.22), (5.404, 0.12, 0.1)]  # 短促的冷钢片分音


def norm(x: np.ndarray) -> np.ndarray:
    return x / (np.abs(x).max() + 1e-12)


def mono_room(x: np.ndarray, rng, t60: float, wet: float) -> np.ndarray:
    """单声道小房间感：取 IR 单声道卷积后与干声混合。"""
    ir = A.reverb_ir(rng, t60, lp_hz=4500, predelay=0.008, channels=1)[:, 0]
    return np.pad(x, (0, len(ir) - 1)) + wet * fftconvolve(x, ir)


def ui_click(rng):
    src = A.Sources(SCRIPT, synthesized=False)
    return A.highpass(src.load(U + "click3.ogg"), 150, 2), src


def ui_hover(rng):
    src = A.Sources(SCRIPT, synthesized=False)
    return A.highpass(src.load(INTERFACE_AUDIO + "tick_002.ogg"), 600, 2), src


def ui_toggle(rng):
    src = A.Sources(SCRIPT, synthesized=False)
    x = src.load(INTERFACE_AUDIO + "switch_004.ogg")
    return A.highpass(x, 120, 2), src


def ui_page(rng):
    src = A.Sources(SCRIPT, synthesized=False)
    x = src.load(R + "bookFlip1.ogg")
    return A.cut(A.highpass(x, 180, 2), 0.36, 0.77, 0.03, 0.06), src


def ui_coin(rng):
    src = A.Sources(SCRIPT, synthesized=False)
    return A.highpass(src.load(R + "handleCoins2.ogg"), 300, 2), src


def two_tone(rng, f1: float, f2: float, gap: float, dur: float, t60: float, brightness: float) -> np.ndarray:
    parts = [(r, a, t * t60 / 0.45) for r, a, t in STEEL]
    out = A.silence(dur)
    A.place(out, A.modal(f1, parts, dur, rng, beat_hz=1.5, strike=0.3, brightness=brightness), 0.0)
    A.place(out, A.modal(f2, parts, dur - gap, rng, beat_hz=1.5, strike=0.3, brightness=brightness), gap, 0.85)
    return out


def ui_confirm(rng):
    src = A.Sources(SCRIPT)
    tones = two_tone(rng, 587.33, 880.0, 0.075, 0.5, 0.42, 0.9)
    click = norm(A.highpass(src.load(U + "click1.ogg"), 200, 2))
    out = 0.8 * norm(tones)
    A.place(out, click, 0.0, 0.35)
    return A.fade(out, 0, 0.08), src


def ui_cancel(rng):
    src = A.Sources(SCRIPT)
    tones = A.lowpass(two_tone(rng, 440.0, 293.66, 0.07, 0.38, 0.25, 0.6), 2500, 2)
    return A.fade(norm(tones), 0, 0.06), src


def ui_warning(rng):
    """两声短促的工业蜂鸣：方波奇次谐波 + 带通，第二声略低。"""
    src = A.Sources(SCRIPT)
    out = A.silence(0.36)
    for i, f in enumerate((415.3, 392.0)):
        m = int(0.105 * A.SR)
        tone = A.additive(f, m / A.SR, rng, harmonics=15, rolloff=1.0, cutoff=2600, detune_cents=10,
                          voices=2, odd_only=True)
        env = A.swell(m, 0.004, 0.025)
        A.place(out, A.bandpass(tone * env, 280, 3200, 2), i * 0.16)
    return A.fade(norm(out), 0, 0.03), src


def ui_notify(rng):
    src = A.Sources(SCRIPT)
    parts = [(1.0, 1.0, 0.7), (2.0, 0.25, 0.4), (2.92, 0.12, 0.25), (4.1, 0.05, 0.12)]
    out = A.silence(0.58)
    A.place(out, A.modal(1174.66, parts, 0.58, rng, beat_hz=2.0, strike=0.15, brightness=0.8), 0.0)
    A.place(out, A.modal(880.0, parts, 0.5, rng, beat_hz=2.0, strike=0.1, brightness=0.8), 0.06, 0.55)
    return A.fade(norm(out), 0.0, 0.1), src


def ui_pass(rng):
    """表决通过：木槌一记 + 两口钟（D 与 A，纯五度）齐鸣，钟声带轻微拍音，2.4 秒内收尾。"""
    src = A.Sources(SCRIPT)
    dur = 2.4
    gavel = norm(A.lowpass(src.load(M + "impactWood_heavy_002.ogg"), 5000, 2))
    bell_d = A.modal(293.66, A.BELL_PARTIALS, dur, rng, t60_scale=0.35, beat_hz=0.8, strike=0.4)
    bell_a = A.modal(440.0, A.BELL_PARTIALS, dur, rng, t60_scale=0.3, beat_hz=0.9, strike=0.4)
    out = A.silence(dur)
    A.place(out, 0.9 * gavel, 0.0)
    A.place(out, norm(bell_d) * 0.55, 0.03)
    A.place(out, norm(bell_a) * 0.4, 0.05)
    out = mono_room(out, rng, 1.4, 0.25)[:int(dur * A.SR)]
    return A.fade(norm(out), 0.0, 0.5), src


def ui_veto(rng):
    """否决：沉重的铁板撞击（降调）+ 低音区小二度不协和长音 + 低钟余响。"""
    src = A.Sources(SCRIPT)
    dur = 2.0
    slam = norm(A.lowpass(A.varispeed(src.load(M + "impactPlate_heavy_001.ogg"), 0.72), 2500, 2))
    n = int(dur * A.SR)
    drone = sum(A.additive(f, dur, rng, harmonics=12, rolloff=1.2, cutoff=420, detune_cents=4, voices=2)
                for f in (73.42, 77.78))
    drone = norm(drone) * A.env_ar(n, 0.03, 1.7)
    bell = norm(A.modal(146.83, A.BELL_PARTIALS, dur, rng, t60_scale=0.3, beat_hz=0.5, strike=0.2))
    out = A.silence(dur)
    A.place(out, slam, 0.0)
    A.place(out, 0.75 * drone, 0.01)
    A.place(out, 0.35 * A.lowpass(bell, 1600, 2), 0.02)
    out = mono_room(out, rng, 1.6, 0.3)[:n]
    return A.fade(norm(out), 0.0, 0.45), src


def ui_knell(rng):
    """丧钟：单口低钟（标称 D3，哼音 D2），敲击噪声 + 小三度钟的分音，2.5 秒内淡出。"""
    src = A.Sources(SCRIPT)
    dur = 2.5
    bell = A.modal(146.83, A.BELL_PARTIALS, dur + 0.5, rng, t60_scale=0.85, beat_hz=0.6, strike=0.5,
                   brightness=0.85)
    thud = A.lowpass(rng.standard_normal(int(0.08 * A.SR)), 260, 2)
    thud *= A.env_ar(len(thud), 0.002, 0.06)
    out = norm(bell)
    out[:len(thud)] += 0.4 * norm(thud)
    out = mono_room(out, rng, 2.2, 0.3)[:int(dur * A.SR)]
    return A.fade(norm(out), 0.0, 0.7), src


CUES = {
    "ui.click": (ui_click, 2101), "ui.hover": (ui_hover, 2102), "ui.toggle": (ui_toggle, 2103),
    "ui.confirm": (ui_confirm, 2104), "ui.cancel": (ui_cancel, 2105), "ui.warning": (ui_warning, 2106),
    "ui.pass": (ui_pass, 2107), "ui.veto": (ui_veto, 2108), "ui.knell": (ui_knell, 2109),
    "ui.page": (ui_page, 2110), "ui.coin": (ui_coin, 2111), "ui.notify": (ui_notify, 2112),
}


def main(ids: list[str]) -> None:
    for cue_id in ids or list(CUES):
        builder, seed = CUES[cue_id]
        audio, src = builder(np.random.default_rng(seed))
        A.save_cue(cue_id, audio, src)


if __name__ == "__main__":
    main(sys.argv[1:])
