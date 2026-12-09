# 首版冬季音频响度与循环自检报告

由 `ArtSource/audio/check_audio.py` 于 2026-12-02 对 `Player.Godot/Assets/audio/` 下解码后的运行时 OGG 生成；
所有数值都在解码后的数据上测量（即游戏实际播放的内容），不是在 WAV 源上测量。

测量口径：积分响度为 ITU-R BS.1770-4（pyloudnorm）；瞬时最大为 400 ms K 加权窗、10 ms 步进的最大值；
真峰值为 4 倍过采样后的峰值；直流为各声道均值的最大绝对值；首/尾静音为低于 -60 dBFS 的开头与结尾时长。

## 环境与音乐（立体声、无缝循环）

接缝检查：把循环末尾 50 ms 与开头 50 ms 作为接缝两侧，计算 RMS 差、25 个对数频带的平均能量差、接缝处相邻样本跳变（以全文件相邻样本差的 99 分位为 1.0），并与同一文件内 400 个随机内部切点的同类指标对比。合格条件：RMS 差 ≤ max(1.5 dB, 内部 95 分位)，频带差 ≤ max(3 dB, 内部 95 分位)，跳变 ≤ max(1.0, 内部最大值)。所有循环素材按循环长度环形合成（周期噪声、整数周期的持续音、事件与混响尾巴回绕到开头），长录音底噪以等功率交叉淡化成环；导出前后样本数一致，循环长度误差为 0 样本（接缝时间误差 0 ms < 5 ms）。

| ID | 时长 | 积分响度 | 瞬时最大 | 采样峰值 | 真峰值 | 直流 | 接缝 RMS 差（内部95分位） | 接缝频带差（内部95分位） | 接缝跳变（内部最大） | 结论 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `amb.winter.base` | 96.000 s | -23.0 LUFS | -16.9 LUFS | -4.1 dBFS | -3.4 dBTP | -105 dBFS | 0.70 dB（1.86） | 3.47 dB（4.53） | 0.09（5.24） | 合格 |
| `amb.winter.city` | 84.000 s | -23.1 LUFS | -18.5 LUFS | -8.4 dBFS | -8.4 dBTP | -96 dBFS | 1.79 dB（2.22） | 1.25 dB（2.34） | 0.08（1.48） | 合格 |
| `amb.winter.life` | 72.000 s | -24.0 LUFS | -18.4 LUFS | -8.5 dBFS | -8.4 dBTP | -86 dBFS | 0.00 dB（3.23） | 3.52 dB（4.40） | 0.64（1.03） | 合格 |
| `amb.weather.blizzard` | 90.000 s | -22.0 LUFS | -16.8 LUFS | -5.8 dBFS | -5.8 dBTP | -100 dBFS | 1.25 dB（2.12） | 3.21 dB（4.23） | 0.24（3.11） | 合格 |
| `mus.winter.theme` | 150.000 s | -20.0 LUFS | -16.6 LUFS | -7.6 dBFS | -7.6 dBTP | -86 dBFS | 0.23 dB（1.28） | 1.20 dB（2.83） | 0.44（1.36） | 合格 |

## 界面与世界音效（单声道）

峰值上限 -3 dBFS（`ui.hover` 为 -12 dBFS）；时长较长的音效另把 400 ms 瞬时响度压在 -16 LUFS（对话响度）以下，因此其峰值低于 -3 dBFS。短于 0.4 s 的音效不计积分响度。

| ID | 类型 | 时长（上限） | 采样峰值 | 真峰值 | 瞬时最大 | 积分响度 | 直流 | 首/尾静音 | 结论 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `ui.click` | ui | 0.085 s（0.6 s） | -3.0 dBFS | -3.0 dBTP | -33.2 LUFS | — | -97 dBFS | 0.4 / 7.9 ms | 合格 |
| `ui.hover` | ui | 0.023 s（0.6 s） | -12.0 dBFS | -11.7 dBTP | -41.0 LUFS | — | -82 dBFS | 0.0 / 2.8 ms | 合格 |
| `ui.toggle` | ui | 0.157 s（0.6 s） | -3.0 dBFS | -3.0 dBTP | -28.6 LUFS | — | -79 dBFS | 0.0 / 7.1 ms | 合格 |
| `ui.confirm` | ui | 0.467 s（0.6 s） | -3.0 dBFS | -3.0 dBTP | -20.5 LUFS | -22.5 | -95 dBFS | 0.0 / 8.0 ms | 合格 |
| `ui.cancel` | ui | 0.244 s（0.6 s） | -3.0 dBFS | -3.0 dBTP | -18.7 LUFS | — | -84 dBFS | 0.0 / 9.1 ms | 合格 |
| `ui.warning` | ui | 0.268 s（0.6 s） | -3.3 dBFS | -3.3 dBTP | -15.9 LUFS | — | -85 dBFS | 0.4 / 2.3 ms | 合格 |
| `ui.pass` | ui | 2.175 s（2.5 s） | -3.5 dBFS | -3.5 dBTP | -16.0 LUFS | -20.0 | -82 dBFS | 0.0 / 17.4 ms | 合格 |
| `ui.veto` | ui | 1.840 s（2.5 s） | -4.0 dBFS | -3.9 dBTP | -16.1 LUFS | -20.0 | -106 dBFS | 0.0 / 10.1 ms | 合格 |
| `ui.knell` | ui | 2.415 s（2.5 s） | -5.6 dBFS | -5.6 dBTP | -16.0 LUFS | -18.9 | -74 dBFS | 0.0 / 10.2 ms | 合格 |
| `ui.page` | ui | 0.363 s（0.6 s） | -3.0 dBFS | -2.5 dBTP | -28.1 LUFS | — | -127 dBFS | 1.0 / 10.1 ms | 合格 |
| `ui.coin` | ui | 0.338 s（0.6 s） | -3.0 dBFS | -2.9 dBTP | -23.2 LUFS | — | -136 dBFS | 0.6 / 9.2 ms | 合格 |
| `ui.notify` | ui | 0.553 s（0.6 s） | -3.9 dBFS | -3.9 dBTP | -16.0 LUFS | -18.3 | -120 dBFS | 0.0 / 7.9 ms | 合格 |
| `sfx.build.place` | sfx | 0.614 s（2.0 s） | -2.9 dBFS | -2.9 dBTP | -20.3 LUFS | -22.6 | -84 dBFS | 0.4 / 9.9 ms | 合格 |
| `sfx.build.remove` | sfx | 0.950 s（2.0 s） | -2.9 dBFS | -2.9 dBTP | -16.1 LUFS | -18.7 | -94 dBFS | 0.2 / 9.9 ms | 合格 |
| `sfx.radio.open` | sfx | 0.476 s（2.0 s） | -3.1 dBFS | -3.1 dBTP | -23.0 LUFS | -23.1 | -103 dBFS | 0.0 / 4.9 ms | 合格 |
| `sfx.dispatch.horn` | sfx | 2.903 s（3.0 s） | -7.2 dBFS | -7.2 dBTP | -16.1 LUFS | -18.6 | -145 dBFS | 1.0 / 10.2 ms | 合格 |
| `sfx.relay.shift` | sfx | 1.788 s（2.0 s） | -4.8 dBFS | -4.8 dBTP | -16.0 LUFS | -18.2 | -82 dBFS | 0.0 / 12.5 ms | 合格 |
| `sfx.step.snow` | sfx | 0.189 s（2.0 s） | -3.1 dBFS | -3.0 dBTP | -23.5 LUFS | — | -89 dBFS | 0.1 / 8.0 ms | 合格 |
| `sfx.door.metal` | sfx | 1.808 s（2.0 s） | -2.9 dBFS | -2.9 dBTP | -20.7 LUFS | -23.7 | -97 dBFS | 0.7 / 20.2 ms | 合格 |
| `sfx.save.stamp` | sfx | 0.279 s（2.0 s） | -2.9 dBFS | -2.9 dBTP | -20.1 LUFS | — | -96 dBFS | 0.2 / 8.0 ms | 合格 |

共 25 条，合格 25 条，不合格 0 条。全部为 48 kHz OGG Vorbis，未发现削波样本。
