/*
 * 核心职责：外壳层提醒 provider——侧栏左侧、屏幕下方的提醒栈（新提醒在最下面，向上堆叠，不挡画面中央与 HUD）：每条为玻璃卡（左侧等级色条、等级图标、标题、正文、底边寿命线），
 *          四级（普通/成功/警示/紧急），紧急级加屏幕边缘红框闪烁；可点击执行“飞过去”等动作。
 * 交互契约：实现 INotificationPort；偏好关闭弹出提醒时只保留紧急级；减少动效时不做滑入与闪烁动画。同屏最多 3 条，超出时淘汰最旧的非紧急条；
 *          悬停时暂停寿命计时；每条右上角有关闭键；紧急级不自动消失，须手动关闭或点击执行。
 *          弹窗或启动层打开时，非紧急提醒暂时隐藏并暂停计时（不压在表单上），关闭后恢复。
 * 约束与禁忌：提醒只是展示，关闭提醒不改变任何权威状态；提醒文本由调用方提供（已本地化或来自服务端）；颜色之外以图标区分等级。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Notifications;

public sealed partial class ToastNotificationProvider : IClientProvider, INotificationPort
{
    private const int MaxToasts = 3;
    private readonly List<(Control Panel, bool Urgent)> _toasts = [];
    private IUiTheme _theme = null!;
    private IPreferencePort _preferences = null!;
    private ILocalizer _text = null!;
    private VBoxContainer _stack = null!;
    private Panel _urgentFrame = null!;
    private ICameraPort _camera = null!;
    private UiSlots _slots = null!;
    private Control _root = null!;

    public void Start(ProviderContext context)
    {
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _slots = context.Slots;
        _root = new Control { Name = "Toasts", MouseFilter = Control.MouseFilterEnum.Ignore };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _stack = new VBoxContainer { Name = "Stack", MouseFilter = Control.MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.End };
        _stack.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _stack.GrowHorizontal = Control.GrowDirection.Begin;
        _stack.GrowVertical = Control.GrowDirection.Begin;
        Relayout();
        _theme.Changed += Relayout;
        _camera.ObstructionChanged += Relayout;
        _root.AddChild(new ModalWatcher(this) { Name = "ModalWatcher" });
        _urgentFrame = new Panel { Name = "UrgentFrame", MouseFilter = Control.MouseFilterEnum.Ignore, Modulate = new Color(1, 1, 1, 0) };
        _urgentFrame.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        var frame = new StyleBoxFlat { BgColor = new Color(0, 0, 0, 0), BorderColor = UiTokens.Critical with { A = 0.7f } };
        frame.SetBorderWidthAll(5);
        frame.ShadowColor = UiTokens.Critical with { A = 0.25f };
        frame.ShadowSize = 28;
        _urgentFrame.AddThemeStyleboxOverride("panel", frame);
        _root.AddChild(_urgentFrame);
        _root.AddChild(_stack);
        _slots.Mount(SlotName.Notification, _root);
        context.Provide<INotificationPort>(this);
    }

    public void Show(ToastLevel level, string title, string? body = null, Action? onActivate = null)
    {
        if (!_preferences.Current.NotificationsEnabled && level != ToastLevel.Urgent) return;
        var (accent, glyph) = level switch
        {
            ToastLevel.Success => (UiTokens.Stable, IconGlyph.Check),
            ToastLevel.Warning => (UiTokens.Strained, IconGlyph.Warning),
            ToastLevel.Urgent => (UiTokens.Critical, IconGlyph.Warning),
            _ => (UiTokens.Frost, IconGlyph.Bell),
        };
        int S(int px) => UiKit.Scaled(_theme, px);
        // 提醒是临时卡片：不加废土钢框（钢框只给常驻面板），保持轻量。
        var panel = UiKit.GlassPanel(_theme, level == ToastLevel.Urgent ? GlassTone.Urgent : GlassTone.Raised, marks: FrameMarks.Standard | FrameMarks.LeftBar, padH: 0, padV: 0);
        panel.SetPadding(S(20), S(12), S(8), S(14));
        panel.Decor.Accent = accent;
        // 提醒级别写进节点元数据：音频功能据此选择提示音（外壳层不依赖会话层的音频端口）。
        panel.SetMeta(UiVariants.ToastLevelMeta, (int)level);
        panel.CustomMinimumSize = new Vector2(S(UiTokens.ToastWidth), 0);
        var icon = UiIcons.View(glyph, S(20), accent);
        icon.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        var heading = UiKit.Strong(_theme, title, UiTokens.TextPrimary, UiTokens.SizeSmall + 1, wrap: true);
        var column = UiKit.Column(S(4), heading);
        column.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        if (!string.IsNullOrWhiteSpace(body))
        {
            var text = UiKit.Small(_theme, body, UiTokens.TextSecondary);
            text.MaxLinesVisible = 4;
            text.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
            column.AddChild(text);
        }
        var row = UiKit.Row(S(12), icon, column);
        if (onActivate is not null)
        {
            var go = UiIcons.View(IconGlyph.ChevronRight, S(18), UiTokens.TextMuted);
            row.AddChild(go);
            panel.MouseDefaultCursorShape = Control.CursorShape.PointingHand;
            panel.GuiInput += input =>
            {
                if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true })
                {
                    onActivate();
                    Dismiss(panel);
                }
            };
        }
        var close = UiKit.IconButton(_theme, IconGlyph.Close, _text.T("toast.close"), () => Dismiss(panel), 28);
        close.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        close.FocusMode = Control.FocusModeEnum.None;
        row.AddChild(close);
        panel.AddChild(row);
        _stack.AddChild(panel);
        _toasts.RemoveAll(entry => !GodotObject.IsInstanceValid(entry.Panel) || entry.Panel.IsQueuedForDeletion());
        _toasts.Add((panel, level == ToastLevel.Urgent));
        while (_toasts.Count > MaxToasts)
        {
            var index = _toasts.FindIndex(entry => !entry.Urgent);
            var victim = _toasts[index < 0 ? 0 : index];
            _toasts.Remove(victim);
            Dismiss(victim.Panel);
        }
        UiKit.SlideIn(panel, _preferences.Current.ReduceMotion, S(28));
        var lifetime = level == ToastLevel.Urgent ? double.PositiveInfinity : 6.5;
        var timer = new ToastTimer(panel, lifetime, () => Dismiss(panel));
        panel.AddChild(timer, false, Node.InternalMode.Back);
        panel.MouseEntered += () => timer.Paused = true;
        panel.MouseExited += () => timer.Paused = false;
        if (level == ToastLevel.Urgent) FlashUrgentFrame();
        else if (_slots.ModalOpen) ApplyModalState(true);
    }

    public void Dispose()
    {
        _theme.Changed -= Relayout;
        _camera.ObstructionChanged -= Relayout;
        _slots.Unmount(_root);
        _toasts.Clear();
    }

    /// <summary>
    /// 提醒栈贴在侧栏左侧、屏幕底部（对话面板打开时在它上方）：自下而上堆叠，最新的在最下面靠近视线落点。
    /// 右边界取侧栏登记给镜头的实际占用（收起成图标轨时随之右移，没有会话时贴屏幕右缘）；对话面板的显隐由 SetBottomInset 通知。
    /// </summary>
    private void Relayout()
    {
        var occupied = _camera.Obstruction(Side.Right);
        var right = -(occupied > 0 ? occupied : UiTokens.SafeMargin);
        _stack.OffsetLeft = right - UiKit.Scaled(_theme, UiTokens.ToastWidth);
        _stack.OffsetRight = right;
        _stack.OffsetBottom = -UiTokens.SafeMargin - _bottomInset;
        _stack.OffsetTop = _stack.OffsetBottom;
        _stack.AddThemeConstantOverride("separation", UiKit.Scaled(_theme, 10));
    }

    private float _bottomInset;

    /// <summary>底部被占用的高度（对话面板打开时）：提醒栈抬到它上方。</summary>
    public void SetBottomInset(float pixels)
    {
        if (Mathf.IsEqualApprox(pixels, _bottomInset)) return;
        _bottomInset = pixels;
        Relayout();
    }

    private void FlashUrgentFrame()
    {
        if (_preferences.Current.ReduceMotion)
        {
            _urgentFrame.Modulate = new Color(1, 1, 1, 0.6f);
            _urgentFrame.GetTree().CreateTimer(2.0).Timeout += () =>
            {
                if (GodotObject.IsInstanceValid(_urgentFrame)) _urgentFrame.Modulate = new Color(1, 1, 1, 0);
            };
            return;
        }
        var tween = _urgentFrame.CreateTween();
        for (var i = 0; i < 2; i++)
        {
            tween.TweenProperty(_urgentFrame, "modulate:a", 0.85f, 0.25f);
            tween.TweenProperty(_urgentFrame, "modulate:a", 0.15f, 0.45f);
        }
        tween.TweenProperty(_urgentFrame, "modulate:a", 0f, 0.6f);
    }

    private void Dismiss(Control panel)
    {
        if (!GodotObject.IsInstanceValid(panel) || panel.IsQueuedForDeletion()) return;
        if (_preferences.Current.ReduceMotion)
        {
            panel.QueueFree();
            return;
        }
        var tween = panel.CreateTween().SetParallel();
        tween.TweenProperty(panel, "modulate:a", 0f, UiTokens.MotionBase);
        panel.OffsetTransformEnabled = true;
        tween.TweenProperty(panel, "offset_transform_position", new Vector2(UiKit.Scaled(_theme, 20), 0), UiTokens.MotionBase);
        tween.Chain().TweenCallback(Callable.From(panel.QueueFree));
    }

    /// <summary>弹窗打开时隐藏非紧急提醒并暂停它们的寿命计时；弹窗关闭后恢复。</summary>
    private void ApplyModalState(bool modalOpen)
    {
        foreach (var (panel, urgent) in _toasts)
        {
            if (!GodotObject.IsInstanceValid(panel) || urgent) continue;
            panel.Visible = !modalOpen;
            foreach (var child in panel.GetChildren(true))
                if (child is ToastTimer timer) timer.Suspended = modalOpen;
        }
    }

    private sealed partial class ModalWatcher(ToastNotificationProvider owner) : Node
    {
        private bool _modalOpen;

        public override void _Process(double delta)
        {
            var open = owner._slots.ModalOpen;
            if (open == _modalOpen) return;
            _modalOpen = open;
            owner.ApplyModalState(open);
        }
    }

    /// <summary>寿命计时：驱动底边寿命线，悬停或弹窗遮挡时暂停；到时触发关闭。</summary>
    private sealed partial class ToastTimer(GlassFrame frame, double lifetime, Action expired) : Node
    {
        private double _elapsed;
        private bool _done;

        public bool Paused { get; set; }

        public bool Suspended { get; set; }

        public override void _Process(double delta)
        {
            if (_done || Paused || Suspended || double.IsInfinity(lifetime)) return;
            _elapsed += delta;
            frame.Decor.Progress = 1f - (float)(_elapsed / lifetime);
            if (_elapsed < lifetime) return;
            _done = true;
            expired();
        }
    }
}
