/*
 * 核心职责：单支队伍的展示实例——履带运输车与派系旗、车灯与排气；停放、沿已知路线按出发与名义完成 tick 插值行驶、或在路线上缓慢示意在途。
 * 交互契约：由场景呈现 provider 调用 Park/Travel/Patrol；拾取体在 Actors 碰撞层并带 team_id 元数据。
 * 约束与禁忌：插值进度只来自投影 tick，到达名义完成 tick 后停在路线终点等待投影更新，不自行宣布完成。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Core.Protocol;

namespace WorldPrism.Player.Godot.Features.World;

public sealed partial class TeamActor : Node3D
{
    private const string VehicleScene = "res://Assets/vehicles/hauler/veh.hauler.tracked.glb";
    private readonly Color _factionColor;
    private List<Vector3>? _route;
    private float[]? _cumulative;
    private int _departTick;
    private int _arriveTick;
    private PresenterClock? _clock;
    private bool _patrol;
    private double _patrolTime;
    private Vector3 _parkPosition;
    private float _parkYaw;
    private TeamStatus _status;
    private OmniLight3D? _headlight;
    private GpuParticles3D? _exhaust;

    private TeamActor(string teamId, Color factionColor)
    {
        TeamId = teamId;
        _factionColor = factionColor;
    }

    public string TeamId { get; }

    public static TeamActor? Create(string teamId, Color factionColor)
    {
        if (!ResourceLoader.Exists(VehicleScene)) return null;
        var actor = new TeamActor(teamId, factionColor) { Name = "Team." + teamId };
        var vehicle = GD.Load<PackedScene>(VehicleScene).Instantiate<Node3D>();
        actor.AddChild(vehicle);
        return actor;
    }

    public override void _Ready()
    {
        var body = new StaticBody3D { Name = "Pick", CollisionLayer = StageCollisionLayers.Actors, CollisionMask = 0 };
        body.SetMeta(PickMeta.TeamId, TeamId);
        body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new Vector3(2.6f, 2.6f, 5.8f) }, Position = new Vector3(0, 1.3f, 0) });
        AddChild(body);
        var banner = new MeshInstance3D
        {
            Mesh = new QuadMesh { Size = new Vector2(0.9f, 0.6f) },
            Position = new Vector3(0.9f, 3.0f, 2.3f),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = new StandardMaterial3D { AlbedoColor = _factionColor, CullMode = BaseMaterial3D.CullModeEnum.Disabled, Roughness = 0.9f },
        };
        banner.AddChild(new BannerSway());
        AddChild(banner);
        var pole = new MeshInstance3D { Mesh = new CylinderMesh { TopRadius = 0.025f, BottomRadius = 0.025f, Height = 1.6f }, Position = new Vector3(0.45f, 2.5f, 2.3f) };
        AddChild(pole);
        _headlight = new OmniLight3D { LightColor = new Color(1f, 0.85f, 0.6f), LightEnergy = 0f, OmniRange = 9f, Position = new Vector3(0, 2.0f, -3.4f) };
        AddChild(_headlight);
        _exhaust = new GpuParticles3D
        {
            Amount = 18,
            Lifetime = 2.5f,
            Emitting = false,
            Position = new Vector3(-0.85f, 3.9f, 1.2f),
            ProcessMaterial = new ParticleProcessMaterial
            {
                Direction = Vector3.Up, Spread = 12f, InitialVelocityMin = 0.6f, InitialVelocityMax = 1.1f, Gravity = new Vector3(0.4f, 0.3f, 0),
                ScaleMin = 0.6f, ScaleMax = 1.4f,
            },
            DrawPass1 = new QuadMesh
            {
                Size = new Vector2(0.9f, 0.9f),
                Material = new StandardMaterial3D
                {
                    Transparency = BaseMaterial3D.TransparencyEnum.Alpha, BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles,
                    AlbedoColor = new Color(0.3f, 0.3f, 0.32f, 0.35f), ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                },
            },
        };
        AddChild(_exhaust);
    }

    public void Park(Vector3 position, float yawDegrees, TeamStatus status)
    {
        var wasMoving = _route is not null || _patrol;
        _route = null;
        _cumulative = null;
        _patrol = false;
        _status = status;
        _parkPosition = position;
        _parkYaw = Mathf.DegToRad(yawDegrees);
        if (!wasMoving && Position == Vector3.Zero) Position = position;
    }

    public void Travel(List<Vector3> route, int departTick, int arriveTick, PresenterClock? clock)
    {
        _patrol = false;
        _route = route;
        _departTick = departTick;
        _arriveTick = Math.Max(arriveTick, departTick + 1);
        _clock = clock;
        _cumulative = new float[route.Count];
        for (var i = 1; i < route.Count; i++) _cumulative[i] = _cumulative[i - 1] + route[i].DistanceTo(route[i - 1]);
    }

    public void Patrol(List<Vector3> route)
    {
        if (_patrol) return;
        Travel(route, 0, 1, null);
        _patrol = true;
    }

    private float _highlight = -1f;
    private List<GeometryInstance3D>? _geometry;

    /// <summary>值没变就不重写；车体网格在首次使用时收集一次（车灯、尾气等之后不再增减网格）。</summary>
    public void SetHighlight(float value)
    {
        if (Mathf.IsEqualApprox(value, _highlight)) return;
        _highlight = value;
        _geometry ??= NodeWalk.Collect<GeometryInstance3D>(this);
        foreach (var geometry in _geometry) geometry.SetInstanceShaderParameter("highlight", value);
    }

    public override void _Process(double delta)
    {
        var dt = (float)delta;
        var moving = false;
        if (_route is { Count: > 1 } && _cumulative is not null)
        {
            float progress;
            if (_patrol)
            {
                _patrolTime += delta;
                progress = 0.5f - (0.5f * Mathf.Cos((float)_patrolTime * 0.05f));
            }
            else
            {
                var tick = _clock?.VisualTick ?? _departTick;
                progress = Mathf.Clamp((float)((tick - _departTick) / (_arriveTick - _departTick)), 0f, 1f);
            }
            var distance = progress * _cumulative[^1];
            var (point, direction) = Sample(distance);
            moving = Position.DistanceTo(point) > 0.02f;
            Position = Position.Lerp(point, 1f - Mathf.Exp(-dt * 6f));
            if (direction.LengthSquared() > 0.0001f)
                Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, Mathf.Atan2(direction.X, direction.Z), 1f - Mathf.Exp(-dt * 5f)), 0);
        }
        else
        {
            moving = Position.DistanceTo(_parkPosition) > 0.3f;
            Position = Position.Lerp(_parkPosition, 1f - Mathf.Exp(-dt * 2.5f));
            Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, _parkYaw, 1f - Mathf.Exp(-dt * 2f)), 0);
        }
        if (_headlight is not null) _headlight.LightEnergy = moving || _status == TeamStatus.Traveling ? 2.2f : 0f;
        if (_exhaust is not null) _exhaust.Emitting = moving || _status is TeamStatus.Traveling or TeamStatus.Working;
    }

    private (Vector3 Point, Vector3 Direction) Sample(float distance)
    {
        var route = _route!;
        var cumulative = _cumulative!;
        var index = Array.BinarySearch(cumulative, distance);
        if (index < 0) index = ~index;
        index = Math.Clamp(index, 1, route.Count - 1);
        var segment = cumulative[index] - cumulative[index - 1];
        var t = segment > 0 ? (distance - cumulative[index - 1]) / segment : 0f;
        return (route[index - 1].Lerp(route[index], t), route[index] - route[index - 1]);
    }
}

/// <summary>派系旗随风摆动，减少动效时由宿主暂停处理节点即可停止。</summary>
public sealed partial class BannerSway : Node
{
    private double _time = GD.Randf() * 10;

    public override void _Process(double delta)
    {
        _time += delta;
        if (GetParent() is Node3D banner) banner.Rotation = new Vector3(0, Mathf.Sin((float)_time * 1.7f) * 0.25f, Mathf.Sin((float)_time * 2.3f) * 0.05f);
    }
}
