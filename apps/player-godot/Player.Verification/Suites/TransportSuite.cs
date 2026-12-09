/*
 * 核心职责：验证真实传输适配器的取消、连接错误、未知写结果、回执核对、内容启动门禁与回环地址去敏。
 * 交互契约：使用 .NET 内存 HTTP 处理器注入边界响应，消费真实采集的 DTO 样本；不反射替换私有字段，不启动监听。
 * 约束与禁忌：不复制客户端业务逻辑、不记录凭据；失败断言保持严格，命令结果未知时必须保留原 ID 且不得重发。
 */
using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Net.Sockets;
using System.Text;
using System.Text.Json.Nodes;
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

public static class TransportSuite
{
    public static IReadOnlyList<VerificationCase> Cases() =>
    [
        VerificationCase.Sync("credential-bearing endpoints are refused before transport", EndpointCredentials),
        VerificationCase.Sync("loopback endpoints share one normalized address", NormalizedEndpoints),
        new("accepted command keeps correlated receipt", AcceptedCommand),
        new("connection refusal is safely not sent", ConnectionRefusal),
        new("connection reset after dispatch is unconfirmed", ConnectionReset),
        new("caller cancellation after dispatch is unconfirmed", CancelAfterDispatch),
        new("cancellation before dispatch sends no request", CancelBeforeDispatch),
        new("deadline without receipt is unconfirmed", Deadline),
        new("500 response keeps command unconfirmed", ServerFailure),
        new("408 response keeps command unconfirmed", RequestTimeout),
        new("invalid success response keeps command unconfirmed", InvalidReceipt),
        new("authentication refusal is not a world receipt", AuthenticationRefusal),
        new("unconfirmed command is verified without resubmission", VerifyWithoutResubmit),
        new("save failure retains operation identity", SaveFailure),
        new("unavailable content prevents stream startup", () => ContentFailure(false)),
        new("invalid content prevents stream startup", () => ContentFailure(true)),
    ];

    private static JsonObject Body(string name) => JsonNode.Parse(File.ReadAllText(
        Path.Combine(AppContext.BaseDirectory, "Fixtures", "live-capture", name)))!["body"]!.DeepClone().AsObject();

    private static void EndpointCredentials()
    {
        foreach (var value in new[] { "http://127.0.0.1:3000/#token=test-only", "http://test-user:test-only@127.0.0.1:3000/",
                     "http://localhost:3000/?token=test-only", "http://127.0.0.1:3000/api/v1", "http://192.0.2.10:3000/" })
        {
            Assert.True(!LoopbackAddress.IsLoopbackHttp(value), "unsafe endpoint refused");
            Assert.Throws<ArgumentException>(() => LoopbackEndpoint.Parse(value), "transport endpoint refused");
        }
    }

    private static void NormalizedEndpoints()
    {
        foreach (var value in new[] { "http://127.0.0.1:3000", "http://LOCALHOST:3000/", "http://[::1]:3000/" })
        {
            Assert.True(LoopbackAddress.IsLoopbackHttp(value), "loopback input accepted");
            var endpoint = LoopbackEndpoint.Parse(value);
            Assert.Equal(LoopbackAddress.Normalize(value), endpoint.BaseAddress.AbsoluteUri, "one endpoint normalization");
            Assert.True(endpoint.Api("session").AbsolutePath == "/api/v1/session" && endpoint.Stream("test-ticket").Port == 3000,
                "HTTP and WS share endpoint");
        }
    }

    private static ProjectionStore ReadyStore()
    {
        var session = Body("http-session.json");
        var frame = new JsonObject
        {
            ["type"] = "snapshot", ["channel"] = "player", ["streamSeq"] = 1, ["projectionVersion"] = 1,
            ["worldId"] = session["worldId"]!.DeepClone(), ["branchId"] = session["branchId"]!.DeepClone(),
            ["data"] = Body("http-world-view-t0.json")["projection"]!.DeepClone(),
        };
        var store = new ProjectionStore();
        store.BeginConnection(1);
        Assert.Equal(FrameDisposition.Applied, store.Apply(1, StreamFrameCodec.DecodeServerFrame(frame.ToJsonString())).Disposition, "ready fixture");
        return store;
    }

    private static HttpResponseMessage Json(int status, string text) => new((HttpStatusCode)status)
    {
        Content = new StringContent(text, Encoding.UTF8, "application/json"),
    };

    private static HttpResponseMessage Error(int status, string code) => Json(status,
        $"{{\"error\":{{\"code\":\"{code}\",\"retryable\":true,\"safeMessage\":\"test refusal\",\"traceId\":null}}}}");

    private static async Task<PlayerApiClient> Api(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> handler)
    {
        var api = new PlayerApiClient(LoopbackEndpoint.Parse(LoopbackEndpoint.DefaultBaseAddress), new MemoryHandler((request, ct) =>
            request.RequestUri!.AbsolutePath == "/api/v1/auth/login"
                ? Task.FromResult(Json(200, Body("http-login-response.json").ToJsonString())) : handler(request, ct)));
        Assert.True((await api.LoginAsync("verification-only", CancellationToken.None)).IsSuccess, "fixture login");
        return api;
    }

    private static CommandGateway Gateway(PlayerApiClient api) => new(api, new RuntimeIdGenerator(), ReadyStore(),
        () => new ConnectionStatus(ConnectionPhase.Live), SystemTimeSource.Instance);

    private static async Task<HttpResponseMessage> Accepted(HttpRequestMessage request, CancellationToken ct)
    {
        var command = JsonNode.Parse(await request.Content!.ReadAsStringAsync(ct))!;
        var receipt = Body("http-receipt-transport.json");
        receipt["commandId"] = command["commandId"]!.DeepClone();
        return Json(200, receipt.ToJsonString());
    }

    private static async Task AcceptedCommand()
    {
        using var api = await Api(Accepted);
        var gateway = Gateway(api);
        var outcome = await gateway.SubmitAsync(new SetWatergateAllocationIntent(WatergateAllocation.Rotation), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Accepted, outcome.Kind, "accepted");
        Assert.Equal(gateway.Ledger[0].CommandId, outcome.Receipt!.CommandId, "receipt correlation");
    }

    private static async Task AssertCommandFailure(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> response,
        CommandOutcomeKind expected)
    {
        var count = 0;
        using var api = await Api((request, ct) => { count++; return response(request, ct); });
        var gateway = Gateway(api);
        var outcome = await gateway.SubmitAsync(new SetWatergateAllocationIntent(WatergateAllocation.Rotation), CancellationToken.None);
        Assert.Equal(expected, outcome.Kind, "command result");
        Assert.Equal(1, count, "one write only");
        if (expected == CommandOutcomeKind.Unconfirmed)
        {
            Assert.Equal(gateway.Ledger[0].CommandId, outcome.CommandId, "original command retained");
            Assert.Equal(CommandRecordState.Unconfirmed, gateway.Ledger[0].State, "ledger pending");
        }
    }

    private static Task ConnectionRefusal() => AssertCommandFailure((_, _) => Task.FromException<HttpResponseMessage>(
        new HttpRequestException(HttpRequestError.ConnectionError, "refused", new SocketException((int)SocketError.ConnectionRefused))), CommandOutcomeKind.NotSent);

    private static Task ConnectionReset() => AssertCommandFailure((_, _) => Task.FromException<HttpResponseMessage>(
        new HttpRequestException(HttpRequestError.ConnectionError, "reset", new SocketException((int)SocketError.ConnectionReset))), CommandOutcomeKind.Unconfirmed);

    private static Task Deadline() => AssertCommandFailure((_, _) => Task.FromException<HttpResponseMessage>(new OperationCanceledException()), CommandOutcomeKind.Unconfirmed);

    private static Task ServerFailure() => AssertCommandFailure((_, _) => Task.FromResult(Error(500, "plugin-failed")), CommandOutcomeKind.Unconfirmed);

    private static Task RequestTimeout() => AssertCommandFailure((_, _) => Task.FromResult(Error(408, "not-ready")), CommandOutcomeKind.Unconfirmed);

    private static Task InvalidReceipt() => AssertCommandFailure((_, _) => Task.FromResult(Json(200, "{}")), CommandOutcomeKind.Unconfirmed);

    private static Task AuthenticationRefusal() => AssertCommandFailure((_, _) => Task.FromResult(Error(401, "unauthenticated")), CommandOutcomeKind.NotSent);

    private static async Task CancelAfterDispatch()
    {
        var observed = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        using var api = await Api(async (_, ct) =>
        {
            observed.SetResult();
            await Task.Delay(Timeout.InfiniteTimeSpan, ct);
            throw new InvalidOperationException("unreachable");
        });
        using var cancellation = new CancellationTokenSource();
        var gateway = Gateway(api);
        var pending = gateway.SubmitAsync(new SetWatergateAllocationIntent(WatergateAllocation.Rotation), cancellation.Token);
        await observed.Task.WaitAsync(TimeSpan.FromSeconds(5));
        cancellation.Cancel();
        var outcome = await pending;
        Assert.Equal(CommandOutcomeKind.Unconfirmed, outcome.Kind, "cancel after request observed");
        Assert.Equal(gateway.Ledger[0].CommandId, outcome.CommandId, "retained ID");
    }

    private static async Task CancelBeforeDispatch()
    {
        var calls = 0;
        using var api = await Api((_, _) => { calls++; return Task.FromResult(Error(500, "plugin-failed")); });
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var outcome = await Gateway(api).SubmitAsync(new SetWatergateAllocationIntent(WatergateAllocation.Rotation), cancellation.Token);
        Assert.Equal(CommandOutcomeKind.NotSent, outcome.Kind, "cancel before dispatch");
        Assert.Equal(0, calls, "no request");
    }

    private static async Task VerifyWithoutResubmit()
    {
        var writes = 0;
        var reads = 0;
        JsonObject? receipt = null;
        using var api = await Api(async (request, ct) =>
        {
            if (request.Method == HttpMethod.Post)
            {
                writes++;
                var command = JsonNode.Parse(await request.Content!.ReadAsStringAsync(ct))!;
                receipt = Body("http-receipt-transport.json");
                receipt["commandId"] = command["commandId"]!.DeepClone();
                return Error(500, "plugin-failed");
            }
            reads++;
            return Json(200, receipt!.ToJsonString());
        });
        var gateway = Gateway(api);
        var sent = await gateway.SubmitAsync(new SetWatergateAllocationIntent(WatergateAllocation.Rotation), CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Unconfirmed, sent.Kind, "lost receipt");
        var verified = await gateway.VerifyAsync(sent.CommandId!, CancellationToken.None);
        Assert.Equal(CommandOutcomeKind.Accepted, verified.Kind, "confirmed receipt");
        Assert.Equal(sent.CommandId, verified.CommandId, "same command ID");
        Assert.True(writes == 1 && reads == 1, "no automatic or verification write");
    }

    private static async Task SaveFailure()
    {
        using var api = await Api((_, _) => Task.FromResult(Error(500, "plugin-failed")));
        var operations = new CampaignOperations(api, new RuntimeIdGenerator(), ReadyStore(), _ => { });
        var outcome = await operations.SaveAsync("verification", CancellationToken.None);
        Assert.Equal(OperationOutcomeKind.Unconfirmed, outcome.Kind, "save pending");
        Assert.True(outcome.OperationId is not null && RuntimeIdGenerator.IsValid("op", outcome.OperationId), "operation ID retained");
        Assert.True(!outcome.Retryable, "unknown save is not retried");
    }

    private static async Task ContentFailure(bool malformed)
    {
        var tickets = 0;
        var api = new PlayerApiClient(LoopbackEndpoint.Parse(LoopbackEndpoint.DefaultBaseAddress), new MemoryHandler((request, _) =>
        {
            var result = request.RequestUri!.AbsolutePath switch
            {
                "/api/v1/auth/login" => Json(200, Body("http-login-response.json").ToJsonString()),
                "/api/v1/session" => Json(200, Body("http-session.json").ToJsonString()),
                "/api/v1/content" => malformed ? Json(200, "{}") : Error(503, "not-ready"),
                "/api/v1/campaign" => Json(200, Body("http-campaign-empty.json").ToJsonString()),
                _ => Error(503, "not-ready"),
            };
            if (request.RequestUri.AbsolutePath == "/api/v1/streams/ticket") tickets++;
            return Task.FromResult(result);
        }));
        await using var session = new LivePlayerSession(api.Endpoint, SystemTimeSource.Instance, SystemJitterSource.Instance,
            new RuntimeIdGenerator(), api: api);
        var outcome = await session.SignInAsync("verification-only", CancellationToken.None);
        Assert.True(!outcome.Succeeded && session.Content is null && session.Session is null && !api.HasSession, "incomplete sign-in cleared");
        Assert.Equal(0, tickets, "stream is not started without content");
    }

    private sealed class MemoryHandler(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> response) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) => response(request, cancellationToken);
    }
}
