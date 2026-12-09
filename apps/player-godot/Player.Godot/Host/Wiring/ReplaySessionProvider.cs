/*
 * 核心职责：会话层 player.session 的离线回放实现——读取打包的真实服务端录像，经回放运行时提供与实时会话相同的端口。
 * 交互契约：录像位于 RecordingPath；连接阶段固定为 Replay，界面据此标明“离线回放、只读”。
 * 约束与禁忌：不连接网络、不接受令牌；回放不包含任何客户端侧的规则模拟。
 */
using System;
using System.Threading;
using System.Threading.Tasks;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Transport.Replay;

namespace WorldPrism.Player.Godot.Host.Wiring;

public sealed class ReplaySessionProvider : IClientProvider
{
    public const string RecordingPath = "res://Assets/replay/prologue-session.json";
    private RecordedSessionReplay? _replay;
    private MainThreadSessionServices? _services;
    private Task _login = Task.CompletedTask;
    public Task Cleanup { get; private set; } = Task.CompletedTask;

    public void Start(ProviderContext context)
    {
        var json = FileAccess.GetFileAsString(RecordingPath);
        if (string.IsNullOrEmpty(json)) throw new InvalidOperationException("replay recording is missing");
        _replay = new RecordedSessionReplay(json, SystemTimeSource.Instance);
        _services = new MainThreadSessionServices(SessionMode.Replay, _replay, _replay, _replay.Projection, _replay, _replay, _replay, _replay, context.MainThread);
        context.Provide<ISessionServices>(_services);
        var replay = _replay;
        _login = replay.SignInAsync(string.Empty, CancellationToken.None);
    }

    public void Dispose()
    {
        _services?.Dispose();
        var replay = _replay;
        _replay = null;
        if (replay is not null) Cleanup = ReleaseAsync(replay);
    }

    private async Task ReleaseAsync(RecordedSessionReplay replay)
    {
        await _login.ConfigureAwait(false);
        await replay.DisposeAsync().ConfigureAwait(false);
    }
}
