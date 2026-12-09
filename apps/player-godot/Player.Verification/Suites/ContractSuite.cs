/*
 * 核心职责：契约用例集——用真实服务端采集的样本验证严格解码，用构造帧验证投影 reducer 的序号、版本、分支、去重与拒帧规则，
 *          并验证命令信封、运行时 ID 格式与规范 JSON 摘要。
 * 交互契约：样本位于输出目录 Fixtures/live-capture；构造帧只改动被测字段，其余内容取自真实快照。
 * 约束与禁忌：不访问网络；断言针对可观察行为（解码结果、处理结论、发布状态），不依赖内部实现细节。
 */
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Evidence;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Verification.Suites;

public static class ContractSuite
{
    private static readonly string FixtureDirectory = Path.Combine(AppContext.BaseDirectory, "Fixtures", "live-capture");

    public static IReadOnlyList<VerificationCase> Cases() =>
    [
        VerificationCase.Sync("decode captured HTTP responses", DecodeHttpFixtures),
        VerificationCase.Sync("decode captured error envelopes", DecodeErrorEnvelopes),
        VerificationCase.Sync("decode every captured stream frame", DecodeAllFrames),
        VerificationCase.Sync("replay full prologue through reducer", ReplayPrologue),
        VerificationCase.Sync("projection before campaign has null meters", PreCampaignProjection),
        VerificationCase.Sync("reject unknown projection field", RejectUnknownField),
        VerificationCase.Sync("reject unknown frame type", RejectUnknownFrame),
        VerificationCase.Sync("reject integer enum and string number", RejectLooseScalars),
        VerificationCase.Sync("reject out-of-range meter", RejectMeterRange),
        VerificationCase.Sync("missing cityResources reads as null", MissingCityResources),
        VerificationCase.Sync("delta before snapshot is ignored", DeltaBeforeSnapshot),
        VerificationCase.Sync("duplicate delta is ignored", DuplicateDelta),
        VerificationCase.Sync("sequence gap requires resync and keeps cursor", SequenceGap),
        VerificationCase.Sync("empty delta advances version", EmptyDelta),
        VerificationCase.Sync("delta shares untouched top-level fields", StructuralSharing),
        VerificationCase.Sync("same-seq lower version snapshot ignored", LowerVersionSnapshot),
        VerificationCase.Sync("same-seq same-version snapshot replaces content", SameVersionSnapshot),
        VerificationCase.Sync("new branch snapshot switches identity", BranchSwitch),
        VerificationCase.Sync("snapshot from another world requires resync", OtherWorldSnapshot),
        VerificationCase.Sync("frames from superseded connection ignored", SupersededConnection),
        VerificationCase.Sync("append dedupes dialogue and notifications", AppendDedupe),
        VerificationCase.Sync("append ahead of cursor requires resync", AppendAhead),
        VerificationCase.Sync("undecodable delta keeps previous projection", UndecodableDelta),
        VerificationCase.Sync("Unicode text survives decode", UnicodeText),
        VerificationCase.Sync("command envelope shape and id format", CommandEnvelope),
        VerificationCase.Sync("intent input checks", IntentInputChecks),
        VerificationCase.Sync("canonical JSON digest is key-order independent", CanonicalDigest),
        VerificationCase.Sync("client frames encode as protocol expects", ClientFrames),
    ];

    private static JsonElement Body(string file)
    {
        using var document = JsonDocument.Parse(File.ReadAllText(Path.Combine(FixtureDirectory, file)));
        return document.RootElement.GetProperty("body").Clone();
    }

    private static JsonObject Recording() =>
        JsonNode.Parse(File.ReadAllText(Path.Combine(FixtureDirectory, "prologue-session.json")))!.AsObject();

    /// <summary>录像中最后一份快照（新分支、已开局前后的真实数据）作为构造帧的基础。</summary>
    private static JsonObject BaseSnapshot(bool withCampaign = true)
    {
        var frames = Recording()["frames"]!.AsArray();
        var snapshot = frames.Select(f => f!["frame"]!.AsObject()).Last(f => f["type"]!.GetValue<string>() == "snapshot");
        var clone = (JsonObject)snapshot.DeepClone();
        if (withCampaign)
        {
            var running = JsonNode.Parse(File.ReadAllText(Path.Combine(FixtureDirectory, "http-world-view-t0.json")))!["body"]!["projection"]!;
            clone["data"] = running.DeepClone();
        }
        return clone;
    }

    private static ServerFrame Frame(JsonObject frame) => StreamFrameCodec.DecodeServerFrame(frame.ToJsonString());

    private static JsonObject Snapshot(long seq, long version, string branch = "br-test00000001", string world = "wld-test00000001")
    {
        var frame = BaseSnapshot();
        frame["streamSeq"] = seq;
        frame["projectionVersion"] = version;
        frame["branchId"] = branch;
        frame["worldId"] = world;
        return frame;
    }

    private static JsonObject Delta(long seq, long version, JsonObject set) => new()
    {
        ["type"] = "delta",
        ["channel"] = "player",
        ["streamSeq"] = seq,
        ["projectionVersion"] = version,
        ["set"] = set,
    };

    private static JsonObject ClockSet(int tick) => new()
    {
        ["clock"] = new JsonObject { ["worldTick"] = tick, ["day"] = (tick / 24) + 1, ["hour"] = tick % 24, ["mode"] = "running", ["runVersion"] = 1 },
    };

    private static ProjectionStore ReadyStore(long seq = 10, long version = 10)
    {
        var store = new ProjectionStore();
        store.BeginConnection(1);
        Assert.Equal(FrameDisposition.Applied, store.Apply(1, Frame(Snapshot(seq, version))).Disposition, "base snapshot");
        return store;
    }

    private static void DecodeHttpFixtures()
    {
        WireJson.Decode<HealthView>(Body("http-health.json"));
        WireJson.Decode<LoginResponse>(JsonSerializer.SerializeToElement(Body("http-login-response.json")));
        var session = WireJson.Decode<SessionDescriptor>(Body("http-session.json"));
        Assert.True(session.Roles.Contains("player"), "session roles contain player");
        Assert.Equal("1", session.ProtocolVersion, "protocol version");
        var empty = WireJson.Decode<CampaignStatusView>(Body("http-campaign-empty.json"));
        Assert.True(empty.Campaign is null && empty.Starts.Count == 1 && empty.Starts[0].FactionId == "human-neutral", "only the commune seat is open");
        var running = WireJson.Decode<CampaignStatusView>(Body("http-campaign-running.json"));
        Assert.Equal(CampaignStatus.Running, running.Campaign!.Status, "running campaign");
        var evaluated = WireJson.Decode<CampaignStatusView>(Body("http-campaign-evaluated.json"));
        Assert.True(evaluated.Campaign!.Outcome is not null, "evaluated campaign has an outcome");
        WireJson.Decode<ClientContentView>(Body("http-content.json"));
        WireJson.Decode<StreamTicketView>(Body("http-stream-ticket.json"));
        var view = WireJson.Decode<WorldViewResponse>(Body("http-world-view-t0.json"));
        ProjectionRules.Validate(view.Projection);
        Assert.Equal(6, view.Projection.Map.Nodes.Count, "six nodes");
        Assert.Equal(9, view.Projection.Map.Roads.Count, "nine roads");
        Assert.Equal(15, view.Projection.Characters.Count, "fifteen identities");
        foreach (var file in new[] { "http-receipt-campaign-start.json", "http-receipt-campaign-exists.json", "http-receipt-paused.json",
                     "http-receipt-transport.json", "http-receipt-team-busy.json", "http-receipt-draw-limit.json", "http-receipt-policy.json",
                     "http-receipt-no-change.json", "http-receipt-agreement.json" })
            WireJson.Decode<CommandReceipt>(Body(file));
        Assert.Equal(CommandStatus.Rejected, WireJson.Decode<CommandReceipt>(Body("http-receipt-paused.json")).CommandStatus, "paused receipt rejected");
        Assert.Equal("paused", WireJson.Decode<CommandReceipt>(Body("http-receipt-paused.json")).ReasonCode, "paused reason");
        WireJson.Decode<SnapshotCreatedView>(Body("http-snapshot-created.json"));
        WireJson.Decode<SnapshotListView>(Body("http-snapshot-list.json"));
        WireJson.Decode<ConversationPageView>(Body("http-conversation-page.json"));
        WireJson.Decode<ResetResultView>(Body("http-campaign-reset.json"));
        foreach (var file in new[] { "projection-after-transport.json", "projection-day4.json", "projection-evaluated.json" })
        {
            using var document = JsonDocument.Parse(File.ReadAllText(Path.Combine(FixtureDirectory, file)));
            ProjectionRules.Validate(WireJson.Decode<PlayerProjection>(document.RootElement));
        }
    }

    private static void DecodeErrorEnvelopes()
    {
        foreach (var (file, code) in new[] { ("http-error-unauthenticated.json", "unauthenticated"), ("http-error-console-forbidden.json", "forbidden"),
                     ("http-receipt-not-found.json", "not-found"), ("http-login-rejected.json", "unauthenticated"), ("http-pause-conflict.json", "version-conflict") })
        {
            var envelope = WireJson.Decode<ApiErrorEnvelope>(Body(file));
            Assert.Equal(code, envelope.Error.Code, file);
        }
    }

    private static void DecodeAllFrames()
    {
        var counts = new Dictionary<string, int>();
        foreach (var entry in Recording()["frames"]!.AsArray())
        {
            var frame = StreamFrameCodec.DecodeServerFrame(entry!["frame"]!.ToJsonString());
            counts[frame.GetType().Name] = counts.GetValueOrDefault(frame.GetType().Name) + 1;
        }
        Assert.True(counts.GetValueOrDefault(nameof(SnapshotFrame)) >= 2 && counts.GetValueOrDefault(nameof(DeltaFrame)) > 100
            && counts.GetValueOrDefault(nameof(AppendFrame)) > 0 && counts.GetValueOrDefault(nameof(PingFrame)) > 0, "all frame kinds present");
    }

    private static void ReplayPrologue()
    {
        var store = new ProjectionStore();
        store.BeginConnection(1);
        var branchSwitches = 0;
        var dialogues = 0;
        foreach (var entry in Recording()["frames"]!.AsArray())
        {
            var frame = StreamFrameCodec.DecodeServerFrame(entry!["frame"]!.ToJsonString());
            if (frame is not (SnapshotFrame or DeltaFrame or AppendFrame)) continue;
            var outcome = store.Apply(1, frame);
            Assert.Equal(FrameDisposition.Applied, outcome.Disposition, $"frame {frame.GetType().Name} {outcome.Reason}");
            branchSwitches += outcome.Events.Count(e => e is BranchSwitched);
            dialogues += outcome.Events.Count(e => e is DialogueArrived);
        }
        var final = store.Current!.Projection;
        Assert.Equal(1, branchSwitches, "reset produced one branch switch");
        Assert.True(dialogues > 0, "dialogue appends delivered");
        Assert.Equal(168, final.Clock.WorldTick, "replay reaches t168");
        Assert.Equal(CampaignStatus.Evaluated, final.Campaign!.Status, "campaign evaluated");
        Assert.True(final.CityResources is not null, "city resources handed over at t168");
    }

    private static void PreCampaignProjection()
    {
        var store = new ProjectionStore();
        store.BeginConnection(1);
        var frame = BaseSnapshot(withCampaign: false);
        var outcome = store.Apply(1, Frame(frame));
        Assert.Equal(FrameDisposition.Applied, outcome.Disposition, "pre-campaign snapshot " + outcome.Reason);
        Assert.True(store.Current!.Projection.Campaign is null && store.Current.Projection.Meters is null, "no campaign, no meters");
    }

    private static void RejectUnknownField()
    {
        var store = new ProjectionStore();
        store.BeginConnection(1);
        var frame = Snapshot(1, 1);
        frame["data"]!["secretMemory"] = "should never be accepted";
        Assert.Equal(FrameDisposition.RequiresResync, store.Apply(1, Frame(frame)).Disposition, "unknown field rejected");
        Assert.True(store.Current is null && store.AwaitingSnapshot, "no state published");
    }

    private static void RejectUnknownFrame() =>
        Assert.Throws<WireDecodeException>(() => StreamFrameCodec.DecodeServerFrame("{\"type\":\"teleport\",\"channel\":\"player\"}"), "unknown frame type");

    private static void RejectLooseScalars()
    {
        var store = ReadyStore();
        var integerEnum = Delta(11, 11, new JsonObject { ["clock"] = new JsonObject { ["worldTick"] = 1, ["day"] = 1, ["hour"] = 1, ["mode"] = 1, ["runVersion"] = 1 } });
        Assert.Equal(FrameDisposition.RequiresResync, store.Apply(1, Frame(integerEnum)).Disposition, "integer enum rejected");
        var stringNumber = Delta(11, 11, new JsonObject { ["clock"] = new JsonObject { ["worldTick"] = "1", ["day"] = 1, ["hour"] = 1, ["mode"] = "running", ["runVersion"] = 1 } });
        store.BeginConnection(2);
        Assert.Equal(FrameDisposition.Applied, store.Apply(2, Frame(Snapshot(10, 10))).Disposition, "resync snapshot");
        Assert.Equal(FrameDisposition.RequiresResync, store.Apply(2, Frame(stringNumber)).Disposition, "string number rejected");
    }

    private static void RejectMeterRange()
    {
        var store = ReadyStore();
        var meters = store.Current!.Projection.Meters!;
        var set = new JsonObject
        {
            ["meters"] = JsonNode.Parse(WireJson.Encode(meters with { RelayStability = meters.RelayStability with { Value = 140 } })),
        };
        Assert.Equal(FrameDisposition.RequiresResync, store.Apply(1, Frame(Delta(11, 11, set))).Disposition, "meter above 100 rejected");
    }

    private static void MissingCityResources()
    {
        var store = new ProjectionStore();
        store.BeginConnection(1);
        var frame = Snapshot(1, 1);
        frame["data"]!.AsObject().Remove("cityResources");
        Assert.Equal(FrameDisposition.Applied, store.Apply(1, Frame(frame)).Disposition, "legacy snapshot without cityResources");
        Assert.True(store.Current!.Projection.CityResources is null, "cityResources reads as null");
    }

    private static void DeltaBeforeSnapshot()
    {
        var store = new ProjectionStore();
        store.BeginConnection(1);
        var outcome = store.Apply(1, Frame(Delta(1, 1, ClockSet(1))));
        Assert.Equal(FrameDisposition.Ignored, outcome.Disposition, "delta before snapshot");
        Assert.True(outcome.AckStreamSeq is null, "no ack while awaiting snapshot");
    }

    private static void DuplicateDelta()
    {
        var store = ReadyStore();
        Assert.Equal(FrameDisposition.Applied, store.Apply(1, Frame(Delta(11, 11, ClockSet(5)))).Disposition, "first delta");
        var duplicate = store.Apply(1, Frame(Delta(11, 11, ClockSet(9))));
        Assert.Equal(FrameDisposition.Ignored, duplicate.Disposition, "duplicate delta");
        Assert.Equal(5, store.Current!.Projection.Clock.WorldTick, "duplicate did not overwrite");
    }

    private static void SequenceGap()
    {
        var store = ReadyStore();
        var outcome = store.Apply(1, Frame(Delta(13, 13, ClockSet(7))));
        Assert.Equal(FrameDisposition.RequiresResync, outcome.Disposition, "gap detected");
        Assert.True(outcome.AckStreamSeq is null, "gap is not acknowledged");
        Assert.Equal(10L, store.Current!.StreamSeq, "cursor kept");
        Assert.True(store.AwaitingSnapshot, "writes disabled until snapshot");
        Assert.Equal(FrameDisposition.Ignored, store.Apply(1, Frame(Delta(11, 11, ClockSet(3)))).Disposition, "no deltas while awaiting snapshot");
    }

    private static void EmptyDelta()
    {
        var store = ReadyStore();
        var outcome = store.Apply(1, Frame(Delta(11, 11, new JsonObject())));
        Assert.Equal(FrameDisposition.Applied, outcome.Disposition, "empty delta applied");
        Assert.Equal(11L, store.Current!.ProjectionVersion, "version advanced");
        Assert.Equal(11L, outcome.AckStreamSeq ?? -1, "empty delta acknowledged");
    }

    /// <summary>只改时钟的 delta：其余顶层字段沿用上一版的同一实例；内容与整份重新解码的结果相同。</summary>
    private static void StructuralSharing()
    {
        var store = ReadyStore();
        var before = store.Current!.Projection;
        Assert.Equal(FrameDisposition.Applied, store.Apply(1, Frame(Delta(11, 11, ClockSet(5)))).Disposition, "clock delta");
        var after = store.Current!.Projection;
        Assert.Equal(5, after.Clock.WorldTick, "clock replaced");
        Assert.True(ReferenceEquals(before.Characters, after.Characters) && ReferenceEquals(before.Map, after.Map)
                    && ReferenceEquals(before.Inbox, after.Inbox) && ReferenceEquals(before.Notebook, after.Notebook), "untouched fields shared");
        Assert.True(!ReferenceEquals(before.Clock, after.Clock), "changed field is new");
        var mapped = store.Apply(1, Frame(Delta(12, 12, new JsonObject { ["characters"] = WireJsonNode(before.Characters) })));
        Assert.Equal(FrameDisposition.Applied, mapped.Disposition, "characters delta");
        Assert.True(!ReferenceEquals(before.Characters, store.Current!.Projection.Characters), "re-sent field is a new instance");
        Assert.Equal(before.Characters.Count, store.Current!.Projection.Characters.Count, "re-sent content equal");
        Assert.True(ReferenceEquals(after.Clock, store.Current!.Projection.Clock), "clock shared after characters delta");
    }

    private static JsonNode WireJsonNode<T>(T value) => JsonNode.Parse(System.Text.Json.JsonSerializer.Serialize(value, WireJson.Options))!;

    private static void LowerVersionSnapshot()
    {
        var store = ReadyStore(10, 10);
        Assert.Equal(FrameDisposition.Ignored, store.Apply(1, Frame(Snapshot(10, 9))).Disposition, "lower version ignored");
        Assert.Equal(FrameDisposition.Ignored, store.Apply(1, Frame(Snapshot(9, 20))).Disposition, "lower seq ignored");
    }

    private static void SameVersionSnapshot()
    {
        var store = ReadyStore(10, 10);
        var replacement = Snapshot(10, 10);
        replacement["data"]!["clock"]!["worldTick"] = 3;
        replacement["data"]!["clock"]!["hour"] = 3;
        Assert.Equal(FrameDisposition.Applied, store.Apply(1, Frame(replacement)).Disposition, "same seq/version accepted");
        Assert.Equal(3, store.Current!.Projection.Clock.WorldTick, "content replaced");
    }

    private static void BranchSwitch()
    {
        var store = ReadyStore(40, 40);
        var generation = store.Current!.BranchGeneration;
        var outcome = store.Apply(1, Frame(Snapshot(2, 2, "br-test00000002")));
        Assert.Equal(FrameDisposition.Applied, outcome.Disposition, "new branch snapshot with lower seq accepted");
        Assert.True(outcome.Events.OfType<BranchSwitched>().Any(), "branch switch event");
        Assert.Equal(generation + 1, store.Current!.BranchGeneration, "branch generation advanced");
        Assert.Equal(2L, store.Current.StreamSeq, "cursor reset to new branch");
    }

    private static void OtherWorldSnapshot()
    {
        var store = ReadyStore();
        Assert.Equal(FrameDisposition.RequiresResync, store.Apply(1, Frame(Snapshot(11, 11, world: "wld-other0000001"))).Disposition, "other world");
    }

    private static void SupersededConnection()
    {
        var store = ReadyStore();
        store.BeginConnection(2);
        Assert.Equal(FrameDisposition.Ignored, store.Apply(1, Frame(Delta(11, 11, ClockSet(2)))).Disposition, "old connection frame ignored");
        Assert.True(store.AwaitingSnapshot, "new connection waits for its own snapshot");
    }

    private static void AppendDedupe()
    {
        var store = ReadyStore();
        var line = new JsonObject { ["seq"] = 0, ["dialogueId"] = "dlg-test00000001", ["speakerId"] = "npc-wenzhao", ["speakerName"] = "npc-wenzhao",
            ["text"] = "议程我列好了。", ["worldTick"] = 1, ["channel"] = "face-to-face" };
        JsonObject Append(string kind, JsonNode item) => new() { ["type"] = "append", ["channel"] = "player", ["streamSeq"] = 10, ["kind"] = kind, ["item"] = item.DeepClone() };
        Assert.Equal(1, store.Apply(1, Frame(Append("dialogue", line))).Events.Count, "first dialogue delivered");
        Assert.Equal(FrameDisposition.Ignored, store.Apply(1, Frame(Append("dialogue", line))).Disposition, "duplicate dialogue ignored");
        var notification = new JsonObject { ["kind"] = "public", ["text"] = "中继读数持续下降。", ["worldTick"] = 2 };
        Assert.Equal(1, store.Apply(1, Frame(Append("notification", notification))).Events.Count, "first notification delivered");
        var sameKeyLaterTick = (JsonObject)notification.DeepClone();
        sameKeyLaterTick["worldTick"] = 9;
        Assert.Equal(FrameDisposition.Ignored, store.Apply(1, Frame(Append("notification", sameKeyLaterTick))).Disposition, "notification keyed by kind and text");
    }

    private static void AppendAhead()
    {
        var store = ReadyStore();
        var append = new JsonObject { ["type"] = "append", ["channel"] = "player", ["streamSeq"] = 12, ["kind"] = "notification",
            ["item"] = new JsonObject { ["kind"] = "urgent", ["text"] = "x", ["worldTick"] = 1 } };
        Assert.Equal(FrameDisposition.RequiresResync, store.Apply(1, Frame(append)).Disposition, "append ahead of cursor");
    }

    private static void UndecodableDelta()
    {
        var store = ReadyStore();
        var before = store.Current!;
        var outcome = store.Apply(1, Frame(Delta(11, 11, new JsonObject { ["clock"] = new JsonObject { ["worldTick"] = -5 } })));
        Assert.Equal(FrameDisposition.RequiresResync, outcome.Disposition, "invalid delta");
        Assert.True(ReferenceEquals(before, store.Current), "previous projection retained");
    }

    private static void UnicodeText()
    {
        var store = ReadyStore();
        var text = "灰港 · 水闸之前 — “对等” 🔥 \u2028 end";
        var set = new JsonObject { ["inbox"] = new JsonArray(new JsonObject { ["kind"] = "rumor", ["sourceId"] = "src-trader", ["text"] = text, ["worldTick"] = 50 }) };
        Assert.Equal(FrameDisposition.Applied, store.Apply(1, Frame(Delta(11, 11, set))).Disposition, "unicode delta");
        Assert.Equal(text, store.Current!.Projection.Inbox[0].Text, "text preserved");
    }

    private static void CommandEnvelope()
    {
        var sequence = 0;
        var ids = new RuntimeIdGenerator(max => sequence++ % max);
        var envelope = CommandEnvelopeFactory.Create(new SpeakToCharacterIntent("npc-wenzhao", "  你好  "), ids);
        Assert.True(RuntimeIdGenerator.IsValid("cmd", envelope.CommandId), "command id format");
        Assert.True(RuntimeIdGenerator.IsValid("op", ids.NewOperationId()), "operation id format");
        var json = JsonNode.Parse(WireJson.Encode(envelope))!.AsObject();
        Assert.Sequence(["commandId", "type", "schemaVersion", "payload"], json.Select(p => p.Key), "envelope keys (expectedVersions omitted)");
        Assert.Equal("dialogue.say", json["type"]!.GetValue<string>(), "type");
        Assert.Equal(1, json["schemaVersion"]!.GetValue<int>(), "schema version");
        Assert.Equal("你好", json["payload"]!["text"]!.GetValue<string>(), "text trimmed");
        var dispatch = CommandEnvelopeFactory.Create(new DispatchTaskIntent(TaskType.Scout, "team-commons", new TaskParamsView(NodeId: "archive"), [], 1), ids);
        var payload = JsonNode.Parse(WireJson.Encode(dispatch))!["payload"]!.AsObject();
        Assert.Equal("scout", payload["taskType"]!.GetValue<string>(), "task type kebab");
        Assert.True(!payload.ContainsKey("invitees") && !payload["params"]!.AsObject().ContainsKey("cargo"), "optional fields omitted, not null");
        var policy = JsonNode.Parse(WireJson.Encode(CommandEnvelopeFactory.Create(new SetWatergateAllocationIntent(WatergateAllocation.OrchardFirst), ids)))!;
        Assert.Equal("orchard-first", policy["payload"]!["value"]!.GetValue<string>(), "policy value");
    }

    private static void IntentInputChecks()
    {
        Assert.Equal("input.text_required", new SpeakToCharacterIntent("npc-yinuo", "   ").ValidateInput(), "blank text");
        Assert.Equal("input.text_too_long", new PublicBroadcastIntent(new string('字', 301)).ValidateInput(), "301 chars");
        Assert.Equal(null, new PublicBroadcastIntent(new string('字', 300)).ValidateInput(), "300 chars ok");
        Assert.Equal("input.task_params_incomplete", new DispatchTaskIntent(TaskType.Transport, "team-commons", new TaskParamsView(), null, null).ValidateInput(), "transport params");
        Assert.Equal("input.term_incomplete", new ProposeAgreementIntent(["player-1", "species-flora"],
            [new AgreementTerm(TermKind.Deliver, "player-1")], 24).ValidateInput(), "deliver term incomplete");
    }

    private static void CanonicalDigest()
    {
        var a = JsonNode.Parse("{\"b\":1,\"a\":{\"y\":[1,2],\"x\":\"灰\"}}");
        var b = JsonNode.Parse("{\"a\":{\"x\":\"灰\",\"y\":[1,2]},\"b\":1}");
        Assert.Equal(CanonicalJson.Sha256Hex(a), CanonicalJson.Sha256Hex(b), "digest independent of key order");
        Assert.Equal("{\"a\":{\"x\":\"灰\",\"y\":[1,2]},\"b\":1}", CanonicalJson.Serialize(a).Replace("\\u7070", "灰"), "canonical form");
    }

    private static void ClientFrames()
    {
        Assert.Equal("{\"type\":\"subscribe\",\"channel\":\"player\",\"fromStreamSeq\":null}", StreamFrameCodec.EncodeSubscribe("player", null), "subscribe with empty cursor");
        Assert.Equal("{\"type\":\"ack\",\"channel\":\"player\",\"streamSeq\":7}", StreamFrameCodec.EncodeAck("player", 7), "ack");
        Assert.Equal("{\"type\":\"pong\"}", StreamFrameCodec.EncodePong(), "pong");
    }
}
