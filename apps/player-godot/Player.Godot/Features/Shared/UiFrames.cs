/*
 * 核心职责：面板框架与基础图形构件——玻璃框（阴影层、模糊底板、内容、装饰层四层分离）、纸面框（纤维纸底、墨线框、可选朱印）、
 *          装饰层（发丝描边、上沿冷光、工程角标、琥珀刻记、左色条、寿命线）、状态形状与发丝分隔线。
 * 交互契约：框架是 PanelContainer，调用方像普通面板一样 AddChild 内容；阴影、底板与装饰作为内部子节点存在（GetChildren 默认不返回），
 *          因此 ClearChildren 不会误删；排版时内部子节点铺满整个面板，内容按内边距排布。
 * 约束与禁忌：描边与角标不经过玻璃着色器，保证 1px 线条清晰；状态形状只是辅助，状态仍须配文字；构件不持有业务状态。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Shared;

[Flags]
public enum FrameMarks
{
    None = 0,
    Border = 1,
    TopLight = 2,
    Brackets = 4,
    AccentTick = 8,
    LeftBar = 16,
    Standard = Border | TopLight,
    Feature = Border | TopLight | Brackets,
    /// <summary>废土钢框：九宫格漆面钢框 + 污渍层（中心透明，压在玻璃底板上）。</summary>
    Steel = 32,
    /// <summary>加厚钢框：带顶部唇边与两颗琥珀指示灯，用于主要面板与模态。</summary>
    SteelHeavy = 64,
}

/// <summary>带分层背景的面板：内部子节点铺满面板，普通子节点按内容边距排布。</summary>
public partial class LayeredFrame : PanelContainer
{
    private Control[] _fullRect = [];
    private Control? _bezel;
    private float _bezelOutset;

    /// <summary>
    /// 钢框外扩一圈压住玻璃边缘（中心透明），排在装饰层之下、内容之上；
    /// inset 为外扩后仍压进面板内的框宽（左、上、右、下），内容边距按此加厚，保证框不压住内容。
    /// </summary>
    protected void AddBezel(Control bezel, float outset, Vector4 inset)
    {
        _bezel = bezel;
        _bezelOutset = outset;
        AddChild(bezel, false, InternalMode.Back);
        MoveChild(bezel, 0);
        _inset = inset;
        if (GetThemeStylebox("panel") is StyleBoxEmpty box)
        {
            box.ContentMarginLeft += inset.X;
            box.ContentMarginTop += inset.Y;
            box.ContentMarginRight += inset.Z;
            box.ContentMarginBottom += inset.W;
        }
    }

    private Vector4 _inset;

    public FrameDecor Decor { get; private set; } = null!;

    protected void Assemble(Control[] behind, FrameDecor decor, int padH, int padV)
    {
        var empty = new StyleBoxEmpty();
        empty.ContentMarginLeft = empty.ContentMarginRight = padH;
        empty.ContentMarginTop = empty.ContentMarginBottom = padV;
        AddThemeStyleboxOverride("panel", empty);
        foreach (var layer in behind) AddChild(layer, false, InternalMode.Front);
        Decor = decor;
        AddChild(decor, false, InternalMode.Back);
        _fullRect = [.. behind, decor];
    }

    public void SetPadding(int horizontal, int vertical) => SetPadding(horizontal, vertical, horizontal, vertical);

    /// <summary>设置内容边距（不含钢框压进面板的宽度，框宽自动叠加）。</summary>
    public void SetPadding(int left, int top, int right, int bottom)
    {
        if (GetThemeStylebox("panel") is not StyleBoxEmpty box) return;
        box.ContentMarginLeft = left + _inset.X;
        box.ContentMarginTop = top + _inset.Y;
        box.ContentMarginRight = right + _inset.Z;
        box.ContentMarginBottom = bottom + _inset.W;
        QueueSort();
    }

    public override void _Notification(int what)
    {
        if (what != NotificationSortChildren) return;
        var rect = new Rect2(Vector2.Zero, Size);
        foreach (var layer in _fullRect)
            if (IsInstanceValid(layer)) FitChildInRect(layer, rect);
        if (_bezel is not null && IsInstanceValid(_bezel)) FitChildInRect(_bezel, rect.Grow(_bezelOutset));
    }
}

/// <summary>玻璃面板：阴影 + 模糊烟玻璃底板 + 内容 + 清晰的描边与角标。</summary>
public sealed partial class GlassFrame : LayeredFrame
{
    public Panel Backdrop { get; private set; } = null!;

    public static GlassFrame Create(IUiTheme theme, GlassTone tone, FrameMarks marks, bool blur, int padH, int padV)
    {
        var frame = new GlassFrame { MouseFilter = MouseFilterEnum.Stop, Theme = theme.Theme };
        var shadow = new Panel { Name = "Shadow", MouseFilter = MouseFilterEnum.Ignore };
        var shadowBox = new StyleBoxFlat
        {
            BgColor = new Color(0, 0, 0, 0),
            ShadowColor = new Color(0, 0, 0, tone == GlassTone.Normal ? 0.32f : 0.45f),
            ShadowSize = tone == GlassTone.Normal ? 12 : 22,
            ShadowOffset = new Vector2(0, tone == GlassTone.Normal ? 3 : 8),
        };
        shadow.AddThemeStyleboxOverride("panel", shadowBox);
        frame.Backdrop = new Panel { Name = "Backdrop", MouseFilter = MouseFilterEnum.Ignore };
        frame.Backdrop.AddThemeStyleboxOverride("panel", theme.Glass(tone));
        if (blur && theme.GlassMaterial is { } material) frame.Backdrop.Material = material;
        var accent = tone switch
        {
            GlassTone.Urgent => UiTokens.Critical,
            _ => UiTokens.Sodium,
        };
        if (tone is GlassTone.Accent or GlassTone.Urgent) marks |= FrameMarks.AccentTick;
        var layers = new List<Control> { shadow, frame.Backdrop };
        var steel = (marks & (FrameMarks.Steel | FrameMarks.SteelHeavy)) != 0 && UiKitTextures.Available;
        if (steel)
        {
            // 污渍与扫描线：极低不透明度平铺在玻璃上，给大面板以“旧显示屏”的颗粒。
            if (UiKitTextures.Texture("grime-overlay") is { } grime)
                layers.Add(new TextureRect { Name = "Grime", Texture = grime, StretchMode = TextureRect.StretchModeEnum.Tile,
                    ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, MouseFilter = MouseFilterEnum.Ignore, Modulate = new Color(1, 1, 1, 0.2f) });
            if (UiKitTextures.Texture("scanlines") is { } scan)
                layers.Add(new TextureRect { Name = "Scan", Texture = scan, StretchMode = TextureRect.StretchModeEnum.Tile,
                    ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, MouseFilter = MouseFilterEnum.Ignore, Modulate = new Color(1, 1, 1, 0.24f) });
            marks &= ~(FrameMarks.Border | FrameMarks.TopLight | FrameMarks.Brackets);
        }
        var decor = new FrameDecor { Marks = marks, Accent = accent, HighContrast = theme.HighContrast };
        frame.Assemble([.. layers], decor, padH, padV);
        if (steel && UiKitTextures.Box(marks.HasFlag(FrameMarks.SteelHeavy) ? "panel-frame-raised" : "panel-frame", 1f, false) is { } box)
        {
            var bezel = new Panel { Name = "Bezel", MouseFilter = MouseFilterEnum.Ignore };
            bezel.AddThemeStyleboxOverride("panel", box);
            // 加厚框：顶部唇边 34px、其余 16px；普通框 13px。外扩 outset 后剩余的部分压进面板。
            var heavy = marks.HasFlag(FrameMarks.SteelHeavy);
            var outset = heavy ? 9f : 7f;
            var inset = heavy ? new Vector4(16 - outset, 34 - outset, 16 - outset, 16 - outset) : new Vector4(13 - outset, 13 - outset, 13 - outset, 13 - outset);
            frame.AddBezel(bezel, outset, inset);
        }
        return frame;
    }

    /// <summary>运行中切换底板色调（例如选中态或紧急态）。</summary>
    public void SetTone(IUiTheme theme, GlassTone tone)
    {
        Backdrop.AddThemeStyleboxOverride("panel", theme.Glass(tone));
        Decor.Accent = tone == GlassTone.Urgent ? UiTokens.Critical : UiTokens.Sodium;
        Decor.Marks = tone is GlassTone.Accent or GlassTone.Urgent ? Decor.Marks | FrameMarks.AccentTick : Decor.Marks & ~FrameMarks.AccentTick;
    }
}

public enum PaperSeal { None, Evaluation, Agreement, Archive }

/// <summary>纸面：投影 + 纤维纸底 + 墨线内框 + 可选朱印。</summary>
public sealed partial class PaperFrame : LayeredFrame
{
    public static PaperFrame Create(IUiTheme theme, bool creased, PaperSeal seal, int padH, int padV, bool elevated = true)
    {
        var frame = new PaperFrame { MouseFilter = MouseFilterEnum.Stop, Theme = theme.PaperTheme };
        var shadow = new Panel { Name = "Shadow", MouseFilter = MouseFilterEnum.Ignore };
        var shadowBox = new StyleBoxFlat
        {
            BgColor = new Color(0, 0, 0, 0),
            ShadowColor = new Color(0, 0, 0, elevated ? 0.5f : 0.3f),
            ShadowSize = elevated ? 26 : 8,
            ShadowOffset = new Vector2(0, elevated ? 10 : 3),
        };
        shadow.AddThemeStyleboxOverride("panel", shadowBox);
        var backdrop = new Panel { Name = "Paper", MouseFilter = MouseFilterEnum.Ignore };
        backdrop.AddThemeStyleboxOverride("panel", theme.Paper());
        if (theme.PaperMaterial(creased) is { } material) backdrop.Material = material;
        var sealTexture = seal switch
        {
            PaperSeal.Evaluation => GD.Load<Texture2D>("res://Assets/ui/seals/evaluation.svg"),
            PaperSeal.Agreement => GD.Load<Texture2D>("res://Assets/ui/seals/agreement.svg"),
            PaperSeal.Archive => GD.Load<Texture2D>("res://Assets/ui/seals/archive.svg"),
            _ => null,
        };
        var decor = new FrameDecor { Paper = true, SealTexture = sealTexture };
        frame.Assemble([shadow, backdrop], decor, padH, padV);
        return frame;
    }
}

/// <summary>面板装饰层：清晰的描边、上沿冷光、四角工程角标、琥珀刻记、左色条与寿命线；纸面时画墨线内框与朱印。</summary>
public sealed partial class FrameDecor : Control
{
    private FrameMarks _marks = FrameMarks.Standard;
    private Color _accent = UiTokens.Sodium;
    private float _progress = -1f;

    public FrameDecor()
    {
        MouseFilter = MouseFilterEnum.Ignore;
    }

    public FrameMarks Marks
    {
        get => _marks;
        set
        {
            _marks = value;
            QueueRedraw();
        }
    }

    public Color Accent
    {
        get => _accent;
        set
        {
            _accent = value;
            QueueRedraw();
        }
    }

    /// <summary>底边寿命线（0..1）；小于 0 时不画。</summary>
    public float Progress
    {
        get => _progress;
        set
        {
            _progress = value;
            QueueRedraw();
        }
    }

    public bool HighContrast { get; set; }

    public bool Paper { get; set; }

    public Texture2D? SealTexture { get; set; }

    public override void _Draw()
    {
        var w = Size.X;
        var h = Size.Y;
        if (w < 2 || h < 2) return;
        if (Paper)
        {
            DrawPaper(w, h);
            return;
        }
        if (_marks.HasFlag(FrameMarks.Border))
            DrawRect(new Rect2(0.5f, 0.5f, w - 1, h - 1), HighContrast ? UiTokens.HairlineStrong with { A = 0.6f } : UiTokens.Hairline, false, 1f);
        if (_marks.HasFlag(FrameMarks.TopLight))
            DrawLine(new Vector2(1, 0.5f), new Vector2(w - 1, 0.5f), UiTokens.TopLight, 1f);
        if (_marks.HasFlag(FrameMarks.Brackets))
        {
            var arm = Mathf.Min(12f, Mathf.Min(w, h) / 4f);
            var c = UiTokens.Bracket;
            const float t = 1.5f;
            DrawCorner(new Vector2(0, 0), new Vector2(1, 1), arm, c, t);
            DrawCorner(new Vector2(w, 0), new Vector2(-1, 1), arm, c, t);
            DrawCorner(new Vector2(0, h), new Vector2(1, -1), arm, c, t);
            DrawCorner(new Vector2(w, h), new Vector2(-1, -1), arm, c, t);
        }
        if (_marks.HasFlag(FrameMarks.AccentTick))
            DrawRect(new Rect2(0, 0, Mathf.Min(36f, w * 0.3f), 2f), _accent);
        if (_marks.HasFlag(FrameMarks.LeftBar))
            DrawRect(new Rect2(0, 0, 3f, h), _accent);
        if (_progress >= 0f)
            DrawRect(new Rect2(0, h - 2f, w * Mathf.Clamp(_progress, 0f, 1f), 2f), _accent with { A = 0.55f });
    }

    private void DrawCorner(Vector2 corner, Vector2 dir, float arm, Color color, float thickness)
    {
        var inset = corner + (dir * (thickness * 0.5f));
        DrawLine(inset, inset + new Vector2(dir.X * arm, 0), color, thickness);
        DrawLine(inset, inset + new Vector2(0, dir.Y * arm), color, thickness);
    }

    private void DrawPaper(float w, float h)
    {
        DrawRect(new Rect2(0.5f, 0.5f, w - 1, h - 1), UiTokens.PaperShade, false, 1f);
        // 墨线内框：一粗一细的双线，像公文的版心框。
        DrawRect(new Rect2(8.5f, 8.5f, w - 17, h - 17), UiTokens.InkRule, false, 1f);
        if (SealTexture is not { } texture) return;
        var center = new Vector2(w - 54f, 50f);
        DrawSetTransform(center, -0.14f, Vector2.One);
        var seal = UiTokens.Seal with { A = 0.82f };
        DrawTextureRect(texture, new Rect2(-32f, -32f, 64f, 64f), false, seal);
        DrawSetTransform(Vector2.Zero, 0, Vector2.One);
    }
}

public enum StatusLevel { Stable, Strained, Critical, Neutral }

/// <summary>状态形状：稳定=实心圆、紧张=半环加芯、危急=三角警示、中性=空心圆；颜色之外以形状区分，保证色盲可读。</summary>
public sealed partial class StatusMark : Control
{
    private StatusLevel _level;
    private Color _tint = UiTokens.Stable;

    public StatusMark()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        SizeFlagsVertical = SizeFlags.ShrinkCenter;
    }

    public static StatusMark Create(StatusLevel level, Color tint, float size = 12f) => new()
    {
        Level = level,
        Tint = tint,
        CustomMinimumSize = new Vector2(size, size),
    };

    public StatusLevel Level
    {
        get => _level;
        set
        {
            _level = value;
            QueueRedraw();
        }
    }

    public Color Tint
    {
        get => _tint;
        set
        {
            _tint = value;
            QueueRedraw();
        }
    }

    public override void _Draw()
    {
        var center = Size / 2;
        var radius = (Mathf.Min(Size.X, Size.Y) / 2) - 1;
        switch (_level)
        {
            case StatusLevel.Stable:
                DrawCircle(center, radius, _tint, true, -1, true);
                break;
            case StatusLevel.Strained:
                DrawArc(center, radius - 0.8f, Mathf.Pi * 0.5f, Mathf.Pi * 1.5f, 24, _tint, 2f, true);
                DrawCircle(center, radius * 0.38f, _tint, true, -1, true);
                break;
            case StatusLevel.Critical:
                var triangle = new[] { center + new Vector2(0, -radius), center + new Vector2(radius, radius * 0.82f), center + new Vector2(-radius, radius * 0.82f) };
                DrawColoredPolygon(triangle, _tint);
                DrawLine(center + new Vector2(0, -radius * 0.3f), center + new Vector2(0, radius * 0.28f), new Color(0.1f, 0.05f, 0.04f), 1.6f);
                break;
            default:
                DrawArc(center, radius - 0.8f, 0, Mathf.Tau, 32, _tint, 1.6f, true);
                break;
        }
    }
}

/// <summary>发丝分隔线：水平或竖直的 1px 线，可带左侧缩进。</summary>
public sealed partial class Rule : Control
{
    public Rule()
    {
        MouseFilter = MouseFilterEnum.Ignore;
    }

    public Color Color { get; set; } = UiTokens.Hairline;

    public bool Vertical { get; set; }

    public static Rule Horizontal(Color? color = null) => new()
    {
        Color = color ?? UiTokens.Hairline,
        CustomMinimumSize = new Vector2(0, 1),
        SizeFlagsHorizontal = SizeFlags.ExpandFill,
        SizeFlagsVertical = SizeFlags.ShrinkCenter,
    };

    public static Rule Upright(float height, Color? color = null) => new()
    {
        Color = color ?? UiTokens.Hairline,
        Vertical = true,
        CustomMinimumSize = new Vector2(1, height),
        SizeFlagsVertical = SizeFlags.ShrinkCenter,
    };

    public override void _Draw()
    {
        if (Vertical) DrawLine(new Vector2(0.5f, 0), new Vector2(0.5f, Size.Y), Color, 1f);
        else DrawLine(new Vector2(0, Size.Y / 2f), new Vector2(Size.X, Size.Y / 2f), Color, 1f);
    }
}
