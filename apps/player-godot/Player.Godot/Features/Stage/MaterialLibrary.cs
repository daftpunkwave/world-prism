/*
 * 核心职责：材质库——把 GLB 中的规范材质名（mat.*）按绑定表解析为共享的 GH 着色器材质，并提供地形、道路、水体与植被材质。
 * 交互契约：绑定表为 res://Assets/materials/material-bindings.json（surface 指向材质库贴图集 <assetId>_<BC|N|R|AO|M>_<res>.png，
 *          tint/uvMeters/metallic/role 为参数）；同名材质只创建一次并在所有实例间共享，降低 draw call 与显存。
 * 约束与禁忌：未登记的材质（第三方 CC0 道具自带材质）保持原样；不在运行时生成或修改贴图像素。
 */
using System;
using System.Collections.Generic;
using System.Text.Json;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;

namespace WorldPrism.Player.Godot.Features.Stage;

public sealed class MaterialLibrary
{
    private const string BindingsPath = "res://Assets/materials/material-bindings.json";
    private const string SurfaceMapPath = "res://Assets/environments/grayharbor/surface-map.png";
    private const string SurfaceFormPath = "res://Assets/environments/grayharbor/surface-map-b.png";
    private const string TextureRoot = "res://Assets/materials/textures/";
    private readonly Dictionary<string, Material> _cache = new(StringComparer.Ordinal);
    private readonly Dictionary<string, Texture2D?> _textures = new(StringComparer.Ordinal);
    private readonly Dictionary<string, JsonElement> _bindings = new(StringComparer.Ordinal);
    private readonly Shader _standard;
    private readonly NoiseTexture2D _grimeNoise;

    public MaterialLibrary()
    {
        _standard = GD.Load<Shader>("res://Assets/materials/shaders/gh_standard_opaque.gdshader");
        _grimeNoise = MakeNoise(512, 0.012f, 4, 11);
        var json = FileAccess.GetFileAsString(BindingsPath);
        if (!string.IsNullOrEmpty(json))
        {
            using var document = JsonDocument.Parse(json);
            foreach (var property in document.RootElement.GetProperty("materials").EnumerateObject())
                _bindings[property.Name] = property.Value.Clone();
        }
        Noise = _grimeNoise;
    }

    public NoiseTexture2D Noise { get; }

    public int SharedMaterialCount => _cache.Count;

    /// <summary>返回登记材质的共享实例；未登记返回 null，调用方保留源材质。hasMask 为 false 时取忽略顶点色的变体。</summary>
    public Material? Resolve(string materialName, bool hasMask = true)
    {
        if (IsVegetation(materialName)) return ResolveVegetation(materialName);
        var key = hasMask ? materialName : materialName + "#nomask";
        if (_cache.TryGetValue(key, out var cached)) return cached;
        if (!_bindings.TryGetValue(materialName, out var binding)) return null;
        // 模型里自带的水面（根庭幼体池、温泉台地）：绑定 shader=water，用不结冰的暖水材质。
        if (binding.TryGetProperty("shader", out var shader) && shader.GetString() == "water") return WarmWater();
        var material = BuildStandard(materialName, binding);
        material.SetShaderParameter("use_mask", hasMask);
        _cache[key] = material;
        return material;
    }

    public static bool IsVegetation(string materialName) =>
        materialName.StartsWith("mat.env.orchard.tree", StringComparison.Ordinal) || materialName.StartsWith("mat.env.conifer", StringComparison.Ordinal)
        || materialName.StartsWith("mat.env.warmvale.plant", StringComparison.Ordinal);

    public Material Terrain()
    {
        return Cached("terrain", () =>
        {
            var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_terrain_blend.gdshader") };
            material.SetTexture("rock_albedo", Texture("env.grayharbor.rock", "BC", "2k"));
            material.SetTexture("rock_normal", Texture("env.grayharbor.rock", "N", "2k"));
            material.SetTexture("rock_rough", Texture("env.grayharbor.rock", "R", "2k"));
            material.SetTexture("ground_albedo", Texture("env.grayharbor.ground-moss", "BC", "2k"));
            material.SetTexture("ground_normal", Texture("env.grayharbor.ground-moss", "N", "2k"));
            material.SetTexture("ground_rough", Texture("env.grayharbor.ground-moss", "R", "2k"));
            material.SetTexture("mud_albedo", Texture("env.grayharbor.mud", "BC", "1k"));
            material.SetTexture("mud_normal", Texture("env.grayharbor.mud", "N", "1k"));
            material.SetTexture("gravel_albedo", Texture("env.grayharbor.gravel", "BC", "1k"));
            material.SetTexture("gravel_normal", Texture("env.grayharbor.gravel", "N", "1k"));
            material.SetTexture("snow_albedo", Texture("env.grayharbor.snow", "BC", "2k"));
            material.SetTexture("snow_normal", Texture("env.grayharbor.snow", "N", "2k"));
            material.SetTexture("sand_albedo", Texture("env.grayharbor.sand", "BC", "1k"));
            material.SetTexture("sand_normal", Texture("env.grayharbor.sand", "N", "1k"));
            material.SetTexture("scree_albedo", Texture("env.grayharbor.scree", "BC", "1k"));
            material.SetTexture("scree_normal", Texture("env.grayharbor.scree", "N", "1k"));
            material.SetTexture("tundra_albedo", Texture("env.grayharbor.tundra", "BC", "1k"));
            material.SetTexture("tundra_normal", Texture("env.grayharbor.tundra", "N", "1k"));
            // 地表分区图（沙 / 碎石 / 冻原 / 风蚀）：由 ArtSource/blender/world_surface.py 生成，覆盖主图 3.0 × 2.6 公里。
            if (ResourceLoader.Exists(SurfaceMapPath)) material.SetShaderParameter("surface_map", GD.Load<Texture2D>(SurfaceMapPath));
            if (ResourceLoader.Exists(SurfaceFormPath)) material.SetShaderParameter("surface_map_b", GD.Load<Texture2D>(SurfaceFormPath));
            material.SetShaderParameter("macro_noise", MakeNoise(1024, 0.006f, 5, 2964));
            material.SetShaderParameter("macro_pack", PackedNoise(512, [4f, 8f, 14f, 40f], 2964));
            return material;
        });
    }

    public Material Road() => Cached("road", () =>
    {
        var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_road_overlay.gdshader") };
        material.SetTexture("gravel_albedo", Texture("env.grayharbor.gravel", "BC", "1k"));
        material.SetTexture("gravel_normal", Texture("env.grayharbor.gravel", "N", "1k"));
        material.SetTexture("mud_albedo", Texture("env.grayharbor.mud", "BC", "1k"));
        material.SetTexture("snow_albedo", Texture("env.grayharbor.snow", "BC", "2k"));
        material.SetShaderParameter("noise_texture", _grimeNoise);
        return material;
    });

    public Material Water(Vector2 flow, float iceBias) => Cached($"water:{flow}:{iceBias}", () =>
    {
        var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_water.gdshader") };
        material.SetShaderParameter("normal_a", NormalNoise(256, 0.03f, 101));
        material.SetShaderParameter("normal_b", NormalNoise(256, 0.05f, 202));
        material.SetTexture("ice_albedo", Texture("env.grayharbor.ice", "BC", "1k"));
        material.SetShaderParameter("flow", flow);
        material.SetShaderParameter("ice_bias", iceBias);
        material.RenderPriority = -1;
        return material;
    });

    /// <summary>暖水（根庭的环水、温泉与幼体池）：偏青绿、几乎不流动、永不结冰。</summary>
    public Material WarmWater() => Cached("water:warm", () =>
    {
        var material = (ShaderMaterial)((ShaderMaterial)Water(new Vector2(0.002f, 0.001f), -1f)).Duplicate();
        material.SetShaderParameter("shallow_color", new Color(0.2f, 0.33f, 0.27f));
        material.SetShaderParameter("deep_color", new Color(0.035f, 0.085f, 0.07f));
        material.SetShaderParameter("depth_fade", 2.2f);
        material.SetShaderParameter("foam_strength", 0.12f);
        return material;
    });

    public Material Horizon() => Cached("horizon", () =>
    {
        var material = new StandardMaterial3D
        {
            AlbedoColor = new Color(0.58f, 0.62f, 0.66f),
            AlbedoTexture = Texture("env.grayharbor.snow", "BC", "2k"),
            Uv1Triplanar = true,
            Uv1Scale = new Vector3(0.01f, 0.01f, 0.01f),
            Roughness = 0.9f,
        };
        return material;
    });

    /// <summary>植被：沿用源模型贴图，换为带风摆与积雪的着色器。</summary>
    public Material Foliage(BaseMaterial3D source, string key)
    {
        return Cached("foliage:" + key, () =>
        {
            var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_foliage.gdshader") };
            material.SetTexture("albedo_texture", source.AlbedoTexture);
            material.SetTexture("normal_texture", source.NormalTexture);
            material.SetTexture("roughness_texture", source.RoughnessTexture);
            material.SetShaderParameter("use_roughness_texture", source.RoughnessTexture is not null);
            material.SetShaderParameter("tint", source.AlbedoColor);
            material.SetTexture("snow_albedo", Texture("env.grayharbor.snow", "BC", "2k"));
            material.SetShaderParameter("alpha_cutoff", 0.45f);
            // 苔石多在暖谷地热区与果园：只在最平的顶面留一点霜，保留苔的绿色。
            if (key.Contains("rock-moss", StringComparison.Ordinal)) material.SetShaderParameter("snow_bias", -0.45f);
            return material;
        });
    }

    /// <summary>程序化植被（果树、针叶树）：贴图与色调取自绑定表，统一使用带风摆与积雪的植被着色器。</summary>
    public Material ResolveVegetation(string materialName)
    {
        return Cached("vegetation:" + materialName, () =>
        {
            var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_foliage.gdshader") };
            var hasBinding = _bindings.TryGetValue(materialName, out var binding);
            var surface = hasBinding ? binding.GetProperty("surface").GetString()! : "trim.nature.bark";
            var tint = hasBinding ? ReadColor(binding, "tint") : new Color(0.5f, 0.45f, 0.4f);
            var needles = materialName.EndsWith("needles", StringComparison.Ordinal);
            material.SetTexture("albedo_texture", Texture(surface, "BC", "1k"));
            material.SetTexture("normal_texture", Texture(surface, "N", "1k"));
            material.SetTexture("roughness_texture", Texture(surface, "R", "1k"));
            material.SetTexture("snow_albedo", Texture("env.grayharbor.snow", "BC", "2k"));
            material.SetShaderParameter("tint", tint);
            material.SetShaderParameter("world_uv", true);
            material.SetShaderParameter("uv_scale", needles ? 0.9f : 1.4f);
            material.SetShaderParameter("alpha_cutoff", 0.0f);
            // 暖谷植物长在地热谷里：不积雪；芦苇与蕨叶比果树叶摆得更明显。
            var warm = materialName.StartsWith("mat.env.warmvale", StringComparison.Ordinal);
            var limber = warm && (materialName.Contains("reed", StringComparison.Ordinal) || materialName.Contains("fern", StringComparison.Ordinal));
            material.SetShaderParameter("sway", limber ? 0.16f : needles ? 0.1f : 0.05f);
            material.SetShaderParameter("snow_bias", warm ? -1f : needles ? 0.1f : 0.25f);
            return material;
        });
    }

    private ShaderMaterial BuildStandard(string materialName, JsonElement binding)
    {
        var surface = binding.GetProperty("surface").GetString()!;
        var resolution = TextureResolution(surface);
        var material = new ShaderMaterial { Shader = _standard };
        material.SetTexture("albedo_texture", Texture(surface, "BC", resolution));
        material.SetTexture("normal_texture", Texture(surface, "N", resolution));
        material.SetTexture("roughness_texture", Texture(surface, "R", resolution));
        if (Texture(surface, "AO", resolution) is { } ao) material.SetTexture("ao_texture", ao);
        if (Texture(surface, "M", resolution) is { } metal)
        {
            material.SetTexture("metal_texture", metal);
            material.SetShaderParameter("use_metal_texture", true);
        }
        material.SetShaderParameter("tint", ReadColor(binding, "tint"));
        // 网格 UV 已按 uvMeters 的世界尺度生成；这里只做贴图密度的微调。
        material.SetShaderParameter("uv_scale", 1.0f);
        if (binding.TryGetProperty("metallic", out var metallic)) material.SetShaderParameter("metallic_value", (float)metallic.GetDouble());
        if (binding.TryGetProperty("patina", out var patina)) material.SetShaderParameter("patina", (float)patina.GetDouble());
        material.SetTexture("snow_albedo", Texture("env.grayharbor.snow", "BC", "2k"));
        material.SetTexture("snow_normal", Texture("env.grayharbor.snow", "N", "2k"));
        material.SetTexture("rust_albedo", Texture("trim.metal.rust", "BC", "1k"));
        material.SetShaderParameter("grime_noise", _grimeNoise);
        material.SetShaderParameter("window_seed", (float)(materialName.GetHashCode() & 0xff));
        var role = binding.TryGetProperty("role", out var roleElement) ? roleElement.GetString() : null;
        // 外域据点的材质色调较暗、体量较小：减少顶面积雪，避免从高空看只剩一片白；根庭的活体建筑有地热，几乎不积雪。
        var snowBias = materialName.StartsWith("mat.bld.flora-", StringComparison.Ordinal) ? 0.25f
            : materialName.StartsWith("mat.bld.fauna-", StringComparison.Ordinal) || materialName.StartsWith("mat.bld.alien-", StringComparison.Ordinal) ? 0.55f : 1f;
        material.SetShaderParameter("snow_bias", snowBias);
        material.SetShaderParameter("surface_role", role switch { "radiator" => 1, "signal" => 2, "anchor-light" => 3, "bio-glow" => 4, "hearth" => 5, _ => 0 });
        if (role == "radiator") material.SetShaderParameter("emissive_heat", 1.0f);
        if (materialName.Contains("heat-station", StringComparison.Ordinal) && materialName.EndsWith(".trim", StringComparison.Ordinal))
        {
            material.SetShaderParameter("surface_role", 1);
            material.SetShaderParameter("emissive_heat", 1.0f);
        }
        return material;
    }

    private string TextureResolution(string surface) => ResourceLoader.Exists($"{TextureRoot}{surface}/{surface}_BC_2k.png") ? "2k" : "1k";

    public Texture2D? Texture(string surface, string channel, string resolution)
    {
        var path = $"{TextureRoot}{surface}/{surface}_{channel}_{resolution}.png";
        if (_textures.TryGetValue(path, out var cached)) return cached;
        var texture = ResourceLoader.Exists(path) ? GD.Load<Texture2D>(path) : null;
        _textures[path] = texture;
        return texture;
    }

    private Material Cached(string key, Func<Material> factory)
    {
        if (_cache.TryGetValue(key, out var material)) return material;
        material = factory();
        _cache[key] = material;
        return material;
    }

    private static Color ReadColor(JsonElement binding, string property)
    {
        if (!binding.TryGetProperty(property, out var values) || values.GetArrayLength() < 3) return Colors.White;
        return new Color((float)values[0].GetDouble(), (float)values[1].GetDouble(), (float)values[2].GetDouble());
    }

    private static NoiseTexture2D MakeNoise(int size, float frequency, int octaves, int seed) => new()
    {
        Width = size,
        Height = size,
        Seamless = true,
        GenerateMipmaps = true,
        Noise = new FastNoiseLite { Frequency = frequency, FractalOctaves = octaves, Seed = seed, NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth },
    };

    /// <summary>四通道无缝噪声：每个通道一个频率（每张图的周期数），供地形一次采样取四种尺度的大尺度变化。</summary>
    private static ImageTexture PackedNoise(int size, float[] cyclesPerTile, int seed)
    {
        var channels = new byte[cyclesPerTile.Length][];
        for (var c = 0; c < cyclesPerTile.Length; c++)
        {
            var noise = new FastNoiseLite { Frequency = cyclesPerTile[c] / size, FractalOctaves = 4, Seed = seed + (c * 101), NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth };
            var image = noise.GetSeamlessImage(size, size, false, false, 0.1f, true);
            image.Convert(Image.Format.L8);
            channels[c] = image.GetData();
        }
        var data = new byte[size * size * 4];
        for (var i = 0; i < size * size; i++)
            for (var c = 0; c < 4; c++)
                data[(i * 4) + c] = channels[Mathf.Min(c, channels.Length - 1)][i];
        var packed = Image.CreateFromData(size, size, false, Image.Format.Rgba8, data);
        packed.GenerateMipmaps();
        return ImageTexture.CreateFromImage(packed);
    }

    private static NoiseTexture2D NormalNoise(int size, float frequency, int seed)
    {
        var texture = MakeNoise(size, frequency, 3, seed);
        texture.AsNormalMap = true;
        texture.BumpStrength = 6f;
        return texture;
    }
}
