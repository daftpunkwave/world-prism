/*
 * 核心职责：把后台线程（网络接收循环、HTTP 回调）的通知切回 Godot 主线程执行，并对高频状态做“只保留最新值”的合并。
 * 交互契约：Post 可在任意线程调用，动作在下一帧 _Process 中按投递顺序执行；PostLatest 以键合并，同键只执行最后一次。
 * 约束与禁忌：Node 与资源只能在主线程访问；单帧执行预算有限，超出的动作顺延到下一帧，避免卡帧；每帧的派发不做堆分配。
 *          “最新值”表的登记与取出在同一把锁里完成：后台线程覆盖旧值与主线程取走旧值交错时，键也不会丢出派发队列。
 */
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using Godot;

namespace WorldPrism.Player.Godot.Host.Threading;

public sealed partial class MainThreadQueue : Node
{
    private const double FrameBudgetMilliseconds = 6.0;
    private readonly ConcurrentQueue<Action> _actions = new();
    private readonly object _latestGate = new();
    private Dictionary<string, Action> _latest = new(StringComparer.Ordinal);
    private List<string> _latestOrder = [];
    // 主线程取走时与后台登记用的两套容器交换，取走后在锁外执行，不阻塞后台线程。
    private Dictionary<string, Action> _drainLatest = new(StringComparer.Ordinal);
    private List<string> _drainOrder = [];
    private Action<Exception>? _reportFailure;

    public void Configure(Action<Exception> reportFailure) => _reportFailure = reportFailure;

    public void Post(Action action) => _actions.Enqueue(action);

    public void PostLatest(string key, Action action)
    {
        lock (_latestGate)
        {
            if (!_latest.ContainsKey(key)) _latestOrder.Add(key);
            _latest[key] = action;
        }
    }

    public override void _Process(double delta)
    {
        var start = Stopwatch.GetTimestamp();
        lock (_latestGate)
        {
            (_latest, _drainLatest) = (_drainLatest, _latest);
            (_latestOrder, _drainOrder) = (_drainOrder, _latestOrder);
        }
        foreach (var key in _drainOrder) Run(_drainLatest[key]);
        _drainOrder.Clear();
        _drainLatest.Clear();
        while (Stopwatch.GetElapsedTime(start).TotalMilliseconds < FrameBudgetMilliseconds && _actions.TryDequeue(out var queued)) Run(queued);
    }

    private void Run(Action action)
    {
        try
        {
            action();
        }
        catch (Exception error)
        {
            _reportFailure?.Invoke(error);
        }
    }
}
