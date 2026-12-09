/*
 * 核心职责：实时会话接线——连接本机 TS 权威服务端，向功能模块提供主线程化的玩家端口。
 * 交互契约：启动时一次性交给登录调用的令牌随后丢弃；Dispose 取消登录并屏蔽回调，Cleanup 等待登录、登出和连接释放。
 * 约束与禁忌：不保留或记录令牌、不忽略后台故障、不让卸载中的会话重新启动流连接；网络只在该接线边界出现。
 */
using System;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Transport.Http;
using WorldPrism.Player.Transport.Session;

namespace WorldPrism.Player.Godot.Host.Wiring;

public sealed class LiveSessionProvider : IClientProvider
{
    private readonly string _serverAddress;
    private string? _playerToken;
    private readonly CancellationTokenSource _loginCancellation = new();
    private Task _login = Task.CompletedTask;
    private LivePlayerSession? _session;
    private MainThreadSessionServices? _services;
    private bool _disposed;

    public LiveSessionProvider(SessionRequest request)
    {
        _serverAddress = request.ServerAddress;
        _playerToken = request.PlayerToken;
    }

    public Task Cleanup { get; private set; } = Task.CompletedTask;

    public void Start(ProviderContext context)
    {
        var endpoint = LoopbackEndpoint.Parse(_serverAddress);
        var session = new LivePlayerSession(endpoint, SystemTimeSource.Instance, SystemJitterSource.Instance, new RuntimeIdGenerator(),
            error => context.Log("session callback failed: " + error.GetType().Name), context.Log);
        _session = session;
        _services = new MainThreadSessionServices(SessionMode.Live, session, session, session.Projection, session.Commands,
            session.Operations, session.Conversations, session, context.MainThread);
        context.Provide<ISessionServices>(_services);
        var token = _playerToken ?? string.Empty;
        _playerToken = null;
        var cancellation = _loginCancellation.Token;
        _login = session.SignInAsync(token, cancellation);
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        _services?.Dispose();
        _loginCancellation.Cancel();
        _playerToken = null;
        var session = _session;
        _session = null;
        Cleanup = ReleaseAsync(session);
    }

    private async Task ReleaseAsync(LivePlayerSession? session)
    {
        try
        {
            await _login.ConfigureAwait(false);
            if (session is null) return;
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(3));
            try { await session.SignOutAsync(deadline.Token).ConfigureAwait(false); }
            finally { await session.DisposeAsync().ConfigureAwait(false); }
        }
        finally { _loginCancellation.Dispose(); }
    }
}
