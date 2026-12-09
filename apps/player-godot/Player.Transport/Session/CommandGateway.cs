/*
 * 核心职责：玩家命令端口——前置检查、生成一次性 commandId、提交、记录分支作用域账本，以及只读核对待定结果。
 * 交互契约：只有 Live 且有有效快照时开放战役内命令；campaign.start 只在投影无战役时开放。
 *          回执决定 Accepted/Rejected；请求可能已送达却无回执时登记 Unconfirmed，供界面显示“结果待核对”。
 * 约束与禁忌：写请求交给传输层后禁止自动重发或换新 ID 重试；分支切换后旧分支的待定记录只标记作废，不再提交。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Transport.Http;

namespace WorldPrism.Player.Transport.Session;

public sealed class CommandGateway : IPlayerCommandPort
{
    private const int LedgerCapacity = 64;
    private readonly object _gate = new();
    private readonly PlayerApiClient _api;
    private readonly IRuntimeIdSource _ids;
    private readonly ProjectionStore _store;
    private readonly Func<ConnectionStatus> _status;
    private readonly ITimeSource _time;
    private readonly ListenerSet<IReadOnlyList<CommandRecord>> _listeners = new();
    private readonly List<CommandRecord> _ledger = [];

    public CommandGateway(PlayerApiClient api, IRuntimeIdSource ids, ProjectionStore store, Func<ConnectionStatus> status, ITimeSource time)
    {
        _api = api;
        _ids = ids;
        _store = store;
        _status = status;
        _time = time;
    }

    public IReadOnlyList<CommandRecord> Ledger
    {
        get { lock (_gate) return _ledger.ToArray(); }
    }

    public IDisposable SubscribeLedger(Action<IReadOnlyList<CommandRecord>> listener) => _listeners.Add(listener);

    public async Task<CommandOutcome> SubmitAsync(PlayerIntent intent, CancellationToken cancellationToken)
    {
        if (intent.ValidateInput() is { } inputError) return CommandOutcome.NotSent(inputError);
        if (!IsOpenFor(intent)) return CommandOutcome.NotSent("not-ready");

        var envelope = CommandEnvelopeFactory.Create(intent, _ids);
        var branchId = _store.Current?.BranchId;
        Record(new CommandRecord(envelope.CommandId, envelope.Type, branchId, CommandRecordState.Submitting, null, null, _time.UtcNow));

        var result = await _api.SubmitCommandAsync(envelope, cancellationToken).ConfigureAwait(false);
        if (_store.Current?.BranchId != branchId)
        {
            Update(envelope.CommandId, CommandRecordState.Superseded, "branch-switched", null);
            return CommandOutcome.Unconfirmed(envelope.CommandId, "branch-switched");
        }
        if (result.Value is { } candidate && candidate.CommandId != envelope.CommandId)
        {
            Update(envelope.CommandId, CommandRecordState.Unconfirmed, "result-unconfirmed", null);
            return CommandOutcome.Unconfirmed(envelope.CommandId, "result-unconfirmed");
        }
        if (result.Value is { } receipt)
        {
            var outcome = CommandOutcome.FromReceipt(receipt);
            Update(envelope.CommandId, outcome.Kind == CommandOutcomeKind.Accepted ? CommandRecordState.Accepted : CommandRecordState.Rejected,
                receipt.ReasonCode, receipt.SafeMessage);
            return outcome;
        }
        if (result.MayHaveReachedServer)
        {
            Update(envelope.CommandId, CommandRecordState.Unconfirmed, "result-unconfirmed", null);
            return CommandOutcome.Unconfirmed(envelope.CommandId, "result-unconfirmed");
        }
        if (result.Error is { } error)
        {
            // 认证、校验、版本等明确拒绝才判为未发出；5xx 与请求期限不能保证没有世界副作用。
            Update(envelope.CommandId, CommandRecordState.Rejected, error.Code, error.SafeMessage);
            return CommandOutcome.NotSent(error.Code, error.SafeMessage);
        }
        Update(envelope.CommandId, CommandRecordState.Rejected, "server-unavailable", null);
        return CommandOutcome.NotSent("server-unavailable");
    }

    public async Task<CommandOutcome> VerifyAsync(string commandId, CancellationToken cancellationToken)
    {
        CommandRecord? record;
        lock (_gate) record = _ledger.FirstOrDefault(entry => entry.CommandId == commandId);
        if (record is null) return CommandOutcome.NotSent("not-found");
        // 命令只按受理时的在线分支核对；分支已切换时保留“结果待核对”，不跨分支查询。
        if (record.State == CommandRecordState.Superseded || record.BranchId != _store.Current?.BranchId)
            return CommandOutcome.Unconfirmed(commandId, "branch-switched");

        var result = await _api.CommandReceiptAsync(commandId, cancellationToken).ConfigureAwait(false);
        if (record.BranchId != _store.Current?.BranchId) return CommandOutcome.Unconfirmed(commandId, "branch-switched");
        if (result.Value is { } receipt && receipt.CommandId == commandId)
        {
            var outcome = CommandOutcome.FromReceipt(receipt);
            Update(commandId, outcome.Kind == CommandOutcomeKind.Accepted ? CommandRecordState.Accepted : CommandRecordState.Rejected,
                receipt.ReasonCode, receipt.SafeMessage);
            return outcome;
        }
        return CommandOutcome.Unconfirmed(commandId, result.Error?.Code ?? "result-unconfirmed");
    }

    /// <summary>分支切换时作废旧分支上仍在提交或待核对的命令。</summary>
    public void SupersedeBranch(string? previousBranchId)
    {
        bool changed = false;
        lock (_gate)
        {
            for (var index = 0; index < _ledger.Count; index++)
            {
                var entry = _ledger[index];
                if (entry.BranchId == previousBranchId && entry.State is CommandRecordState.Submitting or CommandRecordState.Unconfirmed)
                {
                    _ledger[index] = entry with { State = CommandRecordState.Superseded };
                    changed = true;
                }
            }
        }
        if (changed) PublishLedger();
    }

    private bool IsOpenFor(PlayerIntent intent)
    {
        var state = _store.Current;
        if (!_status().AllowsWorldCommands || _store.AwaitingSnapshot || state is null) return false;
        var hasCampaign = state.Projection.Campaign is not null;
        return intent is StartCampaignIntent ? !hasCampaign : hasCampaign;
    }

    private void Record(CommandRecord record)
    {
        lock (_gate)
        {
            _ledger.Add(record);
            if (_ledger.Count > LedgerCapacity) _ledger.RemoveAt(0);
        }
        PublishLedger();
    }

    private void Update(string commandId, CommandRecordState state, string? reasonCode, string? safeMessage)
    {
        lock (_gate)
        {
            var index = _ledger.FindIndex(entry => entry.CommandId == commandId);
            if (index >= 0) _ledger[index] = _ledger[index] with { State = state, ReasonCode = reasonCode, SafeMessage = safeMessage };
        }
        PublishLedger();
    }

    private void PublishLedger() => _listeners.Publish(Ledger);
}
