/*
 * 核心职责：Smoke 的帧时间基准（--benchmark=<秒>）：全城与街区两段（--benchmark-frontier 再加苔庭与锚区两段），
 *          每段报告平均帧率、95/99 分位与最长帧、GPU 时间、绘制调用、显存，以及切换镜头后热身期的最长帧与管线编译增量（首用卡顿）。
 * 交互契约：--graphics=low|medium|high 先切画质档；环境变量 WP_BENCH_OFF 逐项关闭渲染特性做瓶颈诊断（在画质档之后套用）；
 *          全城视角平均低于 30 FPS 判为失败，其余只记录。
 * 约束与禁忌：只用于验证，不进入发布导出；基准前复位镜头偏航，保证每次看向同一方向；热身期不计入统计，只单独报告。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Diagnostics;
using System.Reflection;
using Godot;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Godot.Features.Sidebar;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Verification;

public sealed partial class Smoke
{
    private readonly List<double> _frameTimes = [];
    private readonly List<double> _gpuTimes = [];
    private string _benchmarkPhase = string.Empty;
    private double _phaseElapsed;
    private double _warmupWorstMs;
    private double _stutterMark;
    private double _backgroundMark;
    private long _allocatedMark;
    private readonly int[] _collectionMarks = new int[3];
    private readonly List<string> _spikes = [];
    private int _focusedFrames;
    private long _phaseStartedAt;
    private long _sampleStartedAt;
    private long _lastRenderedAt;
    private double _drawnMark;
    private double _lastDrawn;

    /// <summary>
    /// 先全城视角、后街区视角（可选再加两段外域）各采样 N 秒帧时间；统计排除切换镜头后 3.5 秒的热身期。
    /// 热身期正是镜头移到新区域、首次绘制新材质的时候：单独记下其中最长的一帧与本段新增的管线编译数，首用卡顿才看得见。
    /// </summary>
    private void RunBenchmark(double delta)
    {
        if (_host.ShellCapabilities?.TryGet(CapabilityIds.Camera, out var cameraInstance) != true || cameraInstance is not ICameraPort camera) return;
        if (_host.ShellCapabilities?.TryGet(CapabilityIds.Stage, out var stageInstance) != true || stageInstance is not IWorldStage stage) return;
        if (_benchmarkPhase.Length == 0)
        {
            _benchmarkPhase = "city";
            // 固定镜头朝向：登录页的环绕镜头会让偏航随加载时长漂移，导致街区视角每次看向不同方向（林地或海面），
            // 绘制量差三倍、帧率波动极大；先复位到默认俯视（偏航 −28°、俯仰 46°）再取景。
            camera.ResetView();
            if (OS.GetCmdlineUserArgs().Contains("--benchmark-foreground")) DisplayServer.WindowMoveToForeground();
            camera.FocusOn(new Vector3(0, 10, -20), 520f);
            // 先套画质档（会重设 SSAO、体积雾、辉光等），再关诊断项，否则诊断开关会被画质档覆盖。
            ApplyGraphicsArgument();
            ApplyBenchmarkToggles(stage);
            RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
            MarkPhase();
        }
        var now = Stopwatch.GetTimestamp();
        var elapsedMs = Stopwatch.GetElapsedTime(_lastRenderedAt, now).TotalMilliseconds;
        _phaseElapsed = Stopwatch.GetElapsedTime(_phaseStartedAt, now).TotalSeconds;
        if (_phaseElapsed <= 3.5)
        {
            _warmupWorstMs = Math.Max(_warmupWorstMs, elapsedMs);
            _lastRenderedAt = now;
        }
        else
        {
            var drawn = (double)Engine.GetFramesDrawn();
            if (_sampleStartedAt == 0)
            {
                _sampleStartedAt = now;
                _lastRenderedAt = now;
                _lastDrawn = _drawnMark = drawn;
                return;
            }
            if (drawn <= _lastDrawn)
            {
                if (_phaseElapsed >= _benchmarkSeconds + 3.5) { Fail("benchmark recorded no rendered frames"); Finish(); }
                return;
            }
            _lastDrawn = drawn;
            _lastRenderedAt = now;
            // 使用墙钟与实际绘制帧，不把引擎平滑/截断后的逻辑 delta 当作真实帧时间。
            delta = elapsedMs / 1000.0;
            // 尖峰（超过 60 毫秒的帧）记下发生时刻与同期的托管内存回收次数，用来区分 GC 停顿与渲染卡顿。
            if (delta * 1000.0 > 60.0 && _spikes.Count < 12) _spikes.Add($"{_phaseElapsed - 3.5:0.0}s:{delta * 1000.0:0}ms/gc{GC.CollectionCount(0) - _collectionMarks[0]}");
            _frameTimes.Add(delta * 1000.0);
            if (DisplayServer.WindowIsFocused()) _focusedFrames++;
            // GPU 帧时间（渲染服务器测得）：用来区分“显卡瓶颈”与“窗口被系统降频/抢占”。
            _gpuTimes.Add(RenderingServer.ViewportGetMeasuredRenderTimeGpu(GetViewport().GetViewportRid()));
        }
        if (_phaseElapsed < _benchmarkSeconds + 3.5) return;
        Report(_benchmarkPhase);
        _gpuTimes.Clear();
        _frameTimes.Clear();
        _phaseElapsed = 0;
        MarkPhase();
        if (_benchmarkPhase == "city")
        {
            _benchmarkPhase = "district";
            camera.FocusOn(stage.Sites["grayharbor"].Focus, 120f);
            return;
        }
        // 可选第三、四段：根庭苔庭（植被、水面、根厅与族人最密的外域领地）与泊星者锚区（甲板与建筑群）。
        if (_benchmarkPhase == "district" && OS.GetCmdlineUserArgs().Contains("--benchmark-frontier"))
        {
            _benchmarkPhase = "frontier-moss";
            camera.FocusOn(FrontierFocus(stage, "moss-court"), 160f);
            return;
        }
        if (_benchmarkPhase == "frontier-moss")
        {
            _benchmarkPhase = "frontier-anchor";
            camera.FocusOn(stage.Sites["anchor"].Focus, 200f);
            return;
        }
        Finish();
    }

    /// <summary>会造成卡顿的管线编译（建表面缓存时与绘制时）与后台特化编译的累计数（Godot 4.4+ 监视器）。</summary>
    private static double StutterPipelines() =>
        Performance.GetMonitor(Performance.Monitor.PipelineCompilationsSurface) + Performance.GetMonitor(Performance.Monitor.PipelineCompilationsDraw);

    private static double BackgroundPipelines() => Performance.GetMonitor(Performance.Monitor.PipelineCompilationsSpecialization);

    private void MarkPhase()
    {
        _warmupWorstMs = 0;
        _focusedFrames = 0;
        _phaseStartedAt = _lastRenderedAt = Stopwatch.GetTimestamp();
        _sampleStartedAt = 0;
        _lastDrawn = _drawnMark = Engine.GetFramesDrawn();
        _stutterMark = StutterPipelines();
        _backgroundMark = BackgroundPipelines();
        _allocatedMark = GC.GetTotalAllocatedBytes();
        for (var generation = 0; generation < 3; generation++) _collectionMarks[generation] = GC.CollectionCount(generation);
        _spikes.Clear();
    }

    private void ApplyGraphicsArgument()
    {
        var value = OS.GetCmdlineUserArgs().FirstOrDefault(a => a.StartsWith("--graphics=", StringComparison.Ordinal))?["--graphics=".Length..];
        if (value is null || !Enum.TryParse<WorldPrism.Player.Core.Ports.GraphicsQuality>(value, true, out var quality)) return;
        if (_host.ShellCapabilities?.TryGet(CapabilityIds.Preferences, out var instance) == true && instance is WorldPrism.Player.Core.Ports.IPreferencePort preferences)
        {
            _restorePreferences ??= preferences.Current;
            preferences.Update(preferences.Current with { Graphics = quality });
        }
        GD.Print("[benchmark] graphics=" + quality);
    }

    /// <summary>诊断用：WP_BENCH_OFF 以逗号列出要关闭的渲染特性，用于定位帧时间瓶颈。</summary>
    private static void ApplyBenchmarkToggles(IWorldStage stage)
    {
        var off = (System.Environment.GetEnvironmentVariable("WP_BENCH_OFF") ?? string.Empty).Split(',', StringSplitOptions.RemoveEmptyEntries);
        var environment = stage.Environment;
        foreach (var feature in off)
        {
            switch (feature)
            {
                case "volfog": environment.VolumetricFogEnabled = false; break;
                case "ssao": environment.SsaoEnabled = false; break;
                case "ssil": environment.SsilEnabled = false; break;
                case "ssr": environment.SsrEnabled = false; break;
                case "glow": environment.GlowEnabled = false; break;
                case "fog": environment.FogEnabled = false; break;
                case "shadows": stage.Sun.ShadowEnabled = false; break;
                case "particles":
                    foreach (var node in stage.Root.FindChildren("*", "GpuParticles3D", true, false)) ((GpuParticles3D)node).Visible = false;
                    break;
                case "lights":
                    foreach (var node in stage.Root.FindChildren("*", "OmniLight3D", true, false)) ((OmniLight3D)node).Visible = false;
                    break;
                case "scatter":
                    foreach (var node in stage.Root.FindChildren("*", "MultiMeshInstance3D", true, false)) ((MultiMeshInstance3D)node).Visible = false;
                    break;
                case "dof":
                    foreach (var node in stage.Root.GetTree().Root.FindChildren("*", "Camera3D", true, false)) ((Camera3D)node).Attributes = null;
                    break;
                case "msaa":
                    stage.Root.GetViewport().Msaa3D = Viewport.Msaa.Disabled;
                    break;
                case "ui":
                    foreach (var node in stage.Root.GetTree().Root.FindChildren("*", "CanvasLayer", true, false)) ((CanvasLayer)node).Visible = false;
                    break;
                case "glassblur":
                    foreach (var node in stage.Root.GetTree().Root.FindChildren("*", "PanelContainer", true, false)) ((PanelContainer)node).Material = null;
                    break;
                case "terrain":
                    foreach (var node in stage.Root.FindChildren("*terrain*", "MeshInstance3D", true, false)) ((MeshInstance3D)node).MaterialOverride = new StandardMaterial3D();
                    break;
                case "taa":
                    stage.Root.GetViewport().UseTaa = false;
                    break;
                case "characters":
                    foreach (var node in stage.Root.GetTree().Root.FindChildren("Character.*", "Node3D", true, false)) ((Node3D)node).Visible = false;
                    break;
                case "teams":
                    foreach (var node in stage.Root.GetTree().Root.FindChildren("Team.*", "Node3D", true, false)) ((Node3D)node).Visible = false;
                    break;
                case "structures":
                    foreach (var node in stage.Root.FindChildren("Structures", "Node3D", true, false)) ((Node3D)node).Visible = false;
                    break;
                case "lodbias":
                    // 诊断：建筑更早切到简化网格（LodBias < 1），对比远景三角形与 GPU 时间。
                    foreach (var node in stage.Root.FindChildren("Structures", "Node3D", true, false))
                        foreach (var geometry in ((Node3D)node).FindChildren("*", "GeometryInstance3D", true, false)) ((GeometryInstance3D)geometry).LodBias = 0.5f;
                    break;
                case "water":
                    foreach (var node in stage.Root.FindChildren("*water*", "MeshInstance3D", true, false)) ((MeshInstance3D)node).Visible = false;
                    break;
                case "crowd":
                    foreach (var node in stage.Root.GetTree().Root.FindChildren("Crowd_*", "", true, false)) ((Node3D)node).Visible = false;
                    break;
                case "conifers":
                    foreach (var node in stage.Root.FindChildren("*", "MultiMeshInstance3D", true, false))
                        if (((MultiMeshInstance3D)node).Multimesh?.Mesh?.ResourcePath.Contains("conifer") == true || node.Name.ToString().Contains("conifer"))
                            ((MultiMeshInstance3D)node).Visible = false;
                    break;
            }
        }
        GD.Print("[benchmark] disabled: " + string.Join(",", off));
    }

    /// <summary>在真实侧栏上重放十次只推进时钟的更新：计量原生控件重建、主线程耗时与分配，不包含 GPU 帧时。</summary>
    private async void CheckSidebarRefresh()
    {
        if (Session() is not { } session || _host.SessionCapabilities?.TryGet(CapabilityIds.Sidebar, out var instance) != true
            || instance is not SidebarProvider provider || _host.FindChild("SidebarContent", true, false) is not VBoxContainer content)
        {
            Fail("sidebar refresh: provider or content missing");
            Finish();
            return;
        }
        var update = typeof(SidebarProvider).GetMethod("OnProjection", BindingFlags.Instance | BindingFlags.NonPublic)!
            .CreateDelegate<Action<ProjectionState>>(provider);
        var keys = new[] { "people", "sites", "tasks", "agreements", "notebook", "inbox" };
        foreach (var key in keys)
        {
            if (session.Projection.Current is not { } state || _host.FindChild("Tab_sidebar_" + key, true, false) is not Button tab)
            {
                Fail("sidebar refresh: tab missing " + key);
                continue;
            }
            tab.EmitSignal(BaseButton.SignalName.Pressed);
            // 回放后台可能已推进，而主线程通知尚在队列里；先对齐基线，测量区间内才能保证唯一变化是时钟。
            update(state);
            var clock = state.Projection.Clock;
            var textBefore = content.FindChildren("*", "Label", true, false).OfType<Label>().Select(label => label.Text).ToArray();
            var rebuilt = 0;
            var allocated = GC.GetAllocatedBytesForCurrentThread();
            var started = Stopwatch.GetTimestamp();
            for (var step = 1; step <= 10; step++)
            {
                var first = content.GetChild(0).GetInstanceId();
                update(state with
                {
                    StreamSeq = state.StreamSeq + step,
                    ProjectionVersion = state.ProjectionVersion + step,
                    Projection = state.Projection with
                    {
                        Clock = clock with { WorldTick = clock.WorldTick + step, Day = clock.Day + ((clock.Hour + step) / 24),
                            Hour = (clock.Hour + step) % 24 },
                    },
                });
                if (content.GetChild(0).GetInstanceId() != first) rebuilt++;
            }
            var elapsed = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
            var bytes = GC.GetAllocatedBytesForCurrentThread() - allocated;
            var changed = !textBefore.SequenceEqual(content.FindChildren("*", "Label", true, false).OfType<Label>().Select(label => label.Text));
            GD.Print($"[sidebar-refresh] tab={key} updates=10 rebuilt={rebuilt} avgUpdateMs={elapsed / 10:0.000} allocatedKiB={bytes / 1024.0:0.0} timeTextChanged={changed}");
            var projection = state.Projection;
            var timed = key switch
            {
                "people" => projection.Characters.Any(c => c.Injured && c.InjuredUntilTick is not null),
                "tasks" => projection.Tasks.Any(t => t.Kind == Core.Protocol.TaskKind.Own && t.NominalCompletionTick is not null),
                "agreements" => projection.Agreements.Any(a => a.Status == Core.Protocol.AgreementStatus.Proposed),
                "inbox" => projection.Inbox.Count > 0,
                _ => false,
            };
            if (OS.GetCmdlineUserArgs().Contains("--assert-refresh"))
            {
                if (rebuilt != 0) Fail("sidebar tab rebuilt for a clock-only update: " + key);
                if (timed && !changed) Fail("sidebar time labels did not advance: " + key);
                var selected = _host.FindChild("TabRail", true, false)?.FindChildren("*", "Button", true, false).OfType<Button>().Where(button => button.ButtonPressed).ToList();
                if (selected is not { Count: 1 } || selected[0] != tab) Fail("sidebar has more than one active tab: " + key);
            }
            update(state);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        Finish();
    }

    private void Report(string phase)
    {
        if (_frameTimes.Count == 0) { Fail("benchmark recorded no rendered frames"); return; }
        var sorted = _frameTimes.OrderBy(t => t).ToList();
        var seconds = Stopwatch.GetElapsedTime(_sampleStartedAt).TotalSeconds;
        var renderedFrames = Engine.GetFramesDrawn() - _drawnMark;
        var average = seconds * 1000.0 / Math.Max(1, renderedFrames);
        double Percentile(double q) => sorted[(int)Math.Clamp(Math.Ceiling(sorted.Count * q) - 1, 0, sorted.Count - 1)];
        var p95 = Percentile(0.95);
        var info = RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame);
        var primitives = RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalPrimitivesInFrame);
        var vram = RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.VideoMemUsed) / (1024.0 * 1024.0);
        GD.Print($"[benchmark] view={phase} frames={renderedFrames:0} avgFps={1000.0 / average:0.0} avgMs={average:0.00} p95Ms={p95:0.00} drawCalls={info} primitives={primitives} vramMiB={vram:0} gpuMs={(_gpuTimes.Count > 0 ? _gpuTimes.Average() : 0):0.00} p99Ms={Percentile(0.99):0.00} maxMs={sorted[^1]:0.00} warmupWorstMs={_warmupWorstMs:0.0} pipelines={StutterPipelines() - _stutterMark:0} specializations={BackgroundPipelines() - _backgroundMark:0} focused={DisplayServer.WindowIsFocused()} focusedRatio={_focusedFrames / (double)sorted.Count:0.000} gpu={RenderingServer.GetVideoAdapterName()} size={GetViewport().GetVisibleRect().Size}");
        GD.Print($"[benchmark] view={phase} managedAllocMiB={(GC.GetTotalAllocatedBytes() - _allocatedMark) / (1024.0 * 1024.0):0.0} " +
                 $"gc={GC.CollectionCount(0) - _collectionMarks[0]}/{GC.CollectionCount(1) - _collectionMarks[1]}/{GC.CollectionCount(2) - _collectionMarks[2]} spikes={string.Join(" ", _spikes)}");
        if (_focusedFrames < sorted.Count * 0.95) Fail("benchmark foreground coverage below 95%: " + phase);
        if (_gpuTimes.Count > 0 && _gpuTimes.Average() > average * 1.15)
            Fail("benchmark rendered-frame and GPU timing disagree: " + phase);
        // 验收门槛针对全城代表视角；街区视角的 60 FPS 目标面向高配机器，这里只记录。
        if (phase == "city" && 1000.0 / average < 30.0) Fail("city view average below 30 FPS");
    }
}
