/*
 * 核心职责：人物页签——按“本派支持者 / 四派党魁 / 外域”分组列出投影中的人物；未选中时是两行紧凑卡（名字 · 派系 · 状态 / 职责 · 所在），
 *          选中后展开公开主张与动作；组内按紧迫度排序（受伤 > 正在回应 > 其余按 ID）。
 * 交互契约：点击条目选中人物并让镜头飞向其展示位置；选中后出现“在地图上查看”与“交谈”，交谈打开对话面板；双击条目直接交谈。
 * 约束与禁忌：只显示投影给出的公开字段；不显示态势、记忆或任何私密信息。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class PeopleTab(SidebarContext context) : SidebarTab(context)
{
    public override string TitleKey => "sidebar.people";

    public override IconGlyph Icon => IconGlyph.People;

    public override int? Count(PlayerProjection projection) => projection.Characters.Count;

    public override bool Accepts(SelectionTarget target) => target.Kind == SelectionKind.Character;

    /// <summary>人物、等待回话、玩家派系与地图不变就保留列表；伤期标签原位刷新，不因时钟重建人物行。</summary>
    public override object RenderKey(PlayerProjection projection) =>
        (projection.Characters, projection.AwaitingReplyFrom, projection.Campaign?.FactionId, projection.Map);

    public override Control? Render(VBoxContainer container, PlayerProjection projection)
    {
        Control? focused = null;
        var playerFaction = projection.Campaign?.FactionId ?? "human-neutral";
        var awaiting = projection.AwaitingReplyFrom.ToHashSet();
        var groups = new (string Key, IEnumerable<CharacterView> People)[]
        {
            ("people.supporters", projection.Characters.Where(c => c.FactionId == playerFaction)),
            ("people.leaders", projection.Characters.Where(c => c.FactionId.StartsWith("human-", StringComparison.Ordinal) && c.FactionId != playerFaction)),
            ("people.frontier", projection.Characters.Where(c => c.FactionId.StartsWith("species-", StringComparison.Ordinal))),
        };
        foreach (var (key, people) in groups)
        {
            var list = people.OrderByDescending(c => c.Injured).ThenByDescending(c => awaiting.Contains(c.AgentId)).ThenBy(c => c.AgentId).ToList();
            if (list.Count == 0) continue;
            container.AddChild(Section(Text.T(key), list.Count));
            foreach (var person in list)
            {
                var row = PersonRow(projection, person, awaiting.Contains(person.AgentId));
                container.AddChild(row);
                if (Context.Selection.Current is { Kind: SelectionKind.Character } selected && selected.Id == person.AgentId) focused = row;
            }
        }
        if (projection.Characters.Count == 0) container.AddChild(Empty());
        return focused;
    }

    private Control PersonRow(PlayerProjection projection, CharacterView person, bool awaiting)
    {
        var selected = Context.Selection.Current is { Kind: SelectionKind.Character } current && current.Id == person.AgentId;
        var color = Theme.FactionColor(person.FactionId);
        var row = Row(selected, () => Select(person), color);
        var column = UiKit.Column(S(selected ? 5 : 3));
        column.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;

        var name = UiKit.Title(Theme, person.Name, UiTokens.SizeSubheading, strong: true);
        var faction = UiKit.Text(Theme, Context.Names.Faction(person.FactionId), UiFontRole.SansMedium, UiTokens.SizeLabel, color.Lightened(0.25f));
        faction.SizeFlagsVertical = Control.SizeFlags.ShrinkEnd;
        var header = UiKit.Row(S(10), name, faction, UiKit.Spacer());
        if (person.Injured)
            header.AddChild(TimeChip(projection, current => person.InjuredUntilTick is { } until
                ? Text.Format("people.injured_until", Context.Names.Remaining(until, current.Clock.WorldTick)) : Text.T("people.injured"), UiTokens.Critical, IconGlyph.Warning));
        if (awaiting) header.AddChild(UiKit.Chip(Theme, Text.T("people.awaiting"), UiTokens.Sodium));
        column.AddChild(header);
        // 第二行：职责 · 所在（单行，超长省略）；完整信息在选中后展开。
        var detail = UiKit.Small(Theme, $"{person.Role}  ·  {Context.Names.Node(projection, person.NodeId)}", UiTokens.TextSecondary, false);
        detail.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        detail.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
        detail.ClipText = !selected;
        if (selected) detail.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        column.AddChild(detail);
        if (selected && !string.IsNullOrWhiteSpace(person.PublicClaim))
        {
            var claim = UiKit.Small(Theme, $"「{person.PublicClaim}」", UiTokens.Verdigris.Lightened(0.15f));
            claim.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            column.AddChild(UiKit.Row(S(10), UiKit.Kicker(Theme, Text.T("people.claim"), UiTokens.TextMuted, UiTokens.SizeMicro), claim));
        }
        if (selected)
        {
            column.AddChild(UiKit.Gap(0, S(4)));
            column.AddChild(Actions(
                Small(Text.T("people.locate"), () => Locate(person), icon: IconGlyph.Locate),
                Small(Text.T("people.talk"), () => Context.Selection.OpenConversation(person.AgentId), icon: IconGlyph.Send, primary: true)));
        }
        var portrait = CharacterArt.Portrait(person.AgentId, color, S(selected ? 42 : 36), selected);
        row.AddChild(UiKit.Row(S(12), portrait, column));
        row.GuiInput += input =>
        {
            if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true, DoubleClick: true })
                Context.Selection.OpenConversation(person.AgentId);
        };
        return row;
    }

    private void Select(CharacterView person)
    {
        Context.Selection.Select(new SelectionTarget(SelectionKind.Character, person.AgentId));
        Locate(person);
    }

    private void Locate(CharacterView person)
    {
        if (Context.Scene.ActorPosition(new SelectionTarget(SelectionKind.Character, person.AgentId)) is { } position)
            Context.Camera.FocusOn(position + new Vector3(0, 1.2f, 0), 46f);
    }
}
