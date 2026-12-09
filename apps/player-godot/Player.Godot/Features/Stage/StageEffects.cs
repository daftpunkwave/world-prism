/*
 * 核心职责：舞台的灯光与粒子特效——烟囱与热站烟、中继排汽、食堂蒸汽、钠灯与探照灯、火盆与营火、孢子与锚区冷光；
 *          并承接天气调制：深度雾（能见度）、体积雾浓度、天空云量与风暴感、烟柱随风偏斜、旗面摆幅。降雪粒子属于天气功能。
 * 交互契约：挂点来自舞台布局；强度可由呈现层按读数调整（SetRelaySteam、SetNight）；SetWeather 由天气功能每帧调用；
 *          画质与减少动效偏好调整粒子数量。
 * 约束与禁忌：特效只说明状态（热、烟、光、危险），不满屏发光、不用粒子代替材质；粒子数量遵守各类上限。
 */
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Stage;

public sealed class StageEffects : IStageAtmosphere
{
    private readonly Node3D _root;
    private readonly StageLayout _layout;
    private readonly List<GpuParticles3D> _relaySteam = [];
    private readonly List<GpuParticles3D> _smoke = [];
    // 点光的固有参数（基础亮度、是否常亮、是否可开阴影）在创建时记下，夜色调整时直接读，不每帧查节点元数据；
    // Flicker 不为空时亮度交给闪烁节点按 BaseEnergy 合成，避免两处每帧互相覆盖。
    private readonly List<(OmniLight3D Light, float BaseEnergy, bool AlwaysOn, bool ShadowCandidate, LightFlicker? Flicker)> _lamps = [];
    private float _appliedLit = -1f;
    private bool _appliedShadows;
    private readonly List<SpotLight3D> _searchlights = [];
    private readonly List<(GpuParticles3D Particles, int BaseAmount)> _scalable = [];
    private readonly List<ParticleProcessMaterial> _windBent = [];
    private readonly global::Godot.Environment _environment;
    private OmniLight3D? _furnaceGlow;
    private OmniLight3D? _beacon;
    private WeatherLook _weather = WeatherLook.Neutral;
    private float _baseVolumetric;
    private float _appliedWind = -1f;
    private bool _lampShadows;

    public StageEffects(Node3D root, StageLayout layout, global::Godot.Environment environment)
    {
        _root = root;
        _layout = layout;
        _environment = environment;
        _baseVolumetric = environment.VolumetricFogDensity;
    }

    public WeatherLook Weather => _weather;

    /// <summary>当前风强（0–1），供旗面等舞台内部动画读取。</summary>
    public static float Wind { get; private set; } = 0.35f;

    /// <summary>
    /// 天气调制：深度雾按能见度（起止距离与最大浓度）设置，体积雾按比例加浓，天空云量与风暴感写入天空材质；
    /// 烟柱的漂移加速度随风向风强偏斜（风越大越贴地横飘）。
    /// </summary>
    public void SetWeather(in WeatherLook look)
    {
        _weather = look;
        Wind = look.Wind;
        _environment.FogDensity = Mathf.Max(0.0003f, look.FogAmount);
        _environment.FogDepthBegin = look.FogBegin;
        _environment.FogDepthEnd = Mathf.Max(look.FogEnd, look.FogBegin + 50f);
        _environment.FogSkyAffect = Mathf.Lerp(0.35f, 0.9f, look.Storm);
        _environment.VolumetricFogDensity = _baseVolumetric * look.VolumetricScale;
        if (_environment.Sky?.SkyMaterial is ShaderMaterial sky)
        {
            sky.SetShaderParameter("cloud_cover", look.CloudCover);
            sky.SetShaderParameter("storm", look.Storm);
        }
        if (Mathf.Abs(look.Wind - _appliedWind) < 0.02f) return;
        _appliedWind = look.Wind;
        var push = Mathf.Lerp(0.5f, 4.5f, look.Wind);
        var lift = Mathf.Lerp(0.35f, 0.08f, look.Wind);
        foreach (var process in _windBent) process.Gravity = new Vector3(look.WindDirection.X * push, lift, look.WindDirection.Y * push);
    }

    public void Build()
    {
        var parent = new Node3D { Name = "Effects" };
        _root.AddChild(parent);
        foreach (var light in _layout.Lights) parent.AddChild(CreateLight(light));
        foreach (var effect in _layout.Effects)
        {
            if (CreateEffect(effect) is { } particles) parent.AddChild(particles);
        }
    }

    /// <summary>中继排汽：稳定度越低越断续稀薄，中断时停排；功率读数没有公开，这里只反映稳定度。</summary>
    public void SetRelaySteam(float stability01)
    {
        foreach (var steam in _relaySteam)
        {
            steam.Emitting = stability01 > 0.02f;
            steam.AmountRatio = Mathf.Lerp(0.25f, 1f, stability01);
        }
        if (_furnaceGlow is not null) _furnaceGlow.LightEnergy = Mathf.Lerp(0.6f, 3.2f, stability01);
        if (_beacon is not null) _beacon.LightEnergy = stability01 > 0.02f ? Mathf.Lerp(0.4f, 2.0f, stability01) : 0f;
    }

    public float Night { get; private set; }

    public void SetNight(float night)
    {
        Night = night;
        // 白天灯光几乎看不见：除炉光、信标与锚区冷光外全部关灯（目标机上约省 3.6 毫秒的逐像素光源遍历）；
        // 风暴天的白天街灯提前亮起。入夜后钠灯与火光成为主光源，形成一个个暖色光池。
        var lit = Mathf.Max(night, Mathf.SmoothStep(0.45f, 0.9f, _weather.Storm) * 0.45f);
        var shadows = _lampShadows && night > 0.5f;
        // 夜色每帧只变化万分之几：亮度差不到 0.2% 且阴影开关没变时不重写上百盏灯的属性。
        if (Mathf.Abs(lit - _appliedLit) < 0.002f && shadows == _appliedShadows) return;
        _appliedLit = lit;
        _appliedShadows = shadows;
        var energy = Mathf.Lerp(0.18f, 1.35f, Mathf.SmoothStep(0.1f, 0.85f, lit));
        var on = lit > 0.08f;
        foreach (var (lamp, baseEnergy, always, shadowCandidate, flicker) in _lamps)
        {
            lamp.Visible = on || always;
            if (flicker is not null) flicker.BaseEnergy = baseEnergy * energy;
            else lamp.LightEnergy = baseEnergy * energy;
            // 点光阴影（炉光、火盆）每次有人走过都要重画六面立方阴影，只在夜里需要时打开。
            lamp.ShadowEnabled = shadows && shadowCandidate;
        }
        foreach (var light in _searchlights) light.Visible = night > 0.35f;
    }

    public void SetQuality(GraphicsQuality quality, bool reduceMotion)
    {
        var ratio = quality switch { GraphicsQuality.Low => 0.35f, GraphicsQuality.Medium => 0.7f, _ => 1f };
        if (reduceMotion) ratio *= 0.4f;
        foreach (var (particles, baseAmount) in _scalable) particles.Amount = Mathf.Max(8, (int)(baseAmount * ratio));
        _lampShadows = quality == GraphicsQuality.High;
        _appliedLit = -1f;
    }

    private Node3D CreateLight(LayoutPoint point)
    {
        switch (point.Kind)
        {
            case "searchlight":
                var spot = new SpotLight3D
                {
                    Position = point.Position,
                    LightColor = new Color(0.86f, 0.9f, 1f),
                    LightEnergy = 6f,
                    SpotRange = 90f,
                    SpotAngle = 11f,
                    SpotAttenuation = 0.8f,
                    ShadowEnabled = false,
                    LightVolumetricFogEnergy = 3.5f,
                    RotationDegrees = new Vector3(-24, GD.Randf() * 360, 0),
                };
                spot.AddChild(new SweepRotator { DegreesPerSecond = 9f });
                _searchlights.Add(spot);
                return spot;
            default:
                var (color, energy, range, shadow) = point.Kind switch
                {
                    "furnace-glow" => (new Color(1f, 0.48f, 0.18f), 3.2f, 24f, true),
                    "antenna-beacon" => (new Color(0.62f, 0.86f, 1f), 2.0f, 30f, false),
                    "sodium-lamp" => (new Color(1f, 0.6f, 0.26f), 4.2f, 24f, false),
                    "sodium-lamp-flicker" => (new Color(1f, 0.58f, 0.24f), 2.8f, 18f, false),
                    "brazier" or "campfire" => (new Color(1f, 0.48f, 0.18f), 4.0f, 16f, true),
                    "greenhouse-grow" => (new Color(0.86f, 0.62f, 1f), 1.6f, 14f, false),
                    "moss-glow" => (new Color(0.4f, 0.95f, 0.78f), 1.4f, 12f, false),
                    // 根庭菌光（根厅节点、幼体池、发光路灯）：青绿、范围小；泊星者灯带：冷青、常亮、比锚区信标小得多。
                    "bio-glow" => (new Color(0.32f, 1f, 0.66f), 1.8f, 11f, false),
                    "alien-strip" => (new Color(0.42f, 0.86f, 1f), 2.4f, 16f, false),
                    "anchor-light" => (new Color(0.4f, 0.88f, 1f), 6f, 48f, false),
                    "lantern" => (new Color(1f, 0.66f, 0.32f), 1.4f, 7f, false),
                    _ => (new Color(1f, 0.7f, 0.4f), 1.2f, 8f, false),
                };
                var omni = new OmniLight3D
                {
                    Name = "Light." + point.Kind,
                    Position = point.Position,
                    LightColor = color,
                    LightEnergy = energy,
                    OmniRange = range,
                    OmniAttenuation = 1.25f,
                    ShadowEnabled = false,
                    LightVolumetricFogEnergy = point.Kind.StartsWith("sodium", System.StringComparison.Ordinal) ? 2.2f : 1.2f,
                    // 小范围点光在拉远后只剩光点：按距离淡出，减少每像素的光源遍历。
                    DistanceFadeEnabled = true,
                    DistanceFadeBegin = range > 20f ? 420f : 220f,
                    DistanceFadeLength = 80f,
                };
                var flicker = point.Kind is "brazier" or "campfire" or "sodium-lamp-flicker" ? new LightFlicker { BaseEnergy = energy } : null;
                if (flicker is not null) omni.AddChild(flicker);
                if (point.Kind == "furnace-glow") _furnaceGlow = omni;
                if (point.Kind == "antenna-beacon") _beacon = omni;
                _lamps.Add((omni, energy, point.Kind is "furnace-glow" or "antenna-beacon" or "anchor-light" or "alien-strip", shadow, flicker));
                return omni;
        }
    }

    private GpuParticles3D? CreateEffect(LayoutPoint point)
    {
        GpuParticles3D? particles = point.Kind switch
        {
            "relay-steam" => Steam(140, 7f, 1.6f, new Color(0.88f, 0.9f, 0.92f, 0.55f), 3.5f),
            "chimney-smoke" => Steam(24, 6.5f, 0.6f, new Color(0.42f, 0.42f, 0.43f, 0.45f), 1.4f),
            "chimney-smoke-heavy" => Steam(60, 8f, 0.9f, new Color(0.3f, 0.3f, 0.31f, 0.6f), 2.2f),
            "kitchen-steam" => Steam(40, 4f, 0.8f, new Color(0.9f, 0.92f, 0.94f, 0.5f), 1.6f),
            "well-steam" => Steam(70, 9f, 1.1f, new Color(0.86f, 0.9f, 0.9f, 0.28f), 2.0f),
            "spillway-mist" => Steam(90, 5f, 0.4f, new Color(0.85f, 0.9f, 0.94f, 0.35f), 4f, 6f),
            "leak-drip" => Drips(),
            "brazier-fire" or "campfire" => Fire(point.Kind == "campfire" ? 70 : 40),
            "root-spores" => Spores(),
            "vault-dust" => Spores(new Color(0.9f, 0.86f, 0.76f, 0.4f), 60),
            "anchor-aurora" => Steam(30, 18f, 0.3f, new Color(0.45f, 0.9f, 1f, 0.25f), 10f, 4f, emissive: true),
            _ => null,
        };
        if (particles is null) return null;
        particles.Name = "Fx." + point.Kind;
        particles.Position = point.Position;
        if (point.Kind == "relay-steam") _relaySteam.Add(particles);
        if (point.Kind.StartsWith("chimney", System.StringComparison.Ordinal)) _smoke.Add(particles);
        _scalable.Add((particles, particles.Amount));
        return particles;
    }

    private GpuParticles3D Steam(int amount, float lifetime, float speed, Color color, float size, float spread = 0.6f, bool emissive = false)
    {
        var process = new ParticleProcessMaterial
        {
            Direction = new Vector3(0, 1, 0),
            Spread = 14f,
            InitialVelocityMin = speed * 0.7f,
            InitialVelocityMax = speed * 1.3f,
            Gravity = new Vector3(0.6f, 0.35f, 0.2f),
            DampingMin = 0.2f,
            DampingMax = 0.5f,
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
            EmissionSphereRadius = spread,
            ScaleMin = 0.7f,
            ScaleMax = 1.4f,
            ScaleCurve = Curve(0.35f, 1f, 1.8f),
            AngleMin = -180f,
            AngleMax = 180f,
            ColorRamp = Fade(color),
            TurbulenceEnabled = true,
            TurbulenceNoiseStrength = 0.6f,
            TurbulenceNoiseScale = 3f,
        };
        _windBent.Add(process);
        var mesh = new QuadMesh { Size = new Vector2(size, size), Material = SoftParticleMaterial(emissive) };
        return Particles(amount, lifetime, process, mesh, new Aabb(new Vector3(-40, -2, -40), new Vector3(80, 60, 80)));
    }

    private GpuParticles3D Fire(int amount)
    {
        var process = new ParticleProcessMaterial
        {
            Direction = Vector3.Up,
            Spread = 10f,
            InitialVelocityMin = 0.6f,
            InitialVelocityMax = 1.4f,
            Gravity = new Vector3(0, 1.2f, 0),
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
            EmissionSphereRadius = 0.28f,
            ScaleMin = 0.4f,
            ScaleMax = 0.9f,
            ScaleCurve = Curve(1f, 0.7f, 0.1f),
            ColorRamp = Gradient((0f, new Color(1f, 0.75f, 0.35f, 0.9f)), (0.45f, new Color(1f, 0.38f, 0.12f, 0.7f)), (1f, new Color(0.25f, 0.2f, 0.18f, 0f))),
        };
        var mesh = new QuadMesh { Size = new Vector2(0.6f, 0.8f), Material = SoftParticleMaterial(true) };
        return Particles(amount, 0.9f, process, mesh, new Aabb(new Vector3(-2, -1, -2), new Vector3(4, 5, 4)));
    }

    private GpuParticles3D Drips()
    {
        var process = new ParticleProcessMaterial
        {
            Direction = Vector3.Down,
            Gravity = new Vector3(0, -9.8f, 0),
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
            EmissionBoxExtents = new Vector3(2.5f, 0.1f, 0.2f),
            ScaleMin = 0.4f,
            ScaleMax = 0.7f,
            ColorRamp = Fade(new Color(0.8f, 0.88f, 0.94f, 0.6f)),
        };
        var mesh = new QuadMesh { Size = new Vector2(0.05f, 0.25f), Material = SoftParticleMaterial(false) };
        return Particles(40, 0.9f, process, mesh, new Aabb(new Vector3(-4, -10, -2), new Vector3(8, 12, 4)));
    }

    private GpuParticles3D Spores(Color? color = null, int amount = 90)
    {
        var process = new ParticleProcessMaterial
        {
            Direction = Vector3.Up,
            Spread = 180f,
            InitialVelocityMin = 0.05f,
            InitialVelocityMax = 0.25f,
            Gravity = new Vector3(0, 0.03f, 0),
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
            EmissionSphereRadius = 3.5f,
            ScaleMin = 0.4f,
            ScaleMax = 1f,
            ColorRamp = Fade(color ?? new Color(0.6f, 1f, 0.85f, 0.75f)),
            TurbulenceEnabled = true,
            TurbulenceNoiseStrength = 0.3f,
        };
        var mesh = new QuadMesh { Size = new Vector2(0.08f, 0.08f), Material = SoftParticleMaterial(true) };
        return Particles(amount, 6f, process, mesh, new Aabb(new Vector3(-6, -1, -6), new Vector3(12, 8, 12)));
    }

    private static Material SoftParticleMaterial(bool emissive)
    {
        var material = new StandardMaterial3D
        {
            ShadingMode = emissive ? BaseMaterial3D.ShadingModeEnum.Unshaded : BaseMaterial3D.ShadingModeEnum.PerPixel,
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles,
            BillboardKeepScale = true,
            VertexColorUseAsAlbedo = true,
            AlbedoTexture = RadialTexture(64),
            ProximityFadeEnabled = true,
            ProximityFadeDistance = 1.5f,
            DistanceFadeMode = BaseMaterial3D.DistanceFadeModeEnum.PixelAlpha,
            DistanceFadeMinDistance = 0.5f,
            DistanceFadeMaxDistance = 4f,
            CullMode = BaseMaterial3D.CullModeEnum.Disabled,
        };
        if (emissive) material.BlendMode = BaseMaterial3D.BlendModeEnum.Add;
        return material;
    }

    private static GpuParticles3D Particles(int amount, float lifetime, ParticleProcessMaterial process, Mesh mesh, Aabb bounds) => new()
    {
        Amount = amount,
        Lifetime = lifetime,
        ProcessMaterial = process,
        DrawPass1 = mesh,
        VisibilityAabb = bounds,
        Randomness = 0.6f,
        Preprocess = lifetime,
        CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        FixedFps = 30,
    };

    private static GradientTexture2D RadialTexture(int size) => new()
    {
        Width = size,
        Height = size,
        Fill = GradientTexture2D.FillEnum.Radial,
        FillFrom = new Vector2(0.5f, 0.5f),
        FillTo = new Vector2(1f, 0.5f),
        Gradient = new Gradient { Colors = [new Color(1, 1, 1, 1), new Color(1, 1, 1, 0.45f), new Color(1, 1, 1, 0)], Offsets = [0f, 0.45f, 1f] },
    };

    private static GradientTexture1D Fade(Color color) =>
        Gradient((0f, color with { A = 0f }), (0.15f, color), (0.7f, color with { A = color.A * 0.6f }), (1f, color with { A = 0f }));

    private static GradientTexture1D Gradient(params (float Offset, Color Color)[] stops)
    {
        var gradient = new Gradient();
        gradient.Offsets = System.Array.ConvertAll(stops, s => s.Offset);
        gradient.Colors = System.Array.ConvertAll(stops, s => s.Color);
        return new GradientTexture1D { Gradient = gradient };
    }

    private static CurveTexture Curve(float start, float mid, float end)
    {
        var curve = new Curve();
        curve.MaxValue = 3f;
        curve.AddPoint(new Vector2(0, start));
        curve.AddPoint(new Vector2(0.5f, mid));
        curve.AddPoint(new Vector2(1, end));
        return new CurveTexture { Curve = curve };
    }
}

/// <summary>火光与故障钠灯的闪烁；只改光强，不影响任何读数。</summary>
public sealed partial class LightFlicker : Node
{
    public float BaseEnergy { get; set; } = 1f;

    private double _time;

    public override void _Process(double delta)
    {
        _time += delta;
        if (GetParent() is not Light3D light) return;
        var noise = Mathf.Sin((float)_time * 13f) * 0.12f + Mathf.Sin(((float)_time * 7.3f) + 1.3f) * 0.1f + Mathf.Sin((float)_time * 23f) * 0.05f;
        light.LightEnergy = BaseEnergy * (0.85f + noise);
    }
}

/// <summary>哨塔探照灯的缓慢扫掠。</summary>
public sealed partial class SweepRotator : Node
{
    public float DegreesPerSecond { get; set; } = 10f;

    public override void _Process(double delta)
    {
        if (GetParent() is Node3D parent) parent.RotateY(Mathf.DegToRad(DegreesPerSecond * (float)delta));
    }
}

/// <summary>风力水泵转子：绕自身 Z 轴匀速转动。</summary>
public sealed partial class SpinRotator : Node
{
    public float RadiansPerSecond { get; set; } = 1f;

    /// <summary>本地转轴：风力水泵的转子绕 Z（Vector3.Back），矿井井架的绞轮绕 X（Vector3.Right）。</summary>
    public Vector3 Axis { get; set; } = Vector3.Back;

    public override void _Process(double delta)
    {
        if (GetParent() is Node3D parent) parent.RotateObjectLocal(Axis, RadiansPerSecond * (float)delta);
    }
}
