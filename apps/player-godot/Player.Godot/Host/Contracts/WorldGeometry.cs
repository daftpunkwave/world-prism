/*
 * 核心职责：舞台向各表现功能公开的世界几何契约——可玩边界多边形、外域节点名牌、灰港城弧形地块与建筑占地、群众步行区。
 * 交互契约：全部为 Godot 世界坐标（Y 上）；地块是沿环街的弧形街区：以城心为圆心、内外半径与方位角（XZ 平面，atan2(z, x)，度）描述；
 *          地块内的参考格是极坐标格：弧向每格对应中线上 CellSize 米，径向每格 CellSize 米；
 *          建筑占地是有向矩形（中心 XZ、偏航、模型本地宽深），开局建筑与城区肌理都在其中；步行区的边带折线点，已贴地；
 *          步行区的活动点（坐、劳作、围火交谈、进门、驮兽与幼体的歇处）是图上的叶节点，由一条短边连到步行网；
 *          队列（商队、巡逻）沿同一张图成列行进，成员按顺序首尾相随。
 * 约束与禁忌：这些数据只描述“画在哪里、能在哪里规划”，不含授权状态；地块归属与占地只是开局表现，建造许可由服务端裁决。
 */
using System.Collections.Generic;
using Godot;

namespace WorldPrism.Player.Godot.Host.Contracts;

/// <summary>外域节点（非服务端节点）的名牌与镜头焦点。</summary>
public sealed record WorldLandmark(string Id, string NameKey, string FactionId, Vector3 Focus, Vector3 Label, float Radius);

/// <summary>
/// 城中一块弧形地块：归属、热级修正、文档参考格数，以及几何（城心、方位角、半张角、内外半径）。
/// </summary>
public sealed record CityPlot(string Id, string Ring, int Sector, string Owner, string? Building, int Heat, int CellsU, int CellsV,
    Vector3 Center, Vector3 CityCenter, float AngleDegrees, float HalfAngleDegrees, float InnerRadius, float OuterRadius, float YawDegrees)
{
    public float MidRadius => (InnerRadius + OuterRadius) / 2f;

    public float Depth => OuterRadius - InnerRadius;

    /// <summary>地块面积（平方米）。</summary>
    public float Area => Mathf.DegToRad(HalfAngleDegrees) * ((OuterRadius * OuterRadius) - (InnerRadius * InnerRadius));

    /// <summary>世界点 → 极坐标：到城心的半径与相对地块中线方位的角度差（弧度，−π..π）。</summary>
    public (float Radius, float Delta) ToPolar(Vector3 point)
    {
        var dx = point.X - CityCenter.X;
        var dz = point.Z - CityCenter.Z;
        var angle = Mathf.Atan2(dz, dx);
        var delta = Mathf.Wrap(angle - Mathf.DegToRad(AngleDegrees), -Mathf.Pi, Mathf.Pi);
        return (Mathf.Sqrt((dx * dx) + (dz * dz)), delta);
    }

    /// <summary>点到地块边界的有符号距离（米，内部为正）：取四条边（内弧、外弧、两条径向边）距离的最小值。</summary>
    public float Inset(Vector3 point)
    {
        var (radius, delta) = ToPolar(point);
        var half = Mathf.DegToRad(HalfAngleDegrees);
        var side = (half - Mathf.Abs(delta)) * Mathf.Max(radius, 1f);
        return Mathf.Min(Mathf.Min(radius - InnerRadius, OuterRadius - radius), side);
    }

    public bool Contains(Vector3 point, float margin = 0f) => Inset(point) >= -margin;

    /// <summary>极坐标 → 世界点（高度取城心）：delta 为相对中线的角度（弧度），radius 为到城心的半径。</summary>
    public Vector3 PolarToWorld(float radius, float delta)
    {
        var angle = Mathf.DegToRad(AngleDegrees) + delta;
        return new Vector3(CityCenter.X + (Mathf.Cos(angle) * radius), CityCenter.Y, CityCenter.Z + (Mathf.Sin(angle) * radius));
    }

    /// <summary>按比例取地块内一点：t 沿弧（0 → 1），s 沿径向（0 内缘 → 1 外缘）。</summary>
    public Vector3 PointAt(float t, float s)
    {
        var half = Mathf.DegToRad(HalfAngleDegrees);
        return PolarToWorld(Mathf.Lerp(InnerRadius, OuterRadius, s), Mathf.Lerp(-half, half, t));
    }

    /// <summary>位于 point 处、正面朝向城心的偏航角（度，模型 +Z 朝前）。</summary>
    public float FacingYaw(Vector3 point) => Mathf.RadToDeg(Mathf.Atan2(CityCenter.X - point.X, CityCenter.Z - point.Z));
}

/// <summary>建筑占地：有向矩形（Godot XZ 中心、偏航度、模型本地 X 宽与 Z 深）。</summary>
public sealed record BuildingFootprint(Vector2 Center, float YawDegrees, Vector2 Size, string Asset);

/// <summary>环街（半径与路宽）与放射街（方位角与路宽），供规划做贴街吸附与压街判断。</summary>
public sealed record CityStreet(float Radius, float Width);

public sealed record CityRadial(float AngleDegrees, float Width);

public sealed record CityGrid(float CellSize, Vector3 Center, IReadOnlyList<CityPlot> Plots, IReadOnlyList<BuildingFootprint> Footprints,
    IReadOnlyList<CityStreet> Streets, IReadOnlyList<CityRadial> Radials);

public sealed record WalkEdge(int A, int B, IReadOnlyList<Vector3> Points);

/// <summary>群众步行区：节点、带折线的边、可用的群众原型、人数与侧移车道宽；可选活动点、队列与所属阵营。</summary>
public sealed record WalkZone(string Id, IReadOnlyList<string> Archetypes, int Count, float Lane, IReadOnlyList<Vector3> Nodes, IReadOnlyList<WalkEdge> Edges)
{
    /// <summary>活动点：都是图上的节点（多为叶节点）；行人走到这里后按种类做事。</summary>
    public IReadOnlyList<WalkSpot> Spots { get; init; } = [];

    /// <summary>队列：成列行进的一组原型（如牧者 + 驮兽 + 向导），在本区的图上走。</summary>
    public IReadOnlyList<WalkGroup> Groups { get; init; } = [];

    /// <summary>所属阵营 factionId（灰港为 human-*，三族为 species-*）；只用于统计与评审。</summary>
    public string Faction { get; init; } = string.Empty;
}

/// <summary>活动点：Node 为所在节点下标；Kind ∈ seat / work / gather / door / watch / beast / grub；YawDegrees 为做事时的朝向（Godot 偏航）。</summary>
public sealed record WalkSpot(int Node, string Kind, float YawDegrees);

/// <summary>队列：Members 为从排头到排尾的原型，Count 为本区同时存在的队列数，Spacing 为前后间距（米）。</summary>
public sealed record WalkGroup(IReadOnlyList<string> Members, int Count, float Spacing);
