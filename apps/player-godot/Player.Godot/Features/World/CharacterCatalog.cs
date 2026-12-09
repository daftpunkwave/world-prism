/*
 * 核心职责：角色展示资源的本地 ID 表——把服务端 agentId 映射到资产 characterId、GLB 路径与四槽角色材质；
 *          群众原型（crowd-*）按原型 ID 直接加载，与具名角色共享同一套四槽材质；群众元数据（种族、人/生物/无人机、行进方式、
 *          可用动画）取自各原型的 model.json，缺项按“人、步行、idle/walk/talk”兜底。
 * 交互契约：映射遵循“玩家派支持者为 npc-<拼音>、AI 党魁与外域为 factionId”的身份口径；未登记的 agentId 返回 null，由呈现层显式记录缺项。
 * 约束与禁忌：角色材质按槽共享；不从服务端数据拼接资源路径，资源只来自本表。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;

namespace WorldPrism.Player.Godot.Features.World;

public sealed record CharacterAsset(string AgentId, string CharacterId, string ScenePath, float WalkSpeed);

/// <summary>群众原型元数据：Kind ∈ person / creature / drone；Locomotion ∈ walk / crawl / hover；Species ∈ human / fauna / flora / alien。</summary>
public sealed record CrowdArchetype(string Id, float WalkSpeed, string Kind, string Locomotion, string Species, IReadOnlySet<string> Clips)
{
    public bool IsPerson => Kind == "person";
}

public sealed class CharacterCatalog
{
    private readonly Dictionary<string, PackedScene?> _scenes = new(StringComparer.Ordinal);
    private readonly Dictionary<string, Material> _materials = new(StringComparer.Ordinal);
    private readonly Func<string, string, string, Texture2D?> _texture;

    public CharacterCatalog(Func<string, string, string, Texture2D?> texture)
    {
        _texture = texture;
    }

    public CharacterAsset? Resolve(string agentId)
    {
        if (CharacterArt.ModelId(agentId) is not { } characterId) return null;
        return new CharacterAsset(agentId, characterId, $"res://Assets/characters/{characterId}/chr.{characterId}.lod0.glb", WalkSpeed(characterId));
    }

    /// <summary>行走速度取自资产元数据：与 walk 动画的步幅匹配，避免脚底打滑。</summary>
    private static float WalkSpeed(string characterId)
    {
        const float fallback = 0.96f;
        var json = FileAccess.GetFileAsString($"res://Assets/characters/{characterId}/model.json");
        if (string.IsNullOrEmpty(json)) return fallback;
        using var document = System.Text.Json.JsonDocument.Parse(json);
        return document.RootElement.TryGetProperty("walkSpeedMetersPerSecond", out var speed) ? (float)speed.GetDouble() : fallback;
    }

    public Node3D? Instantiate(CharacterAsset asset) => Load(asset.ScenePath, asset.CharacterId);

    /// <summary>群众原型：res://Assets/characters/crowd/&lt;id&gt;/&lt;id&gt;.glb；缺失时返回 null。</summary>
    public Node3D? InstantiateCrowd(string archetypeId) => Load($"res://Assets/characters/crowd/{archetypeId}/{archetypeId}.glb", archetypeId);

    public static float CrowdWalkSpeed(string archetypeId) => WalkSpeed("crowd/" + archetypeId);

    public static bool HasCrowd(string archetypeId) => ResourceLoader.Exists($"res://Assets/characters/crowd/{archetypeId}/{archetypeId}.glb");

    private readonly Dictionary<string, CrowdArchetype> _archetypes = new(StringComparer.Ordinal);

    /// <summary>群众原型元数据（缓存）；model.json 缺失时按人类步行者兜底。</summary>
    public CrowdArchetype Archetype(string archetypeId)
    {
        if (_archetypes.TryGetValue(archetypeId, out var cached)) return cached;
        var json = FileAccess.GetFileAsString($"res://Assets/characters/crowd/{archetypeId}/model.json");
        var speed = 0.96f;
        string kind = "person", locomotion = "walk";
        var species = archetypeId.Contains("-fauna-", StringComparison.Ordinal) ? "fauna"
            : archetypeId.Contains("-flora-", StringComparison.Ordinal) ? "flora"
            : archetypeId.Contains("-alien-", StringComparison.Ordinal) ? "alien" : "human";
        var clips = new HashSet<string>(StringComparer.Ordinal) { "idle", "walk", "talk" };
        if (!string.IsNullOrEmpty(json))
        {
            using var document = System.Text.Json.JsonDocument.Parse(json);
            var root = document.RootElement;
            if (root.TryGetProperty("walkSpeedMetersPerSecond", out var s)) speed = (float)s.GetDouble();
            if (root.TryGetProperty("kind", out var k) && k.GetString() is { Length: > 0 } kindText) kind = kindText;
            if (root.TryGetProperty("locomotion", out var l) && l.GetString() is { Length: > 0 } locomotionText) locomotion = locomotionText;
            if (root.TryGetProperty("species", out var sp) && sp.GetString() is { Length: > 0 } speciesText) species = speciesText;
            if (root.TryGetProperty("animations", out var animations) && animations.ValueKind == System.Text.Json.JsonValueKind.Array)
            {
                clips.Clear();
                foreach (var clip in animations.EnumerateArray())
                    if (clip.TryGetProperty("name", out var name) && name.GetString() is { } clipName) clips.Add(clipName);
            }
        }
        var archetype = new CrowdArchetype(archetypeId, speed, kind, locomotion, species, clips);
        _archetypes[archetypeId] = archetype;
        return archetype;
    }

    private Node3D? Load(string path, string characterId)
    {
        if (!_scenes.TryGetValue(path, out var scene))
        {
            scene = ResourceLoader.Exists(path) ? GD.Load<PackedScene>(path) : null;
            _scenes[path] = scene;
        }
        if (scene is null) return null;
        var root = scene.Instantiate<Node3D>();
        ApplyMaterials(root, characterId);
        return root;
    }

    private void ApplyMaterials(Node node, string characterId)
    {
        if (node is MeshInstance3D mesh && mesh.Mesh is { } source)
        {
            for (var surface = 0; surface < source.GetSurfaceCount(); surface++)
            {
                var name = source.SurfaceGetMaterial(surface)?.ResourceName ?? string.Empty;
                var slot = name[(name.LastIndexOf('.') + 1)..];
                mesh.SetSurfaceOverrideMaterial(surface, SlotMaterial(slot, Glow(characterId)));
            }
            mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.On;
        }
        foreach (var child in node.GetChildren()) ApplyMaterials(child, characterId);
    }

    private enum GearGlow { None, Cyan, Bio }

    /// <summary>装备槽发光：泊星者（洛与技工、无人机）冷青配件光；根庭（青枝与园护、幼体）青绿菌光。</summary>
    private static GearGlow Glow(string characterId) =>
        characterId == "luo" || characterId.StartsWith("crowd-alien", StringComparison.Ordinal) ? GearGlow.Cyan
        : characterId == "qingzhi" || characterId.StartsWith("crowd-flora", StringComparison.Ordinal) ? GearGlow.Bio
        : GearGlow.None;

    private Material SlotMaterial(string slot, GearGlow glow)
    {
        var emissiveGear = glow != GearGlow.None;
        var key = slot + (emissiveGear ? ":" + glow : string.Empty);
        if (_materials.TryGetValue(key, out var cached)) return cached;
        var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_character.gdshader") };
        var (surface, kind, roughness, metallic, scale) = slot switch
        {
            "skin" => ("trim.fabric.leather", 0, 0.6f, 0f, 3f),
            "gear" => ("trim.fabric.leather", 2, 0.55f, 0.15f, 2.5f),
            "hair" => ("trim.nature.bark", 3, 0.7f, 0f, 4f),
            _ => ("trim.fabric.canvas", 1, 0.88f, 0f, 2.2f),
        };
        material.SetTexture("detail_albedo", _texture(surface, "BC", "1k"));
        material.SetTexture("detail_normal", _texture(surface, "N", "1k"));
        material.SetTexture("detail_roughness", _texture(surface, "R", "1k"));
        material.SetShaderParameter("slot_kind", kind);
        material.SetShaderParameter("base_roughness", roughness);
        material.SetShaderParameter("metallic_value", metallic);
        material.SetShaderParameter("detail_scale", scale);
        material.SetShaderParameter("detail_strength", kind == 1 ? 0.6f : 0.35f);
        material.SetShaderParameter("emissive_gear", emissiveGear ? 2.4f : 0f);
        material.SetShaderParameter("bio_glow", glow == GearGlow.Bio);
        _materials[key] = material;
        return material;
    }
}
