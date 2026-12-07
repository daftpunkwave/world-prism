/*
 * 核心职责：地点页签——六处地点的条目：名称、在场人数与队伍数、设施；选中后展开相连道路表（去向、行程、风险、状态）、
 *          库存点表（所属、供给、能源、医疗：等级或委托精确值）、在场队伍与人物，以及“镜头飞往”“派遣到此”。
 * 交互契约：点击条目选中地点并飞向其焦点；“派遣到此”打开派遣面板并预选目标地点；选中队伍时在本页高亮所在地点。
 * 约束与禁忌：库存只显示投影允许的等级或精确值；道路状态只显示服务端给出的值。
 */
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class SitesTab(SidebarContext context) : SidebarTab(context)
{
    public override string TitleKey => "sidebar.sites";

    public override IconGlyph Icon => IconGlyph.Site;

    public override int? Count(PlayerProjection projection) => projection.Map.Nodes.Count;

    public override bool Accepts(SelectionTarget target) => target.Kind is SelectionKind.Node or SelectionKind.Team;

    /// <summary>地点、道路、在场实体与库存未变化时保留列表；委托到期文字单独原位刷新。</summary>
    public override object RenderKey(PlayerProjection projection) =>
        (projection.Map, projection.Characters, projection.Teams, projection.Stockpiles, Context.CanAct);

    public override Control? Render(VBoxContainer container, PlayerProjection projection)
    {
        Control? focused = null;
        var selectedNode = Context.Selection.Current switch
        {
            { Kind: SelectionKind.Node } node => node.Id,
            { Kind: SelectionKind.Team } team => projection.Teams.FirstOrDefault(t => t.TeamId == team.Id)?.NodeId,
            _ => null,
        };
        container.AddChild(UiKit.Gap(0, S(6)));
        foreach (var node in projection.Map.Nodes)
        {
            var selected = node.NodeId == selectedNode;
            var row = Row(selected, () => Select(node.NodeId), selected ? null : UiTokens.Frost with { A = 0.35f });
            var column = UiKit.Column(S(6));
            column.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            var people = projection.Characters.Count(c => c.NodeId == node.NodeId);
            var teams = projection.Teams.Count(t => t.NodeId == node.NodeId);
            var header = UiKit.Row(S(10), UiKit.Title(Theme, node.Name, UiTokens.SizeSubheading + 1, strong: true), UiKit.Spacer(),
                Count(IconGlyph.Person, people), Count(IconGlyph.Team, teams));
            column.AddChild(header);
            column.AddChild(UiKit.Small(Theme, string.Join(" · ", node.Facilities.Select(Context.Names.Facility)), UiTokens.TextSecondary));
            if (selected) RenderDetail(column, projection, node);
            var marker = UiIcons.View(IconGlyph.Site, S(22), selected ? UiTokens.Sodium : UiTokens.TextMuted);
            marker.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
            row.AddChild(UiKit.Row(S(14), marker, column));
            container.AddChild(row);
            if (selected) focused = row;
        }
        return focused;
    }

    private Control Count(IconGlyph icon, int value) =>
        UiKit.Row(S(4), UiIcons.View(icon, S(15), UiTokens.TextMuted), UiKit.Mono(Theme, value.ToString(), value > 0 ? UiTokens.TextPrimary : UiTokens.TextMuted, UiTokens.SizeMicro + 1));

    private void RenderDetail(VBoxContainer column, PlayerProjection projection, MapNodeView node)
    {
        column.AddChild(UiKit.Gap(0, S(4)));
        column.AddChild(UiKit.SectionHeader(Theme, Text.T("sites.roads")));
        column.AddChild(RoadTable.Build(Theme, Text, Context.Names, projection,
            projection.Map.Roads.Where(r => r.FromNodeId == node.NodeId || r.ToNodeId == node.NodeId), node.NodeId));
        var stockpiles = projection.Stockpiles.Where(s => s.NodeId == node.NodeId).ToList();
        if (stockpiles.Count > 0)
        {
            column.AddChild(UiKit.Gap(0, S(2)));
            column.AddChild(UiKit.SectionHeader(Theme, Text.T("sites.stockpiles")));
            // 库存表：精确值（委托给我方的库存）用等宽数字，其余只显示等级；短缺标红、有余量标绿。
            var table = UiTable.Create(Theme, [Text.T("stock.owner"), Text.T("hud.supply"), Text.T("hud.energy"), Text.T("hud.medical")]);
            foreach (var stockpile in stockpiles)
            {
                Control Cell(int? exact, StockLevel level) => exact is { } value
                    ? table.Mono(value.ToString(), UiTokens.TextPrimary)
                    : table.Text(Context.Names.Stock(level), level switch
                    {
                        StockLevel.Scarce => UiTokens.Critical.Lightened(0.2f),
                        StockLevel.Surplus => UiTokens.Stable.Lightened(0.15f),
                        _ => UiTokens.TextSecondary,
                    });
                var owner = table.Text(Context.Names.Faction(stockpile.OwnerFactionId), Theme.FactionColor(stockpile.OwnerFactionId).Lightened(0.25f), strong: true);
                table.AddRow(owner, Cell(stockpile.Amounts?.Supply, stockpile.SupplyLevel), Cell(stockpile.Amounts?.Energy, stockpile.EnergyLevel),
                    Cell(stockpile.Amounts?.Medical, stockpile.MedicalLevel));
            }
            column.AddChild(table.Grid);
            foreach (var stockpile in stockpiles)
            {
                if (stockpile.Delegation is not { } delegation) continue;
                string DescribeDelegation(PlayerProjection current) =>
                    $"{Text.T("hud.delegation")}  {delegation.Remaining.Supply} / {delegation.Remaining.Energy} / {delegation.Remaining.Medical} · {Text.Format("stock.delegation_until", Context.Names.Remaining(delegation.UntilTick, current.Clock.WorldTick))}";
                column.AddChild(TimeLabel(UiKit.Small(Theme, DescribeDelegation(projection), UiTokens.Sodium), DescribeDelegation));
            }
        }
        var teams = projection.Teams.Where(t => t.NodeId == node.NodeId).ToList();
        if (teams.Count > 0)
        {
            column.AddChild(UiKit.Gap(0, S(2)));
            column.AddChild(UiKit.SectionHeader(Theme, Text.T("sites.teams")));
            foreach (var team in teams)
            {
                var label = UiKit.Small(Theme, $"{Context.Names.Faction(team.OwnerFactionId)} · {Context.Names.TeamStatus(team.Status)}", UiTokens.TextPrimary, false);
                var row = UiKit.Row(S(8), UiIcons.View(IconGlyph.Team, S(16), Theme.FactionColor(team.OwnerFactionId)), label);
                if (team.DelegatedToMe)
                {
                    row.AddChild(UiKit.Chip(Theme, Text.T("team.delegated"), UiTokens.Sodium));
                    row.AddChild(UiKit.Spacer());
                    row.AddChild(Small(Text.T("tasks.dispatch_new"), () => Context.Actions.OpenDispatch(team.TeamId), Context.CanAct && team.Status == TeamStatus.Idle, IconGlyph.Dispatch));
                }
                column.AddChild(row);
            }
        }
        var present = projection.Characters.Where(c => c.NodeId == node.NodeId).Select(c => c.Name).ToList();
        if (present.Count > 0) column.AddChild(KeyValue(Text.T("sites.people"), string.Join("、", present)));
        column.AddChild(UiKit.Gap(0, S(4)));
        column.AddChild(Actions(
            Small(Text.T("sites.focus"), () => Focus(node.NodeId), icon: IconGlyph.Locate),
            Small(Text.T("sites.dispatch_here"), () => Context.Actions.OpenDispatch(null, node.NodeId), Context.CanAct, IconGlyph.Dispatch, primary: true)));
    }

    private void Select(string nodeId)
    {
        Context.Selection.Select(new SelectionTarget(SelectionKind.Node, nodeId));
        Focus(nodeId);
    }

    private void Focus(string nodeId)
    {
        if (Context.Stage.Sites.TryGetValue(nodeId, out var site)) Context.Camera.FocusOn(site.Focus, site.HitRadius * 2.6f);
    }
}
