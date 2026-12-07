/*
 * 核心职责：定义 reducer 对外发布的不可变投影状态、帧处理结果与投影事件。
 * 交互契约：ProjectionState 携带世界与分支身份、已应用序号与版本；BranchGeneration 在分支切换时递增，供功能模块作废旧选择与分页。
 * 约束与禁忌：状态对象一经发布不得修改；事件只描述已提交的投影变化，不代表规则结果的推断。
 */
using System.Collections.Generic;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Core.Projection;

public sealed record ProjectionState(
    string WorldId,
    string BranchId,
    long StreamSeq,
    long ProjectionVersion,
    int BranchGeneration,
    PlayerProjection Projection);

public enum FrameDisposition
{
    /// <summary>帧已完整解析并提交。</summary>
    Applied,

    /// <summary>重复、迟到或来自旧连接的帧，按协议直接丢弃。</summary>
    Ignored,

    /// <summary>出现缺口、超前序号或解码失败；保留旧游标，须断开并以空游标重新订阅。</summary>
    RequiresResync,
}

public abstract record ProjectionEvent;

public sealed record DialogueArrived(ConversationLine Line) : ProjectionEvent;

public sealed record NotificationArrived(PlayerNotificationView Notification) : ProjectionEvent;

public sealed record BranchSwitched(string? PreviousBranchId, string BranchId) : ProjectionEvent;

public sealed record FrameOutcome(
    FrameDisposition Disposition,
    long? AckStreamSeq,
    string? Reason,
    ProjectionState? PublishedState,
    IReadOnlyList<ProjectionEvent> Events)
{
    private static readonly IReadOnlyList<ProjectionEvent> NoEvents = [];

    public static FrameOutcome Ignored(string reason) => new(FrameDisposition.Ignored, null, reason, null, NoEvents);

    public static FrameOutcome Resync(string reason) => new(FrameDisposition.RequiresResync, null, reason, null, NoEvents);

    public static FrameOutcome AppliedState(ProjectionState state, long? ack, IReadOnlyList<ProjectionEvent>? events = null) =>
        new(FrameDisposition.Applied, ack, null, state, events ?? NoEvents);

    public static FrameOutcome AppliedEvents(IReadOnlyList<ProjectionEvent> events) =>
        new(FrameDisposition.Applied, null, null, null, events);
}
