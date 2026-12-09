/*
 * 核心职责：界面构件工厂——玻璃面板、纸面、文字阶梯（展示/标题/标签/正文/次要/等宽/纸面文字）、按钮族（主/次/幽灵/图标/危险）、
 *          徽标点、标签片、发丝分隔、小节标题、上下排布的表单字段、布局容器与入场动效。
 * 交互契约：所有构件从 IUiTheme 取字体、样式与倍率；带显式字号的文字控件记录 1080p 基准字号（FontSizeMeta），字号偏好变化时由主题统一重算；
 *          按钮外观由主题类型变体决定，调用方只选择语义（primary / ghost / icon / danger）。
 * 约束与禁忌：构件不订阅任何端口、不持有业务状态；文字由调用方传入（已本地化或来自服务端）；动效只改 offset_transform 与透明度，不改布局位置。
 */
using System;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Shared;

public static class UiKit
{
    /// <summary>控件元数据键：记录 1080p 基准字号，字号偏好变化时据此重算。</summary>
    public const string FontSizeMeta = "wp_fs";

    // ───────────────────────────── 面板 ─────────────────────────────

    public static GlassFrame GlassPanel(IUiTheme theme, GlassTone tone = GlassTone.Normal, bool blur = true, FrameMarks marks = FrameMarks.Standard,
        int padH = UiTokens.Pad, int padV = UiTokens.Pad) =>
        GlassFrame.Create(theme, tone, marks, blur, Scaled(theme, padH), Scaled(theme, padV));

    public static PaperFrame PaperPanel(IUiTheme theme, bool creased = false, PaperSeal seal = PaperSeal.None, int padH = 28, int padV = 24, bool elevated = true) =>
        PaperFrame.Create(theme, creased, seal, Scaled(theme, padH), Scaled(theme, padV), elevated);

    // ───────────────────────────── 文字 ─────────────────────────────

    public static Label Text(IUiTheme theme, string text, UiFontRole role, int size, Color color, bool wrap = false)
    {
        var label = new Label { Text = text, AutowrapMode = wrap ? TextServer.AutowrapMode.WordSmart : TextServer.AutowrapMode.Off, MouseFilter = Control.MouseFilterEnum.Ignore };
        label.AddThemeFontOverride("font", theme.Font(role));
        SetFontSize(theme, label, size);
        label.AddThemeColorOverride("font_color", color);
        return label;
    }

    /// <summary>展示级宋体（登录、开局标题）。</summary>
    public static Label Display(IUiTheme theme, string text, int size = UiTokens.SizeDisplay, Color? color = null) =>
        Text(theme, text, UiFontRole.SerifStrong, size, color ?? UiTokens.TextPrimary);

    /// <summary>宋体标题：叙事性的名字与标题（人物、地点、面板标题）。</summary>
    public static Label Title(IUiTheme theme, string text, int size = UiTokens.SizeTitle, Color? color = null, bool strong = false) =>
        Text(theme, text, strong ? UiFontRole.SerifStrong : UiFontRole.Serif, size, color ?? UiTokens.TextPrimary);

    /// <summary>带字距的结构标签（小节名、字段名、眉题）。</summary>
    public static Label Kicker(IUiTheme theme, string text, Color? color = null, int size = UiTokens.SizeLabel) =>
        Text(theme, text, UiFontRole.Label, size, color ?? UiTokens.TextMuted);

    public static Label Body(IUiTheme theme, string text, Color? color = null, bool wrap = true, int size = UiTokens.SizeBody)
    {
        var label = Text(theme, text, UiFontRole.Sans, size, color ?? UiTokens.TextPrimary, wrap);
        label.AddThemeConstantOverride("line_spacing", Scaled(theme, size >= UiTokens.SizeBody ? 7 : 5));
        return label;
    }

    public static Label Strong(IUiTheme theme, string text, Color? color = null, int size = UiTokens.SizeBody, bool wrap = false) =>
        Text(theme, text, UiFontRole.SansStrong, size, color ?? UiTokens.TextPrimary, wrap);

    /// <summary>次要信息：16px、次级文字色。</summary>
    public static Label Small(IUiTheme theme, string text, Color? color = null, bool wrap = true) =>
        Body(theme, text, color ?? UiTokens.TextSecondary, wrap, UiTokens.SizeSmall);

    public static Label Caption(IUiTheme theme, string text, Color? color = null, bool wrap = true) => Small(theme, text, color, wrap);

    public static Label Mono(IUiTheme theme, string text, Color? color = null, int size = UiTokens.SizeMono, bool strong = false) =>
        Text(theme, text, strong ? UiFontRole.MonoStrong : UiFontRole.Mono, size, color ?? UiTokens.TextSecondary);

    public static Label PaperText(IUiTheme theme, string text, int size = UiTokens.SizeSmall, bool serif = false, Color? color = null, bool wrap = true)
    {
        var label = Text(theme, text, serif ? UiFontRole.Serif : UiFontRole.Sans, size, color ?? UiTokens.Ink, wrap);
        label.AddThemeConstantOverride("line_spacing", Scaled(theme, 7));
        return label;
    }

    // ───────────────────────────── 按钮 ─────────────────────────────

    public static Button Button(IUiTheme theme, string text, Action onPressed, bool primary = false, IconGlyph icon = IconGlyph.None) =>
        Make(theme, text, onPressed, primary ? UiVariants.PrimaryButton : string.Empty, icon);

    public static Button Ghost(IUiTheme theme, string text, Action onPressed, IconGlyph icon = IconGlyph.None) =>
        Make(theme, text, onPressed, UiVariants.GhostButton, icon);

    public static Button Danger(IUiTheme theme, string text, Action onPressed, IconGlyph icon = IconGlyph.None) =>
        Make(theme, text, onPressed, UiVariants.DangerButton, icon);

    /// <summary>方形图标按钮：必须给出提示文字（同时作为无障碍名称）。</summary>
    public static Button IconButton(IUiTheme theme, IconGlyph icon, string tooltip, Action onPressed, int size = UiTokens.IconButtonSize)
    {
        var button = Make(theme, string.Empty, onPressed, UiVariants.IconButton, icon);
        button.TooltipText = tooltip;
        button.CustomMinimumSize = new Vector2(Scaled(theme, size), Scaled(theme, size));
        button.IconAlignment = HorizontalAlignment.Center;
        button.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        return button;
    }

    /// <summary>兼容旧调用：文字链接式动作，等价幽灵按钮。</summary>
    public static Button Flat(IUiTheme theme, string text, Action onPressed, Color? color = null)
    {
        var button = Ghost(theme, text, onPressed);
        if (color is { } tint) button.AddThemeColorOverride("font_color", tint);
        return button;
    }

    private static Button Make(IUiTheme theme, string text, Action onPressed, string variation, IconGlyph icon)
    {
        var button = new Button
        {
            Text = text,
            FocusMode = Control.FocusModeEnum.All,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
            ThemeTypeVariation = variation,
            Icon = UiIcons.Texture(icon, 20),
            CustomMinimumSize = new Vector2(0, text.Length > 0 ? Scaled(theme, UiTokens.ControlHeight) : 0),
        };
        button.Pressed += onPressed;
        return button;
    }

    // ───────────────────────────── 小构件 ─────────────────────────────

    /// <summary>派系或状态的圆点徽标：颜色之外以空心/实心区分，保证色盲可读。</summary>
    public static Control Dot(Color color, float size = 9f, bool hollow = false) =>
        StatusMark.Create(hollow ? StatusLevel.Neutral : StatusLevel.Stable, color, size);

    /// <summary>标签片：细描边 + 淡底 + 小号字；filled 时为实底深字（用于强调）。</summary>
    public static PanelContainer Chip(IUiTheme theme, string text, Color color, bool filled = false, IconGlyph icon = IconGlyph.None, Texture2D? portrait = null)
    {
        var panel = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore, SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        var box = new StyleBoxFlat
        {
            BgColor = filled ? color : color with { A = 0.12f },
            BorderColor = filled ? color : color with { A = 0.55f },
            AntiAliasing = true,
        };
        box.SetCornerRadiusAll(UiTokens.Radius);
        box.SetBorderWidthAll(1);
        box.ContentMarginLeft = box.ContentMarginRight = Scaled(theme, 8);
        box.ContentMarginTop = Scaled(theme, 2);
        box.ContentMarginBottom = Scaled(theme, 3);
        panel.AddThemeStyleboxOverride("panel", box);
        var textColor = filled ? UiTokens.SodiumInk : color.Lightened(0.28f);
        var label = Text(theme, text, UiFontRole.SansMedium, UiTokens.SizeLabel, textColor);
        if (icon == IconGlyph.None && portrait is null)
        {
            panel.AddChild(label);
        }
        else
        {
            var image = portrait is null
                ? UiIcons.View(icon, Scaled(theme, 14), textColor)
                : UiIcons.View(portrait, Scaled(theme, 18), Colors.White);
            panel.AddChild(Row(Scaled(theme, 5), image, label));
        }
        return panel;
    }

    public static Rule Divider(Color? color = null) => Rule.Horizontal(color);

    /// <summary>小节标题：带字距的标签 + 可选计数 + 延伸到右侧的发丝线。</summary>
    public static Control SectionHeader(IUiTheme theme, string text, string? count = null, Color? color = null)
    {
        var row = Row(Scaled(theme, 10), Kicker(theme, text, color ?? UiTokens.TextSecondary));
        if (count is not null) row.AddChild(Mono(theme, count, UiTokens.TextMuted, UiTokens.SizeMicro));
        row.AddChild(Rule.Horizontal(color is { } c ? c with { A = 0.25f } : null));
        return row;
    }

    /// <summary>表单字段：标签在上、控件在下（可选说明在最下），整列横向铺满。</summary>
    public static VBoxContainer Field(IUiTheme theme, string label, Control input, string? hint = null, bool paper = false)
    {
        var column = Column(Scaled(theme, 6), Kicker(theme, label, paper ? UiTokens.InkSoft : UiTokens.TextSecondary));
        input.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        if (input is LineEdit or OptionButton or SpinBox) input.CustomMinimumSize = input.CustomMinimumSize with { Y = Scaled(theme, UiTokens.ControlHeight) };
        column.AddChild(input);
        if (hint is not null) column.AddChild(paper ? PaperText(theme, hint, UiTokens.SizeLabel, color: UiTokens.InkSoft) : Small(theme, hint, UiTokens.TextMuted));
        column.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        return column;
    }

    public static MarginContainer Margin(Control child, int left, int top, int right, int bottom)
    {
        var margin = new MarginContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        margin.AddThemeConstantOverride("margin_left", left);
        margin.AddThemeConstantOverride("margin_top", top);
        margin.AddThemeConstantOverride("margin_right", right);
        margin.AddThemeConstantOverride("margin_bottom", bottom);
        margin.AddChild(child);
        return margin;
    }

    public static HBoxContainer Row(int separation = UiTokens.Gap, params Control[] children)
    {
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        row.AddThemeConstantOverride("separation", separation);
        foreach (var child in children) row.AddChild(child);
        return row;
    }

    public static VBoxContainer Column(int separation = UiTokens.Gap, params Control[] children)
    {
        var column = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        column.AddThemeConstantOverride("separation", separation);
        foreach (var child in children) column.AddChild(child);
        return column;
    }

    public static Control Spacer(bool horizontal = true)
    {
        var spacer = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        if (horizontal) spacer.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        else spacer.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
        return spacer;
    }

    public static Control Gap(float width, float height = 0) => new() { CustomMinimumSize = new Vector2(width, height), MouseFilter = Control.MouseFilterEnum.Ignore };

    public static void ClearChildren(Node node)
    {
        foreach (var child in node.GetChildren())
        {
            node.RemoveChild(child);
            child.QueueFree();
        }
    }

    public static int Scaled(IUiTheme theme, int size) => (int)MathF.Round(size * theme.Scale);

    /// <summary>
    /// 容器排版要晚一到两帧才给出新子节点的最终位置：等两帧后对 owner 执行 action；owner 已释放或离开场景树则不执行。
    /// 列表滚动到选中条目、对话滚到底等“排版后再定位”的场合共用。
    /// </summary>
    public static void AfterLayout(Control owner, Action action)
    {
        if (!owner.IsInsideTree()) return;
        var tree = owner.GetTree();
        var frames = 2;
        void Tick()
        {
            if (--frames > 0) return;
            tree.ProcessFrame -= Tick;
            if (GodotObject.IsInstanceValid(owner) && owner.IsInsideTree()) action();
        }
        tree.ProcessFrame += Tick;
    }

    /// <summary>设置字号并记录基准值，字号偏好变化时由主题统一重算。</summary>
    public static void SetFontSize(IUiTheme theme, Control control, int basePixels)
    {
        control.SetMeta(FontSizeMeta, basePixels);
        control.AddThemeFontSizeOverride("font_size", Scaled(theme, basePixels));
    }

    /// <summary>入场动效：offset_transform 上浮 + 透明度淡入（不改动容器或锚点决定的布局位置）；减少动效时直接显示。</summary>
    public static void FadeIn(Control control, bool reduceMotion, float duration = UiTokens.MotionBase, float rise = 10f)
    {
        if (reduceMotion)
        {
            control.Modulate = Colors.White;
            return;
        }
        control.Modulate = new Color(1, 1, 1, 0);
        control.OffsetTransformEnabled = true;
        control.OffsetTransformVisualOnly = true;
        control.OffsetTransformPosition = new Vector2(0, rise);
        var tween = control.CreateTween().SetParallel().SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.Out);
        tween.TweenProperty(control, "modulate:a", 1.0f, duration);
        tween.TweenProperty(control, "offset_transform_position", Vector2.Zero, duration);
    }

    /// <summary>横向滑入（提醒栈用）：从右侧 dx 处滑到原位。</summary>
    public static void SlideIn(Control control, bool reduceMotion, float dx = 24f, float duration = UiTokens.MotionSlow)
    {
        if (reduceMotion) return;
        control.Modulate = new Color(1, 1, 1, 0);
        control.OffsetTransformEnabled = true;
        control.OffsetTransformVisualOnly = true;
        control.OffsetTransformPosition = new Vector2(dx, 0);
        var tween = control.CreateTween().SetParallel().SetTrans(Tween.TransitionType.Quart).SetEase(Tween.EaseType.Out);
        tween.TweenProperty(control, "modulate:a", 1.0f, duration * 0.8f);
        tween.TweenProperty(control, "offset_transform_position", Vector2.Zero, duration);
    }
}
