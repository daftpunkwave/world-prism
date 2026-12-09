/*
 * 核心职责：定义 v1 命令信封、各玩家命令的载荷与命令回执。
 * 交互契约：commandId 由调用方生成并在同一意图内复用；schemaVersion 固定为 1；可选字段写出时省略而不是写 null。
 * 约束与禁忌：禁止在客户端判定命令能否成功；受理与拒绝只以服务端回执为准。
 */
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace WorldPrism.Player.Core.Protocol;

public static class CommandTypes
{
    public const string CampaignStart = "campaign.start";
    public const string DialogueSay = "dialogue.say";
    public const string BroadcastSay = "broadcast.say";
    public const string InformationShare = "information.share";
    public const string AgreementPropose = "agreement.propose";
    public const string AgreementRespond = "agreement.respond";
    public const string TaskDispatch = "task.dispatch";
    public const string TaskCancel = "task.cancel";
    public const string PolicySet = "policy.set";
}

public sealed record CommandEnvelope(
    string CommandId,
    string Type,
    int SchemaVersion,
    object Payload,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, long>? ExpectedVersions = null);

public sealed record CampaignStartPayload(string FactionId);

public sealed record DialogueSayPayload(string TargetAgentId, string Text);

public sealed record BroadcastSayPayload(string Text);

public sealed record InformationSharePayload(string EvidenceId, IReadOnlyList<string> Audience);

public sealed record AgreementProposePayload(IReadOnlyList<string> Parties, IReadOnlyList<AgreementTerm> Terms, int? ExpiresInTicks = null);

public enum AgreementResponse { Accept, Reject, Counter }

public sealed record AgreementRespondPayload(string AgreementId, AgreementResponse Response, IReadOnlyList<AgreementTerm>? CounterTerms = null);

public sealed record TaskDispatchPayload(
    TaskType TaskType,
    string TeamId,
    TaskParamsView Params,
    IReadOnlyList<string>? Invitees = null,
    int? DepartAfterTicks = null);

public sealed record TaskCancelPayload(string TaskId);

public sealed record PolicySetPayload(string Key, string Value);

public sealed record CommandReceipt(
    string ReceiptId,
    string CommandId,
    CommandStatus CommandStatus,
    string? ReasonCode,
    string? SafeMessage,
    IReadOnlyList<string> AcceptedEventIds,
    string? OperationId,
    IReadOnlyDictionary<string, long> ResultingVersions,
    JsonElement? Result,
    int WorldTick);
