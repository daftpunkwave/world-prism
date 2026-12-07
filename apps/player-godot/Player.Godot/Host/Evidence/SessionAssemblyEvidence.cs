/*
 * 核心职责：在会话收到有效投影后记录本地会话装配证据，分支或生效装配变化时追加新记录。
 * 交互契约：记录包含 schema 版本、客户端构建版本、协议版本、非凭据本地会话 ID、快照中的 worldId/branchId、
 *          实际启动的 provider（能力、实现 ID、版本、去敏生效配置）及按能力 ID 排序的规范 JSON 摘要；以 JSON 行追加到 user://evidence/。
 * 约束与禁忌：禁止写入令牌、票据或任何凭据；摘要只覆盖去敏后的配置。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json.Nodes;
using Godot;
using WorldPrism.Player.Core.Evidence;
using WorldPrism.Player.Godot.Host.Composition;

namespace WorldPrism.Player.Godot.Host.Evidence;

public sealed class SessionAssemblyEvidence
{
    public const int SchemaVersion = 1;
    private const string EvidenceDirectory = "user://evidence";
    private readonly string _localSessionId = Guid.NewGuid().ToString("N");
    private string? _lastKey;

    public string? LastRecordPath { get; private set; }

    public void Record(string protocolVersion, string worldId, string branchId, IEnumerable<ProviderDescriptor> providers)
    {
        var providerNodes = new JsonArray();
        foreach (var descriptor in providers.OrderBy(d => d.CapabilityId, StringComparer.Ordinal))
        {
            var config = new JsonObject();
            foreach (var (configKey, configValue) in descriptor.EffectiveConfig.OrderBy(p => p.Key, StringComparer.Ordinal)) config[configKey] = configValue;
            providerNodes.Add(new JsonObject
            {
                ["capabilityId"] = descriptor.CapabilityId,
                ["implementationId"] = descriptor.ImplementationId,
                ["version"] = descriptor.Version.ToString(3),
                ["layer"] = descriptor.Layer.ToString().ToLowerInvariant(),
                ["effectiveConfig"] = config,
            });
        }
        var digest = CanonicalJson.Sha256Hex(providerNodes.DeepClone());
        var key = $"{worldId}|{branchId}|{digest}";
        if (key == _lastKey) return;

        var record = new JsonObject
        {
            ["schemaVersion"] = SchemaVersion,
            ["clientBuild"] = Assembly.GetExecutingAssembly().GetName().Version?.ToString() ?? "0.0.0",
            ["protocolVersion"] = protocolVersion,
            ["localSessionId"] = _localSessionId,
            ["worldId"] = worldId,
            ["branchId"] = branchId,
            ["providers"] = providerNodes,
            ["assemblyDigest"] = digest,
            ["recordedAt"] = DateTimeOffset.UtcNow.ToString("O"),
        };
        DirAccess.MakeDirRecursiveAbsolute(EvidenceDirectory);
        var path = $"{EvidenceDirectory}/session-assembly.jsonl";
        using var file = FileAccess.FileExists(path) ? FileAccess.Open(path, FileAccess.ModeFlags.ReadWrite) : FileAccess.Open(path, FileAccess.ModeFlags.Write);
        if (file is null) throw new InvalidOperationException("session assembly evidence could not be opened");
        file.SeekEnd();
        file.StoreLine(CanonicalJson.Serialize(record));
        file.Flush();
        if (file.GetError() != Error.Ok) throw new InvalidOperationException("session assembly evidence could not be persisted");
        _lastKey = key;
        LastRecordPath = ProjectSettings.GlobalizePath(path);
    }
}
