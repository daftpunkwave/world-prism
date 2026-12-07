/*
 * 核心职责：外壳层设置 provider——模态设置面板，分“显示与可读性”“镜头与画质”两组：字号三档（分段选择）、高对比度、减少动效、弹出提醒、
 *          镜头速度、画质，以及恢复默认；每项为“名称 + 说明 / 控件”的设置行，行间以发丝线分隔。
 * 交互契约：实现 ISettingsUi；所有改动经 IPreferencePort 即时生效并持久化；字号与对比度变化会触发主题原地重建，面板随之重开以套用新尺寸。
 * 约束与禁忌：设置只影响本机显示与输入，不触达服务端；暂停、存档等运营操作不放在设置里重复实现。
 */
using System;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Settings;

public sealed class SettingsPanelProvider : IClientProvider, ISettingsUi
{
    private IUiTheme _theme = null!;
    private IPreferencePort _preferences = null!;
    private ILocalizer _text = null!;
    private UiSlots _slots = null!;
    private Control? _modal;

    public void Start(ProviderContext context)
    {
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _slots = context.Slots;
        context.Provide<ISettingsUi>(this);
    }

    private int S(int pixels) => UiKit.Scaled(_theme, pixels);

    public void Open()
    {
        Close();
        _modal = ModalFrame.Create(_theme, _text.T("settings.title"), Close, 620, kicker: _text.T("settings.kicker"));
        var body = ModalFrame.Body(_modal);
        body.AddThemeConstantOverride("separation", 0);
        var current = _preferences.Current;

        body.AddChild(Group(_text.T("settings.group.display")));
        var scale = new HBoxContainer();
        scale.AddThemeConstantOverride("separation", 0);
        var scaleGroup = new ButtonGroup();
        for (var i = 0; i < PlayerPreferences.TextScaleSteps.Count; i++)
        {
            var step = PlayerPreferences.TextScaleSteps[i];
            var button = new Button
            {
                Text = $"{step * 100:0}%",
                ToggleMode = true,
                ButtonGroup = scaleGroup,
                ButtonPressed = Math.Abs(step - current.TextScale) < 0.001,
                CustomMinimumSize = new Vector2(S(76), S(40)),
                FocusMode = Control.FocusModeEnum.All,
                MouseDefaultCursorShape = Control.CursorShape.PointingHand,
            };
            button.Pressed += () => Reopen(p => p with { TextScale = step });
            scale.AddChild(button);
        }
        body.AddChild(Row(_text.T("settings.text_scale"), _text.T("settings.text_scale.hint"), scale));
        body.AddChild(Row(_text.T("settings.high_contrast"), _text.T("settings.high_contrast.hint"),
            Toggle(current.HighContrast, value => Reopen(p => p with { HighContrast = value }))));
        body.AddChild(Row(_text.T("settings.reduce_motion"), _text.T("settings.reduce_motion.hint"),
            Toggle(current.ReduceMotion, value => Update(p => p with { ReduceMotion = value }))));
        body.AddChild(Row(_text.T("settings.notifications"), _text.T("settings.notifications.hint"),
            Toggle(current.NotificationsEnabled, value => Update(p => p with { NotificationsEnabled = value }))));

        body.AddChild(Group(_text.T("settings.group.camera")));
        var speedValue = UiKit.Mono(_theme, $"{current.CameraSpeed:0.0}×", UiTokens.TextPrimary, UiTokens.SizeMono, strong: true);
        speedValue.CustomMinimumSize = new Vector2(S(44), 0);
        speedValue.HorizontalAlignment = HorizontalAlignment.Right;
        var speed = new HSlider { MinValue = 0.5, MaxValue = 2.0, Step = 0.1, Value = current.CameraSpeed, CustomMinimumSize = new Vector2(S(190), S(24)) };
        speed.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        speed.ValueChanged += value =>
        {
            speedValue.Text = $"{value:0.0}×";
            Update(p => p with { CameraSpeed = value });
        };
        body.AddChild(Row(_text.T("settings.camera_speed"), null, UiKit.Row(S(12), speed, speedValue)));
        var graphics = new OptionButton { CustomMinimumSize = new Vector2(S(190), S(42)) };
        foreach (var quality in Enum.GetValues<GraphicsQuality>()) graphics.AddItem(_text.T("settings.graphics." + ProjectionText.Kebab(quality)));
        graphics.Selected = (int)current.Graphics;
        graphics.ItemSelected += index => Update(p => p with { Graphics = (GraphicsQuality)(int)index });
        body.AddChild(Row(_text.T("settings.graphics"), _text.T("settings.graphics.hint"), graphics));

        // 声音：四条音量（百分比）与失焦静音；拖动时实时生效（音频功能订阅偏好）。
        body.AddChild(Group(_text.T("settings.audio")));
        body.AddChild(Row(_text.T("settings.volume.master"), _text.T("settings.audio.hint"), Volume(current.MasterVolume, v => p => p with { MasterVolume = v })));
        body.AddChild(Row(_text.T("settings.volume.music"), null, Volume(current.MusicVolume, v => p => p with { MusicVolume = v })));
        body.AddChild(Row(_text.T("settings.volume.ambience"), null, Volume(current.AmbienceVolume, v => p => p with { AmbienceVolume = v })));
        body.AddChild(Row(_text.T("settings.volume.effects"), null, Volume(current.EffectsVolume, v => p => p with { EffectsVolume = v })));
        body.AddChild(Row(_text.T("settings.audio.mute_unfocused"), null,
            Toggle(current.MuteWhenUnfocused, value => Update(p => p with { MuteWhenUnfocused = value }))));

        // 按键速查：两列键帽 + 说明，热键由各功能自己监听，这里只做展示。
        body.AddChild(Group(_text.T("keys.title")));
        var grid = new GridContainer { Columns = 4 };
        grid.AddThemeConstantOverride("h_separation", S(12));
        grid.AddThemeConstantOverride("v_separation", S(8));
        foreach (var (keys, label) in new[] { ("1–6", "keys.tabs"), ("Space", "keys.pause"), ("Esc", "keys.back"), ("`", "keys.sidebar"),
                     ("F", "keys.focus"), ("H", "keys.home"), ("Z / X", "keys.zoom"), ("Backspace", "keys.previous"),
                     ("WASD", "keys.pan"), ("Q / E", "keys.rotate"), ("R", "keys.rotate_building"), (_text.T("keys.cap.double_click"), "keys.double"),
                     ("F6", "keys.region"), ("M", "map.legend.hint") })
        {
            grid.AddChild(KeyCap(keys));
            var text = UiKit.Small(_theme, _text.T(label), UiTokens.TextSecondary, false);
            text.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            grid.AddChild(text);
        }
        body.AddChild(UiKit.Margin(grid, 0, S(6), 0, S(8)));

        var footer = ModalFrame.Footer(_modal);
        var note = ModalFrame.FooterStatus(_modal);
        note.Text = _text.T("settings.note");
        note.AddThemeColorOverride("font_color", UiTokens.TextMuted);
        note.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        footer.AddChild(UiKit.Ghost(_theme, _text.T("settings.reset"), () =>
        {
            _preferences.ResetToDefaults();
            Open();
        }, IconGlyph.Restore));
        footer.AddChild(UiKit.Button(_theme, _text.T("action.close"), Close, primary: true, icon: IconGlyph.Check));
        _slots.Mount(SlotName.Modal, _modal);
    }

    public void Dispose() => Close();

    private void Update(Func<PlayerPreferences, PlayerPreferences> change) => _preferences.Update(change(_preferences.Current));

    /// <summary>影响尺寸或配色的设置：更新后重开面板，让面板本身也套用新的字号与对比度。</summary>
    private void Reopen(Func<PlayerPreferences, PlayerPreferences> change)
    {
        Update(change);
        Callable.From(Open).CallDeferred();
    }

    /// <summary>键帽：等宽字 + 细边框暗底。</summary>
    private Control KeyCap(string keys)
    {
        var holder = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore, SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin };
        var box = new StyleBoxFlat { BgColor = new Color(0, 0, 0, 0.32f), BorderColor = UiTokens.HairlineStrong };
        box.SetBorderWidthAll(1);
        box.BorderWidthBottom = 2;
        box.SetCornerRadiusAll(3);
        box.ContentMarginLeft = box.ContentMarginRight = S(8);
        box.ContentMarginTop = S(2);
        box.ContentMarginBottom = S(3);
        holder.AddThemeStyleboxOverride("panel", box);
        var label = UiKit.Mono(_theme, keys, UiTokens.TextPrimary, UiTokens.SizeMono, strong: true);
        label.HorizontalAlignment = HorizontalAlignment.Center;
        holder.CustomMinimumSize = new Vector2(S(92), 0);
        holder.AddChild(label);
        return holder;
    }

    /// <summary>音量滑条：0–100%，右侧等宽百分比读数。</summary>
    private Control Volume(double value, Func<double, Func<PlayerPreferences, PlayerPreferences>> change)
    {
        var readout = UiKit.Mono(_theme, $"{value * 100:0}%", UiTokens.TextPrimary, UiTokens.SizeMono, strong: true);
        readout.CustomMinimumSize = new Vector2(S(52), 0);
        readout.HorizontalAlignment = HorizontalAlignment.Right;
        var slider = new HSlider { MinValue = 0, MaxValue = 1, Step = 0.05, Value = value, CustomMinimumSize = new Vector2(S(190), S(24)) };
        slider.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        slider.ValueChanged += next =>
        {
            readout.Text = $"{next * 100:0}%";
            Update(change(next));
        };
        return UiKit.Row(S(12), slider, readout);
    }

    private Control Group(string title) => UiKit.Margin(UiKit.SectionHeader(_theme, title, color: UiTokens.Sodium), 0, S(10), 0, S(4));

    /// <summary>设置行：左侧名称与说明，右侧控件；底边发丝线。</summary>
    private Control Row(string label, string? hint, Control input)
    {
        var texts = UiKit.Column(S(3), UiKit.Body(_theme, label, UiTokens.TextPrimary, false, UiTokens.SizeSmall + 1));
        if (hint is { Length: > 0 }) texts.AddChild(UiKit.Small(_theme, hint, UiTokens.TextMuted));
        texts.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        input.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        var row = UiKit.Row(S(20), texts, input);
        return UiKit.Column(0, UiKit.Margin(row, 0, S(14), 0, S(14)), Rule.Horizontal());
    }

    private static Control Toggle(bool value, Action<bool> changed)
    {
        var toggle = new CheckButton { ButtonPressed = value, FocusMode = Control.FocusModeEnum.All, MouseDefaultCursorShape = Control.CursorShape.PointingHand };
        toggle.Toggled += pressed => changed(pressed);
        return toggle;
    }

    private void Close()
    {
        if (_modal is not null && GodotObject.IsInstanceValid(_modal)) _slots.Unmount(_modal);
        _modal = null;
    }
}
