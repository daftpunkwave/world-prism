/*
 * 核心职责：侧栏“要事”条——常驻在页签栏与标题之间，最多 3 行，回答“哪里吃紧、谁快不行了、现在最该找谁”：
 *          未回应的协议提案（到期）、受伤的人物（至何时）、正在回应的人、非稳定的读数、能源短缺的库存点；按紧迫度与剩余时间排序。
 * 交互契约：Refresh(projection) 由侧栏在投影更新时调用；每行带一个动作（查看协议 / 交谈 / 飞往）；标题行可折叠为“要事 N”。
 * 约束与禁忌：只对投影已有字段排序与汇总，不推断任何规则结果；文字来自本地化与投影显示名。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class PriorityStrip(SidebarContext context, Action<int> openTab)
{
    private sealed record Item(string Key, StatusLevel Level, int Urgency, string Text, string When, IconGlyph Icon, string ActionKey, Action Run);

    private VBoxContainer _rows = null!;
    private Label _title = null!;
    private Button _toggle = null!;
    private bool _collapsed;
    private Item[] _displayed = [];
    private readonly List<Label> _whenLabels = [];
    private (float Scale, bool HighContrast) _shape;

    private IUiTheme Theme => context.Theme;

    private ILocalizer Text => context.Text;

    private int S(int px) => UiKit.Scaled(Theme, px);

    public Control Build()
    {
        _title = UiKit.Kicker(Theme, Text.T("priority.title"), UiTokens.Sodium);
        _toggle = UiKit.Ghost(Theme, string.Empty, () =>
        {
            _collapsed = !_collapsed;
            _rows.Visible = !_collapsed;
            _toggle.Icon = UiIcons.Texture(_collapsed ? IconGlyph.ChevronDown : IconGlyph.ChevronUp, 16);
        }, IconGlyph.ChevronUp);
        _toggle.CustomMinimumSize = new Vector2(S(32), S(28));
        _toggle.TooltipText = Text.T("priority.toggle");
        _rows = UiKit.Column(S(2));
        var holder = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        var box = new StyleBoxFlat { BgColor = new Color(0, 0, 0, 0.18f), BorderColor = UiTokens.Sodium with { A = 0.35f }, BorderWidthLeft = 2 };
        box.ContentMarginLeft = S(16);
        box.ContentMarginRight = S(10);
        box.ContentMarginTop = S(8);
        box.ContentMarginBottom = S(8);
        holder.AddThemeStyleboxOverride("panel", box);
        holder.AddChild(UiKit.Column(S(4), UiKit.Row(S(8), UiIcons.View(IconGlyph.Warning, S(15), UiTokens.Sodium), _title, UiKit.Spacer(), _toggle), _rows));
        return UiKit.Margin(holder, S(12), S(10), S(12), 0);
    }

    public void Refresh(PlayerProjection projection)
    {
        var items = Collect(projection).OrderByDescending(i => i.Urgency).Take(3).ToArray();
        var shape = (Theme.Scale, Theme.HighContrast);
        var same = shape == _shape && items.Length == _displayed.Length;
        for (var i = 0; same && i < items.Length; i++)
        {
            var a = items[i];
            var b = _displayed[i];
            same = a.Key == b.Key && a.Level == b.Level && a.Text == b.Text && a.Icon == b.Icon && a.ActionKey == b.ActionKey;
        }
        // 倒计时或排序分值变化不等于条目变了：只在可见条目、级别或顺序变化时重建，焦点与按钮保留。
        if (same)
        {
            for (var i = 0; i < items.Length; i++)
                if (_whenLabels[i].Text != items[i].When) _whenLabels[i].Text = items[i].When;
            return;
        }
        _shape = shape;
        _displayed = items;
        _title.Text = items.Length == 0 ? Text.T("priority.calm") : Text.Format("priority.count", items.Length);
        _whenLabels.Clear();
        UiKit.ClearChildren(_rows);
        foreach (var item in items) _rows.AddChild(Row(item));
        _rows.Visible = !_collapsed && items.Length > 0;
        _toggle.Visible = items.Length > 0;
    }

    private Control Row(Item item)
    {
        var color = item.Level switch { StatusLevel.Critical => UiTokens.Critical, StatusLevel.Strained => UiTokens.Strained, _ => UiTokens.Frost };
        var text = UiKit.Small(Theme, item.Text, UiTokens.TextPrimary, false);
        text.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
        text.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        text.ClipText = true;
        var when = UiKit.Mono(Theme, item.When, color.Lightened(0.15f), UiTokens.SizeLabel);
        _whenLabels.Add(when);
        var action = UiKit.Ghost(Theme, Text.T(item.ActionKey), item.Run, item.Icon);
        action.CustomMinimumSize = new Vector2(0, S(30));
        action.TooltipText = item.Text;
        return UiKit.Row(S(8), StatusMark.Create(item.Level, color, S(11)), text, when, action);
    }

    private IEnumerable<Item> Collect(PlayerProjection projection)
    {
        var now = projection.Clock.WorldTick;
        var names = context.Names;
        foreach (var agreement in projection.Agreements.Where(a => a.Status == AgreementStatus.Proposed && a.ProposerId != Principals.Player))
        {
            var left = agreement.ExpiresAtTick - now;
            var proposer = names.Principal(projection, agreement.ProposerId);
            yield return new Item("agreement:" + agreement.AgreementId, left <= 6 ? StatusLevel.Critical : StatusLevel.Strained, 900 - left, Text.Format("priority.agreement", proposer),
                names.Remaining(agreement.ExpiresAtTick, now), IconGlyph.Agreement, "priority.view", () => context.Actions.OpenRespond(agreement.AgreementId));
        }
        foreach (var person in projection.Characters.Where(c => c.Injured))
        {
            yield return new Item("injured:" + person.AgentId, StatusLevel.Critical, 800, Text.Format("priority.injured", person.Name),
                person.InjuredUntilTick is { } until ? names.Remaining(until, now) : Text.T("people.injured"), IconGlyph.Send, "priority.talk",
                () => Talk(person.AgentId));
        }
        foreach (var agentId in projection.AwaitingReplyFrom)
        {
            yield return new Item("awaiting:" + agentId, StatusLevel.Neutral, 300, Text.Format("priority.awaiting", names.Principal(projection, agentId)), string.Empty,
                IconGlyph.Send, "priority.talk", () => Talk(agentId));
        }
        if (projection.Meters is { } meters)
        {
            foreach (var (key, reading, tab) in new[] { ("hud.meter.relay", meters.RelayStability, 1), ("hud.meter.orchard", meters.OrchardWater, 1),
                         ("hud.meter.migration", meters.MigrationSafety, 1) })
            {
                if (reading.Level == MeterLevel.Stable) continue;
                var critical = reading.Level == MeterLevel.Critical;
                yield return new Item("meter:" + key, critical ? StatusLevel.Critical : StatusLevel.Strained, critical ? 700 : 400,
                    Text.Format("priority.meter", Text.T(key), names.Level(reading.Level)), reading.Value.ToString(), IconGlyph.Signal, "priority.view",
                    () => openTab(tab));
            }
        }
        foreach (var stock in projection.Stockpiles.Where(s => s.EnergyLevel == StockLevel.Scarce || s.SupplyLevel == StockLevel.Scarce
                                                                || s.MedicalLevel == StockLevel.Scarce).Take(2))
        {
            var what = stock.EnergyLevel == StockLevel.Scarce ? Text.T("hud.energy") : stock.MedicalLevel == StockLevel.Scarce ? Text.T("hud.medical") : Text.T("hud.supply");
            var nodeId = stock.NodeId;
            yield return new Item("stock:" + stock.StockpileId, StatusLevel.Strained, 350, Text.Format("priority.scarce", names.Node(projection, nodeId), what), string.Empty,
                IconGlyph.Locate, "priority.go", () => FlyTo(nodeId));
        }
    }

    private void Talk(string agentId)
    {
        context.Selection.Select(new SelectionTarget(SelectionKind.Character, agentId));
        context.Selection.OpenConversation(agentId);
    }

    private void FlyTo(string nodeId)
    {
        context.Selection.Select(new SelectionTarget(SelectionKind.Node, nodeId));
        if (context.Stage.Sites.TryGetValue(nodeId, out var site)) context.Camera.FocusOn(site.Focus, site.HitRadius * 2.4f);
    }
}
