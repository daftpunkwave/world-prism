/*
 * 核心职责：矢量界面图标集——按设计规范以 24×24 网格、1.6px 描边、圆角端点与接头的 SVG 源定义，运行时栅格化为白色贴图，
 *          颜色由调用方经 modulate 或按钮的 icon_*_color 主题色给出（等价 currentColor）；只有状态点使用实心。
 * 交互契约：UiIcons.Texture 按“字形 + 像素尺寸”缓存贴图（以 2 倍分辨率栅格化，在 4K 拉伸下仍清晰）；UiIcons.View 返回可放进容器的 TextureRect。
 * 约束与禁忌：图标不单独承载状态含义——表达状态的地方仍须配文字；不读取任何外部贴图资源。
 */
using System;
using System.Collections.Generic;
using Godot;

namespace WorldPrism.Player.Godot.Features.Shared;

public enum IconGlyph
{
    None,
    Pause, Play, PlayCircle, Save, Settings, Close, Exit, ArrowRight,
    People, Person, Site, Tasks, Agreement, Evidence, Inbox,
    Send, Propose, Locate, Dispatch, Plus, Broadcast, Water, Clock, Bell, Warning, Check,
    ChevronRight, ChevronDown, ChevronUp, Team, Signal, Server, Key, Seal, Info, Restore, History, Grid, Build, ChevronLeft, Layers,
    WeatherClear, WeatherCloud, WeatherSnow, WeatherBlizzard, WeatherFog, Trash, Move, Coins,
}

public static class CharacterArt
{
    private static readonly Dictionary<string, string> ModelIds = new(StringComparer.Ordinal)
    {
        ["npc-wenzhao"] = "wenzhao",
        ["npc-yinuo"] = "yinuo",
        ["npc-wenyuan"] = "wenyuan",
        ["npc-taoan"] = "taoan",
        ["npc-muzhi"] = "muzhi",
        ["npc-luchen"] = "luchen",
        ["npc-ahe"] = "ahe",
        ["npc-qilu"] = "qilu",
        ["human-independent"] = "cenyan",
        ["human-earth-alliance"] = "linwu",
        ["human-pacifist"] = "tangzhen",
        ["human-alien-accord"] = "qiaoshu",
        ["species-fauna"] = "zhuifeng",
        ["species-flora"] = "qingzhi",
        ["species-extraterrestrial"] = "luo",
    };

    public static string? ModelId(string agentId) => ModelIds.GetValueOrDefault(agentId);

    public static Texture2D? Texture(string agentId) =>
        ModelId(agentId) is { } id ? GD.Load<Texture2D>($"res://Assets/ui/portraits/{id}.png") : null;

    public static Control Portrait(string agentId, Color tint, float size, bool selected = false)
    {
        var frame = new PanelContainer
        {
            Name = "CharacterPortrait",
            CustomMinimumSize = new Vector2(size, size),
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        var plate = new StyleBoxFlat
        {
            BgColor = new Color(0.075f, 0.095f, 0.105f).Lerp(tint, 0.12f),
            BorderColor = selected ? UiTokens.Sodium : tint with { A = 0.65f },
            ContentMarginLeft = 2,
            ContentMarginTop = 2,
            ContentMarginRight = 2,
            ContentMarginBottom = 2,
            AntiAliasing = true,
        };
        plate.SetBorderWidthAll(selected ? 2 : 1);
        plate.SetCornerRadiusAll(3);
        frame.AddThemeStyleboxOverride("panel", plate);
        var art = Texture(agentId) is { } texture
            ? UiIcons.View(texture, size - 4, Colors.White)
            : UiIcons.View(IconGlyph.Person, size * 0.55f, UiTokens.TextSecondary);
        frame.AddChild(art);
        return frame;
    }
}

public static class UiIcons
{
    private static readonly Dictionary<(IconGlyph, int), Texture2D> Cache = new();

    /// <summary>
    /// 取图标贴图：logicalSize 为 1080p 下的显示尺寸。默认以 2 倍栅格化（按钮用 icon_max_width 缩回逻辑尺寸）；
    /// 主题图标（下拉箭头等按贴图原尺寸绘制）传 oversample = 1。
    /// </summary>
    public static Texture2D? Texture(IconGlyph glyph, int logicalSize, float oversample = 2f)
    {
        if (glyph == IconGlyph.None) return null;
        var pixels = Mathf.Max(8, Mathf.RoundToInt(logicalSize * oversample));
        if (Cache.TryGetValue((glyph, pixels), out var cached)) return cached;
        using var source = new Image();
        var svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#ffffff\" "
            + "stroke-width=\"1.6\" stroke-linecap=\"round\" stroke-linejoin=\"round\">" + Body(glyph) + "</svg>";
        if (source.LoadSvgFromString(svg, pixels / 24f) != Error.Ok) return null;
        using var forged = oversample >= 2f ? Forge(source) : null;
        var image = forged ?? source;
        image.GenerateMipmaps();
        var texture = ImageTexture.CreateFromImage(image);
        Cache[(glyph, pixels)] = texture;
        return texture;
    }

    public static void ClearCache()
    {
        foreach (var texture in Cache.Values) texture.Dispose();
        Cache.Clear();
    }

    /// <summary>
    /// “锻造”图标质感：在白色字形上叠加左上受光的斜面明暗与顶部金属光泽、柔和的同色辉光与右下方投影。
    /// 结果保持中性灰白（投影为黑），因此 modulate 着色后仍是琥珀/冷青的发光金属字形，投影保持暗色。
    /// </summary>
    private static Image Forge(Image source)
    {
        var w = source.GetWidth();
        var h = source.GetHeight();
        var alpha = new float[w * h];
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++) alpha[(y * w) + x] = source.GetPixel(x, y).A;
        var radius = Mathf.Max(1, w / 18);
        var halo = Blur(Blur(alpha, w, h, radius), w, h, radius);
        var offset = Mathf.Max(1, w / 24);
        float A(int x, int y) => x < 0 || y < 0 || x >= w || y >= h ? 0f : alpha[(y * w) + x];
        var output = Image.CreateEmpty(w, h, false, Image.Format.Rgba8);
        for (var y = 0; y < h; y++)
        {
            for (var x = 0; x < w; x++)
            {
                var a = alpha[(y * w) + x];
                var bevel = (A(x + 1, y) - A(x - 1, y) + A(x, y + 1) - A(x, y - 1)) * 0.5f;
                var sheen = 0.1f * (1f - ((float)y / h));
                var tone = Mathf.Clamp(0.8f + (0.5f * bevel) + sheen, 0.38f, 1f);
                var shadow = A(x - offset, y - offset) * 0.55f;
                var glow = halo[(y * w) + x] * 0.42f;
                // 自下而上按 “投影 → 辉光 → 字形” 做直通 alpha 的叠加。
                var color = new Color(0f, 0f, 0f, shadow);
                color = Over(color, new Color(1f, 1f, 1f, glow));
                color = Over(color, new Color(tone, tone, tone, a));
                output.SetPixel(x, y, color);
            }
        }
        return output;
    }

    private static Color Over(Color under, Color over)
    {
        var a = over.A + (under.A * (1f - over.A));
        if (a <= 0.0001f) return new Color(0, 0, 0, 0);
        var r = ((over.R * over.A) + (under.R * under.A * (1f - over.A))) / a;
        var g = ((over.G * over.A) + (under.G * under.A * (1f - over.A))) / a;
        var b = ((over.B * over.A) + (under.B * under.A * (1f - over.A))) / a;
        return new Color(r, g, b, a);
    }

    private static float[] Blur(float[] values, int w, int h, int radius)
    {
        var horizontal = new float[w * h];
        var output = new float[w * h];
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++)
            {
                var sum = 0f;
                for (var k = -radius; k <= radius; k++) sum += values[(y * w) + Mathf.Clamp(x + k, 0, w - 1)];
                horizontal[(y * w) + x] = sum / ((radius * 2) + 1);
            }
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++)
            {
                var sum = 0f;
                for (var k = -radius; k <= radius; k++) sum += horizontal[(Mathf.Clamp(y + k, 0, h - 1) * w) + x];
                output[(y * w) + x] = sum / ((radius * 2) + 1);
            }
        return output;
    }

    /// <summary>独立图标视图：固定逻辑尺寸、按比例居中、用 SelfModulate 着色。</summary>
    public static TextureRect View(IconGlyph glyph, float logicalSize, Color tint) =>
        View(Texture(glyph, Mathf.RoundToInt(logicalSize)), logicalSize, tint);

    public static TextureRect View(Texture2D? texture, float logicalSize, Color tint) => new()
    {
        Texture = texture,
        ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
        StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
        CustomMinimumSize = new Vector2(logicalSize, logicalSize),
        SelfModulate = tint,
        MouseFilter = Control.MouseFilterEnum.Ignore,
        SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter,
        TextureFilter = CanvasItem.TextureFilterEnum.LinearWithMipmaps,
    };

    private static string Body(IconGlyph glyph) => glyph switch
    {
        IconGlyph.Pause => "<path d=\"M9 6v12M15 6v12\" stroke-width=\"2.4\"/>",
        IconGlyph.Play => "<path d=\"M8 5.5L19 12L8 18.5Z\" fill=\"#ffffff\"/>",
        IconGlyph.PlayCircle => "<circle cx=\"12\" cy=\"12\" r=\"8.5\"/><path d=\"M10.2 8.6L15.4 12l-5.2 3.4z\" fill=\"#ffffff\"/>",
        IconGlyph.Save => "<path d=\"M4 4h12.5L20 7.5V20H4Z\"/><path d=\"M8 4v5h7V4\"/><path d=\"M7.5 20v-6h9v6\"/>",
        IconGlyph.Settings => "<circle cx=\"12\" cy=\"12\" r=\"3\"/><circle cx=\"12\" cy=\"12\" r=\"6.5\"/>"
            + "<path d=\"M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1\" stroke-width=\"2\"/>",
        IconGlyph.Close => "<path d=\"M6.5 6.5l11 11M17.5 6.5l-11 11\"/>",
        IconGlyph.Exit => "<path d=\"M13 4H5v16h8\"/><path d=\"M10 12h10M16.5 8.5L20 12l-3.5 3.5\"/>",
        IconGlyph.ArrowRight => "<path d=\"M4 12h16M14 6l6 6-6 6\"/>",
        IconGlyph.People => "<circle cx=\"9.5\" cy=\"8.5\" r=\"3.2\"/><path d=\"M3.5 19.5c0-3.6 2.7-6 6-6s6 2.4 6 6\"/>"
            + "<path d=\"M15.5 5.6a2.9 2.9 0 0 1 0 5.8\"/><path d=\"M17.6 14c1.9.6 2.9 2.5 2.9 5\"/>",
        IconGlyph.Person => "<circle cx=\"12\" cy=\"8\" r=\"3.6\"/><path d=\"M4.5 20.5c0-4.1 3.4-7 7.5-7s7.5 2.9 7.5 7\"/>",
        IconGlyph.Site => "<path d=\"M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z\"/><circle cx=\"12\" cy=\"10\" r=\"2.2\"/>",
        IconGlyph.Tasks => "<path d=\"M6 21V4\"/><path d=\"M6 5h12l-3 4 3 4H6\"/>",
        IconGlyph.Agreement => "<path d=\"M5.5 3h9l4 4v14h-13z\"/><path d=\"M9 9.5h6M9 13h4\"/><circle cx=\"14.2\" cy=\"17\" r=\"2.1\"/>",
        IconGlyph.Evidence => "<circle cx=\"10.5\" cy=\"10.5\" r=\"6\"/><path d=\"M15 15l5 5\" stroke-width=\"2.2\"/>",
        IconGlyph.Inbox => "<rect x=\"3.5\" y=\"6\" width=\"17\" height=\"12\" rx=\"1\"/><path d=\"M3.8 6.6L12 13l8.2-6.4\"/>",
        IconGlyph.Send => "<path d=\"M21 3L3 10.5l8 2.5 2.5 8z\"/><path d=\"M11 13L21 3\"/>",
        IconGlyph.Propose => "<path d=\"M14.5 4.5l5 5L9 20H4v-5z\"/><path d=\"M12 7l5 5\"/>",
        IconGlyph.Locate => "<circle cx=\"12\" cy=\"12\" r=\"6.5\"/><path d=\"M12 2.5V6M12 18v3.5M2.5 12H6M18 12h3.5\"/>"
            + "<circle cx=\"12\" cy=\"12\" r=\"1.4\" fill=\"#ffffff\" stroke=\"none\"/>",
        IconGlyph.Dispatch => "<path d=\"M4 18.5L9.5 13l4 3L20 8.5\"/><path d=\"M15 8.5h5v5\"/>",
        IconGlyph.Plus => "<path d=\"M12 5v14M5 12h14\"/>",
        IconGlyph.Broadcast => "<circle cx=\"12\" cy=\"12\" r=\"1.8\" fill=\"#ffffff\" stroke=\"none\"/>"
            + "<path d=\"M8.1 8.1a5.5 5.5 0 0 0 0 7.8M15.9 8.1a5.5 5.5 0 0 1 0 7.8M5.3 5.3a9.5 9.5 0 0 0 0 13.4M18.7 5.3a9.5 9.5 0 0 1 0 13.4\"/>",
        IconGlyph.Water => "<path d=\"M12 3s6 6.6 6 11a6 6 0 0 1-12 0c0-4.4 6-11 6-11z\"/>",
        IconGlyph.Clock => "<circle cx=\"12\" cy=\"12\" r=\"8.5\"/><path d=\"M12 7v5l3.5 2\"/>",
        IconGlyph.Bell => "<path d=\"M6 16v-5a6 6 0 0 1 12 0v5\"/><path d=\"M4 17h16\"/><path d=\"M10 19.5a2 2 0 0 0 4 0\"/>",
        IconGlyph.Warning => "<path d=\"M12 3.5l9.5 16.5h-19z\"/><path d=\"M12 9.5V14\"/><circle cx=\"12\" cy=\"17\" r=\"1.1\" fill=\"#ffffff\" stroke=\"none\"/>",
        IconGlyph.Check => "<path d=\"M5 12.5l5 5L19 7\"/>",
        IconGlyph.ChevronRight => "<path d=\"M9.5 5.5L16 12l-6.5 6.5\"/>",
        IconGlyph.ChevronLeft => "<path d=\"M14.5 5.5L8 12l6.5 6.5\"/>",
        IconGlyph.WeatherClear => "<circle cx=\"12\" cy=\"12\" r=\"4\"/><path d=\"M12 3v2.2M12 18.8V21M3 12h2.2M18.8 12H21M5.6 5.6l1.6 1.6M16.8 16.8l1.6 1.6M5.6 18.4l1.6-1.6M16.8 7.2l1.6-1.6\"/>",
        IconGlyph.WeatherCloud => "<path d=\"M7 18h10.5a4 4 0 0 0 .4-8 6 6 0 0 0-11.5 1.6A3.3 3.3 0 0 0 7 18z\"/>",
        IconGlyph.WeatherSnow => "<path d=\"M7 14.5h10.5a3.6 3.6 0 0 0 .3-7.2 5.4 5.4 0 0 0-10.4 1.4A2.9 2.9 0 0 0 7 14.5z\"/><path d=\"M8.5 18v.01M12 19.5v.01M15.5 18v.01\" stroke-width=\"2.4\"/>",
        IconGlyph.WeatherBlizzard => "<path d=\"M3.5 8.5h11a2.5 2.5 0 1 0-2.5-2.5\"/><path d=\"M3.5 12.5h15a2.5 2.5 0 1 1-2.5 2.5\"/><path d=\"M3.5 16.5h7\"/><path d=\"M6 20v.01M14 20.5v.01\" stroke-width=\"2.4\"/>",
        IconGlyph.WeatherFog => "<path d=\"M4 8h16M6 12h12M4 16h16M8 20h8\"/>",
        IconGlyph.Trash => "<path d=\"M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13\"/><path d=\"M10.5 10.5v6M13.5 10.5v6\"/>",
        IconGlyph.Move => "<path d=\"M12 3v18M3 12h18\"/><path d=\"M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3\"/>",
        IconGlyph.Coins => "<ellipse cx=\"12\" cy=\"7\" rx=\"6.5\" ry=\"2.8\"/><path d=\"M5.5 7v5c0 1.5 2.9 2.8 6.5 2.8s6.5-1.3 6.5-2.8V7\"/><path d=\"M5.5 12v5c0 1.5 2.9 2.8 6.5 2.8s6.5-1.3 6.5-2.8v-5\"/>",
        IconGlyph.Layers => "<path d=\"M12 3.5l8.5 4.5L12 12.5 3.5 8z\"/><path d=\"M3.5 12L12 16.5 20.5 12\"/><path d=\"M3.5 16L12 20.5 20.5 16\"/>",
        IconGlyph.ChevronDown => "<path d=\"M5.5 9.5L12 16l6.5-6.5\"/>",
        IconGlyph.ChevronUp => "<path d=\"M5.5 14.5L12 8l6.5 6.5\"/>",
        IconGlyph.Team => "<path d=\"M12 3l7.5 3-1 8L12 21l-6.5-7-1-8z\"/>",
        IconGlyph.Signal => "<path d=\"M6 18v-3M12 18v-7.5M18 18V5.5\" stroke-width=\"2.2\"/>",
        IconGlyph.Server => "<rect x=\"4\" y=\"4.5\" width=\"16\" height=\"6\" rx=\"1\"/><rect x=\"4\" y=\"13.5\" width=\"16\" height=\"6\" rx=\"1\"/>"
            + "<circle cx=\"7.5\" cy=\"7.5\" r=\"1\" fill=\"#ffffff\" stroke=\"none\"/><circle cx=\"7.5\" cy=\"16.5\" r=\"1\" fill=\"#ffffff\" stroke=\"none\"/>",
        IconGlyph.Key => "<circle cx=\"8\" cy=\"12\" r=\"4\"/><path d=\"M12 12h9v3.5M17.5 12v3\"/>",
        IconGlyph.Seal => "<circle cx=\"12\" cy=\"12\" r=\"8.5\"/><circle cx=\"12\" cy=\"12\" r=\"6\"/>",
        IconGlyph.Info => "<circle cx=\"12\" cy=\"12\" r=\"8.5\"/><path d=\"M12 11v5.5\"/><circle cx=\"12\" cy=\"7.8\" r=\"1.1\" fill=\"#ffffff\" stroke=\"none\"/>",
        IconGlyph.Restore => "<path d=\"M4.5 12a7.5 7.5 0 1 0 2.2-5.3\"/><path d=\"M4.5 4.5v4.2h4.2\"/>",
        IconGlyph.History => "<path d=\"M12 19V5M6.5 10.5L12 5l5.5 5.5\"/>",
        IconGlyph.Grid => "<rect x=\"3.5\" y=\"3.5\" width=\"17\" height=\"17\" rx=\"1\"/><path d=\"M3.5 9.2h17M3.5 14.8h17M9.2 3.5v17M14.8 3.5v17\"/>",
        IconGlyph.Build => "<path d=\"M4 20h16M6 20V10l6-5 6 5v10\"/><path d=\"M10 20v-5h4v5\"/>",
        _ => string.Empty,
    };
}
