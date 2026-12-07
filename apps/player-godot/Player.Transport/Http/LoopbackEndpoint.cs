/*
 * 核心职责：校验并固定服务端回环地址，生成 HTTP 与 WebSocket 的绝对地址。
 * 交互契约：只接受 127.0.0.1、::1 或 localhost 的 http 地址；WebSocket 地址由同一主机与端口派生。
 * 约束与禁忌：禁止接受非回环主机，避免凭据经代理或外部网络转发；票据 URL 只交给连接对象，不进入日志。
 */
using System;
using WorldPrism.Player.Core.Identity;

namespace WorldPrism.Player.Transport.Http;

public sealed class LoopbackEndpoint
{
    public const string DefaultBaseAddress = "http://127.0.0.1:3000";

    private LoopbackEndpoint(Uri baseAddress)
    {
        BaseAddress = baseAddress;
    }

    public Uri BaseAddress { get; }

    public static LoopbackEndpoint Parse(string address)
    {
        var normalized = LoopbackAddress.Normalize(address);
        if (normalized is null)
            throw new ArgumentException("server address must be a credential-free loopback HTTP root URI", nameof(address));
        return new LoopbackEndpoint(new Uri(normalized));
    }

    public Uri Api(string relativePath) => new(BaseAddress, "api/v1/" + relativePath.TrimStart('/'));

    public Uri Stream(string ticket)
    {
        var builder = new UriBuilder(BaseAddress) { Scheme = "ws", Path = "api/v1/streams", Query = "ticket=" + Uri.EscapeDataString(ticket) };
        return builder.Uri;
    }
}
