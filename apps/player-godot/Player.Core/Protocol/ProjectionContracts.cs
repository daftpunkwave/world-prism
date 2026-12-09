/*
 * 核心职责：定义玩家授权投影 PlayerProjection 及其嵌套视图的严格 DTO。
 * 交互契约：顶层字段与 WebSocket delta 的 set 键一致，增量按顶层字段整块替换后重新严格解码；cityResources 缺失读为 null；
 *          开局前（campaign 为 null）meters 为 null，消费方须按“尚无读数”处理。
 * 约束与禁忌：投影只承载授权可见信息；禁止在此推导规则结果（路径、风险、结算），客户端只展示服务端给出的值。
 */
using System.Collections.Generic;
using System.Text.Json;

namespace WorldPrism.Player.Core.Protocol;

public enum MeterLevel { Critical, Strained, Stable }

public enum WatergateAllocation { HarborFirst, Rotation, OrchardFirst }

public enum RoadStatus { Open, Restricted, Closed }

public enum StockLevel { Scarce, Adequate, Surplus }

public enum TeamStatus { Idle, Assigned, Traveling, Working, Recovering }

public enum TaskKind { Own, Other }

public enum TaskType { Transport, Escort, Rescue, Repair, Scout }

public enum CommandStatus { Accepted, Rejected }

public enum TaskStatus { Pending, Running, Completed, Failed, Cancelled }

public enum AgreementStatus { Proposed, Active, Fulfilled, Rejected, Expired, Superseded, Breached }

public enum TermStatus { Open, Fulfilled, Breached }

public enum TermKind { Deliver, Escort, Rescue, RepairRelay, ShareEvidence, GrantPassage, WaterAllocation, Delegate }

public enum ResourceKind { Supply, Energy, Medical }

public enum InboxKind { Message, Broadcast, Rumor }

public enum NotebookKind { Evidence }

public enum NotificationKind { Urgent, Deadline, Invite, Public }

public sealed record MapNodeView(string NodeId, string Name, int X, int Y, IReadOnlyList<string> Facilities);

public sealed record RoadView(string RoadId, string FromNodeId, string ToNodeId, int TravelTicks, int Risk, RoadStatus Status);

public sealed record MapView(IReadOnlyList<MapNodeView> Nodes, IReadOnlyList<RoadView> Roads);

public sealed record MeterReading(int Value, MeterLevel Level);

public sealed record MetersView(
    MeterReading RelayStability,
    MeterReading OrchardWater,
    MeterReading MigrationSafety,
    WatergateAllocation WatergateAllocation);

public sealed record CityResourcesView(int Energy, int Materials, int Food, int Supply, int Medical, int Water);

public sealed record ResourceAmounts(int Supply, int Energy, int Medical);

public sealed record DelegationBalanceView(ResourceAmounts Remaining, int UntilTick);

public sealed record StockpileView(
    string StockpileId,
    string NodeId,
    string OwnerFactionId,
    StockLevel SupplyLevel,
    StockLevel EnergyLevel,
    StockLevel MedicalLevel,
    ResourceAmounts? Amounts,
    DelegationBalanceView? Delegation);

public sealed record TeamView(string TeamId, string NodeId, string OwnerFactionId, TeamStatus Status, bool DelegatedToMe);

public sealed record CharacterView(
    string AgentId,
    string Name,
    string FactionId,
    string Role,
    string? NodeId,
    bool Injured,
    int? InjuredUntilTick,
    string? PublicClaim);

/// <summary>任务参数是按任务类型取值的判别结构；统一字段集保证未知键被拒，必需字段由 <see cref="TaskParamsRules"/> 按类型校验。</summary>
public sealed record TaskParamsView(
    string? FromStockpileId = null,
    string? ToStockpileId = null,
    ResourceAmounts? Cargo = null,
    string? RoadId = null,
    int? DurationTicks = null,
    string? GroupId = null,
    string? ToNodeId = null,
    string? MedicalStockpileId = null,
    string? Target = null,
    string? EnergyStockpileId = null,
    string? SupplyStockpileId = null,
    string? NodeId = null);

public sealed record TaskView(
    TaskKind Kind,
    string TeamId,
    IReadOnlyList<string>? Route = null,
    string? TaskId = null,
    TaskType? TaskType = null,
    IReadOnlyList<string>? Participants = null,
    TaskParamsView? Params = null,
    CommandStatus? CommandStatus = null,
    TaskStatus? TaskStatus = null,
    int? DepartTick = null,
    int? NominalCompletionTick = null,
    bool? DelayNoticeSent = null);

/// <summary>协议条款的判别联合；先按 kind 识别，再由 <see cref="AgreementTermRules"/> 校验该类条款的必需参数。</summary>
public sealed record AgreementTerm(
    TermKind Kind,
    string ObligorId,
    ResourceKind? Resource = null,
    int? Amount = null,
    string? FromStockpileId = null,
    string? ToStockpileId = null,
    int? ByTick = null,
    string? RoadId = null,
    string? GroupId = null,
    string? EvidenceId = null,
    string? ToPrincipalId = null,
    string? GranteeFactionId = null,
    int? UntilTick = null,
    WatergateAllocation? Policy = null,
    string? GranteeId = null,
    IReadOnlyList<string>? TeamIds = null,
    string? StockpileId = null,
    ResourceAmounts? MaxDraw = null);

public sealed record AgreementTermState(AgreementTerm Term, TermStatus Status, int Progress);

public sealed record AgreementView(
    string AgreementId,
    int Version,
    string ProposerId,
    IReadOnlyList<string> Parties,
    IReadOnlyList<AgreementTermState> Terms,
    AgreementStatus Status,
    int ExpiresAtTick,
    string? SupersedesId);

public sealed record InboxEntryView(InboxKind Kind, string SourceId, string Text, int WorldTick);

public sealed record NotebookEntryView(NotebookKind Kind, string EvidenceId, string Title, string Body, string Source);

public sealed record PlayerNotificationView(NotificationKind Kind, string Text, int WorldTick);

public sealed record PlayerProjection(
    CampaignView? Campaign,
    ClockView Clock,
    MapView Map,
    MetersView? Meters,
    IReadOnlyList<StockpileView> Stockpiles,
    IReadOnlyList<TeamView> Teams,
    IReadOnlyList<CharacterView> Characters,
    IReadOnlyList<TaskView> Tasks,
    IReadOnlyList<AgreementView> Agreements,
    IReadOnlyList<JsonElement> Invitations,
    IReadOnlyList<ConversationLine> Conversations,
    IReadOnlyList<InboxEntryView> Inbox,
    IReadOnlyList<NotebookEntryView> Notebook,
    IReadOnlyList<string> AwaitingReplyFrom,
    IReadOnlyList<PlayerNotificationView> Notifications,
    CityResourcesView? CityResources = null);

public sealed record WorldViewResponse(long StreamSeq, long ProjectionVersion, PlayerProjection Projection);
