/*
 * 核心职责：会话层选择 provider——保存当前地图选择（地点、人物、队伍、任务、协议、证据）、当前对话对象与鼠标悬停对象，并广播变化。
 * 交互契约：实现 ISelectionPort；分支切换时清空选择与对话对象，避免旧分支的稳定 ID 被带入新分支的意图。
 * 约束与禁忌：选择只是视图状态，不代表任何世界事实；不缓存投影内容。
 */
using System;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Selection;

public sealed class SelectionStateProvider : IClientProvider, ISelectionPort
{
    private readonly ListenerSet<SelectionTarget?> _selection = new();
    private readonly ListenerSet<string?> _conversation = new();
    private readonly ListenerSet<SelectionTarget?> _hover = new();
    private IDisposable? _events;

    public SelectionTarget? Current { get; private set; }

    public string? ConversationTarget { get; private set; }

    public SelectionTarget? Hovered { get; private set; }

    public void Start(ProviderContext context)
    {
        var session = context.Require<ISessionServices>(CapabilityIds.Session);
        _events = session.Projection.SubscribeEvents(projectionEvent =>
        {
            if (projectionEvent is BranchSwitched)
            {
                Select(null);
                OpenConversation(null);
            }
        });
        context.Provide<ISelectionPort>(this);
    }

    public void Select(SelectionTarget? target)
    {
        if (Equals(Current, target)) return;
        Current = target;
        _selection.Publish(target);
    }

    public void OpenConversation(string? agentId)
    {
        if (ConversationTarget == agentId) return;
        ConversationTarget = agentId;
        _conversation.Publish(agentId);
    }

    public void Hover(SelectionTarget? target)
    {
        if (Equals(Hovered, target)) return;
        Hovered = target;
        _hover.Publish(target);
    }

    public IDisposable SubscribeHover(Action<SelectionTarget?> listener) => _hover.Add(listener);

    public IDisposable Subscribe(Action<SelectionTarget?> listener) => _selection.Add(listener);

    public IDisposable SubscribeConversation(Action<string?> listener) => _conversation.Add(listener);

    public void Dispose()
    {
        _events?.Dispose();
        _selection.Clear();
        _conversation.Clear();
        _hover.Clear();
    }
}
