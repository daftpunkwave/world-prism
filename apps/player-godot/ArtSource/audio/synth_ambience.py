"""冬季环境三层与暴风雪的原创合成（混入少量 CC0 现场素材）。

核心职责：用周期噪声、时变带通、模态合成与环形事件放置生成 amb.winter.base / amb.winter.city /
amb.winter.life / amb.weather.blizzard 四条立体声无缝循环素材，写入 ArtSource/audio/src/<id>.wav 与来源登记 <id>.json。
交互契约：python synth_ambience.py [id ...]；不带参数时生成全部四条；同一脚本与素材下输出逐样本确定。
循环长度固定（96/84/72/90 秒，互不整除以免叠层同步重复）；连续层以循环长度为周期合成，事件环形放置，
混响环形卷积，长录音底噪用等功率交叉淡化成环，因此首尾样本天然连续。
约束与禁忌：只读取 audiolib.PACKS 中登记的 CC0 素材；不做最终响度归一（由 build_audio.py 负责）；
不写 Player.Godot 目录；不引入旋律性内容。
"""

from __future__ import annotations

import sys

import numpy as np
import pyloudnorm as pyln

import audiolib as A

SCRIPT = "synth_ambience.py"
METER = pyln.Meter(A.SR)
K = "kenney/kenney_impact-sounds/Audio/"
OGA = "opengameart/"


def at_lufs(x: np.ndarray, lufs: float) -> np.ndarray:
    return x * 10 ** ((lufs - METER.integrated_loudness(x)) / 20)


def at_momentary(x: np.ndarray, lufs: float) -> np.ndarray:
    return x * 10 ** ((lufs - A.momentary_max(x)) / 20)


def gust_curve(n: int, rng, kmin: int, kmax: int, tilt: float, power: float) -> np.ndarray:
    g = 0.5 + 0.5 * A.periodic_lfo(n, rng, kmin, kmax, tilt)
    return np.clip(g, 0, 1) ** power


def wind_body(n: int, rng, gust: np.ndarray, dark_lp: float, bright_lp: float, hp: float) -> np.ndarray:
    """风的宽带主体：暗层随阵风线性起伏，亮层只在阵风强时出现；左右部分相关。"""
    out = np.zeros((n, 2))
    for lp, weight in ((dark_lp, 0.4 + 0.6 * gust), (bright_lp, gust ** 2)):
        shape = A.shape_mul(A.shape_pink(), A.shape_lp(lp, 2), A.shape_hp(hp, 2))
        body = 0.75 * A.periodic_noise(n, rng, shape, 2) + 0.5 * A.periodic_noise(n, rng, shape)[:, None]
        out += body * weight[:, None]
    return out


def wind_howl(n: int, rng, gust: np.ndarray, f_lo: float, f_hi: float, q: float, spread: float = 0.35) -> np.ndarray:
    """阵风越强，共振中心频率越高（呼啸音调随风上扬）；两声道阵风错开 spread 秒。"""
    out = np.zeros((n, 2))
    for ch in range(2):
        g = np.roll(gust, int(ch * spread * A.SR))
        fc = f_lo * (f_hi / f_lo) ** g
        x = A.periodic_noise(n, rng, A.shape_pink())
        out[:, ch] = A.sweep_bandpass(x, fc, q) * (0.15 + 0.85 * g)
    return out


def grains(n: int, rng, rate: float, env: np.ndarray, hp: float) -> np.ndarray:
    """雪粒：稀疏随机脉冲（强度随阵风）卷积 1.5 ms 噪声颗粒，环形卷积后高通。"""
    out = np.zeros((n, 2))
    k = int(0.0015 * A.SR)
    for ch in range(2):
        count = int(rate * n / A.SR)
        pos = rng.integers(0, n, count)
        imp = np.zeros(n)
        np.add.at(imp, pos, rng.exponential(1.0, count) * env[pos] * rng.choice([-1.0, 1.0], count))
        kernel = rng.standard_normal(k) * A.decay(k, 0.001)
        y = np.fft.irfft(np.fft.rfft(imp) * np.fft.rfft(kernel, n), n)
        out[:, ch] = A.circ_filter(y, A.shape_mul(A.shape_hp(hp, 2), A.shape_lp(11000, 2)))
    return out


def metal_groan(rng, dur: float) -> np.ndarray:
    """远处受风力的铁件呻吟：非谐分音 + 缓慢滑音 + 粘滑摩擦造成的颤动。"""
    n = int(dur * A.SR)
    t = np.arange(n) / A.SR
    f0 = rng.uniform(62, 118)
    drift = 1 + rng.uniform(-0.07, 0.07) * t / dur + 0.012 * np.sin(2 * np.pi * rng.uniform(0.15, 0.5) * t)
    phase = 2 * np.pi * np.cumsum(f0 * drift) / A.SR
    y = sum(a * np.sin(r * phase + rng.uniform(0, 2 * np.pi))
            for r, a in ((1.0, 1.0), (2.31, 0.55), (3.87, 0.32), (5.62, 0.18), (7.4, 0.08)))
    rate = rng.uniform(9, 22) * (1 + 0.3 * np.sin(2 * np.pi * rng.uniform(0.3, 0.8) * t))
    stick = (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(rate) / A.SR)) ** 6
    y = y * (0.35 + 0.65 * stick) * A.swell(n, dur * 0.4, dur * 0.45)
    return A.lowpass(A.highpass(y, 45, 2), 1500, 2)


def dry_wet(x: np.ndarray, ir: np.ndarray, position: float, dry: float) -> np.ndarray:
    """单声道事件：声像定位的直达声 + 立体声混响尾巴。"""
    wet = A.convolve(x, ir)
    direct = A.pan(np.pad(x, (0, len(wet) - len(x))), position)
    return dry * direct + wet


def sheet_rattle(src: A.Sources, rng) -> np.ndarray:
    """被阵风掀动的铁皮：4–8 下快速连击，逐下减弱。"""
    buf = np.zeros(int(2.0 * A.SR))
    t = 0.0
    for i in range(int(rng.integers(4, 9))):
        hit = src.load(f"{K}impactPlate_light_00{rng.integers(0, 5)}.ogg")
        A.place(buf, A.varispeed(hit, rng.uniform(0.55, 0.78)), t, 0.82 ** i * rng.uniform(0.6, 1.0))
        t += rng.uniform(0.045, 0.13)
    return A.lowpass(buf, 2400, 2)


# ---------------------------------------------------------------- 四条环境

def winter_base(rng) -> tuple[np.ndarray, A.Sources]:
    src = A.Sources(SCRIPT)
    L = 96.0
    n = int(L * A.SR)
    gust = gust_curve(n, rng, 3, 40, 1.1, 1.4)
    body = at_lufs(wind_body(n, rng, gust, 420, 1300, 45), -24)
    howl = at_lufs(wind_howl(n, rng, gust, 210, 640, 6.0), -31)
    howl2 = at_lufs(wind_howl(n, rng, gust ** 2, 430, 1150, 11.0, 0.6), -36)
    snow = at_lufs(grains(n, rng, 450, 0.3 + 0.7 * gust, 2800), -35)
    far = A.reverb_ir(rng, 3.8, lp_hz=2600, predelay=0.04)
    events = np.zeros((n, 2))
    for i in range(5):
        groan = dry_wet(metal_groan(rng, rng.uniform(2.8, 5.2)), far, rng.uniform(-0.6, 0.6), 0.4)
        A.place(events, at_momentary(groan, -23 - rng.uniform(0, 3)), L * (i + rng.uniform(0.1, 0.8)) / 5)
    for i in range(4):
        rattle = dry_wet(sheet_rattle(src, rng), far, rng.uniform(-0.8, 0.8), 0.4)
        A.place(events, at_momentary(rattle, -29 - rng.uniform(0, 4)), L * (i + rng.uniform(0.2, 0.9)) / 4)
    return body + howl + howl2 + snow + events, src


def winter_city(rng) -> tuple[np.ndarray, A.Sources]:
    src = A.Sources(SCRIPT)
    L = 84.0
    n = int(L * A.SR)
    t = np.arange(n) / A.SR
    # 中继低频：55 Hz 基频（每循环 4620 整周）+ 失谐 10/L Hz 的第二机组产生 8.4 秒拍频
    hum = np.zeros((n, 2))
    harmonics = ((1, 1.0), (2, 0.75), (3, 0.6), (4, 0.45), (5, 0.2), (6, 0.26), (8, 0.11), (10, 0.05),
                 (15, 0.016), (17, 0.011))
    for f0, unit_gain in ((55.0, 1.0), (55.0 + 10.0 / L, 0.45)):
        for h, a in harmonics:
            am = 1 + 0.25 * A.periodic_lfo(n, rng, 2, 10)
            base = rng.uniform(0, 2 * np.pi)
            for ch in range(2):
                ph = base if h <= 2 else rng.uniform(0, 2 * np.pi)
                hum[:, ch] += unit_gain * a * am * np.sin(2 * np.pi * f0 * h * t + ph)
    hum *= (10 ** (3.0 * A.periodic_lfo(n, rng, 1, 4) / 20))[:, None]
    hum = at_lufs(hum, -25)
    hiss = A.periodic_noise(n, rng, A.shape_mul(A.shape_hp(1400, 2), A.shape_lp(5200, 2)), 2)
    hiss = at_lufs(hiss * (0.6 + 0.4 * A.periodic_lfo(n, rng, 2, 12))[:, None], -42)
    # 远处水泵：周期 2.1 秒（每循环 40 拍），重击—泄气—金属咔哒
    cycles = int(round(L / 2.1))
    period = L / cycles
    pump = np.zeros(n)
    clanks = [A.varispeed(src.load(f"{K}impactMetal_light_00{i}.ogg"), 0.55) for i in range(5)]
    for c in range(cycles):
        t0 = c * period + rng.normal(0, 0.006)
        g = 10 ** (rng.normal(0, 1.0) / 20)
        m = int(0.6 * A.SR)
        thump = np.sin(2 * np.pi * 46 * np.arange(m) / A.SR) * A.env_ar(m, 0.004, 0.32)
        thump += 0.6 * A.lowpass(rng.standard_normal(m), 220, 2) * A.env_ar(m, 0.002, 0.07)
        A.place(pump, thump, t0, g)
        m = int(0.75 * A.SR)
        A.place(pump, A.bandpass(rng.standard_normal(m), 320, 1300, 2) * A.swell(m, 0.25, 0.45), t0 + 0.55, 0.22 * g)
        A.place(pump, clanks[c % 5] / np.abs(clanks[c % 5]).max(), t0 + 1.05, 0.28 * g)
    pump = A.circ_filter(pump, A.shape_mul(A.shape_lp(1100, 2), A.shape_hp(30, 2)))
    pump = A.convolve(pump, A.reverb_ir(rng, 2.6, lp_hz=2200, predelay=0.03), circular=True)
    pump = at_lufs(pump, -31)
    # 模糊的远处人声与敲击
    crowd = A.bandpass(src.load(OGA + "crowd-shoutingspeaking-ambience/crowd_shouting_0.ogg"), 170, 850, 2)
    voices = np.zeros((n, 2))
    for i in range(7):
        seg = rng.uniform(3.0, 6.5)
        st = rng.uniform(0, len(crowd) / A.SR - seg)
        A.place(voices, A.pan(A.cut(crowd, st, st + seg, 1.2, 1.8), rng.uniform(-0.7, 0.7)),
                L * (i + rng.uniform(0, 0.6)) / 7, 10 ** (-rng.uniform(0, 6) / 20))
    voices = 0.25 * voices + A.convolve(voices, A.reverb_ir(rng, 3.2, lp_hz=1800, predelay=0.05), circular=True)
    voices = at_momentary(voices, -35)
    knocks = np.zeros((n, 2))
    for s in range(5):
        t0 = L * (s + rng.uniform(0, 0.7)) / 5
        name = rng.choice(["impactMetal_medium", "impactPlate_medium"])
        hit = src.load(f"{K}{name}_00{rng.integers(0, 5)}.ogg")
        p = rng.uniform(-0.8, 0.8)
        interval = rng.uniform(0.42, 0.66)
        for h in range(int(rng.integers(3, 7))):
            A.place(knocks, A.pan(A.varispeed(hit, rng.uniform(0.8, 0.95)), p),
                    t0 + h * interval + rng.normal(0, 0.015), rng.uniform(0.6, 1.0))
    knocks = A.circ_filter(knocks, A.shape_lp(2300, 2))
    knocks = 0.2 * knocks + A.convolve(knocks, A.reverb_ir(rng, 2.8, lp_hz=2400, predelay=0.04), circular=True)
    knocks = at_momentary(knocks, -33)
    return hum + hiss + pump + voices + knocks, src


def winter_life(rng) -> tuple[np.ndarray, A.Sources]:
    src = A.Sources(SCRIPT)
    L = 72.0
    n = int(L * A.SR)
    hh = OGA + "general-household-sound-effects/"
    # 食堂灶台底噪：60 秒录音取两段等功率拼接到 L+4 秒以上，再交叉淡化成环
    a = src.load(hh + "fryingpan01.wav", mono=False, start=3.0, dur=40.0)
    b = src.load(hh + "fryingpan01.wav", mono=False, start=17.0, dur=42.0)
    k = int(3.0 * A.SR)
    theta = np.linspace(0, np.pi / 2, k)[:, None]
    pan_bed = np.vstack([a[:-k], a[-k:] * np.cos(theta) + b[:k] * np.sin(theta), b[k:]])
    bed = A.loop_xfade(A.highpass(A.lowpass(pan_bed, 6500, 2), 120, 2), L, 4.0)
    room = A.reverb_ir(rng, 1.1, lp_hz=5000, predelay=0.015)
    bed = at_lufs(0.6 * bed + A.convolve(A.to_mono(bed), room, circular=True), -37)
    ev = np.zeros((n, 2))
    # 锅碗：餐具录音里挑有瞬态的片段 + Kenney 金属锅
    for name, start in (("forkonplate01.wav", 96.0), ("clangingglass01.wav", 35.0)):
        clip = src.load(hh + name, start=start, dur=20.0)
        regions = [r for r in A.active_regions(clip, -14, merge_gap=0.12) if r[1] - r[0] < 1.2]
        for i, (a, b) in enumerate(regions[:6]):
            hit = A.cut(clip, max(0.0, a - 0.01), b + 0.25, 0.004, 0.12)
            A.place(ev, A.pan(hit, rng.uniform(-0.5, 0.5)), rng.uniform(0, L), 0.5 * 10 ** (-rng.uniform(0, 6) / 20))
    for i in range(3):
        pot = src.load(f"kenney/kenney_rpg-audio/Audio/metalPot{i + 1}.ogg")
        A.place(ev, A.pan(A.lowpass(pot, 4500, 2), rng.uniform(-0.6, 0.6)), L * (i + rng.uniform(0, 0.8)) / 3, 0.35)
    near = 0.55 * ev + A.convolve(A.to_mono(ev), room, circular=True)
    # 远处：孩子、狗吠
    far_ev = np.zeros((n, 2))
    kids = src.load(OGA + "children-voices/children.wav")
    for i, (a, b) in enumerate(((0.0, 1.9), (3.9, 4.8), (5.8, 6.6))):
        clip = A.lowpass(A.cut(kids, a, b, 0.05, 0.25), 2800, 2)
        A.place(far_ev, A.pan(clip, rng.uniform(-0.8, 0.8)), L * (i + rng.uniform(0.1, 0.7)) / 3, 0.5)
    dog = src.load(OGA + "dog-sounds/x/Dog/Dog 2.wav")
    for i, (a, b) in enumerate(((0.1, 1.0), (8.6, 9.4))):
        clip = A.lowpass(A.cut(dog, a, b, 0.005, 0.1), 2400, 2)
        A.place(far_ev, A.pan(clip, rng.uniform(-0.9, 0.9)), L * (i + rng.uniform(0.2, 0.8)) / 2, 0.7)
    far = 0.2 * far_ev + A.convolve(A.to_mono(far_ev), A.reverb_ir(rng, 2.6, lp_hz=2600, predelay=0.05), circular=True)
    # 雪地脚步经过：声像从一侧移到另一侧，中段最近
    steps = [src.load(f"{OGA}4-dry-snow-steps/x/qubodup-snow_steps_dry/snow_step_dry-0{i}.flac") for i in range(1, 5)]
    steps += [src.load(f"{K}footstep_snow_00{i}.ogg") for i in range(5)]
    steps = [s / np.abs(s).max() for s in steps]
    walk = np.zeros((n, 2))
    for w in range(3):
        count = int(rng.integers(7, 12))
        t0 = L * (w + rng.uniform(0, 0.5)) / 3
        interval = rng.uniform(0.5, 0.6)
        side = rng.choice([-1.0, 1.0])
        for k in range(count):
            u = k / (count - 1)
            g = (0.35 + 0.65 * np.sin(np.pi * u)) * rng.uniform(0.75, 1.0)
            step = A.lowpass(steps[int(rng.integers(0, len(steps)))], 6000, 2)
            A.place(walk, A.pan(step, side * (1.6 * u - 0.8)), t0 + k * interval + rng.normal(0, 0.02), g)
    walk = 0.8 * walk + 0.3 * A.convolve(A.to_mono(walk), room, circular=True)
    door = np.zeros((n, 2))
    dset = OGA + "door-open-door-close-set/x/qubodup-DoorSet/flac/qubodup-"
    for i, (o, c) in enumerate(((3, 4), (7, 9))):
        t0 = L * (i + rng.uniform(0.2, 0.7)) / 2
        p = rng.uniform(-0.7, 0.7)
        A.place(door, A.pan(A.lowpass(src.load(f"{dset}DoorOpen0{o}.flac"), 5000, 2), p), t0)
        A.place(door, A.pan(A.lowpass(src.load(f"{dset}DoorClose0{c}.flac"), 5000, 2), p), t0 + rng.uniform(1.4, 2.2))
    door = 0.5 * door + A.convolve(A.to_mono(door), room, circular=True)
    # 屋里模糊的人声：人群录音分 4 段、两端 4 秒淡入淡出，环形交叠铺满
    crowd = A.bandpass(src.load(OGA + "crowd-shoutingspeaking-ambience/crowd_shouting_0.ogg"), 150, 700, 2)
    murmur = np.zeros(n)
    for i in range(4):
        st = rng.uniform(0, len(crowd) / A.SR - 22.0)
        A.place(murmur, A.cut(crowd, st, st + 22.0, 4.0, 4.0), i * L / 4)
    murmur = at_lufs(A.convolve(murmur, A.reverb_ir(rng, 1.6, lp_hz=1500, predelay=0.03), circular=True), -36)
    mix = (bed + murmur + at_momentary(near, -30) + at_momentary(far, -32) + at_momentary(walk, -31)
           + at_momentary(door, -31))
    return mix, src


def weather_blizzard(rng) -> tuple[np.ndarray, A.Sources]:
    src = A.Sources(SCRIPT)
    L = 90.0
    n = int(L * A.SR)
    t = np.arange(n) / A.SR
    gust = gust_curve(n, rng, 6, 90, 0.8, 1.2)
    roar = at_lufs(wind_body(n, rng, gust, 900, 2600, 30), -22)
    howl = at_lufs(wind_howl(n, rng, gust, 260, 900, 5.0), -27)
    howl2 = at_lufs(wind_howl(n, rng, gust ** 1.5, 520, 1700, 9.0, 0.5), -30)
    whistle = at_lufs(wind_howl(n, rng, gust ** 3, 1300, 2900, 20.0, 0.8), -36)
    slow = A.periodic_lfo(n, rng, 1, 6)
    low = A.periodic_noise(n, rng, A.shape_mul(A.shape_lp(70, 4), A.shape_hp(18, 2)), 2)
    low = low * (0.6 + 0.4 * slow)[:, None]
    sub = np.sin(2 * np.pi * 31.0 * t) * (0.7 + 0.3 * A.periodic_lfo(n, rng, 2, 8))
    pressure = at_lufs(low + 0.8 * sub[:, None], -30)
    snow = at_lufs(grains(n, rng, 1600, 0.2 + 0.8 * gust, 2400), -33)
    tears = np.zeros((n, 2))
    for i in range(22):
        dur = rng.uniform(0.5, 1.4)
        m = int(dur * A.SR)
        tt = np.arange(m) / A.SR
        flap = 1 - 0.5 * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(8, 16) * tt))
        burst = A.bandpass(rng.standard_normal(m), 380, 6000, 2) * A.env_ar(m, 0.035, dur * 0.7) * flap
        A.place(tears, A.pan(burst, rng.uniform(-0.9, 0.9)), L * (i + rng.uniform(0, 1)) / 22,
                10 ** (-rng.uniform(0, 8) / 20))
    tears = at_momentary(tears, -27)
    return roar + howl + howl2 + whistle + pressure + snow + tears, src


CUES = {
    "amb.winter.base": (winter_base, 1101),
    "amb.winter.city": (winter_city, 1102),
    "amb.winter.life": (winter_life, 1103),
    "amb.weather.blizzard": (weather_blizzard, 1104),
}


def main(ids: list[str]) -> None:
    for cue_id in ids or list(CUES):
        builder, seed = CUES[cue_id]
        audio, src = builder(np.random.default_rng(seed))
        A.save_cue(cue_id, audio, src)


if __name__ == "__main__":
    main(sys.argv[1:])
