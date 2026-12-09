/*
 * 核心职责：城市规划面板——左侧玻璃面板：本地预览说明、光标所在地块（归属、环带、热级修正、建成率、开局建筑）、
 *          按类别分组的 28 类建筑列表（名称、实际占地尺寸、本环带是否适合）、选中建筑的效果与数值、摆放校验状态、操作提示，
 *          以及撤销、清除规划与退出。
 * 交互契约：由规划 provider 构建与刷新；BuildingChosen 在玩家选择建筑类型时触发（null 表示取消）；
 *          UndoRequested / ClearRequested / ExitRequested 由按钮触发；SetPlannedCount 刷新本地规划计数。
 * 约束与禁忌：面板只展示文档数值与本地校验结果，不推断审批、成本或工期的实际结果。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public enum PlanningLevel { Ok, Warning, Blocked, Info }

public sealed class PlanningPanel
{
    private readonly IUiTheme _theme;
    private readonly ILocalizer _text;
    private readonly Dictionary<string, Button> _buttons = new(StringComparer.Ordinal);
    private Label _plotTitle = null!;
    private Label _plotMeta = null!;
    private Label _plotBuilding = null!;
    private PanelContainer _ownerChipHolder = null!;
    private ProgressBar _builtBar = null!;
    private Label _detail = null!;
    private Label _status = null!;
    private TextureRect _statusIcon = null!;
    private Label _plannedCount = null!;
    private Label _budget = null!;
    private Button _undo = null!;
    private string? _ring;

    public PlanningPanel(IUiTheme theme, ILocalizer text)
    {
        _theme = theme;
        _text = text;
        Root = Build();
    }

    public Control Root { get; }

    public event Action<BuildingType?>? BuildingChosen;

    public event Action? UndoRequested;

    public event Action? ClearRequested;

    public event Action? ExitRequested;

    private int S(int px) => UiKit.Scaled(_theme, px);

    private Control Build()
    {
        var root = new Control { Name = "PlanningPanel", MouseFilter = Control.MouseFilterEnum.Ignore };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        var panel = UiKit.GlassPanel(_theme, GlassTone.Raised, marks: FrameMarks.Feature | FrameMarks.SteelHeavy, padH: 0, padV: 0);
        panel.SetAnchorsPreset(Control.LayoutPreset.LeftWide);
        panel.OffsetLeft = UiTokens.SafeMargin;
        panel.OffsetRight = UiTokens.SafeMargin + S(392);
        panel.OffsetTop = UiTokens.HudTop + S(UiTokens.HudHeight) + UiTokens.PanelGap;
        panel.OffsetBottom = -UiTokens.SafeMargin;
        root.AddChild(panel);
        var column = UiKit.Column(0);
        panel.AddChild(column);

        var header = UiKit.Column(S(4), UiKit.Kicker(_theme, _text.T("planning.kicker"), UiTokens.Sodium),
            UiKit.Title(_theme, _text.T("planning.title"), UiTokens.SizeHeading + 2, strong: true));
        var close = UiKit.IconButton(_theme, IconGlyph.Close, _text.T("planning.exit"), () => ExitRequested?.Invoke(), 40);
        close.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        header.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        column.AddChild(UiKit.Margin(UiKit.Row(S(10), header, close), S(20), S(16), S(14), S(10)));
        var note = UiKit.Small(_theme, _text.T("planning.local_note"), UiTokens.TextMuted);
        note.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var noteIcon = UiIcons.View(IconGlyph.Info, S(16), UiTokens.Frost);
        noteIcon.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        column.AddChild(UiKit.Margin(UiKit.Row(S(10), noteIcon, note), S(20), 0, S(16), S(10)));
        column.AddChild(Rule.Horizontal());

        // 光标所在地块：名称、归属、热级与建成率条。
        _plotTitle = UiKit.Title(_theme, _text.T("planning.hover_none"), UiTokens.SizeSubheading, strong: true);
        _ownerChipHolder = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        _ownerChipHolder.AddThemeStyleboxOverride("panel", new StyleBoxEmpty());
        _plotMeta = UiKit.Small(_theme, string.Empty, UiTokens.TextSecondary);
        _plotBuilding = UiKit.Small(_theme, string.Empty, UiTokens.TextMuted);
        _builtBar = new ProgressBar { MinValue = 0, MaxValue = 1, Step = 0.01, ShowPercentage = false, CustomMinimumSize = new Vector2(0, S(6)) };
        _builtBar.AddThemeStyleboxOverride("background", new StyleBoxFlat { BgColor = new Color(1, 1, 1, 0.08f) });
        _builtBar.AddThemeStyleboxOverride("fill", new StyleBoxFlat { BgColor = UiTokens.Sodium with { A = 0.8f } });
        _builtBar.Visible = false;
        var plotCard = UiKit.Column(S(6), UiKit.Row(S(10), _plotTitle, UiKit.Spacer(), _ownerChipHolder), _plotMeta, _builtBar, _plotBuilding);
        column.AddChild(UiKit.Margin(plotCard, S(20), S(12), S(16), S(12)));
        column.AddChild(Rule.Horizontal());

        // 建筑列表：按类别分组，组名为小节标题。
        var scroll = new ScrollContainer { HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        var list = UiKit.Column(S(2));
        list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var group = new ButtonGroup { AllowUnpress = true };
        foreach (var category in Enum.GetValues<BuildingCategory>())
        {
            var types = BuildingCatalog.All.Where(t => t.Category == category).ToList();
            if (types.Count == 0) continue;
            list.AddChild(UiKit.Margin(UiKit.SectionHeader(_theme, _text.T("planning.category." + ProjectionText.Kebab(category)), types.Count.ToString()),
                S(8), S(10), S(6), S(4)));
            foreach (var type in types) list.AddChild(BuildingButton(type, group));
        }
        scroll.AddChild(UiKit.Margin(list, S(12), S(2), S(10), S(8)));
        column.AddChild(scroll);
        column.AddChild(Rule.Horizontal());

        _detail = UiKit.Small(_theme, _text.T("planning.choose"), UiTokens.TextSecondary);
        _statusIcon = UiIcons.View(IconGlyph.Info, S(16), UiTokens.TextMuted);
        _statusIcon.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        _status = UiKit.Small(_theme, string.Empty, UiTokens.TextMuted);
        _status.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var hint = UiKit.Text(_theme, _text.T("planning.keys"), UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.TextMuted);
        hint.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _plannedCount = UiKit.Text(_theme, string.Empty, UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.Sodium);
        _budget = UiKit.Text(_theme, string.Empty, UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.TextSecondary);
        _budget.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _budget.MouseFilter = Control.MouseFilterEnum.Pass;
        _budget.Visible = false;
        _undo = UiKit.Ghost(_theme, _text.T("planning.undo"), () => UndoRequested?.Invoke(), IconGlyph.History);
        _undo.Disabled = true;
        var footer = UiKit.Row(S(6), _undo, UiKit.Ghost(_theme, _text.T("planning.clear"), () => ClearRequested?.Invoke(), IconGlyph.Restore), UiKit.Spacer(),
            UiKit.Button(_theme, _text.T("planning.exit"), () => ExitRequested?.Invoke(), icon: IconGlyph.Close));
        column.AddChild(UiKit.Margin(UiKit.Column(S(8), _detail, UiKit.Row(S(8), _statusIcon, _status), hint, _plannedCount, _budget, footer), S(20), S(12), S(16), S(16)));
        return root;
    }

    private Button BuildingButton(BuildingType type, ButtonGroup group)
    {
        var button = new Button
        {
            Name = "Building_" + type.Id,
            Text = $"{_text.T("building." + type.Id)}　{_text.Format("planning.size", type.Size.X.ToString("0"), type.Size.Y.ToString("0"))}",
            ToggleMode = true,
            ButtonGroup = group,
            Alignment = HorizontalAlignment.Left,
            ThemeTypeVariation = UiVariants.GhostButton,
            Icon = UiIcons.Texture(type.Model is null ? IconGlyph.Build : IconGlyph.Grid, 18),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            CustomMinimumSize = new Vector2(0, S(36)),
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
            TooltipText = _text.T("building." + type.Id + ".effect"),
        };
        button.Toggled += pressed =>
        {
            if (pressed) Choose(type);
            else if (group.GetPressedButton() is null) Choose(null);
        };
        _buttons[type.Id] = button;
        return button;
    }

    private void Choose(BuildingType? type)
    {
        if (type is null)
        {
            _detail.Text = _text.T("planning.choose");
        }
        else
        {
            var cost = type.Cost is { } c ? c.ToString() : _text.T("planning.fixed");
            var heat = type.Heat is { } h ? h.ToString() : "—";
            _detail.Text = $"{_text.T("building." + type.Id + ".effect")}\n{_text.Format("planning.cost", cost, type.Labor, heat)} · {RingNames(type)}";
        }
        BuildingChosen?.Invoke(type);
    }

    private string RingNames(BuildingType type) => type.Rings.Contains("any")
        ? _text.T("ring.any")
        : string.Join("/", type.Rings.Select(r => _text.T("ring." + r)));

    /// <summary>程序化选择（与点击列表项等价）；null 取消选择。</summary>
    public void Select(BuildingType? type)
    {
        if (type is null)
        {
            ClearChoice();
            Choose(null);
            return;
        }
        _buttons[type.Id].ButtonPressed = true;
    }

    public void ClearChoice()
    {
        foreach (var button in _buttons.Values) button.SetPressedNoSignal(false);
        _detail.Text = _text.T("planning.choose");
    }

    /// <summary>本地规划预算：材料对照公库（超出转为警示色）、人力对照劳力池、单队依次施工的总工期；未定价的建筑单列。</summary>
    public void SetBudget(PlanBudget budget, int materialsAvailable, int laborPool)
    {
        _budget.Visible = budget.Count > 0;
        if (budget.Count == 0) return;
        var text = _text.Format("planning.budget", budget.Materials, materialsAvailable, budget.Labor, laborPool, budget.Hours);
        if (budget.Unpriced > 0) text += " · " + _text.Format("planning.budget_unpriced", budget.Unpriced);
        _budget.Text = text;
        var over = budget.Materials > materialsAvailable || budget.Labor > laborPool;
        _budget.AddThemeColorOverride("font_color", over ? UiTokens.Strained.Lightened(0.15f) : UiTokens.TextSecondary);
        _budget.TooltipText = over ? _text.T("planning.budget_over") : _text.T("planning.budget_hint");
    }

    public void SetPlannedCount(int count)
    {
        _plannedCount.Text = count > 0 ? _text.Format("planning.planned_count", count) : string.Empty;
        _plannedCount.Visible = count > 0;
        _undo.Disabled = count == 0;
    }

    /// <summary>刷新光标所在地块；built 为建成率（现有与规划占地面积 / 地块面积）。</summary>
    public void ShowPlot(CityPlot? plot, string ownerName, Color ownerColor, float built, string? buildingName)
    {
        UiKit.ClearChildren(_ownerChipHolder);
        if (plot is null)
        {
            _plotTitle.Text = _text.T("planning.hover_none");
            _plotMeta.Text = string.Empty;
            _plotBuilding.Text = string.Empty;
            _builtBar.Visible = false;
            UpdateSuitability(null);
            return;
        }
        _plotTitle.Text = $"{_text.T("ring." + plot.Ring)} · {_text.Format("planning.plot", plot.Sector + 1)}";
        _ownerChipHolder.AddChild(UiKit.Chip(_theme, ownerName, ownerColor));
        var heat = plot.Heat > 0 ? "+" + plot.Heat : plot.Heat.ToString();
        _plotMeta.Text = $"{_text.Format("planning.heat", heat)} · {_text.Format("planning.built", Mathf.RoundToInt(built * 100))} · {_text.Format("planning.area", Mathf.RoundToInt(plot.Area))}";
        _builtBar.Visible = true;
        _builtBar.Value = built;
        _plotBuilding.Text = buildingName is null ? _text.T("planning.vacant") : _text.Format("planning.existing", buildingName);
        UpdateSuitability(plot.Ring);
    }

    private void UpdateSuitability(string? ring)
    {
        if (ring == _ring) return;
        _ring = ring;
        foreach (var type in BuildingCatalog.All)
        {
            var button = _buttons[type.Id];
            var suits = ring is null || type.SuitsRing(ring);
            button.Modulate = new Color(1, 1, 1, suits ? 1f : 0.45f);
        }
    }

    public void SetStatus(string text, PlanningLevel level)
    {
        var (color, glyph) = level switch
        {
            PlanningLevel.Ok => (UiTokens.Stable, IconGlyph.Check),
            PlanningLevel.Warning => (UiTokens.Strained, IconGlyph.Warning),
            PlanningLevel.Blocked => (UiTokens.Critical, IconGlyph.Close),
            _ => (UiTokens.TextMuted, IconGlyph.Info),
        };
        _status.Text = text;
        _status.AddThemeColorOverride("font_color", color.Lightened(0.15f));
        _statusIcon.Texture = UiIcons.Texture(glyph, 16);
        _statusIcon.SelfModulate = color;
    }
}
