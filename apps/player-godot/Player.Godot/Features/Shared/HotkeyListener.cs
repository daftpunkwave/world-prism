/*
 * 核心职责：功能自带的热键监听节点——各功能把自己负责的按键（页签 1–6、空格暂停、H/F/Z/X、`、M、Backspace）挂在自己的监听节点上，
 *          不设中心化的热键表，避免功能之间互相依赖。
 * 交互契约：handler 返回 true 表示已处理（随即标记输入已处理）；只响应按下、不响应长按重复；
 *          打字、弹窗、启动层可见时（UiSlots.HotkeysBlocked）一律不触发。
 * 约束与禁忌：只处理不带 Ctrl/Alt/Meta 的单键；Esc 由宿主返回栈统一处理，不在这里监听。
 */
using System;
using Godot;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Shared;

public sealed partial class HotkeyListener : Node
{
    private UiSlots? _slots;
    private Func<Key, bool>? _handler;

    public static HotkeyListener Create(string name, UiSlots slots, Func<Key, bool> handler) =>
        new() { Name = name, _slots = slots, _handler = handler };

    public override void _UnhandledKeyInput(InputEvent @event)
    {
        if (@event is not InputEventKey { Pressed: true, Echo: false } key) return;
        if (key.CtrlPressed || key.AltPressed || key.MetaPressed) return;
        if (_slots is null || _handler is null || _slots.HotkeysBlocked) return;
        var code = key.PhysicalKeycode != Key.None ? key.PhysicalKeycode : key.Keycode;
        if (_handler(code)) GetViewport()?.SetInputAsHandled();
    }
}
