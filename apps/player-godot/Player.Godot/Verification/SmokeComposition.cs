/*
 * 核心职责：验证显式 provider 图的必需能力、可选依赖、版本、重复和循环边界。
 * 交互契约：--composition 只运行纯图验证，不创建游戏节点或连接网络；与正常运行使用同一登记表和校验器。
 * 约束与禁忌：不能用接口或目录数量代替真实预检断言；可选缺席可用，但出现的不兼容可选实现也必须拒绝。
 */
using System;
using System.Linq;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Verification;

public sealed partial class Smoke
{
    private void CheckComposition()
    {
        var shell = ProviderCatalog.ShellLayer();
        var majors = shell.ToDictionary(item => item.CapabilityId, item => item.Version.Major);
        majors[CapabilityIds.HostLifecycle] = 1;
        var session = ProviderCatalog.SessionLayer(new SessionRequest(SessionMode.Replay, null, "http://127.0.0.1:3000"));
        if (ProviderGraph.Validate(session, key => majors.TryGetValue(key, out var major) ? major : null).Count > 0)
            Fail("normal session graph did not validate");
        var withoutSettings = majors.Where(item => item.Key != CapabilityIds.Settings).ToDictionary(item => item.Key, item => item.Value);
        if (ProviderGraph.Validate(session, key => withoutSettings.TryGetValue(key, out var major) ? major : null).Count != 0)
            Fail("optional settings removal broke the session graph");
        var withoutAudio = session.Where(item => item.CapabilityId != CapabilityIds.Audio).ToArray();
        if (ProviderGraph.Validate(withoutAudio, key => majors.TryGetValue(key, out var major) ? major : null).Count != 0)
            Fail("optional audio removal broke the session graph");
        var withoutRequired = session.Where(item => item.CapabilityId != CapabilityIds.Session).ToArray();
        if (!ProviderGraph.Validate(withoutRequired, key => majors.TryGetValue(key, out var major) ? major : null)
                .Any(error => error.Code == "module-missing" && error.CapabilityId == CapabilityIds.Session))
            Fail("missing required session was accepted");
        if (!ProviderGraph.Validate(session.Concat([session[0]]).ToArray(), key => majors.TryGetValue(key, out var major) ? major : null)
                .Any(error => error.Code == "capability-conflict")) Fail("duplicate session was accepted");
        ProviderDescriptor Item(string key, string dependency) => new(key, key, new Version(1, 0, 0), AssemblyLayer.Session,
            true, [new CapabilityRequirement(dependency)], () => throw new InvalidOperationException("graph test must not create providers"));
        if (!ProviderGraph.Validate([Item("first", "second"), Item("second", "first")], _ => null)
                .Any(error => error.Code == "dependency-cycle")) Fail("dependency cycle was accepted");
        var unsafeAddressRejected = false;
        try { ProviderCatalog.SessionLayer(new SessionRequest(SessionMode.Live, null, "http://127.0.0.1:3000/#token=test-only")); }
        catch (ArgumentException) { unsafeAddressRejected = true; }
        if (!unsafeAddressRejected) Fail("credential-bearing address reached the provider evidence graph");
        Finish();
    }
}
