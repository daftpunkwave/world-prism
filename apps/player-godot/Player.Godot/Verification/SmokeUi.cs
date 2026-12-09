/*
 * 核心职责：Smoke 的界面评审（--ui）：HUD 与各页签、对话、各类面板、设置、存档、规划摆放、提醒栈、热键与放弃改动确认，
 *          以及音频自检（循环层是否在播放、各总线音量）。
 * 交互契约：由 Smoke.QueueShots 在命令行含 --ui 时调用；面板经会话与外壳能力打开，热键走真实输入事件路径；
 *          断言失败经 Smoke.Fail 记入并在结束时以非零退出。
 * 约束与禁忌：只用于评审，不进入发布导出；直接移除模态只为复位评审场面，不代表正式的关闭流程。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Godot;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Features.Picking;
using WorldPrism.Player.Godot.Features.Sidebar;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Verification;

public sealed partial class Smoke
{
    /// <summary>界面评审镜头：HUD 与六个页签、对话、各类面板、设置、存档与提醒栈；面板之间用关闭动作复位。</summary>
    private void QueueUiShots(ICameraPort camera, IWorldStage stage)
    {
        QueueUiOverviewShots(camera, stage);
        QueueUiPlanningShots(camera, stage);
        QueueUiToastShot();
        QueueUiHotkeyShots(camera, stage);
        QueueUiDispatchShots();
        QueueUiAgreementShots();
    }

    private void QueueUiOverviewShots(ICameraPort camera, IWorldStage stage)
    {
        _shots.Enqueue(("u01-hud-people", () => camera.FocusOn(stage.Sites["grayharbor"].Focus, 170f), 180));
        _shots.Enqueue(("u02-dialogue", () =>
        {
            var selection = SessionCapability<ISelectionPort>(CapabilityIds.Selection);
            selection?.Select(new SelectionTarget(SelectionKind.Character, "human-independent"));
            selection?.OpenConversation("human-independent");
        }, 160));
        _shots.Enqueue(("u03-sites", () =>
        {
            var selection = SessionCapability<ISelectionPort>(CapabilityIds.Selection);
            selection?.OpenConversation(null);
            selection?.Select(new SelectionTarget(SelectionKind.Node, "pass"));
            camera.FocusOn(stage.Sites["pass"].Focus, stage.Sites["pass"].HitRadius * 2.4f);
        }, 160));
        _shots.Enqueue(("u04-tasks", () => SelectUiTab("sidebar.tasks"), 60));
        _shots.Enqueue(("u05-agreements", () => SelectUiTab("sidebar.agreements"), 60));
        _shots.Enqueue(("u06-notebook", () => SelectUiTab("sidebar.notebook"), 60));
        _shots.Enqueue(("u07-inbox", () => SelectUiTab("sidebar.inbox"), 60));
        _shots.Enqueue(("u08-dispatch", () =>
        {
            // 世界提示已经显示、鼠标不再移动：打开弹窗后仍须自动清掉，不能压在表单上方。
            if (_host.FindChild("HoverTip", true, false) is HoverTip tip)
                tip.Show(new SelectionTarget(SelectionKind.Node, "pass"), new Vector2(300, 360));
            SessionCapability<IActionLauncher>(CapabilityIds.Actions)?.OpenDispatch(null, "orchard");
        }, 70));
        _shots.Enqueue(("u09-agreement", () =>
        {
            // 焦点困住（game-ui-ux）：上一张派遣弹窗打开期间，焦点应在弹窗内、侧栏页签不可聚焦也不收鼠标。
            CheckFocusTrap();
            SessionCapability<IActionLauncher>(CapabilityIds.Actions)?.OpenAgreement("species-flora");
        }, 70));
        _shots.Enqueue(("u10-watergate", () => SessionCapability<IActionLauncher>(CapabilityIds.Actions)?.OpenWatergate(), 70));
        _shots.Enqueue(("u11-broadcast", () => SessionCapability<IActionLauncher>(CapabilityIds.Actions)?.OpenBroadcast(), 70));
        _shots.Enqueue(("u12-settings", () =>
        {
            CloseUiModals();
            ShellCapability<ISettingsUi>(CapabilityIds.Settings)?.Open();
        }, 70));
        _shots.Enqueue(("u13-saveload", () =>
        {
            CloseUiModals();
            SessionCapability<ICampaignOperationsUi>(CapabilityIds.CampaignOperations)?.OpenSaveLoad();
        }, 90));
    }

    private void QueueUiPlanningShots(ICameraPort camera, IWorldStage stage)
    {
        // 自由摆放：在边环一块空置公地上沿外环街成排放三座居所（贴街 + 对齐邻屋），再试一次重叠摆放（应被拒绝），
        // 最后把光标停在第四个位置上截图（显示幽灵、足迹、吸附街边与光标小签）。
        CityPlot? demoPlot = null;
        _shots.Enqueue(("u15a-planning-row", () =>
        {
            CloseUiModals();
            if (SessionCapability<ICityPlanningUi>(CapabilityIds.CityPlanning) is not { } planning || stage.City is not { } city) return;
            demoPlot = city.Plots.First(p => p.Id == "plot-edge-1");
            planning.SetActive(true);
            planning.ChooseBuilding("housing");
            camera.FocusOn(demoPlot.PointAt(0.5f, 0.5f) + new Vector3(0, 4, 0), 150f);
            var placed = 0;
            var steps = new[] { 0.22f, 0.36f, 0.5f };
            for (var i = 0; i < steps.Length; i++)
            {
                var t = steps[i];
                GetTree().CreateTimer(0.6 + (i * 0.5)).Timeout += () =>
                {
                    planning.SetCursorOverride(demoPlot.PointAt(t, 0.9f));
                    GetTree().CreateTimer(0.25).Timeout += () => { if (planning.ConfirmPlacement()) placed++; };
                };
            }
            GetTree().CreateTimer(2.4).Timeout += () =>
            {
                // 重叠：光标放在第二座上，放下应失败。
                planning.SetCursorOverride(demoPlot.PointAt(0.36f, 0.88f));
                GetTree().CreateTimer(0.25).Timeout += () =>
                {
                    if (planning.ConfirmPlacement()) Fail("overlapping placement was accepted");
                    if (placed < 3) Fail($"row placement placed {placed}/3");
                    planning.SetCursorOverride(demoPlot.PointAt(0.66f, 0.62f));
                };
            };
        }, -3000));
        // 成排拖放：沿内环街边一次放下一整排居所（整排一个批次），再拆掉其中一座；最后预览热站的热级覆盖（相邻地块染暖）。
        _shots.Enqueue(("u15b-planning-drag", () =>
        {
            if (SessionCapability<ICityPlanningUi>(CapabilityIds.CityPlanning) is not { } planning || demoPlot is null) return;
            planning.ChooseBuilding("housing");
            var row = planning.PlaceRow(demoPlot.PointAt(0.12f, 0.1f), demoPlot.PointAt(0.88f, 0.1f));
            if (row < 3) Fail($"drag row placed {row} (expected ≥ 3)");
            GD.Print($"[smoke] drag row placed {row}");
            var removed = new[] { 0.08f, 0.12f, 0.16f, 0.2f }.Any(v => planning.RemovePlannedAt(demoPlot.PointAt(0.5f, v)));
            if (!removed) Fail("removing a planned building failed");
            planning.ChooseBuilding("heat-station");
            planning.SetCursorOverride(demoPlot.PointAt(0.5f, 0.55f));
        }, 120));
        _shots.Enqueue(("u15-planning", () =>
        {
            if (SessionCapability<ICityPlanningUi>(CapabilityIds.CityPlanning) is not { } planning || demoPlot is null) return;
            planning.ChooseBuilding("clinic");
            planning.SetCursorOverride(demoPlot.PointAt(0.7f, 0.35f));
        }, 90));
    }

    private void QueueUiToastShot()
    {
        _shots.Enqueue(("u14-toasts", () =>
        {
            CloseUiModals();
            if (SessionCapability<ICityPlanningUi>(CapabilityIds.CityPlanning) is { } planningUi)
            {
                planningUi.SetCursorOverride(null);
                planningUi.SetActive(false);
            }
            SelectUiTab("sidebar.people");
            var notifications = ShellCapability<INotificationPort>(CapabilityIds.Notifications);
            notifications?.Show(ToastLevel.Info, "岑雁 回话", "隘口主路这几天能保持开放吗？公社可以出护送。", () => { });
            notifications?.Show(ToastLevel.Success, "服务端已受理", "已提交，等待同步");
            notifications?.Show(ToastLevel.Warning, "即将到期", "果园与水闸的轮灌协议还剩 11 小时到期。");
        }, 50));
    }

    private void QueueUiHotkeyShots(ICameraPort camera, IWorldStage stage)
    {
        // 热键与收起：模拟按键事件走真实输入路径（HotkeyListener → 各功能），验证 ` 收起侧栏、M 地图模式、5 号页签。
        _shots.Enqueue(("u16-collapsed-heatmap", () =>
        {
            camera.FocusOn(stage.City?.Center ?? Vector3.Zero, 520f);
            PressUiKey(Key.Quoteleft);
            PressUiKey(Key.M);
            PressUiKey(Key.M);
        }, 150));
        _shots.Enqueue(("u17-hotkey-tab", () =>
        {
            // 收起态与热区图例应已生效（上一步的按键已在之前的帧里派发）。
            if (_host.FindChild("SidebarRail", true, false) is Control { Visible: false }) Fail("` did not collapse the sidebar");
            if (_host.FindChild("MapModeLegend", true, false) is Control { Visible: false }) Fail("M did not switch to a map mode");
            PressUiKey(Key.M);
            PressUiKey(Key.Key5);
            // 输入事件在下一帧才派发：延后检查。
            GetTree().CreateTimer(0.4).Timeout += () =>
            {
                if (_host.FindChild("SidebarPanel", true, false) is Control { Visible: false }) Fail("hotkey 5 did not expand the sidebar");
                if (_host.FindChild("MapModeLegend", true, false) is Control { Visible: true }) Fail("map mode did not cycle back to neutral");
            };
        }, 60));
    }

    private void QueueUiDispatchShots()
    {
        // 放弃改动确认：打开派遣表单，改一个字段，按 Esc 一次——表单应保留并在脚部提示“再按一次放弃”；再按一次才关闭。
        // 同时验证 F6 区域轮转把焦点移进界面、地点页的道路与库存表、派遣表单的路程与风险区。
        _shots.Enqueue(("u18-dispatch-route", () =>
        {
            SessionCapability<IActionLauncher>(CapabilityIds.Actions)?.OpenDispatch(null, "orchard");
            GetTree().CreateTimer(0.5).Timeout += () =>
            {
                if (_host.FindChild("Modal", true, false) is not Control modal) return;
                foreach (var node in modal.FindChildren("*", "OptionButton", true, false))
                {
                    if (node is not OptionButton { ItemCount: > 1 } option) continue;
                    option.Select((option.Selected + 1) % option.ItemCount);
                    option.EmitSignal(OptionButton.SignalName.ItemSelected, option.Selected);
                    break;
                }
                Input.ParseInputEvent(new InputEventAction { Action = "ui_close_panel", Pressed = true });
            };
        }, -800));
        _shots.Enqueue(("u19-discard-confirm", () =>
        {
            var open = ModalsOpen();
            if (open == 0) Fail("dirty dispatch form closed on the first Esc (expected a discard confirmation)");
            Input.ParseInputEvent(new InputEventAction { Action = "ui_close_panel", Pressed = true });
            GetTree().CreateTimer(0.4).Timeout += () =>
            {
                if (ModalsOpen() != 0) Fail("second Esc did not discard the dirty dispatch form");
                Input.ParseInputEvent(new InputEventKey { Keycode = Key.F6, PhysicalKeycode = Key.F6, Pressed = true });
                Input.ParseInputEvent(new InputEventKey { Keycode = Key.F6, PhysicalKeycode = Key.F6, Pressed = false });
            };
            GetTree().CreateTimer(0.8).Timeout += () =>
            {
                if (GetViewport().GuiGetFocusOwner() is null) Fail("F6 did not move keyboard focus into the interface");
                GetViewport().GuiReleaseFocus();
            };
        }, -1000));
        _shots.Enqueue(("u20-sites-tables", () =>
        {
            // 弹窗都已关闭：下层界面恢复可聚焦、可点击。
            if (ModalsOpen() == 0 && _host.FindChild("Tab_sidebar_people", true, false) is Control tab
                && (tab.GetFocusModeWithOverride() == Control.FocusModeEnum.None || tab.GetMouseFilterWithOverride() == Control.MouseFilterEnum.Ignore))
                Fail("focus trap: sidebar did not become interactive again after the modals closed");
            ReportAudio();
            var selection = SessionCapability<ISelectionPort>(CapabilityIds.Selection);
            selection?.Select(new SelectionTarget(SelectionKind.Node, "grayharbor"));
            SelectUiTab("sidebar.sites");
        }, 70));
    }

    private void QueueUiAgreementShots()
    {
        _shots.Enqueue(("u21-keyboard-scroll", () =>
        {
            CheckTabSelection("sites");
            CloseUiModals();
            SessionCapability<IActionLauncher>(CapabilityIds.Actions)?.OpenAgreement("species-flora");
            GetTree().CreateTimer(0.4).Timeout += () =>
            {
                if (ActiveModal() is not { } modal) { Fail("keyboard scroll: modal missing"); return; }
                var body = ModalFrame.Body(modal);
                var add = body.FindChildren("*", "Button", true, false).OfType<Button>()
                    .First(button => button.Text == ShellCapability<ILocalizer>(CapabilityIds.Localization)!.T("action.agreement.add_term"));
                for (var i = 0; i < 3; i++) add.EmitSignal(BaseButton.SignalName.Pressed);
                GetTree().CreateTimer(0.25).Timeout += () =>
                {
                    var target = body.FindChildren("*", "OptionButton", true, false).OfType<OptionButton>().Last();
                    target.GrabFocus();
                    GetTree().CreateTimer(0.25).Timeout += () =>
                    {
                        var scroll = modal.FindChild("ModalScroll", true, false) as ScrollContainer;
                        if (scroll is null || !scroll.FollowFocus || scroll.ScrollVertical <= 0
                            || !scroll.GetGlobalRect().Encloses(target.GetGlobalRect())) Fail("keyboard focus did not scroll a late term into view");
                    };
                };
            };
        }, -1200));
        _shots.Enqueue(("u22-edit-after-confirm", () =>
        {
            Input.ParseInputEvent(new InputEventAction { Action = "ui_close_panel", Pressed = true });
            GetTree().CreateTimer(0.2).Timeout += () =>
            {
                if (ActiveModal() is not { } modal) { Fail("dirty agreement closed without confirmation"); return; }
                // 这个数值字段来自后加的条款，而非表单初始控件：再编辑后旧的放弃确认必须作废。
                var spin = ModalFrame.Body(modal).FindChildren("*", "SpinBox", true, false).OfType<SpinBox>().Last();
                spin.Value += 1;
                Input.ParseInputEvent(new InputEventAction { Action = "ui_close_panel", Pressed = true });
                GetTree().CreateTimer(0.2).Timeout += () =>
                {
                    if (ModalsOpen() == 0) Fail("editing a dynamic term did not revoke the previous discard confirmation");
                };
            };
        }, -600));
        _shots.Enqueue(("u23-reading-position", () =>
        {
            Input.ParseInputEvent(new InputEventAction { Action = "ui_close_panel", Pressed = true });
            GetTree().CreateTimer(0.3).Timeout += () =>
            {
                if (ModalsOpen() != 0) Fail("confirmed agreement did not close");
                CheckSidebarReadingPosition();
            };
        }, 80));
    }

    private T? ShellCapability<T>(string id) where T : class =>
        _host.ShellCapabilities?.TryGet(id, out var instance) == true ? instance as T : null;

    private T? SessionCapability<T>(string id) where T : class =>
        _host.SessionCapabilities?.TryGet(id, out var instance) == true ? instance as T : null;

    // 直接移除已挂载的模态，避免关闭事件晚一帧把新打开的面板一并关掉。
    private void CloseUiModals()
    {
        // 模态层的槽根节点本身也叫 Modal：只移除挂在槽根下的面板。
        foreach (var node in _host.FindChildren("Modal", "Control", true, false))
        {
            if (node.GetParent() is not { Name: var parent } || parent != "Modal") continue;
            node.GetParent().RemoveChild(node);
            node.QueueFree();
        }
    }

    private void SelectUiTab(string key)
    {
        if (_host.FindChild("Tab_" + key.Replace('.', '_'), true, false) is not Button button) return;
        button.ButtonPressed = true;
        button.EmitSignal(BaseButton.SignalName.Pressed);
    }

    private void PressUiKey(Key key)
    {
        foreach (var pressed in new[] { true, false })
            Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = pressed });
    }

    private Control? ActiveModal() => _host.FindChildren("Modal", "Control", true, false).OfType<Control>()
        .FirstOrDefault(node => node.GetParent() is { Name: var parent } && parent == "Modal" && !node.IsQueuedForDeletion());

    private void CheckTabSelection(string key)
    {
        var selected = _host.FindChild("TabRail", true, false)?.FindChildren("*", "Button", true, false).OfType<Button>()
            .Where(button => button.ButtonPressed).ToList();
        if (selected is not { Count: 1 } || selected[0].Name != "Tab_sidebar_" + key) Fail("sidebar tab selection is not exclusive: " + key);
    }

    private void CheckModalBounds()
    {
        if (_host.FindChild("HudLeave", true, false) is Control leave && leave.IsVisibleInTree()
            && !GetViewport().GetVisibleRect().Encloses(leave.GetGlobalRect())) Fail("HUD exit button exceeds the viewport");
        if (ActiveModal() is not { } modal) return;
        if (_host.FindChild("HoverTip", true, false) is HoverTip { IsShown: true }) Fail("world hover tip remained over a modal");
        var card = modal.GetChildren().OfType<CenterContainer>().FirstOrDefault()?.GetChild(0) as Control;
        if (card is null || !GetViewport().GetVisibleRect().Grow(-UiTokens.SafeMargin / 2f).Encloses(card.GetGlobalRect()))
            Fail("modal frame exceeds the safe viewport bounds");
    }

    private async void CheckSidebarReadingPosition()
    {
        if (Session()?.Projection.Current is not { } state || _host.SessionCapabilities?.TryGet(CapabilityIds.Selection, out var selection) != true
            || selection is not ISelectionPort select || _host.SessionCapabilities?.TryGet(CapabilityIds.Sidebar, out var instance) != true
            || instance is not SidebarProvider provider || _host.FindChild("SidebarScroll", true, false) is not ScrollContainer scroll) return;
        select.Select(new SelectionTarget(SelectionKind.Character, state.Projection.Characters[0].AgentId));
        for (var i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        CheckTabSelection("people");
        var position = Mathf.Min(120f, (float)(scroll.GetVScrollBar().MaxValue - scroll.GetVScrollBar().Page));
        if (position <= 0) { Fail("reading position: list cannot scroll"); return; }
        scroll.ScrollVertical = (int)position;
        var update = typeof(SidebarProvider).GetMethod("OnProjection", BindingFlags.Instance | BindingFlags.NonPublic)!
            .CreateDelegate<Action<ProjectionState>>(provider);
        // 数据内容相同但集合身份改变，触发真实重建；玩家正在浏览的位置应保留而不是回到选中条目顶部。
        update(state with { Projection = state.Projection with { Characters = state.Projection.Characters.ToArray() } });
        for (var i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        if (Mathf.Abs(scroll.ScrollVertical - position) > 1) Fail($"reading position changed from {position} to {scroll.ScrollVertical}");
        GD.Print($"[smoke] reading position retained at {scroll.ScrollVertical}");
    }

    /// <summary>音频自检：五个循环层都在播放、总线齐全，并打印各层当前音量（dB）与音乐总线音量。</summary>
    private void ReportAudio()
    {
        var players = _host.FindChildren("*", "AudioStreamPlayer", true, false).OfType<AudioStreamPlayer>().Where(p => p.Stream is not null && p.Bus != "Ui").ToList();
        var playing = players.Count(p => p.Playing);
        var buses = string.Join(",", Enumerable.Range(0, AudioServer.BusCount).Select(i => $"{AudioServer.GetBusName(i)}={AudioServer.GetBusVolumeDb(i):0.0}"));
        GD.Print($"[smoke] audio layers={players.Count} playing={playing} buses={buses} " +
                 string.Join(" ", players.Select(p => $"{p.Name}={p.VolumeDb:0.0}dB")));
        if (_host.SessionCapabilities?.TryGet(CapabilityIds.Audio, out _) == true && playing < 5) Fail($"audio: only {playing} of 5 loop layers playing");
    }

    /// <summary>弹窗打开时：焦点在模态层里，侧栏页签的递归焦点与鼠标行为被关掉。</summary>
    private void CheckFocusTrap()
    {
        if (ModalsOpen() == 0)
        {
            Fail("focus trap: no modal open to check");
            return;
        }
        var owner = GetViewport().GuiGetFocusOwner();
        var modalLayer = _host.FindChild("Modal", true, false) as Control;
        if (owner is null || modalLayer is null || !modalLayer.IsAncestorOf(owner)) Fail($"focus trap: focus is not inside the modal ({owner?.Name})");
        if (_host.FindChild("Tab_sidebar_people", true, false) is Control tab
            && (tab.GetFocusModeWithOverride() != Control.FocusModeEnum.None || tab.GetMouseFilterWithOverride() != Control.MouseFilterEnum.Ignore))
            Fail("focus trap: sidebar tab is still focusable or clickable behind the modal");
        GD.Print($"[smoke] focus trap owner={owner?.Name}");
    }

    private int ModalsOpen() =>
        _host.FindChildren("Modal", "Control", true, false).Count(node => node.GetParent() is { Name: var parent } && parent == "Modal" && !node.IsQueuedForDeletion());
}
