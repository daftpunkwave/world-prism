/*
 * 核心职责：计算重连的指数退避等待时间（带上限与抖动）。
 * 交互契约：每次失败调用 NextDelay 推进计数；只有连接应用了完整快照、进入可用状态后才调用 Reset。
 * 约束与禁忌：拒帧、错误帧、hello 或 pong 都不得重置计数，否则持续拒绝会退化成固定间隔的热循环。
 */
using System;
using WorldPrism.Player.Core.Ports;

namespace WorldPrism.Player.Transport.Streams;

public sealed class ReconnectBackoff
{
    private static readonly TimeSpan BaseDelay = TimeSpan.FromMilliseconds(500);
    private static readonly TimeSpan MaxDelay = TimeSpan.FromSeconds(30);
    private readonly IJitterSource _jitter;

    public ReconnectBackoff(IJitterSource jitter)
    {
        _jitter = jitter;
    }

    public int Attempt { get; private set; }

    public TimeSpan NextDelay()
    {
        var exponent = Math.Min(Attempt, 16);
        Attempt++;
        var ceiling = Math.Min(MaxDelay.TotalMilliseconds, BaseDelay.TotalMilliseconds * Math.Pow(2, exponent));
        // 等比抖动：在 [ceiling/2, ceiling) 之间取值，既避免同步重连，又保持单调增长的期望。
        return TimeSpan.FromMilliseconds((ceiling / 2) + (_jitter.NextUnit() * ceiling / 2));
    }

    public void Reset() => Attempt = 0;
}
