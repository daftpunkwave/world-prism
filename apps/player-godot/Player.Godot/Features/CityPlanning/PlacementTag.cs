/*
 * 核心职责：摆放光标旁的校验小签——左侧状态色条 + 状态图标、建筑名与吸附方式、一行校验结果；跟随指针并避开屏幕边缘。
 * 交互契约：由规划 provider 每帧调用 Show(鼠标位置, 标题, 说明, 等级)；离开地块或指针移到界面上时 Hide()。
 * 约束与禁忌：只显示本地校验结果，不代表服务端许可；不拦截鼠标事件。
 */
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public sealed partial class PlacementTag : Control
{
    private readonly IUiTheme _theme;
    private GlassFrame _card = null!;
    private Label _title = null!;
    private Label _detail = null!;
    private Label _insight = null!;
    private TextureRect _icon = null!;
    private PlanningLevel? _level;

    public PlacementTag(IUiTheme theme)
    {
        _theme = theme;
        MouseFilter = MouseFilterEnum.Ignore;
        SetAnchorsPreset(LayoutPreset.FullRect);
    }

    public override void _Ready()
    {
        int S(int px) => UiKit.Scaled(_theme, px);
        _card = UiKit.GlassPanel(_theme, GlassTone.Raised, blur: false, marks: FrameMarks.Standard | FrameMarks.LeftBar, padH: 0, padV: 0);
        _card.SetPadding(S(12), S(7), S(14), S(8));
        _card.MouseFilter = MouseFilterEnum.Ignore;
        _icon = UiIcons.View(IconGlyph.Check, S(16), UiTokens.Stable);
        _icon.SizeFlagsVertical = SizeFlags.ShrinkBegin;
        _title = UiKit.Text(_theme, string.Empty, UiFontRole.SansStrong, UiTokens.SizeLabel, UiTokens.TextPrimary);
        _detail = UiKit.Text(_theme, string.Empty, UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.TextSecondary);
        _detail.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _detail.CustomMinimumSize = new Vector2(S(220), 0);
        // 第三行：规则提示（热级覆盖、同类街区），琥珀色，区别于校验结果。
        _insight = UiKit.Text(_theme, string.Empty, UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.Sodium);
        _insight.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _insight.CustomMinimumSize = new Vector2(S(220), 0);
        _card.AddChild(UiKit.Row(S(8), _icon, UiKit.Column(S(2), _title, _detail, _insight)));
        _card.Visible = false;
        AddChild(_card);
    }

    public void Show(Vector2 mouse, string title, string detail, PlanningLevel level, string insight = "")
    {
        if (_card is null) return;
        _title.Text = title;
        _detail.Text = detail;
        _detail.Visible = detail.Length > 0;
        _insight.Text = insight;
        _insight.Visible = insight.Length > 0;
        if (_level != level)
        {
            _level = level;
            var (color, glyph) = level switch
            {
                PlanningLevel.Ok => (UiTokens.Stable, IconGlyph.Check),
                PlanningLevel.Warning => (UiTokens.Strained, IconGlyph.Warning),
                PlanningLevel.Blocked => (UiTokens.Critical, IconGlyph.Close),
                _ => (UiTokens.TextMuted, IconGlyph.Info),
            };
            _card.Decor.Accent = color;
            _icon.Texture = UiIcons.Texture(glyph, 16);
            _icon.SelfModulate = color;
        }
        _card.Size = Vector2.Zero;
        _card.Visible = true;
        var size = _card.GetCombinedMinimumSize();
        var viewport = GetViewportRect().Size;
        var position = mouse + new Vector2(22, 18);
        if (position.X + size.X > viewport.X - 8) position.X = mouse.X - size.X - 18;
        if (position.Y + size.Y > viewport.Y - 8) position.Y = mouse.Y - size.Y - 14;
        _card.Position = position.Round();
    }

    public new void Hide()
    {
        if (_card is not null) _card.Visible = false;
    }
}
