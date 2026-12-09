/*
 * 核心职责：外壳层镜头 provider——斜俯视轨道相机：默认俯角约 45°（可在 30°–60° 调整）、360° 水平旋转、从全城到街区的连续缩放、
 *          WASD/边缘/右键拖动平移、平滑飞向焦点与返回上一个焦点；登录前提供缓慢环绕的展示模式；
 *          焦点限制在舞台给出的不规则可玩边界内（越界时投影到最近的边），地图边缘由远山与海面收束而不是方形边。
 * 交互契约：实现 ICameraPort；镜头速度来自偏好；减少动效时飞行改为短时过渡并关闭展示环绕；鼠标在界面上时不响应滚轮与拖动。
 * 约束与禁忌：镜头只改变视口，不读取世界数据、不改变命令目标；不做第一人称或贴地行走。
 */
using System;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Camera;

public sealed class ObliqueCameraProvider : IClientProvider, ICameraPort
{
    private CameraRig? _rig;
    private IDisposable? _subscription;

    public Camera3D Camera => _rig!.Camera;

    public void Start(ProviderContext context)
    {
        var stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        var preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _rig = new CameraRig(stage, context.Slots) { Name = "CameraRig" };
        context.WorldRoot.AddChild(_rig);
        _rig.ApplyPreferences(preferences.Current);
        _subscription = preferences.Subscribe(_rig.ApplyPreferences);
        context.Provide<ICameraPort>(this);
    }

    public void FocusOn(Vector3 target, float? distance = null) => _rig?.FlyTo(target, distance);

    public void ReturnToPreviousFocus() => _rig?.ReturnToPrevious();

    public void SetAttractMode(bool enabled)
    {
        if (_rig is not null) _rig.AttractMode = enabled;
    }

    public void Zoom(float factor) => _rig?.Zoom(factor);

    public void ResetView() => _rig?.ResetView();

    public void SetObstruction(string owner, Side side, float pixels)
    {
        if (_rig is null) return;
        var before = _rig.Obstruction(side);
        _rig.SetObstruction(owner, side, pixels);
        if (!Mathf.IsEqualApprox(before, _rig.Obstruction(side))) ObstructionChanged?.Invoke();
    }

    public float Obstruction(Side side) => _rig?.Obstruction(side) ?? 0f;

    public event Action? ObstructionChanged;

    public void SuppressRotateKeys(bool suppressed)
    {
        if (_rig is not null) _rig.RotateKeysSuppressed = suppressed;
    }

    public void Dispose()
    {
        _subscription?.Dispose();
        _rig?.QueueFree();
    }
}

public sealed partial class CameraRig : Node3D
{
    private const float MinDistance = 28f;
    private const float MaxDistance = 2200f;
    private const float MinPitch = 30f;
    private const float MaxPitch = 64f;
    private readonly IWorldStage _stage;
    private readonly UiSlots _slots;
    private Vector3 _focus;
    private Vector3 _focusTarget;
    private float _distance = 320f;
    private float _distanceTarget = 320f;
    private float _yaw = -28f;
    private float _yawTarget = -28f;
    private float _pitch = 46f;
    private float _pitchTarget = 46f;
    private Vector3? _previousFocus;
    private float _previousDistance;
    private bool _dragPan;
    private bool _dragRotate;
    private float _speed = 1f;
    private bool _reduceMotion;
    private double _attractTime;
    private Vector2 _offset;

    public CameraRig(IWorldStage stage, UiSlots slots)
    {
        _stage = stage;
        _slots = slots;
        Camera = new Camera3D { Name = "Camera", Fov = 38f, Near = 0.5f, Far = 12000f, Current = true };
        Camera.Attributes = new CameraAttributesPractical { DofBlurFarEnabled = true, DofBlurFarDistance = 1600f, DofBlurFarTransition = 900f, DofBlurAmount = 0.06f };
    }

    public Camera3D Camera { get; }

    public bool AttractMode { get; set; }

    /// <summary>为 true 时 Q/E 不转镜头、Shift+滚轮不缩放（规划时让给建筑旋转）。</summary>
    public bool RotateKeysSuppressed { get; set; }

    private readonly System.Collections.Generic.Dictionary<string, (Side Side, float Pixels)> _obstructions = new();

    /// <summary>登记或撤销一块常驻面板占用的屏幕边距。</summary>
    public void SetObstruction(string owner, Side side, float pixels)
    {
        if (pixels <= 0f) _obstructions.Remove(owner);
        else _obstructions[owner] = (side, pixels);
    }

    /// <summary>某一边的最大占用（视口像素）。</summary>
    public float Obstruction(Side side)
    {
        var widest = 0f;
        foreach (var (registered, pixels) in _obstructions.Values)
            if (registered == side) widest = Mathf.Max(widest, pixels);
        return widest;
    }

    /// <summary>未被面板遮挡的屏幕区域（每边取最大占用）；没有登记时为 null，按整屏居中。</summary>
    private Rect2? ClearArea(Vector2 viewport)
    {
        if (_obstructions.Count == 0) return null;
        float left = 0, top = 0, right = 0, bottom = 0;
        foreach (var (side, pixels) in _obstructions.Values)
        {
            switch (side)
            {
                case Side.Left: left = Mathf.Max(left, pixels); break;
                case Side.Top: top = Mathf.Max(top, pixels); break;
                case Side.Right: right = Mathf.Max(right, pixels); break;
                default: bottom = Mathf.Max(bottom, pixels); break;
            }
        }
        return new Rect2(left, top, viewport.X - left - right, viewport.Y - top - bottom);
    }

    public void Zoom(float factor) => _distanceTarget = Mathf.Clamp(_distanceTarget * factor, MinDistance, MaxDistance);

    public void ResetView()
    {
        _previousFocus = _focusTarget;
        _previousDistance = _distanceTarget;
        _focusTarget = new Vector3(0, _stage.GroundHeight(Vector3.Zero) + 2f, 0);
        _distanceTarget = 320f;
        _yawTarget = -28f;
        _pitchTarget = 46f;
    }

    public override void _Ready()
    {
        AddChild(Camera);
        _focus = _focusTarget = new Vector3(0, 8, 0);
        UpdateTransform();
    }

    public void ApplyPreferences(PlayerPreferences preferences)
    {
        _speed = (float)preferences.CameraSpeed;
        _reduceMotion = preferences.ReduceMotion;
    }

    public void FlyTo(Vector3 target, float? distance)
    {
        _previousFocus = _focusTarget;
        _previousDistance = _distanceTarget;
        _focusTarget = target;
        if (distance is { } d) _distanceTarget = Mathf.Clamp(d, MinDistance, MaxDistance);
        AttractMode = false;
    }

    public void ReturnToPrevious()
    {
        if (_previousFocus is not { } previous) return;
        (_focusTarget, _previousFocus) = (previous, _focusTarget);
        (_distanceTarget, _previousDistance) = (_previousDistance, _distanceTarget);
    }

    public override void _UnhandledInput(InputEvent @event)
    {
        if (AttractMode) return;
        switch (@event)
        {
            case InputEventMouseButton { ShiftPressed: true } when RotateKeysSuppressed:
                break;
            case InputEventMouseButton { ButtonIndex: MouseButton.WheelUp, Pressed: true }:
                _distanceTarget = Mathf.Clamp(_distanceTarget * 0.88f, MinDistance, MaxDistance);
                GetViewport().SetInputAsHandled();
                break;
            case InputEventMouseButton { ButtonIndex: MouseButton.WheelDown, Pressed: true }:
                _distanceTarget = Mathf.Clamp(_distanceTarget / 0.88f, MinDistance, MaxDistance);
                GetViewport().SetInputAsHandled();
                break;
            case InputEventMouseButton { ButtonIndex: MouseButton.Right } right:
                _dragPan = right.Pressed;
                break;
            case InputEventMouseButton { ButtonIndex: MouseButton.Middle } middle:
                _dragRotate = middle.Pressed;
                break;
            case InputEventMouseMotion motion when _dragPan:
                Pan(-motion.Relative * _distanceTarget * 0.0016f);
                break;
            case InputEventMouseMotion motion when _dragRotate:
                _yawTarget -= motion.Relative.X * 0.3f;
                _pitchTarget = Mathf.Clamp(_pitchTarget + (motion.Relative.Y * 0.2f), MinPitch, MaxPitch);
                break;
        }
    }

    public override void _Process(double delta)
    {
        var dt = (float)delta;
        if (AttractMode && !_reduceMotion)
        {
            _attractTime += delta;
            _yawTarget -= dt * 2.2f;
            _distanceTarget = 520f + (90f * Mathf.Sin((float)_attractTime * 0.12f));
            _focusTarget = new Vector3(0, 8, 0);
        }
        else if (!AttractMode && !_slots.TypingFocus)
        {
            var move = new Vector2(Input.GetAxis(Actions.PanLeft, Actions.PanRight), Input.GetAxis(Actions.PanForward, Actions.PanBack));
            if (move != Vector2.Zero) Pan(move * dt * _distanceTarget * 0.9f * _speed);
            var rotate = RotateKeysSuppressed ? 0f : Input.GetAxis(Actions.RotateLeft, Actions.RotateRight);
            _yawTarget += rotate * dt * 70f * _speed;
        }

        var follow = _reduceMotion ? 1f : 1f - Mathf.Exp(-dt * 6f);
        _focus = _focus.Lerp(_focusTarget, follow);
        _distance = Mathf.Lerp(_distance, _distanceTarget, follow);
        _yaw = Mathf.Lerp(_yaw, _yawTarget, follow);
        _pitch = Mathf.Lerp(_pitch, _pitchTarget, follow);
        UpdateTransform();
    }

    /// <summary>镜头输入动作名（project.godot 的 InputMap）：缓存为 StringName，每帧查询时不再从字符串转换。</summary>
    private static class Actions
    {
        public static readonly StringName PanLeft = "camera_pan_left";
        public static readonly StringName PanRight = "camera_pan_right";
        public static readonly StringName PanForward = "camera_pan_forward";
        public static readonly StringName PanBack = "camera_pan_back";
        public static readonly StringName RotateLeft = "camera_rotate_left";
        public static readonly StringName RotateRight = "camera_rotate_right";
    }

    private void Pan(Vector2 screenDelta)
    {
        var yaw = Mathf.DegToRad(_yaw);
        var right = new Vector3(Mathf.Cos(yaw), 0, -Mathf.Sin(yaw));
        var forward = new Vector3(Mathf.Sin(yaw), 0, Mathf.Cos(yaw));
        var target = _focusTarget + (right * screenDelta.X) + forward * screenDelta.Y;
        var clamped = ClampToBounds(new Vector2(target.X, target.Z));
        target.X = clamped.X;
        target.Z = clamped.Y;
        target.Y = _stage.GroundHeight(target) + 2f;
        _focusTarget = target;
    }

    /// <summary>把焦点限制在可玩多边形内：点在外侧时取多边形边上的最近点。</summary>
    private Vector2 ClampToBounds(Vector2 point)
    {
        var bounds = _stage.PlayBounds;
        if (bounds.Count < 3 || Geometry2D.IsPointInPolygon(point, [.. bounds])) return point;
        var best = point;
        var bestDistance = float.MaxValue;
        for (var i = 0; i < bounds.Count; i++)
        {
            var candidate = Geometry2D.GetClosestPointToSegment(point, bounds[i], bounds[(i + 1) % bounds.Count]);
            var distance = candidate.DistanceSquaredTo(point);
            if (distance < bestDistance)
            {
                bestDistance = distance;
                best = candidate;
            }
        }
        return best;
    }

    private void UpdateTransform()
    {
        var yaw = Mathf.DegToRad(_yaw);
        var pitch = Mathf.DegToRad(_pitch);
        var offset = new Vector3(Mathf.Sin(yaw) * Mathf.Cos(pitch), Mathf.Sin(pitch), Mathf.Cos(yaw) * Mathf.Cos(pitch)) * _distance;
        Camera.GlobalPosition = _focus + offset;
        Camera.LookAt(_focus, Vector3.Up);
        // 面板避让：把焦点放到未遮挡区域的中心（相机平移，不改变朝向与透视）。
        var viewport = GetViewport()?.GetVisibleRect().Size ?? new Vector2(1920, 1080);
        var target = Vector2.Zero;
        if (ClearArea(viewport) is { } clear && clear.Size.X > 100 && clear.Size.Y > 100)
        {
            var perPixel = 2f * _distance * Mathf.Tan(Mathf.DegToRad(Camera.Fov * 0.5f)) / viewport.Y;
            var center = clear.GetCenter();
            target = new Vector2(((viewport.X * 0.5f) - center.X) * perPixel, (center.Y - (viewport.Y * 0.5f)) * perPixel);
        }
        _offset = _reduceMotion ? target : _offset.Lerp(target, 0.12f);
        Camera.HOffset = _offset.X;
        Camera.VOffset = _offset.Y;
        // 拉近时缩短远景景深，突出街区；拉远时远景保持清晰便于读图。
        if (Camera.Attributes is CameraAttributesPractical attributes) attributes.DofBlurFarDistance = Mathf.Lerp(380f, 5200f, Mathf.Clamp(_distance / 900f, 0f, 1f));
    }
}
