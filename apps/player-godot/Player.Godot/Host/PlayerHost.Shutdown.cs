/*
 * 核心职责：玩家宿主的受控退出——停止新会话、反序卸载 provider、等待后台网络清理并排空节点释放。
 * 交互契约：窗口关闭与验证场景共用 ShutdownAsync；重复请求共享一个任务，后台故障以非零退出报告。
 * 约束与禁忌：不在后台线程访问 Godot 节点、不在网络未清理时宣称干净退出；不把退出错误静默排除在验收之外。
 */
using System;
using System.Threading.Tasks;
using Godot;

namespace WorldPrism.Player.Godot.Host;

public sealed partial class PlayerHost
{
    private Task? _shutdown;

    public override void _Notification(int what)
    {
        if (what == NotificationWMCloseRequest && !_shuttingDown)
            Callable.From(QuitGracefully).CallDeferred();
    }

    public Task ShutdownAsync() => _shutdown ??= ShutdownCoreAsync();

    private async Task ShutdownCoreAsync()
    {
        _shuttingDown = true;
        StopSessionLayer();
        if (_shell is { } shell)
        {
            shell.Dispose();
            _cleanupTasks.Add(shell.Cleanup);
            _shell = null;
        }
        await Task.WhenAll(_cleanupTasks);
        _cleanupTasks.Clear();
        var tree = GetTree();
        if (tree is null) return;
        // QueueFree 与主线程上已排队的界面回调需要跨过帧边界，清理结果才可核验。
        await ToSignal(tree, SceneTree.SignalName.ProcessFrame);
        await ToSignal(tree, SceneTree.SignalName.ProcessFrame);
    }

    private void ConfigureExitArgument(string[] arguments)
    {
        foreach (var argument in arguments)
        {
            const string prefix = "--exit-after=";
            if (!argument.StartsWith(prefix, StringComparison.Ordinal)) continue;
            if (!double.TryParse(argument[prefix.Length..], System.Globalization.NumberStyles.Float,
                    System.Globalization.CultureInfo.InvariantCulture, out var seconds) || !double.IsFinite(seconds) || seconds is < 1 or > 600)
            {
                LogError("exit-after must be between 1 and 600 seconds");
                _shuttingDown = true;
                GetTree().Quit(2);
                return;
            }
            GetTree().CreateTimer(seconds).Timeout += QuitGracefully;
            return;
        }
    }

    private async void QuitGracefully()
    {
        var tree = GetTree();
        try
        {
            await ShutdownAsync();
            tree.Quit();
        }
        catch (Exception error)
        {
            GD.PushError("[player-host] shutdown failed: " + error.GetType().Name);
            tree.Quit(1);
        }
    }
}
