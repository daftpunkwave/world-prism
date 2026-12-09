/*
 * 核心职责：会话层动态天气 provider——按画面时间从确定性排程取出天气（含段间过渡），平滑后写入舞台氛围（雾、云、风、烟），
 *          驱动全局材质参数（积雪 gh_snow_amount、湿度 gh_wetness、霜 gh_frost_amount、风 gh_wind_strength）、
 *          跟随镜头的降雪粒子与暴风雪屏幕雪幕，并向 HUD 播报当前天气与下一段天气。
 * 交互契约：实现 IWeatherPort；天气节点的处理优先级早于昼夜时钟，时钟在同一帧读到本帧的天气调制；
 *          积雪 = 中继读数决定的基线（中继越弱越厚）+ 近 36 小时降雪累计 − 晴天消融；Force 固定天气供验证。
 *          减少动效时关闭降雪粒子与雪线动画，只保留雾、光与积雪的变化。
 * 约束与禁忌：天气只是表现，不改变也不推断任何读数；排程只由画面时间决定（读档或分支切换后天气随之跳到对应时刻）。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Weather;

public sealed class WeatherProvider : IClientProvider, IWeatherPort
{
    private readonly List<Action<WeatherReport>> _listeners = [];
    private readonly List<IDisposable> _subscriptions = [];
    private readonly WeatherSchedule _schedule = new();
    private IWorldStage _stage = null!;
    private ICameraPort _camera = null!;
    private IScenePresentation _scene = null!;
    private UiSlots _slots = null!;
    private WeatherNode _node = null!;
    private ColorRect _veil = null!;
    private ShaderMaterial _veilMaterial = null!;
    private WeatherLook _shown = WeatherLook.Neutral;
    private bool _hasShown;
    private WeatherKind? _forced;
    private float _relay = 0.6f;
    private bool _reduceMotion;
    private double _historyTick = double.NaN;
    private float _history;

    public WeatherReport Report { get; private set; }

    public void Start(ProviderContext context)
    {
        var session = context.Require<ISessionServices>(CapabilityIds.Session);
        _stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _scene = context.Require<IScenePresentation>(CapabilityIds.ScenePresentation);
        var preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _slots = context.Slots;

        _node = new WeatherNode(this) { Name = "Weather", ProcessPriority = -10 };
        context.WorldRoot.AddChild(_node);
        _veilMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/ui/shaders/weather_veil.gdshader") };
        _veil = new ColorRect { Name = "WeatherVeil", MouseFilter = Control.MouseFilterEnum.Ignore, Material = _veilMaterial, Visible = false };
        _veil.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _slots.Mount(SlotName.Overlay, _veil);
        // 雪幕在世界之上、名牌之下：放到 Overlay 槽最底层。
        _veil.GetParent()?.MoveChild(_veil, 0);

        _subscriptions.Add(preferences.Subscribe(ApplyPreferences));
        ApplyPreferences(preferences.Current);
        _subscriptions.Add(session.Projection.Subscribe(OnProjection));
        if (session.Projection.Current is { } current) OnProjection(current);
        context.Provide<IWeatherPort>(this);
    }

    public void Dispose()
    {
        foreach (var subscription in _subscriptions) subscription.Dispose();
        _subscriptions.Clear();
        _listeners.Clear();
        if (GodotObject.IsInstanceValid(_veil)) _slots.Unmount(_veil);
        if (GodotObject.IsInstanceValid(_node)) _node.QueueFree();
        _stage.Atmosphere.SetWeather(WeatherLook.Neutral);
    }

    public IDisposable Subscribe(Action<WeatherReport> listener)
    {
        _listeners.Add(listener);
        listener(Report);
        return new Unsubscriber(() => _listeners.Remove(listener));
    }

    public void Force(WeatherKind? kind) => _forced = kind;

    private void OnProjection(ProjectionState state)
    {
        // 开局前没有读数：按中继正常处理，不代表任何读数。
        _relay = state.Projection.Meters is { } meters ? meters.RelayStability.Value / 100f : 0.6f;
    }

    private void ApplyPreferences(PlayerPreferences preferences)
    {
        _reduceMotion = preferences.ReduceMotion;
        _node.Precipitation.SetQuality(preferences.Graphics, preferences.ReduceMotion);
    }

    /// <summary>每帧：取目标天气 → 指数平滑（约 1.5 秒追上，读档跳时也不闪）→ 写舞台与全局参数 → 粒子与雪幕 → 播报。</summary>
    internal void Tick(double delta)
    {
        var tick = _scene.VisualTick;
        var target = _forced is { } forced ? WeatherSchedule.Look(forced) with { WindDirection = _schedule.At(tick).Current.Wind } : _schedule.LookAt(tick);
        target = target with { SnowCover = SnowCover(tick, target) };
        _shown = _hasShown ? WeatherLook.Lerp(_shown, target, 1f - Mathf.Exp(-2.2f * (float)delta)) : target;
        _hasShown = true;

        _stage.Atmosphere.SetWeather(_shown);
        RenderingServer.GlobalShaderParameterSet("gh_snow_amount", _shown.SnowCover);
        RenderingServer.GlobalShaderParameterSet("gh_wetness", _shown.Wetness);
        RenderingServer.GlobalShaderParameterSet("gh_frost_amount", _shown.Frost);
        RenderingServer.GlobalShaderParameterSet("gh_wind_strength", Mathf.Lerp(0.2f, 1.1f, _shown.Wind));

        var camera = _camera.Camera;
        var (focus, distance) = Focus(camera);
        _node.Precipitation.Update(camera, focus, distance, _shown);
        UpdateVeil(camera);
        Announce(tick);
    }

    /// <summary>积雪：中继读数决定基线（0.54–0.7），近期降雪最多再加 0.38，晴天的直射光让它消融一些。</summary>
    private float SnowCover(double tick, in WeatherLook target)
    {
        if (double.IsNaN(_historyTick) || Math.Abs(tick - _historyTick) > 0.1)
        {
            _historyTick = tick;
            _history = _schedule.SnowHistory(tick);
        }
        var baseline = Mathf.Lerp(0.54f, 0.7f, 1f - Mathf.Clamp(_relay, 0f, 1f));
        var melt = Mathf.Clamp(target.SunScale - 0.6f, 0f, 0.6f) * 0.1f;
        // 评审固定天气时没有降雪历史：按“这种天气已经持续半天”的积雪量呈现。
        var forcedHistory = _forced switch { WeatherKind.LightSnow => 0.45f, WeatherKind.HeavySnow => 0.85f, WeatherKind.Blizzard => 1f, _ => 0f };
        var history = _forced is null ? _history : forcedHistory;
        return Mathf.Clamp(baseline + (0.38f * history) - melt, 0.35f, 0.97f);
    }

    private (Vector3 Focus, float Distance) Focus(Camera3D camera)
    {
        var origin = camera.GlobalPosition;
        var forward = -camera.GlobalBasis.Z;
        var ground = _stage.GroundHeight(new Vector3(origin.X, 0, origin.Z));
        var hit = new Plane(Vector3.Up, ground).IntersectsRay(origin, forward);
        var focus = hit ?? origin + (forward * 300f);
        return (focus, origin.DistanceTo(focus));
    }

    private void UpdateVeil(Camera3D camera)
    {
        // 只有风暴才出现屏幕雪幕：风暴 × 降雪 × 风强，大雪约 0.25，暴风雪满强度。
        var strength = Mathf.Clamp(_shown.Storm * _shown.Snowfall * Mathf.Lerp(0.4f, 1f, _shown.Wind), 0f, 1f);
        _veil.Visible = strength > 0.02f;
        if (!_veil.Visible) return;
        // 屏幕上的风向：把世界风向投到镜头的右与前方向上。
        var right = camera.GlobalBasis.X;
        var forward = -camera.GlobalBasis.Z;
        var wind = new Vector3(_shown.WindDirection.X, 0, _shown.WindDirection.Y);
        var angle = Mathf.Atan2(-wind.Dot(new Vector3(forward.X, 0, forward.Z).Normalized()), wind.Dot(right));
        _veilMaterial.SetShaderParameter("intensity", strength);
        _veilMaterial.SetShaderParameter("streaks", _reduceMotion ? 0f : 1f);
        _veilMaterial.SetShaderParameter("wind_angle", angle);
    }

    private void Announce(double tick)
    {
        var (current, next, left) = _schedule.At(tick);
        var report = _forced is { } forced
            ? new WeatherReport(forced, forced, 0f, 0f, true)
            : new WeatherReport(current.Kind, next.Kind, (float)left, Mathf.Clamp((float)(1.5 - left) / 1.5f, 0f, 1f), false);
        var changed = report.Current != Report.Current || report.Next != Report.Next || report.Forced != Report.Forced
                      || Mathf.CeilToInt(report.HoursUntilChange) != Mathf.CeilToInt(Report.HoursUntilChange);
        Report = report;
        if (!changed) return;
        foreach (var listener in _listeners.ToArray()) listener(report);
    }

    private sealed class Unsubscriber(Action dispose) : IDisposable
    {
        public void Dispose() => dispose();
    }
}

/// <summary>天气节点：处理优先级早于昼夜时钟；持有降雪粒子。</summary>
public sealed partial class WeatherNode : Node3D
{
    private readonly WeatherProvider _owner;

    public WeatherNode(WeatherProvider owner)
    {
        _owner = owner;
        Precipitation = new Precipitation();
        AddChild(Precipitation);
    }

    public Precipitation Precipitation { get; }

    public override void _Process(double delta) => _owner.Tick(delta);
}
