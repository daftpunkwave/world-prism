/*
 * 核心职责：对判别联合与整型范围做 schema 级校验（任务参数、协议条款、时钟、指标、序号）。
 * 交互契约：解码成功后由投影与命令构造调用；违反时抛出 WireDecodeException 或返回校验错误文本。
 * 约束与禁忌：只校验结构与公开取值范围；禁止复刻服务端的授权、库存、路径或期限等规则裁决。
 */
using System.Collections.Generic;

namespace WorldPrism.Player.Core.Protocol;

public static class TaskParamsRules
{
    /// <summary>返回该任务类型缺失的必需参数名；为空表示结构完整。</summary>
    public static IReadOnlyList<string> MissingFields(TaskType taskType, TaskParamsView parameters)
    {
        var missing = new List<string>();
        switch (taskType)
        {
            case TaskType.Transport:
                Require(parameters.FromStockpileId, "fromStockpileId", missing);
                Require(parameters.ToStockpileId, "toStockpileId", missing);
                if (parameters.Cargo is null) missing.Add("cargo");
                break;
            case TaskType.Escort:
                Require(parameters.RoadId, "roadId", missing);
                break;
            case TaskType.Rescue:
                Require(parameters.GroupId, "groupId", missing);
                Require(parameters.ToNodeId, "toNodeId", missing);
                Require(parameters.MedicalStockpileId, "medicalStockpileId", missing);
                break;
            case TaskType.Repair:
                Require(parameters.Target, "target", missing);
                Require(parameters.EnergyStockpileId, "energyStockpileId", missing);
                break;
            case TaskType.Scout:
                Require(parameters.NodeId, "nodeId", missing);
                break;
        }
        return missing;
    }

    private static void Require(string? value, string name, List<string> missing)
    {
        if (string.IsNullOrEmpty(value)) missing.Add(name);
    }
}

public static class AgreementTermRules
{
    public static IReadOnlyList<string> MissingFields(AgreementTerm term)
    {
        var missing = new List<string>();
        switch (term.Kind)
        {
            case TermKind.Deliver:
                if (term.Resource is null) missing.Add("resource");
                if (term.Amount is null) missing.Add("amount");
                if (term.FromStockpileId is null) missing.Add("fromStockpileId");
                if (term.ToStockpileId is null) missing.Add("toStockpileId");
                if (term.ByTick is null) missing.Add("byTick");
                break;
            case TermKind.Escort:
                if (term.RoadId is null) missing.Add("roadId");
                if (term.ByTick is null) missing.Add("byTick");
                break;
            case TermKind.Rescue:
                if (term.GroupId is null) missing.Add("groupId");
                if (term.ByTick is null) missing.Add("byTick");
                break;
            case TermKind.RepairRelay:
                if (term.ByTick is null) missing.Add("byTick");
                break;
            case TermKind.ShareEvidence:
                if (term.EvidenceId is null) missing.Add("evidenceId");
                if (term.ToPrincipalId is null) missing.Add("toPrincipalId");
                if (term.ByTick is null) missing.Add("byTick");
                break;
            case TermKind.GrantPassage:
                if (term.RoadId is null) missing.Add("roadId");
                if (term.GranteeFactionId is null) missing.Add("granteeFactionId");
                if (term.UntilTick is null) missing.Add("untilTick");
                break;
            case TermKind.WaterAllocation:
                if (term.Policy is null) missing.Add("policy");
                if (term.UntilTick is null) missing.Add("untilTick");
                break;
            case TermKind.Delegate:
                if (term.GranteeId is null) missing.Add("granteeId");
                if (term.TeamIds is null) missing.Add("teamIds");
                if (term.MaxDraw is null) missing.Add("maxDraw");
                if (term.UntilTick is null) missing.Add("untilTick");
                break;
        }
        return missing;
    }
}

public static class ProjectionRules
{
    /// <summary>对已解码投影做范围与判别联合检查；失败抛出 WireDecodeException，调用方据此拒绝整帧。</summary>
    public static void Validate(PlayerProjection projection)
    {
        var clock = projection.Clock;
        if (clock.WorldTick < 0 || clock.Day < 1 || clock.Hour is < 0 or > 23 || clock.RunVersion < 0)
            throw new WireDecodeException(nameof(ClockView), "clock fields out of range");
        if (projection.Meters is { } meters)
        {
            CheckMeter(meters.RelayStability, "relayStability");
            CheckMeter(meters.OrchardWater, "orchardWater");
            CheckMeter(meters.MigrationSafety, "migrationSafety");
        }
        else if (projection.Campaign is not null)
        {
            throw new WireDecodeException(nameof(MetersView), "meters missing while a campaign is running");
        }
        foreach (var road in projection.Map.Roads)
        {
            if (road.Risk is < 0 or > 2 || road.TravelTicks < 1)
                throw new WireDecodeException(nameof(RoadView), $"road {road.RoadId} out of range");
        }
        foreach (var task in projection.Tasks)
        {
            if (task.Kind != TaskKind.Own) continue;
            if (task.TaskId is null || task.TaskType is null || task.Params is null || task.TaskStatus is null
                || task.CommandStatus is null || task.DepartTick is null || task.NominalCompletionTick is null)
                throw new WireDecodeException(nameof(TaskView), "own task is missing required fields");
            if (TaskParamsRules.MissingFields(task.TaskType.Value, task.Params).Count > 0)
                throw new WireDecodeException(nameof(TaskParamsView), $"task {task.TaskId} params incomplete");
        }
        foreach (var agreement in projection.Agreements)
        {
            foreach (var termState in agreement.Terms)
            {
                if (AgreementTermRules.MissingFields(termState.Term).Count > 0)
                    throw new WireDecodeException(nameof(AgreementTerm), $"agreement {agreement.AgreementId} term incomplete");
            }
        }
    }

    private static void CheckMeter(MeterReading reading, string name)
    {
        if (reading.Value is < 0 or > 100)
            throw new WireDecodeException(nameof(MeterReading), $"{name} out of range");
    }
}
