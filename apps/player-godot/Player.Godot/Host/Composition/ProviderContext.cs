/*
 * 核心职责：provider 启动时的受限上下文——按声明解析依赖能力、登记自身能力实例、访问界面挂载槽、3D 根节点与主线程队列。
 * 交互契约：Require 只允许解析描述符 Requires 中声明的能力（含外壳层已启动的能力）；Provide 把实例登记到本 provider 的能力 ID。
 *          TryRequire 用于可选能力（如音频、天气）：已声明但未启动（可选 provider 失败或被关掉）时返回 null；
 *          未声明或类型不符仍是编程错误，照样抛出，不被吞掉。
 * 约束与禁忌：禁止解析未声明的能力（防止隐式依赖）；禁止暴露宿主内部的注册表或其他 provider 的实现对象。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host.Slots;
using WorldPrism.Player.Godot.Host.Threading;

namespace WorldPrism.Player.Godot.Host.Composition;

public sealed class CapabilityTable
{
    private readonly Dictionary<string, object> _instances = new(StringComparer.Ordinal);
    private readonly CapabilityTable? _parent;

    public CapabilityTable(CapabilityTable? parent = null)
    {
        _parent = parent;
    }

    public bool TryGet(string capabilityId, out object instance)
    {
        if (_instances.TryGetValue(capabilityId, out instance!)) return true;
        if (_parent is not null) return _parent.TryGet(capabilityId, out instance);
        instance = null!;
        return false;
    }

    public bool Contains(string capabilityId) => _instances.ContainsKey(capabilityId) || (_parent?.Contains(capabilityId) ?? false);

    internal void Register(string capabilityId, object instance) => _instances[capabilityId] = instance;

    internal void Remove(string capabilityId) => _instances.Remove(capabilityId);
}

public sealed class ProviderContext
{
    private readonly ProviderDescriptor _descriptor;
    private readonly CapabilityTable _table;
    private readonly HashSet<string> _declared;

    internal ProviderContext(ProviderDescriptor descriptor, CapabilityTable table, UiSlots slots, Node3D worldRoot,
        MainThreadQueue mainThread, Action<string> log)
    {
        _descriptor = descriptor;
        _table = table;
        _declared = descriptor.Requires.Select(r => r.CapabilityId).ToHashSet(StringComparer.Ordinal);
        Slots = slots;
        WorldRoot = worldRoot;
        MainThread = mainThread;
        Log = log;
    }

    public UiSlots Slots { get; }

    public Node3D WorldRoot { get; }

    public MainThreadQueue MainThread { get; }

    public Action<string> Log { get; }

    internal bool Provided { get; private set; }

    public T Require<T>(string capabilityId) where T : class
    {
        if (!_declared.Contains(capabilityId))
            throw new InvalidOperationException($"{_descriptor.ImplementationId} resolved undeclared capability {capabilityId}");
        if (!_table.TryGet(capabilityId, out var instance))
            throw new InvalidOperationException($"capability {capabilityId} is not started");
        return instance as T ?? throw new InvalidOperationException($"capability {capabilityId} does not implement {typeof(T).Name}");
    }

    public T? TryRequire<T>(string capabilityId) where T : class
    {
        if (!_declared.Contains(capabilityId))
            throw new InvalidOperationException($"{_descriptor.ImplementationId} resolved undeclared capability {capabilityId}");
        if (!_table.TryGet(capabilityId, out var instance)) return null;
        return instance as T ?? throw new InvalidOperationException($"capability {capabilityId} does not implement {typeof(T).Name}");
    }

    public void Provide<T>(T instance) where T : class
    {
        _table.Register(_descriptor.CapabilityId, instance);
        Provided = true;
    }
}
