/*
 * 核心职责：四个轻量行动面板——回应协议（纸层文书：接受/拒绝/还价）、出示证据（证据与受众）、公开广播（正文与不可收回警示）、水闸分配（三档政策）。
 * 交互契约：选项来自授权投影；还价复用协议面板的条款编辑器；提交经 ActionContext.Submit 统一处理回执。
 * 约束与禁忌：广播会公开发布且无法收回，面板必须明确提示；不在客户端判断政策效果。
 */
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Actions;

public sealed class RespondForm(ActionContext context, string agreementId) : ActionForm(context)
{
    public override Control Build(PlayerProjection projection)
    {
        var agreement = projection.Agreements.FirstOrDefault(a => a.AgreementId == agreementId);
        var modal = ModalFrame.Create(Theme, Text.T("action.respond.title"), Context.Close, 680, paper: true, kicker: Text.T("sidebar.agreements"),
            seal: PaperSeal.Agreement);
        var body = ModalFrame.Body(modal);
        if (agreement is null)
        {
            body.AddChild(Note(Text.T("reason.agreement-not-open"), IconGlyph.Warning, UiTokens.Seal, paper: true));
            return modal;
        }
        body.AddChild(UiKit.Row(S(12), UiKit.Kicker(Theme, Text.T("agreements.parties"), UiTokens.InkSoft),
            UiKit.PaperText(Theme, string.Join("、", agreement.Parties.Select(p => Context.Names.Principal(projection, p))), UiTokens.SizeSmall + 1, wrap: false)));
        body.AddChild(Rule.Horizontal(UiTokens.InkRule));
        var index = 1;
        foreach (var term in agreement.Terms)
        {
            var number = UiKit.PaperText(Theme, Text.Format("action.agreement.clause", index++), UiTokens.SizeSmall + 1, serif: true, wrap: false);
            number.AddThemeFontOverride("font", Theme.Font(UiFontRole.SerifStrong));
            number.CustomMinimumSize = new Vector2(S(72), 0);
            number.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
            var text = UiKit.PaperText(Theme, Context.Names.Term(projection, term.Term), UiTokens.SizeBody);
            text.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            body.AddChild(UiKit.Row(S(12), number, text));
        }
        body.AddChild(Rule.Horizontal(UiTokens.InkRule));
        body.AddChild(Note(Text.Format("agreements.expires", Context.Names.Remaining(agreement.ExpiresAtTick, projection.Clock.WorldTick)), IconGlyph.Clock, paper: true));
        var row = ModalFrame.Footer(modal);
        var status = ModalFrame.FooterStatus(modal);
        Button accept = null!;
        Button reject = null!;
        accept = UiKit.Button(Theme, Text.T("agreements.accept"), () => Context.Submit(new RespondAgreementIntent(agreementId, AgreementResponse.Accept, null), status, accept, true),
            primary: true, icon: IconGlyph.Check);
        reject = UiKit.Danger(Theme, Text.T("agreements.reject"), () => Context.Submit(new RespondAgreementIntent(agreementId, AgreementResponse.Reject, null), status, reject, true),
            IconGlyph.Close);
        var counter = UiKit.Ghost(Theme, Text.T("agreements.counter"), () => Context.OpenCounter(agreementId), IconGlyph.Propose);
        var open = Context.Session.Connection.Current.AllowsWorldCommands;
        accept.Disabled = reject.Disabled = counter.Disabled = !open;
        row.AddChild(counter);
        row.AddChild(reject);
        row.AddChild(accept);
        return modal;
    }
}

public sealed class ShareForm(ActionContext context, string? evidenceId, string? audienceId) : ActionForm(context)
{
    public override Control Build(PlayerProjection projection)
    {
        var modal = ModalFrame.Create(Theme, Text.T("action.share.title"), Context.Close, 620, kicker: Text.T("sidebar.notebook"));
        var body = ModalFrame.Body(modal);
        var evidence = projection.Notebook.ToList();
        var item = Options(evidence, e => e.Title, e => e.EvidenceId == evidenceId);
        body.AddChild(Field(Text.T("action.share.evidence"), item));
        var preview = UiKit.Small(Theme, string.Empty, UiTokens.TextSecondary);
        void ShowPreview(long index)
        {
            preview.Text = index >= 0 && index < evidence.Count ? evidence[(int)index].Body : string.Empty;
        }
        item.ItemSelected += ShowPreview;
        ShowPreview(item.Selected);
        var quote = new PanelContainer();
        var quoteBox = new StyleBoxFlat { BgColor = new Color(1, 1, 1, 0.03f), BorderColor = UiTokens.Verdigris with { A = 0.7f }, BorderWidthLeft = 2 };
        quoteBox.ContentMarginLeft = S(14);
        quoteBox.ContentMarginRight = S(12);
        quoteBox.ContentMarginTop = quoteBox.ContentMarginBottom = S(10);
        quote.AddThemeStyleboxOverride("panel", quoteBox);
        quote.AddChild(preview);
        body.AddChild(quote);
        var flow = new HFlowContainer();
        flow.AddThemeConstantOverride("h_separation", S(18));
        flow.AddThemeConstantOverride("v_separation", S(4));
        var checks = projection.Characters.OrderBy(c => c.FactionId).ThenBy(c => c.AgentId).Select(c =>
        {
            var check = new CheckBox { Text = c.Name, ButtonPressed = c.AgentId == audienceId, TooltipText = Context.Names.Faction(c.FactionId) };
            check.SetMeta("agent_id", c.AgentId);
            flow.AddChild(check);
            return check;
        }).ToList();
        body.AddChild(Field(Text.T("action.share.audience"), flow));
        Footer(modal, "action.share.submit", () => evidence.Count == 0 || item.Selected < 0 ? null
            : new ShareEvidenceIntent(evidence[item.Selected].EvidenceId, checks.Where(c => c.ButtonPressed).Select(c => c.GetMeta("agent_id").AsString()).ToList()),
            icon: IconGlyph.Evidence);
        return modal;
    }
}

public sealed class BroadcastForm(ActionContext context) : ActionForm(context)
{
    public override Control Build(PlayerProjection projection)
    {
        var modal = ModalFrame.Create(Theme, Text.T("action.broadcast.title"), Context.Close, 640, kicker: Text.T("sidebar.inbox"));
        var body = ModalFrame.Body(modal);
        body.AddChild(Note(Text.T("action.broadcast.placeholder"), IconGlyph.Warning, UiTokens.Strained));
        var input = new TextEdit { CustomMinimumSize = new Vector2(0, S(160)), WrapMode = TextEdit.LineWrappingMode.Boundary };
        body.AddChild(input);
        var counter = UiKit.Mono(Theme, $"0 / {PublicBroadcastIntent.MaxTextLength}", UiTokens.TextMuted, UiTokens.SizeMicro);
        input.TextChanged += () =>
        {
            var length = input.Text.Trim().Length;
            counter.Text = $"{length} / {PublicBroadcastIntent.MaxTextLength}";
            counter.AddThemeColorOverride("font_color", length > PublicBroadcastIntent.MaxTextLength ? UiTokens.Critical : UiTokens.TextMuted);
        };
        body.AddChild(UiKit.Row(S(8), UiKit.Spacer(), counter));
        Footer(modal, "action.broadcast.submit", () => new PublicBroadcastIntent(input.Text), icon: IconGlyph.Broadcast);
        return modal;
    }
}

public sealed class WatergateForm(ActionContext context) : ActionForm(context)
{
    public override Control Build(PlayerProjection projection)
    {
        var modal = ModalFrame.Create(Theme, Text.T("action.watergate.title"), Context.Close, 580, kicker: Text.T("action.watergate.kicker"));
        var body = ModalFrame.Body(modal);
        body.AddChild(Note(Text.T("action.watergate.note"), IconGlyph.Water, UiTokens.Verdigris.Lightened(0.1f)));
        var policies = System.Enum.GetValues<WatergateAllocation>();
        var group = new ButtonGroup();
        var options = UiKit.Column(0);
        var buttons = policies.Select(policy =>
        {
            var current = policy == projection.Meters?.WatergateAllocation;
            var button = new CheckBox { Text = Context.Names.Allocation(policy), ButtonGroup = group, ButtonPressed = current, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
            button.CustomMinimumSize = new Vector2(0, S(48));
            var line = UiKit.Row(S(10), button);
            if (current) line.AddChild(UiKit.Chip(Theme, Text.T("action.watergate.current"), UiTokens.Verdigris));
            options.AddChild(line);
            options.AddChild(Rule.Horizontal());
            return button;
        }).ToList();
        body.AddChild(options);
        Footer(modal, "action.watergate.submit", () =>
        {
            var index = buttons.FindIndex(b => b.ButtonPressed);
            return index < 0 ? null : new SetWatergateAllocationIntent(policies[index]);
        }, icon: IconGlyph.Water);
        return modal;
    }
}
