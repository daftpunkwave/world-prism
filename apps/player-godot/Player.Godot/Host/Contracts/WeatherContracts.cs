/*
 * 核心职责：动态天气的跨功能契约——天气种类、天气对画面的调制量（WeatherLook）、对外的天气播报（WeatherReport）与天气端口。
 * 交互契约：天气 provider 每帧把当前（含过渡插值的）WeatherLook 写入舞台氛围（IStageAtmosphere.SetWeather）；
 *          昼夜时钟读取舞台上的 WeatherLook，把太阳、环境光、曝光与雾色按它合成最终光照；HUD 通过 IWeatherPort 订阅播报。
 *          Force 只供验证与评审固定天气，不改变排程。
 * 约束与禁忌：天气只是表现层——序章没有寒潮与天气规则，天气不代表、也不推断任何服务端读数；排程由世界时间确定性地推出，
 *          同一 tick 在任何客户端上看到同样的天气。
 */
using System;
using Godot;

namespace WorldPrism.Player.Godot.Host.Contracts;

public enum WeatherKind { Clear, Overcast, LightSnow, HeavySnow, Blizzard, IceFog }

/// <summary>
/// 天气对画面的调制量。比例项以 1 为不变；Fog* 为深度雾（能见度）参数；Snowfall/Wind/Drift 为 0–1 强度；
/// Wetness/Frost/SnowCover 写入全局着色器参数 gh_wetness / gh_frost_amount / gh_snow_amount。
/// </summary>
public readonly record struct WeatherLook(
    float SunScale,
    float AmbientScale,
    float ShadowOpacity,
    float ExposureOffset,
    float FogAmount,
    float FogBegin,
    float FogEnd,
    float VolumetricScale,
    Color FogTint,
    float CloudCover,
    float Storm,
    float Snowfall,
    float Wind,
    float Drift,
    Vector2 WindDirection,
    float Wetness,
    float Frost,
    float SnowCover)
{
    /// <summary>无天气调制（舞台初始值与天气功能缺席时使用）。</summary>
    public static readonly WeatherLook Neutral = new(1f, 1f, 1f, 0f, 0f, 420f, 6500f, 1f, new Color(0.7f, 0.74f, 0.78f), 0.66f, 0f, 0f, 0.35f, 0f,
        new Vector2(0.8f, 0.6f), 0.25f, 0.2f, 0.65f);

    public static WeatherLook Lerp(in WeatherLook a, in WeatherLook b, float t) => new(
        Mathf.Lerp(a.SunScale, b.SunScale, t),
        Mathf.Lerp(a.AmbientScale, b.AmbientScale, t),
        Mathf.Lerp(a.ShadowOpacity, b.ShadowOpacity, t),
        Mathf.Lerp(a.ExposureOffset, b.ExposureOffset, t),
        Mathf.Lerp(a.FogAmount, b.FogAmount, t),
        Mathf.Lerp(a.FogBegin, b.FogBegin, t),
        Mathf.Lerp(a.FogEnd, b.FogEnd, t),
        Mathf.Lerp(a.VolumetricScale, b.VolumetricScale, t),
        a.FogTint.Lerp(b.FogTint, t),
        Mathf.Lerp(a.CloudCover, b.CloudCover, t),
        Mathf.Lerp(a.Storm, b.Storm, t),
        Mathf.Lerp(a.Snowfall, b.Snowfall, t),
        Mathf.Lerp(a.Wind, b.Wind, t),
        Mathf.Lerp(a.Drift, b.Drift, t),
        a.WindDirection.Lerp(b.WindDirection, t).Normalized(),
        Mathf.Lerp(a.Wetness, b.Wetness, t),
        Mathf.Lerp(a.Frost, b.Frost, t),
        Mathf.Lerp(a.SnowCover, b.SnowCover, t));
}

/// <summary>天气播报：当前天气、下一段天气、距转变的画面小时数与过渡进度（0–1）；Forced 为评审固定天气。</summary>
public readonly record struct WeatherReport(WeatherKind Current, WeatherKind Next, float HoursUntilChange, float Blend, bool Forced);

public interface IWeatherPort
{
    WeatherReport Report { get; }

    /// <summary>订阅播报：当前或下一段天气变化、或剩余小时数跨过整点时通知；订阅时立即回调一次。</summary>
    IDisposable Subscribe(Action<WeatherReport> listener);

    /// <summary>固定天气（验证与评审用）；null 恢复排程。</summary>
    void Force(WeatherKind? kind);
}
