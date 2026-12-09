/*
 * 核心职责：把 JSON 节点写成规范形式（键按序数字典序、无空白、UTF-8）并计算 SHA-256 十六进制摘要。
 * 交互契约：用于会话装配证据与去敏配置摘要；同一逻辑内容在任意进程得到相同字节与摘要。
 * 约束与禁忌：只处理 JSON 数据；禁止把凭据或会话令牌放入参与摘要的节点。
 */
using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace WorldPrism.Player.Core.Evidence;

public static class CanonicalJson
{
    public static string Serialize(JsonNode? node)
    {
        using var buffer = new MemoryStream();
        using (var writer = new Utf8JsonWriter(buffer, new JsonWriterOptions { Indented = false }))
            Write(writer, node);
        return Encoding.UTF8.GetString(buffer.ToArray());
    }

    public static string Sha256Hex(JsonNode? node)
    {
        var bytes = Encoding.UTF8.GetBytes(Serialize(node));
        return Convert.ToHexStringLower(SHA256.HashData(bytes));
    }

    private static void Write(Utf8JsonWriter writer, JsonNode? node)
    {
        switch (node)
        {
            case null:
                writer.WriteNullValue();
                break;
            case JsonObject obj:
                writer.WriteStartObject();
                foreach (var (key, value) in obj.OrderBy(pair => pair.Key, StringComparer.Ordinal))
                {
                    writer.WritePropertyName(key);
                    Write(writer, value);
                }
                writer.WriteEndObject();
                break;
            case JsonArray array:
                writer.WriteStartArray();
                foreach (var item in array) Write(writer, item);
                writer.WriteEndArray();
                break;
            default:
                node.WriteTo(writer);
                break;
        }
    }
}
