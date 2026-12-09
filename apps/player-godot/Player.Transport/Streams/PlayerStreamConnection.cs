/*
 * 核心职责：一条玩家频道 WebSocket 连接——握手、单接收循环、按 EndOfMessage 组装 UTF-8 文本、串行发送与双向心跳。
 * 交互契约：RunAsync 在连接结束时返回关闭原因（服务端关闭码、心跳超时、超限或取消）；收到的完整文本帧交给回调处理。
 *          客户端按固定间隔发送 ping，并在活跃窗口内未收到任何帧时主动关闭。
 * 约束与禁忌：每条连接只有一个接收循环；发送经信号量串行；带票据的 URL 不写入异常消息或日志。
 */
using System;
using System.Buffers;
using System.IO;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Transport.Streams;

public enum StreamEndReason { ServerClosed, HeartbeatTimeout, MessageTooLarge, ProtocolViolation, ConnectFailed, Cancelled, ClientRequested }

public sealed record StreamEnd(StreamEndReason Reason, int? CloseCode, string? CloseDescription);

public sealed class PlayerStreamConnection : IAsyncDisposable
{
    public const int SessionExpiredCloseCode = 4401;
    public const int TicketInvalidCloseCode = 4408;

    /// <summary>客户端接收上限按投影实际体量设定；服务端的 64 KiB 是它对客户端入站帧的限制，与此无关。</summary>
    private const int MaxMessageBytes = 8 * 1024 * 1024;
    private static readonly TimeSpan PingInterval = TimeSpan.FromSeconds(15);
    private static readonly TimeSpan InactivityWindow = TimeSpan.FromSeconds(45);

    private readonly ClientWebSocket _socket = new();
    private readonly SemaphoreSlim _sendGate = new(1, 1);
    private readonly ITimeSource _time;
    private DateTimeOffset _lastFrameAt;
    private StreamEnd? _localEnd;

    public PlayerStreamConnection(ITimeSource time)
    {
        _time = time;
        _socket.Options.KeepAliveInterval = TimeSpan.Zero;
        _socket.Options.Proxy = null;
    }

    public async Task<StreamEnd?> ConnectAsync(Uri streamUri, CancellationToken ct)
    {
        try
        {
            using var connectDeadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            connectDeadline.CancelAfter(TimeSpan.FromSeconds(10));
            await _socket.ConnectAsync(streamUri, connectDeadline.Token).ConfigureAwait(false);
            _lastFrameAt = _time.UtcNow;
            return null;
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            return new StreamEnd(StreamEndReason.Cancelled, null, null);
        }
        catch (Exception)
        {
            // 握手被拒（如 4408 票据失效）时 ClientWebSocket 只报连接失败；关闭码在可用时一并返回。
            return new StreamEnd(StreamEndReason.ConnectFailed, (int?)_socket.CloseStatus, _socket.CloseStatusDescription);
        }
    }

    public Task SendAsync(string text, CancellationToken ct) => SendCoreAsync(text, ct);

    public async Task<StreamEnd> RunAsync(Func<string, Task> onMessage, CancellationToken ct)
    {
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct);
        var heartbeat = HeartbeatLoopAsync(linked.Token);
        try
        {
            return await ReceiveLoopAsync(onMessage, linked.Token).ConfigureAwait(false);
        }
        finally
        {
            await linked.CancelAsync().ConfigureAwait(false);
            try { await heartbeat.ConfigureAwait(false); } catch (OperationCanceledException) { }
        }
    }

    public async Task CloseAsync(StreamEndReason reason, CancellationToken ct)
    {
        _localEnd ??= new StreamEnd(reason, null, null);
        if (_socket.State is WebSocketState.Open or WebSocketState.CloseReceived)
        {
            try
            {
                using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
                deadline.CancelAfter(TimeSpan.FromSeconds(2));
                await _socket.CloseOutputAsync(WebSocketCloseStatus.NormalClosure, null, deadline.Token).ConfigureAwait(false);
            }
            catch (Exception) when (ct.IsCancellationRequested || _socket.State != WebSocketState.Open)
            {
            }
            catch (WebSocketException)
            {
            }
            catch (OperationCanceledException)
            {
            }
        }
        _socket.Abort();
    }

    public async ValueTask DisposeAsync()
    {
        await CloseAsync(StreamEndReason.ClientRequested, CancellationToken.None).ConfigureAwait(false);
        _socket.Dispose();
        _sendGate.Dispose();
    }

    private async Task<StreamEnd> ReceiveLoopAsync(Func<string, Task> onMessage, CancellationToken ct)
    {
        var rented = ArrayPool<byte>.Shared.Rent(64 * 1024);
        try
        {
            using var assembly = new MemoryStream();
            while (true)
            {
                WebSocketReceiveResult result;
                try
                {
                    result = await _socket.ReceiveAsync(rented, ct).ConfigureAwait(false);
                }
                catch (OperationCanceledException)
                {
                    return _localEnd ?? new StreamEnd(StreamEndReason.Cancelled, null, null);
                }
                catch (WebSocketException)
                {
                    return _localEnd ?? new StreamEnd(StreamEndReason.ServerClosed, (int?)_socket.CloseStatus, _socket.CloseStatusDescription);
                }

                if (result.MessageType == WebSocketMessageType.Close)
                    return _localEnd ?? new StreamEnd(StreamEndReason.ServerClosed, (int?)result.CloseStatus, result.CloseStatusDescription);
                if (result.MessageType != WebSocketMessageType.Text)
                {
                    await CloseAsync(StreamEndReason.ProtocolViolation, CancellationToken.None).ConfigureAwait(false);
                    return _localEnd!;
                }

                if (assembly.Length + result.Count > MaxMessageBytes)
                {
                    await CloseAsync(StreamEndReason.MessageTooLarge, CancellationToken.None).ConfigureAwait(false);
                    return _localEnd!;
                }
                assembly.Write(rented, 0, result.Count);
                if (!result.EndOfMessage) continue;

                _lastFrameAt = _time.UtcNow;
                string text;
                try
                {
                    text = new UTF8Encoding(false, throwOnInvalidBytes: true).GetString(assembly.GetBuffer(), 0, (int)assembly.Length);
                }
                catch (DecoderFallbackException)
                {
                    await CloseAsync(StreamEndReason.ProtocolViolation, CancellationToken.None).ConfigureAwait(false);
                    return _localEnd!;
                }
                assembly.SetLength(0);
                await onMessage(text).ConfigureAwait(false);
                if (_localEnd is not null) return _localEnd;
            }
        }
        finally
        {
            ArrayPool<byte>.Shared.Return(rented);
        }
    }

    private async Task HeartbeatLoopAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            await _time.Delay(PingInterval, ct).ConfigureAwait(false);
            if (_time.UtcNow - _lastFrameAt > InactivityWindow)
            {
                await CloseAsync(StreamEndReason.HeartbeatTimeout, CancellationToken.None).ConfigureAwait(false);
                return;
            }
            try
            {
                await SendCoreAsync(StreamFrameCodec.EncodePing(), ct).ConfigureAwait(false);
            }
            catch (WebSocketException)
            {
                return;
            }
        }
    }

    private async Task SendCoreAsync(string text, CancellationToken ct)
    {
        var bytes = Encoding.UTF8.GetBytes(text);
        await _sendGate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            if (_socket.State != WebSocketState.Open) return;
            await _socket.SendAsync(bytes, WebSocketMessageType.Text, endOfMessage: true, ct).ConfigureAwait(false);
        }
        finally
        {
            _sendGate.Release();
        }
    }
}
