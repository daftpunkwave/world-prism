/*
 * 核心职责：会话层行动面板 provider——实现 IActionLauncher：派遣、提出协议、回应协议、出示证据、公开广播与水闸分配六种面板，
 *          把表单转换为稳定 ID 的玩家意图提交，并以回执给出受理、拒绝原因或“结果待核对”。
 * 交互契约：选项只取自授权投影（我方可派遣队伍、库存点、道路、人物、证据）；提交经 IPlayerCommandPort；结果用提醒与面板内状态行展示。
 *          CancelTask 不开面板，直接提交撤回意图，只在未受理时给提醒（侧栏任务页的“撤回”键走这里，不自己提交命令）。
 *          面板打开后玩家改动过任何字段时，取消、✕、Esc 与点遮罩都先在脚部提示“有未提交的改动，再按一次放弃”，3 秒内再次关闭才真正放弃；
 *          再编辑（含动态新增条款字段）会作废上次放弃确认；提交受理后的自动关闭不需要确认。
 * 约束与禁忌：客户端只做结构与输入长度检查，授权、库存、路径与期限由服务端裁决；面板关闭后迟到的回执只显示提醒，不改动其他界面。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Actions;

public sealed class ActionDialogsProvider : IClientProvider, IActionLauncher
{
    private ActionContext _context = null!;
    private UiSlots _slots = null!;
    private Control? _modal;
    private bool _dirty;
    private IAudioPort? _audio;
    private ulong _discardArmedAt;
    private readonly HashSet<ulong> _tracked = [];
    private readonly Dictionary<ulong, string> _pendingCommands = [];
    private bool _disposed;
    private IDisposable? _branchSubscription;

    public void Start(ProviderContext context)
    {
        _context = new ActionContext(
            context.Require<ISessionServices>(CapabilityIds.Session),
            context.Require<IUiTheme>(CapabilityIds.UiTheme),
            context.Require<ILocalizer>(CapabilityIds.Localization),
            context.Require<INotificationPort>(CapabilityIds.Notifications),
            context.Require<ISelectionPort>(CapabilityIds.Selection),
            Submit,
            RequestClose,
            OpenCounter);
        _slots = context.Slots;
        _audio = context.TryRequire<IAudioPort>(CapabilityIds.Audio);
        _branchSubscription = _context.Session.Projection.SubscribeEvents(item => { if (item is BranchSwitched) Close(); });
        context.Provide<IActionLauncher>(this);
    }

    public void OpenDispatch(string? teamId = null, string? targetNodeId = null) => Show(new DispatchForm(_context, teamId, targetNodeId));

    public void OpenAgreement(string? counterpartyId = null) => Show(new AgreementForm(_context, counterpartyId, null));

    public void OpenRespond(string agreementId) => Show(new RespondForm(_context, agreementId));

    /// <summary>还价：用当前协议的条款预填协议面板，提交为 agreement.respond 的 counter。</summary>
    private void OpenCounter(string agreementId)
    {
        var agreement = _context.Session.Projection.Current?.Projection.Agreements.FirstOrDefault(a => a.AgreementId == agreementId);
        if (agreement is not null) Show(new AgreementForm(_context, null, agreement));
    }

    public void OpenShareEvidence(string? evidenceId = null, string? audienceId = null) => Show(new ShareForm(_context, evidenceId, audienceId));

    public void OpenBroadcast() => Show(new BroadcastForm(_context));

    public void OpenWatergate() => Show(new WatergateForm(_context));

    public async void CancelTask(string taskId)
    {
        var text = _context.Text;
        var outcome = await _context.Session.Commands.SubmitAsync(new CancelTaskIntent(taskId), CancellationToken.None);
        if (_disposed || outcome.Kind == CommandOutcomeKind.Accepted) return;
        var reason = text.Reason(outcome.ReasonCode, outcome.SafeMessage);
        _context.Notifications.Show(ToastLevel.Warning, outcome.Kind switch
        {
            CommandOutcomeKind.Rejected => text.Format("action.rejected", reason),
            CommandOutcomeKind.Unconfirmed => text.T("action.unconfirmed"),
            _ => text.Format("action.not_sent", reason),
        });
    }

    public void Dispose() { _disposed = true; _branchSubscription?.Dispose(); Close(); }

    private void Show(ActionForm form)
    {
        Close();
        if (_context.Session.Projection.Current is not { } state) return;
        _modal = form.Build(state.Projection);
        _slots.Mount(SlotName.Modal, _modal);
        _dirty = false;
        _discardArmedAt = 0;
        // 构建期间对控件的程序化赋值不算改动：下一帧再挂接改动监听。
        var modal = _modal;
        Callable.From(() => TrackChanges(modal)).CallDeferred();
    }

    /// <summary>初始字段与后续动态加入的条款字段都监听；信号随所属控件释放，不监听全局场景树。</summary>
    private void TrackChanges(Control modal)
    {
        if (!GodotObject.IsInstanceValid(modal) || modal != _modal) return;
        TrackNode(ModalFrame.Body(modal));
    }

    private void TrackNode(Node node)
    {
        if (_modal is null || !_modal.IsAncestorOf(node) || !_tracked.Add(node.GetInstanceId())) return;
        node.ChildEnteredTree += TrackNode;
        switch (node)
        {
            case OptionButton option: option.ItemSelected += OnItemSelected; break;
            case SpinBox spin: spin.ValueChanged += OnValueChanged; break;
            case LineEdit { Editable: true } line: line.TextChanged += OnTextChanged; break;
            case TextEdit { Editable: true } text: text.TextChanged += MarkDirty; break;
            case BaseButton { ToggleMode: true } toggle: toggle.Toggled += OnToggled; break;
            case BaseButton button: button.Pressed += MarkDirty; break;
        }
        foreach (var child in node.GetChildren()) TrackNode(child);
    }

    private void OnItemSelected(long index) => MarkDirty();

    private void OnValueChanged(double value) => MarkDirty();

    private void OnTextChanged(string value) => MarkDirty();

    private void OnToggled(bool value) => MarkDirty();

    private void MarkDirty()
    {
        if (_modal is null || !GodotObject.IsInstanceValid(_modal)) return;
        _dirty = true;
        if (_discardArmedAt == 0) return;
        // 再编辑表示玩家已选择继续工作：旧的放弃确认作废，下一次关闭必须重新确认。
        _discardArmedAt = 0;
        var status = ModalFrame.FooterStatus(_modal);
        status.Text = string.Empty;
        status.RemoveThemeColorOverride("font_color");
    }

    /// <summary>玩家发起的关闭：有未提交改动时先在脚部要求确认，3 秒内再次关闭才真正放弃。</summary>
    private void RequestClose()
    {
        if (_modal is null || !GodotObject.IsInstanceValid(_modal) || !_dirty)
        {
            Close();
            return;
        }
        var now = Time.GetTicksMsec();
        if (_discardArmedAt != 0 && now - _discardArmedAt <= 3000)
        {
            Close();
            return;
        }
        _discardArmedAt = now;
        var status = ModalFrame.FooterStatus(_modal);
        status.Text = _context.Text.T("action.discard_confirm");
        status.AddThemeColorOverride("font_color", UiTokens.Strained.Lightened(0.2f));
    }

    private void Close()
    {
        if (_modal is not null && GodotObject.IsInstanceValid(_modal)) _slots.Unmount(_modal);
        _modal = null;
        _tracked.Clear();
        _pendingCommands.Clear();
        _dirty = false;
        _discardArmedAt = 0;
    }

    /// <summary>提交意图并把回执翻译为界面反馈；返回结果供面板决定是否关闭。</summary>
    private async void Submit(PlayerIntent intent, Label status, Button submit, bool closeOnAccept)
    {
        var text = _context.Text;
        _pendingCommands.TryGetValue(submit.GetInstanceId(), out var pendingId);
        if (pendingId is null && intent.ValidateInput() is { } error)
        {
            status.Text = text.T("reason." + error);
            return;
        }
        submit.Disabled = true;
        status.RemoveThemeColorOverride("font_color");
        _discardArmedAt = 0;
        status.Text = text.T("action.submitted");
        var outcome = pendingId is null
            ? await _context.Session.Commands.SubmitAsync(intent, CancellationToken.None)
            : await _context.Session.Commands.VerifyAsync(pendingId, CancellationToken.None);
        if (_disposed) return;
        var alive = GodotObject.IsInstanceValid(status) && _modal is not null && _modal.IsAncestorOf(status);
        if (alive && outcome.Kind != CommandOutcomeKind.Unconfirmed) _pendingCommands.Remove(submit.GetInstanceId());
        if (alive) submit.Disabled = false;
        switch (outcome.Kind)
        {
            case CommandOutcomeKind.Accepted:
                if (intent is DispatchTaskIntent) _audio?.Play("sfx.dispatch.horn", -3f);
                _context.Notifications.Show(ToastLevel.Success, text.T("action.accepted"), text.T("action.submitted"));
                if (closeOnAccept && alive) Close();
                break;
            case CommandOutcomeKind.Rejected:
                var reason = text.Format("action.rejected", text.Reason(outcome.ReasonCode, outcome.SafeMessage));
                if (alive) status.Text = reason;
                else _context.Notifications.Show(ToastLevel.Warning, reason);
                break;
            case CommandOutcomeKind.Unconfirmed:
                if (alive)
                {
                    status.Text = text.T("action.unconfirmed");
                    submit.Text = text.T("action.verify");
                    if (outcome.CommandId is { } id) _pendingCommands[submit.GetInstanceId()] = id;
                }
                _context.Notifications.Show(ToastLevel.Warning, text.T("action.unconfirmed"), text.T("reason.result-unconfirmed"));
                break;
            default:
                if (alive) status.Text = text.Format("action.not_sent", text.Reason(outcome.ReasonCode, outcome.SafeMessage));
                break;
        }
    }
}

public sealed record ActionContext(
    ISessionServices Session,
    IUiTheme Theme,
    ILocalizer Text,
    INotificationPort Notifications,
    ISelectionPort Selection,
    Action<PlayerIntent, Label, Button, bool> Submit,
    Action Close,
    Action<string> OpenCounter)
{
    public ProjectionText Names { get; } = new(Text);
}

public abstract class ActionForm(ActionContext context)
{
    protected ActionContext Context { get; } = context;

    protected IUiTheme Theme => Context.Theme;

    protected ILocalizer Text => Context.Text;

    public abstract Control Build(PlayerProjection projection);

    protected int S(int pixels) => UiKit.Scaled(Theme, pixels);

    /// <summary>上下排布的字段：标签在上、控件在下。</summary>
    protected Control Field(string label, Control input, string? hint = null, bool paper = false) => UiKit.Field(Theme, label, input, hint, paper);

    /// <summary>两列字段网格：每列等宽，字段在列内横向铺满。</summary>
    protected GridContainer Grid(params Control[] fields)
    {
        var grid = new GridContainer { Columns = 2, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        grid.AddThemeConstantOverride("h_separation", S(18));
        grid.AddThemeConstantOverride("v_separation", S(16));
        foreach (var field in fields)
        {
            field.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            grid.AddChild(field);
        }
        return grid;
    }

    /// <summary>说明条：图标 + 弱化文字，用于规则提示与风险提醒。</summary>
    protected Control Note(string text, IconGlyph icon = IconGlyph.Info, Color? color = null, bool paper = false)
    {
        var tint = color ?? (paper ? UiTokens.InkSoft : UiTokens.TextMuted);
        var label = paper ? UiKit.PaperText(Theme, text, UiTokens.SizeLabel + 1, color: tint) : UiKit.Small(Theme, text, tint);
        label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var iconView = UiIcons.View(icon, S(16), tint);
        iconView.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        return UiKit.Row(S(10), iconView, label);
    }

    protected static OptionButton Options<T>(System.Collections.Generic.IEnumerable<T> items, Func<T, string> label, Func<T, bool>? selected = null) =>
        FormOptions.Build(items, label, selected);

    /// <summary>脚部：状态文字在左，“取消”与主动作在右；提交经统一回执处理。</summary>
    protected (Label Status, Button Submit) Footer(Control modal, string submitKey, Func<PlayerIntent?> build, bool closeOnAccept = true, IconGlyph icon = IconGlyph.Check)
    {
        var row = ModalFrame.Footer(modal);
        var status = ModalFrame.FooterStatus(modal);
        Button submit = null!;
        submit = UiKit.Button(Theme, Text.T(submitKey), () =>
        {
            if (build() is { } intent) Context.Submit(intent, status, submit, closeOnAccept);
        }, primary: true, icon: icon);
        submit.Disabled = !Context.Session.Connection.Current.AllowsWorldCommands;
        row.AddChild(UiKit.Ghost(Theme, Text.T("action.cancel"), Context.Close));
        row.AddChild(submit);
        return (status, submit);
    }
}
