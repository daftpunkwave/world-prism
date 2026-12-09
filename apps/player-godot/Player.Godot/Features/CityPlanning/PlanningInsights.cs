/*
 * 核心职责：城市规划的规则转述（纯计算）——地块相邻关系、热站与防风墙的热级覆盖、同类建筑成街区的加成、本地规划的预算汇总
 *          （材料、人力、工期），供摆放预览与规划面板显示。
 * 交互契约：数值全部转述《城建》与《数值基线》：热站使相邻 3 地块热级 +1；防风墙使相邻边环地块热级 +1；相邻三座同类建筑形成街区，
 *          住宅保温 +1、其余产出 +20%；工期 = 材料成本 ÷ 10 + 2 小时；开局公库材料 160、劳力池 300。
 * 约束与禁忌：只做预览提示，不结算、不代表服务端裁决；现有建筑的类型由布局里的模型路径推断，推断不出的不参与街区计数。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

/// <summary>本地规划的预算：材料（未定价的不计入，单列数量）、人力、工期（单队依次施工的总小时数）。</summary>
public readonly record struct PlanBudget(int Count, int Materials, int Labor, int Hours, int Unpriced);

public static class PlanningInsights
{
    /// <summary>开局公库材料（数值基线）；投影里有城市资源时以投影为准。</summary>
    public const int BaselineMaterials = 160;

    /// <summary>劳力池（数值基线）。</summary>
    public const int LaborPool = 300;

    /// <summary>同类建筑成街区的判定距离（米）：自由摆放下以占地中心相距 30 米内视为“相邻”。</summary>
    public const float ClusterReach = 30f;

    private static readonly string[] RingOrder = ["core", "inner", "outer", "edge"];

    /// <summary>相邻地块：同环左右两块，加上内外环同一扇区的两块。</summary>
    public static IEnumerable<CityPlot> Neighbors(CityGrid city, CityPlot plot)
    {
        var ring = Array.IndexOf(RingOrder, plot.Ring);
        foreach (var other in city.Plots)
        {
            if (other.Id == plot.Id) continue;
            var otherRing = Array.IndexOf(RingOrder, other.Ring);
            var gap = Math.Abs(other.Sector - plot.Sector);
            var sameRing = otherRing == ring && (gap == 1 || gap == 5);
            var nextRing = Math.Abs(otherRing - ring) == 1 && other.Sector == plot.Sector;
            if (sameRing || nextRing) yield return other;
        }
    }

    /// <summary>
    /// 热级覆盖：热站覆盖所在地块与离它最近的两块相邻地块（共 3 块）；防风墙覆盖相邻的边环地块；其余建筑没有覆盖。
    /// </summary>
    public static IReadOnlyList<CityPlot> HeatCoverage(CityGrid city, BuildingType type, CityPlot plot, Vector2 at) => type.Id switch
    {
        "heat-station" => [plot, .. Neighbors(city, plot).OrderBy(p => new Vector2(p.Center.X, p.Center.Z).DistanceTo(at)).Take(2)],
        "windbreak" => Neighbors(city, plot).Where(p => p.Ring == "edge").ToList(),
        _ => [],
    };

    /// <summary>由布局模型路径推断现有建筑的类型（只认目录里有的类型）。</summary>
    public static string? TypeOfAsset(string asset)
    {
        foreach (var (key, id) in new[]
                 {
                     ("housing-dense", "housing-dense"), ("/housing/", "housing"), ("clinic", "clinic"), ("greenhouse/", "greenhouse"),
                     ("workshop", "workshop"), ("warehouse", "warehouse"), ("heat-station", "heat-station"), ("pump-house", "pump-house"),
                     ("watchtower", "watchtower"), ("radio-station", "radio-station"), ("council-hall", "council-hall"),
                     ("/archive/", "archive"), ("/embassy/", "embassy"), ("alien-module-hab", "embassy"),
                 })
        {
            if (asset.Contains(key, StringComparison.Ordinal)) return id;
        }
        return null;
    }

    /// <summary>放在 at 处后，ClusterReach 内同类建筑（含自己）的座数。</summary>
    public static int Cluster(string typeId, Vector2 at, IEnumerable<(string? Type, Vector2 Center)> buildings) =>
        1 + buildings.Count(b => b.Type == typeId && b.Center.DistanceTo(at) < ClusterReach);

    public static PlanBudget Budget(IEnumerable<BuildingType> types)
    {
        int count = 0, materials = 0, labor = 0, hours = 0, unpriced = 0;
        foreach (var type in types)
        {
            count++;
            labor += type.Labor;
            if (type.Cost is { } cost)
            {
                materials += cost;
                hours += (cost / 10) + 2;
            }
            else
            {
                unpriced++;
            }
        }
        return new PlanBudget(count, materials, labor, hours, unpriced);
    }
}
