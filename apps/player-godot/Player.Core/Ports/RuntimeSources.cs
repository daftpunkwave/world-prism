/*
 * 核心职责：声明可注入的时间、等待与随机源，供退避、心跳与超时逻辑使用。
 * 交互契约：生产实现使用系统时钟与 Task.Delay；验证程序注入确定性实现以复现时序。
 * 约束与禁忌：随机源只用于重连抖动；禁止用于生成业务 ID 或参与任何世界结果。
 */
using System;
using System.Threading;
using System.Threading.Tasks;

namespace WorldPrism.Player.Core.Ports;

public interface ITimeSource
{
    DateTimeOffset UtcNow { get; }

    Task Delay(TimeSpan duration, CancellationToken cancellationToken);
}

public interface IJitterSource
{
    /// <summary>返回 [0, 1) 内的抖动系数。</summary>
    double NextUnit();
}

public sealed class SystemTimeSource : ITimeSource
{
    public static SystemTimeSource Instance { get; } = new();

    public DateTimeOffset UtcNow => DateTimeOffset.UtcNow;

    public Task Delay(TimeSpan duration, CancellationToken cancellationToken) => Task.Delay(duration, cancellationToken);
}

public sealed class SystemJitterSource : IJitterSource
{
    public static SystemJitterSource Instance { get; } = new();

    public double NextUnit() => Random.Shared.NextDouble();
}
