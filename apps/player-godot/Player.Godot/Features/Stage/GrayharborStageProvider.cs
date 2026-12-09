/*
 * 核心职责：外壳层静态舞台 provider——搭建灰港近城的 3D 世界：天空与环境光、太阳、体积雾、地形与水体、九条道路、建筑与地标、散布植被、
 *          灯光与特效挂点，并提供地点锚点、站位、道路路径与地面高度查询（IWorldStage）。
 * 交互契约：静态舞台在登录前即可作为背景；所有随投影变化的表现（读数、人物、队伍、道路状态）由会话层的场景呈现 provider 负责。
 *          画质偏好调整阴影、SDFGI、体积雾与散布可见距离，不改变任何世界结果。
 * 约束与禁忌：舞台不订阅会话或投影；地点与道路以服务端 nodeId/roadId 为键，舞台中不存在的 ID 由呈现层显式报告缺项。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Stage;

public sealed class GrayharborStageProvider : IClientProvider, IWorldStage
{
    private const string TerrainAsset = "environments/grayharbor/env.grayharbor.terrain.glb";
    private const string RoadsAsset = "environments/grayharbor/env.grayharbor.roads.glb";
    private readonly Dictionary<string, SiteAnchor> _sites = new(StringComparer.Ordinal);
    private readonly Dictionary<string, Node3D> _roadNodes = new(StringComparer.Ordinal);
    private readonly Dictionary<string, Node3D> _landmarks = new(StringComparer.Ordinal);
    private readonly List<MultiMeshInstance3D> _scatter = [];
    private readonly List<GeometryInstance3D> _smallProps = [];
    private ShadowLod? _shadowLod;
    private ScatterShadowLod? _scatterShadowLod;

    private ScatterShadowLod AddScatterShadowLod()
    {
        var lod = new ScatterShadowLod(_scatter, Sun) { Name = "ScatterShadowLod" };
        Root.AddChild(lod);
        return lod;
    }

    private ShadowLod AddShadowLod()
    {
        var lod = new ShadowLod(Sun, Environment) { Name = "ShadowLod" };
        Root.AddChild(lod);
        return lod;
    }
    private StageLayout _layout = null!;
    private MaterialLibrary _materials = null!;
    private AssetInstancer _instancer = null!;
    private WorldEnvironment _worldEnvironment = null!;
    private PhysicsDirectSpaceState3D? _space;
    // 地面高度查询每帧都有（天气取镜头落点、规划求解、镜头贴地）：复用同一个射线参数对象，不每次新建。
    private PhysicsRayQueryParameters3D? _groundQuery;
    private IDisposable? _preferenceSubscription;

    public Node3D Root { get; private set; } = null!;

    public IReadOnlyDictionary<string, SiteAnchor> Sites => _sites;

    public global::Godot.Environment Environment { get; private set; } = null!;

    public DirectionalLight3D Sun { get; private set; } = null!;

    public StageEffects Effects { get; private set; } = null!;

    public IStageAtmosphere Atmosphere => Effects;

    public void Start(ProviderContext context)
    {
        var preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _layout = StageLayout.Load("res://Assets/environments/grayharbor/stage-layout.json", "res://Assets/environments/grayharbor/road-paths.json");
        _materials = new MaterialLibrary();
        _instancer = new AssetInstancer(_materials);
        Root = new Node3D { Name = "GrayharborStage" };
        context.WorldRoot.AddChild(Root);

        BuildAtmosphere();
        BuildTerrain();
        BuildRoads();
        BuildInstances();
        BuildCables();
        BuildScatter();
        BuildFlags();
        Effects = new StageEffects(Root, _layout, Environment);
        Effects.Build();
        foreach (var (nodeId, site) in _layout.Sites)
            _sites[nodeId] = new SiteAnchor(nodeId, site.Center, site.Focus, site.Label, site.HitRadius);

        ApplyGraphics(preferences.Current);
        _preferenceSubscription = preferences.Subscribe(ApplyGraphics);
        context.Log($"stage built: {_layout.Instances.Count} instances, {_scatter.Count} scatter batches, {_materials.SharedMaterialCount} shared materials, missing assets {_instancer.MissingAssets}");
        foreach (var missing in _instancer.Missing) context.Log("stage asset missing: " + missing);
        context.Provide<IWorldStage>(this);
    }

    public IReadOnlyList<StandingSpot> CharacterSpots(string nodeId) =>
        _layout.Sites.TryGetValue(nodeId, out var site)
            ? site.CharacterSpots.Select(s => new StandingSpot(s.Id, s.Position, s.YawDegrees, s.PreferredAgents)).ToList()
            : [];

    public IReadOnlyList<ParkingSpot> TeamSpots(string nodeId) =>
        _layout.Sites.TryGetValue(nodeId, out var site) ? site.TeamSpots.Select(t => new ParkingSpot(t.Position, t.Yaw)).ToList() : [];

    public IReadOnlyList<Vector3> RoadPath(string roadId) => _layout.Roads.TryGetValue(roadId, out var road) ? road.Points : [];

    public string? RoadStart(string roadId) => _layout.Roads.TryGetValue(roadId, out var road) ? road.FromNodeId : null;

    public Node3D? RoadNode(string roadId) => _roadNodes.GetValueOrDefault(roadId);

    public Texture2D? SurfaceTexture(string surface, string channel, string resolution) => _materials.Texture(surface, channel, resolution);

    public IReadOnlyList<Vector2> PlayBounds => _layout.PlayBounds;

    public IReadOnlyList<WorldLandmark> Landmarks => _layout.Landmarks;

    public CityGrid? City => _layout.City;

    public IReadOnlyList<WalkZone> WalkZones => _layout.WalkZones;

    public Node3D? Landmark(string assetKey) => _landmarks.GetValueOrDefault(assetKey);

    public Node3D? InstantiateAsset(string asset)
    {
        var node = _instancer.Instantiate(asset, "none");
        if (node?.FindChild("Rotor", true, false) is Node3D rotor)
            rotor.AddChild(new SpinRotator { Axis = asset.Contains("/mine/", System.StringComparison.Ordinal) ? Vector3.Right : Vector3.Back, RadiansPerSecond = 2.4f });
        return node;
    }

    public float GroundHeight(Vector3 position)
    {
        _space ??= Root.GetWorld3D()?.DirectSpaceState;
        if (_space is null) return position.Y;
        _groundQuery ??= PhysicsRayQueryParameters3D.Create(Vector3.Zero, Vector3.Down, StageCollisionLayers.World);
        _groundQuery.From = new Vector3(position.X, 400, position.Z);
        _groundQuery.To = new Vector3(position.X, -60, position.Z);
        var hit = _space.IntersectRay(_groundQuery);
        return hit.Count > 0 ? ((Vector3)hit["position"]).Y : position.Y;
    }

    public void Dispose()
    {
        _preferenceSubscription?.Dispose();
        if (GodotObject.IsInstanceValid(Root)) Root.QueueFree();
    }

    private void BuildAtmosphere()
    {
        var sky = new ShaderMaterial { Shader = GD.Load<Shader>("res://Assets/materials/shaders/gh_sky.gdshader") };
        sky.SetShaderParameter("cloud_noise", new NoiseTexture2D
        {
            Width = 512, Height = 512, Seamless = true, GenerateMipmaps = true,
            Noise = new FastNoiseLite { Frequency = 0.008f, FractalOctaves = 5, Seed = 77, NoiseType = FastNoiseLite.NoiseTypeEnum.Perlin },
        });
        Environment = new global::Godot.Environment
        {
            BackgroundMode = global::Godot.Environment.BGMode.Sky,
            // 天空随昼夜缓慢变化：辐照度分帧增量更新即可，不必每帧整张重算。
            Sky = new Sky { SkyMaterial = sky, RadianceSize = Sky.RadianceSizeEnum.Size128, ProcessMode = Sky.ProcessModeEnum.Incremental },
            AmbientLightSource = global::Godot.Environment.AmbientSource.Sky,
            AmbientLightSkyContribution = 0.85f,
            AmbientLightEnergy = 0.9f,
            ReflectedLightSource = global::Godot.Environment.ReflectionSource.Sky,
            TonemapMode = global::Godot.Environment.ToneMapper.Agx,
            TonemapExposure = 1.05f,
            TonemapWhite = 6.0f,
            SsaoEnabled = true,
            SsaoRadius = 2.2f,
            SsaoIntensity = 2.8f,
            SsaoPower = 1.6f,
            SsaoDetail = 0.6f,
            SsilEnabled = true,
            SsilRadius = 6.0f,
            SsilIntensity = 1.1f,
            SsrEnabled = true,
            SsrMaxSteps = 48,
            GlowEnabled = true,
            GlowIntensity = 0.85f,
            GlowStrength = 0.9f,
            GlowBloom = 0.08f,
            GlowHdrThreshold = 1.1f,
            GlowBlendMode = global::Godot.Environment.GlowBlendModeEnum.Softlight,
            GlowNormalized = true,
            FogEnabled = true,
            FogMode = global::Godot.Environment.FogModeEnum.Depth,
            FogLightColor = new Color(0.62f, 0.67f, 0.72f),
            FogLightEnergy = 0.9f,
            FogSunScatter = 0.12f,
            FogDensity = 0.00032f,
            FogAerialPerspective = 0.32f,
            FogSkyAffect = 0.35f,
            FogHeight = 12f,
            FogHeightDensity = 0.006f,
            FogDepthBegin = 420f,
            FogDepthEnd = 6500f,
            VolumetricFogEnabled = true,
            VolumetricFogDensity = 0.0016f,
            VolumetricFogAlbedo = new Color(0.82f, 0.85f, 0.88f),
            VolumetricFogLength = 260f,
            VolumetricFogDetailSpread = 2f,
            VolumetricFogAnisotropy = 0.35f,
            VolumetricFogTemporalReprojectionEnabled = true,
            AdjustmentEnabled = true,
            AdjustmentContrast = 1.16f,
            AdjustmentColorCorrection = BuildGrade(),
            AdjustmentSaturation = 0.86f,
        };
        // 只保留中间三级辉光：钠灯与炉光的晕圈来自这几级，最细与最粗两级对画面贡献小但开销高。
        for (var level = 0; level < 7; level++) Environment.SetGlowLevel(level, level is >= 1 and <= 3 ? 1.0f : 0.0f);
        _worldEnvironment = new WorldEnvironment { Name = "Environment", Environment = Environment };
        Root.AddChild(_worldEnvironment);

        Sun = new DirectionalLight3D
        {
            Name = "Sun",
            LightColor = new Color(0.93f, 0.92f, 0.88f),
            LightEnergy = 1.35f,
            ShadowEnabled = true,
            ShadowBlur = 1.1f,
            DirectionalShadowMode = DirectionalLight3D.ShadowMode.Parallel4Splits,
            DirectionalShadowMaxDistance = 520f,
            DirectionalShadowBlendSplits = true,
            DirectionalShadowFadeStart = 0.85f,
            LightAngularDistance = 1.2f,
            RotationDegrees = new Vector3(-36f, -52f, 0f),
            LightVolumetricFogEnergy = 1.4f,
        };
        Root.AddChild(Sun);
    }

    /// <summary>
    /// 调色：分离色调——暗部压向冷蓝绿，高光留一点暖，中间调基本不动；只做轻微的电影感，不改变色相关系。
    /// </summary>
    private static GradientTexture1D BuildGrade()
    {
        var gradient = new Gradient();
        gradient.SetColor(0, new Color(0.02f, 0.035f, 0.05f));
        gradient.SetOffset(0, 0f);
        gradient.SetColor(1, new Color(1f, 0.985f, 0.95f));
        gradient.SetOffset(1, 1f);
        gradient.AddPoint(0.22f, new Color(0.17f, 0.21f, 0.25f));
        gradient.AddPoint(0.5f, new Color(0.49f, 0.5f, 0.5f));
        gradient.AddPoint(0.78f, new Color(0.8f, 0.78f, 0.74f));
        return new GradientTexture1D { Gradient = gradient, Width = 256 };
    }

    private void BuildTerrain()
    {
        var terrain = _instancer.Instantiate(TerrainAsset, "none");
        if (terrain is null) return;
        terrain.Name = "Terrain";
        Root.AddChild(terrain);
        foreach (var mesh in Descendants<MeshInstance3D>(terrain))
        {
            var name = mesh.Name.ToString();
            if (name.StartsWith("UCX_", StringComparison.Ordinal))
            {
                var body = new StaticBody3D { Name = "TerrainCollision", CollisionLayer = StageCollisionLayers.World, CollisionMask = 0 };
                body.AddChild(new CollisionShape3D { Shape = mesh.Mesh.CreateTrimeshShape() });
                mesh.AddChild(body);
                mesh.Visible = false;
            }
            else if (name.Contains("water-reservoir", StringComparison.Ordinal))
            {
                mesh.MaterialOverride = _materials.Water(new Vector2(0.004f, 0.002f), 0.15f);
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
            else if (name.Contains("water-ice", StringComparison.Ordinal))
            {
                // 冰河：几乎不流动、冰面占满。
                mesh.MaterialOverride = _materials.Water(new Vector2(0.0f, -0.004f), 1.0f);
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
            else if (name.Contains("water-warm", StringComparison.Ordinal))
            {
                // 暖谷环水与温泉：地热水面，不结冰。
                mesh.MaterialOverride = _materials.WarmWater();
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
            else if (name.Contains("water-bay", StringComparison.Ordinal) || name.Contains("water-sea", StringComparison.Ordinal))
            {
                mesh.MaterialOverride = _materials.Water(new Vector2(0.006f, 0.0f), -0.1f);
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
            else if (name.Contains("water-", StringComparison.Ordinal))
            {
                mesh.MaterialOverride = _materials.Water(new Vector2(0.0f, -0.05f), -0.25f);
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
            else if (name.Contains("horizon", StringComparison.Ordinal))
            {
                mesh.MaterialOverride = _materials.Horizon();
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
            else
            {
                mesh.MaterialOverride = _materials.Terrain();
                // 地形起伏平缓，自投影几乎不可见，却要在每个阴影级联里重绘 22 万三角面。
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                mesh.GIMode = GeometryInstance3D.GIModeEnum.Static;
            }
        }
    }

    private void BuildRoads()
    {
        var roads = _instancer.Instantiate(RoadsAsset, "none");
        if (roads is null) return;
        roads.Name = "Roads";
        Root.AddChild(roads);
        foreach (var mesh in Descendants<MeshInstance3D>(roads))
        {
            // Godot 节点名不允许 '.'，导入时会替换为 '_'；道路 ID 本身只含字母、数字与 '-'，可安全还原。
            var name = mesh.Name.ToString().Replace('_', '.');
            const string prefix = "env.grayharbor.road.";
            if (name.StartsWith("env.grayharbor.trail.", StringComparison.Ordinal) || name.StartsWith("env.grayharbor.street.", StringComparison.Ordinal))
            {
                // 外域小径与城内街道只是表现：共用路面材质，不接受道路状态、不参与道路拾取。
                mesh.MaterialOverride = _materials.Road();
                mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                continue;
            }
            if (!name.StartsWith(prefix, StringComparison.Ordinal)) continue;
            var roadId = name[prefix.Length..];
            mesh.MaterialOverride = _materials.Road();
            mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            _roadNodes[roadId] = mesh;
            var body = new StaticBody3D { Name = "RoadPick", CollisionLayer = StageCollisionLayers.Roads, CollisionMask = 0 };
            body.SetMeta(PickMeta.RoadId, roadId);
            body.AddChild(new CollisionShape3D { Shape = mesh.Mesh.CreateTrimeshShape() });
            mesh.AddChild(body);
        }
    }

    private void BuildInstances()
    {
        var parent = new Node3D { Name = "Structures" };
        Root.AddChild(parent);
        // 逐个实例化（不合批）：Forward+ 渲染器已对同网格同材质的表面自动实例化绘制；实测把城区建筑合成 MultiMesh
        // 反而让 GPU 帧时间增加 3–8 毫秒——合批后失去逐栋的视锥剔除、距离 LOD 与阴影级联剔除。
        foreach (var instance in _layout.Instances)
        {
            var node = _instancer.Instantiate(instance.Asset, instance.Collision);
            if (node is null) continue;
            node.Position = instance.Position;
            node.RotationDegrees = new Vector3(0, instance.YawDegrees, 0);
            if (instance.Site is not null) node.SetMeta("site", instance.Site);
            parent.AddChild(node);
            // 杂物（货堆、木箱、路灯、围栏等）：拉远后看不清，按画质档设可见距离且不投影，省下全城视角的阴影与三角形。
            if (instance.Kind == "prop")
            {
                foreach (var geometry in Descendants<GeometryInstance3D>(node))
                {
                    geometry.VisibilityRangeEnd = 320f;
                    geometry.VisibilityRangeEndMargin = 40f;
                    geometry.VisibilityRangeFadeMode = GeometryInstance3D.VisibilityRangeFadeModeEnum.Self;
                    geometry.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                    _smallProps.Add(geometry);
                }
            }
            // 泊星者观测塔：扫描头“像一把慢慢转动的尺”（设定），模型中名为 Scanner 的子节点绕自身轴旋转。
            if (node.FindChild("Scanner", true, false) is Node3D scanner)
                scanner.AddChild(new SweepRotator { DegreesPerSecond = 6f });
            // 转子：风力水泵绕自身 Z 轴转动；矿井井架的绞轮绕 X 轴、转得更快（矿笼在升降）；泊星者锚桩的光环绕竖轴慢转。
            if (node.FindChild("Rotor", true, false) is Node3D rotor)
            {
                var mine = instance.Asset.Contains("/mine/", System.StringComparison.Ordinal);
                var pylon = instance.Asset.Contains("/alien-pylon/", System.StringComparison.Ordinal);
                rotor.AddChild(new SpinRotator
                {
                    Axis = mine ? Vector3.Right : pylon ? Vector3.Up : Vector3.Back,
                    RadiansPerSecond = (mine ? 2.6f : pylon ? 0.14f : 0.8f) + ((instance.Position.X % 7f) + 7f) % 7f * (pylon ? 0.01f : 0.08f),
                });
            }
            if (instance.Kind is "landmark" or "checkpoint")
            {
                var key = instance.Asset.GetFile().GetBaseName();
                if (instance.Kind == "checkpoint") key += "@" + instance.Site + "@" + _landmarks.Count;
                _landmarks[key] = node;
            }
        }
    }

    private void BuildCables()
    {
        if (StageCables.FromLayout(_layout) is { } cables) Root.AddChild(cables);
    }

    private void BuildScatter()
    {
        var parent = new Node3D { Name = "Scatter" };
        Root.AddChild(parent);
        foreach (var batch in _layout.Scatter)
        {
            foreach (var multimesh in _instancer.BuildMultiMeshes(batch.Asset, batch.Transforms))
            {
                parent.AddChild(multimesh);
                _scatter.Add(multimesh);
            }
        }
    }

    /// <summary>议事厅前五面派系旗：布面用派系色与细横纹，随风摆动；旗面不写文字。</summary>
    private void BuildFlags()
    {
        var parent = new Node3D { Name = "CouncilFlags" };
        Root.AddChild(parent);
        foreach (var flag in _layout.Flags)
        {
            var color = Shared.UiTokens.Faction(flag.FactionId ?? string.Empty);
            var cloth = new MeshInstance3D
            {
                Name = "Flag." + flag.FactionId,
                Mesh = new PlaneMesh { Size = new Vector2(1.8f, 1.1f), SubdivideWidth = 8, SubdivideDepth = 4, Orientation = PlaneMesh.OrientationEnum.Z },
                Position = flag.Position + new Vector3(0.92f, -0.55f, 0f),
                CastShadow = GeometryInstance3D.ShadowCastingSetting.On,
                MaterialOverride = new StandardMaterial3D
                {
                    AlbedoColor = color.Darkened(0.15f),
                    AlbedoTexture = _materials.Texture("trim.fabric.canvas", "BC", "1k"),
                    NormalEnabled = true,
                    NormalTexture = _materials.Texture("trim.fabric.canvas", "N", "1k"),
                    Roughness = 0.92f,
                    CullMode = BaseMaterial3D.CullModeEnum.Disabled,
                },
            };
            cloth.AddChild(new FlagFlutter());
            parent.AddChild(cloth);
        }
    }

    private void ApplyGraphics(PlayerPreferences preferences)
    {
        var quality = preferences.Graphics;
        // 画质档位以目标机（GTX 1060 3GB，1080p）全城视角 30 FPS 为准：SSIL 只在高档且以半分辨率运行；
        // SSR 只给水面与湿地增色，斜俯视下收益小，仅高档开启且限制步数。
        Environment.SsaoEnabled = quality != GraphicsQuality.Low;
        Environment.SsilEnabled = false;
        Environment.SsrEnabled = quality == GraphicsQuality.High;
        Environment.SsrMaxSteps = 24;
        Environment.VolumetricFogEnabled = quality != GraphicsQuality.Low;
        Environment.SdfgiEnabled = false;
        RenderingServer.EnvironmentSetSsaoQuality(quality == GraphicsQuality.High ? RenderingServer.EnvironmentSsaoQuality.Medium : RenderingServer.EnvironmentSsaoQuality.Low,
            true, 0.5f, 2, 50f, 300f);
        RenderingServer.EnvironmentSetVolumetricFogVolumeSize(quality == GraphicsQuality.High ? 80 : 64, quality == GraphicsQuality.High ? 40 : 32);
        // 抗锯齿：高档 TAA（斜俯视的雪地与细杆件上最稳定）；中档 SMAA；低档 FXAA。
        var viewport = Root.GetViewport();
        viewport.Msaa3D = Viewport.Msaa.Disabled;
        // 中档改用 SMAA：目标机上 TAA 约 2.6–3.6 毫秒，SMAA 约 1 毫秒，斜俯视下细杆件稍有闪烁但可接受。
        viewport.UseTaa = quality == GraphicsQuality.High;
        viewport.ScreenSpaceAA = quality switch
        {
            GraphicsQuality.Low => Viewport.ScreenSpaceAAEnum.Fxaa,
            GraphicsQuality.Medium => Viewport.ScreenSpaceAAEnum.Smaa,
            _ => Viewport.ScreenSpaceAAEnum.Disabled,
        };
        // 阴影：高档用 4 级分割；拉远到全城视角时由 ShadowLod 自动降为 2 级并缩短距离（远处阴影只占几个像素，4 级分割的开销约 8 ms）。
        Sun.DirectionalShadowMode = quality == GraphicsQuality.High ? DirectionalLight3D.ShadowMode.Parallel4Splits : DirectionalLight3D.ShadowMode.Parallel2Splits;
        Sun.DirectionalShadowMaxDistance = quality switch { GraphicsQuality.Low => 200f, GraphicsQuality.Medium => 280f, _ => 360f };
        _shadowLod ??= AddShadowLod();
        _shadowLod.Configure(quality);
        // 辉光：目标机上是单项最大开销（约 5 ms）。高档保留三级（钠灯与炉光的柔和晕圈）；中档只留中间一级并降低强度；低档关闭。
        Environment.GlowEnabled = quality != GraphicsQuality.Low;
        for (var level = 0; level < 7; level++)
            Environment.SetGlowLevel(level, quality == GraphicsQuality.High ? (level is >= 1 and <= 3 ? 1.0f : 0.0f) : (level == 2 ? 1.0f : 0.0f));
        Environment.GlowIntensity = quality == GraphicsQuality.High ? 0.85f : 1.1f;
        // 网格 LOD：低中档更早切换到简化网格（城区肌理加密后，全城视角的三角形数主要来自远处的住房与杂物）。
        Root.GetViewport().MeshLodThreshold = quality switch { GraphicsQuality.Low => 8f, GraphicsQuality.Medium => 5f, _ => 4f };
        foreach (var geometry in _smallProps)
            geometry.VisibilityRangeEnd = quality switch { GraphicsQuality.Low => 180f, GraphicsQuality.Medium => 320f, _ => 480f };
        _instancer.DetailMeshes.RemoveAll(detail => !GodotObject.IsInstanceValid(detail));
        foreach (var detail in _instancer.DetailMeshes) detail.VisibilityRangeEnd = AssetInstancer.DetailRange(quality);
        var range = quality switch { GraphicsQuality.Low => 600f, GraphicsQuality.Medium => 1100f, _ => 1600f };
        foreach (var multimesh in _scatter)
        {
            if (!multimesh.HasMeta("base_range")) multimesh.SetMeta("base_range", multimesh.VisibilityRangeEnd);
            var baseRange = (float)multimesh.GetMeta("base_range");
            if (baseRange > 0) multimesh.VisibilityRangeEnd = Mathf.Min(baseRange, range);
            // 树木阴影：针叶林约 6800 棵，全部投影时阴影级联要重绘数百万三角形；中低档只让镜头附近（阴影距离内）的林块投影，
            // 远处的林块由 SSAO 与地形色彩表现体积。高档保留全部树影。
            if (!multimesh.HasMeta("base_shadow")) multimesh.SetMeta("base_shadow", (int)multimesh.CastShadow);
            var baseShadow = (GeometryInstance3D.ShadowCastingSetting)(int)multimesh.GetMeta("base_shadow");
            multimesh.CastShadow = quality == GraphicsQuality.High ? baseShadow : GeometryInstance3D.ShadowCastingSetting.Off;
        }
        _scatterShadowLod ??= AddScatterShadowLod();
        _scatterShadowLod.Enabled = quality != GraphicsQuality.High;
        Effects.SetQuality(quality, preferences.ReduceMotion);
        RenderingServer.GlobalShaderParameterSet("gh_highlight_contrast", preferences.HighContrast ? 1.0f : 0.0f);
    }

    private static IEnumerable<T> Descendants<T>(Node node) where T : Node
    {
        foreach (var child in node.GetChildren())
        {
            if (child is T typed) yield return typed;
            foreach (var nested in Descendants<T>(child)) yield return nested;
        }
    }
}
