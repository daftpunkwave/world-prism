/*
 * 核心职责：自由摆放的几何求解——给定光标点、建筑占地尺寸与玩家旋转，求出建筑的位置与朝向，并做吸附与校验：
 *          自动朝向最近的地块边（即最近的街）；靠近街边时把正面贴到街边（贴街），同时靠近侧边时再贴侧边（贴街角）；
 *          同一排有邻屋（侧向间距 5 米内）时按 1.5 米间距对齐（对齐邻屋）；按住 Alt 时只跟随光标不吸附。
 *          校验：占地不出地块、不与现有建筑与本地规划重叠（有向矩形分离轴测试）、地面起伏、环带适宜与归属提示。
 * 交互契约：Solve 为纯计算，不读写场景；Obb 为 XZ 平面的有向矩形（模型 X 为宽、Z 为深，正面 +Z）；
 *          偏航与 Godot 一致：AxisX = (cos θ, −sin θ)，AxisZ = (sin θ, cos θ)。
 * 约束与禁忌：只做本地预览的几何判断；许可、成本与工期由服务端裁决，这里的提示只转述文档规则。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

/// <summary>XZ 平面的有向矩形。</summary>
public readonly record struct Obb(Vector2 Center, float YawDegrees, float HalfWidth, float HalfDepth)
{
    public Vector2 AxisX => new(Mathf.Cos(Mathf.DegToRad(YawDegrees)), -Mathf.Sin(Mathf.DegToRad(YawDegrees)));

    public Vector2 AxisZ => new(Mathf.Sin(Mathf.DegToRad(YawDegrees)), Mathf.Cos(Mathf.DegToRad(YawDegrees)));

    public static Obb From(BuildingFootprint footprint) => new(footprint.Center, footprint.YawDegrees, footprint.Size.X / 2f, footprint.Size.Y / 2f);

    /// <summary>四角与四边中点（校验是否出地块用）。</summary>
    public IEnumerable<Vector2> Samples()
    {
        var x = AxisX * HalfWidth;
        var z = AxisZ * HalfDepth;
        yield return Center + x + z;
        yield return Center - x + z;
        yield return Center + x - z;
        yield return Center - x - z;
        yield return Center + z;
        yield return Center - z;
        yield return Center + x;
        yield return Center - x;
    }

    /// <summary>在方向 axis 上的投影半径。</summary>
    public float Extent(Vector2 axis) => (HalfWidth * Mathf.Abs(AxisX.Dot(axis))) + (HalfDepth * Mathf.Abs(AxisZ.Dot(axis)));

    /// <summary>分离轴测试：两矩形在四条轴上的投影都相交（再留 clearance 米间距）时视为重叠。</summary>
    public bool Overlaps(Obb other, float clearance)
    {
        var offset = other.Center - Center;
        foreach (var axis in new[] { AxisX, AxisZ, other.AxisX, other.AxisZ })
        {
            if (Mathf.Abs(offset.Dot(axis)) > Extent(axis) + other.Extent(axis) + clearance) return false;
        }
        return true;
    }
}

public enum SnapKind { Free, Street, Corner, Neighbor, StreetNeighbor }

/// <summary>求解结果：所在地块（可能为空）、占地矩形、吸附方式、校验等级与提示文字键及参数。</summary>
public sealed record PlacementResult(CityPlot? Plot, Obb Footprint, SnapKind Snap, PlanningLevel Level, string MessageKey, string[] MessageArgs,
    int? SnappedEdge);

public sealed class PlacementSolver(CityGrid city, Func<Vector3, float> groundHeight)
{
    private const float EdgeInset = 0.8f;
    private const float EdgeSnapDistance = 5f;
    private const float CornerSnapDistance = 3.5f;
    private const float NeighborGap = 1.5f;
    private const float NeighborSnapDistance = 5f;
    private const float Clearance = 0.6f;
    private int _edgeMemory = -1;

    /// <summary>
    /// 求解一次摆放。size 为模型本地宽（X）与深（Z）；rotation 为玩家在自动朝向之外附加的旋转（度）；
    /// obstacles 为现有建筑与本地规划的占地；snap 为 false 时只跟随光标。
    /// </summary>
    public PlacementResult Solve(Vector3 cursor, Vector2 size, float rotation, IReadOnlyList<Obb> obstacles, bool snap)
    {
        var plot = PlotAt(cursor);
        var point = new Vector2(cursor.X, cursor.Z);
        if (plot is null)
        {
            _edgeMemory = -1;
            var yaw = Mathf.RadToDeg(Mathf.Atan2(city.Center.X - point.X, city.Center.Z - point.Y)) + rotation;
            return new PlacementResult(null, new Obb(point, yaw, size.X / 2f, size.Y / 2f), SnapKind.Free, PlanningLevel.Info, "planning.outside_city", [], null);
        }

        // 1) 朝向：正面朝最近的地块边（带 3 米滞回，避免光标在两边之间时来回翻转）。
        var edge = NearestEdge(plot, point);
        var obb = Orient(plot, point, edge, size, rotation);
        var kind = SnapKind.Free;
        int? snapped = null;
        if (snap)
        {
            // 2) 贴街：正面所对的地块边在 5 米内时贴上去；再看与之垂直的边，3.5 米内贴成街角。
            for (var pass = 0; pass < 2; pass++)
            {
                var gap = EdgeGap(plot, obb, edge);
                if (gap < EdgeSnapDistance && gap > -obb.Extent(EdgeNormal(plot, obb.Center, edge)) * 2f)
                {
                    point = Shift(plot, obb.Center, edge, gap - EdgeInset);
                    obb = Orient(plot, point, edge, size, rotation);
                    kind = SnapKind.Street;
                    snapped = edge;
                }
            }
            if (kind == SnapKind.Street)
            {
                foreach (var side in Perpendicular(edge))
                {
                    var gap = EdgeGap(plot, obb, side);
                    if (gap >= CornerSnapDistance || gap <= -2f) continue;
                    point = Shift(plot, obb.Center, side, gap - EdgeInset);
                    obb = Orient(plot, point, edge, size, rotation);
                    kind = SnapKind.Corner;
                    break;
                }
            }
            // 3) 对齐邻屋：同一排（深度方向有重叠）的邻屋，侧向间距在 5 米内时调成 1.5 米；没贴街时再把正面与邻屋对齐。
            if (kind != SnapKind.Corner && SnapToNeighbor(plot, ref obb, obstacles, alignFront: kind == SnapKind.Free))
                kind = kind == SnapKind.Street ? SnapKind.StreetNeighbor : SnapKind.Neighbor;
        }

        // 4) 校验。
        var (level, key, args) = Validate(plot, obb, obstacles);
        return new PlacementResult(plot, obb, kind, level, key, args, snapped);
    }

    public CityPlot? PlotAt(Vector3 point)
    {
        foreach (var plot in city.Plots)
            if (plot.Contains(point)) return plot;
        return null;
    }

    /// <summary>地块边编号：0 内弧、1 外弧、2 负角侧边、3 正角侧边。</summary>
    private int NearestEdge(CityPlot plot, Vector2 point)
    {
        var distances = EdgeDistances(plot, point);
        var best = 0;
        for (var i = 1; i < 4; i++)
            if (distances[i] < distances[best]) best = i;
        if (_edgeMemory >= 0 && distances[_edgeMemory] < distances[best] + 3f) best = _edgeMemory;
        _edgeMemory = best;
        return best;
    }

    private static float[] EdgeDistances(CityPlot plot, Vector2 point)
    {
        var (radius, delta) = plot.ToPolar(new Vector3(point.X, 0, point.Y));
        var half = Mathf.DegToRad(plot.HalfAngleDegrees);
        return [radius - plot.InnerRadius, plot.OuterRadius - radius, (half + delta) * radius, (half - delta) * radius];
    }

    private static int[] Perpendicular(int edge) => edge < 2 ? [2, 3] : [0, 1];

    /// <summary>边 edge 在 point 处指向“街外”的单位法线（XZ）。</summary>
    private Vector2 EdgeNormal(CityPlot plot, Vector2 point, int edge)
    {
        var center = new Vector2(city.Center.X, city.Center.Z);
        var radial = (point - center).Normalized();
        var tangent = new Vector2(-radial.Y, radial.X); // 方位角增大的方向
        return edge switch
        {
            0 => -radial,
            1 => radial,
            2 => -tangent,
            _ => tangent,
        };
    }

    /// <summary>自动朝向：正面（+Z）朝向 edge 所对的街；再叠加玩家旋转。</summary>
    private Obb Orient(CityPlot plot, Vector2 point, int edge, Vector2 size, float rotation)
    {
        var facing = EdgeNormal(plot, point, edge);
        var yaw = Mathf.RadToDeg(Mathf.Atan2(facing.X, facing.Y)) + rotation;
        return new Obb(point, yaw, size.X / 2f, size.Y / 2f);
    }

    /// <summary>矩形到地块边 edge 的最小距离（米，内部为正）：取四角在该边上的最小内距。</summary>
    private static float EdgeGap(CityPlot plot, Obb obb, int edge)
    {
        var gap = float.MaxValue;
        var x = obb.AxisX * obb.HalfWidth;
        var z = obb.AxisZ * obb.HalfDepth;
        foreach (var corner in new[] { obb.Center + x + z, obb.Center - x + z, obb.Center + x - z, obb.Center - x - z })
            gap = Mathf.Min(gap, EdgeDistances(plot, corner)[edge]);
        return gap;
    }

    /// <summary>沿边 edge 的法线方向移动 amount 米（正值朝边移动）：径向边按半径移动，侧边绕城心转动。</summary>
    private Vector2 Shift(CityPlot plot, Vector2 point, int edge, float amount)
    {
        var center = new Vector2(city.Center.X, city.Center.Z);
        var offset = point - center;
        var radius = Mathf.Max(offset.Length(), 1f);
        switch (edge)
        {
            case 0:
                return center + (offset / radius * (radius - amount));
            case 1:
                return center + (offset / radius * (radius + amount));
            default:
                var angle = amount / radius * (edge == 3 ? 1f : -1f);
                return center + offset.Rotated(angle);
        }
    }

    private static bool SnapToNeighbor(CityPlot plot, ref Obb obb, IReadOnlyList<Obb> obstacles, bool alignFront)
    {
        foreach (var other in obstacles)
        {
            if (other.Center.DistanceTo(obb.Center) > obb.HalfWidth + obb.HalfDepth + other.HalfWidth + other.HalfDepth + NeighborSnapDistance) continue;
            var offset = other.Center - obb.Center;
            // 同一排：在本建筑深度轴上的投影有重叠。
            var depthOverlap = obb.HalfDepth + other.Extent(obb.AxisZ) - Mathf.Abs(offset.Dot(obb.AxisZ));
            if (depthOverlap <= 1f) continue;
            var lateral = offset.Dot(obb.AxisX);
            var gap = Mathf.Abs(lateral) - obb.HalfWidth - other.Extent(obb.AxisX);
            if (gap > NeighborSnapDistance || gap < -1.5f) continue;
            var center = obb.Center - (obb.AxisX * Mathf.Sign(lateral) * (NeighborGap - gap));
            if (alignFront)
            {
                // 正面对齐：两者正面（沿本建筑 +Z）相差 1.5 米内时拉平。
                var theirFront = offset.Dot(obb.AxisZ) + other.Extent(obb.AxisZ);
                var delta = theirFront - obb.HalfDepth;
                if (Mathf.Abs(delta) < 1.5f) center += obb.AxisZ * delta;
            }
            obb = obb with { Center = center };
            return true;
        }
        return false;
    }

    private (PlanningLevel, string, string[]) Validate(CityPlot plot, Obb obb, IReadOnlyList<Obb> obstacles)
    {
        foreach (var sample in obb.Samples())
            if (plot.Inset(new Vector3(sample.X, 0, sample.Y)) < 0.3f) return (PlanningLevel.Blocked, "planning.outside", []);
        foreach (var other in obstacles)
            if (obb.Overlaps(other, Clearance)) return (PlanningLevel.Blocked, "planning.blocked", []);
        // 地面起伏：四角高差超过 2.5 米时提示需要平整（仍允许规划）。
        var lo = float.MaxValue;
        var hi = float.MinValue;
        var x = obb.AxisX * obb.HalfWidth;
        var z = obb.AxisZ * obb.HalfDepth;
        foreach (var corner in new[] { obb.Center + x + z, obb.Center - x + z, obb.Center + x - z, obb.Center - x - z })
        {
            var h = groundHeight(new Vector3(corner.X, 0, corner.Y));
            lo = Mathf.Min(lo, h);
            hi = Mathf.Max(hi, h);
        }
        if (hi - lo > 2.5f) return (PlanningLevel.Warning, "planning.slope", [(hi - lo).ToString("0.0")]);
        return (PlanningLevel.Ok, string.Empty, []);
    }
}
