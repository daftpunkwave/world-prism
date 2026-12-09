/*
 * 核心职责：把会话端口的订阅回调切回 Godot 主线程，形成功能模块消费的 ISessionServices。
 * 交互契约：投影状态、连接状态与命令账本按订阅者合并为最新值后派发；投影事件与战役变化逐条派发；异步方法原样透传。
 * 约束与禁忌：Dispose 后不再派发任何回调，保证卸载的界面不会收到迟到通知；禁止在此缓存或改写投影。
 */
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Threading;

namespace WorldPrism.Player.Godot.Host.Wiring;

public sealed class MainThreadSessionServices : ISessionServices, IDisposable
{
    private readonly Dispatcher _dispatcher;

    public MainThreadSessionServices(SessionMode mode, IPlayerSessionPort session, IConnectionStatusPort connection, IProjectionPort projection,
        IPlayerCommandPort commands, ICampaignControlPort campaign, IConversationHistoryPort conversations, IContentPort content, MainThreadQueue queue)
    {
        _dispatcher = new Dispatcher(queue);
        Mode = mode;
        Session = new SessionAdapter(session, _dispatcher);
        Connection = new ConnectionAdapter(connection, _dispatcher);
        Projection = new ProjectionAdapter(projection, _dispatcher);
        Commands = new CommandAdapter(commands, _dispatcher);
        Campaign = campaign;
        Conversations = conversations;
        Content = content;
    }

    public SessionMode Mode { get; }

    public IPlayerSessionPort Session { get; }

    public IConnectionStatusPort Connection { get; }

    public IProjectionPort Projection { get; }

    public IPlayerCommandPort Commands { get; }

    public ICampaignControlPort Campaign { get; }

    public IConversationHistoryPort Conversations { get; }

    public IContentPort Content { get; }

    public void Dispose() => _dispatcher.Dispose();

    /// <summary>跟踪全部上游订阅，统一在释放时退订并屏蔽已排队的回调。</summary>
    private sealed class Dispatcher(MainThreadQueue queue) : IDisposable
    {
        private readonly List<IDisposable> _upstream = [];
        private int _nextKey;
        private readonly string _instanceId = Guid.NewGuid().ToString("N");
        private volatile bool _disposed;

        public IDisposable Latest<T>(Func<Action<T>, IDisposable> subscribe, Action<T> listener)
        {
            var key = "session#" + _instanceId + "#" + Interlocked.Increment(ref _nextKey);
            var gate = new Gate();
            var upstream = subscribe(value => queue.PostLatest(key, () => { if (!_disposed && gate.Open) listener(value); }));
            lock (_upstream) _upstream.Add(upstream);
            return new Subscription(gate, upstream);
        }

        public IDisposable Each<T>(Func<Action<T>, IDisposable> subscribe, Action<T> listener)
        {
            var gate = new Gate();
            var upstream = subscribe(value => queue.Post(() => { if (!_disposed && gate.Open) listener(value); }));
            lock (_upstream) _upstream.Add(upstream);
            return new Subscription(gate, upstream);
        }

        public void Dispose()
        {
            _disposed = true;
            lock (_upstream)
            {
                foreach (var subscription in _upstream) subscription.Dispose();
                _upstream.Clear();
            }
        }
    }

    private sealed class Gate
    {
        public volatile bool Open = true;
    }

    private sealed class Subscription(Gate gate, IDisposable upstream) : IDisposable
    {
        public void Dispose()
        {
            gate.Open = false;
            upstream.Dispose();
        }
    }

    private sealed class SessionAdapter(IPlayerSessionPort inner, Dispatcher dispatcher) : IPlayerSessionPort
    {
        public SessionDescriptor? Session => inner.Session;

        public CampaignStatusView? Campaign => inner.Campaign;

        public Task<SignInOutcome> SignInAsync(string playerToken, CancellationToken cancellationToken) => inner.SignInAsync(playerToken, cancellationToken);

        public Task SignOutAsync(CancellationToken cancellationToken) => inner.SignOutAsync(cancellationToken);

        public Task<CommandOutcome> StartCampaignAsync(string factionId, CancellationToken cancellationToken) => inner.StartCampaignAsync(factionId, cancellationToken);

        public IDisposable SubscribeCampaign(Action<CampaignStatusView?> listener) => dispatcher.Each<CampaignStatusView?>(inner.SubscribeCampaign, listener);
    }

    private sealed class ConnectionAdapter(IConnectionStatusPort inner, Dispatcher dispatcher) : IConnectionStatusPort
    {
        public ConnectionStatus Current => inner.Current;

        public IDisposable Subscribe(Action<ConnectionStatus> listener) => dispatcher.Latest<ConnectionStatus>(inner.Subscribe, listener);
    }

    private sealed class ProjectionAdapter(IProjectionPort inner, Dispatcher dispatcher) : IProjectionPort
    {
        public ProjectionState? Current => inner.Current;

        public IDisposable Subscribe(Action<ProjectionState> listener) => dispatcher.Latest<ProjectionState>(inner.Subscribe, listener);

        public IDisposable SubscribeEvents(Action<ProjectionEvent> listener) => dispatcher.Each<ProjectionEvent>(inner.SubscribeEvents, listener);
    }

    private sealed class CommandAdapter(IPlayerCommandPort inner, Dispatcher dispatcher) : IPlayerCommandPort
    {
        public IReadOnlyList<CommandRecord> Ledger => inner.Ledger;

        public Task<CommandOutcome> SubmitAsync(PlayerIntent intent, CancellationToken cancellationToken) => inner.SubmitAsync(intent, cancellationToken);

        public Task<CommandOutcome> VerifyAsync(string commandId, CancellationToken cancellationToken) => inner.VerifyAsync(commandId, cancellationToken);

        public IDisposable SubscribeLedger(Action<IReadOnlyList<CommandRecord>> listener) =>
            dispatcher.Latest<IReadOnlyList<CommandRecord>>(inner.SubscribeLedger, listener);
    }
}
