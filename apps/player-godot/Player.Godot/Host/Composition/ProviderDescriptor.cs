/*
 * 核心职责：描述一个客户端 provider——提供的能力、实现 ID、版本、依赖能力、是否必需、所属装配层与工厂。
 * 交互契约：宿主据此做缺失、重复、版本与依赖环预检，并按依赖顺序创建与启动；生效配置以去敏键值记录进会话装配证据。
 * 约束与禁忌：描述符只含数据与工厂委托；禁止在构造描述符时创建节点、连接网络或读取全局状态。
 */
using System;
using System.Collections.Generic;

namespace WorldPrism.Player.Godot.Host.Composition;

public enum AssemblyLayer
{
    /// <summary>应用生命周期内常驻：本地化、主题、偏好、静态舞台、镜头、通知、设置、登录。</summary>
    Shell,

    /// <summary>每次会话装配、会话结束时按反序释放：会话、选择、场景呈现、交互与功能界面。</summary>
    Session,
}

public sealed record CapabilityRequirement(string CapabilityId, int MinimumMajorVersion = 1, bool Optional = false);

public sealed record ProviderDescriptor(
    string CapabilityId,
    string ImplementationId,
    Version Version,
    AssemblyLayer Layer,
    bool Required,
    IReadOnlyList<CapabilityRequirement> Requires,
    Func<IClientProvider> Factory)
{
    public IReadOnlyDictionary<string, string> EffectiveConfig { get; init; } = new Dictionary<string, string>();
}
