/*
 * 核心职责：城市规划的编辑操作——
 *          成排拖放：选中建筑后按住左键沿街拖动，按“占地宽 + 1.6 米”的间距逐座求解（每座都贴街、对齐前一座），松手一次放下整排；
 *          拿起移动：未选建筑时悬停本地规划会高亮并提示，单击拿起（幽灵跟随光标、保持原转角），再单击放下；Esc/右键放回原处；
 *          拆除：悬停本地规划按 Delete（或 X）拆掉。
 * 交互契约：与 CityPlanningProvider 主体共享状态；成排放下的整排是一个批次，Ctrl+Z 一次撤销；PlaceRow / RemovePlannedAt 供验证脚本调用。
 * 约束与禁忌：只编辑本机规划，不影响布局里的现有建筑（现有建筑不能拿起或拆除）；一排最多 12 座。
 */
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public sealed partial class CityPlanningProvider
{
    private const int MaxRow = 12;
    private readonly List<Node3D> _rowGhosts = [];
    private readonly List<PlacementResult> _row = [];
    private Planned? _carrying;
    private Planned? _hovered;
    private Vector3? _dragFrom;
    private bool _rowActive;

    /// <summary>按住左键：记下起点；移动超过半座房宽后进入成排预览。</summary>
    internal void BeginDrag()
    {
        if (_type is null || _cursorPoint is null || _carrying is not null) return;
        _dragFrom = _cursorPoint;
    }

    /// <summary>松开左键：成排预览中放下整排，否则当作单击放下一座。</summary>
    internal void EndDrag()
    {
        var wasRow = _rowActive;
        _dragFrom = null;
        if (wasRow) CommitRow();
        else Confirm();
        ClearRow();
    }

    public int PlaceRow(Vector3 from, Vector3 to)
    {
        if (_type is not { } type || _ghost is null) return 0;
        SolveRow(from, to, type);
        var placed = CommitRow();
        ClearRow();
        return placed;
    }

    public bool RemovePlannedAt(Vector3 world)
    {
        var hit = PlannedAt(world);
        if (hit is null) return false;
        Remove(hit);
        return true;
    }

    /// <summary>成排预览：返回 true 表示本帧由成排预览接管（光标还没拖出半座房宽时返回 false，照常预览单座）。</summary>
    private bool UpdateRow(Vector3 from, Vector3 to, BuildingType type, Vector2 mouse)
    {
        var length = new Vector2(to.X - from.X, to.Z - from.Z).Length();
        if (!_rowActive && length < type.Size.X * 0.5f) return false;
        _rowActive = true;
        SolveRow(from, to, type);
        var valid = _row.Count(r => r.Plot is not null && r.Level != PlanningLevel.Blocked);
        var cost = PlanningInsights.Budget(Enumerable.Repeat(type, valid));
        var level = valid == 0 ? PlanningLevel.Blocked : valid < _row.Count ? PlanningLevel.Warning : PlanningLevel.Ok;
        var detail = _text.Format("planning.row", valid, _row.Count - valid, cost.Materials, cost.Hours);
        _tag.Show(mouse, $"{_text.T("building." + type.Id)} · {_text.T("planning.row_title")}", detail, level);
        _panel.SetStatus(detail, level);
        return true;
    }

    /// <summary>沿拖动方向按“占地宽 + 1.6 米”取点逐座求解；后一座把前一座当作邻屋对齐，被挡住的那座标红但不中断整排。</summary>
    private void SolveRow(Vector3 from, Vector3 to, BuildingType type)
    {
        _row.Clear();
        if (_solver is null) return;
        var direction = new Vector3(to.X - from.X, 0, to.Z - from.Z);
        var length = direction.Length();
        direction = length > 0.01f ? direction / length : Vector3.Right;
        var step = type.Size.X + 1.6f;
        var count = Mathf.Clamp(Mathf.FloorToInt(length / step) + 1, 1, MaxRow);
        var accepted = new List<Obb>();
        var snap = !Input.IsKeyPressed(Key.Alt);
        for (var i = 0; i < count; i++)
        {
            var point = from + (direction * step * i);
            var obstacles = Obstacles(new Vector2(point.X, point.Z));
            obstacles.AddRange(accepted);
            var result = _solver.Solve(point, type.Size, _rotation, obstacles, snap);
            if (result.Plot is not null && result.Level != PlanningLevel.Blocked)
            {
                var (level, _) = Describe(result, type);
                result = result with { Level = level };
                accepted.Add(result.Footprint);
            }
            _row.Add(result);
        }
        ShowRowGhosts(type);
    }

    private void ShowRowGhosts(BuildingType type)
    {
        while (_rowGhosts.Count < _row.Count)
        {
            var ghost = BuildGhost(type);
            ghost.Name = "RowGhost_" + _rowGhosts.Count;
            _root.AddChild(ghost);
            _rowGhosts.Add(ghost);
        }
        if (_ghost is not null) _ghost.Visible = false;
        for (var i = 0; i < _rowGhosts.Count; i++)
        {
            var ghost = _rowGhosts[i];
            if (i >= _row.Count || _row[i].Plot is null)
            {
                ghost.Visible = false;
                continue;
            }
            var result = _row[i];
            ghost.Visible = true;
            ghost.GlobalPosition = GroundAt(result.Footprint.Center);
            ghost.Rotation = new Vector3(0, Mathf.DegToRad(result.Footprint.YawDegrees), 0);
            ApplyMaterial(ghost, result.Level == PlanningLevel.Blocked ? _badMaterial : _okMaterial);
        }
    }

    /// <summary>放下整排中可放的那些（作为一个批次）；返回放下的座数。</summary>
    private int CommitRow()
    {
        if (_type is not { } type) return 0;
        var placed = 0;
        _batch++;
        foreach (var result in _row)
        {
            if (result.Plot is not { } plot || result.Level == PlanningLevel.Blocked) continue;
            var transform = new Transform3D(new Basis(Vector3.Up, Mathf.DegToRad(result.Footprint.YawDegrees)), GroundAt(result.Footprint.Center));
            AddPlanned(type, plot, result.Footprint, transform);
            placed++;
        }
        if (placed == 0) return 0;
        RefreshRects();
        NoteLocalOnly(type);
        return placed;
    }

    private void ClearRow()
    {
        _rowActive = false;
        _row.Clear();
        foreach (var ghost in _rowGhosts) ghost.QueueFree();
        _rowGhosts.Clear();
    }

    /// <summary>浏览状态（未选建筑）：悬停本地规划时高亮它，小签提示可拿起移动或拆除。</summary>
    private void HoverPlanned(Vector2 mouse, Vector3 point)
    {
        var hit = PlannedAt(point);
        HighlightPlanned(hit);
        if (hit is null)
        {
            _tag.Hide();
            return;
        }
        _tag.Show(mouse, $"{_text.T("building." + hit.Type.Id)} · {_text.T("planning.local_plan")}", _text.T("planning.edit_hint"), PlanningLevel.Info);
    }

    private Planned? PlannedAt(Vector3 point)
    {
        var at = new Vector2(point.X, point.Z);
        foreach (var planned in _planned.AsEnumerable().Reverse())
        {
            var box = planned.Footprint;
            var offset = at - box.Center;
            if (Mathf.Abs(offset.Dot(box.AxisX)) <= box.HalfWidth + 0.5f && Mathf.Abs(offset.Dot(box.AxisZ)) <= box.HalfDepth + 0.5f) return planned;
        }
        return null;
    }

    private void HighlightPlanned(Planned? planned)
    {
        if (ReferenceEquals(planned, _hovered)) return;
        if (_hovered is not null && GodotObject.IsInstanceValid(_hovered.Marker)) ApplyMaterial(_hovered.Marker, _plannedMaterial);
        _hovered = planned;
        if (planned is not null) ApplyMaterial(planned.Marker, _okMaterial);
    }

    /// <summary>单击悬停中的本地规划：拿起它（从规划中移出、隐藏标记），以同类建筑与原转角进入摆放。</summary>
    internal bool PickUpHovered()
    {
        if (_type is not null || _hovered is not { } picked) return false;
        HighlightPlanned(null);
        _panel.Select(picked.Type);
        _carrying = picked;
        _planned.Remove(picked);
        picked.Marker.Visible = false;
        _rotation = picked.Rotation;
        RefreshRects();
        return true;
    }

    /// <summary>取消移动：把拿起的建筑原样放回。</summary>
    private void RestoreCarried()
    {
        if (_carrying is not { } carried) return;
        _carrying = null;
        if (GodotObject.IsInstanceValid(carried.Marker))
        {
            carried.Marker.Visible = true;
            ApplyMaterial(carried.Marker, _plannedMaterial);
        }
        _planned.Add(carried);
        RefreshRects();
    }

    internal bool DeleteHovered()
    {
        if (_type is not null || _hovered is not { } target) return false;
        HighlightPlanned(null);
        Remove(target);
        return true;
    }

    private void Remove(Planned target)
    {
        _audio?.PlayAt("sfx.build.remove", target.Marker.GlobalPosition, -2f);
        target.Marker.QueueFree();
        _planned.Remove(target);
        if (ReferenceEquals(_hovered, target)) _hovered = null;
        RefreshRects();
        _hoverPlotId = null;
        _tag.Hide();
    }
}
