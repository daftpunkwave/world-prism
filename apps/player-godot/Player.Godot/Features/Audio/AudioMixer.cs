/*
 * 核心职责：运行时音频总线——在 Master 下建立 Music / Ambience / Effects / Ui 四条总线（音乐带低通便于压低，环境带轻混响），
 *          按偏好设置各总线音量，按“窗口失焦静音”偏好静音主线，并管理音乐压低（Duck）的叠加计数与平滑过渡。
 * 交互契约：由 AudioProvider 创建并每帧调用 Process；ApplyPreferences 在偏好变化时调用；Duck 返回句柄，全部释放后恢复。
 *          总线只创建一次（按名字查找，已存在则复用），不依赖 default_bus_layout.tres。
 * 约束与禁忌：只调音量与效果，不播放任何声音；音量换算按 dB = 20·log10(线性)，线性 0 时静音。
 */
using System;
using Godot;
using WorldPrism.Player.Core.Ports;

namespace WorldPrism.Player.Godot.Features.Audio;

public sealed class AudioMixer
{
    public const string Music = "Music";
    public const string Ambience = "Ambience";
    public const string Effects = "Effects";
    public const string Ui = "Ui";
    private const float DuckDb = -9f;
    private int _ducks;
    private float _duckCurrent;
    private float _musicBaseDb;
    private bool _focused = true;
    private bool _muteUnfocused = true;
    private AudioEffectLowPassFilter? _musicLowPass;

    public AudioMixer()
    {
        _musicLowPass = Ensure(Music, new AudioEffectLowPassFilter { CutoffHz = 20000f }) as AudioEffectLowPassFilter;
        Ensure(Ambience, new AudioEffectReverb { RoomSize = 0.55f, Damping = 0.6f, Wet = 0.12f, Dry = 1f });
        Ensure(Effects, null);
        Ensure(Ui, null);
    }

    /// <summary>按名字取总线，不存在时在 Master 下新建并挂上效果；返回挂上的效果（已存在则返回第一个效果）。</summary>
    private static AudioEffect? Ensure(string name, AudioEffect? effect)
    {
        var index = AudioServer.GetBusIndex(name);
        if (index < 0)
        {
            AudioServer.AddBus();
            index = AudioServer.BusCount - 1;
            AudioServer.SetBusName(index, name);
            AudioServer.SetBusSend(index, "Master");
            if (effect is not null) AudioServer.AddBusEffect(index, effect);
        }
        return AudioServer.GetBusEffectCount(index) > 0 ? AudioServer.GetBusEffect(index, 0) : null;
    }

    public void ApplyPreferences(PlayerPreferences preferences)
    {
        _muteUnfocused = preferences.MuteWhenUnfocused;
        SetLinear("Master", (float)preferences.MasterVolume);
        _musicBaseDb = ToDb((float)preferences.MusicVolume);
        SetLinear(Ambience, (float)preferences.AmbienceVolume);
        SetLinear(Effects, (float)preferences.EffectsVolume);
        SetLinear(Ui, (float)preferences.EffectsVolume);
        ApplyMusic();
        ApplyMute();
    }

    public void SetFocused(bool focused)
    {
        _focused = focused;
        ApplyMute();
    }

    public IDisposable Duck()
    {
        _ducks++;
        var released = false;
        return new Releaser(() =>
        {
            if (released) return;
            released = true;
            _ducks = Math.Max(0, _ducks - 1);
        });
    }

    /// <summary>每帧：压低量向目标平滑（约 0.4 秒），同时把音乐低通从 20 kHz 拉到 2.4 kHz，让压低听起来像“隔着墙”。</summary>
    public void Process(double delta)
    {
        var target = _ducks > 0 ? 1f : 0f;
        if (Mathf.IsEqualApprox(_duckCurrent, target)) return;
        _duckCurrent = Mathf.MoveToward(_duckCurrent, target, (float)delta * 2.5f);
        ApplyMusic();
    }

    private void ApplyMusic()
    {
        var index = AudioServer.GetBusIndex(Music);
        if (index < 0) return;
        AudioServer.SetBusVolumeDb(index, _musicBaseDb + (DuckDb * _duckCurrent));
        if (_musicLowPass is not null) _musicLowPass.CutoffHz = Mathf.Lerp(20000f, 2400f, _duckCurrent);
    }

    private void ApplyMute() => AudioServer.SetBusMute(0, _muteUnfocused && !_focused);

    private static void SetLinear(string bus, float linear)
    {
        var index = AudioServer.GetBusIndex(bus);
        if (index < 0) return;
        // 主线的静音由“失焦静音”控制（ApplyMute），这里只调音量；-80 dB 已经听不见。
        AudioServer.SetBusVolumeDb(index, ToDb(linear));
    }

    public static float ToDb(float linear) => linear <= 0.0001f ? -80f : 20f * Mathf.Log(linear) / Mathf.Log(10f);

    private sealed class Releaser(Action release) : IDisposable
    {
        public void Dispose() => release();
    }
}
