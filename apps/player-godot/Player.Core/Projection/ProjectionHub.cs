/*
 * 核心职责：把 reducer 的帧处理结果广播给投影订阅者，实现 IProjectionPort。
 * 交互契约：会话运行时在 Apply 之后调用 Publish；订阅者收到的是同一个不可变 ProjectionState 与投影事件。
 * 约束与禁忌：只广播已提交的状态；禁止在此修改投影或缓存第二份世界。
 */
using System;
using WorldPrism.Player.Core.Ports;

namespace WorldPrism.Player.Core.Projection;

public sealed class ProjectionHub : IProjectionPort
{
    private readonly ProjectionStore _store;
    private readonly ListenerSet<ProjectionState> _stateListeners;
    private readonly ListenerSet<ProjectionEvent> _eventListeners;

    public ProjectionHub(ProjectionStore store, Action<Exception>? reportFailure = null)
    {
        _store = store;
        _stateListeners = new ListenerSet<ProjectionState>(reportFailure);
        _eventListeners = new ListenerSet<ProjectionEvent>(reportFailure);
    }

    public ProjectionState? Current => _store.Current;

    public IDisposable Subscribe(Action<ProjectionState> listener) => _stateListeners.Add(listener);

    public IDisposable SubscribeEvents(Action<ProjectionEvent> listener) => _eventListeners.Add(listener);

    public void Publish(FrameOutcome outcome)
    {
        if (outcome.Disposition != FrameDisposition.Applied) return;
        foreach (var projectionEvent in outcome.Events) _eventListeners.Publish(projectionEvent);
        if (outcome.PublishedState is { } state) _stateListeners.Publish(state);
    }

    public void Detach()
    {
        _stateListeners.Clear();
        _eventListeners.Clear();
    }
}
