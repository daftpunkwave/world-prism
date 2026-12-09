/*
 * 核心职责：声明玩家会话的能力端口——登录与开局、连接状态、授权投影订阅、命令提交、战役运营、对话分页与只读内容。
 * 交互契约：功能模块只通过这些接口读取不可变快照与提交意图；订阅返回的句柄释放后不再回调。回调可能来自后台线程，宿主负责切回主线程。
 * 约束与禁忌：端口不暴露 HttpClient、WebSocket 或令牌；禁止功能模块绕过端口直连服务端。
 */
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Core.Ports;

public enum ConnectionPhase
{
    SignedOut,
    SigningIn,
    AwaitingCampaign,
    Connecting,
    Syncing,
    Live,
    Reconnecting,
    SessionExpired,
    ServerUnavailable,
    ProtocolMismatch,
    Replay,
}

public sealed record ConnectionStatus(ConnectionPhase Phase, string? ErrorCode = null, string? SafeMessage = null, int RetryAttempt = 0)
{
    /// <summary>只有已应用完整快照且没有缺口时才允许战役内写操作。</summary>
    public bool AllowsWorldCommands => Phase == ConnectionPhase.Live;
}

public sealed record SignInOutcome(bool Succeeded, string? ErrorCode, string? SafeMessage);

public interface IConnectionStatusPort
{
    ConnectionStatus Current { get; }

    IDisposable Subscribe(Action<ConnectionStatus> listener);
}

public interface IPlayerSessionPort
{
    /// <summary>当前会话的非凭据身份（主体、世界、分支、协议）；未登录时为 null。</summary>
    SessionDescriptor? Session { get; }

    CampaignStatusView? Campaign { get; }

    Task<SignInOutcome> SignInAsync(string playerToken, CancellationToken cancellationToken);

    Task SignOutAsync(CancellationToken cancellationToken);

    Task<CommandOutcome> StartCampaignAsync(string factionId, CancellationToken cancellationToken);

    IDisposable SubscribeCampaign(Action<CampaignStatusView?> listener);
}

public interface IProjectionPort
{
    ProjectionState? Current { get; }

    IDisposable Subscribe(Action<ProjectionState> listener);

    IDisposable SubscribeEvents(Action<ProjectionEvent> listener);
}

public interface IPlayerCommandPort
{
    Task<CommandOutcome> SubmitAsync(PlayerIntent intent, CancellationToken cancellationToken);

    /// <summary>对结果待核对的命令只读查询回执；不会重新提交。</summary>
    Task<CommandOutcome> VerifyAsync(string commandId, CancellationToken cancellationToken);

    IReadOnlyList<CommandRecord> Ledger { get; }

    IDisposable SubscribeLedger(Action<IReadOnlyList<CommandRecord>> listener);
}

public interface ICampaignControlPort
{
    IReadOnlyList<PendingOperation> PendingOperations { get; }

    Task<OperationOutcome<PlayerOperationReceipt>> VerifyAsync(string operationId, CancellationToken cancellationToken);

    Task<OperationOutcome<ClockView>> PauseAsync(CancellationToken cancellationToken);

    Task<OperationOutcome<ClockView>> ResumeAsync(CancellationToken cancellationToken);

    Task<OperationOutcome<SnapshotCreatedView>> SaveAsync(string label, CancellationToken cancellationToken);

    Task<OperationOutcome<SnapshotListView>> ListSnapshotsAsync(CancellationToken cancellationToken);

    Task<OperationOutcome<RestoreResultView>> RestoreAsync(string snapshotId, CancellationToken cancellationToken);

    Task<OperationOutcome<ResetResultView>> ResetAsync(CancellationToken cancellationToken);
}

public interface IConversationHistoryPort
{
    Task<OperationOutcome<ConversationPageView>> LoadAsync(string agentId, long? beforeSeq, int limit, CancellationToken cancellationToken);
}

public interface IContentPort
{
    ClientContentView? Content { get; }
}
