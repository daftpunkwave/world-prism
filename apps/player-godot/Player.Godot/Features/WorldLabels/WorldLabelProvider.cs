/*
 * 核心职责：会话层世界标签 provider——在 3D 场景上方投影显示地点名牌（宋体地名 + 在场人物/队伍计数，下方细引线落到锚点）、
 *          外域据点名牌（阵营眉题 + 地名，阵营色刻记，点击飞往）与人物名签（派系色菱形 + 名字，拉近时显示），随相机高度淡入淡出；
 *          选中地点的名牌带琥珀刻记。
 * 交互契约：地点锚点来自舞台、人物位置来自场景呈现；文字来自投影显示名；点击地点名牌等同于选中该地点。
 * 约束与禁忌：标签不遮挡 HUD 与侧栏区域；被遮挡判定只做简单的屏幕外剔除，不读取世界数据之外的信息。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.WorldLabels;

public sealed class WorldLabelProvider : IClientProvider
{
    private LabelLayer? _layer;
    private UiSlots _slots = null!;
    private readonly List<IDisposable> _subscriptions = [];

    public void Start(ProviderContext context)
    {
        var session = context.Require<ISessionServices>(CapabilityIds.Session);
        var stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        var camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        var theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        var scene = context.Require<IScenePresentation>(CapabilityIds.ScenePresentation);
        var selection = context.Require<ISelectionPort>(CapabilityIds.Selection);
        var text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _slots = context.Slots;
        _layer = new LabelLayer(stage, camera, theme, scene, selection) { Name = "WorldLabels" };
        _layer.AddLandmarks(text);
        _layer.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _layer.MouseFilter = Control.MouseFilterEnum.Ignore;
        _slots.Mount(SlotName.Overlay, _layer);
        _subscriptions.Add(session.Projection.Subscribe(_layer.Apply));
        _subscriptions.Add(selection.Subscribe(_layer.ApplySelection));
        if (session.Projection.Current is { } state) _layer.Apply(state);
    }

    public void Dispose()
    {
        foreach (var subscription in _subscriptions) subscription.Dispose();
        if (_layer is not null) _slots.Unmount(_layer);
    }
}

public sealed partial class LabelLayer(IWorldStage stage, ICameraPort camera, IUiTheme theme, IScenePresentation scene, ISelectionPort selection) : Control
{
    private readonly Dictionary<string, SitePlate> _sites = new(StringComparer.Ordinal);
    // 人名标签与其选择目标（目标在创建时建好，逐帧查询位置时不再新建）。
    private readonly Dictionary<string, (Control Label, SelectionTarget Target)> _people = new(StringComparer.Ordinal);
    private readonly List<(WorldLandmark Landmark, SitePlate Plate)> _landmarks = [];

    /// <summary>外域据点名牌：阵营眉题 + 地名，阵营色刻记；点击让镜头飞往据点。</summary>
    public void AddLandmarks(ILocalizer text)
    {
        foreach (var landmark in stage.Landmarks)
        {
            var item = landmark;
            var plate = SitePlate.Create(theme, text.T(landmark.NameKey), () => camera.FocusOn(item.Focus, item.Radius * 2.4f),
                text.T("world.camp." + landmark.FactionId), theme.FactionColor(landmark.FactionId));
            AddChild(plate);
            _landmarks.Add((landmark, plate));
        }
    }

    public void Apply(ProjectionState state)
    {
        var projection = state.Projection;
        Visible = projection.Campaign is not null;
        foreach (var node in projection.Map.Nodes)
        {
            if (!_sites.TryGetValue(node.NodeId, out var plate))
            {
                var nodeId = node.NodeId;
                plate = SitePlate.Create(theme, node.Name, () =>
                {
                    selection.Select(new SelectionTarget(SelectionKind.Node, nodeId));
                    if (stage.Sites.TryGetValue(nodeId, out var site)) camera.FocusOn(site.Focus, site.HitRadius * 2.6f);
                });
                AddChild(plate);
                _sites[node.NodeId] = plate;
            }
            plate.SetCounts(projection.Characters.Count(c => c.NodeId == node.NodeId), projection.Teams.Count(t => t.NodeId == node.NodeId));
        }
        foreach (var person in projection.Characters)
        {
            if (_people.ContainsKey(person.AgentId)) continue;
            var color = theme.FactionColor(person.FactionId);
            var label = UiKit.Text(theme, person.Name, UiFontRole.SansStrong, UiTokens.SizeLabel + 1, color.Lightened(0.45f));
            label.AddThemeConstantOverride("outline_size", 6);
            label.AddThemeColorOverride("font_outline_color", new Color(0.02f, 0.03f, 0.04f, 0.85f));
            var tag = UiKit.Row(UiKit.Scaled(theme, 5), new Diamond { Tint = color, CustomMinimumSize = new Vector2(8, 8) }, label);
            tag.MouseFilter = MouseFilterEnum.Ignore;
            AddChild(tag);
            _people[person.AgentId] = (tag, new SelectionTarget(SelectionKind.Character, person.AgentId));
        }
        ApplySelection(selection.Current);
    }

    public void ApplySelection(SelectionTarget? target)
    {
        foreach (var (nodeId, plate) in _sites) plate.Selected = target is { Kind: SelectionKind.Node } && target.Id == nodeId;
    }

    private readonly List<Rect2> _placed = [];

    public override void _Process(double delta)
    {
        if (!Visible) return;
        var cam = camera.Camera;
        var height = cam.GlobalPosition.Y;
        var viewport = GetViewportRect().Size;
        var siteAlpha = Mathf.Clamp((height - 30f) / 60f, 0.3f, 1f);
        // 按优先级放置：选中的地点 > 其余地点 > 人名 > 外域名牌；后放的与已放的相交时先尝试上移一档，仍相交就隐藏。
        _placed.Clear();
        // 两遍代替每帧排序：先放选中的地点（不避让），再放其余地点。
        foreach (var pass in SelectedFirst)
            foreach (var (nodeId, plate) in _sites)
            {
                if (plate.Selected != pass || !stage.Sites.TryGetValue(nodeId, out var site)) continue;
                Place(plate, site.Label, viewport, cam, plate.Selected ? 1f : siteAlpha, theme, avoid: !plate.Selected);
            }
        // 人名只在拉近时出现（相机高度 < 260 m 开始淡入）。
        var nearAlpha = Mathf.Clamp((260f - height) / 80f, 0f, 1f);
        foreach (var (agentId, (label, target)) in _people)
        {
            var position = scene.ActorPosition(target);
            if (position is null || nearAlpha <= 0.01f)
            {
                label.Visible = false;
                continue;
            }
            Place(label, position.Value + new Vector3(0, 2.3f, 0), viewport, cam, nearAlpha, theme, avoid: true);
        }
        foreach (var (landmark, plate) in _landmarks)
        {
            // 外域名牌在远景时更显眼，拉近到街区时退为弱化。
            var distance = cam.GlobalPosition.DistanceTo(landmark.Label);
            Place(plate, landmark.Label, viewport, cam, Mathf.Clamp(distance / 600f, 0.35f, 0.92f), theme, avoid: true);
        }
    }

    /// <summary>把控件底边中点放到锚点的屏幕投影上；离开可视区（含 HUD 与侧栏区域）时隐藏；avoid 时与已放置的标签做避让。</summary>
    private void Place(Control control, Vector3 world, Vector2 viewport, Camera3D cam, float alpha, IUiTheme theme, bool avoid)
    {
        if (cam.IsPositionBehind(world))
        {
            control.Visible = false;
            return;
        }
        var screen = cam.UnprojectPosition(world);
        var size = control.GetCombinedMinimumSize();
        control.Size = size;
        var position = screen - new Vector2(size.X / 2, size.Y);
        var top = UiTokens.HudTop + UiKit.Scaled(theme, UiTokens.HudHeight);
        var right = viewport.X - camera.Obstruction(Side.Right);
        var inside = position.X > -size.X * 0.5f && position.Y > top && position.X + size.X < right && position.Y < viewport.Y;
        if (inside && avoid)
        {
            var rect = new Rect2(position, size).Grow(-2f);
            if (Overlaps(rect))
            {
                var lifted = rect with { Position = rect.Position - new Vector2(0, size.Y * 0.9f) };
                if (Overlaps(lifted)) inside = false;
                else position.Y -= size.Y * 0.9f;
            }
        }
        control.Visible = inside;
        if (!inside) return;
        _placed.Add(new Rect2(position, size));
        control.Position = position.Round();
        control.Modulate = control.Modulate with { A = alpha };
    }

    private static readonly bool[] SelectedFirst = [true, false];

    private bool Overlaps(Rect2 rect)
    {
        foreach (var other in _placed)
            if (other.Intersects(rect)) return true;
        return false;
    }

    /// <summary>地点名牌：小玻璃牌 + 引线 + 锚点。</summary>
    private sealed partial class SitePlate : VBoxContainer
    {
        private GlassFrame _plate = null!;
        private Label? _people;
        private Label? _teams;
        private bool _selected;

        public bool Selected
        {
            get => _selected;
            set
            {
                if (_selected == value) return;
                _selected = value;
                _plate.Decor.Marks = value ? FrameMarks.Feature | FrameMarks.AccentTick : FrameMarks.Standard;
                _plate.Decor.Accent = UiTokens.Sodium;
                _leader.QueueRedraw();
            }
        }

        private Leader _leader = null!;

        public static SitePlate Create(IUiTheme theme, string name, Action onClick, string? kicker = null, Color? accent = null)
        {
            int S(int px) => UiKit.Scaled(theme, px);
            var root = new SitePlate { MouseFilter = MouseFilterEnum.Ignore, Alignment = AlignmentMode.Center };
            root.AddThemeConstantOverride("separation", 0);
            var plate = UiKit.GlassPanel(theme, GlassTone.Raised, blur: false, marks: FrameMarks.Standard, padH: 12, padV: 7);
            plate.MouseDefaultCursorShape = CursorShape.PointingHand;
            plate.SizeFlagsHorizontal = SizeFlags.ShrinkCenter;
            plate.GuiInput += input =>
            {
                if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true }) onClick();
            };
            var title = UiKit.Title(theme, name, UiTokens.SizeSmall + 1, strong: true);
            Control heading = title;
            if (kicker is not null)
            {
                var tint = accent ?? UiTokens.TextSecondary;
                heading = UiKit.Column(0, UiKit.Kicker(theme, kicker, tint.Lightened(0.2f), UiTokens.SizeMicro - 1), title);
            }
            if (kicker is null)
            {
                root._people = UiKit.Mono(theme, "0", UiTokens.TextSecondary, UiTokens.SizeMicro);
                root._teams = UiKit.Mono(theme, "0", UiTokens.TextSecondary, UiTokens.SizeMicro);
                var counts = UiKit.Row(S(4), UiIcons.View(IconGlyph.Person, S(13), UiTokens.TextMuted), root._people, UiKit.Gap(S(4)),
                    UiIcons.View(IconGlyph.Team, S(13), UiTokens.TextMuted), root._teams);
                plate.AddChild(UiKit.Row(S(10), heading, Rule.Upright(S(16)), counts));
            }
            else plate.AddChild(heading);
            if (accent is { } mark)
            {
                plate.Decor.Marks = FrameMarks.Standard | FrameMarks.LeftBar;
                plate.Decor.Accent = mark;
            }
            root._plate = plate;
            root.AddChild(plate);
            root._leader = new Leader { CustomMinimumSize = new Vector2(S(12), S(22)), SizeFlagsHorizontal = SizeFlags.ShrinkCenter, Plate = root };
            root.AddChild(root._leader);
            return root;
        }

        public void SetCounts(int people, int teams)
        {
            if (_people is null || _teams is null) return;
            _people.Text = people.ToString();
            _teams.Text = teams.ToString();
            _people.AddThemeColorOverride("font_color", people > 0 ? UiTokens.TextPrimary : UiTokens.TextMuted);
            _teams.AddThemeColorOverride("font_color", teams > 0 ? UiTokens.TextPrimary : UiTokens.TextMuted);
        }

        /// <summary>引线：从名牌底边垂到锚点的细线 + 菱形锚点；选中时为琥珀色。</summary>
        private sealed partial class Leader : Control
        {
            public SitePlate? Plate { get; set; }

            public Leader()
            {
                MouseFilter = MouseFilterEnum.Ignore;
            }

            public override void _Draw()
            {
                var selected = Plate?.Selected == true;
                var color = selected ? UiTokens.Sodium : UiTokens.Bracket with { A = 0.7f };
                var x = Size.X / 2f;
                DrawLine(new Vector2(x, 0), new Vector2(x, Size.Y - 4), color, 1f);
                var tip = new Vector2(x, Size.Y - 3);
                DrawColoredPolygon([tip + new Vector2(0, -3), tip + new Vector2(3, 0), tip + new Vector2(0, 3), tip + new Vector2(-3, 0)], color);
            }
        }
    }

    /// <summary>人物名签前的派系色菱形。</summary>
    private sealed partial class Diamond : Control
    {
        public Color Tint { get; set; }

        public Diamond()
        {
            MouseFilter = MouseFilterEnum.Ignore;
            SizeFlagsVertical = SizeFlags.ShrinkCenter;
        }

        public override void _Draw()
        {
            var c = Size / 2f;
            var r = Mathf.Min(Size.X, Size.Y) / 2f;
            DrawColoredPolygon([c + new Vector2(0, -r), c + new Vector2(r, 0), c + new Vector2(0, r), c + new Vector2(-r, 0)], Tint);
        }
    }
}
