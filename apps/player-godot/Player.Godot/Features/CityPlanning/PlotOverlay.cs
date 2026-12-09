/*
 * 核心职责：单块弧形地块的叠加层——与地块同形、贴地略高的弧形网格，用地块着色器画街区边界、极坐标参考格、
 *          现有建筑与本地规划的占地，以及当前摆放预览的足迹与吸附街边。
 * 交互契约：由规划 provider 为每个 CityPlot 创建；SetStrength 控制显隐强度；SetRects 写入本地块附近的占地（现有 + 本地规划）；
 *          SetHover 设置/清除预览足迹；SetSnappedEdge 高亮吸附到的边；SetTint 切换地图模式配色。
 * 约束与禁忌：只做表现，不参与拾取与碰撞；占地只来自布局数据与本地规划，不代表服务端建造状态。
 */
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.CityPlanning;

public sealed partial class PlotOverlay : MeshInstance3D
{
    private const int MaxRects = 24;
    private ShaderMaterial _material = null!;

    public CityPlot Plot { get; private set; } = null!;

    public static PlotOverlay Create(CityPlot plot, Color ownerColor)
    {
        var overlay = new PlotOverlay { Name = "Plot_" + plot.Id, Plot = plot, CastShadow = ShadowCastingSetting.Off };
        overlay.Mesh = BuildArc(plot);
        overlay.Position = new Vector3(0, plot.Center.Y + 0.16f, 0);
        overlay._material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_plot_grid.gdshader") };
        overlay._material.SetShaderParameter("cells", new Vector2(plot.CellsU, plot.CellsV));
        overlay._material.SetShaderParameter("extent", new Vector2(Mathf.DegToRad(plot.HalfAngleDegrees) * 2f * plot.MidRadius, plot.Depth));
        overlay._material.SetShaderParameter("owner_color", ownerColor);
        overlay._material.RenderPriority = 2;
        overlay.MaterialOverride = overlay._material;
        overlay.SetRects([]);
        return overlay;
    }

    /// <summary>弧形网格：沿弧按约 2 米一段细分，径向 4 段；UV.x 沿弧、UV.y 沿径向；顶点为世界 XZ（高度由节点位置给出）。</summary>
    private static ArrayMesh BuildArc(CityPlot plot)
    {
        var half = Mathf.DegToRad(plot.HalfAngleDegrees);
        var segments = Mathf.Max(12, Mathf.CeilToInt(half * 2f * plot.OuterRadius / 2f));
        const int rings = 4;
        var vertices = new List<Vector3>();
        var uvs = new List<Vector2>();
        var normals = new List<Vector3>();
        var indices = new List<int>();
        for (var j = 0; j <= rings; j++)
        {
            var s = j / (float)rings;
            for (var i = 0; i <= segments; i++)
            {
                var t = i / (float)segments;
                var point = plot.PointAt(t, s);
                vertices.Add(new Vector3(point.X, 0, point.Z));
                uvs.Add(new Vector2(t, s));
                normals.Add(Vector3.Up);
            }
        }
        var stride = segments + 1;
        for (var j = 0; j < rings; j++)
        {
            for (var i = 0; i < segments; i++)
            {
                var a = (j * stride) + i;
                var b = a + 1;
                var c = a + stride;
                var d = c + 1;
                indices.AddRange([a, c, b, b, c, d]);
            }
        }
        var arrays = new global::Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = normals.ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = uvs.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return mesh;
    }

    public void SetTint(Color color, float fill)
    {
        _material.SetShaderParameter("owner_color", color);
        _material.SetShaderParameter("fill", fill);
    }

    public void SetStrength(float strength)
    {
        _material.SetShaderParameter("strength", strength);
        Visible = strength > 0.01f;
    }

    /// <summary>写入占地（现有建筑与本地规划，最多 24 个；超出部分不画但仍参与校验）。</summary>
    public void SetRects(IReadOnlyList<(Obb Box, bool Planned)> rects)
    {
        var packed = new Vector4[MaxRects];
        var dims = new Vector4[MaxRects];
        var count = Mathf.Min(rects.Count, MaxRects);
        for (var i = 0; i < count; i++)
        {
            var (box, planned) = rects[i];
            var yaw = Mathf.DegToRad(box.YawDegrees);
            packed[i] = new Vector4(box.Center.X, box.Center.Y, Mathf.Cos(yaw), Mathf.Sin(yaw));
            dims[i] = new Vector4(box.HalfWidth, box.HalfDepth, planned ? 1f : 0f, 0f);
        }
        _material.SetShaderParameter("rects", packed);
        _material.SetShaderParameter("rect_dims", dims);
        _material.SetShaderParameter("rect_count", count);
    }

    public void SetHover(Obb box, bool ok)
    {
        _hovering = true;
        var yaw = Mathf.DegToRad(box.YawDegrees);
        _material.SetShaderParameter("hover_rect", new Vector4(box.Center.X, box.Center.Y, Mathf.Cos(yaw), Mathf.Sin(yaw)));
        _material.SetShaderParameter("hover_dims", new Vector4(box.HalfWidth, box.HalfDepth, ok ? 1f : 0f, 1f));
    }

    public void SetSnappedEdge(int? edge) => _material.SetShaderParameter("snapped_edge", edge ?? -1);

    private bool _hovering = true;

    /// <summary>撤掉悬停高亮；规划模式每帧对全部 24 块地调用，已撤掉的不再重写着色器参数。</summary>
    public void ClearHover()
    {
        if (!_hovering) return;
        _hovering = false;
        _material.SetShaderParameter("hover_dims", Vector4.Zero);
        _material.SetShaderParameter("snapped_edge", -1);
    }
}
