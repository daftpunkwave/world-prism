/*
 * 核心职责：证据页签——玩家持有知识授权的证据条目：标题、来源（开局所知 / 他人分享 / 侦察发现）、正文、编号，以及“出示证据”入口。
 * 交互契约：“出示证据”打开分享面板并预选该证据；只显示投影 notebook 中的条目。
 * 约束与禁忌：秘密不进入玩家投影，因此这里不会出现秘密；客户端不判断证据真伪。
 */
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class NotebookTab(SidebarContext context) : SidebarTab(context)
{
    public override string TitleKey => "sidebar.notebook";

    public override IconGlyph Icon => IconGlyph.Evidence;

    public override int? Count(PlayerProjection projection) => projection.Notebook.Count;

    public override bool Accepts(SelectionTarget target) => target.Kind == SelectionKind.Evidence;

    /// <summary>证据条目与“分享”键的可用状态不变就不重建（证据页不显示时间）。</summary>
    public override object RenderKey(PlayerProjection projection) => (projection.Notebook, Context.CanAct);

    public override Control? Render(VBoxContainer container, PlayerProjection projection)
    {
        if (projection.Notebook.Count == 0) container.AddChild(Empty("empty.notebook"));
        container.AddChild(UiKit.Gap(0, S(4)));
        foreach (var entry in projection.Notebook)
        {
            var sourceKey = "notebook.source." + entry.Source;
            var source = Text.T(sourceKey);
            var row = Row(false, null, UiTokens.Verdigris);
            var title = UiKit.Title(Theme, entry.Title, UiTokens.SizeSubheading + 1, strong: true);
            title.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            title.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            var column = UiKit.Column(S(8),
                UiKit.Row(S(10), title, UiKit.Chip(Theme, source == sourceKey ? entry.Source : source, UiTokens.Verdigris)),
                UiKit.Small(Theme, entry.Body, UiTokens.TextSecondary));
            var id = UiKit.Mono(Theme, entry.EvidenceId.ToUpperInvariant(), UiTokens.TextMuted, UiTokens.SizeMicro);
            id.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            var share = UiKit.Ghost(Theme, Text.T("notebook.share"), () => Context.Actions.OpenShareEvidence(entry.EvidenceId), IconGlyph.Evidence);
            share.Disabled = !Context.CanAct;
            column.AddChild(UiKit.Row(S(8), id, share));
            row.AddChild(column);
            container.AddChild(row);
        }
        return null;
    }
}
