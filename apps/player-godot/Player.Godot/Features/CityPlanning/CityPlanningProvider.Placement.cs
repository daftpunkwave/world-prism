/*
 * 核心职责：城市规划的自由摆放——选择建筑后生成全息幽灵，按光标在弧形地块内自由移动，自动朝向最近的街并贴街、贴街角、对齐邻屋；
 *          R 转 90°、Q/E 或 Shift+滚轮微调 15°、按住 Alt 关闭吸附；左键放下（保留建筑类型以便成排摆放）、Ctrl+Z 撤销上一批。
 *          校验：占地不出地块、不与现有建筑或本地规划重叠、地面起伏，再按文档转述环带适宜与地块归属；
 *          光标旁的小签显示建筑名、吸附方式、校验结果与规则提示（热站覆盖哪几块地、是否凑成同类街区）；
 *          热站与防风墙预览时把会被提升热级的地块染成暖色。成排拖放、拿起移动与拆除在 CityPlanningProvider.Editing.cs。
 * 交互契约：与 CityPlanningProvider 主体共享状态；_existing 为布局给出的现有建筑占地，_planned 为本地规划（按批次记录，撤销整批）。
 * 约束与禁忌：只做本地预览，不提交任何意图；校验与提示不代表服务端许可。
 */
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public sealed partial class CityPlanningProvider
{
    private sealed record Planned(BuildingType Type, CityPlot Plot, Obb Footprint, Node3D Marker, float Rotation, int Batch);

    private readonly List<Obb> _existing = [];
    private readonly List<string?> _existingTypes = [];
    private readonly List<Planned> _planned = [];
    private readonly HashSet<string> _warmed = [];
    private PlacementSolver? _solver;
    private PlacementTag _tag = null!;
    private Node3D? _ghost;
    private BuildingType? _type;
    private float _rotation;
    private PlacementResult? _candidate;
    private string? _hoverPlotId;
    private Vector3? _cursorOverride;
    private Vector3? _cursorPoint;
    private bool _notedLocalOnly;
    private int _batch;

    public void SetCursorOverride(Vector3? world) => _cursorOverride = world;

    public void ChooseBuilding(string? buildingId)
    {
        var type = buildingId is null ? null : BuildingCatalog.All.FirstOrDefault(t => t.Id == buildingId);
        _panel.Select(type);
    }

    public bool ConfirmPlacement()
    {
        var before = _planned.Count;
        Confirm();
        return _planned.Count > before;
    }

    private void Choose(BuildingType? type)
    {
        // 拿起的建筑在换类型或取消时放回原处。
        if (_carrying is not null) RestoreCarried();
        _type = type;
        _backChoice?.Dispose();
        _backChoice = type is null ? null : _slots.PushBack(() =>
        {
            _backChoice = null;
            _panel.ClearChoice();
            Choose(null);
            _panel.SetStatus(_text.T("planning.choose"), PlanningLevel.Info);
        });
        _rotation = 0f;
        _camera.SuppressRotateKeys(type is not null);
        _ghost?.QueueFree();
        _ghost = type is null ? null : BuildGhost(type);
        if (_ghost is not null) _root.AddChild(_ghost);
        ClearRow();
        if (type is null) ClearHover();
    }

    /// <summary>全息幽灵：有模型用模型，没有的用占地尺寸的体块；高度取目录里的全息高度。</summary>
    private Node3D BuildGhost(BuildingType type, Material? material = null)
    {
        var holder = new Node3D { Name = "Ghost" };
        Node3D? model = null;
        if (type.Model is { } path && ResourceLoader.Exists(path)) model = GD.Load<PackedScene>(path).Instantiate<Node3D>();
        if (model is null)
        {
            var box = new MeshInstance3D { Mesh = new BoxMesh { Size = new Vector3(type.Size.X, type.HologramHeight, type.Size.Y) } };
            box.Position = new Vector3(0, type.HologramHeight / 2f, 0);
            model = new Node3D();
            model.AddChild(box);
        }
        holder.AddChild(model);
        ApplyMaterial(holder, material ?? _okMaterial);
        return holder;
    }

    internal void Rotate(float degrees)
    {
        _rotation = Mathf.Wrap(_rotation + degrees, -180f, 180f);
    }

    private readonly List<Obb> _obstacles = [];

    /// <summary>附近的障碍：现有建筑与本地规划中，中心离光标 60 米以内的占地（复用同一列表，规划模式每帧调用）。</summary>
    private List<Obb> Obstacles(Vector2 around, float radius = 60f)
    {
        var list = _obstacles;
        list.Clear();
        foreach (var box in _existing)
            if (box.Center.DistanceTo(around) < radius) list.Add(box);
        foreach (var planned in _planned)
            if (planned.Footprint.Center.DistanceTo(around) < radius) list.Add(planned.Footprint);
        return list;
    }

    private void UpdateHover(double delta)
    {
        if (_stage.City is not { } city || _solver is null) return;
        var viewport = _root.GetViewport();
        if (_cursorOverride is null && viewport.GuiGetHoveredControl() is not null)
        {
            _tag.Hide();
            return;
        }
        var camera = _camera.Camera;
        var mouse = _cursorOverride is { } forced ? camera.UnprojectPosition(forced) : viewport.GetMousePosition();
        var hit = _cursorOverride is { } world
            ? new Vector3(world.X, city.Center.Y, world.Z)
            : new Plane(Vector3.Up, city.Center.Y).IntersectsRay(camera.ProjectRayOrigin(mouse), camera.ProjectRayNormal(mouse));
        _cursorPoint = hit;
        if (hit is not { } point)
        {
            ClearHover();
            return;
        }
        var plot = _solver.PlotAt(point);
        ShowPlotInfo(plot);
        if (_type is not { } type || _ghost is null)
        {
            HoverPlanned(mouse, point);
            return;
        }
        if (_dragFrom is { } from && UpdateRow(from, point, type, mouse)) return;
        var snap = !Input.IsKeyPressed(Key.Alt);
        var result = _solver.Solve(point, type.Size, _rotation, Obstacles(new Vector2(point.X, point.Z)), snap);
        foreach (var overlay in _overlays.Values) overlay.ClearHover();
        if (result.Plot is null)
        {
            _ghost.Visible = false;
            _candidate = null;
            WarmPlots([]);
            _panel.SetStatus(_text.T("planning.outside_city"), PlanningLevel.Info);
            _tag.Show(mouse, _text.T("building." + type.Id), _text.T("planning.outside_city"), PlanningLevel.Info);
            return;
        }
        var (level, message) = Describe(result, type);
        var overlayForPlot = _overlays[result.Plot.Id];
        overlayForPlot.SetHover(result.Footprint, level != PlanningLevel.Blocked);
        overlayForPlot.SetSnappedEdge(result.SnappedEdge);
        _panel.SetStatus(message, level);
        var snapText = result.Snap switch
        {
            SnapKind.Street => _text.T("planning.snap.street"),
            SnapKind.Corner => _text.T("planning.snap.corner"),
            SnapKind.Neighbor => _text.T("planning.snap.neighbor"),
            SnapKind.StreetNeighbor => _text.T("planning.snap.street_neighbor"),
            _ => snap ? string.Empty : _text.T("planning.snap.free"),
        };
        var insight = level == PlanningLevel.Blocked ? string.Empty : Insight(city, type, result);
        _tag.Show(mouse, snapText.Length > 0 ? $"{_text.T("building." + type.Id)} · {snapText}" : _text.T("building." + type.Id), message, level, insight);
        // 幽灵平滑跟随（转角与位置都做短插值，吸附跳变时不会闪）。
        var center = GroundAt(result.Footprint.Center);
        var yaw = Mathf.DegToRad(result.Footprint.YawDegrees);
        var weight = _theme.ReduceMotion ? 1f : 1f - Mathf.Exp(-(float)delta * 22f);
        if (!_ghost.Visible) weight = 1f;
        _ghost.Visible = true;
        _ghost.GlobalPosition = _ghost.GlobalPosition.Lerp(center, weight);
        _ghost.Rotation = new Vector3(0, Mathf.LerpAngle(_ghost.Rotation.Y, yaw, weight), 0);
        ApplyMaterial(_ghost, level == PlanningLevel.Blocked ? _badMaterial : _okMaterial);
        _candidate = result with { Level = level };
    }

    private Vector3 GroundAt(Vector2 center) => new(center.X, _stage.GroundHeight(new Vector3(center.X, 0, center.Y)) + 0.05f, center.Y);

    /// <summary>规则提示：热站/防风墙会提升哪几块地的热级（并把这些地块染暖）；与附近同类建筑是否凑成街区。</summary>
    private string Insight(CityGrid city, BuildingType type, PlacementResult result)
    {
        var at = result.Footprint.Center;
        var covered = PlanningInsights.HeatCoverage(city, type, result.Plot!, at);
        WarmPlots(covered);
        if (covered.Count > 0)
        {
            var names = string.Join("、", covered.Select(p => $"{_text.T("ring." + p.Ring)} {p.Sector + 1}"));
            return _text.Format("planning.insight.heat", names);
        }
        var cluster = PlanningInsights.Cluster(type.Id, at, Neighbourhood());
        if (cluster >= 3)
            return _text.Format(type.Category == BuildingCategory.Housing ? "planning.insight.district_housing" : "planning.insight.district", cluster,
                _text.T("building." + type.Id));
        return cluster == 2 ? _text.Format("planning.insight.district_near", _text.T("building." + type.Id)) : string.Empty;
    }

    private IEnumerable<(string? Type, Vector2 Center)> Neighbourhood() =>
        _existing.Select((box, i) => (_existingTypes[i], box.Center)).Concat(_planned.Select(p => ((string?)p.Type.Id, p.Footprint.Center)));

    /// <summary>把热级覆盖到的地块染成暖色（其余恢复当前地图模式配色）；集合不变时不重复写材质。</summary>
    private void WarmPlots(IReadOnlyList<CityPlot> plots)
    {
        if (plots.Count == _warmed.Count && plots.All(p => _warmed.Contains(p.Id))) return;
        _warmed.Clear();
        _legend.Apply(_overlays.Values, planning: Active);
        foreach (var plot in plots)
        {
            _warmed.Add(plot.Id);
            if (_overlays.TryGetValue(plot.Id, out var overlay)) overlay.SetTint(new Color(1f, 0.58f, 0.26f), 0.26f);
        }
    }

    /// <summary>校验之外再按文档转述环带适宜与地块归属；几何问题优先。</summary>
    private (PlanningLevel, string) Describe(PlacementResult result, BuildingType type)
    {
        if (result.Level == PlanningLevel.Blocked) return (PlanningLevel.Blocked, _text.Format(result.MessageKey, result.MessageArgs));
        var plot = result.Plot!;
        if (result.Level == PlanningLevel.Warning) return (PlanningLevel.Warning, _text.Format(result.MessageKey, result.MessageArgs));
        var name = _text.T("building." + type.Id);
        if (!type.SuitsRing(plot.Ring)) return (PlanningLevel.Warning, _text.Format("planning.ring_bad", name, _text.T("ring." + plot.Ring)));
        var mine = _session.Projection.Current?.Projection.Campaign?.FactionId ?? "human-neutral";
        if (plot.Owner == "commons") return (PlanningLevel.Warning, _text.T("planning.owner_commons"));
        if (plot.Owner != mine) return (PlanningLevel.Warning, _text.T("planning.owner_other"));
        return (PlanningLevel.Ok, _text.T("planning.owner_own"));
    }

    /// <summary>光标所在地块的信息卡：归属、环带、热级、建成率（现有与规划占地面积 / 地块面积）。</summary>
    private void ShowPlotInfo(CityPlot? plot)
    {
        if (plot?.Id == _hoverPlotId) return;
        _hoverPlotId = plot?.Id;
        if (plot is null)
        {
            _panel.ShowPlot(null, string.Empty, Colors.White, 0f, null);
            return;
        }
        var built = _existing.Concat(_planned.Select(p => p.Footprint)).Where(b => plot.Contains(new Vector3(b.Center.X, 0, b.Center.Y)))
            .Sum(b => b.HalfWidth * b.HalfDepth * 4f);
        _panel.ShowPlot(plot, OwnerName(plot.Owner), OwnerColor(plot.Owner), Mathf.Clamp(built / plot.Area, 0f, 1f),
            plot.Building is { } b ? _text.T("building." + b) : null);
    }

    private void ClearHover()
    {
        foreach (var overlay in _overlays.Values) overlay.ClearHover();
        _candidate = null;
        _tag.Hide();
        if (_ghost is not null) _ghost.Visible = false;
        WarmPlots([]);
        HighlightPlanned(null);
    }

    internal void Confirm()
    {
        if (_type is not { } type || _candidate is not { Plot: { } plot } c || c.Level == PlanningLevel.Blocked || _ghost is null) return;
        _batch++;
        AddPlanned(type, plot, c.Footprint, _ghost.GlobalTransform);
        // 拿起移动的建筑放下后回到浏览状态（不再继续摆同一类）。
        if (_carrying is { } carried)
        {
            _carrying = null;
            carried.Marker.QueueFree();
            _panel.ClearChoice();
            Choose(null);
        }
        RefreshRects();
        NoteLocalOnly(type);
    }

    private void AddPlanned(BuildingType type, CityPlot plot, Obb footprint, Transform3D transform)
    {
        var marker = BuildGhost(type, _plannedMaterial);
        marker.Name = "Planned_" + _planned.Count;
        _root.AddChild(marker);
        marker.GlobalTransform = transform;
        _planned.Add(new Planned(type, plot, footprint, marker, _rotation, _batch));
        _audio?.PlayAt("sfx.build.place", transform.Origin, -2f);
    }

    /// <summary>只在本次规划的第一座给提醒（说明“只在本机、不提交”）；之后由面板计数与幽灵状态反馈，避免成排摆放时提醒刷屏。</summary>
    private void NoteLocalOnly(BuildingType type)
    {
        _hoverPlotId = null;
        if (_notedLocalOnly) return;
        _notedLocalOnly = true;
        _notifications.Show(ToastLevel.Success, _text.Format("planning.added", _text.T("building." + type.Id)), _text.T("planning.local_note"));
    }

    /// <summary>撤销上一批（单座或一整排）。</summary>
    internal void UndoLast()
    {
        if (_planned.Count == 0) return;
        var batch = _planned[^1].Batch;
        foreach (var planned in _planned.Where(p => p.Batch == batch).ToList())
        {
            planned.Marker.QueueFree();
            _planned.Remove(planned);
        }
        RefreshRects();
        _hoverPlotId = null;
    }

    /// <summary>把每块地附近的占地（现有 + 本地规划）写入其叠加层，规划优先、再按离地块中心的距离取最近的 24 个；同时刷新面板预算。</summary>
    private void RefreshRects()
    {
        foreach (var overlay in _overlays.Values)
        {
            var plot = overlay.Plot;
            var center = new Vector2(plot.Center.X, plot.Center.Z);
            var reach = plot.Depth + (Mathf.DegToRad(plot.HalfAngleDegrees) * plot.OuterRadius) + 12f;
            var rects = _planned.Select(p => (Box: p.Footprint, Planned: true))
                .Concat(_existing.Select(b => (Box: b, Planned: false)))
                .Where(r => r.Box.Center.DistanceTo(center) < reach)
                .OrderByDescending(r => r.Planned).ThenBy(r => r.Box.Center.DistanceTo(center))
                .Take(24).ToList();
            overlay.SetRects(rects);
        }
        _panel.SetPlannedCount(_planned.Count);
        var materials = _session.Projection.Current?.Projection.CityResources?.Materials ?? PlanningInsights.BaselineMaterials;
        _panel.SetBudget(PlanningInsights.Budget(_planned.Select(p => p.Type)), materials, PlanningInsights.LaborPool);
    }

    private void ClearPlans()
    {
        if (_carrying is not null) RestoreCarried();
        foreach (var planned in _planned) planned.Marker.QueueFree();
        _planned.Clear();
        RefreshRects();
        _hoverPlotId = null;
    }
}
