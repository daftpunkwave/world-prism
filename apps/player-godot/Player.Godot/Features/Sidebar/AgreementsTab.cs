/*
 * 核心职责：协议页签——以“纸层”文书卡呈现玩家为当事人的协议：状态（宋体）、版本、当事人、逐条条款与履约标记、提案到期 tick，以及回应入口。
 * 交互契约：待回应且玩家未提出的提案显示“回应”；标题主动作“提出协议”打开协议面板。履约与违约只来自投影的条款状态。
 * 约束与禁忌：客户端不判定履约；纸层用于“这件事要被签下来”的语义，不用于普通信息。
 */
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class AgreementsTab(SidebarContext context) : SidebarTab(context)
{
    public override string TitleKey => "sidebar.agreements";

    public override IconGlyph Icon => IconGlyph.Agreement;

    public override TabAction? HeaderAction => new("agreements.new", IconGlyph.Propose, () => Context.Actions.OpenAgreement());

    public override int? Count(PlayerProjection projection) => projection.Agreements.Count;

    public override bool Accepts(SelectionTarget target) => target.Kind == SelectionKind.Agreement;

    /// <summary>文书结构与履约标记只随协议数据变化；条款日期与提案到期文字原位刷新。</summary>
    public override object RenderKey(PlayerProjection projection) =>
        (projection.Agreements, projection.Characters, projection.Stockpiles, projection.Map, Context.CanAct);

    public override Control? Render(VBoxContainer container, PlayerProjection projection)
    {
        if (projection.Agreements.Count == 0) container.AddChild(Empty("empty.agreements", "empty.agreements.action", () => Context.Actions.OpenAgreement(), IconGlyph.Propose));
        Control? focused = null;
        container.AddChild(UiKit.Gap(0, S(6)));
        foreach (var agreement in projection.Agreements.OrderByDescending(a => a.Status == AgreementStatus.Proposed).ThenByDescending(a => a.ExpiresAtTick))
        {
            var card = UiKit.Margin(Paper(projection, agreement), S(16), S(8), S(14), S(8));
            container.AddChild(card);
            if (Context.Selection.Current is { Kind: SelectionKind.Agreement } selected && selected.Id == agreement.AgreementId) focused = card;
        }
        return focused;
    }

    private Control Paper(PlayerProjection projection, AgreementView agreement)
    {
        var paper = UiKit.PaperPanel(Theme, creased: false, padH: 22, padV: 20, elevated: false);
        var column = UiKit.Column(S(8));
        paper.AddChild(column);
        var statusColor = agreement.Status switch
        {
            AgreementStatus.Active or AgreementStatus.Fulfilled => UiTokens.InkGreen,
            AgreementStatus.Breached or AgreementStatus.Rejected => UiTokens.Seal,
            AgreementStatus.Proposed => UiTokens.InkAmber,
            _ => UiTokens.InkSoft,
        };
        var status = UiKit.PaperText(Theme, Context.Names.AgreementStatus(agreement.Status), UiTokens.SizeSubheading + 1, serif: true, color: statusColor, wrap: false);
        status.AddThemeFontOverride("font", Theme.Font(UiFontRole.SerifStrong));
        var header = UiKit.Row(S(8), UiIcons.View(IconGlyph.Seal, S(18), statusColor), status, UiKit.Spacer(),
            UiKit.PaperText(Theme, Text.Format("agreements.version", agreement.Version), UiTokens.SizeLabel, color: UiTokens.InkSoft, wrap: false));
        column.AddChild(header);
        column.AddChild(UiKit.PaperText(Theme, $"{Text.T("agreements.parties")}　{string.Join("、", agreement.Parties.Select(p => Context.Names.Principal(projection, p)))}",
            UiTokens.SizeLabel + 1, color: UiTokens.InkSoft));
        column.AddChild(Rule.Horizontal(UiTokens.InkRule));
        var index = 1;
        foreach (var term in agreement.Terms)
        {
            var (icon, color) = term.Status switch
            {
                TermStatus.Fulfilled => (IconGlyph.Check, UiTokens.InkGreen),
                TermStatus.Breached => (IconGlyph.Close, UiTokens.Seal),
                _ => (IconGlyph.None, UiTokens.Ink),
            };
            var number = UiKit.Mono(Theme, index.ToString("00"), UiTokens.InkSoft, UiTokens.SizeMicro);
            number.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
            var text = TimeLabel(UiKit.PaperText(Theme, Context.Names.Term(projection, term.Term), UiTokens.SizeSmall, color: color),
                current => Context.Names.Term(current, term.Term));
            text.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            var line = UiKit.Row(S(10), number, text);
            if (icon != IconGlyph.None) line.AddChild(UiIcons.View(icon, S(16), color));
            column.AddChild(line);
            index++;
        }
        if (agreement.Status == AgreementStatus.Proposed)
        {
            column.AddChild(Rule.Horizontal(UiTokens.InkRule));
            var expires = UiKit.Row(S(8), UiIcons.View(IconGlyph.Clock, S(15), UiTokens.InkSoft),
                TimeLabel(UiKit.PaperText(Theme, Text.Format("agreements.expires", Context.Names.Remaining(agreement.ExpiresAtTick, projection.Clock.WorldTick)),
                    UiTokens.SizeLabel + 1, color: UiTokens.InkSoft, wrap: false),
                    current => Text.Format("agreements.expires", Context.Names.Remaining(agreement.ExpiresAtTick, current.Clock.WorldTick))));
            if (agreement.ProposerId != Principals.Player)
            {
                expires.AddChild(UiKit.Spacer());
                var respond = UiKit.Button(Theme, Text.T("agreements.respond"), () => Context.Actions.OpenRespond(agreement.AgreementId), primary: true, icon: IconGlyph.Propose);
                respond.CustomMinimumSize = new Vector2(0, S(38));
                respond.Disabled = !Context.CanAct;
                expires.AddChild(respond);
            }
            column.AddChild(expires);
        }
        return paper;
    }
}
