/*
 * 核心职责：HUD 左板日期旁的天气小标识——天气图标、天气名与转变预告（“约 3 小时后转大雪”）。
 * 交互契约：Apply 接收 IWeatherPort 的播报；默认显示“图标 天气名 · 预告”；Compact 为真时只留图标与天气名，预告收进提示；
 *          暴风雪时图标与名字转为警示色。
 * 约束与禁忌：天气只是画面表现，提示里写明“不影响任何读数”；不显示温度等不存在的读数。
 */
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Hud;

public sealed class WeatherChip
{
    private readonly IUiTheme _theme;
    private readonly ILocalizer _text;
    private readonly TextureRect _icon;
    private readonly Label _name;
    private readonly Label _forecast;
    private WeatherReport _report;
    private bool _compact;

    public WeatherChip(IUiTheme theme, ILocalizer text)
    {
        _theme = theme;
        _text = text;
        _icon = UiIcons.View(IconGlyph.WeatherSnow, UiKit.Scaled(theme, 18), UiTokens.Frost);
        _icon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _name = UiKit.Text(theme, string.Empty, UiFontRole.SansStrong, UiTokens.SizeSmall, UiTokens.TextSecondary);
        _forecast = UiKit.Text(theme, string.Empty, UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.TextMuted);
        _name.SizeFlagsVertical = _forecast.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        Root = UiKit.Row(UiKit.Scaled(theme, 6), _icon, _name, _forecast);
        Root.Name = "HudWeather";
        Root.MouseFilter = Control.MouseFilterEnum.Pass;
        Root.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
    }

    public HBoxContainer Root { get; }

    public bool Compact
    {
        get => _compact;
        set
        {
            _compact = value;
            Refresh();
        }
    }

    public void Apply(WeatherReport report)
    {
        _report = report;
        Refresh();
    }

    private void Refresh()
    {
        var current = _text.T("weather." + ProjectionText.Kebab(_report.Current));
        var forecast = _report.Forced
            ? _text.T("weather.forced")
            : _report.Next == _report.Current
                ? _text.T("weather.steady")
                : _report.HoursUntilChange <= 1.5f
                    ? _text.Format("weather.turning", _text.T("weather." + ProjectionText.Kebab(_report.Next)))
                    : _text.Format("weather.next", Mathf.CeilToInt(_report.HoursUntilChange), _text.T("weather." + ProjectionText.Kebab(_report.Next)));
        _name.Text = current;
        _forecast.Text = "· " + forecast;
        _forecast.Visible = !_compact;
        Root.TooltipText = $"{current} · {forecast}\n{_text.T("weather.tooltip")}";
        var severe = _report.Current == WeatherKind.Blizzard;
        var color = severe ? UiTokens.Strained : UiTokens.Frost;
        _icon.Texture = UiIcons.Texture(Glyph(_report.Current), UiKit.Scaled(_theme, 18));
        _icon.SelfModulate = color;
        _name.AddThemeColorOverride("font_color", severe ? UiTokens.Strained.Lightened(0.2f) : UiTokens.TextSecondary);
    }

    private static IconGlyph Glyph(WeatherKind kind) => kind switch
    {
        WeatherKind.Clear => IconGlyph.WeatherClear,
        WeatherKind.Overcast => IconGlyph.WeatherCloud,
        WeatherKind.Blizzard => IconGlyph.WeatherBlizzard,
        WeatherKind.IceFog => IconGlyph.WeatherFog,
        _ => IconGlyph.WeatherSnow,
    };
}
