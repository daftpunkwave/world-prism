/*
 * 核心职责：收件页签——按送达时刻倒序列出消息、公开广播与传闻（传闻标注类别与来源），标题主动作为“公开广播”。
 * 交互契约：条目来自投影 inbox；发件人为人物时点击条目选中该人物并打开对话。
 * 约束与禁忌：传闻原样显示并标注类别，客户端不判断真假；不显示未送达的消息。
 */
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class InboxTab(SidebarContext context) : SidebarTab(context)
{
    public override string TitleKey => "sidebar.inbox";

    public override IconGlyph Icon => IconGlyph.Inbox;

    public override TabAction? HeaderAction => new("action.broadcast.title", IconGlyph.Broadcast, () => Context.Actions.OpenBroadcast());

    public override int? Count(PlayerProjection projection) => projection.Inbox.Count;

    /// <summary>消息与发件人不变时保留条目，相对送达时间只更新标签。</summary>
    public override object RenderKey(PlayerProjection projection) => (projection.Inbox, projection.Characters);

    public override Control? Render(VBoxContainer container, PlayerProjection projection)
    {
        if (projection.Inbox.Count == 0) container.AddChild(Empty("empty.inbox"));
        container.AddChild(UiKit.Gap(0, S(4)));
        foreach (var entry in projection.Inbox.Reverse())
        {
            var (color, kindKey, icon) = entry.Kind switch
            {
                InboxKind.Broadcast => (UiTokens.Sodium, "inbox.broadcast", IconGlyph.Broadcast),
                InboxKind.Rumor => (UiTokens.Lantern, "inbox.rumor", IconGlyph.Info),
                _ => (UiTokens.Verdigris, "inbox.message", IconGlyph.Inbox),
            };
            var isCharacter = projection.Characters.Any(c => c.AgentId == entry.SourceId);
            var row = Row(false, isCharacter ? () =>
            {
                Context.Selection.Select(new SelectionTarget(SelectionKind.Character, entry.SourceId));
                Context.Selection.OpenConversation(entry.SourceId);
            } : null, color);
            var from = UiKit.Text(Theme, Text.Format("inbox.from", Context.Names.Principal(projection, entry.SourceId)), UiFontRole.SansMedium, UiTokens.SizeSmall, UiTokens.TextPrimary);
            from.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            from.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
            var header = UiKit.Row(S(8), UiKit.Chip(Theme, Text.T(kindKey), color, icon: icon), from,
                TimeLabel(UiKit.Mono(Theme, Context.Names.Remaining(entry.WorldTick, projection.Clock.WorldTick), UiTokens.TextMuted, UiTokens.SizeMicro),
                    current => Context.Names.Remaining(entry.WorldTick, current.Clock.WorldTick)));
            var body = UiKit.Body(Theme, entry.Text, entry.Kind == InboxKind.Rumor ? UiTokens.TextSecondary : UiTokens.TextPrimary, true, UiTokens.SizeSmall + 1);
            row.AddChild(UiKit.Column(S(8), header, body));
            container.AddChild(row);
        }
        return null;
    }
}
