/*
 * 核心职责：道路表——把投影里的道路排成“去向 / 行程 / 风险 / 状态”四列：状态用形状 + 颜色（开放、受限、关闭），
 *          风险按规则的 0/1/2 显示为“无 / 低 / 高”并着色，行程为服务端给出的名义小时数。
 * 交互契约：Build(theme, text, names, projection, roads, fromNodeId) 返回表格控件；给出 fromNodeId 时“去向”列显示另一端，
 *          否则显示“甲 — 乙”。地点页与派遣表单共用。
 * 约束与禁忌：只显示服务端给出的道路值，不推算路径、延误或受伤概率。
 */
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Shared;

public static class RoadTable
{
    public static Control Build(IUiTheme theme, ILocalizer text, ProjectionText names, PlayerProjection projection, IEnumerable<RoadView> roads,
        string? fromNodeId = null)
    {
        var table = UiTable.Create(theme, [text.T(fromNodeId is null ? "road.col.road" : "road.col.to"), text.T("road.col.travel"),
            text.T("road.col.risk"), text.T("road.col.status")]);
        foreach (var road in roads)
        {
            var (color, level) = StatusOf(road.Status);
            var label = fromNodeId is null
                ? $"{names.Node(projection, road.FromNodeId)} — {names.Node(projection, road.ToNodeId)}"
                : names.Node(projection, road.FromNodeId == fromNodeId ? road.ToNodeId : road.FromNodeId);
            var destination = UiKit.Row(UiKit.Scaled(theme, 8), StatusMark.Create(level, color, UiKit.Scaled(theme, 10)), table.Text(label));
            table.AddRow(destination, table.Mono(text.Format("road.travel_short", road.TravelTicks)),
                table.Text(text.T("road.risk." + Mathf.Clamp(road.Risk, 0, 2)), RiskColor(road.Risk)),
                table.Text(names.RoadStatus(road.Status), color.Lightened(0.1f), strong: true));
        }
        return table.Grid;
    }

    public static (Color Color, StatusLevel Level) StatusOf(RoadStatus status) => status switch
    {
        RoadStatus.Closed => (UiTokens.Critical, StatusLevel.Critical),
        RoadStatus.Restricted => (UiTokens.Strained, StatusLevel.Strained),
        _ => (UiTokens.Stable, StatusLevel.Stable),
    };

    public static Color RiskColor(int risk) => risk switch
    {
        <= 0 => UiTokens.TextMuted,
        1 => UiTokens.Strained.Lightened(0.2f),
        _ => UiTokens.Critical.Lightened(0.2f),
    };
}
