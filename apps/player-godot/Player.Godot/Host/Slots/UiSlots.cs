/*
 * 核心职责：宿主定义的界面挂载槽（hud、sidebar、dialogue、overlay、modal、notification、boot.screen、settings.section）与层级；
 *          以及界面“返回栈”：弹窗、规划模式、对话等可关闭的界面各压一层，Esc 按后进先出关闭最上层。
 * 交互契约：provider 只把自己的根 Control 挂到槽中，并在释放时移除；槽按 CanvasLayer 分层，模态层在 HUD 之上，启动层在最上。
 *          PushBack 返回的句柄在界面关闭时释放；HandleBack 由宿主在收到 Esc 时调用，返回是否处理。
 *          TypingFocus 为真时（焦点在文本输入里）镜头键与热键不应响应。
 *          CycleFocusRegion（F6 / Shift+F6）在“地图 → HUD → 侧栏 → 对话 → 提醒”之间轮转键盘焦点，跳过没有可聚焦控件的区域；
 *          弹窗打开时不轮转（焦点留在弹窗内）。
 *          TrapFocus（由弹窗外框在入树时调用）把模态层之外的界面层（地图标签、HUD、侧栏、对话、提醒）设为不可聚焦、不收鼠标（Godot 4.5+ 的递归焦点 / 鼠标行为），
 *          释放句柄时恢复，并把焦点还给弹窗打开前的控件；多个弹窗叠放时按计数，最后一个关闭才恢复。
 * 约束与禁忌：宿主不提供可写的全局状态；槽只负责布局容器与层级，不了解内容含义。
 */
using System;
using System.Collections.Generic;
using Godot;

namespace WorldPrism.Player.Godot.Host.Slots;

public enum SlotName { Hud, Sidebar, Dialogue, Overlay, Modal, Notification, BootScreen, SettingsSection }

public sealed partial class UiSlots : Node
{
    private readonly Dictionary<SlotName, Control> _slots = new();
    private readonly Dictionary<SlotName, CanvasLayer> _layers = new();
    private readonly List<(int Id, Func<bool> TryClose)> _backStack = [];
    private int _nextBackId;

    /// <summary>压入一层可关闭界面；释放返回的句柄即出栈（界面自行关闭时调用）。</summary>
    public IDisposable PushBack(Action close)
    {
        var id = ++_nextBackId;
        _backStack.Add((id, () =>
        {
            close();
            return true;
        }));
        return new BackEntry(() => _backStack.RemoveAll(entry => entry.Id == id));
    }

    /// <summary>可拒绝关闭的返回项：tryClose 返回 false（例如表单有未提交改动、要求再按一次确认）时保留在栈顶。</summary>
    public IDisposable PushBack(Func<bool> tryClose)
    {
        var id = ++_nextBackId;
        _backStack.Add((id, tryClose));
        return new BackEntry(() => _backStack.RemoveAll(entry => entry.Id == id));
    }

    /// <summary>Esc：关闭最上层并出栈；栈空时返回 false。</summary>
    public bool HandleBack()
    {
        if (_backStack.Count == 0) return false;
        var (id, tryClose) = _backStack[^1];
        if (tryClose()) _backStack.RemoveAll(entry => entry.Id == id);
        return true;
    }

    private static readonly SlotName[] FocusRegions = [SlotName.Hud, SlotName.Sidebar, SlotName.Dialogue, SlotName.Notification];

    /// <summary>F6 区域轮转：返回是否处理。位置 0 是地图（释放界面焦点，镜头键生效），其余依次是各界面区域。</summary>
    public bool CycleFocusRegion(bool backwards)
    {
        if (ModalOpen || GetViewport() is not { } viewport) return false;
        var owner = viewport.GuiGetFocusOwner();
        var current = owner is null ? 0 : Array.FindIndex(FocusRegions, region => _slots[region].IsAncestorOf(owner)) + 1;
        var count = FocusRegions.Length + 1;
        for (var step = 1; step <= count; step++)
        {
            var position = (((current + (backwards ? -step : step)) % count) + count) % count;
            if (position == 0)
            {
                viewport.GuiReleaseFocus();
                return true;
            }
            if (FirstFocusable(_slots[FocusRegions[position - 1]]) is { } target)
            {
                target.GrabFocus();
                return true;
            }
        }
        return false;
    }

    private static readonly SlotName[] OutsideModal = [SlotName.Overlay, SlotName.Hud, SlotName.Sidebar, SlotName.Dialogue, SlotName.Notification];
    private int _trapDepth;
    private Control? _focusBeforeTrap;

    /// <summary>弹窗打开期间困住焦点：下层不可聚焦、不收鼠标；释放句柄时恢复并还回焦点。</summary>
    public IDisposable TrapFocus(Control modal)
    {
        if (_trapDepth++ == 0)
        {
            var owner = GetViewport()?.GuiGetFocusOwner();
            _focusBeforeTrap = owner is not null && !modal.IsAncestorOf(owner) ? owner : null;
            SetBelowModalInteractive(false);
        }
        return new BackEntry(() =>
        {
            if (--_trapDepth > 0) return;
            SetBelowModalInteractive(true);
            if (_focusBeforeTrap is { } previous && IsInstanceValid(previous) && previous.IsVisibleInTree()) previous.CallDeferred(Control.MethodName.GrabFocus);
            _focusBeforeTrap = null;
        });
    }

    private void SetBelowModalInteractive(bool interactive)
    {
        foreach (var slot in OutsideModal)
        {
            var root = _slots[slot];
            root.FocusBehaviorRecursive = interactive ? Control.FocusBehaviorRecursiveEnum.Inherited : Control.FocusBehaviorRecursiveEnum.Disabled;
            root.MouseBehaviorRecursive = interactive ? Control.MouseBehaviorRecursiveEnum.Inherited : Control.MouseBehaviorRecursiveEnum.Disabled;
        }
    }

    /// <summary>子树里第一个可由键盘到达的控件（可见、可聚焦、未禁用，不含滚动容器本身）；弹窗打开与 F6 轮转共用。</summary>
    public static Control? FirstFocusable(Control root)
    {
        if (!root.IsVisibleInTree()) return null;
        foreach (var node in root.FindChildren("*", "Control", true, false))
        {
            // 用含递归覆盖的焦点模式：被弹窗困住的下层控件此时不可聚焦，不能被选中。
            if (node is Control control && control.GetFocusModeWithOverride() == Control.FocusModeEnum.All && control.IsVisibleInTree() && control is not ScrollContainer
                && !(control is BaseButton { Disabled: true }))
                return control;
        }
        return null;
    }

    /// <summary>焦点是否在文本输入控件里（打字时不响应镜头键与热键）。</summary>
    public bool TypingFocus => GetViewport()?.GuiGetFocusOwner() is LineEdit or TextEdit or SpinBox;

    /// <summary>全局热键是否应暂停：打字中、有弹窗、启动层（登录/开局）可见时都不响应。</summary>
    public bool HotkeysBlocked => TypingFocus || ModalOpen;

    /// <summary>弹窗或启动层（登录/开局）是否可见：此时世界拾取、悬停提示与热键都应让位。</summary>
    public bool ModalOpen => HasVisibleChild(SlotName.Modal) || HasVisibleChild(SlotName.BootScreen);

    /// <summary>按下标遍历（不取子节点数组）：提醒栈每帧都会问一次 ModalOpen。</summary>
    private bool HasVisibleChild(SlotName slot)
    {
        var root = _slots[slot];
        for (var i = root.GetChildCount() - 1; i >= 0; i--)
            if (root.GetChild(i) is CanvasItem { Visible: true }) return true;
        return false;
    }

    private sealed class BackEntry(Action release) : IDisposable
    {
        private Action? _release = release;

        public void Dispose()
        {
            _release?.Invoke();
            _release = null;
        }
    }

    public override void _Ready()
    {
        Name = "UiSlots";
        CreateLayer(SlotName.Overlay, 5, Control.MouseFilterEnum.Ignore);
        CreateLayer(SlotName.Hud, 10, Control.MouseFilterEnum.Ignore);
        CreateLayer(SlotName.Sidebar, 11, Control.MouseFilterEnum.Ignore);
        CreateLayer(SlotName.Dialogue, 12, Control.MouseFilterEnum.Ignore);
        CreateLayer(SlotName.Modal, 20, Control.MouseFilterEnum.Ignore);
        CreateLayer(SlotName.Notification, 30, Control.MouseFilterEnum.Ignore);
        CreateLayer(SlotName.BootScreen, 40, Control.MouseFilterEnum.Ignore);
        var settings = new VBoxContainer { Name = "SettingsSection" };
        _slots[SlotName.SettingsSection] = settings;
        settings.Hide();
        AddChild(settings);
    }

    public Control this[SlotName slot] => _slots[slot];

    public void Mount(SlotName slot, Control content)
    {
        _slots[slot].AddChild(content);
    }

    public void Unmount(Control content)
    {
        if (GodotObject.IsInstanceValid(content))
        {
            content.GetParent()?.RemoveChild(content);
            content.QueueFree();
        }
    }

    public void SetLayerVisible(SlotName slot, bool visible)
    {
        if (_layers.TryGetValue(slot, out var layer)) layer.Visible = visible;
    }

    private void CreateLayer(SlotName slot, int order, Control.MouseFilterEnum filter)
    {
        var layer = new CanvasLayer { Name = slot + "Layer", Layer = order };
        AddChild(layer);
        var root = new Control { Name = slot.ToString(), MouseFilter = filter };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        layer.AddChild(root);
        _layers[slot] = layer;
        _slots[slot] = root;
    }
}
