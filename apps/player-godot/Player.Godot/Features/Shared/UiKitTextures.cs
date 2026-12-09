/*
 * 核心职责：废土质感界面套件的加载器——读取 Assets/ui/kit/ui-kit.json（九宫格边距、内容边距、拉伸方式），
 *          按需创建并缓存 StyleBoxTexture、平铺贴图与精灵，供主题与面板框架使用。
 * 交互契约：Box(id, scale) 返回带九宫格与内容边距（按字号倍率缩放）的 StyleBoxTexture；Texture(id) 返回原始贴图；
 *          套件缺失时 Available 为 false，调用方回退到纯色 StyleBoxFlat。
 * 约束与禁忌：只读取 res://Assets/ui/kit 下由 ArtSource/ui/build_ui_kit.py 生成的贴图；不修改贴图内容。
 */
using System;
using System.Collections.Generic;
using System.Text.Json;
using Godot;

namespace WorldPrism.Player.Godot.Features.Shared;

public static class UiKitTextures
{
    private const string Root = "res://Assets/ui/kit/";
    private static readonly Dictionary<string, JsonElement> Specs = new(StringComparer.Ordinal);
    private static readonly Dictionary<string, Texture2D?> Textures = new(StringComparer.Ordinal);
    private static bool _loaded;

    public static bool Available
    {
        get
        {
            Load();
            return Specs.Count > 0;
        }
    }

    private static void Load()
    {
        if (_loaded) return;
        _loaded = true;
        var json = FileAccess.GetFileAsString(Root + "ui-kit.json");
        if (string.IsNullOrEmpty(json)) return;
        using var document = JsonDocument.Parse(json);
        foreach (var texture in document.RootElement.GetProperty("textures").EnumerateArray())
            Specs[texture.GetProperty("id").GetString()!] = texture.Clone();
    }

    public static Texture2D? Texture(string id)
    {
        Load();
        if (Textures.TryGetValue(id, out var cached)) return cached;
        var texture = Specs.TryGetValue(id, out var spec) && ResourceLoader.Exists(Root + spec.GetProperty("file").GetString())
            ? GD.Load<Texture2D>(Root + spec.GetProperty("file").GetString())
            : null;
        Textures[id] = texture;
        return texture;
    }

    public static void ClearCache()
    {
        foreach (var texture in Textures.Values) texture?.Dispose();
        Textures.Clear();
        Specs.Clear();
        _loaded = false;
    }

    /// <summary>九宫格样式：边距取自规格；contentScale 用于字号偏好；drawCenter=false 时中心透明（玻璃底由下层绘制）。</summary>
    public static StyleBoxTexture? Box(string id, float contentScale = 1f, bool? drawCenter = null, float extraPadH = 0f, float extraPadV = 0f)
    {
        if (Texture(id) is not { } texture || !Specs.TryGetValue(id, out var spec)) return null;
        var box = new StyleBoxTexture { Texture = texture };
        if (spec.TryGetProperty("sliceMargins", out var slice) && slice.ValueKind == JsonValueKind.Object)
        {
            box.TextureMarginLeft = slice.GetProperty("left").GetSingle();
            box.TextureMarginTop = slice.GetProperty("top").GetSingle();
            box.TextureMarginRight = slice.GetProperty("right").GetSingle();
            box.TextureMarginBottom = slice.GetProperty("bottom").GetSingle();
        }
        if (spec.TryGetProperty("contentMargins", out var content) && content.ValueKind == JsonValueKind.Object)
        {
            box.ContentMarginLeft = (content.GetProperty("left").GetSingle() * contentScale) + extraPadH;
            box.ContentMarginRight = (content.GetProperty("right").GetSingle() * contentScale) + extraPadH;
            box.ContentMarginTop = (content.GetProperty("top").GetSingle() * contentScale) + extraPadV;
            box.ContentMarginBottom = (content.GetProperty("bottom").GetSingle() * contentScale) + extraPadV;
        }
        if (spec.TryGetProperty("axisStretch", out var stretch) && stretch.ValueKind == JsonValueKind.Object)
        {
            box.AxisStretchHorizontal = Stretch(stretch, "horizontal");
            box.AxisStretchVertical = Stretch(stretch, "vertical");
        }
        box.DrawCenter = drawCenter ?? (!spec.TryGetProperty("drawCenter", out var center) || center.ValueKind != JsonValueKind.False);
        return box;
    }

    private static StyleBoxTexture.AxisStretchMode Stretch(JsonElement stretch, string axis) =>
        stretch.TryGetProperty(axis, out var mode) && mode.GetString() is { } value
            ? value switch
            {
                "tile" => StyleBoxTexture.AxisStretchMode.Tile,
                "tile_fit" or "tile-fit" => StyleBoxTexture.AxisStretchMode.TileFit,
                _ => StyleBoxTexture.AxisStretchMode.Stretch,
            }
            : StyleBoxTexture.AxisStretchMode.Stretch;
}
