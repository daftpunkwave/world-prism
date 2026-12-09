/*
 * 核心职责：音频场景节点——持有四个环境层与音乐的循环播放器、一组可复用的界面/世界音效播放器，每帧按画面合成环境层音量，
 *          并为界面槽里新出现的按钮自动挂接悬停、点击与开关音效。
 * 交互契约：由 AudioProvider 创建并挂在世界根下；Relay 由投影更新写入（0–1）；读取舞台氛围的天气调制与夜色（IStageAtmosphere.Night）、
 *          镜头高度与到城心的距离。界面音按控件类型变体选择：主按钮 ui.confirm、危险按钮 ui.warning、开关 ui.toggle、页签 ui.page、其余 ui.click；
 *          提醒卡片（带 UiVariants.ToastLevelMeta 元数据）出现时按级别播放提示音。
 *          按钮的音效处理是可撤销的具名回调：本节点离开场景树时逐个解除（含外壳层常驻的登录、设置按钮），
 *          下一次会话的音频节点会重新挂接，绝不留下指向已释放播放器的回调。
 * 约束与禁忌：只做表现；环境层音量变化平滑（约 1.5 秒时间常数），避免跳变；同一帧同一界面音最多一次，悬停音节流 80 毫秒；
 *          世界音效按 cue 节流，不按坐标（坐标作键会让节流表无限增长）。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Audio;

public sealed partial class AudioNode(AudioCatalog catalog, AudioMixer mixer, IWorldStage stage, ICameraPort camera, UiSlots slots) : Node
{
    private const int UiVoices = 6;
    private const int WorldVoices = 8;
    private readonly Dictionary<string, AudioStreamPlayer> _layers = new(StringComparer.Ordinal);
    private readonly List<AudioStreamPlayer> _uiPool = [];
    private readonly List<AudioStreamPlayer3D> _worldPool = [];
    private readonly Dictionary<string, ulong> _lastPlayed = new(StringComparer.Ordinal);
    private readonly Dictionary<BaseButton, ButtonHooks> _hooked = [];
    private int _uiNext;
    private int _worldNext;

    /// <summary>中继稳定度（0–1）：城市中层的低频随它起伏（“热有声音”）。</summary>
    public float Relay { get; set; } = 0.6f;

    public override void _Ready()
    {
        foreach (var (id, bus) in new[] { ("amb.winter.base", AudioMixer.Ambience), ("amb.winter.city", AudioMixer.Ambience), ("amb.winter.life", AudioMixer.Ambience),
                     ("amb.weather.blizzard", AudioMixer.Ambience), ("mus.winter.theme", AudioMixer.Music) })
        {
            var player = new AudioStreamPlayer { Name = id.Replace('.', '_'), Bus = bus, VolumeDb = -80f, Stream = catalog.Stream(id) };
            AddChild(player);
            if (player.Stream is not null) player.Play(GD.Randf() * 20f);
            _layers[id] = player;
        }
        for (var i = 0; i < UiVoices; i++)
        {
            var player = new AudioStreamPlayer { Bus = AudioMixer.Ui };
            AddChild(player);
            _uiPool.Add(player);
        }
        for (var i = 0; i < WorldVoices; i++)
        {
            var player = new AudioStreamPlayer3D { Bus = AudioMixer.Effects, UnitSize = 18f, MaxDistance = 420f, AttenuationFilterCutoffHz = 6000f };
            AddChild(player);
            _worldPool.Add(player);
        }
        // 已挂载的界面与之后新出现的按钮都挂上界面音。
        foreach (var node in slots.FindChildren("*", "BaseButton", true, false)) Hook(node);
        GetTree().NodeAdded += OnUiNode;
        GD.Print($"[audio] layers ready: {string.Join(",", _layers.Keys)}");
    }

    public override void _ExitTree()
    {
        GetTree().NodeAdded -= OnUiNode;
        foreach (var (button, hooks) in _hooked)
        {
            if (!IsInstanceValid(button)) continue;
            button.MouseEntered -= hooks.Hover;
            if (hooks.Toggled is not null) button.Toggled -= hooks.Toggled;
            if (hooks.Pressed is not null) button.Pressed -= hooks.Pressed;
            button.TreeExiting -= hooks.Forget;
        }
        _hooked.Clear();
    }

    public override void _Notification(int what)
    {
        if (what == NotificationWMWindowFocusIn) mixer.SetFocused(true);
        else if (what == NotificationWMWindowFocusOut) mixer.SetFocused(false);
    }

    public override void _Process(double delta)
    {
        mixer.Process(delta);
        var weather = stage.Atmosphere.Weather;
        var night = stage.Atmosphere.Night;
        var cam = camera.Camera;
        var height = cam.GlobalPosition.Y;
        var fromCity = new Vector2(cam.GlobalPosition.X, cam.GlobalPosition.Z).Length();
        var cityNear = 1f - Mathf.SmoothStep(260f, 900f, fromCity);
        var close = 1f - Mathf.SmoothStep(90f, 320f, height);
        // 冷是安静：暴风雪与深夜先抽掉生活层，再压城市中层，最后只剩风与金属。
        var cold = Mathf.Max(weather.Storm, night * 0.6f);
        Fade("amb.winter.base", Mathf.Lerp(0.55f, 1f, Mathf.Max(weather.Wind, weather.Snowfall * 0.7f)) * (1f - (weather.Storm * 0.45f)), delta);
        Fade("amb.winter.city", Mathf.Lerp(0.35f, 1f, Mathf.Clamp(Relay, 0f, 1f)) * cityNear * Mathf.Lerp(0.45f, 1f, close) * (1f - (Mathf.SmoothStep(0.35f, 0.9f, cold) * 0.75f)), delta);
        Fade("amb.winter.life", close * cityNear * (1f - Mathf.SmoothStep(0.15f, 0.55f, cold)), delta);
        Fade("amb.weather.blizzard", Mathf.SmoothStep(0.2f, 0.85f, weather.Storm), delta);
        Fade("mus.winter.theme", 1f, delta);
    }

    private void Fade(string id, float linear, double delta)
    {
        if (!_layers.TryGetValue(id, out var player) || player.Stream is null) return;
        var target = AudioMixer.ToDb(Mathf.Clamp(linear, 0f, 1f));
        // 指数逼近（约 1.5 秒时间常数），在 dB 域里平滑，低音量时也不会跳。
        player.VolumeDb = Mathf.Lerp(player.VolumeDb, target, 1f - Mathf.Exp(-(float)delta / 1.5f));
    }

    public void Play(string cueId, float volumeDb = 0f)
    {
        if (catalog.Stream(cueId) is not { } stream || !Throttle(cueId, 40)) return;
        var player = _uiPool[_uiNext++ % _uiPool.Count];
        player.Bus = cueId.StartsWith("ui.", StringComparison.Ordinal) ? AudioMixer.Ui : AudioMixer.Effects;
        player.Stream = stream;
        player.VolumeDb = volumeDb;
        player.PitchScale = 1f + ((GD.Randf() - 0.5f) * 0.04f);
        player.Play();
    }

    public void PlayAt(string cueId, Vector3 position, float volumeDb = 0f)
    {
        if (catalog.Stream(cueId) is not { } stream || !Throttle(cueId, 40)) return;
        var player = _worldPool[_worldNext++ % _worldPool.Count];
        player.GlobalPosition = position;
        player.Stream = stream;
        player.VolumeDb = volumeDb;
        player.PitchScale = 1f + ((GD.Randf() - 0.5f) * 0.06f);
        player.Play();
    }

    private bool Throttle(string key, ulong milliseconds)
    {
        var now = Time.GetTicksMsec();
        if (_lastPlayed.TryGetValue(key, out var last) && now - last < milliseconds) return false;
        _lastPlayed[key] = now;
        return true;
    }

    private void OnUiNode(Node node)
    {
        if (!slots.IsAncestorOf(node)) return;
        if (node is BaseButton) Hook(node);
        // 提醒卡片：按级别给提示音（紧急为警示音，成功为确认音，其余为通知音）。
        else if (node.HasMeta(UiVariants.ToastLevelMeta))
            Play((ToastLevel)node.GetMeta(UiVariants.ToastLevelMeta).AsInt32() == ToastLevel.Urgent ? "ui.warning" : "ui.notify", -4f);
    }

    private void Hook(Node node)
    {
        if (node is not BaseButton button || _hooked.ContainsKey(button)) return;
        var hooks = new ButtonHooks
        {
            Hover = () =>
            {
                if (!button.Disabled && Throttle("ui.hover", 80)) Play("ui.hover", -10f);
            },
        };
        hooks.Forget = () => _hooked.Remove(button);
        button.MouseEntered += hooks.Hover;
        button.TreeExiting += hooks.Forget;
        if (button.ToggleMode && button is CheckButton or CheckBox)
        {
            hooks.Toggled = _ => Play("ui.toggle", -4f);
            button.Toggled += hooks.Toggled;
        }
        else
        {
            hooks.Pressed = () => Play(PressCue(button.ThemeTypeVariation), -3f);
            button.Pressed += hooks.Pressed;
        }
        _hooked[button] = hooks;
    }

    private static string PressCue(StringName variation) => variation.ToString() switch
    {
        UiVariants.PrimaryButton or UiVariants.IconPrimaryButton => "ui.confirm",
        UiVariants.DangerButton => "ui.warning",
        UiVariants.TabButton => "ui.page",
        _ => "ui.click",
    };

    /// <summary>挂在一个按钮上的具名回调：离开时按引用逐个解除。</summary>
    private sealed class ButtonHooks
    {
        public Action Hover = null!;
        public Action Forget = null!;
        public Action? Pressed;
        public BaseButton.ToggledEventHandler? Toggled;
    }
}
