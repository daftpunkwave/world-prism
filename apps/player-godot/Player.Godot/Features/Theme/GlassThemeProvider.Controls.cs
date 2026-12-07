/*
 * 核心职责：玻璃主题的控件样式构件——废土钢件九宫格换装（ApplySteelKit）、按钮/输入框/数值框/开关的样式配置、SVG 图标栅格化与样式盒工具。
 * 交互契约：由 GlassThemeProvider 在重建主题时调用；只写入传入的 Theme，不持有额外状态。
 * 约束与禁忌：高对比度模式不换钢件；所有颜色取自 UiTokens，不在这里新增色值。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Theme;

public sealed partial class GlassThemeProvider
{
    /// <summary>
    /// 用 ArtSource/ui 生成的漆面钢件九宫格替换玻璃层控件的纯色样式：按钮为冲压钢板、主按钮为琥珀搪瓷、危险为红丹铁板、
    /// 图标键为铆钉钢座、页签为带亮条的铭牌、输入为内凹的暗玻璃屏；套件缺失或高对比度时保留纯色样式。
    /// </summary>
    private void ApplySteelKit(global::Godot.Theme theme)
    {
        if (!UiKitTextures.Available) return;
        void States(string type, string normal, string hover, string pressed, string disabled, float padH, float padV)
        {
            if (UiKitTextures.Box(normal, Scale, null, padH, padV) is not { } n) return;
            var h = UiKitTextures.Box(hover, Scale, null, padH, padV) ?? n;
            var p = UiKitTextures.Box(pressed, Scale, null, padH, padV) ?? h;
            var d = UiKitTextures.Box(disabled, Scale, null, padH, padV) ?? n;
            theme.SetStylebox("normal", type, n);
            theme.SetStylebox("hover", type, h);
            theme.SetStylebox("pressed", type, p);
            theme.SetStylebox("hover_pressed", type, p);
            theme.SetStylebox("disabled", type, d);
        }
        States("Button", "button-normal", "button-hover", "button-pressed", "button-disabled", Size(2), 0);
        States("OptionButton", "input-field", "input-field-focus", "input-field-focus", "input-field", Size(2), 0);
        States(UiVariants.PrimaryButton, "button-primary-normal", "button-primary-hover", "button-primary-pressed", "button-disabled", Size(4), 0);
        States(UiVariants.DangerButton, "button-danger-normal", "button-danger-hover", "button-danger-hover", "button-disabled", Size(2), 0);
        States(UiVariants.IconButton, "icon-plate", "icon-plate-hover", "icon-plate-pressed", "icon-plate", 0, 0);
        States(UiVariants.IconPrimaryButton, "button-primary-normal", "button-primary-hover", "button-primary-pressed", "button-disabled", 0, 0);
        States(UiVariants.TabButton, "tab-normal", "tab-normal", "tab-selected", "tab-normal", 0, Size(2));
        theme.SetColor("font_color", "Button", new Color(0.86f, 0.88f, 0.86f));
        theme.SetColor("font_color", UiVariants.TabButton, UiTokens.TextSecondary);
        foreach (var type in new[] { "LineEdit", "TextEdit" })
        {
            if (UiKitTextures.Box("input-field", Scale, null, Size(4), Size(2)) is { } field) theme.SetStylebox("normal", type, field);
            if (UiKitTextures.Box("input-field-focus", Scale, null, Size(4), Size(2)) is { } focus) theme.SetStylebox("focus", type, focus);
        }
        if (UiKitTextures.Box("display-inset", Scale) is { } inset)
        {
            theme.SetStylebox("panel", "PopupMenu", inset);
            theme.SetStylebox("panel", "TooltipPanel", inset);
        }
        if (UiKitTextures.Box("chip", Scale) is { } chip) theme.SetStylebox("panel", "KitChip", chip);
    }

    // ───────────────────────────── 构件样式 ─────────────────────────────

    private void ConfigureButton(global::Godot.Theme theme, string type, StyleBoxFlat normal, StyleBoxFlat hover, StyleBoxFlat pressed, StyleBoxFlat disabled,
        Color font, Color fontHover, Color fontPressed, Color fontDisabled, Color icon, Color iconHover, Font face, int size, int padH, int padV)
    {
        var focus = Box(new Color(0, 0, 0, 0), UiTokens.Radius + 1, UiTokens.Frost with { A = 0.85f });
        focus.SetExpandMarginAll(2);
        foreach (var box in new[] { normal, hover, pressed, disabled, focus })
        {
            box.ContentMarginLeft = box.ContentMarginRight = Size(padH);
            box.ContentMarginTop = box.ContentMarginBottom = Size(padV);
        }
        theme.SetStylebox("normal", type, normal);
        theme.SetStylebox("hover", type, hover);
        theme.SetStylebox("pressed", type, pressed);
        theme.SetStylebox("hover_pressed", type, pressed);
        theme.SetStylebox("disabled", type, disabled);
        theme.SetStylebox("focus", type, focus);
        theme.SetColor("font_color", type, font);
        theme.SetColor("font_hover_color", type, fontHover);
        theme.SetColor("font_pressed_color", type, fontPressed);
        theme.SetColor("font_hover_pressed_color", type, fontPressed);
        theme.SetColor("font_focus_color", type, font);
        theme.SetColor("font_disabled_color", type, fontDisabled);
        theme.SetColor("icon_normal_color", type, icon);
        theme.SetColor("icon_hover_color", type, iconHover);
        theme.SetColor("icon_pressed_color", type, iconHover);
        theme.SetColor("icon_hover_pressed_color", type, iconHover);
        theme.SetColor("icon_focus_color", type, icon);
        theme.SetColor("icon_disabled_color", type, fontDisabled);
        theme.SetFont("font", type, face);
        theme.SetFontSize("font_size", type, Size(size));
        theme.SetConstant("h_separation", type, Size(8));
        theme.SetConstant("icon_max_width", type, Size(20));
        theme.SetConstant("outline_size", type, 0);
    }

    private void ConfigureInput(global::Godot.Theme theme, string type, Color text)
    {
        var normal = Box(UiTokens.GlassInset, UiTokens.Radius, UiTokens.Hairline with { A = 0.2f });
        var focus = Box(UiTokens.GlassInset with { A = 0.4f }, UiTokens.Radius, UiTokens.Sodium with { A = 0.85f });
        var readOnly = Box(new Color(0, 0, 0, 0.12f), UiTokens.Radius, UiTokens.Hairline);
        foreach (var box in new[] { normal, focus, readOnly })
        {
            box.ContentMarginLeft = box.ContentMarginRight = Size(14);
            box.ContentMarginTop = box.ContentMarginBottom = Size(10);
        }
        theme.SetStylebox("normal", type, normal);
        theme.SetStylebox("focus", type, focus);
        theme.SetStylebox("read_only", type, readOnly);
        theme.SetColor("font_color", type, text);
        theme.SetColor("font_placeholder_color", type, UiTokens.TextMuted);
        theme.SetColor("caret_color", type, UiTokens.SodiumBright);
        theme.SetColor("selection_color", type, UiTokens.Sodium with { A = 0.3f });
        theme.SetColor("clear_button_color", type, UiTokens.TextMuted);
        theme.SetColor("clear_button_color_pressed", type, UiTokens.Sodium);
        theme.SetFont("font", type, Font(UiFontRole.Sans));
        theme.SetFontSize("font_size", type, Size(UiTokens.SizeSmall + 1));
        theme.SetConstant("caret_width", type, 2);
    }

    /// <summary>数值框：上下键换成图标集的折线箭头，悬停时出现浅底并转强调色。</summary>
    private void ConfigureSpinBox(global::Godot.Theme theme, Color icon, Color hover, Color hoverBackground)
    {
        theme.SetIcon("up", "SpinBox", UiIcons.Texture(IconGlyph.ChevronUp, Size(14), 1f));
        theme.SetIcon("down", "SpinBox", UiIcons.Texture(IconGlyph.ChevronDown, Size(14), 1f));
        foreach (var state in new[] { "up", "down" })
        {
            theme.SetIcon(state + "_hover", "SpinBox", UiIcons.Texture(state == "up" ? IconGlyph.ChevronUp : IconGlyph.ChevronDown, Size(14), 1f));
            theme.SetIcon(state + "_pressed", "SpinBox", UiIcons.Texture(state == "up" ? IconGlyph.ChevronUp : IconGlyph.ChevronDown, Size(14), 1f));
            theme.SetIcon(state + "_disabled", "SpinBox", UiIcons.Texture(state == "up" ? IconGlyph.ChevronUp : IconGlyph.ChevronDown, Size(14), 1f));
            theme.SetColor(state + "_icon_modulate", "SpinBox", icon);
            theme.SetColor(state + "_hover_icon_modulate", "SpinBox", hover);
            theme.SetColor(state + "_pressed_icon_modulate", "SpinBox", hover);
            theme.SetColor(state + "_disabled_icon_modulate", "SpinBox", icon with { A = 0.4f });
            theme.SetStylebox(state + "_background", "SpinBox", new StyleBoxEmpty());
            theme.SetStylebox(state + "_background_hovered", "SpinBox", Box(hoverBackground, UiTokens.Radius));
            theme.SetStylebox(state + "_background_pressed", "SpinBox", Box(hoverBackground with { A = hoverBackground.A * 2f }, UiTokens.Radius));
            theme.SetStylebox(state + "_background_disabled", "SpinBox", new StyleBoxEmpty());
        }
        theme.SetConstant("buttons_width", "SpinBox", Size(26));
        theme.SetConstant("field_and_buttons_separation", "SpinBox", Size(2));
        theme.SetConstant("buttons_vertical_separation", "SpinBox", 0);
        theme.SetStylebox("field_and_buttons_separator", "SpinBox", new StyleBoxEmpty());
    }

    private void ConfigureToggle(global::Godot.Theme theme, string type, Color text, bool paper)
    {
        var empty = new StyleBoxEmpty();
        empty.ContentMarginTop = empty.ContentMarginBottom = Size(6);
        empty.ContentMarginLeft = Size(2);
        empty.ContentMarginRight = Size(4);
        var hover = Box(paper ? UiTokens.Ink with { A = 0.05f } : UiTokens.Hover, UiTokens.Radius);
        hover.ContentMarginTop = hover.ContentMarginBottom = Size(6);
        hover.ContentMarginLeft = Size(2);
        hover.ContentMarginRight = Size(4);
        foreach (var state in new[] { "normal", "pressed", "disabled", "hover_pressed" }) theme.SetStylebox(state, type, empty);
        theme.SetStylebox("hover", type, hover);
        theme.SetStylebox("hover_pressed", type, hover);
        theme.SetStylebox("focus", type, new StyleBoxEmpty());
        theme.SetColor("font_color", type, text);
        theme.SetColor("font_hover_color", type, paper ? UiTokens.Ink : Colors.White);
        theme.SetColor("font_pressed_color", type, text);
        theme.SetColor("font_hover_pressed_color", type, paper ? UiTokens.Ink : Colors.White);
        theme.SetColor("font_disabled_color", type, paper ? UiTokens.InkSoft with { A = 0.5f } : UiTokens.TextMuted);
        theme.SetFont("font", type, Font(UiFontRole.Sans));
        theme.SetFontSize("font_size", type, Size(UiTokens.SizeSmall + 1));
        theme.SetConstant("h_separation", type, Size(10));
        // 复选与开关会继承 Button 的 icon_max_width（20），会把 40px 宽的开关压扁：这里解除限制。
        theme.SetConstant("icon_max_width", type, 0);
        if (type == "CheckBox")
        {
            theme.SetIcon("checked", type, Svg(CheckboxChecked(paper), 20));
            theme.SetIcon("unchecked", type, Svg(CheckboxUnchecked(paper), 20));
            theme.SetIcon("checked_disabled", type, Svg(CheckboxChecked(paper), 20, 0.4f));
            theme.SetIcon("unchecked_disabled", type, Svg(CheckboxUnchecked(paper), 20, 0.4f));
            theme.SetIcon("radio_checked", type, Svg(RadioChecked(paper), 20));
            theme.SetIcon("radio_unchecked", type, Svg(RadioUnchecked(paper), 20));
            theme.SetIcon("radio_checked_disabled", type, Svg(RadioChecked(paper), 20, 0.4f));
            theme.SetIcon("radio_unchecked_disabled", type, Svg(RadioUnchecked(paper), 20, 0.4f));
        }
        else
        {
            const string track = "<rect x=\"1\" y=\"2\" width=\"38\" height=\"18\" rx=\"9\" ";
            var off = track + (paper ? "fill=\"#2a241d\" fill-opacity=\"0.08\" stroke=\"#2a241d\" stroke-opacity=\"0.4\"/>" : "fill=\"#ffffff\" fill-opacity=\"0.06\" stroke=\"#c7e0ed\" stroke-opacity=\"0.32\"/>")
                + (paper ? "<circle cx=\"11\" cy=\"11\" r=\"5.5\" fill=\"#5e5447\"/>" : "<circle cx=\"11\" cy=\"11\" r=\"5.5\" fill=\"#b3bcc1\"/>");
            var on = track + (paper ? "fill=\"#a82e24\" stroke=\"#86241c\"/><circle cx=\"29\" cy=\"11\" r=\"5.5\" fill=\"#f0e8da\"/>"
                : "fill=\"#e6a651\" stroke=\"#f5bd6b\"/><circle cx=\"29\" cy=\"11\" r=\"5.5\" fill=\"#1c1308\"/>");
            theme.SetIcon("checked", type, Svg(on, 40, 1f, 22));
            theme.SetIcon("unchecked", type, Svg(off, 40, 1f, 22));
            theme.SetIcon("checked_disabled", type, Svg(on, 40, 0.4f, 22));
            theme.SetIcon("unchecked_disabled", type, Svg(off, 40, 0.4f, 22));
            theme.SetIcon("checked_mirrored", type, Svg(on, 40, 1f, 22));
            theme.SetIcon("unchecked_mirrored", type, Svg(off, 40, 1f, 22));
        }
    }

    private static string CheckboxUnchecked(bool paper) => paper
        ? "<rect x=\"2.5\" y=\"2.5\" width=\"15\" height=\"15\" rx=\"2\" fill=\"#2a241d\" fill-opacity=\"0.05\" stroke=\"#2a241d\" stroke-opacity=\"0.55\" stroke-width=\"1.4\"/>"
        : "<rect x=\"2.5\" y=\"2.5\" width=\"15\" height=\"15\" rx=\"2\" fill=\"#000000\" fill-opacity=\"0.3\" stroke=\"#c7e0ed\" stroke-opacity=\"0.5\" stroke-width=\"1.4\"/>";

    private static string CheckboxChecked(bool paper) => paper
        ? "<rect x=\"2.5\" y=\"2.5\" width=\"15\" height=\"15\" rx=\"2\" fill=\"#a82e24\"/><path d=\"M6 10.3l2.8 2.8L14.2 7.4\" stroke=\"#f0e8da\" stroke-width=\"2\" fill=\"none\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>"
        : "<rect x=\"2.5\" y=\"2.5\" width=\"15\" height=\"15\" rx=\"2\" fill=\"#e6a651\"/><path d=\"M6 10.3l2.8 2.8L14.2 7.4\" stroke=\"#1c1308\" stroke-width=\"2\" fill=\"none\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>";

    private static string RadioUnchecked(bool paper) => paper
        ? "<circle cx=\"10\" cy=\"10\" r=\"7\" fill=\"#2a241d\" fill-opacity=\"0.05\" stroke=\"#2a241d\" stroke-opacity=\"0.55\" stroke-width=\"1.4\"/>"
        : "<circle cx=\"10\" cy=\"10\" r=\"7\" fill=\"#000000\" fill-opacity=\"0.3\" stroke=\"#c7e0ed\" stroke-opacity=\"0.5\" stroke-width=\"1.4\"/>";

    private static string RadioChecked(bool paper) => paper
        ? "<circle cx=\"10\" cy=\"10\" r=\"7\" fill=\"none\" stroke=\"#a82e24\" stroke-width=\"1.6\"/><circle cx=\"10\" cy=\"10\" r=\"3.6\" fill=\"#a82e24\"/>"
        : "<circle cx=\"10\" cy=\"10\" r=\"7\" fill=\"none\" stroke=\"#e6a651\" stroke-width=\"1.6\"/><circle cx=\"10\" cy=\"10\" r=\"3.6\" fill=\"#e6a651\"/>";

    /// <summary>把带显式颜色的 SVG 片段栅格化为主题图标（按字号倍率缩放）。</summary>
    private Texture2D? Svg(string body, int width, float opacity = 1f, int? height = null)
    {
        var h = height ?? width;
        var svg = $"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"{width}\" height=\"{h}\" viewBox=\"0 0 {width} {h}\"><g opacity=\"{opacity.ToString(System.Globalization.CultureInfo.InvariantCulture)}\">{body}</g></svg>";
        var image = new Image();
        if (image.LoadSvgFromString(svg, Scale) != Error.Ok) return null;
        return ImageTexture.CreateFromImage(image);
    }

    private StyleBoxFlat Box(Color background, int radius, Color? border = null)
    {
        var box = new StyleBoxFlat { BgColor = background, AntiAliasing = true };
        box.SetCornerRadiusAll(radius);
        if (border is { } borderColor)
        {
            box.BorderColor = borderColor;
            box.SetBorderWidthAll(HighContrast ? 2 : 1);
        }
        return box;
    }

    private static StyleBoxFlat Thin(Color color, int height)
    {
        var box = new StyleBoxFlat { BgColor = color, AntiAliasing = true };
        box.SetCornerRadiusAll(height / 2);
        box.ContentMarginTop = box.ContentMarginBottom = height / 2f;
        return box;
    }

    private static ShaderMaterial? Material(string path) =>
        ResourceLoader.Exists(path) ? new ShaderMaterial { Shader = GD.Load<Shader>(path) } : null;
}
