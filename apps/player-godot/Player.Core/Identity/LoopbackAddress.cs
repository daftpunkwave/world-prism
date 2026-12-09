/*
 * 核心职责：统一校验并规范化服务端回环 HTTP 地址，供登录、传输与装配证据使用。
 * 交互契约：接受回环 IP 与 localhost 的根地址；拒绝用户凭据、查询、片段与非根路径，成功后只返回规范端点。
 * 约束与禁忌：不解析 DNS、不访问网络；含凭据的原始输入不得进入请求 URL、日志或装配证据。
 */
using System;
using System.Net;

namespace WorldPrism.Player.Core.Identity;

public static class LoopbackAddress
{
    public static bool IsLoopbackHttp(string address) => Normalize(address) is not null;

    public static string? Normalize(string address)
    {
        if (!Uri.TryCreate(address.Trim(), UriKind.Absolute, out var uri) || uri.Scheme != Uri.UriSchemeHttp
            || uri.UserInfo.Length > 0 || uri.Query.Length > 0 || uri.Fragment.Length > 0 || uri.AbsolutePath != "/") return null;
        var loopback = string.Equals(uri.Host, "localhost", StringComparison.OrdinalIgnoreCase)
            || (IPAddress.TryParse(uri.Host.Trim('[', ']'), out var ip) && IPAddress.IsLoopback(ip));
        return loopback ? uri.GetLeftPart(UriPartial.Authority) + "/" : null;
    }
}
