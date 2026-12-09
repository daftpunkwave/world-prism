/*
 * 核心职责：会话层存档 provider——纸层存档册：保存当前进度（带默认标签）、以台账行列出服务端存档（标签、日时、tick、创建时间）、
 *          确认后恢复为后继分支、确认后重新开局；确认以面板内的确认条完成，不弹出系统对话框。
 * 交互契约：实现 ICampaignOperationsUi；操作经 ICampaignControlPort，每次生成新的 operationId；恢复与重开受理后提示正在切换分支，
 *          直到新分支快照到达才恢复写操作（由会话运行时保证）。
 * 约束与禁忌：恢复与重开必须二次确认；结果未知时显示“结果待核对”，不重发；客户端不做本地存档。
 */
using System;
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Campaign;

public sealed class SaveLoadProvider : IClientProvider, ICampaignOperationsUi
{
    private ISessionServices _session = null!;
    private IUiTheme _theme = null!;
    private ILocalizer _text = null!;
    private INotificationPort _notifications = null!;
    private IAudioPort? _audio;
    private UiSlots _slots = null!;
    private Control? _modal;
    private VBoxContainer? _list;
    private Label? _status;
    private Control? _confirm;
    private VBoxContainer? _operations;
    private bool _saving;

    public void Start(ProviderContext context)
    {
        _session = context.Require<ISessionServices>(CapabilityIds.Session);
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _notifications = context.Require<INotificationPort>(CapabilityIds.Notifications);
        _slots = context.Slots;
        _audio = context.TryRequire<IAudioPort>(CapabilityIds.Audio);
        context.Provide<ICampaignOperationsUi>(this);
    }

    private int S(int pixels) => UiKit.Scaled(_theme, pixels);

    public void OpenSaveLoad()
    {
        Close();
        _modal = ModalFrame.Create(_theme, _text.T("saveload.title"), Close, 720, paper: true, kicker: _session.Content.Content?.ChapterTitle,
            seal: PaperSeal.Archive);
        var body = ModalFrame.Body(_modal);
        var clock = _session.Projection.Current?.Projection.Clock;
        var label = new LineEdit { Text = clock is null ? string.Empty : _text.Format("saveload.default_label", clock.Day, clock.Hour), MaxLength = 80 };
        var save = UiKit.Button(_theme, _text.T("saveload.save"), () => Save(label.Text), primary: true, icon: IconGlyph.Save);
        save.SizeFlagsVertical = Control.SizeFlags.ShrinkEnd;
        var writable = _session.Connection.Current.AllowsWorldCommands;
        save.Disabled = !writable;
        var field = UiKit.Field(_theme, _text.T("saveload.label"), label, paper: true);
        body.AddChild(UiKit.Row(S(12), field, save));

        body.AddChild(UiKit.SectionHeader(_theme, _text.T("saveload.list"), color: UiTokens.InkSoft));
        _list = UiKit.Column(0);
        _list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, S(260)), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        scroll.AddChild(_list);
        body.AddChild(scroll);
        _operations = UiKit.Column(S(8));
        body.AddChild(_operations);
        RefreshPending();
        _confirm = UiKit.Column(0);
        body.AddChild(_confirm);

        var footer = ModalFrame.Footer(_modal);
        _status = ModalFrame.FooterStatus(_modal);
        var reset = UiKit.Danger(_theme, _text.T("saveload.reset"), ConfirmReset, IconGlyph.Restore);
        reset.Disabled = !writable;
        footer.AddChild(reset);
        _slots.Mount(SlotName.Modal, _modal);
        Refresh();
    }

    public void Dispose()
    {
        _disposed = true;
        Close();
    }

    private bool _disposed;

    private async void Refresh()
    {
        var owner = _modal;
        var target = _list;
        var outcome = await _session.Campaign.ListSnapshotsAsync(CancellationToken.None);
        if (_disposed || target is null || !GodotObject.IsInstanceValid(target) || _list != target || _modal != owner) return;
        UiKit.ClearChildren(target);
        RefreshPending();
        if (outcome.Value is not { } list)
        {
            SetStatus(_text.Reason(outcome.ErrorCode, outcome.SafeMessage));
            return;
        }
        if (list.Snapshots.Count == 0)
        {
            _list.AddChild(UiKit.Margin(UiKit.PaperText(_theme, _text.T("saveload.empty"), UiTokens.SizeSmall, color: UiTokens.InkSoft), 0, S(12), 0, S(12)));
            return;
        }
        var index = list.Snapshots.Count;
        foreach (var snapshot in list.Snapshots) _list.AddChild(SnapshotRow(snapshot, index--));
    }

    private void RefreshPending()
    {
        if (_operations is null || !GodotObject.IsInstanceValid(_operations)) return;
        UiKit.ClearChildren(_operations);
        var pending = _session.Campaign.PendingOperations;
        _operations.Visible = pending.Count > 0;
        if (pending.Count == 0) return;
        _operations.AddChild(UiKit.SectionHeader(_theme, _text.T("saveload.pending"), color: UiTokens.InkSoft));
        foreach (var operation in pending)
        {
            Button verify = null!;
            verify = UiKit.Button(_theme, _text.T("action.verify"), () => Verify(operation.OperationId, verify), icon: IconGlyph.History);
            var label = UiKit.PaperText(_theme, _text.T("operation." + ProjectionText.Kebab(operation.OperationKind)), UiTokens.SizeSmall);
            label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            _operations.AddChild(UiKit.Row(S(8), label, UiKit.Mono(_theme, operation.OperationId, UiTokens.InkSoft, UiTokens.SizeMicro), verify));
        }
    }

    private async void Verify(string operationId, Button button)
    {
        var owner = _modal;
        button.Disabled = true;
        var outcome = await _session.Campaign.VerifyAsync(operationId, CancellationToken.None);
        if (_disposed || owner != _modal) return;
        if (outcome.Value is { } receipt)
        {
            SetStatus(receipt.Status == PlayerOperationStatus.Succeeded ? _text.T("saveload.operation_succeeded")
                : _text.Reason(receipt.Error?.Code, receipt.Error?.SafeMessage));
            RefreshPending();
            Refresh();
        }
        else
        {
            SetStatus(_text.T("action.unconfirmed"));
            if (GodotObject.IsInstanceValid(button)) button.Disabled = false;
        }
    }

    /// <summary>台账行：编号 · 标签（宋体）与日时 · tick · 创建时间，右侧“恢复”；行间以墨线分隔。</summary>
    private Control SnapshotRow(SnapshotView snapshot, int number)
    {
        var numberLabel = UiKit.Mono(_theme, number.ToString("00"), UiTokens.InkSoft, UiTokens.SizeMicro);
        numberLabel.CustomMinimumSize = new Vector2(S(30), 0);
        var title = UiKit.PaperText(_theme, snapshot.Label, UiTokens.SizeBody, serif: true, wrap: false);
        title.AddThemeFontOverride("font", _theme.Font(UiFontRole.SerifStrong));
        var meta = UiKit.Mono(_theme, $"{_text.Format("hud.day_hour", snapshot.Day, snapshot.WorldTick % 24)}  ·  {snapshot.CreatedAt.ToLocalTime():yyyy-MM-dd HH:mm}",
            UiTokens.InkSoft, UiTokens.SizeMicro);
        var info = UiKit.Column(S(3), title, meta);
        info.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var restore = UiKit.Button(_theme, _text.T("saveload.restore"), () => ConfirmRestore(snapshot), icon: IconGlyph.Restore);
        restore.CustomMinimumSize = new Vector2(0, S(38));
        restore.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        restore.Disabled = !_session.Connection.Current.AllowsWorldCommands;
        var row = UiKit.Row(S(12), numberLabel, info, restore);
        return UiKit.Column(0, UiKit.Margin(row, S(4), S(12), 0, S(12)), Rule.Horizontal(UiTokens.InkRule));
    }

    private async void Save(string label)
    {
        if (_saving) return;
        _saving = true;
        SetStatus(_text.T("action.submitted"));
        var outcome = await _session.Campaign.SaveAsync(string.IsNullOrWhiteSpace(label) ? "save" : label.Trim(), CancellationToken.None);
        _saving = false;
        // 等待期间会话可能已卸载：不再刷新列表或弹提醒。
        if (_disposed) return;
        RefreshPending();
        switch (outcome.Kind)
        {
            case OperationOutcomeKind.Succeeded:
                SetStatus(string.Empty);
                _audio?.Play("sfx.save.stamp");
                _notifications.Show(ToastLevel.Success, _text.Format("saveload.saved", _session.Projection.Current?.Projection.Clock is { } clock ? new ProjectionText(_text).When(clock, outcome.Value!.WorldTick) : string.Empty));
                Refresh();
                break;
            case OperationOutcomeKind.Unconfirmed:
                SetStatus(_text.T("action.unconfirmed"));
                break;
            default:
                SetStatus(_text.Reason(outcome.ErrorCode, outcome.SafeMessage));
                break;
        }
    }

    private void ConfirmRestore(SnapshotView snapshot) => Confirm(_text.Format("saveload.restore_confirm", snapshot.Label), async () =>
    {
        var owner = _modal;
        var outcome = await _session.Campaign.RestoreAsync(snapshot.SnapshotId, CancellationToken.None);
        Report(outcome.Kind, outcome.ErrorCode, outcome.SafeMessage, owner);
    });

    private void ConfirmReset() => Confirm(_text.T("saveload.reset_confirm"), async () =>
    {
        var owner = _modal;
        var outcome = await _session.Campaign.ResetAsync(CancellationToken.None);
        Report(outcome.Kind, outcome.ErrorCode, outcome.SafeMessage, owner);
    });

    private void Report(OperationOutcomeKind kind, string? code, string? message, Control? owner)
    {
        if (_disposed || owner != _modal) return;
        RefreshPending();
        if (kind == OperationOutcomeKind.Succeeded)
        {
            _notifications.Show(ToastLevel.Info, _text.T("saveload.waiting_branch"));
            Close();
        }
        else
        {
            SetStatus(kind == OperationOutcomeKind.Unconfirmed ? _text.T("action.unconfirmed") : _text.Reason(code, message));
        }
    }

    /// <summary>面板内确认条：朱色左边线的提示 + “取消 / 确认”；同一时间只保留一条。</summary>
    private void Confirm(string question, Action onConfirm)
    {
        if (_confirm is null || !GodotObject.IsInstanceValid(_confirm)) return;
        UiKit.ClearChildren(_confirm);
        var panel = new PanelContainer();
        var box = new StyleBoxFlat { BgColor = UiTokens.Seal with { A = 0.07f }, BorderColor = UiTokens.Seal, BorderWidthLeft = 3 };
        box.ContentMarginLeft = S(16);
        box.ContentMarginRight = S(14);
        box.ContentMarginTop = box.ContentMarginBottom = S(12);
        panel.AddThemeStyleboxOverride("panel", box);
        var text = UiKit.PaperText(_theme, question, UiTokens.SizeSmall);
        text.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var icon = UiIcons.View(IconGlyph.Warning, S(18), UiTokens.Seal);
        icon.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        var cancel = UiKit.Ghost(_theme, _text.T("action.cancel"), () => UiKit.ClearChildren(_confirm));
        var ok = UiKit.Button(_theme, _text.T("saveload.confirm"), () =>
        {
            UiKit.ClearChildren(_confirm);
            onConfirm();
        }, primary: true, icon: IconGlyph.Check);
        panel.AddChild(UiKit.Column(S(10), UiKit.Row(S(10), icon, text), UiKit.Row(S(8), UiKit.Spacer(), cancel, ok)));
        _confirm.AddChild(panel);
        UiKit.FadeIn(panel, _theme.ReduceMotion, UiTokens.MotionFast, 6f);
        ok.CallDeferred(Control.MethodName.GrabFocus);
    }

    private void SetStatus(string text)
    {
        if (_status is not null && GodotObject.IsInstanceValid(_status)) _status.Text = text;
    }

    private void Close()
    {
        if (_modal is not null && GodotObject.IsInstanceValid(_modal)) _slots.Unmount(_modal);
        _modal = null;
        _list = null;
        _operations = null;
        _status = null;
        _confirm = null;
    }
}
