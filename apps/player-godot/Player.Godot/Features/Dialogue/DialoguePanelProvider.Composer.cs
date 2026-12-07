/*
 * 核心职责：对话面板的输入区——状态行、输入框与发送键的可用状态（连接、回放只读）、时钟暂停提示与“继续时钟”、发送 dialogue.say 并翻译回执。
 * 交互契约：由 DialoguePanelProvider 在连接或投影变化时刷新；发送受理后显示“已提交，等待同步”，被拒显示原因，切换对象后迟到的回执被丢弃。
 * 约束与禁忌：只做输入长度与结构检查，授权由服务端裁决；不在客户端生成或预测回话。
 */
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Dialogue;

public sealed partial class DialoguePanelProvider
{
    private void SetStatus(string text)
    {
        _status.Text = text;
        _statusRow.Visible = text.Length > 0;
    }

    private void RefreshComposer()
    {
        var open = _session.Connection.Current.AllowsWorldCommands;
        _input.Editable = open;
        _send.Disabled = !open;
        var replay = _session.Mode == SessionMode.Replay;
        _readonlyChip.Visible = replay;
        _send.Visible = !replay;
        foreach (var child in _intents.GetChildren()) ((Button)child).Disabled = !open;
        if (_session.Mode == SessionMode.Replay) _input.PlaceholderText = _text.T("reason.replay-read-only");
        RefreshPausedNotice();
    }

    /// <summary>实时会话、已开局且时钟暂停时显示暂停提示（发言会被以 paused 拒绝）。</summary>
    private void RefreshPausedNotice()
    {
        if (_pausedRow is null) return;
        var projection = _session.Projection.Current?.Projection;
        _pausedRow.Visible = _session.Mode != SessionMode.Replay && projection?.Campaign is not null && projection.Clock.Mode == ClockMode.Paused;
    }

    private async void Resume()
    {
        _resume.Disabled = true;
        var outcome = await _session.Campaign.ResumeAsync(CancellationToken.None);
        if (!GodotObject.IsInstanceValid(_resume)) return;
        _resume.Disabled = false;
        if (outcome.Kind == OperationOutcomeKind.Failed) SetStatus(_text.T("dialogue.resume_failed"));
    }

    private async void Send()
    {
        if (_target is null) return;
        var text = _input.Text;
        var intent = new SpeakToCharacterIntent(_target, text);
        if (intent.ValidateInput() is { } error)
        {
            SetStatus(_text.T("reason." + error));
            return;
        }
        var generation = _generation;
        _send.Disabled = true;
        SetStatus(_text.T("action.submitted"));
        var outcome = await _session.Commands.SubmitAsync(intent, CancellationToken.None);
        if (!GodotObject.IsInstanceValid(_send)) return;
        _send.Disabled = false;
        if (generation != _generation) return;
        switch (outcome.Kind)
        {
            case CommandOutcomeKind.Accepted:
                _input.Text = string.Empty;
                if (outcome.Receipt?.AcceptedEventIds.Count > 0) SetStatus(_text.T("action.submitted"));
                break;
            case CommandOutcomeKind.Rejected:
                SetStatus(_text.Format("action.rejected", _text.Reason(outcome.ReasonCode, outcome.SafeMessage)));
                break;
            case CommandOutcomeKind.Unconfirmed:
                SetStatus(_text.T("action.unconfirmed"));
                break;
            default:
                SetStatus(_text.Format("action.not_sent", _text.Reason(outcome.ReasonCode, outcome.SafeMessage)));
                break;
        }
    }
}
