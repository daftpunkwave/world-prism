/*
 * 核心职责：城区地图模式——M 键在“常规 / 归属 / 热区”之间轮换：常规为中性冷灰网格（不暗示危险）；归属按派系色描边并淡填；
 *          热区按环带热级从冷蓝到暖橙整块填色；左下角的小图例说明当前模式与色阶。
 * 交互契约：由规划 provider 持有；Cycle() 切换并返回新模式；Apply(overlays, planning) 把当前模式的配色写入各地块叠加层；
 *          非常规模式下网格强制显示（不再只在拉近时淡显）；规划模式下固定为归属配色。
 * 约束与禁忌：只做表现；热级来自布局 city 段的环带热级修正（文档表），不代表服务端任何读数。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public enum MapMode { Neutral, Owner, Heat }

public sealed class MapModeLegend(IUiTheme theme, ILocalizer text, Func<string, Color> ownerColor)
{
    private static readonly Color NeutralLine = new(0.74f, 0.8f, 0.84f);
    private static readonly string[] Owners = ["commons", "human-neutral", "human-independent", "human-earth-alliance", "human-pacifist", "human-alien-accord"];
    private GlassFrame _panel = null!;
    private Label _title = null!;
    private HBoxContainer _scale = null!;

    public MapMode Mode { get; private set; } = MapMode.Neutral;

    private int S(int px) => UiKit.Scaled(theme, px);

    public Control Build()
    {
        _panel = UiKit.GlassPanel(theme, GlassTone.Normal, blur: false, marks: FrameMarks.Standard | FrameMarks.LeftBar, padH: 0, padV: 0);
        _panel.Name = "MapModeLegend";
        _panel.SetPadding(S(14), S(8), S(14), S(10));
        _panel.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        _panel.GrowVertical = Control.GrowDirection.Begin;
        _panel.OffsetLeft = UiTokens.SafeMargin;
        _panel.OffsetBottom = -UiTokens.SafeMargin;
        _panel.MouseFilter = Control.MouseFilterEnum.Ignore;
        _title = UiKit.Text(theme, string.Empty, UiFontRole.SansStrong, UiTokens.SizeLabel, UiTokens.TextPrimary);
        _scale = UiKit.Row(S(8));
        var hint = UiKit.Text(theme, text.T("map.legend.hint"), UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.TextMuted);
        _panel.AddChild(UiKit.Column(S(6), UiKit.Row(S(8), UiIcons.View(IconGlyph.Layers, S(16), UiTokens.Sodium), _title), _scale, hint));
        _panel.Visible = false;
        return _panel;
    }

    public MapMode Cycle()
    {
        Mode = Mode switch { MapMode.Neutral => MapMode.Owner, MapMode.Owner => MapMode.Heat, _ => MapMode.Neutral };
        RefreshLegend();
        return Mode;
    }

    private void RefreshLegend()
    {
        _panel.Visible = Mode != MapMode.Neutral;
        _title.Text = $"{text.T("map.mode.title")} · {text.T(Mode == MapMode.Heat ? "map.mode.heat" : "map.mode.owner")}";
        UiKit.ClearChildren(_scale);
        if (Mode == MapMode.Heat)
        {
            _scale.AddChild(Caption(text.T("map.legend.cold")));
            foreach (var heat in new[] { -1, 0, 1, 2 }) _scale.AddChild(Swatch(HeatColor(heat)));
            _scale.AddChild(Caption(text.T("map.legend.warm")));
        }
        else if (Mode == MapMode.Owner)
        {
            foreach (var owner in Owners)
            {
                _scale.AddChild(Swatch(ownerColor(owner)));
                _scale.AddChild(Caption(owner == "commons" ? text.T("map.legend.commons") : text.T("faction.short." + owner)));
            }
        }
    }

    private Label Caption(string value) => UiKit.Text(theme, value, UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.TextSecondary);

    private Control Swatch(Color color)
    {
        var swatch = new ColorRect { Color = color, CustomMinimumSize = new Vector2(S(18), S(10)), MouseFilter = Control.MouseFilterEnum.Ignore };
        swatch.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        return swatch;
    }

    public static Color HeatColor(int heat) => heat switch
    {
        <= -1 => new Color(0.36f, 0.62f, 0.95f),
        0 => new Color(0.62f, 0.78f, 0.86f),
        1 => new Color(0.95f, 0.72f, 0.4f),
        _ => new Color(1f, 0.5f, 0.24f),
    };

    /// <summary>把当前模式写入地块叠加层；planning 为真时固定用归属配色（规划需要看归属）。</summary>
    public void Apply(IEnumerable<PlotOverlay> overlays, bool planning)
    {
        var mode = planning ? MapMode.Owner : Mode;
        foreach (var overlay in overlays)
        {
            var plot = overlay.Plot;
            switch (mode)
            {
                case MapMode.Heat:
                    overlay.SetTint(HeatColor(plot.Heat), 0.28f);
                    break;
                case MapMode.Owner:
                    overlay.SetTint(ownerColor(plot.Owner), planning ? 0.05f : 0.18f);
                    break;
                default:
                    overlay.SetTint(NeutralLine, 0f);
                    break;
            }
        }
    }
}
