/*
 * 核心职责：一名群众（人、驮兽、幼体或无人机）：沿步行网闲逛，按日程走向活动点（围火交谈、坐歇、劳作、进门、驮兽与幼体的歇处），
 *          到点后朝向规定方向、播放对应动画并停留一段时间；队列成员跟在排头后面按间距行进；离镜头过远时隐藏并冻结动画。
 * 交互契约：由 CrowdProvider 创建并挂在 Crowd 节点下；动画名 idle / walk / talk / work / sit 来自原型 model.json（缺失时退回 idle）；
 *          悬浮（hover）的无人机原点在地面、模型自带离地高度；夜里（Night 高）按族群作息：巡裔与灰港收工、聚到火边与门口，
 *          泊星者轮班照常劳作，根庭园护一部分人夜里照看幼体与园圃；布局给了值守点（watch）的地方也有人守夜；白天更多劳作与走动；
 *          当前在做的事写在节点元数据 wp_activity（walk / 活动点种类），供评审统计。
 * 约束与禁忌：只是氛围表现——不代表投影中的实体、不可拾取、不参与规则；随机数由种子决定，可复现；不做避障与物理。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.World;

public sealed partial class Pedestrian : Node3D
{
    private const float CullDistance = 380f;
    private readonly WalkGraph _graph;
    private readonly Node3D _model;
    private readonly ICameraPort _camera;
    private readonly Func<float> _night;
    private readonly RandomNumberGenerator _random;
    private readonly CrowdArchetype _archetype;
    private readonly float _speed;
    private readonly float _animationSpeed;
    private readonly float _lane;
    private readonly Pedestrian? _leader;
    private readonly float _gap;
    private readonly List<(int Edge, bool Forward)> _route = [];
    private AnimationPlayer? _animation;
    private int _edge;
    private bool _forward;
    private float _distance;
    private float _stay;
    private int _spot = -1;
    private int _slot = -1;
    private double _cullTimer;
    private string _clip = string.Empty;
    private Vector3 _trail;
    private bool _nightShift;

    public Pedestrian(WalkGraph graph, Node3D model, ICameraPort camera, Func<float> night, uint seed, CrowdArchetype archetype,
        Pedestrian? leader = null, float gap = 0f, float pace = 0f)
    {
        _graph = graph;
        _model = model;
        _camera = camera;
        _night = night;
        _archetype = archetype;
        _random = new RandomNumberGenerator { Seed = seed };
        _leader = leader;
        _gap = gap;
        var baseSpeed = Mathf.Max(archetype.WalkSpeed, 0.2f);
        // 队列：排头按全队最慢成员的步速（pace）行进，成员与排头同速；散人各有快慢。
        _speed = leader is not null ? leader._speed : pace > 0f ? pace : _random.RandfRange(0.88f, 1.18f) * baseSpeed;
        _animationSpeed = _speed / baseSpeed;
        _lane = archetype.IsPerson && leader is null ? _random.RandfRange(-graph.Zone.Lane, graph.Zone.Lane) : 0f;
        _edge = _random.RandiRange(0, Math.Max(0, graph.Zone.Edges.Count - 1));
        if (graph.IsSpotEdge(_edge)) _edge = graph.Wander(graph.Zone.Edges[_edge].A, -1, _random);
        _forward = _random.Randf() < 0.5f;
        _distance = _random.Randf() * graph.Length(_edge);
    }

    public override void _Ready()
    {
        var scale = _archetype.IsPerson ? _random.RandfRange(0.95f, 1.05f) : _random.RandfRange(0.92f, 1.06f);
        _model.Scale = new Vector3(scale, scale, scale);
        AddChild(_model);
        _animation = NodeWalk.First<AnimationPlayer>(_model);
        foreach (var name in new[] { "idle", "walk", "talk", "work", "sit" })
            if (_animation?.HasAnimation(name) == true && _animation.GetAnimation(name) is { } clip) clip.LoopMode = Animation.LoopModeEnum.Linear;
        _animation?.Seek(_random.Randf() * 1.5, true);
        if (_leader is null) Play("walk");
        // 开局时多数人已经在做事：直接落在活动点上（停留时间随机，已过去一部分），场面不是“所有人都在走”。
        if (_leader is null && _random.Randf() < 0.6f && TryPlan(true)) return;
        Place(0f);
    }

    public override void _Process(double delta)
    {
        _cullTimer -= delta;
        if (_cullTimer <= 0)
        {
            _cullTimer = 0.5 + (_random.Randf() * 0.2);
            var visible = GlobalPosition.DistanceSquaredTo(_camera.Camera.GlobalPosition) < CullDistance * CullDistance;
            if (visible != Visible)
            {
                Visible = visible;
                if (_animation is not null) _animation.Active = visible;
            }
        }
        var dt = (float)delta;
        if (_leader is not null)
        {
            Follow(dt);
            return;
        }
        if (_stay > 0)
        {
            // 不可见时也照常计时，保证镜头移回来时人已换了事做（只是不更新姿态）。
            _stay -= dt;
            if (_stay <= 0) Leave();
            return;
        }
        if (!Visible && _route.Count == 0)
        {
            // 远处只推进距离不取样，省下每帧的折线查询。
            _distance += _speed * dt;
            if (_distance >= _graph.Length(_edge)) Arrive();
            return;
        }
        Advance(dt);
    }

    private void Advance(float dt)
    {
        _distance += _speed * dt;
        // 抵达活动点或就地驻足后不能再采样折线：那会把站位拉回支路起点，两个人就可能挤在同一处。
        if (_distance >= _graph.Length(_edge)) Arrive();
        if (_stay <= 0) Place(dt);
    }

    /// <summary>走到边的尽头：按路线继续、到达活动点或在路口随机转向；偶尔就地驻足。</summary>
    private void Arrive()
    {
        var node = _forward ? _graph.Zone.Edges[_edge].B : _graph.Zone.Edges[_edge].A;
        _distance = 0f;
        if (_route.Count > 0)
        {
            (_edge, _forward) = _route[0];
            _route.RemoveAt(0);
            return;
        }
        if (_spot >= 0 && node == _graph.Zone.Spots[_spot].Node)
        {
            Begin();
            return;
        }
        if (_random.Randf() < Appetite() && TryPlan(false)) return;
        var next = _graph.Wander(node, _edge, _random);
        if (next < 0) return;
        _forward = _graph.Zone.Edges[next].A == node;
        _edge = next;
        if (_random.Randf() < 0.1f)
        {
            _stay = _random.RandfRange(1.5f, 4.5f);
            Play("idle");
        }
    }

    /// <summary>想去做事的概率：夜里人更想回火边与门口；生物与无人机更常停下来吃草、蜷伏或扫描。</summary>
    private float Appetite() => _archetype.Kind switch
    {
        "creature" => 0.45f,
        "drone" => 0.4f,
        _ => 0.45f + (0.2f * _night()),
    };

    private bool Accepts(string kind)
    {
        // 驮兽去兽栏与草料处（beast），根庭幼体去温池浅处（grub）。
        if (_archetype.Kind == "creature") return _archetype.Locomotion == "crawl" ? kind == "grub" : kind == "beast";
        if (_archetype.Kind == "drone") return kind is "work" or "watch";
        return kind switch
        {
            "gather" => true,
            "seat" => _archetype.Clips.Contains("sit"),
            // 夜里只有轮班的人还在干活（见 NightShift）。
            "work" => _night() < 0.75f || _nightShift,
            "door" or "watch" => true,
            _ => false,
        };
    }

    /// <summary>这一次出门是否当夜班：泊星者按轮班照常劳作；根庭园护约四成夜里照看幼体与园圃；其余族群入夜收工。</summary>
    private bool NightShift() => _archetype.Species switch
    {
        "alien" => true,
        "flora" => _random.Randf() < 0.4f,
        _ => false,
    };

    /// <summary>挑一个活动点并规划路线；teleport 为开局直接落座。</summary>
    private bool TryPlan(bool teleport)
    {
        var here = _graph.Sample(_edge, _forward ? _distance : _graph.Length(_edge) - _distance).Position;
        _nightShift = NightShift();
        var spot = _graph.Reserve(here, Accepts, _random, out var slot, teleport ? 400f : 80f);
        if (spot < 0) return false;
        var target = _graph.Zone.Spots[spot].Node;
        if (teleport)
        {
            var into = _graph.Adjacency[target].Count > 0 ? _graph.Adjacency[target][0] : -1;
            if (into < 0)
            {
                _graph.Release(spot, slot);
                return false;
            }
            (_spot, _slot) = (spot, slot);
            _edge = into;
            _forward = _graph.Zone.Edges[into].B == target;
            _distance = _graph.Length(into);
            Begin();
            _stay *= _random.RandfRange(0.15f, 1f);
            return true;
        }
        var node = _forward ? _graph.Zone.Edges[_edge].B : _graph.Zone.Edges[_edge].A;
        var route = _graph.Route(node, target);
        if (route is null || route.Count > 40)
        {
            _graph.Release(spot, slot);
            return false;
        }
        (_spot, _slot) = (spot, slot);
        _route.Clear();
        _route.AddRange(route);
        if (_route.Count == 0)
        {
            Begin();
            return true;
        }
        (_edge, _forward) = _route[0];
        _route.RemoveAt(0);
        return true;
    }

    /// <summary>到达活动点：围火的人按站位号分站一圈，门口的人并排站开，其余人站在点上；面向规定方向并播放对应动画。</summary>
    private void Begin()
    {
        var spot = _graph.Zone.Spots[_spot];
        var center = _graph.Zone.Nodes[spot.Node];
        var yaw = Mathf.DegToRad(spot.YawDegrees);
        var position = center;
        if (spot.Kind == "gather")
        {
            var angle = yaw + Mathf.Pi + ((_slot - 1.5f) * 0.55f);
            position = center + (new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle)) * 1.1f);
            yaw = angle + Mathf.Pi;
        }
        else if (spot.Kind == "door" && _slot > 0)
        {
            // 0 号站正中，1、2 号在两侧各让开 0.75 米（沿门的左右方向）。
            var side = (_slot % 2 == 1 ? 1f : -1f) * 0.75f * ((_slot + 1) / 2);
            position = center + (new Vector3(Mathf.Cos(yaw), 0, -Mathf.Sin(yaw)) * side);
        }
        GlobalPosition = position;
        Rotation = new Vector3(0, yaw, 0);
        var (clip, minimum, maximum) = spot.Kind switch
        {
            // 一处营地里任何时刻都该有一半左右的人在火边、座上或手头有活：停留比走过去的路程长得多。
            "gather" => ("talk", 30f, 90f),
            "seat" => ("sit", 40f, 120f),
            "work" => ("work", 30f, 90f),
            "beast" => ("work", 25f, 70f),
            "grub" => ("work", 30f, 80f),
            "door" => ("idle", 6f, 16f),
            "watch" => ("idle", 30f, 80f),
            _ => ("idle", 10f, 30f),
        };
        // 夜里围火待得更久；值守一班也站得久。
        var linger = spot.Kind is "gather" or "seat" ? 1f + (_night() * 0.8f) : spot.Kind == "watch" ? 1f + (_night() * 0.5f) : 1f;
        _stay = _random.RandfRange(minimum, maximum) * linger;
        SetMeta("wp_activity", spot.Kind);
        Play(_animation?.HasAnimation(clip) == true ? clip : "idle");
    }

    private void Leave()
    {
        if (_spot >= 0)
        {
            var node = _graph.Zone.Spots[_spot].Node;
            _graph.Release(_spot, _slot);
            (_spot, _slot) = (-1, -1);
            // 活动点在叶节点上：沿唯一的支路回到步行网。
            var back = _graph.Adjacency[node].Count > 0 ? _graph.Adjacency[node][0] : _edge;
            _edge = back;
            _forward = _graph.Zone.Edges[back].A == node;
            _distance = 0f;
        }
        SetMeta("wp_activity", "walk");
        Play("walk");
    }

    private void Place(float dt)
    {
        var length = _graph.Length(_edge);
        var along = _forward ? _distance : length - _distance;
        var (position, tangent) = _graph.Sample(_edge, Mathf.Min(along, length));
        if (!_forward) tangent = -tangent;
        var side = new Vector3(-tangent.Z, 0, tangent.X);
        // 进出活动点的支路上不走侧移车道，免得坐偏。
        var lane = _graph.IsSpotEdge(_edge) ? 0f : _lane;
        GlobalPosition = position + (side * lane);
        _trail = GlobalPosition;
        Turn(tangent, dt);
    }

    /// <summary>队列成员：跟在排头身后 gap 米，取排头走过的路径（按直线追随近似），速度与排头一致。</summary>
    private void Follow(float dt)
    {
        var leader = _leader!;
        if (!GodotObject.IsInstanceValid(leader)) return;
        var target = leader.GlobalPosition;
        var offset = GlobalPosition - target;
        offset.Y = 0;
        var distance = offset.Length();
        if (distance > _gap * 3f || distance < 0.01f)
        {
            // 初始或掉队太远：直接排到排头身后。
            var back = -leader.Basis.Z;
            GlobalPosition = target - (back * _gap);
            distance = _gap;
            offset = GlobalPosition - target;
        }
        var moving = leader._clip == "walk";
        if (distance > _gap && moving)
        {
            var step = Mathf.Min(distance - _gap, leader._speed * dt * 1.15f);
            var direction = -offset / distance;
            var next = GlobalPosition + (direction * step);
            next.Y = Mathf.Lerp(GlobalPosition.Y, target.Y, Mathf.Min(1f, dt * 4f));
            GlobalPosition = next;
            Turn(direction, dt);
            Play("walk");
        }
        else if (!moving)
        {
            Play(leader._clip == "work" && _animation?.HasAnimation("work") == true ? "work" : "idle");
        }
    }

    private void Turn(Vector3 direction, float dt)
    {
        if (direction.LengthSquared() < 0.01f) return;
        var yaw = Mathf.Atan2(direction.X, direction.Z);
        var rate = _archetype.Kind == "creature" ? 3f : 6f;
        Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, yaw, dt <= 0 ? 1f : Mathf.Min(1f, dt * rate)), 0);
    }

    private void Play(string name)
    {
        if (_animation is null || _clip == name || !_animation.HasAnimation(name)) return;
        _clip = name;
        _animation.Play(name, 0.3);
        _animation.SpeedScale = name == "walk" ? _animationSpeed : _random.RandfRange(0.9f, 1.1f);
    }
}
