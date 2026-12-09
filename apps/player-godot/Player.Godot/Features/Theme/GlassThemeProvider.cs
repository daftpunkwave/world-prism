/*
 * 核心职责：外壳层主题 provider——加载宋体/黑体/等宽字体并派生字体角色（字重、字距），构建玻璃层与纸层两套 Theme
 *          （按钮及其类型变体：主按钮、幽灵按钮、图标按钮、页签按钮、危险按钮；输入、下拉、弹出菜单、复选、开关、滑条、滚动条、提示），
 *          提供玻璃/纸面/遮罩材质，并随字号、对比度与动效偏好原地重建。
 * 交互契约：实现 IUiTheme；两套 Theme 实例在整个外壳生命周期内不变，重建时原地清空再写入，挂在控件上的引用自动生效；
 *          字号偏好或窗口尺寸（小窗口显示补偿，见 DisplayScaleFor）变化时遍历界面槽，把带基准字号标记（wp_fs）的控件按新倍率重设字号；
 *          Changed 在重建完成后触发。
 * 约束与禁忌：高对比度模式改用不透明底色、加强描边并移除玻璃模糊，而不是只调颜色；禁止在主题中硬编码面向玩家的文字；
 *            字体优先使用打包的 OFL 字体，缺失时回退系统字体。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Theme;

public sealed partial class GlassThemeProvider : IClientProvider, IUiTheme
{
    private const string FontDirectory = "res://Assets/ui/fonts/";
    private readonly Dictionary<UiFontRole, Font> _fonts = new();
    private readonly global::Godot.Theme _glass = new();
    private readonly global::Godot.Theme _paper = new();
    private IPreferencePort? _preferences;
    private IDisposable? _subscription;
    private UiSlots? _slots;
    private ShaderMaterial? _glassMaterial;
    private ShaderMaterial? _paperMaterial;
    private ShaderMaterial? _paperCreasedMaterial;
    private ShaderMaterial? _backdropMaterial;
    private Font _sansBase = null!;
    private Font _serifBase = null!;
    private Font _monoBase = null!;

    public global::Godot.Theme Theme => _glass;

    public global::Godot.Theme PaperTheme => _paper;

    public Font SerifFont => Font(UiFontRole.Serif);

    public Font SansFont => Font(UiFontRole.Sans);

    public Font MonoFont => Font(UiFontRole.Mono);

    public float Scale { get; private set; } = 1f;

    public float DisplayScale { get; private set; } = 1f;

    public bool HighContrast { get; private set; }

    public bool ReduceMotion { get; private set; }

    public event Action? Changed;

    public void Start(ProviderContext context)
    {
        _preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _slots = context.Slots;
        _sansBase = LoadFont("ui.font.sans-sc.ttf", ["Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"]);
        _serifBase = LoadFont("ui.font.serif-sc.ttf", ["SimSun", "Songti SC", "Noto Serif CJK SC", "serif"]);
        _monoBase = LoadFont("ui.font.mono.ttf", ["Consolas", "Cascadia Mono", "monospace"]);
        BuildFonts();
        _glassMaterial = Material("res://Assets/ui/shaders/glass_panel.gdshader");
        _paperMaterial = Material("res://Assets/ui/shaders/paper_panel.gdshader");
        _paperCreasedMaterial = Material("res://Assets/ui/shaders/paper_panel.gdshader");
        _paperCreasedMaterial?.SetShaderParameter("crease", 0.85f);
        _backdropMaterial = Material("res://Assets/ui/shaders/ui_backdrop.gdshader");
        if (_slots.GetWindow() is { } window)
        {
            DisplayScale = DisplayScaleFor(window.Size);
            window.SizeChanged += OnViewportResized;
        }
        Rebuild(_preferences.Current);
        _subscription = _preferences.Subscribe(OnPreferences);
        context.Provide<IUiTheme>(this);
    }

    public Font Font(UiFontRole role) => _fonts[role];

    public Color FactionColor(string factionId) => UiTokens.Faction(factionId);

    public StyleBox Glass(GlassTone tone = GlassTone.Normal)
    {
        var box = new StyleBoxFlat
        {
            BgColor = HighContrast ? UiTokens.GlassOpaque : tone == GlassTone.Normal ? UiTokens.GlassBase : UiTokens.GlassRaised,
            AntiAliasing = false,
        };
        box.SetCornerRadiusAll(UiTokens.RadiusPanel);
        return box;
    }

    public StyleBox Paper()
    {
        var box = new StyleBoxFlat { BgColor = UiTokens.Paper, AntiAliasing = false };
        box.SetCornerRadiusAll(1);
        return box;
    }

    public Material? GlassMaterial => HighContrast ? null : _glassMaterial;

    public Material? PaperMaterial(bool creased) => creased ? _paperCreasedMaterial : _paperMaterial;

    public Material? BackdropMaterial => _backdropMaterial;

    public void Dispose()
    {
        if (_slots is not null && GodotObject.IsInstanceValid(_slots) && _slots.GetWindow() is { } window) window.SizeChanged -= OnViewportResized;
        _subscription?.Dispose();
        Changed = null;
        _glass.Clear();
        _paper.Clear();
        _glass.DefaultFont = null;
        _paper.DefaultFont = null;
        foreach (var font in _fonts.Values.Concat(new[] { _sansBase, _serifBase, _monoBase }).Where(f => f is not null).Distinct()) font.Dispose();
        _fonts.Clear();
        _glassMaterial?.Dispose();
        _paperMaterial?.Dispose();
        _paperCreasedMaterial?.Dispose();
        _backdropMaterial?.Dispose();
        _glass.Dispose();
        _paper.Dispose();
        UiIcons.ClearCache();
        UiKitTextures.ClearCache();
    }

    /// <summary>
    /// 显示补偿：画布拉伸系数 = min(窗口宽 / 1920, 窗口高 / 1080)（canvas_items + expand）。系数 ≥ 0.78 时不补偿
    /// （默认窗口 1600×900 为 0.83；2K/4K 由拉伸自动放大）；更小的窗口按 0.78 ÷ 系数放大构件，上限 1.45（1280×720 约 1.15、1024×600 约 1.45），
    /// 取 0.05 的整倍数避免拖动窗口时抖动。
    /// </summary>
    public static float DisplayScaleFor(Vector2I window)
    {
        if (window.X <= 0 || window.Y <= 0) return 1f;
        var stretch = Mathf.Min(window.X / 1920f, window.Y / 1080f);
        return Mathf.Snapped(Mathf.Clamp(0.78f / stretch, 1f, 1.45f), 0.05f);
    }

    private void OnViewportResized()
    {
        if (_slots is null || !GodotObject.IsInstanceValid(_slots) || _slots.GetWindow() is not { } window || _preferences is null) return;
        var next = DisplayScaleFor(window.Size);
        if (Mathf.IsEqualApprox(next, DisplayScale)) return;
        DisplayScale = next;
        Rebuild(_preferences.Current);
    }

    /// <summary>
    /// 主题只依赖字号、高对比度与减少动效三项：音量、画质、镜头速度等变化（拖动滑条时每格一次）不重建两套主题与钢件贴图。
    /// </summary>
    private void OnPreferences(PlayerPreferences preferences)
    {
        if (Mathf.IsEqualApprox((float)preferences.TextScale * DisplayScale, Scale) && preferences.HighContrast == HighContrast
            && preferences.ReduceMotion == ReduceMotion) return;
        Rebuild(preferences);
    }

    private void Rebuild(PlayerPreferences preferences)
    {
        var previousScale = Scale;
        Scale = (float)preferences.TextScale * DisplayScale;
        HighContrast = preferences.HighContrast;
        ReduceMotion = preferences.ReduceMotion;
        BuildGlassTheme(_glass);
        BuildPaperTheme(_paper);
        if (!HighContrast) ApplySteelKit(_glass);
        if (!Mathf.IsEqualApprox(previousScale, Scale)) RescaleMountedText();
        Changed?.Invoke();
    }

    // ───────────────────────────── 字体 ─────────────────────────────

    private void BuildFonts()
    {
        _fonts[UiFontRole.Serif] = Variant(_serifBase, 560);
        _fonts[UiFontRole.SerifStrong] = Variant(_serifBase, 720);
        _fonts[UiFontRole.Sans] = Variant(_sansBase, 400);
        _fonts[UiFontRole.SansMedium] = Variant(_sansBase, 520);
        _fonts[UiFontRole.SansStrong] = Variant(_sansBase, 650);
        _fonts[UiFontRole.Mono] = Variant(_monoBase, 430, fallback: _fonts[UiFontRole.Sans]);
        _fonts[UiFontRole.MonoStrong] = Variant(_monoBase, 620, fallback: _fonts[UiFontRole.SansMedium]);
        _fonts[UiFontRole.Label] = Variant(_sansBase, 560, spacing: 1);
    }

    private static Font LoadFont(string file, string[] systemFallback)
    {
        var path = FontDirectory + file;
        if (ResourceLoader.Exists(path)) return GD.Load<FontFile>(path);
        return new SystemFont { FontNames = systemFallback };
    }

    private static Font Variant(Font baseFont, int weight, int spacing = 0, Font? fallback = null)
    {
        if (baseFont is SystemFont system)
            return new SystemFont { FontNames = system.FontNames, FontWeight = weight };
        var axes = new global::Godot.Collections.Dictionary { { TextServerManager.GetPrimaryInterface().NameToTag("wght"), weight } };
        var variation = new FontVariation { BaseFont = baseFont, VariationOpentype = axes, SpacingGlyph = spacing };
        if (fallback is not null) variation.Fallbacks = new global::Godot.Collections.Array<Font> { fallback };
        return variation;
    }

    private int Size(int basePixels) => (int)MathF.Round(basePixels * Scale);

    /// <summary>字号偏好变化：遍历所有界面槽，按基准字号标记重设字号覆盖。</summary>
    private void RescaleMountedText()
    {
        if (_slots is null || !GodotObject.IsInstanceValid(_slots)) return;
        foreach (var node in _slots.FindChildren("*", "Control", true, false))
        {
            if (node is not Control control || !control.HasMeta(UiKit.FontSizeMeta)) continue;
            var basePixels = control.GetMeta(UiKit.FontSizeMeta).AsInt32();
            control.AddThemeFontSizeOverride(control is RichTextLabel ? "normal_font_size" : "font_size", Size(basePixels));
        }
    }

    // ───────────────────────────── 玻璃层主题 ─────────────────────────────

    private void BuildGlassTheme(global::Godot.Theme theme)
    {
        theme.Clear();
        var text = HighContrast ? Colors.White : UiTokens.TextPrimary;
        var secondary = HighContrast ? new Color(0.85f, 0.88f, 0.9f) : UiTokens.TextSecondary;
        var hairline = HighContrast ? UiTokens.HairlineStrong with { A = 0.55f } : UiTokens.HairlineStrong;
        theme.DefaultFont = Font(UiFontRole.Sans);
        theme.DefaultFontSize = Size(UiTokens.SizeBody);
        theme.DefaultBaseScale = 1f;

        theme.SetColor("font_color", "Label", text);
        theme.SetConstant("line_spacing", "Label", Size(5));
        theme.SetColor("default_color", "RichTextLabel", text);
        theme.SetFont("normal_font", "RichTextLabel", Font(UiFontRole.Sans));
        theme.SetFont("bold_font", "RichTextLabel", Font(UiFontRole.SansStrong));
        theme.SetFontSize("normal_font_size", "RichTextLabel", Size(UiTokens.SizeBody));
        theme.SetFontSize("bold_font_size", "RichTextLabel", Size(UiTokens.SizeBody));
        theme.SetConstant("line_separation", "RichTextLabel", Size(5));

        // 次级按钮（默认）：发丝描边的透明底，悬停时描边转琥珀。
        ConfigureButton(theme, "Button",
            normal: Box(new Color(1, 1, 1, 0.035f), UiTokens.Radius, hairline),
            hover: Box(new Color(1, 1, 1, 0.075f), UiTokens.Radius, UiTokens.Sodium with { A = 0.7f }),
            pressed: Box(UiTokens.Sodium with { A = 0.18f }, UiTokens.Radius, UiTokens.Sodium),
            disabled: Box(new Color(1, 1, 1, 0.015f), UiTokens.Radius, new Color(1, 1, 1, 0.06f)),
            text, Colors.White, UiTokens.SodiumBright, UiTokens.TextMuted, secondary, UiTokens.Sodium,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 16, 10);
        ConfigureButton(theme, "OptionButton",
            normal: Box(UiTokens.GlassInset, UiTokens.Radius, hairline),
            hover: Box(UiTokens.GlassInset with { A = 0.38f }, UiTokens.Radius, UiTokens.Sodium with { A = 0.6f }),
            pressed: Box(UiTokens.GlassInset with { A = 0.45f }, UiTokens.Radius, UiTokens.Sodium),
            disabled: Box(new Color(1, 1, 1, 0.015f), UiTokens.Radius, new Color(1, 1, 1, 0.06f)),
            text, Colors.White, Colors.White, UiTokens.TextMuted, secondary, UiTokens.Sodium,
            Font(UiFontRole.Sans), UiTokens.SizeSmall + 1, 12, 10);
        theme.SetIcon("arrow", "OptionButton", UiIcons.Texture(IconGlyph.ChevronDown, Size(16), 1f));
        theme.SetColor("arrow_modulate", "OptionButton", secondary);
        theme.SetConstant("arrow_margin", "OptionButton", Size(10));
        theme.SetConstant("modulate_arrow", "OptionButton", 1);

        // 主按钮：琥珀实底、深墨文字——每个界面至多一个。
        theme.SetTypeVariation(UiVariants.PrimaryButton, "Button");
        ConfigureButton(theme, UiVariants.PrimaryButton,
            normal: Box(UiTokens.Sodium, UiTokens.Radius, UiTokens.SodiumBright),
            hover: Box(UiTokens.SodiumBright, UiTokens.Radius, new Color(1f, 0.86f, 0.6f)),
            pressed: Box(UiTokens.SodiumDim, UiTokens.Radius, UiTokens.Sodium),
            disabled: Box(UiTokens.Sodium with { A = 0.22f }, UiTokens.Radius, UiTokens.Sodium with { A = 0.3f }),
            UiTokens.SodiumInk, UiTokens.SodiumInk, UiTokens.SodiumInk, UiTokens.SodiumInk with { A = 0.55f }, UiTokens.SodiumInk, UiTokens.SodiumInk,
            Font(UiFontRole.SansStrong), UiTokens.SizeSmall, 20, 10);

        // 幽灵按钮：无底无框的文字动作，悬停时出现浅底并转琥珀。
        theme.SetTypeVariation(UiVariants.GhostButton, "Button");
        ConfigureButton(theme, UiVariants.GhostButton,
            normal: Box(new Color(0, 0, 0, 0), UiTokens.Radius),
            hover: Box(UiTokens.Hover, UiTokens.Radius),
            pressed: Box(UiTokens.Sodium with { A = 0.14f }, UiTokens.Radius),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius),
            secondary, UiTokens.SodiumBright, UiTokens.SodiumBright, UiTokens.TextMuted, secondary, UiTokens.Sodium,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 10, 8);

        // 图标按钮：44×44 方形，静止时只有极淡的底，悬停出现琥珀描边。
        theme.SetTypeVariation(UiVariants.IconButton, "Button");
        ConfigureButton(theme, UiVariants.IconButton,
            normal: Box(new Color(1, 1, 1, 0.03f), UiTokens.Radius, new Color(1, 1, 1, 0.07f)),
            hover: Box(new Color(1, 1, 1, 0.07f), UiTokens.Radius, UiTokens.Sodium with { A = 0.65f }),
            pressed: Box(UiTokens.Sodium with { A = 0.2f }, UiTokens.Radius, UiTokens.Sodium),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius, new Color(1, 1, 1, 0.04f)),
            text, Colors.White, UiTokens.SodiumBright, UiTokens.TextMuted, secondary, UiTokens.SodiumBright,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 10, 10);
        theme.SetConstant("icon_max_width", UiVariants.IconButton, Size(22));

        // 图标主按钮：与图标按钮同尺寸的琥珀实底（暂停中的“继续”键），切换状态时布局不跳动。
        theme.SetTypeVariation(UiVariants.IconPrimaryButton, "Button");
        ConfigureButton(theme, UiVariants.IconPrimaryButton,
            normal: Box(UiTokens.Sodium, UiTokens.Radius, UiTokens.SodiumBright),
            hover: Box(UiTokens.SodiumBright, UiTokens.Radius, new Color(1f, 0.86f, 0.6f)),
            pressed: Box(UiTokens.SodiumDim, UiTokens.Radius, UiTokens.Sodium),
            disabled: Box(UiTokens.Sodium with { A = 0.22f }, UiTokens.Radius, UiTokens.Sodium with { A = 0.3f }),
            UiTokens.SodiumInk, UiTokens.SodiumInk, UiTokens.SodiumInk, UiTokens.SodiumInk with { A = 0.55f }, UiTokens.SodiumInk, UiTokens.SodiumInk,
            Font(UiFontRole.SansStrong), UiTokens.SizeSmall, 10, 10);
        theme.SetConstant("icon_max_width", UiVariants.IconPrimaryButton, Size(20));

        // 危险按钮：灯笼红描边，用于退出、重开等不可逆操作。
        theme.SetTypeVariation(UiVariants.DangerButton, "Button");
        ConfigureButton(theme, UiVariants.DangerButton,
            normal: Box(new Color(1, 1, 1, 0.02f), UiTokens.Radius, UiTokens.Critical with { A = 0.55f }),
            hover: Box(UiTokens.Critical with { A = 0.14f }, UiTokens.Radius, UiTokens.Critical),
            pressed: Box(UiTokens.Critical with { A = 0.24f }, UiTokens.Radius, UiTokens.Critical),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius, new Color(1, 1, 1, 0.06f)),
            UiTokens.Critical.Lightened(0.3f), Colors.White, Colors.White, UiTokens.TextMuted, UiTokens.Critical.Lightened(0.3f), Colors.White,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 16, 10);

        // 页签按钮：图标在上、标签在下；选中态为琥珀文字与底边 2px 琥珀线。
        theme.SetTypeVariation(UiVariants.TabButton, "Button");
        var tabNormal = Box(new Color(0, 0, 0, 0), 0);
        var tabHover = Box(UiTokens.Hover, 0);
        var tabPressed = Box(new Color(1, 1, 1, 0.04f), 0);
        tabPressed.BorderColor = UiTokens.Sodium;
        tabPressed.BorderWidthBottom = 2;
        ConfigureButton(theme, UiVariants.TabButton, tabNormal, tabHover, tabPressed, Box(new Color(0, 0, 0, 0), 0),
            UiTokens.TextMuted, text, UiTokens.SodiumBright, UiTokens.TextMuted with { A = 0.5f }, UiTokens.TextMuted, UiTokens.Sodium,
            Font(UiFontRole.Label), UiTokens.SizeLabel, 4, 10);
        theme.SetColor("font_hover_pressed_color", UiVariants.TabButton, UiTokens.SodiumBright);
        theme.SetColor("icon_hover_pressed_color", UiVariants.TabButton, UiTokens.SodiumBright);
        theme.SetStylebox("hover_pressed", UiVariants.TabButton, tabPressed);
        theme.SetConstant("icon_max_width", UiVariants.TabButton, Size(22));
        theme.SetConstant("h_separation", UiVariants.TabButton, Size(6));

        ConfigureInput(theme, "LineEdit", text);
        ConfigureInput(theme, "TextEdit", text);
        ConfigureSpinBox(theme, secondary, UiTokens.SodiumBright, new Color(1, 1, 1, 0.06f));
        theme.SetColor("font_uneditable_color", "LineEdit", UiTokens.TextMuted);
        theme.SetColor("font_readonly_color", "TextEdit", UiTokens.TextMuted);
        theme.SetConstant("line_spacing", "TextEdit", Size(6));

        theme.SetStylebox("panel", "PanelContainer", new StyleBoxEmpty());
        theme.SetStylebox("panel", "ScrollContainer", new StyleBoxEmpty());
        var popup = Box(UiTokens.GlassOpaque, UiTokens.Radius, hairline);
        popup.SetContentMarginAll(Size(6));
        popup.ShadowColor = new Color(0, 0, 0, 0.5f);
        popup.ShadowSize = 16;
        theme.SetStylebox("panel", "PopupPanel", popup);
        theme.SetStylebox("panel", "PopupMenu", popup);
        var popupHover = Box(UiTokens.Sodium with { A = 0.16f }, UiTokens.Radius, UiTokens.Sodium with { A = 0.4f });
        theme.SetStylebox("hover", "PopupMenu", popupHover);
        theme.SetColor("font_color", "PopupMenu", text);
        theme.SetColor("font_hover_color", "PopupMenu", Colors.White);
        theme.SetColor("font_disabled_color", "PopupMenu", UiTokens.TextMuted);
        theme.SetFont("font", "PopupMenu", Font(UiFontRole.Sans));
        theme.SetFontSize("font_size", "PopupMenu", Size(UiTokens.SizeSmall + 1));
        theme.SetConstant("v_separation", "PopupMenu", Size(10));
        theme.SetConstant("item_start_padding", "PopupMenu", Size(12));
        theme.SetConstant("item_end_padding", "PopupMenu", Size(12));
        theme.SetIcon("radio_checked", "PopupMenu", Svg(RadioChecked(false), 18));
        theme.SetIcon("radio_unchecked", "PopupMenu", Svg(RadioUnchecked(false), 18));
        theme.SetIcon("checked", "PopupMenu", Svg(CheckboxChecked(false), 18));
        theme.SetIcon("unchecked", "PopupMenu", Svg(CheckboxUnchecked(false), 18));

        var tooltip = Box(UiTokens.GlassOpaque, UiTokens.Radius, hairline);
        tooltip.SetContentMarginAll(Size(10));
        theme.SetStylebox("panel", "TooltipPanel", tooltip);
        theme.SetColor("font_color", "TooltipLabel", text);
        theme.SetFont("font", "TooltipLabel", Font(UiFontRole.Sans));
        theme.SetFontSize("font_size", "TooltipLabel", Size(UiTokens.SizeSmall - 1));

        ConfigureToggle(theme, "CheckBox", text, false);
        ConfigureToggle(theme, "CheckButton", text, false);

        theme.SetStylebox("slider", "HSlider", Thin(new Color(1, 1, 1, 0.12f), 4));
        theme.SetStylebox("grabber_area", "HSlider", Thin(UiTokens.Sodium with { A = 0.85f }, 4));
        theme.SetStylebox("grabber_area_highlight", "HSlider", Thin(UiTokens.SodiumBright, 4));
        theme.SetIcon("grabber", "HSlider", Svg("<circle cx=\"10\" cy=\"10\" r=\"7\" fill=\"#e6a651\" stroke=\"#1c1308\" stroke-width=\"2\"/>", 20));
        theme.SetIcon("grabber_highlight", "HSlider", Svg("<circle cx=\"10\" cy=\"10\" r=\"8\" fill=\"#f5bd6b\" stroke=\"#1c1308\" stroke-width=\"2\"/>", 20));

        var scroll = Box(new Color(0, 0, 0, 0), 3);
        scroll.ContentMarginLeft = scroll.ContentMarginRight = 3;
        theme.SetStylebox("scroll", "VScrollBar", scroll);
        theme.SetStylebox("scroll_focus", "VScrollBar", scroll);
        theme.SetStylebox("grabber", "VScrollBar", Box(new Color(1, 1, 1, 0.14f), 3));
        theme.SetStylebox("grabber_highlight", "VScrollBar", Box(new Color(1, 1, 1, 0.26f), 3));
        theme.SetStylebox("grabber_pressed", "VScrollBar", Box(UiTokens.Sodium with { A = 0.6f }, 3));

        theme.SetStylebox("separator", "HSeparator", new StyleBoxLine { Color = UiTokens.Hairline, Thickness = 1 });
        theme.SetConstant("separation", "HSeparator", 1);
        theme.SetStylebox("background", "ProgressBar", Thin(new Color(1, 1, 1, 0.1f), 4));
        theme.SetStylebox("fill", "ProgressBar", Thin(UiTokens.Sodium, 4));
        theme.SetConstant("separation", "VBoxContainer", Size(UiTokens.Gap));
        theme.SetConstant("separation", "HBoxContainer", Size(UiTokens.Gap));
        theme.SetConstant("h_separation", "GridContainer", Size(12));
        theme.SetConstant("v_separation", "GridContainer", Size(10));
        theme.SetConstant("h_separation", "HFlowContainer", Size(8));
        theme.SetConstant("v_separation", "HFlowContainer", Size(8));
    }

    // ───────────────────────────── 纸层主题 ─────────────────────────────

    private void BuildPaperTheme(global::Godot.Theme theme)
    {
        theme.Clear();
        theme.MergeWith(_glass);
        var rule = new Color(UiTokens.Ink, 0.32f);
        theme.SetColor("font_color", "Label", UiTokens.Ink);
        theme.SetColor("default_color", "RichTextLabel", UiTokens.Ink);
        ConfigureButton(theme, "Button",
            normal: Box(new Color(1, 1, 1, 0.18f), UiTokens.Radius, rule),
            hover: Box(new Color(1, 1, 1, 0.38f), UiTokens.Radius, UiTokens.Ink with { A = 0.6f }),
            pressed: Box(UiTokens.Ink with { A = 0.1f }, UiTokens.Radius, UiTokens.Seal),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius, UiTokens.Ink with { A = 0.12f }),
            UiTokens.Ink, UiTokens.Ink, UiTokens.Seal, UiTokens.InkSoft with { A = 0.6f }, UiTokens.InkSoft, UiTokens.Seal,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 16, 10);
        ConfigureButton(theme, "OptionButton",
            normal: Box(UiTokens.PaperInset, UiTokens.Radius, rule),
            hover: Box(UiTokens.PaperInset with { A = 0.1f }, UiTokens.Radius, UiTokens.Ink with { A = 0.55f }),
            pressed: Box(UiTokens.PaperInset with { A = 0.12f }, UiTokens.Radius, UiTokens.Seal),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius, UiTokens.Ink with { A = 0.12f }),
            UiTokens.Ink, UiTokens.Ink, UiTokens.Ink, UiTokens.InkSoft with { A = 0.6f }, UiTokens.InkSoft, UiTokens.Seal,
            Font(UiFontRole.Sans), UiTokens.SizeSmall + 1, 12, 10);
        theme.SetColor("arrow_modulate", "OptionButton", UiTokens.InkSoft);
        ConfigureButton(theme, UiVariants.PrimaryButton,
            normal: Box(UiTokens.Seal, UiTokens.Radius, UiTokens.Seal.Darkened(0.2f)),
            hover: Box(UiTokens.Seal.Lightened(0.1f), UiTokens.Radius, UiTokens.Seal.Darkened(0.25f)),
            pressed: Box(UiTokens.Seal.Darkened(0.15f), UiTokens.Radius, UiTokens.Seal.Darkened(0.3f)),
            disabled: Box(UiTokens.Seal with { A = 0.25f }, UiTokens.Radius, UiTokens.Seal with { A = 0.3f }),
            UiTokens.Paper, Colors.White, Colors.White, UiTokens.Paper with { A = 0.7f }, UiTokens.Paper, Colors.White,
            Font(UiFontRole.SansStrong), UiTokens.SizeSmall, 20, 10);
        ConfigureButton(theme, UiVariants.GhostButton,
            normal: Box(new Color(0, 0, 0, 0), UiTokens.Radius),
            hover: Box(UiTokens.Ink with { A = 0.06f }, UiTokens.Radius),
            pressed: Box(UiTokens.Ink with { A = 0.1f }, UiTokens.Radius),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius),
            UiTokens.InkSoft, UiTokens.Seal, UiTokens.Seal, UiTokens.InkSoft with { A = 0.5f }, UiTokens.InkSoft, UiTokens.Seal,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 10, 8);
        ConfigureButton(theme, UiVariants.IconButton,
            normal: Box(new Color(0, 0, 0, 0), UiTokens.Radius),
            hover: Box(UiTokens.Ink with { A = 0.07f }, UiTokens.Radius, UiTokens.Ink with { A = 0.3f }),
            pressed: Box(UiTokens.Ink with { A = 0.12f }, UiTokens.Radius, UiTokens.Seal),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius),
            UiTokens.InkSoft, UiTokens.Ink, UiTokens.Seal, UiTokens.InkSoft with { A = 0.5f }, UiTokens.InkSoft, UiTokens.Seal,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 10, 10);
        ConfigureButton(theme, UiVariants.DangerButton,
            normal: Box(new Color(0, 0, 0, 0), UiTokens.Radius, UiTokens.Seal with { A = 0.6f }),
            hover: Box(UiTokens.Seal with { A = 0.1f }, UiTokens.Radius, UiTokens.Seal),
            pressed: Box(UiTokens.Seal with { A = 0.18f }, UiTokens.Radius, UiTokens.Seal),
            disabled: Box(new Color(0, 0, 0, 0), UiTokens.Radius, UiTokens.Ink with { A = 0.12f }),
            UiTokens.Seal, UiTokens.Seal.Darkened(0.2f), UiTokens.Seal.Darkened(0.2f), UiTokens.InkSoft with { A = 0.5f }, UiTokens.Seal, UiTokens.Seal,
            Font(UiFontRole.SansMedium), UiTokens.SizeSmall, 16, 10);

        foreach (var type in new[] { "LineEdit", "TextEdit" })
        {
            var normal = Box(UiTokens.PaperInset, UiTokens.Radius, rule);
            var focus = Box(new Color(1, 1, 1, 0.28f), UiTokens.Radius, UiTokens.Seal);
            foreach (var box in new[] { normal, focus })
            {
                box.ContentMarginLeft = box.ContentMarginRight = Size(12);
                box.ContentMarginTop = box.ContentMarginBottom = Size(9);
            }
            theme.SetStylebox("normal", type, normal);
            theme.SetStylebox("focus", type, focus);
            theme.SetStylebox("read_only", type, normal);
            theme.SetColor("font_color", type, UiTokens.Ink);
            theme.SetColor("font_placeholder_color", type, UiTokens.InkSoft with { A = 0.75f });
            theme.SetColor("caret_color", type, UiTokens.Seal);
            theme.SetColor("selection_color", type, UiTokens.Seal with { A = 0.22f });
            theme.SetColor("clear_button_color", type, UiTokens.InkSoft);
        }
        ConfigureSpinBox(theme, UiTokens.InkSoft, UiTokens.Seal, UiTokens.Ink with { A = 0.07f });
        var popup = Box(new Color(0.94f, 0.91f, 0.85f), UiTokens.Radius, UiTokens.PaperShade);
        popup.SetContentMarginAll(Size(6));
        popup.ShadowColor = new Color(0, 0, 0, 0.35f);
        popup.ShadowSize = 12;
        theme.SetStylebox("panel", "PopupMenu", popup);
        theme.SetStylebox("hover", "PopupMenu", Box(UiTokens.Seal with { A = 0.12f }, UiTokens.Radius, UiTokens.Seal with { A = 0.35f }));
        theme.SetColor("font_color", "PopupMenu", UiTokens.Ink);
        theme.SetColor("font_hover_color", "PopupMenu", UiTokens.Ink);
        theme.SetIcon("radio_checked", "PopupMenu", Svg(RadioChecked(true), 18));
        theme.SetIcon("radio_unchecked", "PopupMenu", Svg(RadioUnchecked(true), 18));
        ConfigureToggle(theme, "CheckBox", UiTokens.Ink, true);
        ConfigureToggle(theme, "CheckButton", UiTokens.Ink, true);
        theme.SetStylebox("separator", "HSeparator", new StyleBoxLine { Color = UiTokens.InkRule, Thickness = 1 });
        theme.SetStylebox("grabber", "VScrollBar", Box(UiTokens.Ink with { A = 0.18f }, 3));
        theme.SetStylebox("grabber_highlight", "VScrollBar", Box(UiTokens.Ink with { A = 0.3f }, 3));
    }

    // ───────────────────────────── 废土钢件套件 ─────────────────────────────
}
