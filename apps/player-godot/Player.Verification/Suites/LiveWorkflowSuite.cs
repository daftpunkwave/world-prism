/*
 * 核心职责：从原生传输端验证完整的公开玩家工作流：开局、通信、政策、任务、协议与存档分支切换。
 * 交互契约：只对新建隔离 TS 实例运行；所有判断以真实回执、授权投影或运营核对结果闭合。
 * 约束与禁忌：不读取控制台真值、不直接写世界、不重试未知写请求；重复回应按明确的业务拒绝原因验证。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Transport.Http;
using WorldPrism.Player.Transport.Session;

namespace WorldPrism.Player.Verification.Suites;

public static class LiveWorkflowSuite
{
    public static IReadOnlyList<VerificationCase> Cases() => [new("native commands, operation receipts and branch lifecycle", Workflow)];

    private static async Task Workflow()
    {
        var token = Environment.GetEnvironmentVariable("WP_PLAYER_TOKEN") ?? throw new VerificationFailure("WP_PLAYER_TOKEN is required");
        var server = Environment.GetEnvironmentVariable("WP_SERVER") ?? LoopbackEndpoint.DefaultBaseAddress;
        await using var session = new LivePlayerSession(LoopbackEndpoint.Parse(server), SystemTimeSource.Instance,
            SystemJitterSource.Instance, new RuntimeIdGenerator());
        var signedIn = await session.SignInAsync(token, CancellationToken.None);
        Assert.True(signedIn.Succeeded, "sign-in " + signedIn.ErrorCode);
        await Wait(() => session.Current.Phase == ConnectionPhase.Live, "first snapshot");
        await StartAndResume(session);
        Assert.Equal(15, session.Store.Current!.Projection.Characters.Count, "standard fifteen identities");
        Assert.Equal(6, session.Store.Current.Projection.Map.Nodes.Count, "six authorized sites");
        Assert.Equal(9, session.Store.Current.Projection.Map.Roads.Count, "nine authorized roads");
        var changed = await session.Commands.SubmitAsync(new SetWatergateAllocationIntent(WatergateAllocation.Rotation), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Accepted, changed.Kind, "watergate accepted " + changed.ReasonCode);
        await Wait(() => session.Store.Current?.Projection.Meters?.WatergateAllocation == WatergateAllocation.Rotation, "policy projection");
        await Accepted(session, new PublicBroadcastIntent("Native integration verification."), "broadcast");
        await Accepted(session, new SpeakToCharacterIntent("npc-wenzhao", "Which public roads are open?"), "dialogue");
        var history = await session.Conversations.LoadAsync("npc-wenzhao", null, 30, CancellationToken.None);
        Assert.True(history.Value?.Lines.Any(line => line.SpeakerId == Principals.Player && line.Text == "Which public roads are open?") == true,
            "submitted dialogue is readable through the authorized history");

        var projection = session.Store.Current!.Projection;
        var evidence = projection.Notebook.FirstOrDefault();
        Assert.True(evidence is not null, "campaign grants an evidence notebook");
        var shared = await session.Commands.SubmitAsync(new ShareEvidenceIntent(evidence!.EvidenceId, ["species-flora"]), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Accepted, shared.Kind, "evidence share accepted " + shared.ReasonCode);

        var team = projection.Teams.FirstOrDefault(item => item.DelegatedToMe && item.Status == TeamStatus.Idle);
        Assert.True(team is not null, "a delegated idle team is available");
        var teamId = team!.TeamId;
        var from = projection.Stockpiles.First(item => item.Delegation is not null);
        var to = projection.Stockpiles.First(item => item.NodeId != from.NodeId && projection.Map.Roads.Any(road => road.Status == RoadStatus.Open
            && ((road.FromNodeId == from.NodeId && road.ToNodeId == item.NodeId) || (road.ToNodeId == from.NodeId && road.FromNodeId == item.NodeId))));
        await Accepted(session, new DispatchTaskIntent(TaskType.Transport, teamId,
            new TaskParamsView(FromStockpileId: from.StockpileId, ToStockpileId: to.StockpileId, Cargo: new ResourceAmounts(1, 0, 0)), null, 3), "transport dispatch");
        await Wait(() => session.Store.Current!.Projection.Tasks.Any(task => task.Kind == TaskKind.Own && task.TeamId == teamId), "task projection");
        var task = session.Store.Current!.Projection.Tasks.First(item => item.Kind == TaskKind.Own && item.TeamId == teamId);
        Assert.True(task.TaskId is not null, "own task has stable identity");
        await Accepted(session, new CancelTaskIntent(task.TaskId!), "task cancel");
        await Wait(() => session.Store.Current!.Projection.Tasks.Any(item => item.TaskId == task.TaskId && item.TaskStatus == Core.Protocol.TaskStatus.Cancelled),
            "cancelled task projection");

        var until = session.Store.Current!.Projection.Clock.WorldTick + 24;
        var proposed = await Accepted(session, new ProposeAgreementIntent([Principals.Player, "species-flora"],
            [new AgreementTerm(TermKind.WaterAllocation, Principals.Player, UntilTick: until, Policy: WatergateAllocation.Rotation)], 24), "agreement propose");
        await Wait(() => session.Store.Current!.Projection.Agreements.Any(item => item.ProposerId == Principals.Player && item.ExpiresAtTick >= until), "agreement projection");
        var agreement = session.Store.Current!.Projection.Agreements.Last(item => item.ProposerId == Principals.Player);
        var repeated = await session.Commands.SubmitAsync(new RespondAgreementIntent(agreement.AgreementId, AgreementResponse.Accept, null), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Rejected, repeated.Kind, "proposer cannot respond twice");
        Assert.Equal("already-responded", repeated.ReasonCode, "explicit repeated-response guard");
        Assert.True(proposed.Receipt!.AcceptedEventIds.Count > 0, "agreement has authoritative events");

        await Pause(session);
        var saved = await session.Operations.SaveAsync("native workflow checkpoint", CancellationToken.None);
        Assert.Equal(OperationOutcomeKind.Succeeded, saved.Kind, "snapshot saved " + saved.ErrorCode);
        var listed = await session.Operations.ListSnapshotsAsync(CancellationToken.None);
        Assert.True(listed.Value?.Snapshots.Any(item => item.SnapshotId == saved.Value!.SnapshotId) == true, "snapshot read back");
        var saveReceipt = await session.Operations.VerifyAsync(saved.OperationId!, CancellationToken.None);
        Assert.True(saveReceipt.Value is { Status: PlayerOperationStatus.Succeeded, OperationKind: PlayerOperationKind.Snapshot }, "save result verified without resubmission");
        var savedState = session.Store.Current!;
        var restored = await session.Operations.RestoreAsync(saved.Value!.SnapshotId, CancellationToken.None);
        Assert.Equal(OperationOutcomeKind.Succeeded, restored.Kind, "snapshot restored " + restored.ErrorCode);
        await Wait(() => session.Current.Phase == ConnectionPhase.Live && session.Store.Current?.BranchId == restored.Value!.BranchId, "restored branch snapshot");
        Assert.True(session.Store.Current!.BranchGeneration > savedState.BranchGeneration, "branch generation advances");
        Assert.Equal(saved.Value.WorldTick, session.Store.Current.Projection.Clock.WorldTick, "restored authoritative tick");

        var reset = await session.Operations.ResetAsync(CancellationToken.None);
        Assert.Equal(OperationOutcomeKind.Succeeded, reset.Kind, "campaign reset " + reset.ErrorCode);
        await Wait(() => session.Current.Phase == ConnectionPhase.Live && session.Store.Current?.BranchId == reset.Value!.BranchId
            && session.Store.Current.Projection.Campaign is null, "empty new branch");
        var resetBranch = session.Store.Current!.BranchId;
        var oldResult = await session.Operations.VerifyAsync(restored.OperationId!, CancellationToken.None);
        Assert.True(oldResult.Value?.Status == PlayerOperationStatus.Succeeded, "old restore result remains queryable");
        Assert.Equal(resetBranch, session.Store.Current.BranchId, "read-only lookup never switches back to old branch");
        await StartAndResume(session);
        await Pause(session);
    }

    private static async Task<CommandOutcome> Accepted(LivePlayerSession session, PlayerIntent intent, string what)
    {
        var result = await session.Commands.SubmitAsync(intent, CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Accepted, result.Kind, what + " " + result.ReasonCode);
        Assert.True(result.Receipt is not null && result.Receipt.CommandId == result.CommandId, "correlated receipt " + what);
        return result;
    }

    private static async Task StartAndResume(LivePlayerSession session)
    {
        if (session.Store.Current!.Projection.Campaign is null)
        {
            var started = await session.StartCampaignAsync("human-neutral", CancellationToken.None);
            Assert.Equal(CommandOutcomeKind.Accepted, started.Kind, "campaign started " + started.ReasonCode);
            await Wait(() => session.Store.Current?.Projection.Campaign is not null && session.Current.AllowsWorldCommands, "campaign snapshot");
        }
        if (session.Store.Current!.Projection.Clock.Mode != ClockMode.Running)
        {
            var resumed = await session.Operations.ResumeAsync(CancellationToken.None);
            if (resumed.Kind == OperationOutcomeKind.Failed && resumed.ErrorCode == "version-conflict")
                await Wait(() => session.Store.Current!.Projection.Clock.Mode == ClockMode.Running, "automatic start resume");
            else Assert.Equal(OperationOutcomeKind.Succeeded, resumed.Kind, "resume " + resumed.ErrorCode);
        }
        await Wait(() => session.Store.Current!.Projection.Clock.Mode == ClockMode.Running, "running projection");
    }

    private static async Task Pause(LivePlayerSession session)
    {
        if (session.Store.Current!.Projection.Clock.Mode != ClockMode.Paused)
        {
            var paused = await session.Operations.PauseAsync(CancellationToken.None);
            Assert.Equal(OperationOutcomeKind.Succeeded, paused.Kind, "pause " + paused.ErrorCode);
        }
        await Wait(() => session.Store.Current!.Projection.Clock.Mode == ClockMode.Paused, "paused projection");
    }

    private static async Task Wait(Func<bool> condition, string what)
    {
        var deadline = DateTimeOffset.UtcNow + TimeSpan.FromSeconds(20);
        while (!condition())
        {
            if (DateTimeOffset.UtcNow >= deadline) throw new VerificationFailure("timed out waiting for " + what);
            await Task.Delay(50);
        }
    }
}
