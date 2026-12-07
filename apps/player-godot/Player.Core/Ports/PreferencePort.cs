/*
 * 核心职责：声明玩家本地偏好的数据结构与读写端口（字号、对比度、动效、镜头、画质、通知、语言、音量）。
 * 交互契约：偏好只影响展示与输入表达，由宿主提供的 provider 持久化到设备；变更立即广播给订阅者。
 * 约束与禁忌：偏好不进入服务端运行清单，不改变世界规则、授权或命令目标；禁止在偏好中保存任何凭据。
 */
using System;
using System.Collections.Generic;
using System.Linq;

namespace WorldPrism.Player.Core.Ports;

public enum GraphicsQuality { Low, Medium, High }

public sealed record PlayerPreferences(
    double TextScale,
    bool HighContrast,
    bool ReduceMotion,
    double CameraSpeed,
    GraphicsQuality Graphics,
    bool NotificationsEnabled,
    string Locale,
    double MasterVolume = 0.8,
    double MusicVolume = 0.6,
    double AmbienceVolume = 0.8,
    double EffectsVolume = 0.8,
    bool MuteWhenUnfocused = true)
{
    /// <summary>允许的字号档位（只读：调用方不能改动档位本身）。</summary>
    public static IReadOnlyList<double> TextScaleSteps { get; } = Array.AsReadOnly([1.0, 1.15, 1.3]);

    public static PlayerPreferences Defaults { get; } = new(1.0, false, false, 1.0, GraphicsQuality.High, true, "zh_CN");

    /// <summary>把外部读入的值收敛到允许范围；越界值回退默认，而不是让界面进入不可用状态。</summary>
    public PlayerPreferences Normalized() => this with
    {
        TextScale = TextScaleSteps.Contains(TextScale) ? TextScale : Defaults.TextScale,
        CameraSpeed = Math.Clamp(CameraSpeed, 0.5, 2.0),
        Locale = string.IsNullOrWhiteSpace(Locale) ? Defaults.Locale : Locale,
        MasterVolume = Math.Clamp(MasterVolume, 0.0, 1.0),
        MusicVolume = Math.Clamp(MusicVolume, 0.0, 1.0),
        AmbienceVolume = Math.Clamp(AmbienceVolume, 0.0, 1.0),
        EffectsVolume = Math.Clamp(EffectsVolume, 0.0, 1.0),
    };
}

public interface IPreferencePort
{
    PlayerPreferences Current { get; }

    void Update(PlayerPreferences next);

    void ResetToDefaults();

    IDisposable Subscribe(Action<PlayerPreferences> listener);
}
