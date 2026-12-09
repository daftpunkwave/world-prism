/*
 * 核心职责：玩家端组合根——创建主线程队列、界面挂载槽与 3D 根节点，预检并启动外壳装配，按登录选择装配/卸载会话层，记录会话装配证据。
 * 交互契约：自身以 client.host 能力向 provider 提供 IHostLifecycle；会话层在受控边界（帧间、主线程）整体创建或按反序释放。
 *          命令行 --replay 直接进入离线回放，--server=<回环地址> 覆盖默认服务端地址。
 * 约束与禁忌：宿主不持有业务状态与可写全局 store；令牌只透传给会话 provider 的登录调用；预检失败时拒绝就绪并显示能力 ID。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Evidence;
using WorldPrism.Player.Godot.Host.Slots;
using WorldPrism.Player.Godot.Host.Threading;
using WorldPrism.Player.Transport.Http;

namespace WorldPrism.Player.Godot.Host;

public sealed partial class PlayerHost : Node, IHostLifecycle
{
    private const int HostCapabilityMajor = 1;
    private readonly SessionAssemblyEvidence _evidence = new();
    private MainThreadQueue _mainThread = null!;
    private UiSlots _slots = null!;
    private Node3D _worldRoot = null!;
    private CapabilityTable _shellTable = null!;
    private ProviderAssembly? _shell;
    private ProviderAssembly? _session;
    private IDisposable? _evidenceSubscription;
    private readonly List<Task> _cleanupTasks = [];
    private bool _shuttingDown;
    private Dictionary<string, int> _shellVersions = new(StringComparer.Ordinal);

    public event Action<string>? AssemblyFailed;

    public event Action<string?>? SessionEnded;

    public event Action? SessionStarted;

    public bool SessionActive => _session is not null;

    /// <summary>只供验证场景读取已启动的能力；功能模块通过 ProviderContext 解析依赖，不经过这里。</summary>
    public CapabilityTable? ShellCapabilities => _shell?.Capabilities;

    public CapabilityTable? SessionCapabilities => _session?.Capabilities;

    public string DefaultServerAddress { get; private set; } = LoopbackEndpoint.DefaultBaseAddress;

    /// <summary>界面返回：Esc 先关闭最上层（弹窗 → 规划/对话 → 选择），由各 provider 经 UiSlots.PushBack 登记。</summary>
    public override void _UnhandledInput(InputEvent @event)
    {
        if (@event.IsActionPressed("ui_close_panel") && _slots.HandleBack()) GetViewport().SetInputAsHandled();
        // F6 / Shift+F6：在地图、HUD、侧栏、对话与提醒之间轮转键盘焦点（无障碍：不用鼠标也能到达每块界面）。
        else if (@event is InputEventKey { Pressed: true, Echo: false, Keycode: Key.F6 } f6 && _slots.CycleFocusRegion(f6.ShiftPressed)) GetViewport().SetInputAsHandled();
    }

    public override void _Ready()
    {
        GetTree().AutoAcceptQuit = false;
        GD.Print("[player-host] runtime .NET " + System.Environment.Version);
        if (System.Environment.Version.Major != 11) { LogError("unsupported .NET runtime"); GetTree().Quit(2); return; }
        // 界面文字由本地化表负责；数字、小数点与时间格式不随操作系统区域变化（否则同一读数在不同机器上显示成 1,5 与 1.5）。
        System.Globalization.CultureInfo.DefaultThreadCurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
        System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
        _mainThread = new MainThreadQueue { Name = "MainThreadQueue" };
        _mainThread.Configure(error => LogError("main-thread action failed: " + error));
        AddChild(_mainThread);
        _worldRoot = new Node3D { Name = "World" };
        AddChild(_worldRoot);
        _slots = new UiSlots();
        AddChild(_slots);

        var arguments = OS.GetCmdlineUserArgs().Concat(OS.GetCmdlineArgs()).ToArray();
        var serverArgument = arguments.FirstOrDefault(a => a.StartsWith("--server=", StringComparison.Ordinal));
        if (serverArgument is not null) DefaultServerAddress = serverArgument["--server=".Length..];

        _shellTable = new CapabilityTable();
        _shellTable.Register(CapabilityIds.HostLifecycle, this);
        var shellDescriptors = ProviderCatalog.ShellLayer();
        var errors = ProviderGraph.Validate(shellDescriptors, id => id == CapabilityIds.HostLifecycle ? HostCapabilityMajor : null);
        if (errors.Count > 0)
        {
            ShowFatal("incomplete shell assembly: " + string.Join("; ", errors.Select(e => $"{e.Code}:{e.CapabilityId}")));
            return;
        }
        _shell = new ProviderAssembly(_shellTable, _slots, _worldRoot, _mainThread, Log);
        try
        {
            _shell.Start(ProviderGraph.Order(shellDescriptors));
        }
        catch (AssemblyStartException error)
        {
            ShowFatal($"shell provider failed: {error.CapabilityId}: {error.InnerException?.Message}");
            return;
        }
        _shellVersions = _shell.Started.ToDictionary(d => d.CapabilityId, d => d.Version.Major, StringComparer.Ordinal);
        _shellVersions[CapabilityIds.HostLifecycle] = HostCapabilityMajor;

        ConfigureExitArgument(arguments);
        if (arguments.Contains("--replay"))
            CallDeferred(nameof(BeginReplayFromCommandLine));
        else if (arguments.Contains("--live"))
        {
            var token = System.Environment.GetEnvironmentVariable("WP_PLAYER_TOKEN");
            if (string.IsNullOrEmpty(token)) { LogError("WP_PLAYER_TOKEN is required for command-line sign in"); GetTree().Quit(2); }
            else BeginSession(new SessionRequest(SessionMode.Live, token, DefaultServerAddress));
        }
    }

    public void BeginSession(SessionRequest request)
    {
        // 会话层只在帧边界整体替换，避免在信号回调中途卸载正在使用的节点。
        _mainThread.Post(() => StartSessionLayer(request));
    }

    public void EndSession(string? reasonKey = null)
    {
        _mainThread.Post(() =>
        {
            if (_session is null) return;
            StopSessionLayer();
            SessionEnded?.Invoke(reasonKey);
        });
    }

    public override void _ExitTree()
    {
        StopSessionLayer();
        _shell?.Dispose();
        _shell = null;
    }

    private void BeginReplayFromCommandLine() => BeginSession(new SessionRequest(SessionMode.Replay, null, DefaultServerAddress));

    private void StartSessionLayer(SessionRequest request)
    {
        if (_shuttingDown) return;
        StopSessionLayer();
        var descriptors = ProviderCatalog.SessionLayer(request);
        var errors = ProviderGraph.Validate(descriptors, id => _shellVersions.TryGetValue(id, out var major) ? major : null);
        if (errors.Count > 0)
        {
            Fail("incomplete session assembly: " + string.Join("; ", errors.Select(e => $"{e.Code}:{e.CapabilityId}")));
            return;
        }
        var assembly = new ProviderAssembly(new CapabilityTable(_shellTable), _slots, _worldRoot, _mainThread, Log);
        try
        {
            assembly.Start(ProviderGraph.Order(descriptors));
        }
        catch (AssemblyStartException error)
        {
            _cleanupTasks.Add(assembly.Cleanup);
            Fail($"{error.CapabilityId}: {error.InnerException?.Message}");
            return;
        }
        _session = assembly;
        if (assembly.Capabilities.TryGet(CapabilityIds.Session, out var instance) && instance is ISessionServices services)
        {
            _evidenceSubscription = services.Projection.Subscribe(state => RecordEvidence(services, state.WorldId, state.BranchId));
            if (services.Projection.Current is { } current) RecordEvidence(services, current.WorldId, current.BranchId);
        }
        SessionStarted?.Invoke();
    }

    private void StopSessionLayer()
    {
        _evidenceSubscription?.Dispose();
        _evidenceSubscription = null;
        _cleanupTasks.RemoveAll(task => task.IsCompletedSuccessfully);
        if (_session is { } session)
        {
            session.Dispose();
            _cleanupTasks.Add(session.Cleanup);
        }
        _session = null;
    }

    private void RecordEvidence(ISessionServices services, string worldId, string branchId)
    {
        if (_shell is null || _session is null) return;
        var protocol = services.Session.Session?.ProtocolVersion ?? "1";
        _evidence.Record(protocol, worldId, branchId, _shell.Started.Concat(_session.Started));
    }

    private void Fail(string message)
    {
        LogError("session assembly failed: " + message);
        AssemblyFailed?.Invoke(message);
    }

    private void ShowFatal(string message)
    {
        Log(message);
        var layer = new CanvasLayer { Layer = 100 };
        var label = new Label { Text = message, AutowrapMode = TextServer.AutowrapMode.WordSmart };
        label.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        label.HorizontalAlignment = HorizontalAlignment.Center;
        label.VerticalAlignment = VerticalAlignment.Center;
        layer.AddChild(label);
        AddChild(layer);
    }

    /// <summary>宿主日志：失败类消息（启动失败、主线程动作异常、释放失败）进引擎错误流，验证场景据此判失败；其余只打印。</summary>
    private static void Log(string message)
    {
        if (message.Contains(" failed", StringComparison.Ordinal)) LogError(message);
        else GD.Print("[player-host] " + message);
    }

    private static void LogError(string message) => GD.PushError("[player-host] " + message);
}
