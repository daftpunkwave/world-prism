/*
 * 核心职责：HUD 左板的暂停/继续键与右板的连接状态：按时钟与连接阶段切换图标、提示与可用状态，点击时经战役控制端口暂停或继续。
 * 交互契约：由 TopBarProvider 在投影与连接状态更新时调用；回放模式下只控制本地回放进度（录像里的时钟状态照原样显示）。
 * 约束与禁忌：不做结算，不缓存服务端时钟；操作失败只记日志，按钮恢复可用。
 */
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Hud;

public sealed partial class TopBarProvider
{
    /// <summary>暂停/继续键：暂停中显示“继续”（播放形，琥珀实底），运行中显示“暂停”（双竖线）。</summary>
    private void RefreshClockButton(bool paused, bool replay)
    {
        var key = replay ? (paused ? "hud.replay_resume" : "hud.replay_pause") : (paused ? "hud.resume" : "hud.pause");
        _clockButton.TooltipText = $"{_text.T(key)}  (Space)";
        _clockButton.Icon = UiIcons.Texture(paused ? IconGlyph.Play : IconGlyph.Pause, 20);
        _clockButton.ThemeTypeVariation = paused ? UiVariants.IconPrimaryButton : UiVariants.IconButton;
    }

    private void ApplyConnection(ConnectionStatus status)
    {
        var key = status.Phase switch
        {
            ConnectionPhase.Replay when status.ErrorCode == "replay-finished" => "connection.replay_finished",
            _ => "connection." + ProjectionText.Kebab(status.Phase).Replace('-', '_'),
        };
        _connection.Text = _text.T(key);
        if (!_connection.Visible) _connectionMark.TooltipText = _connection.Text;
        QueueFit();
        var (color, level) = status.Phase switch
        {
            ConnectionPhase.Live => (UiTokens.Stable, StatusLevel.Stable),
            ConnectionPhase.Replay => (UiTokens.Frost, StatusLevel.Neutral),
            ConnectionPhase.Syncing or ConnectionPhase.Connecting or ConnectionPhase.Reconnecting => (UiTokens.Strained, StatusLevel.Strained),
            _ => (UiTokens.Critical, StatusLevel.Critical),
        };
        _connectionMark.Level = level;
        _connectionMark.Tint = color;
        _clockButton.Disabled = !status.AllowsWorldCommands && status.Phase != ConnectionPhase.Replay;
    }

    private async void ToggleClock()
    {
        if (_clock is null || _clockButton.Disabled) return;
        _clockButton.Disabled = true;
        // 回放模式只控制本地播放进度；录像中的时钟状态保持原样显示。
        var replay = _session.Mode == SessionMode.Replay;
        var resume = replay ? _replayPaused : _clock.Mode == ClockMode.Paused;
        var outcome = resume
            ? await _session.Campaign.ResumeAsync(CancellationToken.None)
            : await _session.Campaign.PauseAsync(CancellationToken.None);
        if (!GodotObject.IsInstanceValid(_clockButton)) return;
        if (replay)
        {
            _replayPaused = !resume;
            RefreshClockButton(_replayPaused, true);
        }
        _clockButton.Disabled = false;
        if (outcome.Kind == OperationOutcomeKind.Failed) GD.Print("[hud] clock operation failed: " + outcome.ErrorCode);
    }
}
