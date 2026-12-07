/*
 * 核心职责：真实服务端会话运行时——登录、会话与协议校验、内容读取、流票据与订阅、帧应用与确认、断线重连和会话失效处理。
 * 交互契约：实现 IPlayerSessionPort、IConnectionStatusPort、IContentPort，并持有会话唯一的投影 reducer 与命令、运营、对话端口。
 *          新连接一律以空游标订阅；收到并应用完整快照后才进入 Live；恢复或重开后等待新分支快照再开放写操作。
 * 约束与禁忌：令牌只在内存；4401 或 forbidden 错误帧清理会话且停止重连；4408 重新领票；拒帧不重置退避；禁止在此实现游戏规则。
 */
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Transport.Http;
using WorldPrism.Player.Transport.Streams;

namespace WorldPrism.Player.Transport.Session;

public sealed class LivePlayerSession : IPlayerSessionPort, IConnectionStatusPort, IContentPort, IAsyncDisposable
{
    public const string SupportedProtocolVersion = "1";
    private const string PlayerRole = "player";
    private static readonly TimeSpan SnapshotWait = TimeSpan.FromSeconds(15);

    private readonly object _gate = new();
    private readonly PlayerApiClient _api;
    private readonly ITimeSource _time;
    private readonly ReconnectBackoff _backoff;
    private readonly ListenerSet<ConnectionStatus> _statusListeners;
    private readonly ListenerSet<CampaignStatusView?> _campaignListeners;
    private readonly Action<string> _log;
    private ConnectionStatus _status = new(ConnectionPhase.SignedOut);
    private SessionDescriptor? _session;
    private CampaignStatusView? _campaign;
    private ClientContentView? _content;
    private CancellationTokenSource? _streamCancellation;
    private Task? _streamLoop;
    private PlayerStreamConnection? _activeConnection;
    private long _connectionGeneration;
    private string? _awaitedBranchId;
    private bool _autoResumeAfterStart;
    private bool _hadCampaign;
    private readonly CancellationTokenSource _lifetime = new();
    private bool _disposed;

    public LivePlayerSession(LoopbackEndpoint endpoint, ITimeSource time, IJitterSource jitter, IRuntimeIdSource ids,
        Action<Exception>? reportFailure = null, Action<string>? log = null, PlayerApiClient? api = null)
    {
        _api = api ?? new PlayerApiClient(endpoint);
        _time = time;
        _backoff = new ReconnectBackoff(jitter);
        _log = log ?? (_ => { });
        _statusListeners = new ListenerSet<ConnectionStatus>(reportFailure);
        _campaignListeners = new ListenerSet<CampaignStatusView?>(reportFailure);
        Store = new ProjectionStore();
        Projection = new ProjectionHub(Store, reportFailure);
        Commands = new CommandGateway(_api, ids, Store, () => Current, time);
        Operations = new CampaignOperations(_api, ids, Store, ExpectBranchSwitch);
        Conversations = new ConversationHistory(_api);
        _api.SessionInvalidated += () => _ = ExpireSessionAsync("unauthenticated");
        Projection.SubscribeEvents(OnProjectionEvent);
    }

    public ProjectionStore Store { get; }

    public ProjectionHub Projection { get; }

    public CommandGateway Commands { get; }

    public CampaignOperations Operations { get; }

    public ConversationHistory Conversations { get; }

    public ConnectionStatus Current
    {
        get { lock (_gate) return _status; }
    }

    public SessionDescriptor? Session
    {
        get { lock (_gate) return _session; }
    }

    public CampaignStatusView? Campaign
    {
        get { lock (_gate) return _campaign; }
    }

    public ClientContentView? Content
    {
        get { lock (_gate) return _content; }
    }

    public IDisposable Subscribe(Action<ConnectionStatus> listener) => _statusListeners.Add(listener);

    public IDisposable SubscribeCampaign(Action<CampaignStatusView?> listener) => _campaignListeners.Add(listener);

    public async Task<SignInOutcome> SignInAsync(string playerToken, CancellationToken cancellationToken)
    {
        if (_disposed) return new SignInOutcome(false, "cancelled", null);
        using var attempt = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken, _lifetime.Token);
        cancellationToken = attempt.Token;
        await StopStreamAsync().ConfigureAwait(false);
        ClearSessionState();
        SetStatus(new ConnectionStatus(ConnectionPhase.SigningIn));

        var login = await _api.LoginAsync(playerToken, cancellationToken).ConfigureAwait(false);
        if (login.Value is null) return FailSignIn(login.Error, login.TransportFailure);
        if (!login.Value.Roles.Contains(PlayerRole))
        {
            _api.ForgetSession();
            return FailSignIn(new ApiError(403, "forbidden", false, string.Empty, null), null);
        }

        var session = await _api.SessionAsync(cancellationToken).ConfigureAwait(false);
        if (session.Value is null) return FailSignIn(session.Error, session.TransportFailure);
        if (!session.Value.Roles.Contains(PlayerRole) || session.Value.PrincipalId != login.Value.PrincipalId)
            return FailSignIn(new ApiError(403, "forbidden", false, string.Empty, null), null);
        if (session.Value.ProtocolVersion != SupportedProtocolVersion)
        {
            _api.ForgetSession();
            SetStatus(new ConnectionStatus(ConnectionPhase.ProtocolMismatch, "protocol-mismatch"));
            return new SignInOutcome(false, "protocol-mismatch", null);
        }

        var content = await _api.ContentAsync(cancellationToken).ConfigureAwait(false);
        if (content.Value is null) return FailSignIn(content.Error, content.TransportFailure);
        if (content.Value.Clock.SecondsPerTick < 1 || content.Value.Clock.EvaluationTick < 1)
            return FailSignIn(new ApiError(503, "not-ready", false, string.Empty, null), null);
        var campaign = await _api.CampaignAsync(cancellationToken).ConfigureAwait(false);
        if (campaign.Value is null) return FailSignIn(campaign.Error, campaign.TransportFailure);

        lock (_gate)
        {
            _session = session.Value;
            _content = content.Value;
            _campaign = campaign.Value;
            _hadCampaign = campaign.Value.Campaign is not null;
        }
        if (cancellationToken.IsCancellationRequested || _disposed)
            return FailSignIn(new ApiError(503, "cancelled", false, string.Empty, null), null);
        _campaignListeners.Publish(campaign.Value);
        StartStream();
        return new SignInOutcome(true, null, null);
    }

    public async Task SignOutAsync(CancellationToken cancellationToken)
    {
        await StopStreamAsync().ConfigureAwait(false);
        if (Current.Phase != ConnectionPhase.ServerUnavailable)
            await _api.LogoutAsync(cancellationToken).ConfigureAwait(false);
        _api.ForgetSession();
        ClearSessionState();
        SetStatus(new ConnectionStatus(ConnectionPhase.SignedOut));
    }

    public async Task<CommandOutcome> StartCampaignAsync(string factionId, CancellationToken cancellationToken)
    {
        var outcome = await Commands.SubmitAsync(new StartCampaignIntent(factionId), cancellationToken).ConfigureAwait(false);
        if (outcome.Kind == CommandOutcomeKind.Accepted)
        {
            lock (_gate) _autoResumeAfterStart = true;
            await RefreshCampaignAsync(cancellationToken).ConfigureAwait(false);
            // 流投影可能先于 HTTP 回执到达；已应用的开局状态也要消费一次自动继续标记。
            if (Store.Current is { } current && current.Projection.Campaign is not null)
                await OnStateCommittedAsync(current, false, cancellationToken).ConfigureAwait(false);
        }
        return outcome;
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed) return;
        _disposed = true;
        await _lifetime.CancelAsync().ConfigureAwait(false);
        await StopStreamAsync().ConfigureAwait(false);
        Projection.Detach();
        _statusListeners.Clear();
        _campaignListeners.Clear();
        _api.Dispose();
        _lifetime.Dispose();
    }

    /// <summary>恢复或重开受理后调用：在收到目标分支的快照之前保持同步中并禁用写操作。</summary>
    private void ExpectBranchSwitch(string branchId)
    {
        lock (_gate)
        {
            if (Store.Current?.BranchId == branchId) return;
            _awaitedBranchId = branchId;
        }
        SetStatus(new ConnectionStatus(ConnectionPhase.Syncing));
    }

    private void StartStream()
    {
        var cancellation = new CancellationTokenSource();
        lock (_gate)
        {
            _streamCancellation = cancellation;
            _streamLoop = Task.Run(() => RunStreamLoopAsync(cancellation.Token));
        }
    }

    private async Task StopStreamAsync()
    {
        CancellationTokenSource? cancellation;
        Task? loop;
        PlayerStreamConnection? connection;
        lock (_gate)
        {
            cancellation = _streamCancellation;
            loop = _streamLoop;
            connection = _activeConnection;
            _streamCancellation = null;
            _streamLoop = null;
        }
        if (cancellation is null) return;
        await cancellation.CancelAsync().ConfigureAwait(false);
        if (connection is not null) await connection.CloseAsync(StreamEndReason.ClientRequested, CancellationToken.None).ConfigureAwait(false);
        if (loop is not null)
        {
            try { await loop.ConfigureAwait(false); } catch (OperationCanceledException) { }
        }
        cancellation.Dispose();
    }

    private async Task RunStreamLoopAsync(CancellationToken ct)
    {
        var everLive = false;
        while (!ct.IsCancellationRequested)
        {
            SetStatus(new ConnectionStatus(everLive || _backoff.Attempt > 0 ? ConnectionPhase.Reconnecting : ConnectionPhase.Connecting,
                RetryAttempt: _backoff.Attempt));
            var ticket = await _api.StreamTicketAsync(ct).ConfigureAwait(false);
            if (ct.IsCancellationRequested) return;
            if (ticket.Value is null)
            {
                if (ticket.Error?.Code == "unauthenticated") return;
                SetStatus(new ConnectionStatus(ticket.TransportFailure == TransportFailureKind.NotSent ? ConnectionPhase.ServerUnavailable : ConnectionPhase.Reconnecting,
                    ticket.Error?.Code ?? "server-unavailable", ticket.Error?.SafeMessage, _backoff.Attempt));
                await DelayQuietly(_backoff.NextDelay(), ct).ConfigureAwait(false);
                continue;
            }

            var generation = Interlocked.Increment(ref _connectionGeneration);
            Store.BeginConnection(generation);
            var connection = new PlayerStreamConnection(_time);
            lock (_gate) _activeConnection = connection;
            StreamEnd end;
            try
            {
                var connectFailure = await connection.ConnectAsync(_api.Endpoint.Stream(ticket.Value.Ticket), ct).ConfigureAwait(false);
                if (connectFailure is not null)
                {
                    end = connectFailure;
                }
                else
                {
                    using var snapshotWatch = CancellationTokenSource.CreateLinkedTokenSource(ct);
                    var watchdog = WatchForSnapshotAsync(connection, generation, snapshotWatch.Token);
                    end = await connection.RunAsync(text => HandleMessageAsync(connection, generation, text, ct), ct).ConfigureAwait(false);
                    await snapshotWatch.CancelAsync().ConfigureAwait(false);
                    try { await watchdog.ConfigureAwait(false); } catch (OperationCanceledException) { }
                }
            }
            catch (Exception error) when (error is not OperationCanceledException)
            {
                // 连接被心跳线程中止时，消息处理里的发送会抛出套接字异常：按一次断线处理并进入重连，绝不让整个重连循环静默终止。
                _log($"stream failed: {error.GetType().Name}");
                end = new StreamEnd(StreamEndReason.ServerClosed, null, error.GetType().Name);
            }
            finally
            {
                lock (_gate) if (ReferenceEquals(_activeConnection, connection)) _activeConnection = null;
                await connection.DisposeAsync().ConfigureAwait(false);
            }

            everLive |= Current.Phase == ConnectionPhase.Live;
            if (ct.IsCancellationRequested || end.Reason == StreamEndReason.Cancelled) return;
            var phase = Current.Phase;
            if (phase is ConnectionPhase.SessionExpired or ConnectionPhase.ProtocolMismatch or ConnectionPhase.SignedOut) return;
            if (end.CloseCode == PlayerStreamConnection.SessionExpiredCloseCode)
            {
                await ExpireSessionAsync("session-expired").ConfigureAwait(false);
                return;
            }
            _log($"stream ended: {end.Reason} code={end.CloseCode}");
            // 4408 表示票据失效，立即重新领票；其余失败按退避等待。两者都计入退避次数。
            var delay = _backoff.NextDelay();
            if (end.CloseCode == PlayerStreamConnection.TicketInvalidCloseCode) delay = TimeSpan.FromMilliseconds(Math.Min(delay.TotalMilliseconds, 300));
            SetStatus(new ConnectionStatus(ConnectionPhase.Reconnecting, end.Reason.ToString(), null, _backoff.Attempt));
            await DelayQuietly(delay, ct).ConfigureAwait(false);
        }
    }

    private async Task WatchForSnapshotAsync(PlayerStreamConnection connection, long generation, CancellationToken ct)
    {
        await _time.Delay(SnapshotWait, ct).ConfigureAwait(false);
        if (Interlocked.Read(ref _connectionGeneration) == generation && Store.AwaitingSnapshot)
            await connection.CloseAsync(StreamEndReason.ProtocolViolation, CancellationToken.None).ConfigureAwait(false);
    }

    private async Task HandleMessageAsync(PlayerStreamConnection connection, long generation, string text, CancellationToken ct)
    {
        ServerFrame frame;
        try
        {
            frame = StreamFrameCodec.DecodeServerFrame(text);
        }
        catch (WireDecodeException error)
        {
            _log("stream frame rejected: " + error.ContractName);
            SetStatus(new ConnectionStatus(ConnectionPhase.Syncing, "invalid-frame"));
            await connection.CloseAsync(StreamEndReason.ProtocolViolation, CancellationToken.None).ConfigureAwait(false);
            return;
        }

        switch (frame)
        {
            case HelloFrame hello:
                if (hello.ProtocolVersion != SupportedProtocolVersion || !hello.Channels.Contains(StreamFrameCodec.PlayerChannel)
                    || hello.PrincipalId != Session?.PrincipalId)
                {
                    SetStatus(new ConnectionStatus(ConnectionPhase.ProtocolMismatch, "protocol-mismatch"));
                    await connection.CloseAsync(StreamEndReason.ProtocolViolation, CancellationToken.None).ConfigureAwait(false);
                    return;
                }
                await connection.SendAsync(StreamFrameCodec.EncodeSubscribe(StreamFrameCodec.PlayerChannel, null), ct).ConfigureAwait(false);
                SetStatus(new ConnectionStatus(ConnectionPhase.Syncing));
                return;
            case PingFrame:
                await connection.SendAsync(StreamFrameCodec.EncodePong(), ct).ConfigureAwait(false);
                return;
            case PongFrame:
                return;
            case ErrorFrame error:
                if (error.Code == "forbidden")
                {
                    await ExpireSessionAsync("forbidden").ConfigureAwait(false);
                }
                await connection.CloseAsync(StreamEndReason.ProtocolViolation, CancellationToken.None).ConfigureAwait(false);
                return;
        }

        var outcome = Store.Apply(generation, frame);
        switch (outcome.Disposition)
        {
            case FrameDisposition.Applied:
                if (outcome.AckStreamSeq is { } ack)
                    await connection.SendAsync(StreamFrameCodec.EncodeAck(StreamFrameCodec.PlayerChannel, ack), ct).ConfigureAwait(false);
                Projection.Publish(outcome);
                if (outcome.PublishedState is { } state) await OnStateCommittedAsync(state, frame is SnapshotFrame, ct).ConfigureAwait(false);
                return;
            case FrameDisposition.RequiresResync:
                _log("projection resync: " + outcome.Reason);
                SetStatus(new ConnectionStatus(ConnectionPhase.Syncing, "resync"));
                await connection.CloseAsync(StreamEndReason.ProtocolViolation, CancellationToken.None).ConfigureAwait(false);
                return;
            default:
                return;
        }
    }

    private async Task OnStateCommittedAsync(ProjectionState state, bool fromSnapshot, CancellationToken ct)
    {
        bool awaitingBranch;
        bool autoResume;
        bool campaignVanished;
        bool campaignAppeared;
        lock (_gate)
        {
            if (_session is not null && _session.WorldId == state.WorldId) _session = _session with { BranchId = state.BranchId };
            if (_awaitedBranchId is not null && _awaitedBranchId == state.BranchId) _awaitedBranchId = null;
            awaitingBranch = _awaitedBranchId is not null;
            var hasCampaign = state.Projection.Campaign is not null;
            campaignVanished = _hadCampaign && !hasCampaign;
            campaignAppeared = !_hadCampaign && hasCampaign;
            _hadCampaign = hasCampaign;
            autoResume = _autoResumeAfterStart && hasCampaign && state.Projection.Clock.Mode == ClockMode.Paused;
            if (autoResume) _autoResumeAfterStart = false;
        }

        if (fromSnapshot) _backoff.Reset();
        if (!awaitingBranch && Current.Phase != ConnectionPhase.Live) SetStatus(new ConnectionStatus(ConnectionPhase.Live));
        if (campaignVanished || campaignAppeared) await RefreshCampaignAsync(ct).ConfigureAwait(false);
        // 开局受理后的第一份有效快照仍为暂停时，按开局流程显式继续一次。
        if (autoResume) _ = Operations.ResumeAsync(ct);
    }

    private void OnProjectionEvent(ProjectionEvent projectionEvent)
    {
        if (projectionEvent is BranchSwitched switched) Commands.SupersedeBranch(switched.PreviousBranchId);
    }

    private async Task RefreshCampaignAsync(CancellationToken ct)
    {
        var campaign = await _api.CampaignAsync(ct).ConfigureAwait(false);
        if (campaign.Value is null) return;
        lock (_gate) _campaign = campaign.Value;
        _campaignListeners.Publish(campaign.Value);
    }

    private async Task ExpireSessionAsync(string code)
    {
        if (Current.Phase == ConnectionPhase.SessionExpired) return;
        SetStatus(new ConnectionStatus(ConnectionPhase.SessionExpired, code));
        _api.ForgetSession();
        CancellationTokenSource? cancellation;
        lock (_gate) cancellation = _streamCancellation;
        if (cancellation is not null) await cancellation.CancelAsync().ConfigureAwait(false);
        ClearSessionState();
    }

    private void ClearSessionState()
    {
        Store.Clear();
        lock (_gate)
        {
            _session = null;
            _content = null;
            _campaign = null;
            _awaitedBranchId = null;
            _autoResumeAfterStart = false;
            _hadCampaign = false;
        }
        _campaignListeners.Publish(null);
        _backoff.Reset();
    }

    private SignInOutcome FailSignIn(ApiError? error, TransportFailureKind? transportFailure)
    {
        _api.ForgetSession();
        var code = error?.Code ?? (transportFailure == TransportFailureKind.NotSent ? "server-unavailable" : "not-ready");
        var phase = transportFailure is not null && error is null ? ConnectionPhase.ServerUnavailable : ConnectionPhase.SignedOut;
        SetStatus(new ConnectionStatus(phase, code, error?.SafeMessage));
        return new SignInOutcome(false, code, error?.SafeMessage);
    }

    private readonly object _publishGate = new();

    /// <summary>
    /// 状态写入与发布在同一把发布锁里串行：流循环、会话失效回调与登出来自不同线程，
    /// 先写入的状态必须先发布，否则合并“最新值”的订阅方可能拿到过期状态（例如会话过期被随后的“重连中”覆盖）。
    /// </summary>
    private void SetStatus(ConnectionStatus status)
    {
        lock (_publishGate)
        {
            lock (_gate)
            {
                if (_status == status) return;
                _status = status;
            }
            _statusListeners.Publish(status);
        }
    }

    private async Task DelayQuietly(TimeSpan delay, CancellationToken ct)
    {
        try { await _time.Delay(delay, ct).ConfigureAwait(false); } catch (OperationCanceledException) { }
    }
}
