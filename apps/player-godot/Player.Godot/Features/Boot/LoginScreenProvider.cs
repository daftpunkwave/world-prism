/*
 * 核心职责：外壳层启动界面 provider——全屏登录：左侧展示级标题与引言、带角标的表单板（服务端回环地址、玩家令牌、进入会话、离线回放），
 *          状态行说明上次会话结束或装配失败的原因；左下角为版本标识。背景为左暗右透的渐变，让展示环绕的城市从右侧透出。
 * 交互契约：经 IHostLifecycle 请求装配会话层；会话开始时隐藏、会话结束或装配失败时重新显示；登录前镜头处于展示环绕模式。
 * 约束与禁忌：令牌只在点击进入时交给宿主并立即清空输入框；不保存令牌；地址只接受回环主机。
 */
using Godot;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Boot;

public sealed class LoginScreenProvider : IClientProvider
{
    private IHostLifecycle _host = null!;
    private IUiTheme _theme = null!;
    private ILocalizer _text = null!;
    private ICameraPort _camera = null!;
    private IPreferencePort _preferences = null!;
    private UiSlots _slots = null!;
    private Control _root = null!;
    private Control _column = null!;
    private LineEdit _address = null!;
    private LineEdit _token = null!;
    private Label _status = null!;
    private Control _statusRow = null!;
    private TextureRect _statusIcon = null!;
    private Button _enter = null!;
    private Button _replay = null!;

    public void Start(ProviderContext context)
    {
        _host = context.Require<IHostLifecycle>(CapabilityIds.HostLifecycle);
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _slots = context.Slots;
        Build();
        _slots.Mount(SlotName.BootScreen, _root);
        _camera.SetAttractMode(true);
        _host.SessionStarted += OnSessionStarted;
        _host.SessionEnded += OnSessionEnded;
        _host.AssemblyFailed += OnAssemblyFailed;
    }

    public void Dispose()
    {
        _host.SessionStarted -= OnSessionStarted;
        _host.SessionEnded -= OnSessionEnded;
        _host.AssemblyFailed -= OnAssemblyFailed;
        _slots.Unmount(_root);
    }

    private int S(int pixels) => UiKit.Scaled(_theme, pixels);

    private void Build()
    {
        _root = new Control { Name = "LoginScreen", MouseFilter = Control.MouseFilterEnum.Ignore };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(Gradient(new Vector2(0, 0.5f), new Vector2(1, 0.5f),
            [new Color(0.012f, 0.016f, 0.02f, 0.96f), new Color(0.015f, 0.02f, 0.026f, 0.82f), new Color(0.02f, 0.025f, 0.03f, 0f)], [0f, 0.36f, 0.74f]));
        _root.AddChild(Gradient(new Vector2(0.5f, 0), new Vector2(0.5f, 1),
            [new Color(0, 0, 0, 0), new Color(0.01f, 0.012f, 0.016f, 0.6f)], [0.55f, 1f]));

        // 左侧整列高度铺满并垂直居中：内容高度随字号偏好变化时也不会被推出屏幕。
        var column = UiKit.Column(0);
        column.Name = "LoginColumn";
        column.SetAnchorsPreset(Control.LayoutPreset.LeftWide);
        column.OffsetLeft = S(128);
        column.OffsetRight = S(128) + S(560);
        column.OffsetTop = UiTokens.SafeMargin;
        column.OffsetBottom = -S(72);
        column.Alignment = BoxContainer.AlignmentMode.Center;
        _root.AddChild(column);
        _column = column;

        column.AddChild(UiKit.Kicker(_theme, _text.T("app.subtitle"), UiTokens.Sodium));
        column.AddChild(UiKit.Gap(0, S(10)));
        var title = UiKit.Display(_theme, _text.T("app.title"), UiTokens.SizeDisplay, new Color(0.96f, 0.95f, 0.92f));
        title.AddThemeConstantOverride("outline_size", 0);
        column.AddChild(title);
        column.AddChild(UiKit.Gap(0, S(14)));
        column.AddChild(new ColorRect { Color = UiTokens.Sodium, CustomMinimumSize = new Vector2(S(56), 2), SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin, MouseFilter = Control.MouseFilterEnum.Ignore });
        column.AddChild(UiKit.Gap(0, S(18)));
        var lead = UiKit.Body(_theme, _text.T("boot.footer"), UiTokens.TextSecondary);
        lead.CustomMinimumSize = new Vector2(S(548), 0);
        lead.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
        column.AddChild(lead);
        column.AddChild(UiKit.Gap(0, S(34)));

        var card = UiKit.GlassPanel(_theme, GlassTone.Raised, marks: FrameMarks.Feature | FrameMarks.SteelHeavy, padH: 30, padV: 30);
        var form = UiKit.Column(S(18));
        card.AddChild(form);
        column.AddChild(card);

        _address = new LineEdit { Text = _host.DefaultServerAddress };
        _address.AddThemeFontOverride("font", _theme.MonoFont);
        form.AddChild(UiKit.Field(_theme, _text.T("boot.server"), _address));
        _token = new LineEdit { Secret = true, PlaceholderText = _text.T("boot.token_hint") };
        _token.TextSubmitted += _ => Enter();
        form.AddChild(UiKit.Field(_theme, _text.T("boot.token"), _token));
        _enter = UiKit.Button(_theme, _text.T("boot.enter"), Enter, primary: true, icon: IconGlyph.ArrowRight);
        _enter.IconAlignment = HorizontalAlignment.Right;
        _enter.CustomMinimumSize = new Vector2(0, S(50));
        _enter.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        form.AddChild(_enter);

        var or = UiKit.Kicker(_theme, _text.T("boot.or"), UiTokens.TextMuted, UiTokens.SizeMicro);
        form.AddChild(UiKit.Row(S(12), Rule.Horizontal(), or, Rule.Horizontal()));
        _replay = UiKit.Button(_theme, _text.T("boot.replay"), Replay, icon: IconGlyph.PlayCircle);
        _replay.CustomMinimumSize = new Vector2(0, S(48));
        _replay.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        form.AddChild(_replay);
        form.AddChild(UiKit.Small(_theme, _text.T("boot.replay_hint"), UiTokens.TextMuted));

        column.AddChild(UiKit.Gap(0, S(16)));
        _statusIcon = UiIcons.View(IconGlyph.Warning, S(18), UiTokens.Strained);
        _statusIcon.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        _status = UiKit.Body(_theme, string.Empty, UiTokens.Strained, true, UiTokens.SizeSmall);
        _status.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _statusRow = UiKit.Row(S(10), _statusIcon, _status);
        // 状态行常驻占位（透明），避免出现提示时整列跳动。
        _statusRow.CustomMinimumSize = new Vector2(0, S(48));
        _statusRow.Modulate = new Color(1, 1, 1, 0);
        column.AddChild(_statusRow);

        var build = UiKit.Mono(_theme, _text.T("boot.build"), UiTokens.TextMuted, UiTokens.SizeMicro);
        build.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        build.OffsetLeft = S(128);
        build.OffsetTop = -S(48);
        build.OffsetBottom = -S(28);
        build.GrowVertical = Control.GrowDirection.Begin;
        _root.AddChild(build);
        UiKit.FadeIn(column, _preferences.Current.ReduceMotion, 0.6f, 18f);
    }

    private static TextureRect Gradient(Vector2 from, Vector2 to, Color[] colors, float[] offsets)
    {
        var rect = new TextureRect
        {
            Texture = new GradientTexture2D
            {
                Width = 256, Height = 256, FillFrom = from, FillTo = to,
                Gradient = new Gradient { Colors = colors, Offsets = offsets },
            },
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
            StretchMode = TextureRect.StretchModeEnum.Scale,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        rect.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        return rect;
    }

    private void Enter()
    {
        var address = _address.Text.Trim();
        if (!LoopbackAddress.IsLoopbackHttp(address))
        {
            ShowStatus(_text.T("boot.error.invalid_address"));
            return;
        }
        var token = _token.Text.Trim();
        if (token.Length == 0)
        {
            ShowStatus(_text.T("boot.error.token_required"));
            _token.GrabFocus();
            return;
        }
        _token.Text = string.Empty;
        ShowStatus(_text.T("boot.connecting"), UiTokens.TextSecondary, IconGlyph.Clock);
        SetBusy(true);
        _host.BeginSession(new SessionRequest(SessionMode.Live, token, address));
    }

    private void Replay()
    {
        ShowStatus(_text.T("boot.connecting"), UiTokens.TextSecondary, IconGlyph.Clock);
        SetBusy(true);
        _host.BeginSession(new SessionRequest(SessionMode.Replay, null, _address.Text.Trim()));
    }

    private void OnSessionStarted()
    {
        _root.Visible = false;
        SetBusy(false);
        ShowStatus(string.Empty);
        _camera.SetAttractMode(false);
    }

    private void OnSessionEnded(string? reasonKey)
    {
        _root.Visible = true;
        SetBusy(false);
        _camera.SetAttractMode(true);
        ShowStatus(reasonKey is null ? string.Empty : _text.T("boot.ended." + reasonKey), reasonKey == "user" ? UiTokens.TextSecondary : null,
            reasonKey == "user" ? IconGlyph.Info : IconGlyph.Warning);
        UiKit.FadeIn(_column, _preferences.Current.ReduceMotion, UiTokens.MotionSlow, 12f);
    }

    private void OnAssemblyFailed(string message)
    {
        _root.Visible = true;
        SetBusy(false);
        ShowStatus(_text.T("boot.ended.assembly") + message);
    }

    private void SetBusy(bool busy)
    {
        _enter.Disabled = busy;
        _replay.Disabled = busy;
    }

    private void ShowStatus(string message, Color? color = null, IconGlyph icon = IconGlyph.Warning)
    {
        var tint = color ?? UiTokens.Strained;
        _status.Text = message;
        _status.AddThemeColorOverride("font_color", tint);
        _statusIcon.Texture = UiIcons.Texture(icon, 18);
        _statusIcon.SelfModulate = tint;
        _statusRow.Modulate = new Color(1, 1, 1, message.Length > 0 ? 1 : 0);
    }
}
