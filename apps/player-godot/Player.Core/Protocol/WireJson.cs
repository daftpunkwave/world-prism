/*
 * 核心职责：提供玩家端线协议唯一的 JSON 序列化配置与严格解码入口。
 * 交互契约：字段保持 camelCase，枚举保持服务端原值（kebab-case 字符串）；未知字段、缺失的必需字段、非法 null 与整型枚举一律拒绝。
 * 约束与禁忌：禁止在其他位置自建 JsonSerializerOptions；禁止放宽大小写匹配或数字字符串化，否则会与服务端 schema 产生静默偏差。
 */
using System;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace WorldPrism.Player.Core.Protocol;

public static class WireJson
{
    public static JsonSerializerOptions Options { get; } = CreateOptions(JsonIgnoreCondition.Never);

    /// <summary>出站请求省略 null：服务端的可选字段只接受缺省，不接受显式 null。</summary>
    public static JsonSerializerOptions OutboundOptions { get; } = CreateOptions(JsonIgnoreCondition.WhenWritingNull);

    public static T Decode<T>(string json)
    {
        try
        {
            var value = JsonSerializer.Deserialize<T>(json, Options);
            return value ?? throw new WireDecodeException(typeof(T).Name, "document is null");
        }
        catch (JsonException error)
        {
            throw new WireDecodeException(typeof(T).Name, error.Message);
        }
        catch (NotSupportedException error)
        {
            throw new WireDecodeException(typeof(T).Name, error.Message);
        }
    }

    public static T Decode<T>(JsonElement element)
    {
        try
        {
            var value = element.Deserialize<T>(Options);
            return value ?? throw new WireDecodeException(typeof(T).Name, "document is null");
        }
        catch (JsonException error)
        {
            throw new WireDecodeException(typeof(T).Name, error.Message);
        }
        catch (NotSupportedException error)
        {
            throw new WireDecodeException(typeof(T).Name, error.Message);
        }
    }

    public static string Encode<T>(T value) => JsonSerializer.Serialize(value, OutboundOptions);

    private static JsonSerializerOptions CreateOptions(JsonIgnoreCondition ignoreCondition)
    {
        var options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = false,
            UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
            RespectNullableAnnotations = true,
            RespectRequiredConstructorParameters = true,
            NumberHandling = JsonNumberHandling.Strict,
            ReadCommentHandling = JsonCommentHandling.Disallow,
            AllowTrailingCommas = false,
            DefaultIgnoreCondition = ignoreCondition,
            MaxDepth = 64,
        };
        options.Converters.Add(new JsonStringEnumConverter(JsonNamingPolicy.KebabCaseLower, allowIntegerValues: false));
        options.MakeReadOnly(populateMissingResolver: true);
        return options;
    }
}

/// <summary>线协议载荷不满足严格 schema 时抛出；消息只含结构路径，不含载荷原文。</summary>
public sealed class WireDecodeException : Exception
{
    public WireDecodeException(string contractName, string detail)
        : base($"wire contract '{contractName}' rejected: {detail}")
    {
        ContractName = contractName;
    }

    public string ContractName { get; }
}
