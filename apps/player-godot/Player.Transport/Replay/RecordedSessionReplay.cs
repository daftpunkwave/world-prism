/*
 * 核心职责：离线回放会话——按时间轴把真实服务端录制的玩家频道帧送入同一个投影 reducer，实现与实时会话相同的端口。
 * 交互契约：录像为 { schemaVersion, session, campaign, content, conversationPages, frames:[{atMs, frame}] }；
 *          回放速度可调并压缩长空档；暂停/继续只控制本地回放进度；命令、存档、恢复与重开一律以 replay-read-only 拒绝。
 * 约束与禁忌：不模拟任何世界规则，不生成录像之外的帧；回放状态在界面上必须可辨（连接阶段为 Replay）。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Transport.Replay;

public sealed class RecordedSessionReplay : IPlayerSessionPort, IConnectionStatusPort, IContentPort, IPlayerCommandPort,
    ICampaignControlPort, IConversationHistoryPort, IAsyncDisposable
{
    public const string ReadOnlyCode = "replay-read-only";
    public const string FinishedCode = "replay-finished";
    private const long Generation = 1;

    private readonly List<(long AtMs, string FrameText)> _frames;
    private readonly Dictionary<string, ConversationPageView> _pages;
    private readonly ITimeSource _time;
    private readonly double _speed;
    private readonly TimeSpan _maxGap;
    private readonly ListenerSet<ConnectionStatus> _status = new();
    private readonly ListenerSet<CampaignStatusView?> _campaignListeners = new();
    private readonly ListenerSet<IReadOnlyList<CommandRecord>> _ledger = new();
    private ConnectionStatus _current = new(ConnectionPhase.SignedOut);
    private CancellationTokenSource? _playback;
    private Task? _playTask;
    private volatile bool _paused;

    public RecordedSessionReplay(string recordingJson, ITimeSource time, double speed = 8.0, TimeSpan? maxGap = null)
    {
        _time = time;
        _speed = speed;
        _maxGap = maxGap ?? TimeSpan.FromSeconds(3);
        var root = JsonNode.Parse(recordingJson)?.AsObject() ?? throw new WireDecodeException("Recording", "not an object");
        Session = root["session"] is { } session ? WireJson.Decode<SessionDescriptor>(JsonSerializer.SerializeToElement(session)) : null;
        Campaign = root["campaign"] is { } campaign ? WireJson.Decode<CampaignStatusView>(JsonSerializer.SerializeToElement(campaign)) : null;
        Content = root["content"] is { } content ? WireJson.Decode<ClientContentView>(JsonSerializer.SerializeToElement(content)) : null;
        _pages = new Dictionary<string, ConversationPageView>(StringComparer.Ordinal);
        if (root["conversationPages"] is JsonObject pages)
        {
            foreach (var (agentId, page) in pages)
                if (page is not null) _pages[agentId] = WireJson.Decode<ConversationPageView>(JsonSerializer.SerializeToElement(page));
        }
        _frames = (root["frames"] as JsonArray ?? [])
            .Select(entry => (entry!["atMs"]!.GetValue<long>(), entry["frame"]!.ToJsonString()))
            .ToList();
        Store = new ProjectionStore();
        Projection = new ProjectionHub(Store);
    }

    public ProjectionStore Store { get; }

    public ProjectionHub Projection { get; }

    public SessionDescriptor? Session { get; }

    public CampaignStatusView? Campaign { get; }

    public ClientContentView? Content { get; }

    ConnectionStatus IConnectionStatusPort.Current => _current;

    public IReadOnlyList<CommandRecord> Ledger => [];

    public IDisposable Subscribe(Action<ConnectionStatus> listener) => _status.Add(listener);

    public IDisposable SubscribeCampaign(Action<CampaignStatusView?> listener) => _campaignListeners.Add(listener);

    public IDisposable SubscribeLedger(Action<IReadOnlyList<CommandRecord>> listener) => _ledger.Add(listener);

    public Task<SignInOutcome> SignInAsync(string playerToken, CancellationToken cancellationToken)
    {
        if (_frames.Count == 0) return Task.FromResult(new SignInOutcome(false, "replay-empty", null));
        Store.BeginConnection(Generation);
        _playback = new CancellationTokenSource();
        SetStatus(new ConnectionStatus(ConnectionPhase.Replay));
        _campaignListeners.Publish(Campaign);
        var token = _playback.Token;
        _playTask = Task.Run(() => PlayAsync(token), token);
        return Task.FromResult(new SignInOutcome(true, null, null));
    }

    public async Task SignOutAsync(CancellationToken cancellationToken)
    {
        await StopPlaybackAsync().ConfigureAwait(false);
        Store.Clear();
        SetStatus(new ConnectionStatus(ConnectionPhase.SignedOut));
    }

    public Task<CommandOutcome> StartCampaignAsync(string factionId, CancellationToken cancellationToken) =>
        Task.FromResult(CommandOutcome.NotSent(ReadOnlyCode));

    public Task<CommandOutcome> SubmitAsync(PlayerIntent intent, CancellationToken cancellationToken) =>
        Task.FromResult(CommandOutcome.NotSent(ReadOnlyCode));

    public Task<CommandOutcome> VerifyAsync(string commandId, CancellationToken cancellationToken) =>
        Task.FromResult(CommandOutcome.NotSent(ReadOnlyCode));

    public Task<OperationOutcome<ClockView>> PauseAsync(CancellationToken cancellationToken)
    {
        _paused = true;
        return Task.FromResult(CurrentClock());
    }

    public Task<OperationOutcome<ClockView>> ResumeAsync(CancellationToken cancellationToken)
    {
        _paused = false;
        return Task.FromResult(CurrentClock());
    }

    public bool PlaybackPaused => _paused;

    public IReadOnlyList<PendingOperation> PendingOperations => [];

    Task<OperationOutcome<PlayerOperationReceipt>> ICampaignControlPort.VerifyAsync(string operationId, CancellationToken cancellationToken) =>
        Task.FromResult(OperationOutcome<PlayerOperationReceipt>.Failure(ReadOnlyCode, null, false));

    public Task<OperationOutcome<SnapshotCreatedView>> SaveAsync(string label, CancellationToken cancellationToken) =>
        Task.FromResult(OperationOutcome<SnapshotCreatedView>.Failure(ReadOnlyCode, null, false));

    public Task<OperationOutcome<SnapshotListView>> ListSnapshotsAsync(CancellationToken cancellationToken) =>
        Task.FromResult(OperationOutcome<SnapshotListView>.Success(new SnapshotListView([])));

    public Task<OperationOutcome<RestoreResultView>> RestoreAsync(string snapshotId, CancellationToken cancellationToken) =>
        Task.FromResult(OperationOutcome<RestoreResultView>.Failure(ReadOnlyCode, null, false));

    public Task<OperationOutcome<ResetResultView>> ResetAsync(CancellationToken cancellationToken) =>
        Task.FromResult(OperationOutcome<ResetResultView>.Failure(ReadOnlyCode, null, false));

    /// <summary>只返回回放进度之前已发生的会话行，避免“剧透”录像后段。</summary>
    public Task<OperationOutcome<ConversationPageView>> LoadAsync(string agentId, long? beforeSeq, int limit, CancellationToken cancellationToken)
    {
        var tick = Store.Current?.Projection.Clock.WorldTick ?? 0;
        if (!_pages.TryGetValue(agentId, out var page))
            return Task.FromResult(OperationOutcome<ConversationPageView>.Success(new ConversationPageView(null, [])));
        var lines = page.Lines.Where(line => line.WorldTick <= tick && (beforeSeq is null || line.Seq < beforeSeq)).TakeLast(limit).ToList();
        return Task.FromResult(OperationOutcome<ConversationPageView>.Success(page with { Lines = lines }));
    }

    public async ValueTask DisposeAsync()
    {
        await StopPlaybackAsync().ConfigureAwait(false);
        Projection.Detach();
        _status.Clear();
        _campaignListeners.Clear();
        _ledger.Clear();
    }

    private async Task StopPlaybackAsync()
    {
        var playback = _playback;
        _playback = null;
        if (playback is null) return;
        try
        {
            await playback.CancelAsync().ConfigureAwait(false);
            if (_playTask is not null)
            {
                try { await _playTask.ConfigureAwait(false); }
                catch (OperationCanceledException) when (playback.IsCancellationRequested) { _paused = false; }
            }
        }
        finally { playback.Dispose(); _playTask = null; }
    }

    private async Task PlayAsync(CancellationToken ct)
    {
        var previous = _frames[0].AtMs;
        foreach (var (atMs, text) in _frames)
        {
            var gap = TimeSpan.FromMilliseconds((atMs - previous) / _speed);
            previous = atMs;
            await _time.Delay(gap < _maxGap ? gap : _maxGap, ct).ConfigureAwait(false);
            while (_paused) await _time.Delay(TimeSpan.FromMilliseconds(200), ct).ConfigureAwait(false);
            var frame = StreamFrameCodec.DecodeServerFrame(text);
            var outcome = Store.Apply(Generation, frame);
            Projection.Publish(outcome);
        }
        SetStatus(new ConnectionStatus(ConnectionPhase.Replay, FinishedCode));
    }

    private OperationOutcome<ClockView> CurrentClock() =>
        Store.Current is { } state
            ? OperationOutcome<ClockView>.Success(state.Projection.Clock)
            : OperationOutcome<ClockView>.Failure("not-ready", null, true);

    private void SetStatus(ConnectionStatus status)
    {
        _current = status;
        _status.Publish(status);
    }
}
