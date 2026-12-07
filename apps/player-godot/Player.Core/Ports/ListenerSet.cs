/*
 * 核心职责：线程安全的订阅者集合，供端口实现广播不可变快照并返回可释放的取消订阅句柄。
 * 交互契约：Publish 在调用线程上依次回调当前订阅者的快照副本；单个订阅者抛出的异常交给注入的报告器，不影响其他订阅者。
 * 约束与禁忌：回调期间不持有锁，避免订阅者回调中再订阅造成死锁；禁止在此切换线程。
 */
using System;
using System.Collections.Generic;

namespace WorldPrism.Player.Core.Ports;

public sealed class ListenerSet<T>
{
    private readonly object _gate = new();
    private readonly List<Action<T>> _listeners = [];
    private readonly Action<Exception>? _reportFailure;

    public ListenerSet(Action<Exception>? reportFailure = null)
    {
        _reportFailure = reportFailure;
    }

    public IDisposable Add(Action<T> listener)
    {
        lock (_gate) _listeners.Add(listener);
        return new Subscription(this, listener);
    }

    public void Publish(T value)
    {
        Action<T>[] snapshot;
        lock (_gate) snapshot = _listeners.ToArray();
        foreach (var listener in snapshot)
        {
            try
            {
                listener(value);
            }
            catch (Exception error)
            {
                _reportFailure?.Invoke(error);
            }
        }
    }

    public void Clear()
    {
        lock (_gate) _listeners.Clear();
    }

    private void Remove(Action<T> listener)
    {
        lock (_gate) _listeners.Remove(listener);
    }

    private sealed class Subscription(ListenerSet<T> owner, Action<T> listener) : IDisposable
    {
        private bool _disposed;

        public void Dispose()
        {
            if (_disposed) return;
            _disposed = true;
            owner.Remove(listener);
        }
    }
}
