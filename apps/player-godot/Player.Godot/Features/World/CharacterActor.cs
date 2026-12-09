/*
 * 核心职责：单个人物的展示实例——角色模型、待机/行走/交谈动画、在站位之间的平滑移动、受伤与“正在回应”的状态表现、悬停与选中高亮、拾取碰撞。
 * 交互契约：由场景呈现 provider 创建并按投影调用 MoveTo/SetState/SetHighlight；拾取体在 Actors 碰撞层并带 agent_id 元数据。
 * 约束与禁忌：移动只是展示插值，目标位置只来自投影给出的节点；不播放与状态无关的动作。
 */
using System;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.World;

public sealed partial class CharacterActor : Node3D
{
    private readonly Node3D _model;
    private readonly Color _factionColor;
    private AnimationPlayer? _animation;
    private Vector3 _target;
    private float _targetYaw;
    private bool _injured;
    private bool _talking;
    private float _highlight;
    private MeshInstance3D? _ring;
    private OmniLight3D? _talkLight;

    private readonly float _walkSpeed;

    public CharacterActor(string agentId, Node3D model, Color factionColor, float walkSpeed)
    {
        AgentId = agentId;
        _walkSpeed = walkSpeed;
        _model = model;
        _factionColor = factionColor;
    }

    public string AgentId { get; }

    public override void _Ready()
    {
        AddChild(_model);
        _animation = NodeWalk.First<AnimationPlayer>(_model);
        foreach (var name in new[] { "idle", "walk", "talk" })
        {
            if (_animation?.GetAnimation(name) is { } clip) clip.LoopMode = Animation.LoopModeEnum.Linear;
        }
        if (_animation is not null) _animation.Seek(GD.Randf() * 2.0, true);
        Play("idle");

        var body = new StaticBody3D { Name = "Pick", CollisionLayer = StageCollisionLayers.Actors, CollisionMask = 0 };
        body.SetMeta(PickMeta.AgentId, AgentId);
        body.AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.55f, Height = 2.1f }, Position = new Vector3(0, 1.05f, 0) });
        AddChild(body);

        _ring = new MeshInstance3D
        {
            Name = "FactionRing",
            Mesh = new TorusMesh { InnerRadius = 0.48f, OuterRadius = 0.58f, Rings = 32, RingSegments = 6 },
            Position = new Vector3(0, 0.04f, 0),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = new StandardMaterial3D
            {
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                AlbedoColor = _factionColor with { A = 0.55f },
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                EmissionEnabled = true,
                Emission = _factionColor,
                EmissionEnergyMultiplier = 0.4f,
            },
        };
        AddChild(_ring);
        _talkLight = new OmniLight3D { LightColor = new Color(1f, 0.78f, 0.5f), LightEnergy = 0f, OmniRange = 3.5f, Position = new Vector3(0, 2.4f, 0.4f) };
        AddChild(_talkLight);
    }

    public void PlaceImmediately(Vector3 position, float yawDegrees)
    {
        Position = _target = position;
        _targetYaw = Mathf.DegToRad(yawDegrees);
        Rotation = new Vector3(0, _targetYaw, 0);
    }

    public void MoveTo(Vector3 position, float yawDegrees)
    {
        // 跨地点的换位距离很长：直接换到新站位，避免人物穿越荒野；同地点内才步行过去。
        if (position.DistanceTo(Position) > 60f)
        {
            PlaceImmediately(position, yawDegrees);
            return;
        }
        _target = position;
        _targetYaw = Mathf.DegToRad(yawDegrees);
    }

    public void SetState(bool injured, bool talking)
    {
        _injured = injured;
        _talking = talking;
    }

    public void SetHighlight(float value)
    {
        // 每次投影更新与悬停变化都会调用：值没变就不重写实例参数（模型网格在首次使用时收集一次）。
        if (Mathf.IsEqualApprox(value, _highlight) && _meshes is not null) return;
        _highlight = value;
        _meshes ??= NodeWalk.Collect<GeometryInstance3D>(_model);
        foreach (var mesh in _meshes) mesh.SetInstanceShaderParameter("highlight", value);
        if (_ring?.MaterialOverride is StandardMaterial3D material)
        {
            material.AlbedoColor = (value > 0 ? new Color(0.95f, 0.75f, 0.4f) : _factionColor) with { A = value > 0 ? 0.9f : 0.55f };
            material.EmissionEnergyMultiplier = value > 0 ? 1.4f : 0.4f;
        }
    }

    public override void _Process(double delta)
    {
        var dt = (float)delta;
        var offset = _target - Position;
        offset.Y = 0;
        var moving = offset.Length() > 0.08f;
        if (moving)
        {
            var step = Mathf.Min(offset.Length(), _walkSpeed * (_injured ? 0.6f : 1f) * dt);
            var direction = offset.Normalized();
            Position += direction * step;
            Position = Position with { Y = Mathf.Lerp(Position.Y, _target.Y, 0.2f) };
            var heading = Mathf.Atan2(direction.X, direction.Z);
            Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, heading, 1f - Mathf.Exp(-dt * 8f)), 0);
            Play("walk", _injured ? 0.6f : 1f);
        }
        else
        {
            Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, _targetYaw, 1f - Mathf.Exp(-dt * 4f)), 0);
            Play(_talking ? "talk" : "idle", _injured ? 0.7f : 1f);
        }
        // 受伤：身体略微前倾，读作“带伤”；不使用流血或夸张表现。
        _model.Rotation = new Vector3(_injured ? 0.12f : 0f, 0, 0);
        if (_talkLight is not null) _talkLight.LightEnergy = Mathf.Lerp(_talkLight.LightEnergy, _talking ? 0.8f : 0f, 1f - Mathf.Exp(-dt * 3f));
    }

    private void Play(string name, float speed = 1f)
    {
        if (_animation is null || !_animation.HasAnimation(name)) return;
        if (_animation.CurrentAnimation != name) _animation.Play(name, customBlend: 0.3f);
        _animation.SpeedScale = speed;
    }

    private System.Collections.Generic.List<GeometryInstance3D>? _meshes;
}
