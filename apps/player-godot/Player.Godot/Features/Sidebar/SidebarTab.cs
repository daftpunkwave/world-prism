/*
 * 核心职责：侧栏页签的公共基类与共享上下文——编辑式条目行（发丝分隔、派系色条、悬停与选中、可键盘聚焦）、小节标题、
 *          键值行、图标元信息行、行内动作区与空状态。
 * 交互契约：Render 把投影渲染进容器并返回当前选中条目（用于滚动定位）；Accepts 判断某个地图选择是否属于本页签；
 *          Count 与 HeaderAction 供侧栏标题显示计数与主动作；RenderKey 概括本页签显示所依赖的投影部分，
 *          与上次渲染时相等则侧栏跳过重建（投影 delta 对未改动字段做结构共享，列表按引用比较）；日期与倒计时标签原位刷新。
 * 约束与禁忌：页签只读投影、只经端口发起意图；不缓存投影内容。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed record SidebarContext(
    ISessionServices Session,
    ISelectionPort Selection,
    IUiTheme Theme,
    ILocalizer Text,
    IActionLauncher Actions,
    ICameraPort Camera,
    IWorldStage Stage,
    IScenePresentation Scene)
{
    public ProjectionText Names { get; } = new(Text);

    public bool CanAct => Session.Connection.Current.AllowsWorldCommands;
}

/// <summary>侧栏标题上的主动作：文字键、图标与执行体。</summary>
public sealed record TabAction(string LabelKey, IconGlyph Icon, Action Run);

public abstract class SidebarTab(SidebarContext context)
{
    private readonly List<(Label Label, Func<PlayerProjection, string> Format)> _timeLabels = [];

    /// <summary>只在重建内容前清理旧标签引用；时钟更新不会创建或释放控件。</summary>
    public void BeginRender() => _timeLabels.Clear();

    public void RefreshTime(PlayerProjection projection)
    {
        foreach (var (label, format) in _timeLabels)
        {
            if (!GodotObject.IsInstanceValid(label)) continue;
            var value = format(projection);
            if (label.Text != value) label.Text = value;
        }
    }

    protected Label TimeLabel(Label label, Func<PlayerProjection, string> format)
    {
        _timeLabels.Add((label, format));
        return label;
    }

    protected PanelContainer TimeChip(PlayerProjection projection, Func<PlayerProjection, string> format, Color color, IconGlyph icon = IconGlyph.None)
    {
        var chip = UiKit.Chip(Theme, format(projection), color, icon: icon);
        TimeLabel(NodeWalk.First<Label>(chip)!, format);
        return chip;
    }

    protected SidebarContext Context { get; } = context;

    protected IUiTheme Theme => Context.Theme;

    protected ILocalizer Text => Context.Text;

    public abstract string TitleKey { get; }

    public abstract IconGlyph Icon { get; }

    public virtual TabAction? HeaderAction => null;

    public virtual int? Count(PlayerProjection projection) => null;

    public virtual bool Accepts(SelectionTarget target) => false;

    public abstract Control? Render(VBoxContainer container, PlayerProjection projection);

    /// <summary>
    /// 本页签显示内容所依赖的投影部分；默认是整份投影（时钟每跳都不同，即每次都重建）。
    /// 覆写时必须覆盖结构与静态内容读到的字段；日期与倒计时用 TimeLabel / TimeChip 登记，在 RefreshTime 中原位刷新。
    /// </summary>
    public virtual object RenderKey(PlayerProjection projection) => projection;

    protected int S(int pixels) => UiKit.Scaled(Theme, pixels);

    /// <summary>列表中的小节标题：带字距标签 + 计数 + 延伸发丝线。</summary>
    protected Control Section(string text, int? count = null) =>
        UiKit.Margin(UiKit.SectionHeader(Theme, text, count?.ToString()), S(20), S(16), S(16), S(6));

    /// <summary>空状态：图标 + 说明（告诉玩家这里会出现什么）+ 可选的下一步动作。</summary>
    protected Control Empty(string? hintKey = null, string? actionKey = null, Action? action = null, IconGlyph actionIcon = IconGlyph.ArrowRight)
    {
        var hint = UiKit.Small(Theme, Text.T(hintKey ?? "sidebar.empty"), UiTokens.TextMuted, true);
        hint.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var column = UiKit.Column(S(10), UiKit.Row(S(10), UiIcons.View(IconGlyph.Info, S(18), UiTokens.TextMuted), hint));
        if (actionKey is not null && action is not null)
        {
            var button = UiKit.Button(Theme, Text.T(actionKey), action, icon: actionIcon);
            button.CustomMinimumSize = new Vector2(0, S(36));
            button.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
            button.Disabled = !Context.CanAct;
            column.AddChild(UiKit.Margin(button, S(28), 0, 0, 0));
        }
        return UiKit.Margin(column, S(20), S(16), S(16), S(16));
    }

    /// <summary>条目行：点击或回车选中；accent 为左侧色条（派系或状态色），选中时色条转琥珀并抬亮底色。</summary>
    protected ListRow Row(bool selected, Action? onSelect, Color? accent = null) => ListRow.Create(Theme, selected, onSelect, accent);

    /// <summary>行内动作区：右对齐，主动作放最右。</summary>
    protected HBoxContainer Actions(params Control[] buttons)
    {
        var row = UiKit.Row(S(8));
        row.AddChild(UiKit.Spacer());
        foreach (var button in buttons) row.AddChild(button);
        return row;
    }

    protected Button Small(string text, Action pressed, bool enabled = true, IconGlyph icon = IconGlyph.None, bool primary = false)
    {
        var button = UiKit.Button(Theme, text, pressed, primary, icon);
        button.CustomMinimumSize = new Vector2(0, S(38));
        button.Disabled = !enabled;
        return button;
    }

    protected Control KeyValue(string key, string value, Color? valueColor = null)
    {
        var name = UiKit.Kicker(Theme, key, UiTokens.TextMuted, UiTokens.SizeMicro);
        name.CustomMinimumSize = new Vector2(S(68), 0);
        name.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        var content = UiKit.Small(Theme, value, valueColor ?? UiTokens.TextPrimary);
        content.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        return UiKit.Row(S(10), name, content);
    }

    /// <summary>图标元信息行：小图标 + 次要文字。</summary>
    protected Control Meta(IconGlyph icon, string text, Color? color = null)
    {
        var label = UiKit.Small(Theme, text, color ?? UiTokens.TextSecondary);
        label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        return UiKit.Row(S(8), UiIcons.View(icon, S(16), UiTokens.TextMuted), label);
    }
}

/// <summary>编辑式条目行：底边发丝线、左侧色条、悬停浅底、选中抬亮与琥珀色条；可键盘聚焦并以回车选中。</summary>
public sealed partial class ListRow : PanelContainer
{
    private bool _selected;
    private bool _hovered;
    private Color? _accent;
    private Action? _onSelect;
    private StyleBoxFlat _box = null!;

    public static ListRow Create(IUiTheme theme, bool selected, Action? onSelect, Color? accent)
    {
        var row = new ListRow { _selected = selected, _accent = accent, _onSelect = onSelect, MouseFilter = MouseFilterEnum.Stop };
        row._box = new StyleBoxFlat { BgColor = new Color(0, 0, 0, 0) };
        row._box.ContentMarginLeft = UiKit.Scaled(theme, 20);
        row._box.ContentMarginRight = UiKit.Scaled(theme, 16);
        row._box.ContentMarginTop = UiKit.Scaled(theme, 12);
        row._box.ContentMarginBottom = UiKit.Scaled(theme, 12);
        row.AddThemeStyleboxOverride("panel", row._box);
        if (onSelect is not null)
        {
            row.MouseDefaultCursorShape = CursorShape.PointingHand;
            row.FocusMode = FocusModeEnum.All;
            row.MouseEntered += () => row.SetHovered(true);
            row.MouseExited += () => row.SetHovered(false);
            row.FocusEntered += row.QueueRedraw;
            row.FocusExited += row.QueueRedraw;
        }
        row.Refresh();
        return row;
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (_onSelect is null) return;
        if (@event is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true } || @event.IsActionPressed("ui_accept"))
        {
            _onSelect();
            AcceptEvent();
        }
    }

    public override void _Draw()
    {
        DrawLine(new Vector2(0, Size.Y - 0.5f), new Vector2(Size.X, Size.Y - 0.5f), UiTokens.Hairline, 1f);
        if (_selected) DrawRect(new Rect2(0, 0, 3, Size.Y), UiTokens.Sodium);
        else if (_accent is { } accent) DrawRect(new Rect2(0, 14, 2, Mathf.Max(0, Size.Y - 28)), accent with { A = 0.9f });
        if (HasFocus()) DrawRect(new Rect2(1, 1, Size.X - 2, Size.Y - 2), UiTokens.Frost with { A = 0.7f }, false, 1f);
    }

    private void SetHovered(bool hovered)
    {
        _hovered = hovered;
        Refresh();
    }

    private void Refresh()
    {
        _box.BgColor = _selected ? UiTokens.Selected : _hovered ? UiTokens.Hover : new Color(0, 0, 0, 0);
        QueueRedraw();
    }
}
