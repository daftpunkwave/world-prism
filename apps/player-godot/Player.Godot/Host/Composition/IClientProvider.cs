/*
 * 核心职责：定义客户端 provider 的生命周期契约与启动上下文。
 * 交互契约：宿主按依赖顺序调用 Start，provider 通过上下文取得已启动的依赖能力、注册自己提供的能力实例并挂载界面；
 *          释放时宿主按启动的反序调用 Dispose，provider 须释放订阅、节点、计时器与资源句柄。
 * 约束与禁忌：provider 只能通过上下文解析自己声明过的依赖能力；禁止跨模块获取全局节点或静态单例。
 */
using System;
using System.Threading.Tasks;

namespace WorldPrism.Player.Godot.Host.Composition;

public interface IClientProvider : IDisposable
{
    void Start(ProviderContext context);

    /// <summary>Dispose 发起的异步网络清理；宿主退出前必须等待，默认无后台任务。</summary>
    Task Cleanup => Task.CompletedTask;
}
