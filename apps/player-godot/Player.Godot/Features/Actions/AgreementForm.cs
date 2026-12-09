/*
 * 核心职责：协议面板（纸层文书）——选择对方当事人与提案有效期，逐条编辑条款（交付、护送、救援、修复中继、分享证据、授予通行、水闸分配、委托），
 *          生成 agreement.propose；在还价模式下以同一编辑器生成 agreement.respond 的 counterTerms。
 * 交互契约：当事人与条款选项来自投影；义务人可选玩家或对方；期限默认为当前 tick 之后 24 小时并可调整；条款按“第 N 条”编号，增删后重排。
 * 约束与禁忌：不判断条款的有效性与履约可能，由服务端在受理时裁决并在协议状态中体现。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Actions;

public sealed class AgreementForm(ActionContext context, string? counterpartyId, AgreementView? counterOf) : ActionForm(context)
{
    private readonly List<TermEditor> _terms = [];
    private PlayerProjection _projection = null!;
    private List<CharacterView> _parties = [];
    private OptionButton _party = null!;
    private SpinBox _expires = null!;
    private VBoxContainer _termList = null!;

    public override Control Build(PlayerProjection projection)
    {
        _projection = projection;
        var title = counterOf is null ? Text.T("action.agreement.title") : Text.T("agreements.counter");
        var modal = ModalFrame.Create(Theme, title, Context.Close, 760, paper: true, kicker: Text.T("sidebar.agreements"), seal: PaperSeal.Agreement);
        var body = ModalFrame.Body(modal);
        body.AddChild(Note(Text.T("action.agreement.paper_note"), IconGlyph.Info, paper: true));
        _parties = projection.Characters.OrderBy(c => c.FactionId).ThenBy(c => c.AgentId).ToList();
        if (counterOf is null)
        {
            _party = Options(_parties, c => $"{c.Name} · {Context.Names.Faction(c.FactionId)}", c => c.AgentId == counterpartyId);
            _expires = new SpinBox { MinValue = 1, MaxValue = 168, Step = 1, Value = 24 };
            body.AddChild(Grid(Field(Text.T("action.agreement.counterparty"), _party, paper: true), Field(Text.T("action.agreement.expires"), _expires, paper: true)));
        }
        body.AddChild(UiKit.SectionHeader(Theme, Text.T("action.agreement.term"), color: UiTokens.InkSoft));
        _termList = UiKit.Column(S(14));
        body.AddChild(_termList);
        var initial = counterOf?.Terms.Select(t => t.Term).ToList() ?? [];
        if (initial.Count == 0) AddTerm(null);
        foreach (var term in initial) AddTerm(term);
        var add = UiKit.Ghost(Theme, Text.T("action.agreement.add_term"), () => AddTerm(null), IconGlyph.Plus);
        body.AddChild(UiKit.Row(S(8), add, UiKit.Spacer()));
        Footer(modal, counterOf is null ? "action.agreement.submit" : "agreements.counter", BuildIntent, icon: IconGlyph.Propose);
        return modal;
    }

    private void AddTerm(AgreementTerm? initial)
    {
        if (_terms.Count >= 20) return;
        var editor = new TermEditor(Context, _projection, initial, () => CounterpartyId());
        editor.Removed += () =>
        {
            _terms.Remove(editor);
            editor.Root.QueueFree();
            Renumber();
        };
        _terms.Add(editor);
        _termList.AddChild(editor.Root);
        Renumber();
    }

    private void Renumber()
    {
        for (var i = 0; i < _terms.Count; i++) _terms[i].SetNumber(i + 1, _terms.Count > 1);
    }

    private string CounterpartyId()
    {
        if (counterOf is not null) return counterOf.Parties.FirstOrDefault(p => p != Principals.Player) ?? counterOf.ProposerId;
        return _parties.Count > 0 && _party.Selected >= 0 ? _parties[_party.Selected].AgentId : string.Empty;
    }

    private PlayerIntent? BuildIntent()
    {
        var terms = _terms.Select(t => t.Read()).Where(t => t is not null).Cast<AgreementTerm>().ToList();
        if (counterOf is not null) return new RespondAgreementIntent(counterOf.AgreementId, AgreementResponse.Counter, terms);
        var counterparty = CounterpartyId();
        if (counterparty.Length == 0) return null;
        return new ProposeAgreementIntent([Principals.Player, counterparty], terms, (int)_expires.Value);
    }
}

/// <summary>单条条款的编辑器：条文号、条款类型与义务人在首行，按类型切换的参数以两列排布。</summary>
public sealed class TermEditor
{
    private readonly ActionContext _context;
    private readonly PlayerProjection _projection;
    private readonly Func<string> _counterparty;
    private readonly OptionButton _kind;
    private readonly OptionButton _obligor;
    private readonly GridContainer _fields;
    private readonly Label _number;
    private readonly Button _remove;
    private Func<string, AgreementTerm?> _read = _ => null;

    public TermEditor(ActionContext context, PlayerProjection projection, AgreementTerm? initial, Func<string> counterparty)
    {
        _context = context;
        _projection = projection;
        _counterparty = counterparty;
        var theme = context.Theme;
        int S(int px) => UiKit.Scaled(theme, px);
        Root = new PanelContainer { Name = "Term" };
        var box = new StyleBoxFlat { BgColor = UiTokens.PaperInset with { A = 0.05f }, BorderColor = UiTokens.InkRule with { A = 0.35f } };
        box.BorderWidthLeft = 2;
        box.ContentMarginLeft = S(18);
        box.ContentMarginRight = S(14);
        box.ContentMarginTop = S(14);
        box.ContentMarginBottom = S(16);
        Root.AddThemeStyleboxOverride("panel", box);
        var column = UiKit.Column(S(12));
        Root.AddChild(column);
        var kinds = Enum.GetValues<TermKind>();
        _kind = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, S(42)) };
        foreach (var kind in kinds) _kind.AddItem(context.Text.T("term.kind." + ProjectionText.Kebab(kind)));
        _kind.Selected = Array.IndexOf(kinds, initial?.Kind ?? TermKind.WaterAllocation);
        _obligor = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, S(42)) };
        _obligor.AddItem(context.Text.T("principal.player-1"));
        _obligor.AddItem("—");
        _obligor.Selected = initial is null || initial.ObligorId == Principals.Player ? 0 : 1;
        _number = UiKit.PaperText(theme, string.Empty, UiTokens.SizeSubheading, serif: true, wrap: false);
        _number.AddThemeFontOverride("font", theme.Font(UiFontRole.SerifStrong));
        _number.CustomMinimumSize = new Vector2(S(64), 0);
        _number.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _remove = UiKit.IconButton(theme, IconGlyph.Close, context.Text.T("action.agreement.remove_term"), () => Removed?.Invoke(), 38);
        var obligorLabel = UiKit.Kicker(theme, context.Text.T("term.obligor"), UiTokens.InkSoft);
        obligorLabel.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        var kindHolder = UiKit.Row(0, _kind);
        kindHolder.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        kindHolder.SizeFlagsStretchRatio = 1.3f;
        var obligorHolder = UiKit.Row(S(10), obligorLabel, _obligor);
        obligorHolder.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        column.AddChild(UiKit.Row(S(12), _number, kindHolder, obligorHolder, _remove));
        _fields = new GridContainer { Columns = 2, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        _fields.AddThemeConstantOverride("h_separation", S(16));
        _fields.AddThemeConstantOverride("v_separation", S(12));
        column.AddChild(_fields);
        _kind.ItemSelected += _ => Rebuild(null);
        _obligor.FocusEntered += RefreshObligorLabel;
        _obligor.MouseEntered += RefreshObligorLabel;
        Rebuild(initial);
    }

    public PanelContainer Root { get; }

    public event Action? Removed;

    public void SetNumber(int number, bool removable)
    {
        _number.Text = _context.Text.Format("action.agreement.clause", number);
        _remove.Visible = removable;
    }

    public AgreementTerm? Read() => _read(_obligor.Selected == 0 ? Principals.Player : _counterparty());

    private void RefreshObligorLabel()
    {
        var other = _counterparty();
        _obligor.SetItemText(1, other.Length == 0 ? "—" : _context.Names.Principal(_projection, other));
    }

    private void Rebuild(AgreementTerm? initial)
    {
        UiKit.ClearChildren(_fields);
        RefreshObligorLabel();
        var kind = Enum.GetValues<TermKind>()[_kind.Selected];
        var tick = _projection.Clock.WorldTick;
        var deadline = new SpinBox { MinValue = tick + 1, MaxValue = tick + 168, Step = 1, Value = initial?.ByTick ?? initial?.UntilTick ?? tick + 24 };
        var stockpiles = _projection.Stockpiles.OrderBy(s => s.StockpileId).ToList();
        var roads = _projection.Map.Roads.ToList();
        string Stock(StockpileView s) => _context.Names.Stockpile(_projection, s.StockpileId);
        string Road(RoadView r) => _context.Names.Road(_projection, r.RoadId);
        switch (kind)
        {
            case TermKind.Deliver:
                var resource = new OptionButton();
                foreach (var r in Enum.GetValues<ResourceKind>()) resource.AddItem(_context.Text.T("hud." + ProjectionText.Kebab(r)));
                var amount = new SpinBox { MinValue = 1, MaxValue = 99, Value = initial?.Amount ?? 5, CustomMinimumSize = new Vector2(UiKit.Scaled(_context.Theme, 96), 0) };
                resource.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
                var from = FormOptions.Build(stockpiles, Stock, s => s.StockpileId == initial?.FromStockpileId || s.Delegation is not null);
                var to = FormOptions.Build(stockpiles, Stock, s => s.StockpileId == initial?.ToStockpileId);
                Add("action.agreement.resource", UiKit.Row(UiKit.Scaled(_context.Theme, 8), resource, amount));
                Add("term.by", deadline);
                Add("action.dispatch.from", from);
                Add("action.dispatch.to", to);
                _read = obligor => new AgreementTerm(kind, obligor, Resource: Enum.GetValues<ResourceKind>()[resource.Selected], Amount: (int)amount.Value,
                    FromStockpileId: stockpiles[from.Selected].StockpileId, ToStockpileId: stockpiles[to.Selected].StockpileId, ByTick: (int)deadline.Value);
                break;
            case TermKind.Escort:
            case TermKind.GrantPassage:
                var road = FormOptions.Build(roads, Road, r => r.RoadId == initial?.RoadId);
                Add("action.dispatch.road", road);
                if (kind == TermKind.Escort)
                {
                    Add("term.by", deadline);
                    _read = obligor => new AgreementTerm(kind, obligor, RoadId: roads[road.Selected].RoadId, ByTick: (int)deadline.Value);
                }
                else
                {
                    var factions = _projection.Characters.Select(c => c.FactionId).Distinct().OrderBy(f => f).ToList();
                    var grantee = FormOptions.Build(factions, f => _context.Names.Faction(f), f => f == initial?.GranteeFactionId);
                    Add("term.until", deadline);
                    Add("action.agreement.grantee_faction", grantee);
                    _read = obligor => new AgreementTerm(kind, obligor, RoadId: roads[road.Selected].RoadId, GranteeFactionId: factions[grantee.Selected], UntilTick: (int)deadline.Value);
                }
                break;
            case TermKind.Rescue:
                var group = new LineEdit { Text = "grp-injured-migrants", Editable = false };
                group.AddThemeFontOverride("font", _context.Theme.MonoFont);
                Add("action.dispatch.group", group);
                Add("term.by", deadline);
                _read = obligor => new AgreementTerm(kind, obligor, GroupId: "grp-injured-migrants", ByTick: (int)deadline.Value);
                break;
            case TermKind.RepairRelay:
                Add("term.by", deadline);
                _read = obligor => new AgreementTerm(kind, obligor, ByTick: (int)deadline.Value);
                break;
            case TermKind.ShareEvidence:
                var evidence = _projection.Notebook.ToList();
                var item = FormOptions.Build(evidence, e => e.Title, e => e.EvidenceId == initial?.EvidenceId);
                var people = _projection.Characters.OrderBy(c => c.AgentId).ToList();
                var recipient = FormOptions.Build(people, c => c.Name, c => c.AgentId == initial?.ToPrincipalId);
                Add("action.share.evidence", item);
                Add("action.share.audience", recipient);
                Add("term.by", deadline);
                _read = obligor => evidence.Count == 0 ? null : new AgreementTerm(kind, obligor, EvidenceId: evidence[item.Selected].EvidenceId,
                    ToPrincipalId: people[recipient.Selected].AgentId, ByTick: (int)deadline.Value);
                break;
            case TermKind.WaterAllocation:
                var policies = Enum.GetValues<WatergateAllocation>();
                var policy = FormOptions.Build(policies, p => _context.Names.Allocation(p), p => p == (initial?.Policy ?? WatergateAllocation.Rotation));
                Add("hud.watergate", policy);
                Add("term.until", deadline);
                _read = obligor => new AgreementTerm(kind, obligor, Policy: policies[policy.Selected], UntilTick: (int)deadline.Value);
                break;
            case TermKind.Delegate:
                var teams = _projection.Teams.OrderBy(t => t.TeamId).ToList();
                var team = FormOptions.Build(teams, t => $"{_context.Names.Faction(t.OwnerFactionId)} · {t.TeamId}");
                var people2 = _projection.Characters.OrderBy(c => c.AgentId).ToList();
                var granteeId = FormOptions.Build(people2, c => c.Name);
                Add("action.dispatch.team", team);
                Add("action.share.audience", granteeId);
                Add("term.until", deadline);
                _read = obligor => new AgreementTerm(kind, obligor, GranteeId: people2[granteeId.Selected].AgentId, TeamIds: [teams[team.Selected].TeamId],
                    StockpileId: null, MaxDraw: new ResourceAmounts(0, 0, 0), UntilTick: (int)deadline.Value);
                break;
        }
    }

    /// <summary>条款参数字段：标签去掉占位符后作为字段名（如“截止 t{0}”→“截止”）。</summary>
    private void Add(string labelKey, Control input)
    {
        var label = _context.Text.T(labelKey).Replace("t{0}", string.Empty).Replace("{0}", string.Empty).Trim();
        var field = UiKit.Field(_context.Theme, label, input, paper: true);
        field.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _fields.AddChild(field);
    }
}
