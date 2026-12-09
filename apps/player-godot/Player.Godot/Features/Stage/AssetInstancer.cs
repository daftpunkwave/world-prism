/*
 * 核心职责：实例化打包的 GLB 场景、替换为材质库的共享材质、生成碰撞代理，并为同类散布资产构建 MultiMesh。
 * 交互契约：GLB 内名为 UCX_* 的网格转换为静态凹面碰撞并隐藏；建筑可选生成包围盒碰撞；带 Mask 顶点色的网格保留顶点色输入。
 *          高精度建筑的小细节子网格 Detail（瓦片、拱石、铆钉、灯具、杂物）登记到 DetailMeshes，由舞台按画质设可见距离，且不参与碰撞。
 *          散布资产只取 GLB 中的第一个网格，按空间格分块为多个 MultiMesh，并通过 INSTANCE_CUSTOM 提供风摆相位。
 * 约束与禁忌：只在主线程调用；同一路径的 PackedScene 与网格只加载一次。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Stage;

public sealed class AssetInstancer
{
    private readonly MaterialLibrary _materials;
    private readonly Dictionary<string, PackedScene?> _scenes = new(StringComparer.Ordinal);
    private readonly Dictionary<string, Mesh?> _scatterMeshes = new(StringComparer.Ordinal);

    public AssetInstancer(MaterialLibrary materials)
    {
        _materials = materials;
    }

    public int MissingAssets => Missing.Count;

    public HashSet<string> Missing { get; } = new(StringComparer.Ordinal);

    /// <summary>已实例化的高精度建筑细节子网格（名为 Detail）；舞台按画质统一设置可见距离。</summary>
    public List<GeometryInstance3D> DetailMeshes { get; } = [];

    /// <summary>细节子网格的可见距离（米）：近景与街区视角完整，全城视角只画主体（细节在那里只占几个像素）。</summary>
    public static float DetailRange(GraphicsQuality quality) => quality switch
    {
        GraphicsQuality.Low => 110f,
        GraphicsQuality.Medium => 170f,
        _ => 240f,
    };

    public Node3D? Instantiate(string asset, string collision)
    {
        // 小道具（灯杆、箱桶、火盆）的阴影在斜俯视下只有几个像素，却要在每个阴影级联重绘：只让建筑与地标投影。
        var castsShadow = !asset.StartsWith("props/", StringComparison.Ordinal);
        var scene = LoadScene(asset);
        if (scene is null)
        {
            Missing.Add(asset);
            return null;
        }
        var root = scene.Instantiate<Node3D>();
        ApplyMaterials(root);
        if (!castsShadow) SetShadows(root, GeometryInstance3D.ShadowCastingSetting.Off);
        foreach (var detail in CollectMeshes(root).Where(m => m.Name == "Detail"))
        {
            detail.VisibilityRangeEndMargin = 30f;
            detail.VisibilityRangeFadeMode = GeometryInstance3D.VisibilityRangeFadeModeEnum.Self;
            DetailMeshes.Add(detail);
        }
        if (collision is "box" or "mesh") BuildCollision(root, collision == "mesh");
        return root;
    }

    public void ApplyMaterials(Node node)
    {
        if (node is MeshInstance3D mesh)
        {
            if (mesh.Name.ToString().StartsWith("UCX_", StringComparison.Ordinal))
            {
                mesh.Visible = false;
            }
            else if (mesh.Mesh is { } source)
            {
                for (var surface = 0; surface < source.GetSurfaceCount(); surface++)
                {
                    var name = source.SurfaceGetMaterial(surface)?.ResourceName ?? string.Empty;
                    if (_materials.Resolve(name, HasVertexColor(source, surface)) is { } resolved) mesh.SetSurfaceOverrideMaterial(surface, resolved);
                }
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.On;
            }
        }
        foreach (var child in node.GetChildren()) ApplyMaterials(child);
    }

    /// <summary>散布用网格：材质替换后返回带共享材质的网格副本。</summary>
    public Mesh? ScatterMesh(string asset)
    {
        if (_scatterMeshes.TryGetValue(asset, out var cached)) return cached;
        var scene = LoadScene(asset);
        Mesh? result = null;
        if (scene is not null)
        {
            var root = scene.Instantiate<Node3D>();
            var meshInstance = FindMesh(root);
            if (meshInstance?.Mesh is { } source) result = WithLibraryMaterials(source, asset);
            root.QueueFree();
        }
        if (result is null) Missing.Add(asset);
        _scatterMeshes[asset] = result;
        return result;
    }

    /// <summary>网格副本：各表面换成材质库的共享材质（植被缺绑定时生成叶片材质）。</summary>
    private Mesh WithLibraryMaterials(Mesh source, string asset)
    {
        var copy = (Mesh)source.Duplicate();
        for (var surface = 0; surface < copy.GetSurfaceCount(); surface++)
        {
            var material = copy.SurfaceGetMaterial(surface);
            var name = material?.ResourceName ?? string.Empty;
            var replacement = _materials.Resolve(name, HasVertexColor(copy, surface));
            if (replacement is null && material is BaseMaterial3D baseMaterial && IsVegetation(asset))
                replacement = _materials.Foliage(baseMaterial, asset + ":" + surface);
            if (replacement is not null) copy.SurfaceSetMaterial(surface, replacement);
        }
        return copy;
    }

    /// <summary>
    /// 把同一资产的散布实例按 128 米空间格分块：每块一个 MultiMesh，使视锥剔除、网格 LOD 与可见距离按块生效
    /// （整图一个 MultiMesh 的包围盒覆盖全图，永远不会被剔除）。低矮地被不投影。
    /// </summary>
    public IEnumerable<MultiMeshInstance3D> BuildMultiMeshes(string asset, IReadOnlyList<(Vector3 Position, float YawRadians, float Scale)> transforms)
    {
        const float cell = 128f;
        var mesh = ScatterMesh(asset);
        if (mesh is null || transforms.Count == 0) yield break;
        var random = new RandomNumberGenerator { Seed = (ulong)asset.GetHashCode() };
        // 低矮地被（灌丛、树桩、苔石与暖谷的 gc-* 芦苇、蕨、睡莲、菌簇）：不投影、380 米外淡出。
        var groundCover = asset.Contains("shrub", StringComparison.Ordinal) || asset.Contains("stump", StringComparison.Ordinal)
                          || asset.Contains("rock-", StringComparison.Ordinal) || asset.Contains(".gc-", StringComparison.Ordinal);
        foreach (var chunk in transforms.GroupBy(t => (Mathf.FloorToInt(t.Position.X / cell), Mathf.FloorToInt(t.Position.Z / cell))))
        {
            var items = chunk.ToList();
            var multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = mesh, InstanceCount = items.Count };
            for (var index = 0; index < items.Count; index++)
            {
                var (position, yaw, scale) = items[index];
                multimesh.SetInstanceTransform(index, new Transform3D(new Basis(Vector3.Up, yaw).Scaled(Vector3.One * scale), position));
                multimesh.SetInstanceCustomData(index, new Color(random.Randf(), 0, 0, 0));
            }
            yield return new MultiMeshInstance3D
            {
                Name = $"Scatter.{asset.GetFile().GetBaseName()}.{chunk.Key.Item1}_{chunk.Key.Item2}",
                Multimesh = multimesh,
                CastShadow = groundCover ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On,
                VisibilityRangeEnd = groundCover ? 380f : IsVegetation(asset) ? 1600f : 0f,
                VisibilityRangeEndMargin = 40f,
                VisibilityRangeFadeMode = GeometryInstance3D.VisibilityRangeFadeModeEnum.Self,
            };
        }
    }

    private static void SetShadows(Node node, GeometryInstance3D.ShadowCastingSetting setting)
    {
        if (node is GeometryInstance3D geometry) geometry.CastShadow = setting;
        foreach (var child in node.GetChildren()) SetShadows(child, setting);
    }

    private static bool HasVertexColor(Mesh mesh, int surface) =>
        mesh is ArrayMesh array && (array.SurfaceGetFormat(surface) & Mesh.ArrayFormat.FormatColor) != 0;

    private static bool IsVegetation(string asset) => asset.Contains("/vegetation/", StringComparison.Ordinal);

    private PackedScene? LoadScene(string asset)
    {
        if (_scenes.TryGetValue(asset, out var cached)) return cached;
        var path = StageLayout.AssetRoot + asset;
        var scene = ResourceLoader.Exists(path) ? GD.Load<PackedScene>(path) : null;
        _scenes[asset] = scene;
        return scene;
    }

    private static MeshInstance3D? FindMesh(Node node)
    {
        if (node is MeshInstance3D mesh && !mesh.Name.ToString().StartsWith("UCX_", StringComparison.Ordinal)) return mesh;
        foreach (var child in node.GetChildren())
        {
            if (FindMesh(child) is { } found) return found;
        }
        return null;
    }

    private static void BuildCollision(Node3D root, bool fullMesh)
    {
        var body = new StaticBody3D { Name = "Collision", CollisionLayer = StageCollisionLayers.World, CollisionMask = 0 };
        var added = false;
        foreach (var mesh in CollectMeshes(root))
        {
            if (mesh.Mesh is null || mesh.Name == "Detail") continue;
            var isProxy = mesh.Name.ToString().StartsWith("UCX_", StringComparison.Ordinal);
            if (!fullMesh && !isProxy)
            {
                var bounds = mesh.GetAabb();
                var shape = new CollisionShape3D { Shape = new BoxShape3D { Size = bounds.Size }, Position = mesh.Position + bounds.GetCenter() };
                body.AddChild(shape);
                added = true;
            }
            else if (fullMesh || isProxy)
            {
                body.AddChild(new CollisionShape3D { Shape = mesh.Mesh.CreateTrimeshShape(), Transform = mesh.Transform });
                added = true;
            }
        }
        if (added) root.AddChild(body);
        else body.QueueFree();
    }

    private static IEnumerable<MeshInstance3D> CollectMeshes(Node node)
    {
        if (node is MeshInstance3D mesh) yield return mesh;
        foreach (var child in node.GetChildren())
            foreach (var nested in CollectMeshes(child)) yield return nested;
    }
}
