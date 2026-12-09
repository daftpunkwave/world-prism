/*
 * 核心职责：舞台电缆——在布局给出的相邻两座电塔之间按悬链线生成下垂的电缆网格（每对挂点一根），合并为少量网格实例绘制。
 * 交互契约：FromLayout 按舞台布局生成；挂点取自塔模型 model.json 的 cableAnchors（glTF 本地坐标），按实例位置与偏航变换到世界；没有挂点数据的塔使用塔顶默认挂点；
 *          两端挂点数不同时按较少一端配对。
 * 约束与禁忌：电缆只是表现，不参与拾取与碰撞；不投影（细线的阴影只会产生闪烁）。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;

namespace WorldPrism.Player.Godot.Features.Stage;

public static class StageCables
{
    private const int Segments = 14;
    private const float Radius = 0.045f;

    /// <summary>按舞台布局生成电缆：读取各塔模型的 cableAnchors（同一资产只读一次），配对后交给 Build。</summary>
    public static MeshInstance3D? FromLayout(StageLayout layout)
    {
        if (layout.Cables.Count == 0) return null;
        var anchorCache = new Dictionary<string, IReadOnlyList<Vector3>>(StringComparer.Ordinal);
        var towers = layout.Instances.Select(instance =>
        {
            if (!anchorCache.TryGetValue(instance.Asset, out var anchors))
            {
                anchors = CableAnchors(instance.Asset);
                anchorCache[instance.Asset] = anchors;
            }
            return (instance.Position, instance.YawDegrees, anchors);
        }).ToList();
        var material = new StandardMaterial3D { AlbedoColor = new Color(0.08f, 0.08f, 0.085f), Roughness = 0.6f, Metallic = 0.4f };
        return Build(towers, layout.Cables, material);
    }

    private static IReadOnlyList<Vector3> CableAnchors(string asset)
    {
        var json = FileAccess.GetFileAsString(StageLayout.AssetRoot + asset.GetBaseDir() + "/model.json");
        if (string.IsNullOrEmpty(json)) return [];
        using var document = System.Text.Json.JsonDocument.Parse(json);
        if (!document.RootElement.TryGetProperty("cableAnchors", out var anchors) || anchors.ValueKind != System.Text.Json.JsonValueKind.Array) return [];
        return anchors.EnumerateArray().Select(a => new Vector3(a[0].GetSingle(), a[1].GetSingle(), a[2].GetSingle())).ToList();
    }

    public static MeshInstance3D? Build(IReadOnlyList<(Vector3 Position, float YawDegrees, IReadOnlyList<Vector3> Anchors)> towers,
        IReadOnlyList<LayoutCable> cables, Material material)
    {
        var surface = new SurfaceTool();
        surface.Begin(Mesh.PrimitiveType.Triangles);
        var any = false;
        foreach (var cable in cables)
        {
            if (cable.From < 0 || cable.To < 0 || cable.From >= towers.Count || cable.To >= towers.Count) continue;
            var a = towers[cable.From];
            var b = towers[cable.To];
            var anchorsA = World(a);
            var anchorsB = World(b);
            var count = Math.Min(anchorsA.Count, anchorsB.Count);
            for (var i = 0; i < count; i++)
            {
                // 配对：A 端第 i 个挂点连 B 端离它最近的挂点，避免电缆在塔间交叉。
                var start = anchorsA[i];
                var end = anchorsB[0];
                var best = float.MaxValue;
                foreach (var candidate in anchorsB)
                {
                    var distance = candidate.DistanceSquaredTo(start);
                    if (distance < best)
                    {
                        best = distance;
                        end = candidate;
                    }
                }
                AddCatenary(surface, start, end);
                any = true;
            }
        }
        if (!any) return null;
        surface.GenerateNormals();
        return new MeshInstance3D
        {
            Name = "Cables",
            Mesh = surface.Commit(),
            MaterialOverride = material,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            VisibilityRangeEnd = 1400f,
        };
    }

    private static List<Vector3> World((Vector3 Position, float YawDegrees, IReadOnlyList<Vector3> Anchors) tower)
    {
        var basis = new Basis(Vector3.Up, Mathf.DegToRad(tower.YawDegrees));
        var list = new List<Vector3>();
        foreach (var anchor in tower.Anchors) list.Add(tower.Position + (basis * anchor));
        return list;
    }

    /// <summary>悬链线近似：两点连线上按抛物线下垂，垂度与跨距成正比；截面为三棱管，足够在斜俯视下读出一根线。</summary>
    private static void AddCatenary(SurfaceTool surface, Vector3 a, Vector3 b)
    {
        var span = a.DistanceTo(b);
        var sag = Mathf.Clamp(span * 0.035f, 0.4f, 4.5f);
        var points = new Vector3[Segments + 1];
        for (var i = 0; i <= Segments; i++)
        {
            var t = (float)i / Segments;
            points[i] = a.Lerp(b, t) + (Vector3.Down * (4f * sag * t * (1f - t)));
        }
        var direction = (b - a).Normalized();
        var side = direction.Cross(Vector3.Up).Normalized();
        if (side.LengthSquared() < 0.01f) side = Vector3.Right;
        var up = side.Cross(direction).Normalized();
        var ring = new[] { up * Radius, ((side * 0.87f) - (up * 0.5f)) * Radius, ((-side * 0.87f) - (up * 0.5f)) * Radius };
        for (var i = 0; i < Segments; i++)
        {
            for (var k = 0; k < 3; k++)
            {
                var r0 = ring[k];
                var r1 = ring[(k + 1) % 3];
                var p00 = points[i] + r0;
                var p01 = points[i] + r1;
                var p10 = points[i + 1] + r0;
                var p11 = points[i + 1] + r1;
                surface.AddVertex(p00);
                surface.AddVertex(p10);
                surface.AddVertex(p11);
                surface.AddVertex(p00);
                surface.AddVertex(p11);
                surface.AddVertex(p01);
            }
        }
    }
}
