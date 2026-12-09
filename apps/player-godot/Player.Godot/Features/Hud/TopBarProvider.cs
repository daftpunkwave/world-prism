/*
 * 核心职责：会话层 HUD provider——顶部 64px 的三块玻璃板：
 *          左板（暂停/继续图标键、日期时刻与运行状态、天气与转变预告、章节）、中板（三项读数、水闸分配、公社委托余额）、右板（连接状态、存档/设置/退出图标键）；
 *          时钟暂停时在 HUD 下方显示可点击的“已暂停”细条；章节评估完成后显示纸面评估结果；第二行显示距评估的剩余时间。
 *          空格键暂停/继续；退出键需在 3 秒内再点一次确认；HUD 占用的顶边登记给镜头用于焦点避让。
 * 交互契约：读数与时钟只来自授权投影；暂停/继续经 ICampaignControlPort；回放模式下暂停/继续只控制本地回放进度并标明只读。
 * 约束与禁忌：HUD 不做任何结算；等级阈值以投影给出的 level 为准，不在客户端重新计算；图标键必须带提示文字。
 */
using System;
using System.Linq;
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Hud;

public sealed partial class TopBarProvider : IClientProvider
{
    private ISessionServices _session = null!;
    private IUiTheme _theme = null!;
    private ILocalizer _text = null!;
    private ProjectionText _names = null!;
    private ICampaignOperationsUi _saveLoad = null!;
    private IActionLauncher _actions = null!;
    private ISettingsUi? _settings;
    private ICityPlanningUi? _planning;
    private Button? _planningButton;
    private IHostLifecycle _host = null!;
    private ICameraPort _camera = null!;
    private IWeatherPort? _weatherPort;
    private WeatherChip? _weather;
    private Button _leave = null!;
    private ulong _leaveArmedAt;
    private UiSlots _slots = null!;
    private Control _root = null!;
    private Label _date = null!;
    private Label _tick = null!;
    private Button _clockButton = null!;
    private Label _connection = null!;
    private StatusMark _connectionMark = null!;
    private MeterGauge _relay = null!;
    private MeterGauge _orchard = null!;
    private MeterGauge _migration = null!;
    private Button _watergate = null!;
    private Label _supply = null!;
    private Label _energy = null!;
    private Label _medical = null!;
    private readonly System.Collections.Generic.List<TextureRect> _resourceIcons = [];
    private Control _pausedBanner = null!;
    private Label _pausedText = null!;
    private Control _evaluation = null!;
    private Label _evaluationOutcome = null!;
    private Label _evaluationResources = null!;
    private Tween? _pulse;
    private readonly System.Collections.Generic.List<IDisposable> _subscriptions = [];
    private ClockView? _clock;
    private bool _replayPaused;

    public void Start(ProviderContext context)
    {
        _session = context.Require<ISessionServices>(CapabilityIds.Session);
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _saveLoad = context.Require<ICampaignOperationsUi>(CapabilityIds.CampaignOperations);
        _actions = context.Require<IActionLauncher>(CapabilityIds.Actions);
        _settings = context.TryRequire<ISettingsUi>(CapabilityIds.Settings);
        _planning = context.TryRequire<ICityPlanningUi>(CapabilityIds.CityPlanning);
        _host = context.Require<IHostLifecycle>(CapabilityIds.HostLifecycle);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _weatherPort = context.TryRequire<IWeatherPort>(CapabilityIds.Weather);
        _names = new ProjectionText(_text);
        _slots = context.Slots;
        Build();
        _slots.Mount(SlotName.Hud, _root);
        _subscriptions.Add(_session.Projection.Subscribe(Apply));
        _subscriptions.Add(_session.Connection.Subscribe(ApplyConnection));
        if (_weatherPort is not null && _weather is not null)
        {
            var chip = _weather;
            _subscriptions.Add(_weatherPort.Subscribe(report =>
            {
                chip.Apply(report);
                QueueFit();
            }));
        }
        ApplyConnection(_session.Connection.Current);
        if (_session.Projection.Current is { } state) Apply(state);
        _root.Visible = _session.Projection.Current?.Projection.Campaign is not null;
        _theme.Changed += OnThemeChanged;
        ReportObstruction();
        QueueFit();
    }

    /// <summary>HUD 占用的顶边（含间隙）登记给镜头；HUD 隐藏时撤销。</summary>
    private void OnPlanningChanged(bool active)
    {
        if (_planningButton is not null && GodotObject.IsInstanceValid(_planningButton))
            _planningButton.ThemeTypeVariation = active ? UiVariants.IconPrimaryButton : UiVariants.IconButton;
    }

    private void ReportObstruction() =>
        _camera.SetObstruction("hud", Side.Top, _root.Visible ? UiTokens.HudTop + S(UiTokens.HudHeight) + UiTokens.PanelGap : 0);

    private bool OnHotkey(Key key)
    {
        if (!_root.Visible || key != Key.Space) return false;
        ToggleClock();
        return true;
    }

    /// <summary>退出确认：第一次点击把按钮转为危险态并提示，3 秒内再次点击才退出会话。</summary>
    private void Leave()
    {
        var now = Time.GetTicksMsec();
        if (_leaveArmedAt != 0 && now - _leaveArmedAt < 3000)
        {
            _host.EndSession("user");
            return;
        }
        _leaveArmedAt = now;
        _leave.ThemeTypeVariation = UiVariants.DangerButton;
        _leave.TooltipText = _text.T("hud.leave_confirm");
        _leave.Text = _text.T("hud.leave_confirm");
        _leave.GetTree().CreateTimer(3.0).Timeout += () =>
        {
            if (!GodotObject.IsInstanceValid(_leave) || Time.GetTicksMsec() - _leaveArmedAt < 2900) return;
            _leaveArmedAt = 0;
            _leave.ThemeTypeVariation = UiVariants.IconButton;
            _leave.TooltipText = _text.T("hud.leave");
            _leave.Text = string.Empty;
            QueueFit();
        };
        QueueFit();
    }

    public void Dispose()
    {
        if (_planning is not null) _planning.ActiveChanged -= OnPlanningChanged;
        _theme.Changed -= OnThemeChanged;
        _camera.SetObstruction("hud", Side.Top, 0);
        foreach (var subscription in _subscriptions) subscription.Dispose();
        _slots.Unmount(_root);
    }

    private int S(int pixels) => UiKit.Scaled(_theme, pixels);

    private void Build()
    {
        _root = new Control { Name = "TopBar", MouseFilter = Control.MouseFilterEnum.Ignore };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        var bar = UiKit.Row(S(12));
        bar.Name = "HudBar";
        bar.SetAnchorsPreset(Control.LayoutPreset.TopWide);
        bar.OffsetLeft = UiTokens.SafeMargin;
        bar.OffsetRight = -UiTokens.SafeMargin;
        bar.OffsetTop = UiTokens.HudTop;
        bar.OffsetBottom = UiTokens.HudTop + S(UiTokens.HudHeight);
        _root.AddChild(bar);

        bar.AddChild(Plate(BuildClock(), 10, 18));
        bar.AddChild(UiKit.Spacer());
        bar.AddChild(Plate(BuildReadouts(), 22, 22));
        bar.AddChild(UiKit.Spacer());
        bar.AddChild(Plate(BuildSystem(), 16, 10));
        _bar = bar;
        _root.Resized += QueueFit;

        BuildPausedBanner();
        BuildEvaluation();
        _root.AddChild(HotkeyListener.Create("HudHotkeys", _slots, OnHotkey));
    }

    private HBoxContainer _bar = null!;
    private readonly System.Collections.Generic.List<GlassFrame> _plates = [];
    private readonly System.Collections.Generic.List<(int Left, int Right)> _platePadding = [];

    /// <summary>字号偏好变化：HUD 高度、板高、暂停条与评估纸的位置随之重算，再按宽度收拢。</summary>
    private void OnThemeChanged()
    {
        _bar.OffsetBottom = UiTokens.HudTop + S(UiTokens.HudHeight);
        foreach (var plate in _plates) plate.CustomMinimumSize = new Vector2(0, S(UiTokens.HudHeight));
        _pausedBanner.OffsetTop = UiTokens.HudTop + S(UiTokens.HudHeight) + S(14);
        _pausedBanner.OffsetBottom = _pausedBanner.OffsetTop + S(46);
        _evaluation.OffsetTop = UiTokens.HudTop + S(UiTokens.HudHeight) + S(70);
        _evaluation.OffsetBottom = _evaluation.OffsetTop + S(220);
        ReportObstruction();
        QueueFit();
    }
    private Control _chapterBlock = null!;
    private Control _chapterRule = null!;
    private bool _fitQueued;

    private void QueueFit()
    {
        if (_fitQueued) return;
        _fitQueued = true;
        Callable.From(FitToWidth).CallDeferred();
    }

    /// <summary>
    /// 窄屏或大字号时按优先级收拢，保证 HUD 不溢出：先隐去章节，再把连接文字收进提示（保留形状标记），最后收窄读数。
    /// </summary>
    private void FitToWidth()
    {
        _fitQueued = false;
        if (!GodotObject.IsInstanceValid(_bar) || !_bar.IsInsideTree()) return;
        var available = _root.Size.X - (UiTokens.SafeMargin * 2);
        _bar.AddThemeConstantOverride("separation", S(12));
        for (var i = 0; i < _plates.Count; i++) _plates[i].SetPadding(S(_platePadding[i].Left), 0, S(_platePadding[i].Right), 0);
        _chapterBlock.Visible = _chapterRule.Visible = true;
        _connection.Visible = true;
        _compactTick = false;
        RefreshTick();
        if (_weather is not null) _weather.Compact = false;
        _waterKicker.Visible = _delegationKicker.Visible = true;
        foreach (var icon in _resourceIcons) icon.Show();
        foreach (var meter in new[] { _relay, _orchard, _migration }) meter.Root.CustomMinimumSize = new Vector2(S(184), 0);
        var steps = new Action[]
        {
            () =>
            {
                foreach (var icon in _resourceIcons) icon.Hide();
            },
            // 天气只留图标与名字，转变预告收进提示。
            () =>
            {
                if (_weather is not null) _weather.Compact = true;
            },
            () => _chapterBlock.Visible = _chapterRule.Visible = false,
            () => _connection.Visible = false,
            () =>
            {
                foreach (var meter in new[] { _relay, _orchard, _migration }) meter.Root.CustomMinimumSize = new Vector2(S(150), 0);
            },
            // 再不够：时钟第二行只留运行状态（距评估的剩余时间进提示）。
            () =>
            {
                _compactTick = true;
                RefreshTick();
            },
            // 小窗口：水闸与委托余额去掉小标题（标题进提示），读数条再收窄。
            () => _waterKicker.Visible = _delegationKicker.Visible = false,
            () =>
            {
                foreach (var meter in new[] { _relay, _orchard, _migration }) meter.Root.CustomMinimumSize = new Vector2(S(118), 0);
            },
            // 最后收紧板内留白与板间距，不缩小字号、不丢弃关键操作。
            () =>
            {
                foreach (var plate in _plates) plate.SetPadding(S(8), 0, S(8), 0);
                _bar.AddThemeConstantOverride("separation", S(6));
            },
        };
        foreach (var step in steps)
        {
            if (_bar.GetCombinedMinimumSize().X <= available) break;
            step();
        }
        _connectionMark.TooltipText = _connection.Visible ? string.Empty : _connection.Text;
        _connectionMark.MouseFilter = _connection.Visible ? Control.MouseFilterEnum.Ignore : Control.MouseFilterEnum.Pass;
    }

    /// <summary>HUD 玻璃板：固定高度、内容垂直居中、带工程角标。</summary>
    private GlassFrame Plate(Control content, int padLeft, int padRight)
    {
        var plate = UiKit.GlassPanel(_theme, GlassTone.Normal, marks: FrameMarks.Feature | FrameMarks.Steel, padH: 0, padV: 0);
        plate.SetPadding(S(padLeft), 0, S(padRight), 0);
        plate.CustomMinimumSize = new Vector2(0, S(UiTokens.HudHeight));
        _plates.Add(plate);
        _platePadding.Add((padLeft, padRight));
        plate.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        content.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        plate.AddChild(content);
        return plate;
    }

    private Control BuildClock()
    {
        _clockButton = UiKit.IconButton(_theme, IconGlyph.Pause, _text.T("hud.pause"), ToggleClock);
        var clock = UiKit.Column(S(1));
        clock.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _date = UiKit.Title(_theme, string.Empty, UiTokens.SizeHeading, strong: true);
        _tick = UiKit.Mono(_theme, string.Empty, UiTokens.TextMuted, UiTokens.SizeMicro);
        if (_weatherPort is not null)
        {
            // 天气跟在日期后面（同一行，基线对齐），不另占一块，窄屏时不挤掉章节。
            _weather = new WeatherChip(_theme, _text);
            var dateRow = UiKit.Row(S(12), _date, _weather.Root);
            clock.AddChild(dateRow);
        }
        else
        {
            clock.AddChild(_date);
        }
        clock.AddChild(_tick);
        var chapter = UiKit.Column(S(2));
        chapter.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _chapterKicker = UiKit.Kicker(_theme, string.Empty, UiTokens.Sodium, UiTokens.SizeMicro);
        _chapterTitle = UiKit.Title(_theme, string.Empty, UiTokens.SizeSmall + 1, UiTokens.TextSecondary);
        chapter.AddChild(_chapterKicker);
        chapter.AddChild(_chapterTitle);
        _chapterBlock = chapter;
        _chapterRule = Rule.Upright(S(36));
        return UiKit.Row(S(14), _clockButton, clock, _chapterRule, chapter);
    }

    private Control BuildReadouts()
    {
        _relay = new MeterGauge(_theme, _text.T("hud.meter.relay"), "relay");
        _orchard = new MeterGauge(_theme, _text.T("hud.meter.orchard"), "orchard");
        _migration = new MeterGauge(_theme, _text.T("hud.meter.migration"), "migration");

        var water = UiKit.Column(S(1));
        water.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _waterKicker = UiKit.Kicker(_theme, _text.T("hud.watergate"), UiTokens.TextSecondary, UiTokens.SizeMicro);
        water.AddChild(_waterKicker);
        _watergate = UiKit.Ghost(_theme, "—", () => _actions.OpenWatergate(), IconGlyph.Water);
        _watergate.CustomMinimumSize = new Vector2(0, S(32));
        _watergate.AddThemeColorOverride("font_color", UiTokens.Verdigris.Lightened(0.1f));
        _watergate.AddThemeColorOverride("icon_normal_color", UiTokens.Verdigris);
        _watergate.AddThemeConstantOverride("h_separation", S(6));
        _watergate.TooltipText = _text.T("action.watergate.title");
        var flat = new StyleBoxFlat { BgColor = new Color(0, 0, 0, 0) };
        flat.ContentMarginLeft = 0;
        flat.ContentMarginRight = S(6);
        flat.ContentMarginTop = flat.ContentMarginBottom = S(2);
        _watergate.AddThemeStyleboxOverride("normal", flat);
        water.AddChild(_watergate);

        var delegation = UiKit.Column(S(4));
        delegation.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _delegationKicker = UiKit.Kicker(_theme, _text.T("hud.delegation"), UiTokens.TextSecondary, UiTokens.SizeMicro);
        delegation.AddChild(_delegationKicker);
        delegation.TooltipText = _text.T("hud.delegation");
        delegation.MouseFilter = Control.MouseFilterEnum.Pass;
        _supply = UiKit.Mono(_theme, "—", UiTokens.TextPrimary, UiTokens.SizeSubheading, strong: true);
        _energy = UiKit.Mono(_theme, "—", UiTokens.TextPrimary, UiTokens.SizeSubheading, strong: true);
        _medical = UiKit.Mono(_theme, "—", UiTokens.TextPrimary, UiTokens.SizeSubheading, strong: true);
        delegation.AddChild(UiKit.Row(S(14), Resource("supply", _text.T("hud.supply"), _supply),
            Resource("energy", _text.T("hud.energy"), _energy), Resource("medical", _text.T("hud.medical"), _medical)));

        return UiKit.Row(S(22), _relay.Root, _orchard.Root, _migration.Root, Rule.Upright(S(40)), water, Rule.Upright(S(40)), delegation);
    }

    private Label _waterKicker = null!;
    private Label _delegationKicker = null!;

    private Control Resource(string iconName, string name, Label value)
    {
        var texture = GD.Load<Texture2D>($"res://Assets/ui/icons/prologue/{iconName}.svg");
        var icon = UiIcons.View(texture, S(16), UiTokens.TextSecondary);
        _resourceIcons.Add(icon);
        return UiKit.Row(S(6), icon, UiKit.Small(_theme, name, UiTokens.TextSecondary, false), value);
    }

    private Control BuildSystem()
    {
        _connectionMark = StatusMark.Create(StatusLevel.Neutral, UiTokens.TextMuted, S(10));
        _connection = UiKit.Text(_theme, string.Empty, UiFontRole.SansMedium, UiTokens.SizeLabel, UiTokens.TextSecondary);
        var status = UiKit.Row(S(8), _connectionMark, _connection);
        status.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        var row = UiKit.Row(S(6), status, UiKit.Gap(S(8)), Rule.Upright(S(36)), UiKit.Gap(S(4)));
        if (_planning is not null)
        {
            _planningButton = UiKit.IconButton(_theme, IconGlyph.Grid, _text.T("hud.planning"), () => _planning.SetActive(!_planning.Active));
            _planning.ActiveChanged += OnPlanningChanged;
            row.AddChild(_planningButton);
        }
        row.AddChild(UiKit.IconButton(_theme, IconGlyph.Save, _text.T("hud.save"), () => _saveLoad.OpenSaveLoad()));
        if (_settings is not null) row.AddChild(UiKit.IconButton(_theme, IconGlyph.Settings, _text.T("hud.settings"), () => _settings.Open()));
        _leave = UiKit.IconButton(_theme, IconGlyph.Exit, _text.T("hud.leave"), Leave);
        _leave.Name = "HudLeave";
        row.AddChild(_leave);
        return row;
    }

    private Label _chapterKicker = null!;
    private Label _chapterTitle = null!;
    private string _tickMode = string.Empty;
    private string _tickEvaluation = string.Empty;
    private bool _compactTick;

    /// <summary>时钟第二行：运行状态 + 距章节评估的剩余时间；窄屏收拢时只留状态，剩余时间放进提示。</summary>
    private void RefreshTick()
    {
        var full = _tickEvaluation.Length > 0 ? $"{_tickMode}  ·  {_tickEvaluation}" : _tickMode;
        _tick.Text = _compactTick ? _tickMode : full;
        _tick.TooltipText = _compactTick ? full : string.Empty;
        _tick.MouseFilter = _compactTick ? Control.MouseFilterEnum.Pass : Control.MouseFilterEnum.Ignore;
    }

    private void Apply(ProjectionState state)
    {
        // 内容包在登录完成后才到达，章节文字随投影刷新时补上。
        if (_session.Content.Content is { } content && _chapterTitle.Text != content.ChapterTitle)
        {
            _chapterKicker.Text = content.Ui.HudKicker;
            _chapterTitle.Text = content.ChapterTitle;
            QueueFit();
        }
        var projection = state.Projection;
        var visible = projection.Campaign is not null;
        if (_root.Visible != visible)
        {
            _root.Visible = visible;
            ReportObstruction();
        }
        _clock = projection.Clock;
        _date.Text = _text.Format("hud.day_hour", projection.Clock.Day, projection.Clock.Hour);
        var evaluation = _session.Content.Content?.Clock.EvaluationTick;
        _tickMode = _text.T("hud.mode." + ProjectionText.Kebab(projection.Clock.Mode));
        _tickEvaluation = evaluation is { } at && at > projection.Clock.WorldTick && projection.Campaign?.Outcome is null
            ? _text.Format("hud.evaluation_in", _names.Remaining(at, projection.Clock.WorldTick))
            : string.Empty;
        RefreshTick();
        var paused = projection.Clock.Mode == ClockMode.Paused;
        var replay = _session.Mode == SessionMode.Replay;
        RefreshClockButton(replay ? _replayPaused : paused, replay);
        _pausedBanner.Visible = paused && !replay && projection.Campaign?.Status == CampaignStatus.Running;
        if (projection.Meters is { } meters)
        {
            _relay.Apply(meters.RelayStability, _names.Level(meters.RelayStability.Level));
            _orchard.Apply(meters.OrchardWater, _names.Level(meters.OrchardWater.Level));
            _migration.Apply(meters.MigrationSafety, _names.Level(meters.MigrationSafety.Level));
            _watergate.Text = _names.Allocation(meters.WatergateAllocation);
        }
        var commons = projection.Stockpiles.FirstOrDefault(s => s.Delegation is not null);
        if (commons?.Delegation is { } delegation)
        {
            _supply.Text = delegation.Remaining.Supply.ToString();
            _energy.Text = delegation.Remaining.Energy.ToString();
            _medical.Text = delegation.Remaining.Medical.ToString();
        }
        else
        {
            _supply.Text = _energy.Text = _medical.Text = "—";
        }
        if (projection.Campaign is { Status: CampaignStatus.Evaluated } campaign)
        {
            _evaluationOutcome.Text = campaign.Outcome is { } value ? _text.T("hud.outcome." + ProjectionText.Kebab(value)) : string.Empty;
            _evaluationResources.Text = projection.CityResources is { } city
                ? $"{_text.T("hud.city_resources")}　{_text.T("hud.energy")} {city.Energy} · {_text.T("hud.res.materials")} {city.Materials} · {_text.T("hud.res.food")} {city.Food} · {_text.T("hud.supply")} {city.Supply} · {_text.T("hud.medical")} {city.Medical} · {_text.T("hud.res.water")} {city.Water}"
                : string.Empty;
            if (!_evaluation.Visible) UiKit.FadeIn(_evaluation, _theme.ReduceMotion, UiTokens.MotionSlow, 12f);
            _evaluation.Visible = true;
        }
        else
        {
            _evaluation.Visible = false;
        }
    }
}
