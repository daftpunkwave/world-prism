/*
 * 核心职责：城建规划用的建筑目录——《城建与供热》建筑表的 28 类地块建筑：文档参考占地（8 米格）、实际占地尺寸（米）、类别、
 *          适合环带、材料成本、人力、热需与效果文案键，以及已有模型的资源路径。
 * 交互契约：Id 与本地化键 building.<id> / building.<id>.effect 对应；Rings 为环带 ID 集合（"any" 表示任意）；Cost 为 null 表示“固定”建筑；
 *          Size 为模型本地宽（X）与深（Z，正面方向），取模型包围盒（28 类均已有模型；Cells 只留作文档格数参考）；
 *          Category 用于规划面板分组（居住 / 民生 / 生产 / 仓储供能 / 防务 / 市政）。
 * 约束与禁忌：数值只用于规划面板的说明与本地校验提示，建造是否允许、实际成本与工期由服务端规则裁决。
 */
using System.Collections.Generic;
using System.Linq;
using Godot;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public enum BuildingCategory { Housing, Welfare, Production, Logistics, Defense, Civic }

public sealed record BuildingType(string Id, BuildingCategory Category, int CellsU, int CellsV, Vector2 Size, IReadOnlyList<string> Rings, int? Cost,
    int Labor, int? Heat, string? Model, float HologramHeight)
{
    public bool SuitsRing(string ring) => Rings.Contains("any") || Rings.Contains(ring);
}

public static class BuildingCatalog
{
    private const string B = "res://Assets/buildings/";

    /// <summary>没有模型的建筑：按文档格数估算占地，四边各留 0.75 米。</summary>

    public static IReadOnlyList<BuildingType> All { get; } =
    [
        new("housing", BuildingCategory.Housing, 2, 1, new(12.5f, 6.5f), ["inner", "outer"], 20, 4, 3, B + "housing/bld.housing-a.t1.lod0.glb", 6.8f),
        new("housing-dense", BuildingCategory.Housing, 2, 1, new(14.7f, 8.1f), ["outer"], 30, 6, 3, B + "housing-dense/bld.housing-dense.t1.lod0.glb", 12.1f),
        new("shelter", BuildingCategory.Housing, 2, 1, new(14.3f, 6.5f), ["outer"], 25, 8, 2, B + "shelter/bld.shelter.t1.lod0.glb", 5.3f),
        new("clinic", BuildingCategory.Welfare, 3, 2, new(22.2f, 14.5f), ["core", "inner"], 25, 10, 3, B + "clinic/bld.clinic.t1.lod0.glb", 13.4f),
        new("quarantine", BuildingCategory.Welfare, 1, 2, new(6.4f, 14.4f), ["outer"], 30, 8, 3, B + "quarantine/bld.quarantine.t1.lod0.glb", 8.1f),
        new("market", BuildingCategory.Welfare, 2, 1, new(14.3f, 6.3f), ["inner"], 25, 6, 2, B + "market/bld.market.t1.lod0.glb", 5.2f),
        new("memorial", BuildingCategory.Welfare, 2, 1, new(14.4f, 6.5f), ["inner"], 30, 4, 2, B + "memorial/bld.memorial.t1.lod0.glb", 7.7f),
        new("plaza", BuildingCategory.Welfare, 2, 2, new(14.4f, 14.4f), ["core", "inner"], 10, 0, 1, B + "plaza/bld.plaza.t1.lod0.glb", 7.9f),
        new("greenhouse", BuildingCategory.Production, 3, 1, new(22.3f, 6.4f), ["inner", "outer"], 25, 12, 3, B + "greenhouse/bld.greenhouse.t1.lod0.glb", 8.8f),
        new("workshop", BuildingCategory.Production, 2, 2, new(14.5f, 14.5f), ["inner"], 20, 10, 2, B + "workshop/bld.workshop.t1.lod0.glb", 10.1f),
        new("prefab-plant", BuildingCategory.Production, 2, 2, new(14.4f, 14.4f), ["outer"], 35, 12, 2, B + "prefab-plant/bld.prefab-plant.t1.lod0.glb", 11.5f),
        new("quarry", BuildingCategory.Production, 2, 2, new(14.4f, 14.4f), ["outer"], 25, 12, 2, B + "quarry/bld.quarry.t1.lod0.glb", 11.3f),
        new("mine", BuildingCategory.Production, 2, 2, new(14.3f, 14.1f), ["outer"], 30, 14, 2, B + "mine/bld.mine.t1.lod0.glb", 14.6f),
        new("hunting-hut", BuildingCategory.Production, 1, 1, new(6.4f, 6.1f), ["edge", "outer"], 15, 8, 2, B + "hunting-hut/bld.hunting-hut.t1.lod0.glb", 5.3f),
        new("salvage-yard", BuildingCategory.Production, 2, 2, new(14.3f, 14.4f), ["edge"], 15, 10, 1, B + "salvage-yard/bld.salvage-yard.t1.lod0.glb", 7.4f),
        new("heat-station", BuildingCategory.Logistics, 2, 1, new(14.4f, 6.4f), ["any"], 25, 4, null, B + "heat-station/bld.heat-station.t1.lod0.glb", 17.4f),
        new("water-station", BuildingCategory.Logistics, 2, 1, new(13.9f, 5.8f), ["outer"], 20, 8, 2, B + "water-station/bld.water-station.t1.lod0.glb", 10.5f),
        new("pump-house", BuildingCategory.Logistics, 2, 1, new(14.3f, 6.3f), ["outer"], 30, 10, 2, B + "pump-house/bld.pump-house.t1.lod0.glb", 5.9f),
        new("warehouse", BuildingCategory.Logistics, 2, 3, new(14.2f, 22.4f), ["outer"], 15, 4, 1, B + "warehouse/bld.warehouse.t1.lod0.glb", 7.7f),
        new("garage", BuildingCategory.Logistics, 2, 1, new(14.2f, 6.5f), ["inner", "outer"], 20, 6, 2, B + "garage/bld.garage.t1.lod0.glb", 6.0f),
        new("watchtower", BuildingCategory.Defense, 1, 1, new(6.2f, 6.2f), ["outer", "edge"], 15, 4, 1, B + "watchtower/bld.watchtower.t1.lod0.glb", 15.0f),
        new("windbreak", BuildingCategory.Defense, 1, 1, new(14.0f, 2.3f), ["edge"], 20, 0, null, B + "windbreak/bld.windbreak.t1.lod0.glb", 4.9f),
        new("training-ground", BuildingCategory.Defense, 2, 2, new(14.2f, 14.2f), ["outer"], 25, 10, 2, B + "training-ground/bld.training-ground.t1.lod0.glb", 4.4f),
        new("council-hall", BuildingCategory.Civic, 3, 3, new(22.5f, 22.4f), ["core"], null, 6, 3, B + "council-hall/bld.council-hall.t1.lod0.glb", 28.9f),
        new("relay-annex", BuildingCategory.Civic, 2, 2, new(14.2f, 14.2f), ["core"], null, 8, 2, B + "relay-annex/bld.relay-annex.t1.lod0.glb", 8.8f),
        new("radio-station", BuildingCategory.Civic, 2, 1, new(14.5f, 6.4f), ["core"], 20, 6, 2, B + "radio-station/bld.radio-station.t1.lod0.glb", 25.9f),
        new("embassy", BuildingCategory.Civic, 2, 1, new(14.5f, 6.5f), ["inner"], 25, 6, 2, B + "embassy/bld.embassy.t1.lod0.glb", 10.6f),
        new("archive", BuildingCategory.Civic, 3, 3, new(22.1f, 21.0f), ["inner"], 30, 8, 2, B + "archive/bld.archive.t1.lod0.glb", 18.8f),
    ];
}
