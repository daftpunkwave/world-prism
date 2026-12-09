/*
 * 核心职责：表达一次 HTTP 调用的三类结局——成功、服务端结构化错误、传输层失败。
 * 交互契约：传输层失败区分“请求未离开客户端”（可安全重试）与“请求可能已送达”（写操作只能只读核对）。
 * 约束与禁忌：SafeMessage 只取服务端信封或客户端固定文案，禁止拼接响应正文或异常堆栈。
 */
namespace WorldPrism.Player.Transport.Http;

public enum TransportFailureKind { NotSent, Timeout, ConnectionLost, Cancelled, InvalidResponse }

public sealed record ApiError(int HttpStatus, string Code, bool Retryable, string SafeMessage, string? TraceId);

public sealed record ApiCallResult<T>(T? Value, ApiError? Error, TransportFailureKind? TransportFailure)
    where T : class
{
    public bool IsSuccess => Value is not null;

    /// <summary>写请求是否可能已被服务端处理；为 true 时禁止自动重发。</summary>
    public bool MayHaveReachedServer => TransportFailure is TransportFailureKind.Timeout or TransportFailureKind.ConnectionLost
        or TransportFailureKind.Cancelled or TransportFailureKind.InvalidResponse
        || Error is { HttpStatus: >= 500 } or { HttpStatus: 408 };

    public static ApiCallResult<T> Success(T value) => new(value, null, null);

    public static ApiCallResult<T> Failed(ApiError error) => new(null, error, null);

    public static ApiCallResult<T> Transport(TransportFailureKind kind) => new(null, null, kind);
}
