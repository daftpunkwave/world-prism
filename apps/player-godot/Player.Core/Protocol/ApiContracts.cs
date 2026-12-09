/*
 * 核心职责：定义玩家端消费的 HTTP 请求与响应 DTO（认证、会话、战役、内容、运营操作、对话分页、错误信封）。
 * 交互契约：字段与服务端 v1 公开契约一一对应；可选字段以带默认值的构造参数表达，显式 null 以可空类型表达。
 * 约束与禁忌：只建立原生端实际消费的 DTO；禁止加入服务端业务逻辑或控制台专用结构。
 */
using System;
using System.Collections.Generic;
using System.Text.Json;

namespace WorldPrism.Player.Core.Protocol;

public enum HealthStatus { Starting, Ready, Degraded }

public sealed record HealthView(HealthStatus Status, string ProtocolVersion);

public sealed record LoginRequest(string Token);

public sealed record LoginResponse(string SessionToken, string PrincipalId, IReadOnlyList<string> Roles, DateTimeOffset ExpiresAt);

/// <summary>模块绑定；config 为该模块的去敏生效配置，原生端只作诊断保留。</summary>
public sealed record ModuleBindingView(string ModuleId, string Version, string ApiVersion, string ConfigHash, JsonElement? Config = null);

/// <summary>服务端解析出的某个 realm 模块集；能力表与 remoteCapabilities（浏览器段）只用于诊断展示，按原样保留。</summary>
public sealed record ResolvedModuleSetView(
    string Realm,
    string ProtocolVersion,
    IReadOnlyList<ModuleBindingView> Modules,
    JsonElement Capabilities,
    string AssemblyHash,
    JsonElement? RemoteCapabilities = null);

public sealed record SessionDescriptor(
    string PrincipalId,
    IReadOnlyList<string> Roles,
    string WorldId,
    string BranchId,
    string ProtocolVersion,
    ResolvedModuleSetView ServerAssembly,
    ResolvedModuleSetView? ClientAssembly = null);

public sealed record StartContactView(string AgentId, string Name);

public sealed record StartOptionView(string FactionId, string Name, string Commission, IReadOnlyList<StartContactView> Contacts);

public enum CampaignStatus { Running, Evaluated }

public enum ChapterOutcome { Equilibrium, Strained }

public sealed record CampaignView(
    string CampaignId,
    string FactionId,
    string FactionName,
    string Commission,
    CampaignStatus Status,
    ChapterOutcome? Outcome,
    int StartTick);

public sealed record CampaignStatusView(CampaignView? Campaign, IReadOnlyList<StartOptionView> Starts);

public sealed record ClientClockSettings(int SecondsPerTick, int EvaluationTick, int MotionTick);

public sealed record ClientUiText(
    string NoReply,
    string WaitingReply,
    string Reconnecting,
    string ServerUnavailable,
    string SessionExpired,
    string IncompleteAssembly,
    string ModuleNotLoaded,
    string ChapterKicker,
    string StartBriefing,
    string HudKicker,
    string SiteLabel,
    string SceneLabel,
    string ConsoleTitle);

public sealed record ClientContentView(string ChapterTitle, ClientClockSettings Clock, ClientUiText Ui);

public enum ClockMode { Running, Pausing, Paused, Resuming, Stepping }

public sealed record ClockView(int WorldTick, int Day, int Hour, ClockMode Mode, long RunVersion);

public sealed record StreamTicketView(string Ticket, DateTimeOffset ExpiresAt);

public sealed record ClockOperationRequest(string OperationId, long ExpectedRunVersion);

public sealed record SnapshotCreateRequest(string OperationId, string Label);

public sealed record SnapshotCreatedView(string SnapshotId, int WorldTick);

public sealed record SnapshotView(string SnapshotId, string Label, int WorldTick, int Day, DateTimeOffset CreatedAt, string CreatedBy);

public sealed record SnapshotListView(IReadOnlyList<SnapshotView> Snapshots);

public sealed record RestoreRequest(string OperationId, string SnapshotId);

public sealed record RestoreResultView(string BranchId, ClockView Clock);

public sealed record ResetRequest(string OperationId);

public sealed record ResetResultView(string BranchId);

public enum DialogueChannel { FaceToFace, Relay }

public sealed record ConversationLine(
    long Seq,
    string DialogueId,
    string SpeakerId,
    string SpeakerName,
    string Text,
    int WorldTick,
    DialogueChannel Channel);

public sealed record ConversationPageView(string? ConversationId, IReadOnlyList<ConversationLine> Lines);

public sealed record ApiErrorBody(string Code, bool Retryable, string SafeMessage, string? TraceId, JsonElement? DetailsArtifactRef = null);

public sealed record ApiErrorEnvelope(ApiErrorBody Error);
