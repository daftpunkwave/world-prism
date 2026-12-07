/*
 * 核心职责：对一层装配的 provider 描述符做预检（重复能力、缺失能力、版本不兼容、依赖环）并给出启动顺序。
 * 交互契约：Validate 返回可定位到能力 ID 的错误列表；只有无错误时 Order 才给出拓扑序（依赖先于使用者，同层按能力 ID 稳定排序）。
 * 约束与禁忌：纯计算，不创建任何实例；外壳层已启动的能力作为外部可用能力传入，不参与本层排序。
 */
using System;
using System.Collections.Generic;
using System.Linq;

namespace WorldPrism.Player.Godot.Host.Composition;

public sealed record AssemblyError(string Code, string CapabilityId, string Detail);

public static class ProviderGraph
{
    public static IReadOnlyList<AssemblyError> Validate(IReadOnlyList<ProviderDescriptor> descriptors, Func<string, int?> externalMajorVersion)
    {
        var errors = new List<AssemblyError>();
        foreach (var duplicate in descriptors.GroupBy(d => d.CapabilityId).Where(g => g.Count() > 1))
            errors.Add(new AssemblyError("capability-conflict", duplicate.Key, string.Join(", ", duplicate.Select(d => d.ImplementationId))));

        var local = descriptors.GroupBy(d => d.CapabilityId).ToDictionary(g => g.Key, g => g.First(), StringComparer.Ordinal);
        foreach (var descriptor in descriptors)
        {
            foreach (var requirement in descriptor.Requires)
            {
                int? major = local.TryGetValue(requirement.CapabilityId, out var provider) ? provider.Version.Major : externalMajorVersion(requirement.CapabilityId);
                if (major is null)
                {
                    if (!requirement.Optional)
                        errors.Add(new AssemblyError("module-missing", requirement.CapabilityId, $"required by {descriptor.ImplementationId}"));
                }
                else if (major < requirement.MinimumMajorVersion)
                    errors.Add(new AssemblyError("assembly-incompatible", requirement.CapabilityId,
                        $"{descriptor.ImplementationId} needs major {requirement.MinimumMajorVersion}, found {major}"));
            }
        }
        if (errors.Count == 0 && TryOrder(descriptors, out _) is { } cycle)
            errors.Add(new AssemblyError("dependency-cycle", cycle, "providers depend on each other"));
        return errors;
    }

    public static IReadOnlyList<ProviderDescriptor> Order(IReadOnlyList<ProviderDescriptor> descriptors)
    {
        if (TryOrder(descriptors, out var ordered) is { } cycle)
            throw new InvalidOperationException($"dependency cycle at {cycle}");
        return ordered;
    }

    /// <summary>Kahn 拓扑排序；返回 null 表示无环，否则返回环上的一个能力 ID。</summary>
    private static string? TryOrder(IReadOnlyList<ProviderDescriptor> descriptors, out List<ProviderDescriptor> ordered)
    {
        var byCapability = descriptors.ToDictionary(d => d.CapabilityId, StringComparer.Ordinal);
        var pending = descriptors.ToDictionary(
            d => d.CapabilityId,
            d => d.Requires.Select(r => r.CapabilityId).Where(byCapability.ContainsKey).ToHashSet(StringComparer.Ordinal),
            StringComparer.Ordinal);
        ordered = [];
        while (pending.Count > 0)
        {
            var ready = pending.Where(p => p.Value.Count == 0).Select(p => p.Key).OrderBy(id => id, StringComparer.Ordinal).ToList();
            if (ready.Count == 0) return pending.Keys.OrderBy(id => id, StringComparer.Ordinal).First();
            foreach (var capability in ready)
            {
                ordered.Add(byCapability[capability]);
                pending.Remove(capability);
                foreach (var dependencies in pending.Values) dependencies.Remove(capability);
            }
        }
        return null;
    }
}
