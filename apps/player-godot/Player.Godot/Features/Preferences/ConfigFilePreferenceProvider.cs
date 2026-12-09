/*
 * 核心职责：外壳层偏好 provider——把玩家本地偏好持久化到 user://preferences.cfg，并在变更时广播。
 * 交互契约：实现 Player.Core 的 IPreferencePort；读入值经 Normalized 收敛到允许范围；回调在主线程同步触发。
 *          写盘合并：拖动滑条时每格都会 Update，变更立即广播，但落盘延到最后一次变更后 0.5 秒（退出前与释放时立即写入）。
 * 约束与禁忌：只保存展示与输入偏好；禁止保存令牌、服务端地址之外的会话信息或任何世界状态。
 */
using System;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;

namespace WorldPrism.Player.Godot.Features.Preferences;

public sealed class ConfigFilePreferenceProvider : IClientProvider, IPreferencePort
{
    private const string Path = "user://preferences.cfg";
    private const string Section = "player";
    private readonly ListenerSet<PlayerPreferences> _listeners;
    private Timer? _saveTimer;
    private bool _dirty;

    public ConfigFilePreferenceProvider()
    {
        _listeners = new ListenerSet<PlayerPreferences>(error => GD.PushError("[preferences] listener failed: " + error));
    }

    public PlayerPreferences Current { get; private set; } = PlayerPreferences.Defaults;

    public void Start(ProviderContext context)
    {
        Current = Load();
        _saveTimer = new Timer { Name = "PreferenceSave", OneShot = true, WaitTime = 0.5 };
        _saveTimer.Timeout += Flush;
        context.WorldRoot.AddChild(_saveTimer);
        context.Provide<IPreferencePort>(this);
    }

    public void Update(PlayerPreferences next)
    {
        var normalized = next.Normalized();
        if (normalized == Current) return;
        Current = normalized;
        _dirty = true;
        if (_saveTimer is not null && _saveTimer.IsInsideTree()) _saveTimer.Start();
        else Flush();
        _listeners.Publish(Current);
    }

    private void Flush()
    {
        if (!_dirty) return;
        _dirty = false;
        var error = Save(Current);
        if (error != Error.Ok) GD.PushWarning($"[preferences] could not save {Path}: {error}");
    }

    public void ResetToDefaults() => Update(PlayerPreferences.Defaults);

    public IDisposable Subscribe(Action<PlayerPreferences> listener) => _listeners.Add(listener);

    public void Dispose()
    {
        Flush();
        if (_saveTimer is not null && GodotObject.IsInstanceValid(_saveTimer)) _saveTimer.QueueFree();
        _listeners.Clear();
    }

    private static PlayerPreferences Load()
    {
        var config = new ConfigFile();
        if (config.Load(Path) != Error.Ok) return PlayerPreferences.Defaults;
        var defaults = PlayerPreferences.Defaults;
        var graphics = (string)config.GetValue(Section, "graphics", defaults.Graphics.ToString());
        return new PlayerPreferences(
            (double)config.GetValue(Section, "text_scale", defaults.TextScale),
            (bool)config.GetValue(Section, "high_contrast", defaults.HighContrast),
            (bool)config.GetValue(Section, "reduce_motion", defaults.ReduceMotion),
            (double)config.GetValue(Section, "camera_speed", defaults.CameraSpeed),
            Enum.TryParse<GraphicsQuality>(graphics, out var quality) ? quality : defaults.Graphics,
            (bool)config.GetValue(Section, "notifications", defaults.NotificationsEnabled),
            (string)config.GetValue(Section, "locale", defaults.Locale),
            (double)config.GetValue(Section, "volume_master", defaults.MasterVolume),
            (double)config.GetValue(Section, "volume_music", defaults.MusicVolume),
            (double)config.GetValue(Section, "volume_ambience", defaults.AmbienceVolume),
            (double)config.GetValue(Section, "volume_effects", defaults.EffectsVolume),
            (bool)config.GetValue(Section, "mute_unfocused", defaults.MuteWhenUnfocused)).Normalized();
    }

    private static Error Save(PlayerPreferences preferences)
    {
        var config = new ConfigFile();
        config.SetValue(Section, "text_scale", preferences.TextScale);
        config.SetValue(Section, "high_contrast", preferences.HighContrast);
        config.SetValue(Section, "reduce_motion", preferences.ReduceMotion);
        config.SetValue(Section, "camera_speed", preferences.CameraSpeed);
        config.SetValue(Section, "graphics", preferences.Graphics.ToString());
        config.SetValue(Section, "notifications", preferences.NotificationsEnabled);
        config.SetValue(Section, "locale", preferences.Locale);
        config.SetValue(Section, "volume_master", preferences.MasterVolume);
        config.SetValue(Section, "volume_music", preferences.MusicVolume);
        config.SetValue(Section, "volume_ambience", preferences.AmbienceVolume);
        config.SetValue(Section, "volume_effects", preferences.EffectsVolume);
        config.SetValue(Section, "mute_unfocused", preferences.MuteWhenUnfocused);
        return config.Save(Path);
    }
}
