/*
 * 核心职责：读取舞台布局 stage-layout.json 与道路路径 road-paths.json，转为类型化的只读结构（含可玩边界、外域名牌、城市地块网格与步行区）。
 * 交互契约：坐标已是 Godot 坐标（Y 上）；地点以服务端 nodeId 为键；资产路径相对 res://Assets/；第二版新增段落缺失时给出空值。
 * 约束与禁忌：布局只描述“画在哪里”，不含任何授权状态；解析失败抛出异常，由舞台 provider 作为必需能力失败处理。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Stage;

public sealed record LayoutSpot(string Id, Vector3 Position, float YawDegrees, IReadOnlyList<string> PreferredAgents);

public sealed record LayoutSite(string NodeId, Vector3 Center, Vector3 Focus, Vector3 Label, float HitRadius, float PlatformRadius,
    IReadOnlyList<LayoutSpot> CharacterSpots, IReadOnlyList<(Vector3 Position, float Yaw)> TeamSpots);

public sealed record LayoutInstance(string Asset, Vector3 Position, float YawDegrees, string? Site, string Collision, string Kind);

public sealed record LayoutScatter(string Asset, IReadOnlyList<(Vector3 Position, float YawRadians, float Scale)> Transforms);

public sealed record LayoutPoint(string Kind, Vector3 Position, string? Site, string? FactionId = null);

/// <summary>电缆：两端塔在实例列表中的索引（同一 GLB 内的 cableAnchors 由引擎读取）。</summary>
public sealed record LayoutCable(int From, int To);

public sealed record RoadPath(string RoadId, string FromNodeId, string ToNodeId, IReadOnlyList<Vector3> Points);

public sealed class StageLayout
{
    public const string AssetRoot = "res://Assets/";

    public IReadOnlyDictionary<string, LayoutSite> Sites { get; private init; } = new Dictionary<string, LayoutSite>();

    public IReadOnlyList<LayoutInstance> Instances { get; private init; } = [];

    public IReadOnlyList<LayoutScatter> Scatter { get; private init; } = [];

    public IReadOnlyList<LayoutPoint> Lights { get; private init; } = [];

    public IReadOnlyList<LayoutPoint> Effects { get; private init; } = [];

    public IReadOnlyList<LayoutPoint> Flags { get; private init; } = [];

    public IReadOnlyDictionary<string, RoadPath> Roads { get; private init; } = new Dictionary<string, RoadPath>();

    public IReadOnlyList<Vector2> PlayBounds { get; private init; } = [];

    public IReadOnlyList<WorldLandmark> Landmarks { get; private init; } = [];

    public CityGrid? City { get; private init; }

    public IReadOnlyList<WalkZone> WalkZones { get; private init; } = [];

    public IReadOnlyList<LayoutCable> Cables { get; private init; } = [];

    public float WaterLevel { get; private init; }

    public float ReservoirLevel { get; private init; }

    public static StageLayout Load(string layoutPath, string roadsPath)
    {
        using var layout = JsonDocument.Parse(ReadText(layoutPath));
        using var roads = JsonDocument.Parse(ReadText(roadsPath));
        var root = layout.RootElement;
        var sites = new Dictionary<string, LayoutSite>(StringComparer.Ordinal);
        foreach (var site in root.GetProperty("sites").EnumerateObject())
        {
            var value = site.Value;
            sites[site.Name] = new LayoutSite(site.Name, Vec(value.GetProperty("center")), Vec(value.GetProperty("focus")), Vec(value.GetProperty("label")),
                value.GetProperty("hitRadius").GetSingle(), value.GetProperty("platformRadius").GetSingle(),
                value.GetProperty("characterSpots").EnumerateArray().Select(s => new LayoutSpot(s.GetProperty("id").GetString()!, Vec(s.GetProperty("position")),
                    s.GetProperty("yawDeg").GetSingle(), s.GetProperty("preferredAgents").EnumerateArray().Select(a => a.GetString()!).ToList())).ToList(),
                value.GetProperty("teamSpots").EnumerateArray().Select(t => (Vec(t.GetProperty("position")), t.GetProperty("yawDeg").GetSingle())).ToList());
        }
        return new StageLayout
        {
            Sites = sites,
            WaterLevel = root.GetProperty("waterLevel").GetSingle(),
            ReservoirLevel = root.GetProperty("reservoirLevel").GetSingle(),
            Instances = root.GetProperty("instances").EnumerateArray().Select(i => new LayoutInstance(i.GetProperty("asset").GetString()!,
                Vec(i.GetProperty("position")), i.GetProperty("yawDeg").GetSingle(), i.GetProperty("site").GetString(),
                i.GetProperty("collision").GetString()!, i.GetProperty("kind").GetString()!)).ToList(),
            Scatter = root.GetProperty("multimesh").EnumerateArray().Select(m => new LayoutScatter(m.GetProperty("asset").GetString()!,
                m.GetProperty("transforms").EnumerateArray().Select(t => (new Vector3(t[0].GetSingle(), t[1].GetSingle(), t[2].GetSingle()),
                    t[3].GetSingle(), t[4].GetSingle())).ToList())).ToList(),
            Lights = Points(root.GetProperty("lights")),
            Effects = Points(root.GetProperty("vfx")),
            Flags = root.GetProperty("flags").EnumerateArray().Select(f => new LayoutPoint(f.GetProperty("kind").GetString()!, Vec(f.GetProperty("position")),
                null, f.GetProperty("factionId").GetString())).ToList(),
            PlayBounds = root.TryGetProperty("playBounds", out var bounds)
                ? bounds.EnumerateArray().Select(p => new Vector2(p[0].GetSingle(), p[1].GetSingle())).ToList() : [],
            Landmarks = root.TryGetProperty("landmarks", out var landmarks)
                ? landmarks.EnumerateArray().Select(l => new WorldLandmark(l.GetProperty("id").GetString()!, l.GetProperty("nameKey").GetString()!,
                    l.GetProperty("factionId").GetString()!, Vec(l.GetProperty("focus")), Vec(l.GetProperty("label")), l.GetProperty("radius").GetSingle())).ToList()
                : [],
            City = root.TryGetProperty("city", out var city) ? ParseCity(city) : null,
            WalkZones = root.TryGetProperty("walkZones", out var zones) ? zones.EnumerateArray().Select(ParseZone).ToList() : [],
            Cables = root.TryGetProperty("cables", out var cables)
                ? cables.EnumerateArray().Select(c => new LayoutCable(c.GetProperty("from").GetInt32(), c.GetProperty("to").GetInt32())).ToList() : [],
            Roads = roads.RootElement.GetProperty("roads").EnumerateObject().ToDictionary(r => r.Name, r => new RoadPath(r.Name,
                r.Value.GetProperty("fromNodeId").GetString()!, r.Value.GetProperty("toNodeId").GetString()!,
                r.Value.GetProperty("points").EnumerateArray().Select(Vec).ToList()), StringComparer.Ordinal),
        };
    }

    private static CityGrid ParseCity(JsonElement city)
    {
        var center = Vec(city.GetProperty("center"));
        var plots = city.GetProperty("plots").EnumerateArray().Select(p => new CityPlot(p.GetProperty("id").GetString()!, p.GetProperty("ring").GetString()!,
            p.GetProperty("sector").GetInt32(), p.GetProperty("owner").GetString()!,
            p.GetProperty("building").ValueKind == JsonValueKind.Null ? null : p.GetProperty("building").GetString(), p.GetProperty("heat").GetInt32(),
            p.GetProperty("cellsU").GetInt32(), p.GetProperty("cellsV").GetInt32(), Vec(p.GetProperty("center")), center,
            p.GetProperty("angleDeg").GetSingle(), p.GetProperty("halfAngleDeg").GetSingle(), p.GetProperty("innerRadius").GetSingle(),
            p.GetProperty("outerRadius").GetSingle(), p.GetProperty("yawDeg").GetSingle())).ToList();
        var footprints = city.TryGetProperty("footprints", out var list)
            ? list.EnumerateArray().Select(f => new BuildingFootprint(Vec2(f.GetProperty("center")), f.GetProperty("yawDeg").GetSingle(),
                Vec2(f.GetProperty("size")), f.GetProperty("asset").GetString()!)).ToList()
            : [];
        var streets = city.TryGetProperty("streets", out var rings)
            ? rings.EnumerateArray().Select(s => new CityStreet(s.GetProperty("radius").GetSingle(), s.GetProperty("width").GetSingle())).ToList()
            : [];
        var radials = city.TryGetProperty("radials", out var spokes)
            ? spokes.EnumerateArray().Select(s => new CityRadial(s.GetProperty("angleDeg").GetSingle(), s.GetProperty("width").GetSingle())).ToList()
            : [];
        return new CityGrid(city.GetProperty("cellSize").GetSingle(), center, plots, footprints, streets, radials);
    }

    private static WalkZone ParseZone(JsonElement zone) => new(zone.GetProperty("id").GetString()!,
        zone.GetProperty("archetypes").EnumerateArray().Select(a => a.GetString()!).ToList(), zone.GetProperty("count").GetInt32(),
        zone.GetProperty("lane").GetSingle(), zone.GetProperty("nodes").EnumerateArray().Select(Vec).ToList(),
        zone.GetProperty("edges").EnumerateArray().Select(e => new WalkEdge(e.GetProperty("a").GetInt32(), e.GetProperty("b").GetInt32(),
            e.GetProperty("points").EnumerateArray().Select(Vec).ToList())).ToList())
    {
        Spots = zone.TryGetProperty("spots", out var spots)
            ? spots.EnumerateArray().Select(s => new WalkSpot(s.GetProperty("node").GetInt32(), s.GetProperty("kind").GetString()!,
                s.GetProperty("yawDeg").GetSingle())).ToList()
            : [],
        Groups = zone.TryGetProperty("groups", out var groups)
            ? groups.EnumerateArray().Select(g => new WalkGroup(g.GetProperty("members").EnumerateArray().Select(m => m.GetString()!).ToList(),
                g.GetProperty("count").GetInt32(), g.GetProperty("spacing").GetSingle())).ToList()
            : [],
        Faction = zone.TryGetProperty("faction", out var faction) ? faction.GetString() ?? string.Empty : string.Empty,
    };

    private static Vector2 Vec2(JsonElement element) => new(element[0].GetSingle(), element[1].GetSingle());

    private static List<LayoutPoint> Points(JsonElement array) =>
        array.EnumerateArray().Select(p => new LayoutPoint(p.GetProperty("kind").GetString()!, Vec(p.GetProperty("position")),
            p.TryGetProperty("site", out var site) ? site.GetString() : null)).ToList();

    private static Vector3 Vec(JsonElement element) => new(element[0].GetSingle(), element[1].GetSingle(), element[2].GetSingle());

    private static string ReadText(string path)
    {
        var text = FileAccess.GetFileAsString(path);
        if (string.IsNullOrEmpty(text)) throw new InvalidOperationException("stage data missing: " + path);
        return text;
    }
}
