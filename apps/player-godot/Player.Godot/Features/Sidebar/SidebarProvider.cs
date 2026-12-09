/*
 * 核心职责：会话层侧栏 provider——右侧玻璃面板：图标页签栏（人物、地点、任务、协议、证据、收件）、要事条、页签标题与计数及其主动作、
 *          可滚动的条目列表；可收起为窄图标轨（` 键或标题栏按钮），与地图选择双向联动。
 * 交互契约：页签内容由各 SidebarTab 按授权投影重建（投影更新时页签的 RenderKey 未变则跳过，避免每跳时钟整页重建造成卡顿）；选中地图对象时自动切到对应页签并滚动到该条目；条目上的动作经 IActionLauncher 打开行动面板。
 *          热键 1–6 切换页签（收起时自动展开），` 收起/展开；进入城市规划时自动收起、退出时恢复；
 *          面板占用的屏幕宽度登记给镜头（ICameraPort.SetObstruction），镜头焦点随之居中到未遮挡区域。
 * 约束与禁忌：侧栏只呈现投影与发起意图；人物列表与地点列表与画布点击等价，保证不依赖 3D 拾取也能完成操作。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class SidebarProvider : IClientProvider
{
    private const string ObstructionOwner = "sidebar";
    private readonly List<IDisposable> _subscriptions = [];
    private readonly List<SidebarTab> _tabs = [];
    private readonly List<Button> _tabButtons = [];
    private readonly List<Button> _miniButtons = [];
    private SidebarContext _context = null!;
    private UiSlots _slots = null!;
    private ICityPlanningUi _planning = null!;
    private Control _root = null!;
    private ScrollContainer _scroll = null!;
    private VBoxContainer _content = null!;
    private Label _heading = null!;
    private Label _count = null!;
    private Button _headerAction = null!;
    private PriorityStrip _priority = null!;
    private GlassFrame _panel = null!;
    private GlassFrame _mini = null!;
    private int _active;
    private bool _collapsed;
    private bool _collapsedBeforePlanning;
    private ProjectionState? _state;
    private object? _renderedKey;
    private (float Scale, bool HighContrast) _themeShape;

    public void Start(ProviderContext context)
    {
        _context = new SidebarContext(
            context.Require<ISessionServices>(CapabilityIds.Session),
            context.Require<ISelectionPort>(CapabilityIds.Selection),
            context.Require<IUiTheme>(CapabilityIds.UiTheme),
            context.Require<ILocalizer>(CapabilityIds.Localization),
            context.Require<IActionLauncher>(CapabilityIds.Actions),
            context.Require<ICameraPort>(CapabilityIds.Camera),
            context.Require<IWorldStage>(CapabilityIds.Stage),
            context.Require<IScenePresentation>(CapabilityIds.ScenePresentation));
        _planning = context.Require<ICityPlanningUi>(CapabilityIds.CityPlanning);
        _slots = context.Slots;
        _tabs.AddRange([new PeopleTab(_context), new SitesTab(_context), new TasksTab(_context), new AgreementsTab(_context),
            new NotebookTab(_context), new InboxTab(_context)]);
        Build();
        _slots.Mount(SlotName.Sidebar, _root);
        _subscriptions.Add(_context.Session.Projection.Subscribe(OnProjection));
        _subscriptions.Add(_context.Selection.Subscribe(OnSelection));
        _subscriptions.Add(_context.Session.Connection.Subscribe(_ => RefreshConnection()));
        _subscriptions.Add(_context.Session.Commands.SubscribeLedger(_ =>
        {
            if (_tabs[_active] is TasksTab) Render();
        }));
        _planning.ActiveChanged += OnPlanning;
        if (_context.Session.Projection.Current is { } state) OnProjection(state);
    }

    public void Dispose()
    {
        _context.Theme.Changed -= OnThemeChanged;
        _planning.ActiveChanged -= OnPlanning;
        _context.Camera.SetObstruction(ObstructionOwner, Side.Right, 0);
        foreach (var subscription in _subscriptions) subscription.Dispose();
        _slots.Unmount(_root);
    }

    private int S(int pixels) => UiKit.Scaled(_context.Theme, pixels);

    private int PanelWidth => UiTokens.SidebarWidthAt(_context.Theme);

    /// <summary>侧栏宽度与顶边随字号偏好重算（HUD 高度同样随字号缩放）。</summary>
    private void Relayout()
    {
        var top = UiTokens.HudTop + S(UiTokens.HudHeight) + UiTokens.PanelGap;
        _panel.OffsetLeft = -PanelWidth - UiTokens.SafeMargin;
        _panel.OffsetRight = -UiTokens.SafeMargin;
        _panel.OffsetTop = top;
        _panel.OffsetBottom = -UiTokens.SafeMargin;
        _mini.OffsetLeft = -S(64) - UiTokens.SafeMargin;
        _mini.OffsetRight = -UiTokens.SafeMargin;
        _mini.OffsetTop = top;
        ReportObstruction();
    }

    /// <summary>
    /// 主题变化：重排面板；界面倍率或高对比度变了才立即重建条目（行内间距与配色随之变化，不能等投影变化），
    /// 其他偏好（音量、画质等）也会触发主题刷新，此时不重建。
    /// </summary>
    private void OnThemeChanged()
    {
        Relayout();
        var shape = (_context.Theme.Scale, _context.Theme.HighContrast);
        if (shape == _themeShape) return;
        _themeShape = shape;
        if (_state is not null) _priority.Refresh(_state.Projection);
        Render();
    }

    private void ReportObstruction()
    {
        var visible = _root.Visible;
        var width = !visible ? 0 : _collapsed ? S(64) + UiTokens.SafeMargin + UiTokens.PanelGap : PanelWidth + UiTokens.SafeMargin + UiTokens.PanelGap;
        _context.Camera.SetObstruction(ObstructionOwner, Side.Right, width);
    }

    private void Build()
    {
        var theme = _context.Theme;
        _root = new Control { Name = "Sidebar", MouseFilter = Control.MouseFilterEnum.Ignore };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        var panel = UiKit.GlassPanel(theme, GlassTone.Normal, marks: FrameMarks.Feature | FrameMarks.SteelHeavy, padH: 0, padV: 0);
        panel.Name = "SidebarPanel";
        panel.SetAnchorsPreset(Control.LayoutPreset.RightWide);
        // 内容最小宽度超出时向左生长，绝不被推出屏幕右缘。
        panel.GrowHorizontal = Control.GrowDirection.Begin;
        _panel = panel;
        _root.AddChild(panel);
        _mini = BuildMini();
        _root.AddChild(_mini);
        Relayout();
        _themeShape = (theme.Scale, theme.HighContrast);
        theme.Changed += OnThemeChanged;
        var column = UiKit.Column(0);
        panel.AddChild(column);

        // 页签栏：图标在上、标签在下，选中态为琥珀色与底边线；按钮提示里带热键序号。
        var rail = UiKit.Row(0);
        rail.Name = "TabRail";
        var group = new ButtonGroup();
        for (var i = 0; i < _tabs.Count; i++)
        {
            var index = i;
            var tab = _tabs[i];
            var button = new Button
            {
                // 节点名不能含“.”，按“Tab_页签键”命名，便于验证脚本定位。
                Name = "Tab_" + tab.TitleKey.Replace('.', '_'),
                Text = _context.Text.T(tab.TitleKey),
                Icon = UiIcons.Texture(tab.Icon, 22),
                ThemeTypeVariation = UiVariants.TabButton,
                ToggleMode = true,
                ButtonGroup = group,
                ButtonPressed = i == 0,
                VerticalIconAlignment = VerticalAlignment.Top,
                IconAlignment = HorizontalAlignment.Center,
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
                CustomMinimumSize = new Vector2(0, S(60)),
                FocusMode = Control.FocusModeEnum.All,
                MouseDefaultCursorShape = Control.CursorShape.PointingHand,
                TooltipText = $"{_context.Text.T(tab.TitleKey)}  ({i + 1})",
            };
            button.Pressed += () => Activate(index);
            _tabButtons.Add(button);
            rail.AddChild(button);
        }
        RefreshTabSelection();
        column.AddChild(UiKit.Margin(rail, S(4), S(4), S(4), 0));
        column.AddChild(Rule.Horizontal());

        // 要事条：常驻在页签栏下方，任何页签下都能看到最急的三件事。
        _priority = new PriorityStrip(_context, OpenTab);
        column.AddChild(_priority.Build());

        // 页签标题：宋体标题 + 计数 + 主动作 + 收起按钮。
        _heading = UiKit.Title(theme, string.Empty, UiTokens.SizeHeading, strong: true);
        _count = UiKit.Mono(theme, string.Empty, UiTokens.TextMuted, UiTokens.SizeLabel);
        _count.SizeFlagsVertical = Control.SizeFlags.ShrinkEnd;
        _headerAction = UiKit.Button(theme, string.Empty, RunHeaderAction);
        _headerAction.CustomMinimumSize = new Vector2(0, S(36));
        var collapse = UiKit.IconButton(theme, IconGlyph.ChevronRight, _context.Text.T("sidebar.collapse"), () => SetCollapsed(true), 36);
        collapse.Name = "SidebarCollapse";
        var header = UiKit.Row(S(8), _heading, _count, UiKit.Spacer(), _headerAction, collapse);
        column.AddChild(UiKit.Margin(header, S(20), S(14), S(12), S(8)));

        _scroll = new ScrollContainer { Name = "SidebarScroll", FollowFocus = true,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        _content = UiKit.Column(0);
        _content.Name = "SidebarContent";
        _content.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _scroll.AddChild(UiKit.Margin(_content, 0, 0, S(4), S(16)));
        _scroll.GetChild<Control>(0).SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        column.AddChild(_scroll);

        _root.AddChild(HotkeyListener.Create("SidebarHotkeys", _slots, OnHotkey));
    }

    /// <summary>收起态：右缘窄图标轨——展开按钮 + 六个页签图标（点击即展开并切到该页签）。</summary>
    private GlassFrame BuildMini()
    {
        var theme = _context.Theme;
        var mini = UiKit.GlassPanel(theme, GlassTone.Normal, marks: FrameMarks.Steel, padH: 0, padV: 0);
        mini.Name = "SidebarRail";
        mini.SetAnchorsPreset(Control.LayoutPreset.TopRight);
        mini.GrowHorizontal = Control.GrowDirection.Begin;
        mini.Visible = false;
        var column = UiKit.Column(S(4));
        column.Alignment = BoxContainer.AlignmentMode.Center;
        var expand = UiKit.IconButton(theme, IconGlyph.ChevronLeft, _context.Text.T("sidebar.expand"), () => SetCollapsed(false), 44);
        expand.Name = "SidebarExpand";
        column.AddChild(expand);
        column.AddChild(Rule.Horizontal());
        for (var i = 0; i < _tabs.Count; i++)
        {
            var index = i;
            var button = UiKit.IconButton(theme, _tabs[i].Icon, $"{_context.Text.T(_tabs[i].TitleKey)}  ({i + 1})", () => OpenTab(index), 44);
            _miniButtons.Add(button);
            column.AddChild(button);
        }
        mini.AddChild(UiKit.Margin(column, S(6), S(8), S(6), S(8)));
        return mini;
    }

    private bool OnHotkey(Key key)
    {
        if (!_root.Visible) return false;
        if (key == Key.Quoteleft)
        {
            SetCollapsed(!_collapsed);
            return true;
        }
        if (key is >= Key.Key1 and <= Key.Key6 && key - Key.Key1 < _tabs.Count)
        {
            OpenTab((int)(key - Key.Key1));
            return true;
        }
        return false;
    }

    /// <summary>外部入口（热键、要事条、收起轨）：展开侧栏并切到指定页签。</summary>
    private void OpenTab(int index)
    {
        if (_collapsed) SetCollapsed(false);
        Activate(index);
    }

    private void SetCollapsed(bool collapsed)
    {
        if (_collapsed == collapsed) return;
        _collapsed = collapsed;
        _panel.Visible = !collapsed;
        _mini.Visible = collapsed;
        var reduce = _context.Theme.ReduceMotion;
        if (collapsed) UiKit.SlideIn(_mini, reduce, 16f, UiTokens.MotionBase);
        else
        {
            UiKit.SlideIn(_panel, reduce, 32f, UiTokens.MotionBase);
            Render();
        }
        ReportObstruction();
    }

    /// <summary>进入城市规划时收起侧栏，把屏幕让给地块；退出时恢复进入前的状态。</summary>
    private void OnPlanning(bool active)
    {
        if (active)
        {
            _collapsedBeforePlanning = _collapsed;
            SetCollapsed(true);
        }
        else
        {
            SetCollapsed(_collapsedBeforePlanning);
        }
    }

    private void Activate(int index)
    {
        if (index == _active)
        {
            RefreshTabSelection();
            return;
        }
        _active = index;
        RefreshTabSelection();
        _scroll.ScrollVertical = 0;
        Render(revealSelection: true);
    }

    /// <summary>SetPressedNoSignal 不会替 ButtonGroup 清除其他按钮：鼠标、热键与地图选择统一显式同步六个选中态。</summary>
    private void RefreshTabSelection()
    {
        for (var i = 0; i < _tabButtons.Count; i++)
        {
            _tabButtons[i].SetPressedNoSignal(i == _active);
            _miniButtons[i].ThemeTypeVariation = i == _active ? UiVariants.IconPrimaryButton : UiVariants.IconButton;
        }
    }

    private void RefreshConnection()
    {
        if (_state is not null && !Equals(_tabs[_active].RenderKey(_state.Projection), _renderedKey)) Render();
        else RefreshHeader();
    }

    private void OnProjection(ProjectionState state)
    {
        _state = state;
        var visible = state.Projection.Campaign is not null;
        if (_root.Visible != visible)
        {
            _root.Visible = visible;
            ReportObstruction();
        }
        _priority.Refresh(state.Projection);
        // 页签依赖的数据没变（多数 delta 只推进时钟）就只刷新标题：整页重建一次要几十毫秒，会造成周期性卡顿。
        if (!_collapsed && !Equals(_tabs[_active].RenderKey(state.Projection), _renderedKey)) Render();
        else
        {
            if (!_collapsed) _tabs[_active].RefreshTime(state.Projection);
            RefreshHeader();
        }
    }

    private void OnSelection(SelectionTarget? target)
    {
        if (target is null)
        {
            Render();
            return;
        }
        var index = _tabs.FindIndex(tab => tab.Accepts(target));
        if (index >= 0 && index != _active)
        {
            _active = index;
        }
        RefreshTabSelection();
        Render(revealSelection: true);
    }

    private void Render(bool revealSelection = false)
    {
        if (_state is null || _collapsed) return;
        var scroll = _scroll.ScrollVertical;
        UiKit.ClearChildren(_content);
        var tab = _tabs[_active];
        tab.BeginRender();
        var focused = tab.Render(_content, _state.Projection);
        tab.RefreshTime(_state.Projection);
        _renderedKey = tab.RenderKey(_state.Projection);
        RefreshHeader();
        // 投影更新不打断正在阅读的位置；只有玩家选择了新目标或切页签时才主动定位该条目。
        if (revealSelection && focused is not null) ScrollToAfterLayout(focused);
        else _scroll.SetDeferred(ScrollContainer.PropertyName.ScrollVertical, scroll);
    }

    /// <summary>新条目要等容器排版后才有正确位置：排版后把选中条目滚到列表顶部（留出小节标题的空间）。</summary>
    private void ScrollToAfterLayout(Control target) => UiKit.AfterLayout(target, () =>
    {
        var offset = target.GetGlobalRect().Position.Y - _content.GetGlobalRect().Position.Y;
        _scroll.ScrollVertical = Mathf.Max(0, (int)offset - S(8));
    });

    private void RefreshHeader()
    {
        if (_state is null) return;
        var tab = _tabs[_active];
        _heading.Text = _context.Text.T(tab.TitleKey);
        _count.Text = tab.Count(_state.Projection) is { } count ? count.ToString() : string.Empty;
        if (tab.HeaderAction is { } action)
        {
            _headerAction.Visible = true;
            _headerAction.Text = _context.Text.T(action.LabelKey);
            _headerAction.Icon = UiIcons.Texture(action.Icon, 20);
            _headerAction.Disabled = !_context.CanAct;
        }
        else
        {
            _headerAction.Visible = false;
        }
    }

    private void RunHeaderAction() => _tabs[_active].HeaderAction?.Run();
}
