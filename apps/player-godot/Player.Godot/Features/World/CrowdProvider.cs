/*
 * 核心职责：外壳层群众 provider——按舞台步行区在灰港街道、外站与三族领地生成各自的族人（灰港工人/居民/民兵；巡裔牧者、向导、长者、少年与驮兽；
 *          根庭园护、长者、幼芽与幼体；泊星者技工、观察使、外骨骼工与维护无人机），散人闲逛并按日程去活动点做事，队列（商队、巡逻）成列行进；
 *          人数随画质偏好缩放。
 * 交互契约：步行区来自 IWorldStage.WalkZones（含活动点与队列）；模型与原型元数据来自 CharacterCatalog（缺失的原型跳过并记录）；
 *          夜色取 IWorldStage.Atmosphere.Night；画质变化时重建；Stats 供评审与 Smoke 统计各阵营在场人数。
 * 约束与禁忌：群众只是氛围表现——不代表投影中的任何实体、不可拾取、不参与任何规则或计数；随机数使用固定种子保证可复现。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.World;

public sealed class CrowdProvider : IClientProvider
{
    private IWorldStage _stage = null!;
    private ICameraPort _camera = null!;
    private CharacterCatalog _catalog = null!;
    private Node3D _root = null!;
    private IDisposable? _subscription;
    private GraphicsQuality? _quality;
    private Action<string> _log = _ => { };

    public void Start(ProviderContext context)
    {
        _stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        var preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _log = context.Log;
        _catalog = new CharacterCatalog(_stage.SurfaceTexture);
        _root = new Node3D { Name = "Crowd" };
        context.WorldRoot.AddChild(_root);
        Spawn(preferences.Current.Graphics);
        _subscription = preferences.Subscribe(p => Spawn(p.Graphics));
    }

    public void Dispose()
    {
        _subscription?.Dispose();
        if (GodotObject.IsInstanceValid(_root)) _root.QueueFree();
    }

    private float Night() => _stage.Atmosphere.Night;

    private void Spawn(GraphicsQuality quality)
    {
        if (_quality == quality) return;
        _quality = quality;
        foreach (var child in _root.GetChildren()) child.QueueFree();
        var share = quality switch { GraphicsQuality.Low => 0.35f, GraphicsQuality.Medium => 0.65f, _ => 1f };
        var random = new RandomNumberGenerator { Seed = 2964 };
        var missing = new HashSet<string>(StringComparer.Ordinal);
        var perFaction = new Dictionary<string, int>(StringComparer.Ordinal);
        var spawned = 0;
        foreach (var zone in _stage.WalkZones)
        {
            if (zone.Edges.Count == 0 || zone.Archetypes.Count == 0) continue;
            var graph = new WalkGraph(zone);
            // 只放队列的步行区（牧道、谷道）Count 为 0：不生成散人。
            var count = zone.Count <= 0 ? 0 : Mathf.Max(1, Mathf.RoundToInt(zone.Count * share));
            var made = 0;
            for (var i = 0; i < count; i++)
            {
                var id = zone.Archetypes[random.RandiRange(0, zone.Archetypes.Count - 1)];
                if (Walker(graph, id, random, $"Crowd_{Safe(zone.Id)}_{i}", null, 0f, 0f, missing) is not null) made++;
            }
            // 队列：低画质也至少保留一支（商队是领地的标志性场面）。
            var groupIndex = 0;
            foreach (var group in zone.Groups)
            {
                var groups = Mathf.Max(1, Mathf.RoundToInt(group.Count * share));
                for (var g = 0; g < groups; g++, groupIndex++)
                    made += Caravan(graph, group, random, $"Crowd_{Safe(zone.Id)}_g{groupIndex}", missing);
            }
            spawned += made;
            var faction = string.IsNullOrEmpty(zone.Faction) ? "unknown" : zone.Faction;
            perFaction[faction] = perFaction.GetValueOrDefault(faction) + made;
        }
        Stats = perFaction;
        _log($"crowd spawned {spawned} walkers in {_stage.WalkZones.Count} zones (quality {quality}); "
             + string.Join(", ", perFaction.OrderBy(p => p.Key).Select(p => $"{p.Key}={p.Value}"))
             + (missing.Count > 0 ? "; missing archetypes " + string.Join(",", missing) : string.Empty));
    }

    /// <summary>最近一次生成时各阵营的在场人数（含生物与无人机）。</summary>
    public IReadOnlyDictionary<string, int> Stats { get; private set; } = new Dictionary<string, int>();

    private Pedestrian? Walker(WalkGraph graph, string id, RandomNumberGenerator random, string name, Pedestrian? leader, float gap, float pace,
        HashSet<string> missing)
    {
        var model = _catalog.InstantiateCrowd(id);
        if (model is null)
        {
            missing.Add(id);
            return null;
        }
        var walker = new Pedestrian(graph, model, _camera, Night, random.Randi(), _catalog.Archetype(id), leader, gap, pace) { Name = name };
        _root.AddChild(walker);
        return walker;
    }

    /// <summary>一支队列：排头按全队最慢成员的步速走，其余成员依次跟随。返回实际生成的成员数。</summary>
    private int Caravan(WalkGraph graph, WalkGroup group, RandomNumberGenerator random, string name, HashSet<string> missing)
    {
        var members = group.Members.Where(CharacterCatalog.HasCrowd).ToList();
        foreach (var id in group.Members.Except(members)) missing.Add(id);
        if (members.Count == 0) return 0;
        var pace = members.Min(m => _catalog.Archetype(m).WalkSpeed) * random.RandfRange(0.92f, 1.0f);
        Pedestrian? previous = null;
        var made = 0;
        for (var k = 0; k < members.Count; k++)
        {
            var walker = Walker(graph, members[k], random, $"{name}_{k}", previous, previous is null ? 0f : group.Spacing, pace, missing);
            if (walker is null) continue;
            previous = walker;
            made++;
        }
        return made;
    }

    private static string Safe(string id) => id.Replace('-', '_');
}
