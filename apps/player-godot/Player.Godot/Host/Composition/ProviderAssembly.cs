/*
 * 核心职责：一层装配的运行实例——按预检后的拓扑序创建并启动 provider，启动失败时反序释放已启动实例，结束时反序释放全部实例。
 * 交互契约：Start 成功后可通过 Started 读取实际生效的描述符（用于会话装配证据）；Dispose 幂等。
 * 约束与禁忌：任一必需 provider 启动失败即整层失败并抛出带能力 ID 的异常；可选 provider 失败只记录并隔离，不伪造能力已生效。
 */
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Godot;
using WorldPrism.Player.Godot.Host.Slots;
using WorldPrism.Player.Godot.Host.Threading;

namespace WorldPrism.Player.Godot.Host.Composition;

public sealed class AssemblyStartException(string capabilityId, Exception inner)
    : Exception($"provider for {capabilityId} failed to start: {inner.Message}", inner)
{
    public string CapabilityId { get; } = capabilityId;
}

public sealed class ProviderAssembly : IDisposable
{
    private readonly List<(ProviderDescriptor Descriptor, IClientProvider Provider)> _started = [];
    private readonly CapabilityTable _table;
    private readonly UiSlots _slots;
    private readonly Node3D _worldRoot;
    private readonly MainThreadQueue _mainThread;
    private readonly Action<string> _log;
    private bool _disposed;
    private readonly List<Task> _cleanups = [];

    public Task Cleanup => Task.WhenAll(_cleanups);

    public ProviderAssembly(CapabilityTable table, UiSlots slots, Node3D worldRoot, MainThreadQueue mainThread, Action<string> log)
    {
        _table = table;
        _slots = slots;
        _worldRoot = worldRoot;
        _mainThread = mainThread;
        _log = log;
    }

    public CapabilityTable Capabilities => _table;

    public IReadOnlyList<ProviderDescriptor> Started => _started.ConvertAll(entry => entry.Descriptor);

    public List<string> OptionalFailures { get; } = [];

    public void Start(IReadOnlyList<ProviderDescriptor> ordered)
    {
        foreach (var descriptor in ordered)
        {
            IClientProvider? provider = null;
            try
            {
                provider = descriptor.Factory();
                var context = new ProviderContext(descriptor, _table, _slots, _worldRoot, _mainThread, _log);
                provider.Start(context);
                if (!context.Provided) _table.Register(descriptor.CapabilityId, provider);
                // 运行时证据只需描述数据，不保留登录工厂闭包中的一次性玩家令牌。
                _started.Add((descriptor with { Factory = static () => throw new InvalidOperationException("runtime descriptor cannot be instantiated") }, provider));
                _log($"provider started {descriptor.CapabilityId} -> {descriptor.ImplementationId}@{descriptor.Version}");
            }
            catch (Exception error)
            {
                _table.Remove(descriptor.CapabilityId);
                // 启动到一半的 provider 字段可能还是空的，释放时再抛异常会掩盖真正的启动失败：单独兜住并记录。
                try
                {
                    provider?.Dispose();
                }
                catch (Exception disposeError)
                {
                    _log($"provider dispose after failed start {descriptor.CapabilityId}: {disposeError.GetType().Name}: {disposeError.Message}");
                }
                if (provider is not null) _cleanups.Add(provider.Cleanup);
                if (descriptor.Required)
                {
                    Dispose();
                    throw new AssemblyStartException(descriptor.CapabilityId, error);
                }
                OptionalFailures.Add(descriptor.CapabilityId);
                _log($"optional provider failed {descriptor.CapabilityId}: {error.GetType().Name}: {error.Message}");
            }
        }
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        for (var index = _started.Count - 1; index >= 0; index--)
        {
            var (descriptor, provider) = _started[index];
            try
            {
                provider.Dispose();
            }
            catch (Exception error)
            {
                _log($"provider dispose failed {descriptor.CapabilityId}: {error.Message}");
            }
            _cleanups.Add(provider.Cleanup);
            _table.Remove(descriptor.CapabilityId);
        }
        _started.Clear();
    }
}
