/*
 * 核心职责：模态面板外框——模糊压暗的全屏遮罩、居中的玻璃或纸面卡片，头部（眉题 + 宋体标题 + 关闭）、正文（超高时滚动）、
 *          脚部（状态行 + 右对齐动作）三段之间以整宽发丝线分隔；Esc 与点击遮罩关闭；打开时把焦点交给正文第一个可操作控件，
 *          并经 UiSlots 把下层界面设为不可聚焦、不收鼠标（焦点困在弹窗里），关闭后焦点回到打开前的控件。
 * 交互契约：Create 返回可直接挂到 modal 槽的根节点；Body 取得正文容器；Footer 取得脚部动作行（首次取用时显示脚部）；FooterStatus 取得脚部状态文字。
 *          三者都是根节点上的直接引用，不按节点名搜索子树。
 * 约束与禁忌：只负责框架、焦点与关闭交互，不持有业务状态；纸层只用于“这件事要被签下来”的文书（协议、存档）。
 */
using System;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Shared;

public static partial class ModalFrame
{
    private const float MaxBodyHeight = 700f;

    public static Control Create(IUiTheme theme, string title, Action onClose, float width = 560, bool paper = false, string? kicker = null,
        PaperSeal seal = PaperSeal.None)
    {
        var root = new ModalRoot(onClose) { Name = "Modal", MouseFilter = Control.MouseFilterEnum.Stop };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        var shade = new ColorRect { Name = "Backdrop", Color = new Color(1, 1, 1, 1), MouseFilter = Control.MouseFilterEnum.Stop };
        if (theme.BackdropMaterial is { } material) shade.Material = material;
        else shade.Color = new Color(0.01f, 0.015f, 0.02f, 0.7f);
        shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        shade.GuiInput += input =>
        {
            if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true }) onClose();
        };
        root.AddChild(shade);

        var center = new CenterContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(center);
        LayeredFrame card = paper
            ? UiKit.PaperPanel(theme, creased: true, seal: seal, padH: 0, padV: 0)
            : UiKit.GlassPanel(theme, GlassTone.Raised, marks: FrameMarks.Feature | FrameMarks.SteelHeavy, padH: 0, padV: 0);
        card.CustomMinimumSize = new Vector2(UiKit.Scaled(theme, (int)width), 0);
        center.AddChild(card);

        var ink = paper ? UiTokens.Ink : UiTokens.TextPrimary;
        var rule = paper ? UiTokens.InkRule : UiTokens.Hairline;
        var column = UiKit.Column(0);
        card.AddChild(column);

        var titles = UiKit.Column(UiKit.Scaled(theme, 4));
        titles.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        if (kicker is { Length: > 0 }) titles.AddChild(UiKit.Kicker(theme, kicker, paper ? UiTokens.Seal : UiTokens.Sodium));
        var heading = UiKit.Title(theme, title, UiTokens.SizeTitle, ink, strong: paper);
        heading.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        titles.AddChild(heading);
        var close = UiKit.IconButton(theme, IconGlyph.Close, "Esc", onClose, 40);
        close.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
        // 纸面右上角有朱印时，关闭按钮让到印章左侧之外，避免压印。
        var headerRow = UiKit.Row(UiKit.Scaled(theme, 16), titles, close);
        var padX = UiKit.Scaled(theme, paper ? 36 : 28);
        column.AddChild(UiKit.Margin(headerRow, padX, UiKit.Scaled(theme, paper ? 30 : 22), UiKit.Scaled(theme, seal == PaperSeal.None ? 16 : 112), UiKit.Scaled(theme, 18)));
        column.AddChild(UiKit.Margin(Rule.Horizontal(rule), paper ? padX : 0, 0, paper ? padX : 0, 0));

        var body = UiKit.Column(UiKit.Scaled(theme, 18));
        body.Name = "ModalBody";
        body.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var bodyMargin = UiKit.Margin(body, padX, UiKit.Scaled(theme, 22), padX, UiKit.Scaled(theme, 24));
        bodyMargin.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var scroll = new ScrollContainer { Name = "ModalScroll", FollowFocus = true,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, MouseFilter = Control.MouseFilterEnum.Pass };
        scroll.AddChild(bodyMargin);
        column.AddChild(scroll);
        // 标题、脚部与字号都影响可用空间，不能固定扣掉 280 像素；正文只占余量，键盘焦点会自动滚入可见区。
        var fitting = false;
        void FitScroll()
        {
            if (fitting || !GodotObject.IsInstanceValid(scroll)) return;
            fitting = true;
            try
            {
                var viewport = root.IsInsideTree() ? root.GetViewportRect().Size : new Vector2(1920, 1080);
                var chrome = card.GetCombinedMinimumSize().Y - scroll.GetCombinedMinimumSize().Y;
                var limit = Mathf.Max(0, Mathf.Min(MaxBodyHeight * theme.Scale, viewport.Y - (2 * UiTokens.SafeMargin) - chrome));
                var height = Mathf.Min(bodyMargin.GetCombinedMinimumSize().Y, limit);
                if (!Mathf.IsEqualApprox(scroll.CustomMinimumSize.Y, height)) scroll.CustomMinimumSize = new Vector2(0, height);
                var cardWidth = Mathf.Min(UiKit.Scaled(theme, (int)width), Mathf.Max(1, viewport.X - (2 * UiTokens.SafeMargin)));
                if (!Mathf.IsEqualApprox(card.CustomMinimumSize.X, cardWidth)) card.CustomMinimumSize = new Vector2(cardWidth, 0);
            }
            finally
            {
                fitting = false;
            }
        }
        bodyMargin.MinimumSizeChanged += FitScroll;
        card.MinimumSizeChanged += FitScroll;
        root.Resized += FitScroll;
        root.Ready += FitScroll;

        var footer = UiKit.Column(0);
        footer.Name = "ModalFooter";
        footer.Visible = false;
        footer.AddChild(UiKit.Margin(Rule.Horizontal(rule), paper ? padX : 0, 0, paper ? padX : 0, 0));
        var status = paper
            ? UiKit.PaperText(theme, string.Empty, UiTokens.SizeLabel + 1, color: UiTokens.Seal)
            : UiKit.Small(theme, string.Empty, UiTokens.Sodium);
        status.Name = "ModalFooterStatus";
        status.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        status.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        var footerRow = UiKit.Row(UiKit.Scaled(theme, 10), status);
        footerRow.Name = "ModalFooterRow";
        footer.AddChild(UiKit.Margin(footerRow, padX, UiKit.Scaled(theme, 16), padX, UiKit.Scaled(theme, paper ? 26 : 18)));
        column.AddChild(footer);

        (root.Body, root.FooterBlock, root.FooterRow, root.FooterStatus) = (body, footer, footerRow, status);
        UiKit.FadeIn(card, theme.ReduceMotion, UiTokens.MotionBase, 14f);
        if (!theme.ReduceMotion)
        {
            shade.Modulate = new Color(1, 1, 1, 0);
            shade.CreateTween().TweenProperty(shade, "modulate:a", 1f, UiTokens.MotionBase);
        }
        return root;
    }

    public static VBoxContainer Body(Control modal) => Root(modal).Body;

    /// <summary>脚部动作行：状态文字在左并占满剩余宽度，调用方把按钮按“次要 → 主要”顺序追加在右侧。</summary>
    public static HBoxContainer Footer(Control modal)
    {
        var root = Root(modal);
        root.FooterBlock.Visible = true;
        return root.FooterRow;
    }

    public static Label FooterStatus(Control modal) => Root(modal).FooterStatus;

    private static ModalRoot Root(Control modal) => modal as ModalRoot ?? throw new InvalidOperationException("not a ModalFrame root: " + modal.Name);

    private sealed partial class ModalRoot(Action onClose) : Control
    {
        private IDisposable? _back;
        private IDisposable? _trap;

        public VBoxContainer Body { get; set; } = null!;

        public Control FooterBlock { get; set; } = null!;

        public HBoxContainer FooterRow { get; set; } = null!;

        public Label FooterStatus { get; set; } = null!;

        /// <summary>挂入界面时向返回栈登记：Esc 由宿主按栈顺序关闭最上层的弹窗。</summary>
        public override void _EnterTree()
        {
            for (Node? node = GetParent(); node is not null; node = node.GetParent())
            {
                if (node is not UiSlots slots) continue;
                // 关闭可能被拒绝（表单有未提交改动时要求再按一次）：只有弹窗真的离开界面时才出栈。
                _back = slots.PushBack(() =>
                {
                    onClose();
                    return !IsInsideTree() || IsQueuedForDeletion() || !IsVisibleInTree();
                });
                // 焦点困在弹窗里：下层界面不可聚焦、不收鼠标；关闭时恢复并把焦点还给打开前的控件。
                _trap = slots.TrapFocus(this);
                break;
            }
        }

        public override void _ExitTree()
        {
            _back?.Dispose();
            _back = null;
            _trap?.Dispose();
            _trap = null;
        }

        public override void _Ready() => CallDeferred(MethodName.FocusFirst);

        private void FocusFirst()
        {
            if (!IsInstanceValid(Body)) return;
            (UiSlots.FirstFocusable(Body) ?? UiSlots.FirstFocusable(FooterBlock) ?? UiSlots.FirstFocusable(this))?.GrabFocus();
        }
    }
}
