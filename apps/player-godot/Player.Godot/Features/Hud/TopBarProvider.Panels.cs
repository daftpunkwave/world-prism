/*
 * 核心职责：HUD 的两块临时面板——时钟暂停时 HUD 下方可点击的“已暂停”细条，与章节评估完成后的纸面评估结果。
 * 交互契约：由 TopBarProvider.Build 创建；显隐由投影更新（Apply）控制，位置随字号偏好在 OnThemeChanged 中重算。
 * 约束与禁忌：只展示投影给出的结果，不做任何结算。
 */
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Hud;

public sealed partial class TopBarProvider
{
    private void BuildPausedBanner()
    {
        var holder = new CenterContainer { Name = "PausedHolder", MouseFilter = Control.MouseFilterEnum.Ignore };
        holder.SetAnchorsPreset(Control.LayoutPreset.TopWide);
        holder.OffsetTop = UiTokens.HudTop + S(UiTokens.HudHeight) + S(14);
        holder.OffsetBottom = holder.OffsetTop + S(46);
        var banner = UiKit.GlassPanel(_theme, GlassTone.Accent, marks: FrameMarks.Feature | FrameMarks.Steel, padH: 18, padV: 0);
        banner.CustomMinimumSize = new Vector2(0, S(42));
        banner.MouseDefaultCursorShape = Control.CursorShape.PointingHand;
        banner.TooltipText = _text.T("hud.resume");
        banner.GuiInput += input =>
        {
            if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true }) ToggleClock();
        };
        var icon = UiIcons.View(IconGlyph.Play, S(16), UiTokens.SodiumBright);
        _pausedText = UiKit.Text(_theme, _text.T("hud.paused_banner"), UiFontRole.Label, UiTokens.SizeSmall, UiTokens.SodiumBright);
        var row = UiKit.Row(S(10), icon, _pausedText);
        row.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        banner.AddChild(row);
        holder.AddChild(banner);
        holder.Visible = false;
        _pausedBanner = holder;
        _root.AddChild(holder);
        if (!_theme.ReduceMotion)
        {
            // 呼吸式提示：图标缓慢明暗，提醒“世界停在这里”。
            _pulse = icon.CreateTween().SetLoops();
            _pulse.TweenProperty(icon, "modulate:a", 0.35f, 0.9).SetTrans(Tween.TransitionType.Sine);
            _pulse.TweenProperty(icon, "modulate:a", 1f, 0.9).SetTrans(Tween.TransitionType.Sine);
        }
    }

    private void BuildEvaluation()
    {
        var holder = new CenterContainer { Name = "EvaluationHolder", MouseFilter = Control.MouseFilterEnum.Ignore };
        holder.SetAnchorsPreset(Control.LayoutPreset.TopWide);
        holder.OffsetTop = UiTokens.HudTop + S(UiTokens.HudHeight) + S(70);
        holder.OffsetBottom = holder.OffsetTop + S(220);
        var paper = UiKit.PaperPanel(_theme, creased: false, seal: PaperSeal.Evaluation, padH: 34, padV: 26);
        paper.CustomMinimumSize = new Vector2(S(560), 0);
        var column = UiKit.Column(S(8));
        column.AddChild(UiKit.Kicker(_theme, _text.T("hud.evaluation"), UiTokens.Seal));
        _evaluationOutcome = UiKit.PaperText(_theme, string.Empty, UiTokens.SizeTitle, serif: true);
        _evaluationOutcome.AddThemeFontOverride("font", _theme.Font(UiFontRole.SerifStrong));
        _evaluationResources = UiKit.PaperText(_theme, string.Empty, UiTokens.SizeSmall, color: UiTokens.InkSoft);
        column.AddChild(_evaluationOutcome);
        column.AddChild(Rule.Horizontal(UiTokens.InkRule));
        column.AddChild(_evaluationResources);
        paper.AddChild(UiKit.Margin(column, 0, 0, S(80), 0));
        holder.AddChild(paper);
        holder.Visible = false;
        _evaluation = holder;
        _root.AddChild(holder);
    }
}
