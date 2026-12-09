/*
 * 核心职责：会话层拾取 provider——把屏幕点击与悬停转换为稳定 ID 的选择意图：人物（agentId）、队伍（teamId）、道路（roadId）与地点（nodeId）；
 *          悬停时高亮对象（经 ISelectionPort.Hover）并在指针旁显示一张小提示卡（名字、派系或地点、按对象类型给出操作提示）。
 * 交互契约：射线先测人物与队伍的拾取体，再测道路，最后按命中地面点落在哪个地点的命中半径内选择地点。
 *          单击人物/队伍：选中并让镜头飞过去；双击人物：打开对话；单击地点：选中并飞过去，双击地点：再拉近；
 *          单击空地：取消选择；双击空地：返回上一个焦点。悬停检测按 20 Hz 节流；界面控件消费了事件或指针在界面上时不会触发拾取与提示。
 *          镜头热键：F 聚焦当前选择、H 回城、Z/X 拉近/拉远、Backspace 返回上一处（打字或有弹窗时不响应）。
 * 约束与禁忌：拾取只产生选择意图，不提交任何命令；相机变化不会改变已选的世界目标；提示只显示投影公开字段。
 */
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Picking;

public sealed class ScenePickingProvider : IClientProvider
{
    private PickingNode? _node;
    private UiSlots _slots = null!;

    public void Start(ProviderContext context)
    {
        var camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        var stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        var selection = context.Require<ISelectionPort>(CapabilityIds.Selection);
        var presentation = context.Require<IScenePresentation>(CapabilityIds.ScenePresentation);
        var session = context.Require<ISessionServices>(CapabilityIds.Session);
        var theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        var text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _slots = context.Slots;
        var tip = new HoverTip(theme, text, session) { Name = "HoverTip" };
        _slots.Mount(SlotName.Notification, tip);
        _node = new PickingNode(camera, stage, selection, presentation, tip, _slots) { Name = "ScenePicking" };
        context.WorldRoot.AddChild(_node);
        _node.AddChild(HotkeyListener.Create("CameraHotkeys", _slots, _node.OnHotkey));
    }

    public void Dispose()
    {
        if (_node is not null)
        {
            _slots.Unmount(_node.Tip);
            _node.QueueFree();
        }
    }
}

public sealed partial class PickingNode(ICameraPort camera, IWorldStage stage, ISelectionPort selection, IScenePresentation presentation, HoverTip tip,
    UiSlots slots) : Node
{
    private const float RayLength = 6000f;
    private Vector2 _mouse;
    private bool _mouseMoved;
    private double _hoverTimer;

    public HoverTip Tip => tip;

    public override void _UnhandledInput(InputEvent @event)
    {
        if (@event is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true } click && !slots.ModalOpen)
        {
            var hit = Pick(click.Position);
            if (click.DoubleClick)
            {
                switch (hit?.Kind)
                {
                    case SelectionKind.Character:
                        selection.OpenConversation(hit.Id);
                        break;
                    case SelectionKind.Node when stage.Sites.TryGetValue(hit.Id, out var close):
                        camera.FocusOn(close.Focus, close.HitRadius * 1.1f);
                        break;
                    case null:
                        camera.ReturnToPreviousFocus();
                        break;
                }
                GetViewport().SetInputAsHandled();
                return;
            }
            if (hit is null)
            {
                selection.Select(null);
                return;
            }
            selection.Select(hit);
            FocusOn(hit);
            GetViewport().SetInputAsHandled();
        }
        else if (@event is InputEventMouseMotion motion)
        {
            _mouse = motion.Position;
            _mouseMoved = true;
        }
    }

    public override void _Process(double delta)
    {
        // 鼠标停住后打开弹窗，或移动到会消费鼠标事件的界面上，也必须清掉世界提示；不能等下一次世界鼠标移动。
        if (tip.IsShown && (slots.ModalOpen || GetViewport().GuiGetHoveredControl() is not null))
        {
            Clear();
            _mouseMoved = false;
            return;
        }
        _hoverTimer -= delta;
        if (!_mouseMoved || _hoverTimer > 0) return;
        _hoverTimer = 0.05;
        _mouseMoved = false;
        if (GetViewport().GuiGetHoveredControl() is not null || slots.ModalOpen)
        {
            Clear();
            return;
        }
        var hover = Pick(_mouse);
        selection.Hover(hover is { Kind: SelectionKind.Character or SelectionKind.Team } ? hover : null);
        Input.SetDefaultCursorShape(hover is null ? Input.CursorShape.Arrow : Input.CursorShape.PointingHand);
        tip.Show(hover, _mouse);
    }

    /// <summary>镜头飞向选择对象：人物与队伍按展示位置近景，地点按命中半径取景。</summary>
    private void FocusOn(SelectionTarget target)
    {
        if (target.Kind == SelectionKind.Node)
        {
            if (stage.Sites.TryGetValue(target.Id, out var site)) camera.FocusOn(site.Focus);
            return;
        }
        if (presentation.ActorPosition(target) is { } position) camera.FocusOn(position + (Vector3.Up * 1.4f), target.Kind == SelectionKind.Character ? 70f : 110f);
    }

    public bool OnHotkey(Key key)
    {
        switch (key)
        {
            case Key.F when selection.Current is { } current:
                FocusOn(current);
                return true;
            case Key.H:
                camera.ResetView();
                return true;
            case Key.Z:
                camera.Zoom(0.8f);
                return true;
            case Key.X:
                camera.Zoom(1.25f);
                return true;
            case Key.Backspace:
                camera.ReturnToPreviousFocus();
                return true;
            default:
                return false;
        }
    }

    private void Clear()
    {
        selection.Hover(null);
        Input.SetDefaultCursorShape(Input.CursorShape.Arrow);
        tip.Show(null, _mouse);
    }

    private SelectionTarget? Pick(Vector2 screen)
    {
        var cam = camera.Camera;
        var space = cam.GetWorld3D().DirectSpaceState;
        var origin = cam.ProjectRayOrigin(screen);
        var end = origin + (cam.ProjectRayNormal(screen) * RayLength);

        var actors = space.IntersectRay(PhysicsRayQueryParameters3D.Create(origin, end, StageCollisionLayers.Actors));
        if (actors.Count > 0 && actors["collider"].AsGodotObject() is Node actor)
        {
            if (actor.HasMeta(PickMeta.AgentId)) return new SelectionTarget(SelectionKind.Character, actor.GetMeta(PickMeta.AgentId).AsString());
            if (actor.HasMeta(PickMeta.TeamId)) return new SelectionTarget(SelectionKind.Team, actor.GetMeta(PickMeta.TeamId).AsString());
        }
        var world = space.IntersectRay(PhysicsRayQueryParameters3D.Create(origin, end, StageCollisionLayers.World | StageCollisionLayers.Roads));
        if (world.Count == 0) return null;
        var point = (Vector3)world["position"];
        SiteAnchor? nearest = null;
        var best = float.MaxValue;
        foreach (var site in stage.Sites.Values)
        {
            var distance = new Vector2(point.X - site.Center.X, point.Z - site.Center.Z).Length();
            if (distance < site.HitRadius && distance < best)
            {
                best = distance;
                nearest = site;
            }
        }
        if (nearest is not null) return new SelectionTarget(SelectionKind.Node, nearest.NodeId);
        if (world["collider"].AsGodotObject() is Node road && road.HasMeta(PickMeta.RoadId))
            return new SelectionTarget(SelectionKind.Node, ClosestSiteToRoad(point));
        return null;
    }

    private string ClosestSiteToRoad(Vector3 point)
    {
        var bestId = string.Empty;
        var best = float.MaxValue;
        foreach (var site in stage.Sites.Values)
        {
            var distance = point.DistanceTo(site.Center);
            if (distance < best)
            {
                best = distance;
                bestId = site.NodeId;
            }
        }
        return bestId;
    }
}

/// <summary>指针旁的小提示卡：名字（宋体）+ 一行说明 + 操作提示；跟随指针并避开屏幕边缘。</summary>
public sealed partial class HoverTip : Control
{
    private readonly IUiTheme _theme;
    private readonly ILocalizer _text;
    private readonly ISessionServices _session;
    private readonly ProjectionText _names;
    private GlassFrame _card = null!;
    private Label _title = null!;
    private Label _detail = null!;
    private Label _hint = null!;
    private SelectionTarget? _current;

    public HoverTip(IUiTheme theme, ILocalizer text, ISessionServices session)
    {
        _theme = theme;
        _text = text;
        _session = session;
        _names = new ProjectionText(text);
        MouseFilter = MouseFilterEnum.Ignore;
        SetAnchorsPreset(LayoutPreset.FullRect);
    }

    public override void _Ready()
    {
        _card = UiKit.GlassPanel(_theme, GlassTone.Raised, blur: false, marks: FrameMarks.Standard | FrameMarks.LeftBar, padH: 0, padV: 0);
        _card.SetPadding(UiKit.Scaled(_theme, 14), UiKit.Scaled(_theme, 8), UiKit.Scaled(_theme, 14), UiKit.Scaled(_theme, 9));
        _card.MouseFilter = MouseFilterEnum.Ignore;
        _title = UiKit.Title(_theme, string.Empty, UiTokens.SizeSmall + 1, strong: true);
        _detail = UiKit.Small(_theme, string.Empty, UiTokens.TextSecondary, false);
        _hint = UiKit.Text(_theme, _text.T("hover.hint"), UiFontRole.Sans, UiTokens.SizeMicro, UiTokens.TextMuted);
        _card.AddChild(UiKit.Column(UiKit.Scaled(_theme, 2), _title, _detail, _hint));
        _card.Visible = false;
        AddChild(_card);
    }

    public bool IsShown => IsInstanceValid(_card) && _card.Visible;

    public void Show(SelectionTarget? target, Vector2 mouse)
    {
        if (target is null || _session.Projection.Current?.Projection is not { } projection)
        {
            _card.Visible = false;
            _current = null;
            return;
        }
        if (!Equals(target, _current))
        {
            _current = target;
            var (title, detail, color) = Describe(projection, target);
            _title.Text = title;
            _detail.Text = detail;
            _detail.Visible = detail.Length > 0;
            _card.Decor.Accent = color;
            _hint.Text = _text.T(target.Kind switch
            {
                SelectionKind.Character => "hover.hint.person",
                SelectionKind.Node => "hover.hint.site",
                _ => "hover.hint",
            });
            _card.Size = Vector2.Zero;
        }
        _card.Visible = true;
        var size = _card.GetCombinedMinimumSize();
        var viewport = GetViewportRect().Size;
        var position = mouse + new Vector2(18, 20);
        if (position.X + size.X > viewport.X - 8) position.X = mouse.X - size.X - 14;
        if (position.Y + size.Y > viewport.Y - 8) position.Y = mouse.Y - size.Y - 14;
        _card.Position = position.Round();
    }

    private (string Title, string Detail, Color Color) Describe(Core.Protocol.PlayerProjection projection, SelectionTarget target)
    {
        switch (target.Kind)
        {
            case SelectionKind.Character when projection.Characters.FirstOrDefault(c => c.AgentId == target.Id) is { } person:
                var awaiting = projection.AwaitingReplyFrom.Contains(person.AgentId) ? " · " + _text.T("people.awaiting") : string.Empty;
                return (person.Name, $"{_names.Faction(person.FactionId)} · {person.Role}{awaiting}", _theme.FactionColor(person.FactionId));
            case SelectionKind.Team when projection.Teams.FirstOrDefault(t => t.TeamId == target.Id) is { } team:
                return (_names.Faction(team.OwnerFactionId), _names.TeamStatus(team.Status), _theme.FactionColor(team.OwnerFactionId));
            case SelectionKind.Node when projection.Map.Nodes.FirstOrDefault(n => n.NodeId == target.Id) is { } node:
                var people = projection.Characters.Count(c => c.NodeId == node.NodeId);
                return (node.Name, $"{string.Join(" · ", node.Facilities.Select(_names.Facility))} · {_text.Format("hover.people", people)}", UiTokens.Sodium);
            default:
                return (target.Id, string.Empty, UiTokens.TextSecondary);
        }
    }
}
