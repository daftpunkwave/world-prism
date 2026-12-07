/*
 * 核心职责：会话层城市规划 provider——为 24 块弧形地块绘制叠加层（镜头靠近城区时淡显，规划模式与地图模式全显；M 键轮换常规/归属/热区），
 *          规划模式下提供分组建筑列表、全息摆放预览与本地规划标记；摆放逻辑在 CityPlanningProvider.Placement.cs，
 *          成排拖放、拿起移动与拆除在 CityPlanningProvider.Editing.cs，规则转述（热级覆盖、街区、预算）在 PlanningInsights。
 * 交互契约：实现 ICityPlanningUi；规划只保存在本次会话内存中，确认后以提醒说明“未提交服务端”；
 *          进入规划与选中建筑各压一层返回栈：Esc（或右键单击）先取消选中、再退出规划。
 * 约束与禁忌：服务端尚未开放建造命令——本 provider 不提交任何意图、不改变投影；归属与许可提示只转述文档规则，不做裁决。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public sealed partial class CityPlanningProvider : IClientProvider, ICityPlanningUi
{
    private readonly Dictionary<string, PlotOverlay> _overlays = new(StringComparer.Ordinal);
    private IWorldStage _stage = null!;
    private ICameraPort _camera = null!;
    private IUiTheme _theme = null!;
    private ILocalizer _text = null!;
    private INotificationPort _notifications = null!;
    private ISelectionPort _selection = null!;
    private ISessionServices _session = null!;
    private IAudioPort? _audio;
    private UiSlots _slots = null!;
    private ProjectionText _names = null!;
    private Node3D _root = null!;
    private PlanningPanel _panel = null!;
    private float _strength = -1f;
    private ShaderMaterial _okMaterial = null!;
    private ShaderMaterial _badMaterial = null!;
    private ShaderMaterial _plannedMaterial = null!;
    private IDisposable? _backActive;
    private IDisposable? _backChoice;
    private MapModeLegend _legend = null!;
    private Control _legendRoot = null!;

    public bool Active { get; private set; }

    public event Action<bool>? ActiveChanged;

    public void Start(ProviderContext context)
    {
        _stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _notifications = context.Require<INotificationPort>(CapabilityIds.Notifications);
        _selection = context.Require<ISelectionPort>(CapabilityIds.Selection);
        _session = context.Require<ISessionServices>(CapabilityIds.Session);
        // 音频是可选功能：缺席时规划照常工作，只是没有声音。
        _audio = context.TryRequire<IAudioPort>(CapabilityIds.Audio);
        _slots = context.Slots;
        _names = new ProjectionText(_text);
        _okMaterial = Hologram(new Color(0.45f, 0.92f, 1f));
        _badMaterial = Hologram(new Color(1f, 0.36f, 0.26f));
        _plannedMaterial = Hologram(UiTokens.Sodium);
        _root = new PlanningRoot(this) { Name = "CityPlanning" };
        context.WorldRoot.AddChild(_root);
        _panel = new PlanningPanel(_theme, _text);
        _legend = new MapModeLegend(_theme, _text, OwnerColor);
        _legendRoot = _legend.Build();
        if (_stage.City is { } city)
        {
            _solver = new PlacementSolver(city, _stage.GroundHeight);
            foreach (var footprint in city.Footprints)
            {
                _existing.Add(Obb.From(footprint));
                _existingTypes.Add(PlanningInsights.TypeOfAsset(footprint.Asset));
            }
            foreach (var plot in city.Plots)
            {
                var overlay = PlotOverlay.Create(plot, OwnerColor(plot.Owner));
                _overlays[plot.Id] = overlay;
                _root.AddChild(overlay);
            }
            RefreshRects();
        }
        _panel.BuildingChosen += Choose;
        _panel.ClearRequested += ClearPlans;
        _panel.UndoRequested += UndoLast;
        _panel.ExitRequested += () => SetActive(false);
        _panel.Root.Visible = false;
        _slots.Mount(SlotName.Hud, _panel.Root);
        _tag = new PlacementTag(_theme) { Name = "PlacementTag" };
        _slots.Mount(SlotName.Notification, _tag);
        // 地图模式：M 键轮换常规 / 归属 / 热区，左下角图例。
        _slots.Mount(SlotName.Hud, _legendRoot);
        _legend.Apply(_overlays.Values, planning: false);
        _root.AddChild(HotkeyListener.Create("MapModeHotkeys", _slots, OnHotkey));
        context.Provide<ICityPlanningUi>(this);
    }

    private bool OnHotkey(Key key)
    {
        if (key != Key.M || _stage.City is null || Active) return false;
        _legend.Cycle();
        _legend.Apply(_overlays.Values, planning: false);
        return true;
    }

    public void Dispose()
    {
        // 返回栈与镜头属于宿主与外壳层：会话在规划模式里结束时，必须把登记的返回项出栈、把旋转键还给镜头。
        _backChoice?.Dispose();
        _backActive?.Dispose();
        (_backChoice, _backActive) = (null, null);
        _camera?.SuppressRotateKeys(false);
        if (_panel is null) return;
        _slots.Unmount(_legendRoot);
        _slots.Unmount(_panel.Root);
        _slots.Unmount(_tag);
        if (GodotObject.IsInstanceValid(_root)) _root.QueueFree();
        ActiveChanged = null;
    }

    public void SetActive(bool active)
    {
        if (Active == active || _stage.City is null) return;
        Active = active;
        _panel.Root.Visible = active;
        _legendRoot.Visible = !active && _legend.Mode != MapMode.Neutral;
        _legend.Apply(_overlays.Values, planning: active);
        _backActive?.Dispose();
        _backActive = active ? _slots.PushBack(() => SetActive(false)) : null;
        if (active)
        {
            _selection.OpenConversation(null);
            UiKit.FadeIn(_panel.Root, _theme.ReduceMotion, UiTokens.MotionBase, 12f);
            _camera.FocusOn(_stage.City.Center + new Vector3(0, 6, 0), 420f);
            _panel.SetStatus(_text.T("planning.choose"), PlanningLevel.Info);
        }
        else
        {
            Choose(null);
            _panel.ClearChoice();
        }
        ActiveChanged?.Invoke(active);
    }

    private Color OwnerColor(string owner) => owner == "commons" ? new Color(0.74f, 0.78f, 0.8f) : _theme.FactionColor(owner);

    private string OwnerName(string owner) => owner == "commons" ? _text.T("faction.commons") : _names.Faction(owner);

    private static ShaderMaterial Hologram(Color tint)
    {
        var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_hologram.gdshader") };
        material.SetShaderParameter("tint", tint);
        return material;
    }

    private static void ApplyMaterial(Node node, Material material)
    {
        foreach (var geometry in NodeWalk.Collect<GeometryInstance3D>(node))
        {
            // 预览每帧都会套一次材质：已是同一材质时不重写（避免逐帧触发渲染状态更新）。
            if (geometry.MaterialOverride == material) continue;
            geometry.MaterialOverride = material;
            geometry.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        }
    }

    /// <summary>每帧：按镜头距离淡显叠加层；规划模式下更新摆放预览。</summary>
    internal void Tick(double delta)
    {
        if (_stage.City is not { } city) return;
        var distance = _camera.Camera.GlobalPosition.DistanceTo(city.Center);
        // 叠加层平时只在拉近到街区时淡显（≤ 260 m），规划模式与地图模式全显；夜里由着色器再压暗线条，避免抢走灯光。
        var target = Active ? 1f : _legend.Mode != MapMode.Neutral ? 0.85f : 0.3f * (1f - Mathf.SmoothStep(180f, 300f, distance));
        var next = _strength < 0 ? target : Mathf.MoveToward(_strength, target, (float)delta * 2.5f);
        if (!Mathf.IsEqualApprox(next, _strength))
        {
            _strength = next;
            foreach (var overlay in _overlays.Values) overlay.SetStrength(_strength);
        }
        if (Active) UpdateHover(delta);
    }

    /// <summary>世界节点：驱动每帧更新，并在规划模式下截获世界里的点击与摆放按键（界面上的点击不受影响）。</summary>
    private sealed partial class PlanningRoot(CityPlanningProvider owner) : Node3D
    {
        private Vector2 _rightDown;

        public override void _Process(double delta) => owner.Tick(delta);

        public override void _Input(InputEvent @event)
        {
            if (!owner.Active) return;
            var viewport = GetViewport();
            // 浏览状态：Delete / X 拆掉悬停中的本地规划。
            if (@event is InputEventKey { Pressed: true, Echo: false } del && owner._type is null && !owner._slots.TypingFocus
                && del.PhysicalKeycode is Key.Delete or Key.X && owner.DeleteHovered())
            {
                viewport.SetInputAsHandled();
                return;
            }
            if (@event is InputEventKey { Pressed: true } key && owner._type is not null && !owner._slots.TypingFocus)
            {
                // R：转 90°；Q/E：按住微调 15°（规划时接管镜头旋转键，免得一边转房子一边转镜头）。
                var step = key.PhysicalKeycode switch { Key.R when !key.Echo => 90f, Key.Q => -15f, Key.E => 15f, _ => 0f };
                if (step != 0f)
                {
                    owner.Rotate(step);
                    viewport.SetInputAsHandled();
                    return;
                }
                if (key.PhysicalKeycode == Key.Z && key.CtrlPressed && !key.Echo)
                {
                    owner.UndoLast();
                    viewport.SetInputAsHandled();
                    return;
                }
            }
            // 右键单击（不拖动）取消当前选择；拖动仍交给镜头平移。
            if (@event is InputEventMouseButton { ButtonIndex: MouseButton.Right } right && owner._type is not null)
            {
                if (right.Pressed) _rightDown = right.Position;
                else if (right.Position.DistanceTo(_rightDown) < 6f && viewport.GuiGetHoveredControl() is null) owner._slots.HandleBack();
                return;
            }
            // Shift + 滚轮：转动建筑（不缩放镜头）。
            if (@event is InputEventMouseButton { Pressed: true, ShiftPressed: true } wheel && owner._type is not null
                && wheel.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown && viewport.GuiGetHoveredControl() is null)
            {
                owner.Rotate(wheel.ButtonIndex == MouseButton.WheelUp ? 15f : -15f);
                viewport.SetInputAsHandled();
                return;
            }
            if (@event is InputEventMouseButton { ButtonIndex: MouseButton.Left } click && viewport.GuiGetHoveredControl() is null)
            {
                if (owner._type is null)
                {
                    // 浏览状态：单击悬停中的本地规划把它拿起来移动。
                    if (click.Pressed && owner.PickUpHovered()) viewport.SetInputAsHandled();
                    return;
                }
                // 按下记起点，松开时：拖出了一排就放下整排，否则放下一座（放下后保留建筑类型，便于继续摆）。
                if (click.Pressed) owner.BeginDrag();
                else owner.EndDrag();
                viewport.SetInputAsHandled();
            }
        }
    }
}
