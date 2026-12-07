/*
 * 核心职责：会话层反馈 provider——把投影事件与连接变化转换为提醒：派生提醒四级（紧急带一键飞向地点）、分支切换、断线与重连、
 *          会话失效或协议不兼容时回到登录；首次有效快照到达时把镜头带到灰港。
 * 交互契约：只消费投影事件与连接状态；回登录经 IHostLifecycle.EndSession，附带原因键供登录页说明。
 * 约束与禁忌：提醒只是展示，关闭提醒不改变权威状态；不从提醒文本推断任何规则结果。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Feedback;

public sealed class SessionFeedbackProvider : IClientProvider
{
    private readonly List<IDisposable> _subscriptions = [];
    private INotificationPort _notifications = null!;
    private ILocalizer _text = null!;
    private IHostLifecycle _host = null!;
    private ICameraPort _camera = null!;
    private IWorldStage _stage = null!;
    private ISelectionPort _selection = null!;
    private ConnectionPhase _lastPhase = ConnectionPhase.SigningIn;
    private bool _framedOnce;
    private bool _evaluatedAnnounced;

    public void Start(ProviderContext context)
    {
        var session = context.Require<ISessionServices>(CapabilityIds.Session);
        _notifications = context.Require<INotificationPort>(CapabilityIds.Notifications);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _host = context.Require<IHostLifecycle>(CapabilityIds.HostLifecycle);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        _selection = context.Require<ISelectionPort>(CapabilityIds.Selection);
        _subscriptions.Add(session.Projection.SubscribeEvents(OnEvent));
        _subscriptions.Add(session.Connection.Subscribe(OnConnection));
        _subscriptions.Add(session.Projection.Subscribe(OnState));
        OnConnection(session.Connection.Current);
        if (session.Projection.Current is { } current) OnState(current);
    }

    public void Dispose()
    {
        foreach (var subscription in _subscriptions) subscription.Dispose();
    }

    private void OnState(ProjectionState state)
    {
        if (!_framedOnce && _stage.Sites.TryGetValue("grayharbor", out var harbor))
        {
            _framedOnce = true;
            _camera.FocusOn(harbor.Focus, 210f);
        }
        if (!_evaluatedAnnounced && state.Projection.Campaign?.Status == CampaignStatus.Evaluated)
        {
            _evaluatedAnnounced = true;
            _notifications.Show(ToastLevel.Warning, _text.T("toast.evaluated"));
        }
    }

    private void OnEvent(ProjectionEvent projectionEvent)
    {
        switch (projectionEvent)
        {
            case NotificationArrived arrived:
                var notification = arrived.Notification;
                var level = notification.Kind switch
                {
                    NotificationKind.Urgent => ToastLevel.Urgent,
                    NotificationKind.Deadline => ToastLevel.Warning,
                    NotificationKind.Invite => ToastLevel.Info,
                    _ => ToastLevel.Info,
                };
                var title = _text.T("toast.notification." + ProjectionText.Kebab(notification.Kind));
                _notifications.Show(level, title, notification.Text, LocateFromText(notification.Text));
                break;
            case BranchSwitched:
                _notifications.Show(ToastLevel.Info, _text.T("toast.branch_switched"));
                break;
        }
    }

    /// <summary>
    /// 提醒文本里出现地点的简称时提供“一键飞过去”；只做文字匹配，不推断事件含义。
    /// 简称来自本地化表（locate.alias.&lt;地点 ID&gt;），与提醒正文同语言；按舞台地点遍历，不在代码里写地名。
    /// </summary>
    private Action? LocateFromText(string text)
    {
        foreach (var (nodeId, site) in _stage.Sites)
        {
            var key = "locate.alias." + nodeId;
            var alias = _text.T(key);
            if (alias == key || !text.Contains(alias, StringComparison.Ordinal)) continue;
            return () =>
            {
                _selection.Select(new SelectionTarget(SelectionKind.Node, nodeId));
                _camera.FocusOn(site.Focus, site.HitRadius * 2.4f);
            };
        }
        return null;
    }

    private void OnConnection(ConnectionStatus status)
    {
        switch (status.Phase)
        {
            case ConnectionPhase.Reconnecting when _lastPhase == ConnectionPhase.Live:
                _notifications.Show(ToastLevel.Warning, _text.T("toast.connection_lost"));
                break;
            case ConnectionPhase.Live when _lastPhase is ConnectionPhase.Reconnecting or ConnectionPhase.Syncing && _framedOnce:
                _notifications.Show(ToastLevel.Success, _text.T("toast.reconnected"));
                break;
            case ConnectionPhase.SessionExpired:
                _host.EndSession(status.ErrorCode is "forbidden" ? "forbidden" : status.ErrorCode is "unauthenticated" ? "unauthenticated" : "session-expired");
                break;
            case ConnectionPhase.ProtocolMismatch:
                _host.EndSession("protocol-mismatch");
                break;
            case ConnectionPhase.ServerUnavailable when _lastPhase is ConnectionPhase.SigningIn:
                _host.EndSession("server-unavailable");
                break;
            case ConnectionPhase.SignedOut when _lastPhase is ConnectionPhase.SigningIn:
                _host.EndSession(status.ErrorCode == "unauthenticated" ? "unauthenticated" : "server-unavailable");
                break;
        }
        _lastPhase = status.Phase;
    }
}
