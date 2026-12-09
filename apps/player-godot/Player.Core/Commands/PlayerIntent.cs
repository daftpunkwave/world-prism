/*
 * 核心职责：定义玩家意图（界面动作的稳定语义）并把意图转换为 v1 命令信封。
 * 交互契约：每个意图只携带稳定 ID 与玩家输入；转换时生成一次 commandId，同一意图不得换 ID 伪装重试。
 * 约束与禁忌：只做结构与输入长度的前置检查；授权、库存、路径与时机的合法性由服务端回执裁决。
 */
using System.Collections.Generic;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Core.Commands;

public abstract record PlayerIntent
{
    public abstract string CommandType { get; }

    internal abstract object BuildPayload();

    /// <summary>返回客户端可提前发现的输入错误键（本地化键），为 null 表示可以提交。</summary>
    public virtual string? ValidateInput() => null;
}

public sealed record StartCampaignIntent(string FactionId) : PlayerIntent
{
    public override string CommandType => CommandTypes.CampaignStart;

    internal override object BuildPayload() => new CampaignStartPayload(FactionId);
}

public sealed record SpeakToCharacterIntent(string TargetAgentId, string Text) : PlayerIntent
{
    public const int MaxTextLength = 300;

    public override string CommandType => CommandTypes.DialogueSay;

    internal override object BuildPayload() => new DialogueSayPayload(TargetAgentId, Text.Trim());

    public override string? ValidateInput() => TextLimits.Check(Text, MaxTextLength);
}

public sealed record PublicBroadcastIntent(string Text) : PlayerIntent
{
    public const int MaxTextLength = 300;

    public override string CommandType => CommandTypes.BroadcastSay;

    internal override object BuildPayload() => new BroadcastSayPayload(Text.Trim());

    public override string? ValidateInput() => TextLimits.Check(Text, MaxTextLength);
}

public sealed record ShareEvidenceIntent(string EvidenceId, IReadOnlyList<string> Audience) : PlayerIntent
{
    public override string CommandType => CommandTypes.InformationShare;

    internal override object BuildPayload() => new InformationSharePayload(EvidenceId, Audience);

    public override string? ValidateInput() => Audience.Count == 0 ? "input.audience_required" : null;
}

public sealed record ProposeAgreementIntent(IReadOnlyList<string> Parties, IReadOnlyList<AgreementTerm> Terms, int? ExpiresInTicks) : PlayerIntent
{
    public override string CommandType => CommandTypes.AgreementPropose;

    internal override object BuildPayload() => new AgreementProposePayload(Parties, Terms, ExpiresInTicks);

    public override string? ValidateInput()
    {
        if (Parties.Count is < 2 or > 20) return "input.parties_range";
        if (Terms.Count is < 1 or > 20) return "input.terms_range";
        foreach (var term in Terms)
            if (AgreementTermRules.MissingFields(term).Count > 0) return "input.term_incomplete";
        return null;
    }
}

public sealed record RespondAgreementIntent(string AgreementId, AgreementResponse Response, IReadOnlyList<AgreementTerm>? CounterTerms) : PlayerIntent
{
    public override string CommandType => CommandTypes.AgreementRespond;

    internal override object BuildPayload() => new AgreementRespondPayload(AgreementId, Response, CounterTerms);

    public override string? ValidateInput() =>
        Response == AgreementResponse.Counter && (CounterTerms is null || CounterTerms.Count is < 1 or > 20)
            ? "input.terms_range"
            : null;
}

public sealed record DispatchTaskIntent(TaskType TaskType, string TeamId, TaskParamsView Params, IReadOnlyList<string>? Invitees, int? DepartAfterTicks) : PlayerIntent
{
    public override string CommandType => CommandTypes.TaskDispatch;

    internal override object BuildPayload() =>
        new TaskDispatchPayload(TaskType, TeamId, Params, Invitees is { Count: > 0 } ? Invitees : null, DepartAfterTicks);

    public override string? ValidateInput() =>
        TaskParamsRules.MissingFields(TaskType, Params).Count > 0 ? "input.task_params_incomplete" : null;
}

public sealed record CancelTaskIntent(string TaskId) : PlayerIntent
{
    public override string CommandType => CommandTypes.TaskCancel;

    internal override object BuildPayload() => new TaskCancelPayload(TaskId);
}

public sealed record SetWatergateAllocationIntent(WatergateAllocation Allocation) : PlayerIntent
{
    public const string PolicyKey = "watergate.allocation";

    public override string CommandType => CommandTypes.PolicySet;

    internal override object BuildPayload() => new PolicySetPayload(PolicyKey, AllocationValue(Allocation));

    public static string AllocationValue(WatergateAllocation allocation) => allocation switch
    {
        WatergateAllocation.HarborFirst => "harbor-first",
        WatergateAllocation.Rotation => "rotation",
        _ => "orchard-first",
    };
}

public static class CommandEnvelopeFactory
{
    public const int SchemaVersion = 1;

    public static CommandEnvelope Create(PlayerIntent intent, IRuntimeIdSource ids) =>
        new(ids.NewCommandId(), intent.CommandType, SchemaVersion, intent.BuildPayload());
}

internal static class TextLimits
{
    public static string? Check(string text, int maxLength)
    {
        var trimmed = text.Trim();
        if (trimmed.Length == 0) return "input.text_required";
        return trimmed.Length > maxLength ? "input.text_too_long" : null;
    }
}
