/*
 * 核心职责：派遣面板——选择公社可派遣的队伍与任务类型，按类型填写参数（运输的起终点与货物、护送的道路与时长、救援的对象与送往地点、
 *          修复的能源与供给库存、侦察的目标地点）、可选随队受邀者与出发延迟，生成 task.dispatch 意图。
 * 交互契约：队伍只列出投影中 delegatedToMe 的队伍；库存、道路、群体与地点选项都来自投影；默认值按目标地点预填。
 *          “路程与风险”区随队伍、任务类型与参数实时刷新：列出队伍所在地 → 取货点 → 目的地各段之间的直达公开道路（行程、风险、状态），
 *          给出直达段合计行程与最高风险；没有直达道路的段注明“路线由服务端规划”，途经关闭道路时警示。
 * 约束与禁忌：不预判能力、运力、路径或余额，被拒原因以回执为准；路程区只摆出公开道路数据与规则说明，不推算实际路线与抽样结果；
 *            群体 ID 只使用序章公开的伤员群体。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;

namespace WorldPrism.Player.Godot.Features.Actions;

public sealed class DispatchForm(ActionContext context, string? teamId, string? targetNodeId) : ActionForm(context)
{
    private const string PublicInjuredGroup = "grp-injured-migrants";
    private PlayerProjection _projection = null!;
    private List<TeamView> _teams = [];
    private OptionButton _team = null!;
    private OptionButton _type = null!;
    private VBoxContainer _params = null!;
    private Func<TaskParamsView?> _readParams = () => null;
    private Func<IReadOnlyList<string>> _waypoints = () => [];
    private VBoxContainer _route = null!;
    private readonly List<CheckBox> _invitees = [];
    private SpinBox _delay = null!;

    public override Control Build(PlayerProjection projection)
    {
        _projection = projection;
        var modal = ModalFrame.Create(Theme, Text.T("action.dispatch.title"), Context.Close, 680, kicker: Text.T("sidebar.tasks"));
        var body = ModalFrame.Body(modal);
        _teams = projection.Teams.Where(t => t.DelegatedToMe).OrderBy(t => t.TeamId).ToList();
        _team = Options(_teams, t => $"{Context.Names.Faction(t.OwnerFactionId)} · {Context.Names.Node(projection, t.NodeId)} · {Context.Names.TeamStatus(t.Status)}", t => t.TeamId == teamId);
        var types = Enum.GetValues<TaskType>();
        _type = Options(types, t => Context.Names.TaskType(t), t => t == SuggestedType());
        _type.ItemSelected += _ => RebuildParams();
        _team.ItemSelected += _ => RefreshRoute();
        body.AddChild(Grid(Field(Text.T("action.dispatch.team"), _team), Field(Text.T("action.dispatch.type"), _type)));
        _params = UiKit.Column(S(16));
        body.AddChild(_params);
        _route = UiKit.Column(S(8));
        body.AddChild(Field(Text.T("action.dispatch.route"), _route));
        RebuildParams();

        var flow = new HFlowContainer();
        flow.AddThemeConstantOverride("h_separation", S(18));
        flow.AddThemeConstantOverride("v_separation", S(4));
        foreach (var person in projection.Characters.Where(c => c.FactionId == (projection.Campaign?.FactionId ?? "human-neutral")).OrderBy(c => c.AgentId))
        {
            var check = new CheckBox { Text = person.Name, Disabled = person.Injured, TooltipText = person.Role };
            check.SetMeta("agent_id", person.AgentId);
            _invitees.Add(check);
            flow.AddChild(check);
        }
        body.AddChild(Field(Text.T("action.dispatch.invitees"), flow));
        _delay = new SpinBox { MinValue = 1, MaxValue = 6, Step = 1, Value = 1, AllowGreater = false };
        body.AddChild(Grid(Field(Text.T("action.dispatch.depart_after"), _delay), UiKit.Spacer()));
        body.AddChild(Rule.Horizontal());
        body.AddChild(Note(Text.T("action.dispatch.note")));
        Footer(modal, "action.dispatch.submit", BuildIntent, icon: IconGlyph.Dispatch);
        return modal;
    }

    private TaskType SuggestedType() => targetNodeId switch
    {
        "archive" => TaskType.Scout,
        "pass" => TaskType.Rescue,
        "orchard" or "anchor" or "watergate" => TaskType.Transport,
        _ => TaskType.Transport,
    };

    private void RebuildParams()
    {
        UiKit.ClearChildren(_params);
        var type = Enum.GetValues<TaskType>()[_type.Selected];
        var stockpiles = _projection.Stockpiles.OrderBy(s => s.StockpileId).ToList();
        var mine = stockpiles.Where(s => s.Delegation is not null).ToList();
        string StockLabel(StockpileView s) => Context.Names.Stockpile(_projection, s.StockpileId);
        switch (type)
        {
            case TaskType.Transport:
                var from = Options(mine, StockLabel);
                var to = Options(stockpiles, StockLabel, s => s.NodeId == targetNodeId && s.Delegation is null);
                var supply = Amount();
                var energy = Amount();
                var medical = Amount();
                _params.AddChild(Grid(Field(Text.T("action.dispatch.from"), from), Field(Text.T("action.dispatch.to"), to)));
                var cargo = UiKit.Row(S(14), Mini(Text.T("hud.supply"), supply), Mini(Text.T("hud.energy"), energy), Mini(Text.T("hud.medical"), medical));
                _params.AddChild(Field(Text.T("action.dispatch.cargo"), cargo));
                Watch(from, to);
                _waypoints = () => [.. Pick(mine, from).Select(s => s.NodeId), .. Pick(stockpiles, to).Select(s => s.NodeId)];
                _readParams = () => mine.Count == 0 ? null : new TaskParamsView(
                    FromStockpileId: mine[from.Selected].StockpileId,
                    ToStockpileId: stockpiles[to.Selected].StockpileId,
                    Cargo: new ResourceAmounts((int)supply.Value, (int)energy.Value, (int)medical.Value));
                break;
            case TaskType.Escort:
                var roads = _projection.Map.Roads.ToList();
                var road = Options(roads, r => $"{Context.Names.Road(_projection, r.RoadId)} · {Context.Names.RoadStatus(r.Status)}",
                    r => r.FromNodeId == targetNodeId || r.ToNodeId == targetNodeId);
                var duration = new SpinBox { MinValue = 6, MaxValue = 24, Step = 1, Value = 12 };
                _params.AddChild(Grid(Field(Text.T("action.dispatch.road"), road), Field(Text.T("action.dispatch.duration"), duration)));
                Watch(road);
                _waypoints = () => Pick(roads, road).SelectMany(r => new[] { r.FromNodeId, r.ToNodeId }).ToList();
                _readParams = () => new TaskParamsView(RoadId: roads[road.Selected].RoadId, DurationTicks: (int)duration.Value);
                break;
            case TaskType.Rescue:
                var hospitals = _projection.Map.Nodes.Where(n => n.Facilities.Any(f => f is "field-hospital" or "clinic")).ToList();
                var toNode = Options(hospitals, n => n.Name);
                var medicalStock = Options(stockpiles, StockLabel, s => s.Delegation is not null);
                var group = new LineEdit { Text = PublicInjuredGroup, Editable = false };
                group.AddThemeFontOverride("font", Theme.MonoFont);
                _params.AddChild(Field(Text.T("action.dispatch.group"), group));
                _params.AddChild(Grid(Field(Text.T("action.dispatch.to_node"), toNode), Field(Text.T("action.dispatch.medical"), medicalStock)));
                Watch(toNode);
                _waypoints = () => Pick(hospitals, toNode).Select(n => n.NodeId).ToList();
                _readParams = () => hospitals.Count == 0 ? null : new TaskParamsView(GroupId: PublicInjuredGroup, ToNodeId: hospitals[toNode.Selected].NodeId,
                    MedicalStockpileId: stockpiles[medicalStock.Selected].StockpileId);
                break;
            case TaskType.Repair:
                var energyStock = Options(stockpiles, StockLabel, s => s.Delegation is not null);
                var supplyStock = Options(stockpiles, StockLabel, s => s.Delegation is not null);
                _params.AddChild(Grid(Field(Text.T("action.dispatch.energy"), energyStock), Field(Text.T("action.dispatch.supply"), supplyStock)));
                var relay = _projection.Map.Nodes.Where(n => n.Facilities.Contains("relay")).Select(n => n.NodeId).ToList();
                _waypoints = () => relay;
                _readParams = () => new TaskParamsView(Target: "relay", EnergyStockpileId: stockpiles[energyStock.Selected].StockpileId,
                    SupplyStockpileId: stockpiles[supplyStock.Selected].StockpileId);
                break;
            case TaskType.Scout:
                var nodes = _projection.Map.Nodes.ToList();
                var node = Options(nodes, n => n.Name, n => n.NodeId == targetNodeId);
                _params.AddChild(Grid(Field(Text.T("action.dispatch.node"), node), UiKit.Spacer()));
                Watch(node);
                _waypoints = () => Pick(nodes, node).Select(n => n.NodeId).ToList();
                _readParams = () => new TaskParamsView(NodeId: nodes[node.Selected].NodeId);
                break;
        }
        RefreshRoute();
    }

    private void Watch(params OptionButton[] options)
    {
        foreach (var option in options) option.ItemSelected += _ => RefreshRoute();
    }

    private static IEnumerable<T> Pick<T>(IReadOnlyList<T> items, OptionButton option) =>
        option.Selected >= 0 && option.Selected < items.Count ? [items[option.Selected]] : [];

    /// <summary>
    /// 路程与风险：队伍所在地 → 各途经点之间，只摆出直达的公开道路；没有直达道路的段注明由服务端规划路线。
    /// 风险说明取自规则（每级约 15% 延误 2 小时、5% 有人受伤；护送中的道路不抽样），不做抽样预测。
    /// </summary>
    private void RefreshRoute()
    {
        if (_route is null) return;
        UiKit.ClearChildren(_route);
        if (_teams.Count == 0 || _team.Selected < 0)
        {
            _route.AddChild(Note(Text.T("action.dispatch.route_no_team")));
            return;
        }
        var stops = new List<string> { _teams[_team.Selected].NodeId };
        foreach (var stop in _waypoints())
            if (stops[^1] != stop) stops.Add(stop);
        if (stops.Count == 1)
        {
            _route.AddChild(Note(Text.T("action.dispatch.route_here"), IconGlyph.Site));
            return;
        }
        var roads = new List<RoadView>();
        var missing = new List<string>();
        for (var index = 1; index < stops.Count; index++)
        {
            var (a, b) = (stops[index - 1], stops[index]);
            var direct = _projection.Map.Roads.Where(r => (r.FromNodeId == a && r.ToNodeId == b) || (r.FromNodeId == b && r.ToNodeId == a))
                .OrderBy(r => r.Status).ThenBy(r => r.TravelTicks).FirstOrDefault();
            if (direct is null) missing.Add(Text.Format("action.dispatch.route_gap", Context.Names.Node(_projection, a), Context.Names.Node(_projection, b)));
            else roads.Add(direct);
        }
        if (roads.Count > 0)
        {
            _route.AddChild(RoadTable.Build(Theme, Text, Context.Names, _projection, roads));
            var summary = Text.Format("action.dispatch.route_total", roads.Sum(r => r.TravelTicks), Text.T("road.risk." + Mathf.Clamp(roads.Max(r => r.Risk), 0, 2)));
            _route.AddChild(Note(summary, IconGlyph.Clock, roads.Max(r => r.Risk) > 0 ? RoadTable.RiskColor(roads.Max(r => r.Risk)) : null));
        }
        foreach (var gap in missing) _route.AddChild(Note(gap, IconGlyph.Info));
        if (roads.Any(r => r.Status == RoadStatus.Closed)) _route.AddChild(Note(Text.T("action.dispatch.route_closed"), IconGlyph.Warning, UiTokens.Critical.Lightened(0.2f)));
        if (roads.Any(r => r.Risk > 0)) _route.AddChild(Note(Text.T("action.dispatch.route_risk_rule"), IconGlyph.Info));
    }

    /// <summary>货物数量小字段：资源名在左、数量框在右。</summary>
    private Control Mini(string label, SpinBox spin)
    {
        spin.CustomMinimumSize = new Vector2(S(96), S(44));
        var name = UiKit.Small(Theme, label, UiTokens.TextSecondary, false);
        name.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        return UiKit.Row(S(8), name, spin);
    }

    private static SpinBox Amount() => new() { MinValue = 0, MaxValue = 99, Step = 1, Value = 0 };

    private PlayerIntent? BuildIntent()
    {
        if (_teams.Count == 0 || _team.Selected < 0) return null;
        var parameters = _readParams();
        if (parameters is null) return null;
        var invitees = _invitees.Where(c => c.ButtonPressed).Select(c => c.GetMeta("agent_id").AsString()).ToList();
        return new DispatchTaskIntent(Enum.GetValues<TaskType>()[_type.Selected], _teams[_team.Selected].TeamId, parameters, invitees,
            (int)_delay.Value);
    }
}
