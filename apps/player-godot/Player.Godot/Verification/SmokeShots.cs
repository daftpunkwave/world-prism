/*
 * 核心职责：Smoke 的评审镜头队列：常规巡览（世界、城区、地点、地标、布景、行人与人物近景）、--interact 交互截图、
 *          --hd 高精度建筑近景、--weather-tour 六种天气、--light 光照机位，以及 --buildings 规划摆放画廊。
 * 交互契约：由 Smoke._Process 在首个有效快照后调用 QueueShots；每个镜头为（名称、布置动作、等待帧数），由 RunShots 逐个执行并截图；
 *          --ui 交给 SmokeUi.cs，--frontier 交给 SmokeFrontier.cs；--character=<agentId> 单独评审一个角色的引擎内近景。
 * 约束与禁忌：只用于评审，不进入发布导出；只经能力端口移动镜头、打开界面与做规划预览，不改投影与服务端状态。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Verification;

public sealed partial class Smoke
{
    private void QueueShots(List<string> nodes)
    {
        if (_host.ShellCapabilities?.TryGet(CapabilityIds.Camera, out var cameraInstance) != true || cameraInstance is not ICameraPort camera) return;
        if (_host.ShellCapabilities?.TryGet(CapabilityIds.Stage, out var stageInstance) != true || stageInstance is not IWorldStage stage) return;
        if (_ui)
        {
            QueueUiShots(camera, stage);
            return;
        }
        var character = OS.GetCmdlineUserArgs().FirstOrDefault(a => a.StartsWith("--character=", StringComparison.Ordinal))?["--character=".Length..];
        if (TryQueueCharacterShots(camera, stage, character)) return;
        if (TryQueueRequestedShots(camera, stage)) return;
        QueueDefaultShots(camera, stage, nodes);
    }

    private bool TryQueueCharacterShots(ICameraPort camera, IWorldStage stage, string? character)
    {
        if (character is null) return false;
        void ReviewCharacter(bool rear)
        {
            if (_host.SessionCapabilities?.TryGet(CapabilityIds.ScenePresentation, out var instance) != true || instance is not IScenePresentation scene
                || scene.ActorPosition(new SelectionTarget(SelectionKind.Character, character)) is not { } position)
            {
                Fail("character review: actor missing " + character);
                return;
            }
            var pick = _host.FindChildren("Pick", "StaticBody3D", true, false).OfType<StaticBody3D>()
                .FirstOrDefault(node => node.HasMeta(PickMeta.AgentId) && node.GetMeta(PickMeta.AgentId).AsString() == character);
            if (pick?.GetParent() is not Node3D actor) { Fail("character review: pick root missing"); return; }
            foreach (var layer in stage.Root.GetTree().Root.FindChildren("*", "CanvasLayer", true, false)) ((CanvasLayer)layer).Visible = false;
            // 玩家镜头有 28 米缩放下限：评审模式暂时停掉轨道驱动，直接给相机近景机位，不改变正式镜头约束。
            camera.Camera.GetParent().SetProcess(false);
            camera.Camera.Attributes = null;
            camera.Camera.HOffset = 0;
            camera.Camera.VOffset = 0;
            var basis = actor.GlobalTransform.Basis;
            var target = position + (Vector3.Up * 1.15f);
            camera.Camera.GlobalPosition = target + (basis.X * (rear ? 2.6f : -2.6f)) + basis.Z * (rear ? -4.2f : 4.2f) + Vector3.Up * 1.1f;
            camera.Camera.LookAt(target, Vector3.Up);
        }
        _shots.Enqueue(("C-" + character + "-front", () => ReviewCharacter(false), 120));
        _shots.Enqueue(("C-" + character + "-back", () => ReviewCharacter(true), 100));
        return true;
    }

    private bool TryQueueRequestedShots(ICameraPort camera, IWorldStage stage)
    {
        var arguments = OS.GetCmdlineUserArgs();
        if (arguments.Contains("--buildings"))
        {
            QueueBuildingGallery(camera, stage);
            return true;
        }
        if (arguments.Contains("--frontier"))
        {
            QueueFrontierShots(camera, stage);
            return true;
        }
        if (arguments.Contains("--hd"))
        {
            QueueHighDefinitionShots(camera, stage);
            return true;
        }
        if (arguments.Contains("--weather-tour"))
        {
            QueueWeatherTour(camera);
            return true;
        }
        if (arguments.Contains("--light"))
        {
            QueueLightTour(camera, stage);
            return true;
        }
        return false;
    }

    private void QueueHighDefinitionShots(ICameraPort camera, IWorldStage stage)
    {
        // 高精度建筑评审：按城区占地记录找到每类重建建筑的第一座，近景各拍一张（含地标）。
        string[] assets =
        [
            "relay-furnace", "council-hall", "clinic", "canteen", "radio-station", "heat-station", "embassy", "workshop", "greenhouse",
            "warehouse", "pump-house", "watchtower", "archive", "bld.housing-a.t1", "bld.housing-b.t2",
        ];
        foreach (var key in assets)
        {
            _shots.Enqueue(($"HD-{key.Replace("bld.", string.Empty)}", () =>
            {
                // 评审近景不需要界面：隐藏全部画布层（侧栏的遮挡边距也随之不再把焦点挤偏）。
                foreach (var node in stage.Root.GetTree().Root.FindChildren("*", "CanvasLayer", true, false)) ((CanvasLayer)node).Visible = false;
                camera.SetObstruction("sidebar", Side.Right, 0);
                camera.SetObstruction("hud", Side.Top, 0);
                camera.SetObstruction("dialogue", Side.Bottom, 0);
                var footprint = stage.City?.Footprints.FirstOrDefault(f => f.Asset.Contains(key, StringComparison.Ordinal));
                var center = footprint is null ? Vector3.Zero : new Vector3(footprint.Center.X, 0, footprint.Center.Y);
                var reach = footprint is null ? 30f : Math.Max(footprint.Size.X, footprint.Size.Y);
                var lift = 4f;
                if (key == "relay-furnace") (reach, lift) = (30f, 16f);
                if (key is "council-hall" or "radio-station") lift = 9f;
                // GroundHeight 会打到建筑碰撞盒（屋顶）：取占地外侧一点的地面高度。
                center.Y = stage.GroundHeight(center + new Vector3((reach * 0.5f) + 3f, 0, (reach * 0.5f) + 3f)) + lift;
                camera.FocusOn(center, Math.Clamp(reach * 2.6f, 28f, 90f));
                GD.Print($"[smoke] hd {key}: {footprint?.Asset ?? "none"} at {center}");
            }, 150));
        }
        _shots.Enqueue(("HD-0-core", () => camera.FocusOn(stage.City?.Center ?? Vector3.Zero, 160f), 120));
    }

    private void QueueWeatherTour(ICameraPort camera)
    {
        // 天气评审：六种天气各拍全城与街区两个机位（固定天气，等平滑过渡完成后再拍）。
        foreach (var kind in Enum.GetValues<WeatherKind>())
        {
            var name = WorldPrism.Player.Godot.Features.Shared.ProjectionText.Kebab(kind);
            _shots.Enqueue(($"W-{name}-city", () =>
            {
                WeatherPort()?.Force(kind);
                camera.FocusOn(new Vector3(0, 10, -20), 420f);
            }, 260));
            _shots.Enqueue(($"W-{name}-street", () => camera.FocusOn(new Vector3(-40, 9, -70), 90f), 170));
        }
    }

    private void QueueLightTour(ICameraPort camera, IWorldStage stage)
    {
        // 光照评审：同一组机位，按 --hour 固定时段，便于比较。
        var tag = OS.GetCmdlineUserArgs().FirstOrDefault(a => a.StartsWith("--hour=", StringComparison.Ordinal))?["--hour=".Length..] ?? "live";
        _shots.Enqueue(($"L-{tag}-city", () => camera.FocusOn(new Vector3(0, 10, -20), 420f), 200));
        _shots.Enqueue(($"L-{tag}-district", () => camera.FocusOn(new Vector3(-40, 9, -70), 120f), 150));
        _shots.Enqueue(($"L-{tag}-orchard", () => camera.FocusOn(stage.Sites["orchard"].Focus, 200f), 150));
        _shots.Enqueue(($"L-{tag}-wide", () => camera.FocusOn(new Vector3(-300, 20, -200), 1100f), 180));
        // 地表复核：南岸沙丘与旧堤、西岭脚下的碎石坡、北部冻原草甸（Blender (x, y) → Godot (x, −y)）。
        _shots.Enqueue(($"L-{tag}-coast", () => camera.FocusOn(new Vector3(-120, 6, 930), 260f), 160));
        _shots.Enqueue(($"L-{tag}-scree", () => camera.FocusOn(new Vector3(-820, 113, -300), 240f), 160));
        _shots.Enqueue(($"L-{tag}-tundra", () => camera.FocusOn(new Vector3(300, 14, -620), 300f), 160));
    }

    private void QueueDefaultShots(ICameraPort camera, IWorldStage stage, List<string> nodes)
    {
        _shots.Enqueue(("00-world-map", () => camera.FocusOn(new Vector3(0, 10, -80), 2100f), 220));
        _shots.Enqueue(("01-city-overview", () => camera.FocusOn(new Vector3(0, 10, -20), 520f), 150));
        _shots.Enqueue(("02-grayharbor", () => camera.FocusOn(stage.Sites["grayharbor"].Focus, 170f), 150));
        _shots.Enqueue(("03-grayharbor-street", () => camera.FocusOn(stage.Sites["grayharbor"].Focus + new Vector3(-8, 0, -24), 70f), 150));
        foreach (var node in nodes.Where(n => n != "grayharbor"))
            _shots.Enqueue(($"04-{node}", () => camera.FocusOn(stage.Sites[node].Focus, stage.Sites[node].HitRadius * 2.4f), 140));
        foreach (var landmark in stage.Landmarks)
            _shots.Enqueue(($"06-{landmark.Id}", () => camera.FocusOn(landmark.Focus, Mathf.Min(landmark.Radius * 1.05f, 120f)), 150));
        // 布景复核：城区肌理与郊外设定景观（Blender 坐标 (x, y) → Godot (x, -y)）。
        foreach (var (id, x, z, distance) in new[] { ("city-fabric", 150f, -150f, 170f), ("harbor", 110f, 905f, 230f), ("battlefield", -230f, 610f, 170f),
                     ("substation", -410f, 170f, 150f), ("farmland", -250f, -330f, 170f), ("tank-farm", 470f, 200f, 150f) })
            _shots.Enqueue(($"08-{id}", () => camera.FocusOn(new Vector3(x, stage.GroundHeight(new Vector3(x, 0, z)) + 4f, z), distance), 160));
        // 行人近景：对准城区第一名行人当前位置（若存在），否则对准内环街道。
        _shots.Enqueue(("07-street-crowd", () =>
        {
            var walker = GetTree().Root.FindChildren("Crowd_grayharbor_*", "", true, false).OfType<Node3D>()
                .OrderBy(n => n.GlobalPosition.DistanceTo(new Vector3(0, 0, 60))).FirstOrDefault();
            var target = walker?.GlobalPosition ?? new Vector3(82f, stage.GroundHeight(new Vector3(82f, 0, 0)), 0);
            GD.Print($"[smoke] crowd sample {walker?.Name} at {target}");
            camera.FocusOn(target + new Vector3(0, 1.5f, 0), 26f);
        }, 70));
        if (_interact)
        {
            // 与玩家点击人物等价：经选择端口选中并打开对话，再选“地点”和“协议”页签，截取对应界面。
            _shots.Enqueue(("06-dialogue", () =>
            {
                if (_host.SessionCapabilities?.TryGet(CapabilityIds.Selection, out var selectionInstance) == true && selectionInstance is ISelectionPort selection)
                {
                    selection.Select(new SelectionTarget(SelectionKind.Character, "human-independent"));
                    selection.OpenConversation("human-independent");
                }
            }, 200));
            _shots.Enqueue(("07-site-pass", () =>
            {
                if (_host.SessionCapabilities?.TryGet(CapabilityIds.Selection, out var selectionInstance) == true && selectionInstance is ISelectionPort selection)
                {
                    selection.OpenConversation(null);
                    selection.Select(new SelectionTarget(SelectionKind.Node, "pass"));
                    camera.FocusOn(stage.Sites["pass"].Focus, stage.Sites["pass"].HitRadius * 2.2f);
                }
            }, 180));
            _shots.Enqueue(("08-dispatch", () =>
            {
                if (_host.SessionCapabilities?.TryGet(CapabilityIds.Actions, out var actionsInstance) == true && actionsInstance is IActionLauncher actions)
                    actions.OpenDispatch(null, "archive");
            }, 90));
            _shots.Enqueue(("09-agreement", () =>
            {
                if (_host.SessionCapabilities?.TryGet(CapabilityIds.Actions, out var actionsInstance) == true && actionsInstance is IActionLauncher actions)
                    actions.OpenAgreement("species-flora");
            }, 90));
            return;
        }
        _shots.Enqueue(("05-characters", () =>
        {
            if (Session()?.Projection.Current?.Projection.Characters.FirstOrDefault(c => c.AgentId == "npc-wenzhao") is not null
                && _host.SessionCapabilities?.TryGet(CapabilityIds.ScenePresentation, out var presentation) == true
                && presentation is IScenePresentation scene
                && scene.ActorPosition(new SelectionTarget(SelectionKind.Character, "npc-wenzhao")) is { } position)
                camera.FocusOn(position + new Vector3(0, 1.2f, 0), 30f);
        }, 160));
    }

    /// <summary>
    /// 建筑评审（--buildings）：在规划模式里把本轮新增的 15 类建筑沿边环三块空公地的中线依次摆下（经真实的摆放求解与校验），
    /// 每块地拍一张近景、最后拍一张全景；某类放不下时记入日志（不判失败）。
    /// </summary>
    private void QueueBuildingGallery(ICameraPort camera, IWorldStage stage)
    {
        string[][] groups =
        [
            ["shelter", "quarantine", "market", "memorial", "garage"],
            ["plaza", "relay-annex", "training-ground", "windbreak", "hunting-hut"],
            ["prefab-plant", "quarry", "mine", "salvage-yard", "water-station"],
        ];
        string[] plots = ["plot-edge-0", "plot-edge-2", "plot-edge-3"];
        ICityPlanningUi? Planning() => _host.SessionCapabilities?.TryGet(CapabilityIds.CityPlanning, out var instance) == true ? instance as ICityPlanningUi : null;
        for (var g = 0; g < groups.Length; g++)
        {
            var group = groups[g];
            var plotId = plots[g];
            _shots.Enqueue(($"B-{g + 1}", () =>
            {
                if (Planning() is not { } planning || stage.City is not { } city) return;
                var plot = city.Plots.First(p => p.Id == plotId);
                planning.SetActive(true);
                var placed = new List<string>();
                // 每座：先选类型并把光标移到它的位置，等两帧让预览求解，再放下（选型、移光标与放下不能在同一帧）。
                for (var i = 0; i < group.Length; i++)
                {
                    var id = group[i];
                    var point = plot.PointAt((i + 0.5f) / group.Length, 0.5f);
                    GetTree().CreateTimer((0.3 * i) + 0.05).Timeout += () =>
                    {
                        planning.ChooseBuilding(id);
                        planning.SetCursorOverride(point);
                    };
                    GetTree().CreateTimer((0.3 * i) + 0.25).Timeout += () =>
                    {
                        if (planning.ConfirmPlacement()) placed.Add(id);
                        else GD.Print($"[smoke] gallery could not place {id} in {plotId}");
                    };
                }
                GetTree().CreateTimer((0.3 * group.Length) + 0.1).Timeout += () =>
                {
                    planning.ChooseBuilding(null);
                    planning.SetCursorOverride(null);
                    GD.Print($"[smoke] gallery {plotId}: placed {placed.Count}/{group.Length} ({string.Join(",", placed)})");
                    // 退出规划（全息标记随之隐藏），在每座规划标记的位置上摆真实材质的模型，便于评审造型与材质。
                    var markers = _host.FindChildren("Planned_*", "Node3D", true, false).OfType<Node3D>().ToList();
                    planning.SetActive(false);
                    var showcase = new Node3D { Name = "Showcase_" + plotId };
                    stage.Root.AddChild(showcase);
                    for (var i = 0; i < Math.Min(markers.Count, placed.Count); i++)
                    {
                        var marker = markers[markers.Count - placed.Count + i];
                        var model = stage.InstantiateAsset($"buildings/{placed[i]}/bld.{placed[i]}.t1.lod0.glb");
                        if (model is null) continue;
                        showcase.AddChild(model);
                        model.GlobalTransform = marker.GlobalTransform;
                    }
                };
                camera.FocusOn(plot.PointAt(0.5f, 0.5f) + new Vector3(0, 6, 0), 115f);
            }, 220));
        }
        // 真实材质近景：每块地分左右两半各一张（镜头距离 70 米），看清造型、材质与比例。
        for (var g = 0; g < plots.Length; g++)
        {
            var plotId = plots[g];
            foreach (var (half, t) in new[] { ("a", 0.27f), ("b", 0.73f) })
            {
                _shots.Enqueue(($"B-{g + 1}{half}-model", () =>
                {
                    if (stage.City?.Plots.FirstOrDefault(p => p.Id == plotId) is not { } plot) return;
                    camera.FocusOn(plot.PointAt(t, 0.5f) + new Vector3(0, 4, 0), 70f);
                }, 110));
            }
        }
        _shots.Enqueue(("B-0-overview", () => camera.FocusOn(stage.City?.Center ?? Vector3.Zero, 420f), 120));
    }
}
