/*
 * 核心职责：玩家自助运营端口——暂停、继续、存档、列档、恢复、重开及原 operationId 的只读核对。
 * 交互契约：版本取最近权威投影；写操作串行，响应未知时保留原操作并阻止换 ID 重发，读取和核对仍可用。
 *          恢复与重开受理后等待新分支快照；核对历史结果不再次切换在线分支。
 * 约束与禁忌：不自动重试、不在客户端回滚世界；404 或无效核对响应不能被当作失败终态。
 */
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Transport.Http;

namespace WorldPrism.Player.Transport.Session;

public sealed class CampaignOperations : ICampaignControlPort
{
    private readonly PlayerApiClient _api;
    private readonly IRuntimeIdSource _ids;
    private readonly ProjectionStore _store;
    private readonly Action<string> _expectBranch;
    private readonly SemaphoreSlim _writeGate = new(1, 1);
    private readonly object _pendingGate = new();
    private PendingOperation? _pending;

    public CampaignOperations(PlayerApiClient api, IRuntimeIdSource ids, ProjectionStore store, Action<string> expectBranch)
    {
        _api = api;
        _ids = ids;
        _store = store;
        _expectBranch = expectBranch;
    }

    public IReadOnlyList<PendingOperation> PendingOperations
    {
        get { lock (_pendingGate) return _pending is { } pending ? [pending] : []; }
    }

    public Task<OperationOutcome<ClockView>> PauseAsync(CancellationToken ct) => ClockOperation(PlayerOperationKind.Pause, ct);

    public Task<OperationOutcome<ClockView>> ResumeAsync(CancellationToken ct) => ClockOperation(PlayerOperationKind.Resume, ct);

    public Task<OperationOutcome<SnapshotCreatedView>> SaveAsync(string label, CancellationToken ct) =>
        Write(PlayerOperationKind.Snapshot, (id, token) => _api.CreateSnapshotAsync(new SnapshotCreateRequest(id, label), token), ct);

    public async Task<OperationOutcome<SnapshotListView>> ListSnapshotsAsync(CancellationToken ct) =>
        Map(await _api.ListSnapshotsAsync(ct).ConfigureAwait(false), null);

    public async Task<OperationOutcome<RestoreResultView>> RestoreAsync(string snapshotId, CancellationToken ct)
    {
        var outcome = await Write(PlayerOperationKind.Restore,
            (id, token) => _api.RestoreAsync(new RestoreRequest(id, snapshotId), token), ct).ConfigureAwait(false);
        if (outcome.Value is { } restored) _expectBranch(restored.BranchId);
        return outcome;
    }

    public async Task<OperationOutcome<ResetResultView>> ResetAsync(CancellationToken ct)
    {
        var outcome = await Write(PlayerOperationKind.Reset,
            (id, token) => _api.ResetAsync(new ResetRequest(id), token), ct).ConfigureAwait(false);
        if (outcome.Value is { } reset) _expectBranch(reset.BranchId);
        return outcome;
    }

    public async Task<OperationOutcome<PlayerOperationReceipt>> VerifyAsync(string operationId, CancellationToken ct)
    {
        if (!RuntimeIdGenerator.IsValid("op", operationId))
            return OperationOutcome<PlayerOperationReceipt>.Failure("validation", null, false, operationId);
        var result = await _api.OperationReceiptAsync(operationId, ct).ConfigureAwait(false);
        if (result.Value is not { } receipt) return OperationOutcome<PlayerOperationReceipt>.Pending(operationId);
        try { OperationReceiptRules.Validate(receipt); }
        catch (WireDecodeException) { return OperationOutcome<PlayerOperationReceipt>.Pending(operationId); }
        if (receipt.OperationId != operationId) return OperationOutcome<PlayerOperationReceipt>.Pending(operationId);
        lock (_pendingGate)
        {
            if (_pending is { } pending && pending.OperationId == operationId)
            {
                if (pending.OperationKind != receipt.OperationKind) return OperationOutcome<PlayerOperationReceipt>.Pending(operationId);
                _pending = null;
            }
        }
        return OperationOutcome<PlayerOperationReceipt>.Success(receipt, operationId);
    }

    private Task<OperationOutcome<ClockView>> ClockOperation(PlayerOperationKind kind, CancellationToken ct)
    {
        var state = _store.Current;
        if (state is null) return Task.FromResult(OperationOutcome<ClockView>.Failure("not-ready", null, true));
        return Write(kind, (id, token) => kind == PlayerOperationKind.Pause
            ? _api.PauseAsync(new ClockOperationRequest(id, state.Projection.Clock.RunVersion), token)
            : _api.ResumeAsync(new ClockOperationRequest(id, state.Projection.Clock.RunVersion), token), ct);
    }

    private async Task<OperationOutcome<T>> Write<T>(PlayerOperationKind kind,
        Func<string, CancellationToken, Task<ApiCallResult<T>>> call, CancellationToken ct) where T : class
    {
        try { await _writeGate.WaitAsync(ct).ConfigureAwait(false); }
        catch (OperationCanceledException) { return OperationOutcome<T>.Failure("cancelled", null, false); }
        try
        {
            lock (_pendingGate)
                if (_pending is { } pending) return OperationOutcome<T>.Pending(pending.OperationId);
            if (_store.Current is null || _store.AwaitingSnapshot)
                return OperationOutcome<T>.Failure("not-ready", null, true);
            var operationId = _ids.NewOperationId();
            var result = await call(operationId, ct).ConfigureAwait(false);
            var outcome = Map(result, operationId);
            if (outcome.Kind == OperationOutcomeKind.Unconfirmed)
                lock (_pendingGate) _pending = new PendingOperation(operationId, kind);
            return outcome;
        }
        finally { _writeGate.Release(); }
    }

    private static OperationOutcome<T> Map<T>(ApiCallResult<T> result, string? operationId) where T : class
    {
        if (result.Value is { } value) return OperationOutcome<T>.Success(value, operationId);
        if (result.MayHaveReachedServer && operationId is not null) return OperationOutcome<T>.Pending(operationId);
        if (result.Error is { } error) return OperationOutcome<T>.Failure(error.Code, error.SafeMessage, error.Retryable, operationId);
        return OperationOutcome<T>.Failure("server-unavailable", null, true, operationId);
    }
}
