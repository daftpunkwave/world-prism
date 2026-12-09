/*
 * 核心职责：玩家 v1 HTTP 接口的类型化客户端，负责 Bearer 注入、请求期限、取消、响应严格解码与错误映射。
 * 交互契约：所有请求固定发往回环端点，不经系统代理、不跟随重定向；401 通过 SessionInvalidated 通知会话运行时。
 *          非 2xx 只采纳通过严格解码的统一错误信封，否则按状态码映射固定错误码。
 * 约束与禁忌：会话令牌只存在于本对象内存；禁止记录令牌、票据或响应正文；禁止对写请求做自动重试。
 */
using System;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Transport.Http;

public sealed class PlayerApiClient : IDisposable
{
    private static readonly TimeSpan RequestDeadline = TimeSpan.FromSeconds(35);
    private readonly HttpClient _http;
    private readonly LoopbackEndpoint _endpoint;
    private string? _sessionToken;
    private volatile bool _disposed;

    public PlayerApiClient(LoopbackEndpoint endpoint, HttpMessageHandler? handler = null)
    {
        _endpoint = endpoint;
        handler ??= new SocketsHttpHandler
        {
            UseProxy = false,
            AllowAutoRedirect = false,
            UseCookies = false,
            ConnectTimeout = TimeSpan.FromSeconds(5),
            PooledConnectionIdleTimeout = TimeSpan.FromSeconds(20),
        };
        _http = new HttpClient(handler, disposeHandler: true)
        {
            Timeout = System.Threading.Timeout.InfiniteTimeSpan,
            MaxResponseContentBufferSize = 8 * 1024 * 1024,
        };
    }

    public LoopbackEndpoint Endpoint => _endpoint;

    public bool HasSession => _sessionToken is not null;

    /// <summary>任意请求收到 401 时触发；会话运行时据此清理凭据与投影并回到登录。</summary>
    public event Action? SessionInvalidated;

    public void ForgetSession() => _sessionToken = null;

    public Task<ApiCallResult<HealthView>> HealthAsync(CancellationToken ct) => SendAsync<HealthView>(HttpMethod.Get, "health", null, ct, authenticated: false);

    public async Task<ApiCallResult<LoginResponse>> LoginAsync(string playerToken, CancellationToken ct)
    {
        var result = await SendAsync<LoginResponse>(HttpMethod.Post, "auth/login", new LoginRequest(playerToken), ct, authenticated: false).ConfigureAwait(false);
        if (result.Value is { } login) _sessionToken = login.SessionToken;
        return result;
    }

    public async Task LogoutAsync(CancellationToken ct)
    {
        if (_sessionToken is null) return;
        await SendAsync<LogoutResponse>(HttpMethod.Post, "auth/logout", new EmptyRequest(), ct).ConfigureAwait(false);
        _sessionToken = null;
    }

    public Task<ApiCallResult<SessionDescriptor>> SessionAsync(CancellationToken ct) => SendAsync<SessionDescriptor>(HttpMethod.Get, "session", null, ct);

    public Task<ApiCallResult<CampaignStatusView>> CampaignAsync(CancellationToken ct) => SendAsync<CampaignStatusView>(HttpMethod.Get, "campaign", null, ct);

    public Task<ApiCallResult<ClientContentView>> ContentAsync(CancellationToken ct) => SendAsync<ClientContentView>(HttpMethod.Get, "content", null, ct);

    public Task<ApiCallResult<StreamTicketView>> StreamTicketAsync(CancellationToken ct) => SendAsync<StreamTicketView>(HttpMethod.Post, "streams/ticket", new EmptyRequest(), ct);

    public Task<ApiCallResult<CommandReceipt>> SubmitCommandAsync(CommandEnvelope envelope, CancellationToken ct) =>
        SendAsync<CommandReceipt>(HttpMethod.Post, "commands", envelope, ct);

    public Task<ApiCallResult<CommandReceipt>> CommandReceiptAsync(string commandId, CancellationToken ct) =>
        SendAsync<CommandReceipt>(HttpMethod.Get, "commands/" + Uri.EscapeDataString(commandId), null, ct);

    public Task<ApiCallResult<WorldViewResponse>> WorldViewAsync(CancellationToken ct) => SendAsync<WorldViewResponse>(HttpMethod.Get, "world/view", null, ct);

    public Task<ApiCallResult<ConversationPageView>> ConversationAsync(string agentId, long? beforeSeq, int limit, CancellationToken ct)
    {
        var query = new StringBuilder("conversations/").Append(Uri.EscapeDataString(agentId)).Append("?limit=").Append(Math.Clamp(limit, 1, 100));
        if (beforeSeq is { } seq) query.Append("&beforeSeq=").Append(seq);
        return SendAsync<ConversationPageView>(HttpMethod.Get, query.ToString(), null, ct);
    }

    public Task<ApiCallResult<ClockView>> PauseAsync(ClockOperationRequest request, CancellationToken ct) => SendAsync<ClockView>(HttpMethod.Post, "campaign/pause", request, ct);

    public Task<ApiCallResult<ClockView>> ResumeAsync(ClockOperationRequest request, CancellationToken ct) => SendAsync<ClockView>(HttpMethod.Post, "campaign/resume", request, ct);

    public Task<ApiCallResult<SnapshotCreatedView>> CreateSnapshotAsync(SnapshotCreateRequest request, CancellationToken ct) =>
        SendAsync<SnapshotCreatedView>(HttpMethod.Post, "campaign/snapshots", request, ct);

    public Task<ApiCallResult<SnapshotListView>> ListSnapshotsAsync(CancellationToken ct) => SendAsync<SnapshotListView>(HttpMethod.Get, "campaign/snapshots", null, ct);

    public Task<ApiCallResult<RestoreResultView>> RestoreAsync(RestoreRequest request, CancellationToken ct) =>
        SendAsync<RestoreResultView>(HttpMethod.Post, "campaign/restore", request, ct);

    public Task<ApiCallResult<ResetResultView>> ResetAsync(ResetRequest request, CancellationToken ct) =>
        SendAsync<ResetResultView>(HttpMethod.Post, "campaign/reset", request, ct);

    public Task<ApiCallResult<PlayerOperationReceipt>> OperationReceiptAsync(string operationId, CancellationToken ct) =>
        SendAsync<PlayerOperationReceipt>(HttpMethod.Get, "campaign/operations/" + Uri.EscapeDataString(operationId), null, ct);

    public void Dispose() { _disposed = true; _http.Dispose(); }

    private async Task<ApiCallResult<T>> SendAsync<T>(HttpMethod method, string path, object? body, CancellationToken ct, bool authenticated = true)
        where T : class
    {
        if (ct.IsCancellationRequested || _disposed) return ApiCallResult<T>.Transport(TransportFailureKind.NotSent);
        if (authenticated && _sessionToken is null)
            return ApiCallResult<T>.Failed(new ApiError(401, "unauthenticated", false, string.Empty, null));
        using var request = new HttpRequestMessage(method, _endpoint.Api(path));
        if (authenticated) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _sessionToken);
        if (body is not null) request.Content = new StringContent(WireJson.Encode(body), Encoding.UTF8, "application/json");
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(RequestDeadline);
        try
        {
            using var response = await _http.SendAsync(request, HttpCompletionOption.ResponseContentRead, deadline.Token).ConfigureAwait(false);
            var payload = await response.Content.ReadAsStringAsync(deadline.Token).ConfigureAwait(false);
            if (response.IsSuccessStatusCode)
            {
                try { return ApiCallResult<T>.Success(WireJson.Decode<T>(payload)); }
                catch (WireDecodeException) { return ApiCallResult<T>.Transport(TransportFailureKind.InvalidResponse); }
            }
            if (response.StatusCode == HttpStatusCode.Unauthorized && authenticated)
            {
                _sessionToken = null;
                SessionInvalidated?.Invoke();
            }
            return ApiCallResult<T>.Failed(MapError((int)response.StatusCode, payload));
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            return ApiCallResult<T>.Transport(TransportFailureKind.Cancelled);
        }
        catch (OperationCanceledException)
        {
            return ApiCallResult<T>.Transport(TransportFailureKind.Timeout);
        }
        catch (HttpRequestException error) when (IsConnectRefusal(error))
        {
            return ApiCallResult<T>.Transport(TransportFailureKind.NotSent);
        }
        catch (HttpRequestException)
        {
            return ApiCallResult<T>.Transport(TransportFailureKind.ConnectionLost);
        }
        catch (ObjectDisposedException)
        {
            // 请求已经进入传输，释放可能发生在发出之后；必须保留结果不确定性。
            return ApiCallResult<T>.Transport(TransportFailureKind.ConnectionLost);
        }
    }

    private static bool IsConnectRefusal(HttpRequestException error) =>
        error.InnerException is SocketException { SocketErrorCode: SocketError.ConnectionRefused };

    private static ApiError MapError(int status, string payload)
    {
        try
        {
            var envelope = WireJson.Decode<ApiErrorEnvelope>(payload);
            return new ApiError(status, envelope.Error.Code, envelope.Error.Retryable, envelope.Error.SafeMessage, envelope.Error.TraceId);
        }
        catch (WireDecodeException)
        {
            // 无信封的非 2xx（代理或框架层）按状态码兜底，文案由界面本地化表提供。
            var (code, retryable) = status switch
            {
                400 => ("validation", false),
                401 => ("unauthenticated", false),
                403 => ("forbidden", false),
                404 => ("not-found", false),
                408 => ("not-ready", true),
                409 => ("invalid-state", false),
                429 => ("budget-exhausted", true),
                503 => ("not-ready", true),
                >= 500 => ("plugin-failed", true),
                _ => ("validation", false),
            };
            return new ApiError(status, code, retryable, string.Empty, null);
        }
    }

    private sealed record EmptyRequest;

    private sealed record LogoutResponse(bool Ok);
}
