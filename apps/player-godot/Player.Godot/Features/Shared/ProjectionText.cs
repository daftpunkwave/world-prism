/*
 * 核心职责：把投影中的稳定 ID 与枚举转换为界面文字——人名、地名、派系名、读数等级、任务与协议状态、条款摘要。
 * 交互契约：人名与地名优先取投影中服务端给出的显示名；派系名与状态取本地化表；未知 ID 原样显示，不臆造名称。
 * 约束与禁忌：只做查表与格式化，不推导规则结果。
 */
using System.Linq;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Shared;

public sealed class ProjectionText(ILocalizer text)
{
    public string Principal(PlayerProjection projection, string id)
    {
        if (id == Principals.Player) return text.T("principal.player-1");
        var character = projection.Characters.FirstOrDefault(c => c.AgentId == id);
        if (character is not null) return character.Name;
        var faction = text.T("faction." + id);
        if (faction != "faction." + id) return faction;
        var source = text.T("source." + id);
        return source != "source." + id ? source : id;
    }

    public string Node(PlayerProjection projection, string? nodeId) =>
        nodeId is null ? text.T("people.unknown_location") : projection.Map.Nodes.FirstOrDefault(n => n.NodeId == nodeId)?.Name ?? nodeId;

    public string Faction(string factionId)
    {
        var name = text.T("faction." + factionId);
        return name == "faction." + factionId ? factionId : name;
    }

    /// <summary>设施显示名（内容包设施表）；未收录的设施原样显示 ID。</summary>
    public string Facility(string facilityId)
    {
        var name = text.T("facility." + facilityId);
        return name == "facility." + facilityId ? facilityId : name;
    }

    public string Stockpile(PlayerProjection projection, string stockpileId)
    {
        var stockpile = projection.Stockpiles.FirstOrDefault(s => s.StockpileId == stockpileId);
        return stockpile is null ? stockpileId : $"{Faction(stockpile.OwnerFactionId)} · {Node(projection, stockpile.NodeId)}";
    }

    public string Level(MeterLevel level) => text.T("hud.level." + Kebab(level));

    /// <summary>世界 tick → “第 N 日 HH:00”：以投影时钟当前的日与时为基准换算（1 tick = 1 小时），不假设 t0 的钟点。</summary>
    public string When(ClockView clock, int tick)
    {
        var absolute = System.Math.Max(0, ((clock.Day - 1) * 24) + clock.Hour + (tick - clock.WorldTick));
        return text.Format("time.when", (absolute / 24) + 1, absolute % 24);
    }

    /// <summary>相对时间：“还剩 5 小时” / “还剩 1 天 3 小时” / “3 小时前” / “已到期”。</summary>
    public string Remaining(int tick, int now)
    {
        var delta = tick - now;
        if (delta == 0) return text.T("time.now");
        var hours = System.Math.Abs(delta);
        var span = hours < 24 ? text.Format("time.hours", hours)
            : hours % 24 == 0 ? text.Format("time.days", hours / 24)
            : text.Format("time.days_hours", hours / 24, hours % 24);
        return delta > 0 ? text.Format("time.left", span) : text.Format("time.ago", span);
    }

    public string Allocation(WatergateAllocation allocation) => text.T("allocation." + Kebab(allocation));

    public string TaskType(TaskType type) => text.T("task.type." + Kebab(type));

    public string TaskStatus(TaskStatus status) => text.T("task.status." + Kebab(status));

    public string AgreementStatus(AgreementStatus status) => text.T("agreement.status." + Kebab(status));

    public string TermStatus(TermStatus status) => text.T("term.status." + Kebab(status));

    public string RoadStatus(RoadStatus status) => text.T("road.status." + Kebab(status));

    public string TeamStatus(TeamStatus status) => text.T("team.status." + Kebab(status));

    public string Stock(StockLevel level) => text.T("stock." + Kebab(level));

    public string Term(PlayerProjection projection, AgreementTerm term)
    {
        var obligor = Principal(projection, term.ObligorId);
        var kind = text.T("term.kind." + Kebab(term.Kind));
        var detail = term.Kind switch
        {
            TermKind.Deliver => $"{term.Amount} {text.T("hud." + Kebab(term.Resource ?? ResourceKind.Supply))} → {Stockpile(projection, term.ToStockpileId ?? string.Empty)}",
            TermKind.Escort or TermKind.GrantPassage => Road(projection, term.RoadId),
            TermKind.Rescue => term.GroupId ?? string.Empty,
            TermKind.ShareEvidence => $"{term.EvidenceId} → {Principal(projection, term.ToPrincipalId ?? string.Empty)}",
            TermKind.WaterAllocation => Allocation(term.Policy ?? WatergateAllocation.HarborFirst),
            TermKind.Delegate => Principal(projection, term.GranteeId ?? string.Empty),
            _ => string.Empty,
        };
        var deadline = term.ByTick is { } by ? text.Format("term.by", When(projection.Clock, by))
            : term.UntilTick is { } until ? text.Format("term.until", When(projection.Clock, until)) : string.Empty;
        return $"{kind}：{detail}（{text.T("term.obligor")} {obligor}{(deadline.Length > 0 ? " · " + deadline : string.Empty)}）";
    }

    public string Road(PlayerProjection projection, string? roadId)
    {
        var road = projection.Map.Roads.FirstOrDefault(r => r.RoadId == roadId);
        return road is null ? roadId ?? string.Empty : $"{Node(projection, road.FromNodeId)} — {Node(projection, road.ToNodeId)}";
    }

    public static string Kebab<TEnum>(TEnum value) where TEnum : struct, System.Enum =>
        System.Text.Json.JsonNamingPolicy.KebabCaseLower.ConvertName(value.ToString());
}
