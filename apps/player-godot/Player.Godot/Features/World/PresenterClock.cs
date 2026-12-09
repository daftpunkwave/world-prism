/*
 * 核心职责：把投影时钟换算为画面时间（带 tick 间插值），并据此驱动昼夜光照、天空与全局着色器参数；把三项读数映射为氛围。
 *          光照按“长冬”的低太阳设计：日出日落有短暂的琥珀色低角光（黄金时刻），正午是冷白阴天光，黄昏转入蓝调时刻，
 *          夜里是冷月光加城市钠灯的暖池；冷暖对比来自时段而不是饱和度。
 * 交互契约：Apply 在每次投影更新时写入权威 tick 与读数；VisualTick 在运行中按 secondsPerTick 平滑前进但不超过下一 tick；暂停时冻结。
 *          中继稳定度驱动排汽与天线信号（积雪由天气功能按降雪历史与中继读数合成）。
 *          每帧把时段基准光照与舞台上的天气调制（IStageAtmosphere.Weather）相乘合成：阴雪天压低直射光与阴影、抬高漫射，
 *          风暴吞掉黄金时刻，雾色向天气雾色靠拢。
 *          全局着色器参数 gh_night（0 昼 – 1 夜）与 gh_golden（0–1 低角暖光）供天空、地形与积雪使用。
 * 约束与禁忌：画面时间只用于插值与光照，绝不回写或推断世界时钟；减少动效时关闭插值，直接跳到权威值。
 */
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.World;

public sealed partial class PresenterClock : Node
{
    // 时段关键帧：小时 → (太阳色, 太阳强度, 环境光, 雾色, 曝光)。按小时线性插值，首尾相接。
    private static readonly (float Hour, Color Sun, float Energy, float Ambient, Color Fog, float Exposure)[] Keys =
    [
        (0f, new Color(0.62f, 0.72f, 0.94f), 0.42f, 0.56f, new Color(0.2f, 0.24f, 0.32f), 1.7f),
        (5.6f, new Color(0.64f, 0.72f, 0.92f), 0.44f, 0.56f, new Color(0.24f, 0.27f, 0.34f), 1.66f),
        (6.6f, new Color(0.88f, 0.76f, 0.7f), 0.7f, 0.6f, new Color(0.46f, 0.46f, 0.5f), 1.42f),
        (7.6f, new Color(1f, 0.84f, 0.66f), 1.22f, 0.66f, new Color(0.62f, 0.6f, 0.6f), 1.16f),
        (9.0f, new Color(0.98f, 0.92f, 0.84f), 1.5f, 0.52f, new Color(0.6f, 0.64f, 0.68f), 0.92f),
        (12.0f, new Color(0.96f, 0.95f, 0.93f), 1.55f, 0.5f, new Color(0.6f, 0.65f, 0.7f), 0.88f),
        (15.0f, new Color(0.98f, 0.9f, 0.8f), 1.5f, 0.52f, new Color(0.62f, 0.63f, 0.66f), 0.92f),
        (16.4f, new Color(1f, 0.8f, 0.6f), 1.35f, 0.5f, new Color(0.6f, 0.56f, 0.56f), 1.0f),
        (17.3f, new Color(0.9f, 0.7f, 0.66f), 0.74f, 0.6f, new Color(0.42f, 0.42f, 0.5f), 1.36f),
        (18.4f, new Color(0.62f, 0.68f, 0.92f), 0.48f, 0.58f, new Color(0.26f, 0.3f, 0.4f), 1.6f),
        (24f, new Color(0.62f, 0.72f, 0.94f), 0.42f, 0.56f, new Color(0.2f, 0.24f, 0.32f), 1.7f),
    ];

    private readonly IWorldStage _stage;
    private int _authoritativeTick;
    private double _visualTick;
    private bool _running;
    private double _secondsPerTick = 20;
    private float _relay = 0.45f;

    public PresenterClock(IWorldStage stage)
    {
        _stage = stage;
    }

    public bool ReduceMotion { get; set; }

    /// <summary>评审用：固定画面小时（0–24）；为 null 时跟随投影时钟。只影响光照，不影响任何插值或读数。</summary>
    public float? HourOverride { get; set; }

    public double VisualTick => _visualTick;

    public void Apply(ClockView clock, MetersView? meters, int secondsPerTick)
    {
        _secondsPerTick = secondsPerTick;
        _running = clock.Mode is ClockMode.Running or ClockMode.Stepping or ClockMode.Resuming;
        if (clock.WorldTick != _authoritativeTick || _visualTick < clock.WorldTick || _visualTick > clock.WorldTick + 1)
            _visualTick = clock.WorldTick;
        _authoritativeTick = clock.WorldTick;
        // 开局前没有读数：按中继正常处理氛围，不代表任何读数。
        _relay = meters is null ? 0.6f : meters.RelayStability.Value / 100f;
        _stage.Atmosphere.SetRelaySteam(_relay);
        RenderingServer.GlobalShaderParameterSet("gh_heat", Mathf.Clamp(_relay * 1.1f, 0.15f, 1f));
        RenderingServer.GlobalShaderParameterSet("gh_signal", _relay < 0.3f ? 0.2f : 1f);
    }

    public override void _Process(double delta)
    {
        if (_running && !ReduceMotion)
            _visualTick = Mathf.Min(_visualTick + (delta / _secondsPerTick), _authoritativeTick + 0.999);
        else if (ReduceMotion)
            _visualTick = _authoritativeTick;
        ApplyDaylight(HourOverride ?? (float)(_visualTick % 24.0));
    }

    private void ApplyDaylight(float hour)
    {
        var (sunColor, energy, ambient, fog, exposure) = Sample(hour);
        var weather = _stage.Atmosphere.Weather;
        var daylight = Mathf.Clamp(Mathf.SmoothStep(6.0f, 8.0f, hour) - Mathf.SmoothStep(16.6f, 18.4f, hour), 0f, 1f);
        var night = 1f - daylight;
        // 低角暖光：日出后与日落前各约两小时，太阳贴着地平线，阴影拉长，雪面一侧泛琥珀；阴雪天被云层吞掉。
        var golden = Mathf.Max(BellCurve(hour, 7.4f, 1.0f), BellCurve(hour, 16.7f, 1.0f)) * (1f - (weather.Storm * 0.9f)) * Mathf.Lerp(1f, 0.55f, weather.CloudCover);
        var sun = _stage.Sun;
        var progress = Mathf.Clamp((hour - 6.2f) / 11.6f, 0f, 1f);
        var elevation = Mathf.Lerp(6f, 28f, Mathf.Sin(progress * Mathf.Pi));
        // 夜里方向光扮演月光：固定在较高的东南方，给屋顶与道路留出可读的冷色轮廓。
        var dayRotation = new Vector3(-Mathf.Max(elevation, 9f), Mathf.Lerp(-118f, 48f, progress), 0f);
        var moonRotation = new Vector3(-42f, 152f, 0f);
        sun.RotationDegrees = new Vector3(
            Mathf.Lerp(dayRotation.X, moonRotation.X, Mathf.SmoothStep(0.55f, 1f, night)),
            Mathf.LerpAngle(Mathf.DegToRad(dayRotation.Y), Mathf.DegToRad(moonRotation.Y), Mathf.SmoothStep(0.55f, 1f, night)) * 180f / Mathf.Pi,
            0f);
        // 阴雪天：直射光被云层削弱、偏冷，阴影变淡变软；夜里月光同样被遮。
        sun.LightColor = sunColor.Lerp(new Color(0.82f, 0.86f, 0.92f), weather.Storm * 0.6f);
        sun.LightEnergy = energy * weather.SunScale;
        sun.ShadowOpacity = weather.ShadowOpacity;
        sun.ShadowBlur = Mathf.Lerp(1.1f, 2.6f, Mathf.Max(night, weather.Storm));
        var environment = _stage.Environment;
        environment.AmbientLightEnergy = ambient * weather.AmbientScale;
        // 雾色：天气雾（雪粉、冰雾）白天是亮灰白，夜里沉成暗蓝灰，按风暴程度盖过时段雾色。
        var weatherFog = weather.FogTint * Mathf.Lerp(1f, 0.28f, night);
        environment.FogLightColor = fog.Lerp(weatherFog, Mathf.Clamp((weather.Storm * 0.9f) + (weather.FogAmount * 0.4f), 0f, 0.9f));
        environment.FogSunScatter = Mathf.Lerp(0.12f, 0.3f, golden);
        environment.VolumetricFogAlbedo = new Color(0.82f, 0.85f, 0.88f).Lerp(new Color(0.92f, 0.86f, 0.8f), golden * 0.5f);
        environment.TonemapExposure = exposure + (weather.ExposureOffset * daylight);
        RenderingServer.GlobalShaderParameterSet("gh_night", night);
        RenderingServer.GlobalShaderParameterSet("gh_golden", golden);
        _stage.Atmosphere.SetNight(night);
    }

    private static float BellCurve(float x, float center, float width)
    {
        var d = (x - center) / width;
        return Mathf.Exp(-d * d);
    }

    private static (Color Sun, float Energy, float Ambient, Color Fog, float Exposure) Sample(float hour)
    {
        for (var i = 0; i < Keys.Length - 1; i++)
        {
            var a = Keys[i];
            var b = Keys[i + 1];
            if (hour < a.Hour || hour > b.Hour) continue;
            var t = Mathf.SmoothStep(0f, 1f, (hour - a.Hour) / Mathf.Max(b.Hour - a.Hour, 0.001f));
            return (a.Sun.Lerp(b.Sun, t), Mathf.Lerp(a.Energy, b.Energy, t), Mathf.Lerp(a.Ambient, b.Ambient, t), a.Fog.Lerp(b.Fog, t),
                Mathf.Lerp(a.Exposure, b.Exposure, t));
        }
        var last = Keys[^1];
        return (last.Sun, last.Energy, last.Ambient, last.Fog, last.Exposure);
    }
}
