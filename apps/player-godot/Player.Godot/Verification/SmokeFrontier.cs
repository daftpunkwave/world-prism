/*
 * 核心职责：Smoke 的外域领地评审镜头（--frontier）：隐藏界面后依次拍三族七处领地与锚区的全景、中景与族人近景，
 *          并统计各阵营的在场群众（人、生物、无人机）与正在做事的人数，供评审“领地区分度”与“行人系统”；
 *          在活动点上停留的人若有两人水平距离不足 0.35 米（站到了同一处），判为失败。
 * 交互契约：由 Smoke.QueueShots 在命令行含 --frontier 时调用；--frontier-only=<label,...>（如 flora-moss）只拍指定领地；
 *          镜位取舞台名牌（Landmarks）与地标节点；族人近景对准该区第一名群众；
 *          统计只读场景树中 Crowd 节点的子节点名（Crowd_<区>_*），不访问群众功能的类型。
 * 约束与禁忌：只用于评审，不进入发布导出；不修改舞台与群众状态，只移动镜头与隐藏画布层。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Verification;

public sealed partial class Smoke
{
    // Subject：该处的代表性模型（舞台地标键）；有则中景对准它，否则对准名牌。
    private static readonly (string Zone, string Landmark, string Label, string Subject)[] FrontierStops =
    [
        ("fengxi-camp", "fengxi-camp", "fauna-fengxi", ""),
        ("longtail-hollow", "longtail-hollow", "fauna-longtail", ""),
        ("greyhorn-ferry", "greyhorn-ferry", "fauna-ferry", "fauna-ferry-landing"),
        ("moss-court", "moss-court", "flora-moss", ""),
        ("deeproot-well", "deeproot-well", "flora-well", ""),
        ("anchor-complex", "", "alien-anchor", ""),
        ("observatory", "observatory", "alien-observatory", ""),
        ("rail-yard", "rail-yard", "alien-railyard", "alien-gantry-crane"),
    ];

    private void QueueFrontierShots(ICameraPort camera, IWorldStage stage)
    {
        void HideUi()
        {
            foreach (var node in stage.Root.GetTree().Root.FindChildren("*", "CanvasLayer", true, false)) ((CanvasLayer)node).Visible = false;
            camera.SetObstruction("sidebar", Side.Right, 0);
            camera.SetObstruction("hud", Side.Top, 0);
            camera.SetObstruction("dialogue", Side.Bottom, 0);
        }

        Vector3 Focus(string landmark, string zone)
        {
            if (stage.Landmarks.FirstOrDefault(l => l.Id == landmark) is { } mark) return mark.Focus;
            var walk = stage.WalkZones.FirstOrDefault(z => z.Id == zone);
            if (walk is null || walk.Nodes.Count == 0) return Vector3.Zero;
            var sum = walk.Nodes.Aggregate(Vector3.Zero, (a, b) => a + b);
            return (sum / walk.Nodes.Count) + new Vector3(0, 3f, 0);
        }

        var only = OS.GetCmdlineUserArgs().FirstOrDefault(a => a.StartsWith("--frontier-only=", StringComparison.Ordinal))?
            .Split('=', 2)[1].Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).ToHashSet(StringComparer.Ordinal);
        if (only is null)
            _shots.Enqueue(("F-00-overview", () =>
            {
                HideUi();
                camera.FocusOn(new Vector3(0, 10, -80), 2100f);
            }, 200));
        foreach (var (zone, landmark, label, subject) in FrontierStops.Where(s => only is null || only.Contains(s.Label)))
        {
            _shots.Enqueue(($"F-{label}-wide", () =>
            {
                HideUi();
                camera.FocusOn(Focus(landmark, zone), 230f);
            }, 170));
            _shots.Enqueue(($"F-{label}-mid", () =>
            {
                var model = subject.Length > 0 ? stage.Landmark(subject) : null;
                camera.FocusOn(model is not null ? model.GlobalPosition + new Vector3(0, 2f, 0) : Focus(landmark, zone) + new Vector3(0, -2f, 0),
                    model is not null ? 55f : 95f);
            }, 150));
            _shots.Enqueue(($"F-{label}-people", () =>
            {
                var walker = Walkers(zone).OrderBy(n => n.Name.ToString(), StringComparer.Ordinal).Skip(3).FirstOrDefault()
                             ?? Walkers(zone).FirstOrDefault();
                var target = walker?.GlobalPosition ?? Focus(landmark, zone);
                GD.Print($"[smoke] frontier people {zone}: {walker?.Name} at {target}");
                camera.FocusOn(target + new Vector3(0, 1.4f, 0), 24f);
            }, 90));
        }
        _shots.Enqueue(("F-99-stats", ReportFrontierCrowd, 30));
    }

    private static Vector3 FrontierFocus(IWorldStage stage, string landmark) =>
        stage.Landmarks.FirstOrDefault(l => l.Id == landmark)?.Focus ?? Vector3.Zero;

    private IEnumerable<Node3D> Walkers(string zone)
    {
        var prefix = "Crowd_" + zone.Replace('-', '_') + "_";
        return GetTree().Root.FindChildren(prefix + "*", "", true, false).OfType<Node3D>();
    }

    /// <summary>按步行区统计在场群众与正在活动点上做事的人数（读群众节点的 wp_activity 元数据），并检查停在活动点上的人有没有叠在一起。</summary>
    private void ReportFrontierCrowd()
    {
        if (GetTree().Root.FindChild("Crowd", true, false) is not Node crowd) return;
        var perZone = new SortedDictionary<string, (int Total, int Busy)>(StringComparer.Ordinal);
        var stationary = new List<Node3D>();
        var zones = (_host.ShellCapabilities?.TryGet(CapabilityIds.Stage, out var instance) == true && instance is IWorldStage stage)
            ? stage.WalkZones.Select(z => z.Id.Replace('-', '_')).OrderByDescending(z => z.Length).ToList() : [];
        foreach (var child in crowd.GetChildren().OfType<Node3D>())
        {
            var name = child.Name.ToString();
            var zone = zones.FirstOrDefault(z => name.StartsWith("Crowd_" + z + "_", StringComparison.Ordinal)) ?? "unknown";
            var activity = child.GetMeta("wp_activity", "walk").AsString();
            var busy = activity != "walk" ? 1 : 0;
            if (busy == 1) stationary.Add(child);
            var (total, working) = perZone.GetValueOrDefault(zone);
            perZone[zone] = (total + 1, working + busy);
        }
        foreach (var (zone, (total, busy)) in perZone)
            GD.Print($"[smoke] crowd {zone}: {total} present, {busy} doing something");
        var stacked = new List<string>();
        for (var i = 0; i < stationary.Count; i++)
            for (var j = i + 1; j < stationary.Count; j++)
            {
                var offset = stationary[i].GlobalPosition - stationary[j].GlobalPosition;
                if (new Vector2(offset.X, offset.Z).Length() < 0.35f) stacked.Add($"{stationary[i].Name}+{stationary[j].Name}");
            }
        GD.Print($"[smoke] crowd stationary {stationary.Count}, stacked pairs {stacked.Count}");
        if (stacked.Count > 0) Fail("crowd members stacked on one spot: " + string.Join(", ", stacked.Take(6)));
    }
}
