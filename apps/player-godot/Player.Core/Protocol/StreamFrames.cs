/*
 * 核心职责：定义玩家频道 WebSocket 的服务端帧与客户端帧，并按判别字段 type 严格解码。
 * 交互契约：服务端帧为 hello/snapshot/delta/append/ping/pong/error；客户端帧为 subscribe/ack/ping/pong。
 *          snapshot.data 与 delta.set 保留为 JSON 节点，由投影 reducer 合并后再整体严格解码。
 * 约束与禁忌：未知 type、未知字段、负序号一律拒绝；禁止把帧原文写入日志。
 */
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace WorldPrism.Player.Core.Protocol;

public abstract record ServerFrame;

public sealed record HelloFrame(string ProtocolVersion, string PrincipalId, IReadOnlyList<string> Channels) : ServerFrame;

public sealed record SnapshotFrame(string Channel, long StreamSeq, long ProjectionVersion, string WorldId, string BranchId, JsonObject Data) : ServerFrame;

public sealed record DeltaFrame(string Channel, long StreamSeq, long ProjectionVersion, JsonObject Set) : ServerFrame;

public enum AppendKind { Dialogue, Notification }

public sealed record AppendFrame(string Channel, long StreamSeq, AppendKind Kind, JsonElement Item) : ServerFrame
{
    public ConversationLine AsDialogue() => WireJson.Decode<ConversationLine>(Item);

    public PlayerNotificationView AsNotification() => WireJson.Decode<PlayerNotificationView>(Item);
}

public sealed record PingFrame : ServerFrame;

public sealed record PongFrame : ServerFrame;

public sealed record ErrorFrame(string Code, string SafeMessage) : ServerFrame;

public static class StreamFrameCodec
{
    public const string PlayerChannel = "player";

    public static ServerFrame DecodeServerFrame(string text)
    {
        JsonObject document;
        try
        {
            document = JsonNode.Parse(text) as JsonObject
                ?? throw new WireDecodeException(nameof(ServerFrame), "frame is not an object");
        }
        catch (JsonException error)
        {
            throw new WireDecodeException(nameof(ServerFrame), error.Message);
        }

        if (!document.TryGetPropertyValue("type", out var typeNode) || typeNode is not JsonValue typeValue
            || !typeValue.TryGetValue<string>(out var type))
            throw new WireDecodeException(nameof(ServerFrame), "missing type discriminator");
        document.Remove("type");

        ServerFrame frame = type switch
        {
            "hello" => WireJson.Decode<HelloFrame>(ToElement(document)),
            "snapshot" => DecodeSnapshot(document),
            "delta" => DecodeDelta(document),
            "append" => WireJson.Decode<AppendFrame>(ToElement(document)),
            "ping" => ExpectEmpty<PingFrame>(document, new PingFrame()),
            "pong" => ExpectEmpty<PongFrame>(document, new PongFrame()),
            "error" => WireJson.Decode<ErrorFrame>(ToElement(document)),
            _ => throw new WireDecodeException(nameof(ServerFrame), $"unknown frame type '{type}'"),
        };
        ValidateSequence(frame);
        return frame;
    }

    public static string EncodeSubscribe(string channel, long? fromStreamSeq) =>
        Write(writer =>
        {
            writer.WriteString("type", "subscribe");
            writer.WriteString("channel", channel);
            if (fromStreamSeq is { } seq) writer.WriteNumber("fromStreamSeq", seq);
            else writer.WriteNull("fromStreamSeq");
        });

    public static string EncodeAck(string channel, long streamSeq) =>
        Write(writer =>
        {
            writer.WriteString("type", "ack");
            writer.WriteString("channel", channel);
            writer.WriteNumber("streamSeq", streamSeq);
        });

    public static string EncodePing() => Write(writer => writer.WriteString("type", "ping"));

    public static string EncodePong() => Write(writer => writer.WriteString("type", "pong"));

    private static SnapshotFrame DecodeSnapshot(JsonObject document)
    {
        var data = TakeObject(document, "data");
        var header = WireJson.Decode<SnapshotHeader>(ToElement(document));
        return new SnapshotFrame(header.Channel, header.StreamSeq, header.ProjectionVersion, header.WorldId, header.BranchId, data);
    }

    private static DeltaFrame DecodeDelta(JsonObject document)
    {
        var set = TakeObject(document, "set");
        var header = WireJson.Decode<DeltaHeader>(ToElement(document));
        return new DeltaFrame(header.Channel, header.StreamSeq, header.ProjectionVersion, set);
    }

    private static JsonObject TakeObject(JsonObject document, string name)
    {
        if (!document.TryGetPropertyValue(name, out var node) || node is not JsonObject value)
            throw new WireDecodeException(nameof(ServerFrame), $"field '{name}' must be an object");
        document.Remove(name);
        return value;
    }

    private static T ExpectEmpty<T>(JsonObject document, T frame)
    {
        if (document.Count > 0) throw new WireDecodeException(typeof(T).Name, "unexpected fields");
        return frame;
    }

    private static void ValidateSequence(ServerFrame frame)
    {
        var (seq, version) = frame switch
        {
            SnapshotFrame s => (s.StreamSeq, s.ProjectionVersion),
            DeltaFrame d => (d.StreamSeq, d.ProjectionVersion),
            AppendFrame a => (a.StreamSeq, 0L),
            _ => (0L, 0L),
        };
        if (seq < 0 || version < 0) throw new WireDecodeException(nameof(ServerFrame), "negative sequence");
    }

    private static JsonElement ToElement(JsonObject document) => JsonSerializer.SerializeToElement(document);

    private static string Write(System.Action<Utf8JsonWriter> body)
    {
        using var buffer = new MemoryStream();
        using (var writer = new Utf8JsonWriter(buffer))
        {
            writer.WriteStartObject();
            body(writer);
            writer.WriteEndObject();
        }
        return Encoding.UTF8.GetString(buffer.ToArray());
    }

    private sealed record SnapshotHeader(string Channel, long StreamSeq, long ProjectionVersion, string WorldId, string BranchId);

    private sealed record DeltaHeader(string Channel, long StreamSeq, long ProjectionVersion);
}
