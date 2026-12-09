/*
 * 核心职责：单项读数构件——等级形状 + 名称 + 等级文字，下方等宽大号数值与 20 格分段水位条（20/40 阈值处画刻线）。
 * 交互契约：Apply 接收投影的 MeterReading 与已本地化的等级文字；水位条以短动画过渡到新值，减少动效时直接跳变。
 * 约束与禁忌：等级以投影给出的 level 为准；颜色之外必须同时有形状（实心圆 / 半环 / 三角）与文字，保证色盲可读。
 */
using Godot;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Hud;

public sealed partial class MeterGauge
{
    private readonly Label _value;
    private readonly Label _level;
    private readonly StatusMark _shape;
    private readonly SegmentBar _bar;
    private readonly Label _trend;
    private int? _previous;

    public MeterGauge(IUiTheme theme, string title, string key)
    {
        Root = UiKit.Column(UiKit.Scaled(theme, 3));
        Root.Name = "Meter." + key;
        Root.CustomMinimumSize = new Vector2(UiKit.Scaled(theme, 184), 0);
        Root.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        Root.MouseFilter = Control.MouseFilterEnum.Pass;
        Root.TooltipText = title;
        _shape = StatusMark.Create(StatusLevel.Stable, UiTokens.Stable, UiKit.Scaled(theme, 11));
        var name = UiKit.Kicker(theme, title, UiTokens.TextSecondary, UiTokens.SizeMicro);
        name.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _level = UiKit.Text(theme, "—", UiFontRole.SansMedium, UiTokens.SizeMicro, UiTokens.TextSecondary);
        Root.AddChild(UiKit.Row(UiKit.Scaled(theme, 7), _shape, name, _level));
        _value = UiKit.Mono(theme, "--", UiTokens.TextPrimary, 22, strong: true);
        _value.CustomMinimumSize = new Vector2(UiKit.Scaled(theme, 36), 0);
        _bar = new SegmentBar { CustomMinimumSize = new Vector2(0, UiKit.Scaled(theme, 8)), ReduceMotion = theme.ReduceMotion };
        _bar.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _bar.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _trend = UiKit.Mono(theme, string.Empty, UiTokens.TextMuted, UiTokens.SizeMicro);
        _trend.CustomMinimumSize = new Vector2(UiKit.Scaled(theme, 26), 0);
        Root.AddChild(UiKit.Row(UiKit.Scaled(theme, 8), _value, _bar, _trend));
    }

    public VBoxContainer Root { get; }

    public void Apply(MeterReading reading, string levelText)
    {
        var (color, level) = reading.Level switch
        {
            MeterLevel.Critical => (UiTokens.Critical, StatusLevel.Critical),
            MeterLevel.Strained => (UiTokens.Strained, StatusLevel.Strained),
            _ => (UiTokens.Stable, StatusLevel.Stable),
        };
        _value.Text = reading.Value.ToString();
        // 变化趋势：与上一次不同的读数显示 ▲/▼ 与差值，直到下一次变化（三项读数都是越高越好）。
        if (_previous is { } previous && previous != reading.Value)
        {
            var delta = reading.Value - previous;
            _trend.Text = delta > 0 ? $"▲{delta}" : $"▼{-delta}";
            _trend.AddThemeColorOverride("font_color", delta > 0 ? UiTokens.Stable.Lightened(0.15f) : UiTokens.Critical.Lightened(0.2f));
        }
        _previous = reading.Value;
        _value.AddThemeColorOverride("font_color", reading.Level == MeterLevel.Critical ? UiTokens.Critical.Lightened(0.25f) : UiTokens.TextPrimary);
        _level.Text = levelText;
        _level.AddThemeColorOverride("font_color", color.Lightened(0.1f));
        _shape.Level = level;
        _shape.Tint = color;
        _bar.SetValue(reading.Value / 100f, color);
    }

    /// <summary>20 格分段水位条：已满格为等级色，部分格按比例淡化；20 与 40 处的刻线对应等级阈值。</summary>
    private sealed partial class SegmentBar : Control
    {
        private const int Segments = 20;
        private float _value;
        private float _shown = -1f;
        private Color _color = UiTokens.Stable;

        public bool ReduceMotion { get; set; }

        public void SetValue(float value, Color color)
        {
            _value = Mathf.Clamp(value, 0f, 1f);
            _color = color;
            if (_shown < 0f || ReduceMotion) _shown = _value;
            QueueRedraw();
        }

        public override void _Process(double delta)
        {
            if (_shown < 0f || Mathf.IsEqualApprox(_shown, _value)) return;
            _shown = Mathf.MoveToward(_shown, _value, (float)delta * 0.9f);
            QueueRedraw();
        }

        public override void _Draw()
        {
            const float gap = 2f;
            var width = (Size.X - (gap * (Segments - 1))) / Segments;
            if (width <= 0) return;
            var filled = Mathf.Max(0f, _shown) * Segments;
            for (var i = 0; i < Segments; i++)
            {
                var x = i * (width + gap);
                var rect = new Rect2(x, 1, width, Size.Y - 2);
                DrawRect(rect, new Color(1, 1, 1, 0.08f));
                var amount = Mathf.Clamp(filled - i, 0f, 1f);
                if (amount > 0f) DrawRect(rect, _color with { A = 0.35f + (0.65f * amount) });
            }
            foreach (var threshold in new[] { 0.2f, 0.4f })
            {
                var x = (Segments * threshold * (width + gap)) - (gap / 2f);
                DrawLine(new Vector2(x, -2), new Vector2(x, Size.Y + 2), new Color(1, 1, 1, 0.55f), 1f);
            }
        }
    }
}
