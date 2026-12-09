/*
 * 核心职责：真服务联调用例集——用 Player.Transport 的真实会话运行时连接回环 TS 服务端：登录、协议握手、流订阅与首个快照、
 *          暂停时的业务拒绝回执、继续后的对话受理、无效令牌拒绝、回执只读核对与登出后凭据清理。
 * 交互契约：服务端地址取 WP_SERVER（默认 http://127.0.0.1:3000），玩家令牌取 WP_PLAYER_TOKEN；需要已开局或可开局的隔离数据目录。
 * 约束与禁忌：只在隔离服务端运行；不打印令牌；不调用控制台接口；测试动作只用公开玩家命令。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Transport.Http;
using WorldPrism.Player.Transport.Session;

namespace WorldPrism.Player.Verification.Suites;

public static class LiveSuite
{
    private static string Server => Environment.GetEnvironmentVariable("WP_SERVER") ?? LoopbackEndpoint.DefaultBaseAddress;

    private static string Token => Environment.GetEnvironmentVariable("WP_PLAYER_TOKEN")
        ?? throw new VerificationFailure("WP_PLAYER_TOKEN is not set");

    public static IReadOnlyList<VerificationCase> Cases() =>
    [
        new("non-loopback address is refused", NonLoopbackRefused),
        new("invalid token is rejected without a session", InvalidToken),
        new("sign in, subscribe and reach live projection", SignInAndSync),
        new("paused clock rejects world commands with a receipt", PausedRejection),
        new("resume, speak and verify receipt", SpeakAndVerify),
        new("sign out clears credentials and projection", SignOut),
    ];

    private static Task NonLoopbackRefused()
    {
        Assert.Throws<ArgumentException>(() => LoopbackEndpoint.Parse("http://192.0.2.10:3000"), "non-loopback");
        Assert.Throws<ArgumentException>(() => LoopbackEndpoint.Parse("https://127.0.0.1:3000"), "https not used for loopback");
        return Task.CompletedTask;
    }

    private static async Task InvalidToken()
    {
        await using var session = NewSession();
        var outcome = await session.SignInAsync("definitely-not-a-token", CancellationToken.None);
        Assert.True(!outcome.Succeeded, "sign-in refused");
        Assert.Equal("unauthenticated", outcome.ErrorCode, "error code");
        Assert.True(session.Session is null, "no session retained");
    }

    private static async Task SignInAndSync()
    {
        await using var session = await LiveSession();
        var state = session.Store.Current!;
        Assert.True(state.WorldId.StartsWith("wld-", StringComparison.Ordinal) && state.BranchId.StartsWith("br-", StringComparison.Ordinal), "identity from snapshot");
        Assert.Equal(session.Session!.WorldId, state.WorldId, "snapshot world matches session");
        Assert.Equal(6, state.Projection.Map.Nodes.Count, "six nodes");
        Assert.True(session.Current.AllowsWorldCommands, "live after snapshot");
    }

    private static async Task PausedRejection()
    {
        await using var session = await LiveSession(startCampaign: true);
        if (session.Store.Current!.Projection.Clock.Mode != ClockMode.Paused)
        {
            var paused = await session.Operations.PauseAsync(CancellationToken.None);
            Assert.Equal(OperationOutcomeKind.Succeeded, paused.Kind, "pause " + paused.ErrorCode);
        }
        await WaitFor(() => session.Store.Current!.Projection.Clock.Mode == ClockMode.Paused, "pause in projection");
        var outcome = await session.Commands.SubmitAsync(new SetWatergateAllocationIntent(WatergateAllocation.Rotation), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Rejected, outcome.Kind, "rejected while paused");
        Assert.Equal("paused", outcome.ReasonCode, "reason code");
        Assert.True(outcome.Receipt is not null && RuntimeIdGenerator.IsValid("cmd", outcome.Receipt.CommandId), "receipt carries the generated command id");
    }

    private static async Task SpeakAndVerify()
    {
        await using var session = await LiveSession(startCampaign: true);
        if (session.Store.Current!.Projection.Clock.Mode == ClockMode.Paused)
        {
            var resumed = await session.Operations.ResumeAsync(CancellationToken.None);
            Assert.Equal(OperationOutcomeKind.Succeeded, resumed.Kind, "resume " + resumed.ErrorCode);
        }
        var said = await session.Commands.SubmitAsync(new SpeakToCharacterIntent("npc-wenzhao", "原生客户端联调：议程列好了吗？"), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Accepted, said.Kind, "dialogue accepted " + said.ReasonCode);
        var verified = await session.Commands.VerifyAsync(said.CommandId!, CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Accepted, verified.Kind, "receipt read back");
        Assert.Equal(said.Receipt!.ReceiptId, verified.Receipt!.ReceiptId, "same receipt");
        var paused = await session.Operations.PauseAsync(CancellationToken.None);
        Assert.Equal(OperationOutcomeKind.Succeeded, paused.Kind, "pause afterwards");
    }

    private static async Task SignOut()
    {
        var session = await LiveSession();
        await session.SignOutAsync(CancellationToken.None);
        Assert.Equal(ConnectionPhase.SignedOut, session.Current.Phase, "signed out");
        Assert.True(session.Session is null && session.Store.Current is null, "credentials and projection cleared");
        var outcome = await session.Commands.SubmitAsync(new SpeakToCharacterIntent("npc-wenzhao", "x"), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.NotSent, outcome.Kind, "commands refused after sign-out");
        await session.DisposeAsync();
    }

    private static LivePlayerSession NewSession() =>
        new(LoopbackEndpoint.Parse(Server), SystemTimeSource.Instance, SystemJitterSource.Instance, new RuntimeIdGenerator());

    private static async Task<LivePlayerSession> LiveSession(bool startCampaign = false)
    {
        var session = NewSession();
        var signIn = await session.SignInAsync(Token, CancellationToken.None);
        Assert.True(signIn.Succeeded, "sign in " + signIn.ErrorCode);
        await WaitFor(() => session.Current.Phase == ConnectionPhase.Live, "live phase");
        if (startCampaign && session.Store.Current!.Projection.Campaign is null)
        {
            var started = await session.StartCampaignAsync("human-neutral", CancellationToken.None);
            Assert.Equal(CommandOutcomeKind.Accepted, started.Kind, "campaign start " + started.ReasonCode);
            await WaitFor(() => session.Store.Current?.Projection.Campaign is not null && session.Current.AllowsWorldCommands, "campaign in projection");
            await WaitFor(() => session.Store.Current?.Projection.Clock.Mode == ClockMode.Running, "automatic start resume in projection");
        }
        return session;
    }

    private static async Task WaitFor(Func<bool> condition, string what)
    {
        for (var attempt = 0; attempt < 200; attempt++)
        {
            if (condition()) return;
            await Task.Delay(100);
        }
        throw new VerificationFailure("timed out waiting for " + what);
    }
}
