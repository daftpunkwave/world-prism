/*
 * 核心职责：Godot 集成验证场景——实例化玩家宿主，进入离线回放或实时会话，等待装配与首个有效快照，核对必需能力、舞台与人物，
 *          可选地按镜头脚本截图（SmokeShots/SmokeUi/SmokeFrontier.cs）或跑帧时间基准（SmokeBenchmark.cs），以退出码报告结果；
 *          运行期经 SmokeLog 收集引擎、脚本（含 C# 回调异常）与着色器错误，有错即判失败。
 * 交互契约：用户参数 --mode=replay|live、--server=、--frames=、--shots=<目录>、--interact、--ui、--text-scale=1.15|1.3、--hour=、--weather=、
 *          --benchmark=<秒>、--benchmark-frontier、--benchmark-foreground、--character=<agentId>、--graphics=low|medium|high、--buildings、--hd、--frontier、--weather-tour、--light、
 *          --sidebar-refresh（实测六个页签的时钟更新成本，--assert-refresh 校验静态页签不重建）；--shaders（不进会话，只编译 res://Assets 下全部着色器，可 --headless）；实时会话的令牌只从环境变量 WP_PLAYER_TOKEN 读取。
 *          成功退出 0；装配失败、超时、断言失败或运行期记录到错误时退出非零并打印原因。
 * 约束与禁忌：只用于验证与评审，不进入发布导出；不记录令牌；截图只写到指定目录。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Verification;

public sealed partial class Smoke : Node
{
    private readonly List<string> _failures = [];
    private PlayerHost _host = null!;
    private int _frame;
    private int _maxFrames = 2400;
    private string? _shotsDirectory;
    private SessionMode _mode = SessionMode.Replay;
    private bool _sessionStarted;
    private bool _projectionSeen;
    private int _projectionFrame = -1;
    private readonly Queue<(string Name, Action Setup, int Wait)> _shots = new();
    private int _shotCountdown = -1;
    private ulong _shotReadyAt;
    private string? _pendingShot;
    private bool _interact;
    private double _benchmarkSeconds;
    private bool _ui;
    private bool _startShot;
    private int _sessionStartFrame = -1;
    private int _loginCountdown = -1;
    private string _server = string.Empty;
    private readonly SmokeLog _log = new();
    private bool _finished;
    private ulong _holdUntil;

    public override void _Ready()
    {
        // 先挂错误收集器：装配期的资源缺失与着色器错误也要算进结果。
        OS.AddLogger(_log);
        var args = OS.GetCmdlineUserArgs();
        if (args.Contains("--composition"))
        {
            SetProcess(false);
            CallDeferred(nameof(CheckComposition));
            return;
        }
        if (args.Contains("--shaders"))
        {
            SetProcess(false);
            CallDeferred(nameof(CompileShaders));
            return;
        }
        string Arg(string name, string fallback) => args.FirstOrDefault(a => a.StartsWith(name + "=", StringComparison.Ordinal))?[(name.Length + 1)..] ?? fallback;
        _mode = Arg("--mode", "replay") == "live" ? SessionMode.Live : SessionMode.Replay;
        _maxFrames = int.Parse(Arg("--frames", "2400"));
        _holdUntil = Time.GetTicksMsec() + (ulong)(double.Parse(Arg("--hold", "0"), System.Globalization.CultureInfo.InvariantCulture) * 1000);
        _shotsDirectory = Arg("--shots", string.Empty) is { Length: > 0 } dir ? dir : null;
        // 截图目录不存在时先建好（否则每张截图都会报“无法保存 PNG”，被错误闸门判失败）。
        if (_shotsDirectory is not null) System.IO.Directory.CreateDirectory(_shotsDirectory);
        _interact = args.Contains("--interact");
        _ui = args.Contains("--ui");
        if (_ui && _shotsDirectory is null)
        {
            Fail("UI validation requires a screenshot directory");
            return;
        }
        _benchmarkSeconds = double.Parse(Arg("--benchmark", "0"), System.Globalization.CultureInfo.InvariantCulture);
        _host = GD.Load<PackedScene>("res://Host/PlayerHost.tscn").Instantiate<PlayerHost>();
        AddChild(_host);
        _host.SessionStarted += () => _sessionStarted = true;
        _host.AssemblyFailed += message => Fail("assembly failed: " + message);
        _server = Arg("--server", _host.DefaultServerAddress);
        // 界面评审模式先截登录页，再进入会话。
        if (_ui && _shotsDirectory is not null) _loginCountdown = 150;
        else CallDeferred(nameof(Begin), _server);
    }

    private WorldPrism.Player.Core.Ports.PlayerPreferences? _restorePreferences;

    /// <summary>--text-scale=1.15|1.3：评审大字号版面；结束时恢复原偏好，不改动本机设置。</summary>
    private void ApplyTextScaleArgument()
    {
        var value = OS.GetCmdlineUserArgs().FirstOrDefault(a => a.StartsWith("--text-scale=", StringComparison.Ordinal))?["--text-scale=".Length..];
        if (value is null || !double.TryParse(value, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var scale)) return;
        if (_host.ShellCapabilities?.TryGet(CapabilityIds.Preferences, out var instance) != true || instance is not WorldPrism.Player.Core.Ports.IPreferencePort preferences) return;
        _restorePreferences = preferences.Current;
        preferences.Update(preferences.Current with { TextScale = scale });
        GD.Print("[smoke] text scale " + scale);
    }

    /// <summary>--hour=7.5：评审光照时把画面固定在某个小时（经场景树找到呈现时钟，只改光照）。</summary>
    private void ApplyHourArgument()
    {
        var value = OS.GetCmdlineUserArgs().FirstOrDefault(a => a.StartsWith("--hour=", StringComparison.Ordinal))?["--hour=".Length..];
        if (value is null || !float.TryParse(value, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var hour)) return;
        if (GetTree().Root.FindChild("PresenterClock", true, false) is WorldPrism.Player.Godot.Features.World.PresenterClock clock)
        {
            clock.HourOverride = hour;
            GD.Print("[smoke] hour override " + hour);
        }
    }

    /// <summary>--weather=blizzard：固定天气（经会话能力找到天气端口）；--weather-tour 时由镜位逐个切换。</summary>
    private void ApplyWeatherArgument()
    {
        var value = OS.GetCmdlineUserArgs().FirstOrDefault(a => a.StartsWith("--weather=", StringComparison.Ordinal))?["--weather=".Length..];
        if (value is null || WeatherPort() is not { } weather) return;
        var kind = Enum.GetValues<WeatherKind>().FirstOrDefault(k => WorldPrism.Player.Godot.Features.Shared.ProjectionText.Kebab(k) == value);
        weather.Force(kind);
        GD.Print("[smoke] weather forced " + kind);
    }

    private IWeatherPort? WeatherPort() =>
        _host.SessionCapabilities?.TryGet(CapabilityIds.Weather, out var instance) == true ? instance as IWeatherPort : null;

    private void Begin(string server)
    {
        ApplyTextScaleArgument();
        var token = System.Environment.GetEnvironmentVariable("WP_PLAYER_TOKEN");
        if (_mode == SessionMode.Live && string.IsNullOrEmpty(token))
        {
            Fail("WP_PLAYER_TOKEN is required for live mode");
            return;
        }
        _host.BeginSession(new SessionRequest(_mode, token, server));
    }

    public override void _Process(double delta)
    {
        _frame++;
        if (_failures.Count > 0)
        {
            Finish();
            return;
        }
        if (_loginCountdown > 0 && --_loginCountdown == 0)
        {
            Save("00-login");
            Begin(_server);
        }
        if (_sessionStarted && _sessionStartFrame < 0) _sessionStartFrame = _frame;
        // 实时会话且战役为空：截开局界面，再以服务端给出的第一个开放席位开局，之后继续常规界面评审。
        if (_ui && _shotsDirectory is not null && !_startShot && _sessionStartFrame >= 0 && _frame > _sessionStartFrame + 180
            && Session() is { } live && live.Session.Campaign is { Campaign: null, Starts.Count: > 0 } campaign)
        {
            _startShot = true;
            Save("u00-start");
            _ = live.Session.StartCampaignAsync(campaign.Starts[0].FactionId, System.Threading.CancellationToken.None);
        }
        // 界面评审要等战役存在（实时会话可能先停在开局界面）。
        if (_sessionStarted && !_projectionSeen && Session() is { } services && services.Projection.Current is { } state
            && (!_ui || _mode == SessionMode.Replay || state.Projection.Campaign is not null))
        {
            _projectionSeen = true;
            _projectionFrame = _frame;
            GD.Print($"[smoke] first projection branch={state.BranchId} tick={state.Projection.Clock.WorldTick} characters={state.Projection.Characters.Count}");
            CheckCapabilities();
            ApplyHourArgument();
            ApplyWeatherArgument();
            if (OS.GetCmdlineUserArgs().Contains("--sidebar-refresh"))
            {
                SetProcess(false);
                CallDeferred(nameof(CheckSidebarRefresh));
                return;
            }
            if (_shotsDirectory is not null) QueueShots(state.Projection.Map.Nodes.Select(n => n.NodeId).ToList());
        }
        RunShots();
        if (_benchmarkSeconds > 0 && _projectionSeen && _frame > _projectionFrame + 120)
        {
            RunBenchmark(delta);
            return;
        }
        var settled = _projectionSeen && _frame > _projectionFrame + 240 && _shots.Count == 0 && _pendingShot is null;
        if ((settled && Time.GetTicksMsec() >= _holdUntil) || _frame >= _maxFrames)
        {
            if (!_projectionSeen) Fail("no projection within frame budget");
            else if (!settled || Time.GetTicksMsec() < _holdUntil) Fail("validation did not settle within frame budget");
            Finish();
        }
    }

    private ISessionServices? Session() =>
        _host.SessionCapabilities?.TryGet(CapabilityIds.Session, out var instance) == true ? instance as ISessionServices : null;

    private void CheckCapabilities()
    {
        var required = new[] { CapabilityIds.Session, CapabilityIds.Selection, CapabilityIds.ScenePresentation, CapabilityIds.Picking,
            CapabilityIds.Hud, CapabilityIds.Sidebar, CapabilityIds.Dialogue, CapabilityIds.Actions };
        foreach (var capability in required)
            if (_host.SessionCapabilities?.Contains(capability) != true) Fail("missing capability " + capability);
        if (_host.ShellCapabilities?.TryGet(CapabilityIds.Stage, out var stage) != true || stage is not IWorldStage world || world.Sites.Count != 6)
            Fail("stage does not expose six sites");
    }

    private void Save(string name)
    {
        if (_ui) CheckModalBounds();
        var image = GetViewport().GetTexture().GetImage();
        var path = System.IO.Path.Combine(_shotsDirectory!, name + ".png");
        image.SavePng(path);
        GD.Print("[smoke] screenshot " + path);
    }

    private void RunShots()
    {
        if (_pendingShot is not null)
        {
            if (_shotReadyAt > 0)
            {
                if (Time.GetTicksMsec() < _shotReadyAt) return;
                _shotReadyAt = 0;
            }
            else if (--_shotCountdown > 0) return;
            Save(_pendingShot);
            _pendingShot = null;
            return;
        }
        if (_shots.Count == 0 || !_projectionSeen || _frame < _projectionFrame + 90) return;
        var (name, setup, wait) = _shots.Dequeue();
        setup();
        _pendingShot = name;
        _shotCountdown = wait;
        _shotReadyAt = wait < 0 ? Time.GetTicksMsec() + (ulong)(-wait) : 0;
    }

    private void Fail(string message)
    {
        _failures.Add(message);
        GD.PrintErr("[smoke] FAIL " + message);
    }

    /// <summary>--shaders：加载并强制编译 res://Assets 下全部 .gdshader（load 是惰性的，取一次参数列表才真正编译），错误经 SmokeLog 判失败。</summary>
    private void CompileShaders()
    {
        var paths = new List<string>();
        void Walk(string directory)
        {
            foreach (var file in DirAccess.GetFilesAt(directory))
                if (file.GetExtension() == "gdshader") paths.Add(directory.PathJoin(file));
            foreach (var sub in DirAccess.GetDirectoriesAt(directory))
                if (!sub.StartsWith('.')) Walk(directory.PathJoin(sub));
        }
        Walk("res://Assets");
        foreach (var path in paths)
        {
            if (GD.Load<Shader>(path) is not { } shader)
            {
                Fail("shader not loadable " + path);
                continue;
            }
            // 引擎报的着色器错误不带文件名：按编译前后错误数的变化把它记到具体文件上。
            var before = _log.Total;
            var uniforms = shader.GetShaderUniformList();
            if (_log.Total > before) Fail("shader does not compile " + path);
            GD.Print($"[smoke] shader {path} uniforms={uniforms.Count}");
        }
        if (paths.Count == 0) Fail("no shaders under res://Assets");
        GD.Print($"[smoke] compiled {paths.Count} shaders");
        Finish();
    }

    private async void Finish()
    {
        if (_finished) return;
        _finished = true;
        SetProcess(false);
        if (_restorePreferences is { } original && _host is not null && _host.ShellCapabilities?.TryGet(CapabilityIds.Preferences, out var instance) == true
            && instance is WorldPrism.Player.Core.Ports.IPreferencePort preferences)
        {
            preferences.Update(original);
            _restorePreferences = null;
        }
        var tree = GetTree();
        if (_host is not null)
        {
            try { await _host.ShutdownAsync(); }
            catch (Exception error) { Fail("shutdown failed: " + error.GetType().Name); }
            _host.QueueFree();
            await ToSignal(tree, SceneTree.SignalName.ProcessFrame);
            GC.Collect();
            GC.WaitForPendingFinalizers();
            await ToSignal(tree, SceneTree.SignalName.ProcessFrame);
        }
        // 清理阶段仍收集错误；外部运行器还要检查进程退出后的完整错误日志。
        OS.RemoveLogger(_log);
        foreach (var error in _log.Snapshot()) Fail("logged " + error);
        if (_log.Total > _log.Snapshot().Count) Fail($"logged {_log.Total - _log.Snapshot().Count} more distinct error(s)");
        GD.Print(_failures.Count == 0 ? "[smoke] PASS" : $"[smoke] {_failures.Count} failure(s)");
        tree.Quit(_failures.Count == 0 ? 0 : 1);
    }
}
