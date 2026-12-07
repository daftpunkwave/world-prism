/*
 * 核心职责：会话唯一的玩家投影 reducer，按序号、版本、分支与连接代次规则应用 snapshot/delta/append。
 * 交互契约：传输层每建立一条新连接先调用 BeginConnection；对每个解码后的帧调用 Apply，并按返回结果 ack 或触发重订阅。
 *          snapshot 建立世界与分支身份；delta 只在 streamSeq == 已应用序号 + 1 时整块替换顶层字段；append 只在序号等于已应用序号时去重派发。
 *          delta 未改动的顶层字段沿用上一版投影的同一实例（结构共享），订阅方可按引用判断某块数据是否变化、跳过无谓的重建。
 * 约束与禁忌：任何拒绝都保留旧游标与旧投影；等待快照期间不应用也不确认增量；禁止访问网络或 Godot。
 */
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Nodes;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Core.Projection;

public sealed class ProjectionStore
{
    private readonly object _gate = new();
    private readonly HashSet<string> _seenDialogueIds = new(StringComparer.Ordinal);
    private readonly HashSet<(NotificationKind Kind, string Text)> _seenNotificationKeys = new();
    private JsonObject? _document;
    private ProjectionState? _state;
    private long _connectionGeneration = -1;
    private bool _awaitingSnapshot = true;
    private int _branchGeneration;

    public ProjectionState? Current
    {
        get { lock (_gate) return _state; }
    }

    /// <summary>为 true 时战役内写操作必须禁用：投影可能落后或不连续。</summary>
    public bool AwaitingSnapshot
    {
        get { lock (_gate) return _awaitingSnapshot; }
    }

    public void BeginConnection(long connectionGeneration)
    {
        lock (_gate)
        {
            _connectionGeneration = connectionGeneration;
            _awaitingSnapshot = true;
        }
    }

    /// <summary>会话结束时清空身份与投影；之后的帧都会被视为旧连接而丢弃。</summary>
    public void Clear()
    {
        lock (_gate)
        {
            _document = null;
            _state = null;
            _awaitingSnapshot = true;
            _connectionGeneration = -1;
            _seenDialogueIds.Clear();
            _seenNotificationKeys.Clear();
        }
    }

    public FrameOutcome Apply(long connectionGeneration, ServerFrame frame)
    {
        lock (_gate)
        {
            if (connectionGeneration != _connectionGeneration)
                return FrameOutcome.Ignored("frame from a superseded connection");
            return frame switch
            {
                SnapshotFrame snapshot => ApplySnapshot(snapshot),
                DeltaFrame delta => ApplyDelta(delta),
                AppendFrame append => ApplyAppend(append),
                _ => FrameOutcome.Ignored("frame does not carry projection data"),
            };
        }
    }

    private FrameOutcome ApplySnapshot(SnapshotFrame frame)
    {
        if (frame.Channel != StreamFrameCodec.PlayerChannel)
            return FrameOutcome.Ignored("snapshot for another channel");

        PlayerProjection projection;
        try
        {
            projection = DecodeProjection(frame.Data);
        }
        catch (WireDecodeException error)
        {
            _awaitingSnapshot = true;
            return FrameOutcome.Resync(error.Message);
        }

        var events = new List<ProjectionEvent>();
        if (_state is not null)
        {
            if (!string.Equals(frame.WorldId, _state.WorldId, StringComparison.Ordinal))
            {
                _awaitingSnapshot = true;
                return FrameOutcome.Resync("snapshot belongs to another world");
            }
            if (string.Equals(frame.BranchId, _state.BranchId, StringComparison.Ordinal))
            {
                if (frame.StreamSeq < _state.StreamSeq)
                    return FrameOutcome.Ignored("snapshot older than applied cursor");
                if (frame.StreamSeq == _state.StreamSeq && frame.ProjectionVersion < _state.ProjectionVersion)
                    return FrameOutcome.Ignored("snapshot version older than applied projection");
            }
            else
            {
                // 分支切换：旧分支的去重记录、选择与分页全部作废。
                _branchGeneration++;
                _seenDialogueIds.Clear();
                _seenNotificationKeys.Clear();
                events.Add(new BranchSwitched(_state.BranchId, frame.BranchId));
            }
        }

        SeedDedupeKeys(projection);
        _document = (JsonObject)frame.Data.DeepClone();
        _state = new ProjectionState(frame.WorldId, frame.BranchId, frame.StreamSeq, frame.ProjectionVersion, _branchGeneration, projection);
        _awaitingSnapshot = false;
        return FrameOutcome.AppliedState(_state, frame.StreamSeq, events);
    }

    private FrameOutcome ApplyDelta(DeltaFrame frame)
    {
        if (frame.Channel != StreamFrameCodec.PlayerChannel)
            return FrameOutcome.Ignored("delta for another channel");
        if (_awaitingSnapshot || _state is null || _document is null)
            return FrameOutcome.Ignored("awaiting snapshot");
        if (frame.StreamSeq <= _state.StreamSeq)
            return FrameOutcome.Ignored("delta already applied");
        if (frame.StreamSeq != _state.StreamSeq + 1)
        {
            _awaitingSnapshot = true;
            return FrameOutcome.Resync($"sequence gap after {_state.StreamSeq}");
        }

        var merged = (JsonObject)_document.DeepClone();
        foreach (var (field, value) in frame.Set)
            merged[field] = value?.DeepClone();

        PlayerProjection projection;
        try
        {
            projection = DecodeProjection(merged);
        }
        catch (WireDecodeException error)
        {
            _awaitingSnapshot = true;
            return FrameOutcome.Resync(error.Message);
        }

        _document = merged;
        projection = Share(_state.Projection, projection, frame.Set);
        _state = _state with { StreamSeq = frame.StreamSeq, ProjectionVersion = frame.ProjectionVersion, Projection = projection };
        return FrameOutcome.AppliedState(_state, frame.StreamSeq);
    }

    private FrameOutcome ApplyAppend(AppendFrame frame)
    {
        if (frame.Channel != StreamFrameCodec.PlayerChannel)
            return FrameOutcome.Ignored("append for another channel");
        if (_awaitingSnapshot || _state is null)
            return FrameOutcome.Ignored("awaiting snapshot");
        if (frame.StreamSeq < _state.StreamSeq)
            return FrameOutcome.Ignored("append arrived late");
        if (frame.StreamSeq > _state.StreamSeq)
        {
            _awaitingSnapshot = true;
            return FrameOutcome.Resync("append ahead of applied cursor");
        }

        try
        {
            switch (frame.Kind)
            {
                case AppendKind.Dialogue:
                    var line = frame.AsDialogue();
                    return _seenDialogueIds.Add(line.DialogueId)
                        ? FrameOutcome.AppliedEvents([new DialogueArrived(line)])
                        : FrameOutcome.Ignored("dialogue already delivered");
                case AppendKind.Notification:
                    var notification = frame.AsNotification();
                    return _seenNotificationKeys.Add((notification.Kind, notification.Text))
                        ? FrameOutcome.AppliedEvents([new NotificationArrived(notification)])
                        : FrameOutcome.Ignored("notification already delivered");
                default:
                    return FrameOutcome.Ignored("unsupported append kind");
            }
        }
        catch (WireDecodeException error)
        {
            _awaitingSnapshot = true;
            return FrameOutcome.Resync(error.Message);
        }
    }

    /// <summary>快照已包含的对白与提醒视为已送达，避免随后的同序号 append 再次弹出。</summary>
    private void SeedDedupeKeys(PlayerProjection projection)
    {
        foreach (var line in projection.Conversations) _seenDialogueIds.Add(line.DialogueId);
        foreach (var notification in projection.Notifications) _seenNotificationKeys.Add((notification.Kind, notification.Text));
    }

    /// <summary>结构共享：delta 没有设置的顶层字段（线上名为属性名的小驼峰）取回上一版的实例，内容不变、引用也不变。</summary>
    private static PlayerProjection Share(PlayerProjection previous, PlayerProjection next, JsonObject set)
    {
        bool Changed(string field) => set.ContainsKey(field);
        return next with
        {
            Campaign = Changed("campaign") ? next.Campaign : previous.Campaign,
            Clock = Changed("clock") ? next.Clock : previous.Clock,
            Map = Changed("map") ? next.Map : previous.Map,
            Meters = Changed("meters") ? next.Meters : previous.Meters,
            Stockpiles = Changed("stockpiles") ? next.Stockpiles : previous.Stockpiles,
            Teams = Changed("teams") ? next.Teams : previous.Teams,
            Characters = Changed("characters") ? next.Characters : previous.Characters,
            Tasks = Changed("tasks") ? next.Tasks : previous.Tasks,
            Agreements = Changed("agreements") ? next.Agreements : previous.Agreements,
            Invitations = Changed("invitations") ? next.Invitations : previous.Invitations,
            Conversations = Changed("conversations") ? next.Conversations : previous.Conversations,
            Inbox = Changed("inbox") ? next.Inbox : previous.Inbox,
            Notebook = Changed("notebook") ? next.Notebook : previous.Notebook,
            AwaitingReplyFrom = Changed("awaitingReplyFrom") ? next.AwaitingReplyFrom : previous.AwaitingReplyFrom,
            Notifications = Changed("notifications") ? next.Notifications : previous.Notifications,
            CityResources = Changed("cityResources") ? next.CityResources : previous.CityResources,
        };
    }

    private static PlayerProjection DecodeProjection(JsonObject document)
    {
        var projection = WireJson.Decode<PlayerProjection>(JsonSerializer.SerializeToElement(document));
        ProjectionRules.Validate(projection);
        return projection;
    }
}
