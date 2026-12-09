/*
 * 核心职责：定义命令与运营操作的结果类型，以及按分支作用域登记的命令账本记录。
 * 交互契约：Accepted/Rejected 来自服务端回执；Unconfirmed 表示请求已交给传输层但结果未知，只能只读核对；NotSent 表示从未离开客户端。
 * 约束与禁忌：禁止把 Unconfirmed 自动重发或换新 ID 重试；分支切换后旧分支的待核对记录只读保留。
 */
using System;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Core.Commands;

public enum CommandOutcomeKind { Accepted, Rejected, Unconfirmed, NotSent }

public sealed record CommandOutcome(
    CommandOutcomeKind Kind,
    string? CommandId,
    CommandReceipt? Receipt,
    string? ReasonCode,
    string? SafeMessage)
{
    public static CommandOutcome FromReceipt(CommandReceipt receipt) =>
        new(receipt.CommandStatus == CommandStatus.Accepted ? CommandOutcomeKind.Accepted : CommandOutcomeKind.Rejected,
            receipt.CommandId, receipt, receipt.ReasonCode, receipt.SafeMessage);

    public static CommandOutcome Unconfirmed(string commandId, string? reasonCode) =>
        new(CommandOutcomeKind.Unconfirmed, commandId, null, reasonCode, null);

    public static CommandOutcome NotSent(string reasonCode, string? safeMessage = null) =>
        new(CommandOutcomeKind.NotSent, null, null, reasonCode, safeMessage);
}

public enum CommandRecordState { Submitting, Accepted, Rejected, Unconfirmed, Superseded }

/// <summary>命令账本条目；按受理时的在线分支与 commandId 识别。</summary>
public sealed record CommandRecord(
    string CommandId,
    string CommandType,
    string? BranchId,
    CommandRecordState State,
    string? ReasonCode,
    string? SafeMessage,
    DateTimeOffset SubmittedAt);

public enum OperationOutcomeKind { Succeeded, Failed, Unconfirmed }

public sealed record OperationOutcome<T>(OperationOutcomeKind Kind, T? Value, string? OperationId, string? ErrorCode, string? SafeMessage, bool Retryable)
    where T : class
{
    public static OperationOutcome<T> Success(T value, string? operationId = null) => new(OperationOutcomeKind.Succeeded, value, operationId, null, null, false);

    public static OperationOutcome<T> Failure(string errorCode, string? safeMessage, bool retryable, string? operationId = null) =>
        new(OperationOutcomeKind.Failed, null, operationId, errorCode, safeMessage, retryable);

    public static OperationOutcome<T> Pending(string operationId) => new(OperationOutcomeKind.Unconfirmed, null, operationId, null, null, false);
}
