/*
 * 核心职责：定义玩家运营结果的只读回执及按操作种类校验的成功载荷。
 * 交互契约：对应 GET /api/v1/campaign/operations/:operationId；已记录失败也以 HTTP 200 返回其安全错误，404 仍是结果待核对。
 * 约束与禁忌：只解码公开字段，不发起重试、不推断世界结果；回执必须与原 operationId 和操作种类关联。
 */
using System.Text.Json;

namespace WorldPrism.Player.Core.Protocol;

public enum PlayerOperationKind { Pause, Resume, Snapshot, Restore, Reset }
public enum PlayerOperationStatus { Succeeded, Failed }

public sealed record PlayerOperationError(string Code, bool Retryable, string SafeMessage);

public sealed record PlayerOperationReceipt(
    string OperationId,
    PlayerOperationKind OperationKind,
    PlayerOperationStatus Status,
    JsonElement? Result,
    PlayerOperationError? Error);

public sealed record PendingOperation(string OperationId, PlayerOperationKind OperationKind);

public static class OperationReceiptRules
{
    public static void Validate(PlayerOperationReceipt receipt)
    {
        if (!Identity.RuntimeIdGenerator.IsValid("op", receipt.OperationId))
            throw new WireDecodeException(nameof(PlayerOperationReceipt), "invalid operation ID");
        if (receipt.Status == PlayerOperationStatus.Failed)
        {
            if (receipt.Result is not null || receipt.Error is not { Code.Length: > 0, SafeMessage.Length: > 0 })
                throw new WireDecodeException(nameof(PlayerOperationReceipt), "failed receipt is incomplete");
            return;
        }
        if (receipt.Result is not { } result || receipt.Error is not null)
            throw new WireDecodeException(nameof(PlayerOperationReceipt), "successful receipt is incomplete");
        switch (receipt.OperationKind)
        {
            case PlayerOperationKind.Pause:
            case PlayerOperationKind.Resume:
                WireJson.Decode<ClockView>(result);
                break;
            case PlayerOperationKind.Snapshot:
                WireJson.Decode<SnapshotCreatedView>(result);
                break;
            case PlayerOperationKind.Restore:
                WireJson.Decode<RestoreResultView>(result);
                break;
            case PlayerOperationKind.Reset:
                WireJson.Decode<ResetResultView>(result);
                break;
        }
    }
}
