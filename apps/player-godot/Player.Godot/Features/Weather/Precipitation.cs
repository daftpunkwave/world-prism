/*
 * 核心职责：跟随镜头的降雪粒子——近景层（镜头前方 30 米内的雪片，任何缩放下都能看到雪在落）、远景层（罩在镜头焦点上空、
 *          随镜头距离放大的雪幕，让全城视角也看得出在下雪）、贴地雪流层（风大时沿风向横扫地面的雪粉）。
 * 交互契约：Update 每帧由天气节点调用：按 WeatherLook 的降雪、风强、风向与贴地雪流设置各层强度（AmountRatio）与运动；
 *          SetQuality 按画质与减少动效调整上限（减少动效时关闭全部降雪粒子）。粒子用世界坐标，镜头移动不拖拽空中的雪。
 * 约束与禁忌：粒子总数遵守天气预算（满强度 近 2000 + 远 2000 + 贴地 1200）；雪片是沿速度方向拉长的细条（面向镜头，
 *          风越大越斜），在白色雪地上靠拉长的轨迹与微弱自发光读出；受场景光照（夜里钠灯下是暖色）；不投影、不参与拾取。
 */
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Weather;

public sealed partial class Precipitation : Node3D
{
    private const int NearMax = 2000;
    private const int FarMax = 2000;
    private const int DriftMax = 1200;
    private readonly GpuParticles3D _near;
    private readonly GpuParticles3D _far;
    private readonly GpuParticles3D _drift;
    private readonly ParticleProcessMaterial _nearProcess;
    private readonly ParticleProcessMaterial _farProcess;
    private readonly ParticleProcessMaterial _driftProcess;
    private readonly QuadMesh _farMesh;
    private readonly QuadMesh _driftMesh;
    private float _scale = 1f;
    private bool _enabled = true;
    private float _appliedDistance = -1f;
    private static readonly Vector2 FarFlake = new(0.16f, 0.9f);

    public Precipitation()
    {
        Name = "Precipitation";
        _nearProcess = Process(new Vector3(20f, 1.5f, 20f), 3.2f, 4.6f);
        _near = Layer("Near", NearMax, 3.2f, _nearProcess, Flake(new Vector2(0.035f, 0.26f), 0.95f, true), new Aabb(new Vector3(-60, -60, -60), new Vector3(120, 100, 120)));
        _farProcess = Process(new Vector3(120f, 6f, 120f), 3f, 5f);
        _farMesh = Flake(FarFlake, 0.85f, false);
        _far = Layer("Far", FarMax, 9f, _farProcess, _farMesh, new Aabb(new Vector3(-1500, -900, -1500), new Vector3(3000, 1400, 3000)));
        _driftProcess = new ParticleProcessMaterial
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
            EmissionBoxExtents = new Vector3(120f, 0.6f, 120f),
            Direction = new Vector3(1, 0.05f, 0),
            Spread = 6f,
            InitialVelocityMin = 6f,
            InitialVelocityMax = 11f,
            Gravity = Vector3.Zero,
            ScaleMin = 0.6f,
            ScaleMax = 1.4f,
            TurbulenceEnabled = true,
            TurbulenceNoiseStrength = 0.6f,
            TurbulenceNoiseScale = 9f,
            ColorRamp = Ramp(0.16f),
        };
        _driftMesh = Flake(new Vector2(3.2f, 1.1f), 1f, false, soft: true);
        _drift = Layer("Drift", DriftMax, 4f, _driftProcess, _driftMesh, new Aabb(new Vector3(-1500, -200, -1500), new Vector3(3000, 400, 3000)));
        AddChild(_near);
        AddChild(_far);
        AddChild(_drift);
    }

    public void SetQuality(GraphicsQuality quality, bool reduceMotion)
    {
        _enabled = !reduceMotion;
        _scale = quality switch { GraphicsQuality.Low => 0.4f, GraphicsQuality.Medium => 0.7f, _ => 1f };
        _near.Amount = Mathf.Max(16, (int)(NearMax * _scale));
        _far.Amount = Mathf.Max(16, (int)(FarMax * _scale));
        _drift.Amount = Mathf.Max(16, (int)(DriftMax * _scale));
        Visible = _enabled;
    }

    /// <summary>按镜头与天气更新三层粒子。focus 为镜头视线与地面的交点，distance 为镜头到焦点的距离。</summary>
    public void Update(Camera3D camera, Vector3 focus, float distance, in WeatherLook look)
    {
        if (!_enabled) return;
        var forward = -camera.GlobalBasis.Z;
        var wind = new Vector3(look.WindDirection.X, 0f, look.WindDirection.Y);
        // 近景层：镜头前 24 米、略高于视线处成片落下；风越大，雪越斜。
        _near.GlobalPosition = camera.GlobalPosition + (forward * 24f) + Vector3.Up * 8f;
        _nearProcess.Gravity = (wind * Mathf.Lerp(0.4f, 9f, look.Wind)) + (Vector3.Down * 0.8f);
        _near.AmountRatio = Mathf.Clamp(look.Snowfall, 0f, 1f);
        _near.Emitting = look.Snowfall > 0.01f;

        // 远景层：罩在焦点上空，范围、雪片大小与下落速度随镜头距离成比例，屏幕上的观感在各级缩放下一致。
        var span = Mathf.Clamp(distance, 120f, 2400f);
        if (Mathf.Abs(span - _appliedDistance) > _appliedDistance * 0.12f)
        {
            _appliedDistance = span;
            var k = span / 320f;
            _farProcess.EmissionBoxExtents = new Vector3(0.55f * span, 0.05f * span, 0.55f * span);
            _farProcess.InitialVelocityMin = 3.4f * k;
            _farProcess.InitialVelocityMax = 5.2f * k;
            _farMesh.Size = FarFlake * k;
            _driftProcess.EmissionBoxExtents = new Vector3(0.45f * span, 0.6f * Mathf.Max(1f, k * 0.5f), 0.45f * span);
            _driftMesh.Size = new Vector2(3.2f, 1.1f) * Mathf.Max(1f, k * 0.8f);
        }
        var scale = span / 320f;
        _far.GlobalPosition = focus + (Vector3.Up * (0.11f * span));
        _farProcess.Gravity = wind * Mathf.Lerp(0.3f, 7f, look.Wind) * scale;
        _far.AmountRatio = Mathf.Clamp(look.Snowfall, 0f, 1f);
        _far.Emitting = look.Snowfall > 0.01f;

        // 贴地雪流：只在风大时出现，沿风向横扫，表现风吹雪而不是降雪。
        _drift.GlobalPosition = focus + (Vector3.Up * Mathf.Max(1.2f, 0.004f * span));
        _driftProcess.Direction = new Vector3(wind.X, 0.04f, wind.Z);
        _driftProcess.InitialVelocityMin = Mathf.Lerp(4f, 10f, look.Wind) * Mathf.Max(1f, scale * 0.7f);
        _driftProcess.InitialVelocityMax = Mathf.Lerp(7f, 16f, look.Wind) * Mathf.Max(1f, scale * 0.7f);
        _drift.AmountRatio = Mathf.Clamp(look.Drift * 0.7f, 0f, 1f);
        _drift.Emitting = look.Drift > 0.02f;
    }

    private static ParticleProcessMaterial Process(Vector3 extents, float speedMin, float speedMax) => new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
        EmissionBoxExtents = extents,
        Direction = Vector3.Down,
        Spread = 10f,
        InitialVelocityMin = speedMin,
        InitialVelocityMax = speedMax,
        Gravity = Vector3.Down * 0.8f,
        ScaleMin = 0.5f,
        ScaleMax = 1.3f,
        TurbulenceEnabled = true,
        TurbulenceNoiseStrength = 1.1f,
        TurbulenceNoiseScale = 5f,
        ColorRamp = Ramp(0.9f),
    };

    private static GpuParticles3D Layer(string name, int amount, float lifetime, ParticleProcessMaterial process, Mesh mesh, Aabb bounds) => new()
    {
        Name = name,
        Amount = amount,
        Lifetime = lifetime,
        Preprocess = lifetime,
        ProcessMaterial = process,
        DrawPass1 = mesh,
        VisibilityAabb = bounds,
        Randomness = 0.5f,
        LocalCoords = false,
        // 面向镜头、Y 轴沿速度：下落的雪是细长的轨迹，风大时自然倾斜。
        TransformAlign = name == "Drift" ? GpuParticles3D.TransformAlignEnum.Disabled : GpuParticles3D.TransformAlignEnum.ZBillboardYToVelocity,
        CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        FixedFps = 30,
        Emitting = false,
    };

    /// <summary>雪片：受光照的白色软圆片（逐顶点光照，夜里在钠灯下发暖）；近景层贴近镜头处淡出，避免糊在镜头上的大白点。</summary>
    private static QuadMesh Flake(Vector2 size, float alpha, bool nearFade, bool soft = false)
    {
        var material = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.PerVertex,
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            // 雪线由粒子系统按速度对齐（ZBillboardYToVelocity），材质本身不再做公告板；贴地雪流仍是公告板软片。
            BillboardMode = soft ? BaseMaterial3D.BillboardModeEnum.Particles : BaseMaterial3D.BillboardModeEnum.Disabled,
            BillboardKeepScale = true,
            VertexColorUseAsAlbedo = true,
            AlbedoColor = new Color(1f, 1f, 1f, alpha),
            AlbedoTexture = RadialTexture(soft),
            EmissionEnabled = true,
            Emission = new Color(0.34f, 0.36f, 0.4f),
            Roughness = 1f,
            CullMode = BaseMaterial3D.CullModeEnum.Disabled,
        };
        if (nearFade)
        {
            material.DistanceFadeMode = BaseMaterial3D.DistanceFadeModeEnum.PixelAlpha;
            material.DistanceFadeMinDistance = 2f;
            material.DistanceFadeMaxDistance = 9f;
        }
        return new QuadMesh { Size = size, Material = material };
    }

    private static GradientTexture2D RadialTexture(bool soft) => new()
    {
        Width = 32,
        Height = 32,
        Fill = GradientTexture2D.FillEnum.Radial,
        FillFrom = new Vector2(0.5f, 0.5f),
        FillTo = new Vector2(1f, 0.5f),
        Gradient = soft
            ? new Gradient { Colors = [new Color(1, 1, 1, 0.7f), new Color(1, 1, 1, 0.25f), new Color(1, 1, 1, 0)], Offsets = [0f, 0.5f, 1f] }
            : new Gradient { Colors = [new Color(1, 1, 1, 1), new Color(1, 1, 1, 0.55f), new Color(1, 1, 1, 0)], Offsets = [0f, 0.4f, 1f] },
    };

    private static GradientTexture1D Ramp(float alpha)
    {
        var gradient = new Gradient
        {
            Offsets = [0f, 0.12f, 0.8f, 1f],
            Colors = [new Color(1, 1, 1, 0), new Color(1, 1, 1, alpha), new Color(1, 1, 1, alpha * 0.8f), new Color(1, 1, 1, 0)],
        };
        return new GradientTexture1D { Gradient = gradient };
    }
}
