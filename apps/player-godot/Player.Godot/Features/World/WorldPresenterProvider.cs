/*
 * 核心职责：会话层场景呈现 provider——以授权投影驱动 3D 舞台：人物按所在节点站位、队伍按状态停放或沿已知道路插值、
 *          道路状态与控制方色、读数驱动的中继排汽与积雪、时钟驱动的昼夜，以及悬停与选中的高亮。
 * 交互契约：实现 IScenePresentation；只读取 IProjectionPort 的不可变快照；人物与队伍以 agentId/teamId 绑定实例，地点与道路以 nodeId/roadId 绑定舞台。
 *          展示移动只随投影中的已知位置或我方任务的出发/名义完成 tick；队伍路径用服务端道路图上的最短行程推断，仅用于画面插值。
 * 约束与禁忌：画面移动不代表行动完成；不推导任何规则结果；投影中无对应资源的 ID 显式记录为缺项而不是静默忽略。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.World;

public sealed class WorldPresenterProvider : IClientProvider, IScenePresentation
{
    private readonly Dictionary<string, CharacterActor> _characters = new(StringComparer.Ordinal);
    private readonly Dictionary<string, TeamActor> _teams = new(StringComparer.Ordinal);
    private readonly HashSet<string> _reportedMissing = new(StringComparer.Ordinal);
    private readonly List<IDisposable> _subscriptions = [];
    private ISessionServices _session = null!;
    private IWorldStage _stage = null!;
    private ISelectionPort _selection = null!;
    private IUiTheme _theme = null!;
    private CharacterCatalog _catalog = null!;
    private Node3D _root = null!;
    private PresenterClock _clock = null!;
    private Action<string> _log = null!;
    private ProjectionState? _state;

    public void Start(ProviderContext context)
    {
        _session = context.Require<ISessionServices>(CapabilityIds.Session);
        _stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        _selection = context.Require<ISelectionPort>(CapabilityIds.Selection);
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        var preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        _log = context.Log;
        _catalog = new CharacterCatalog(_stage.SurfaceTexture);
        _root = new Node3D { Name = "Presentation" };
        context.WorldRoot.AddChild(_root);
        _clock = new PresenterClock(_stage) { Name = "PresenterClock", ReduceMotion = preferences.Current.ReduceMotion };
        _root.AddChild(_clock);
        _subscriptions.Add(preferences.Subscribe(p => _clock.ReduceMotion = p.ReduceMotion));
        _subscriptions.Add(_session.Projection.Subscribe(Apply));
        _subscriptions.Add(_selection.Subscribe(_ => RefreshHighlights()));
        _subscriptions.Add(_selection.SubscribeConversation(_ => RefreshHighlights()));
        _subscriptions.Add(_selection.SubscribeHover(_ => RefreshHighlights()));
        if (_session.Projection.Current is { } current) Apply(current);
        context.Provide<IScenePresentation>(this);
    }

    public double VisualTick => _clock.VisualTick;

    public Vector3? ActorPosition(SelectionTarget target) => target.Kind switch
    {
        SelectionKind.Character when _characters.TryGetValue(target.Id, out var actor) => actor.GlobalPosition,
        SelectionKind.Team when _teams.TryGetValue(target.Id, out var team) => team.GlobalPosition,
        SelectionKind.Node when _stage.Sites.TryGetValue(target.Id, out var site) => site.Focus,
        _ => null,
    };

    public void Dispose()
    {
        foreach (var subscription in _subscriptions) subscription.Dispose();
        _subscriptions.Clear();
        if (GodotObject.IsInstanceValid(_root)) _root.QueueFree();
        _characters.Clear();
        _teams.Clear();
    }

    private void Apply(ProjectionState state)
    {
        var branchChanged = _state is not null && _state.BranchGeneration != state.BranchGeneration;
        _state = state;
        var projection = state.Projection;
        if (branchChanged)
        {
            foreach (var actor in _characters.Values) actor.QueueFree();
            foreach (var team in _teams.Values) team.QueueFree();
            _characters.Clear();
            _teams.Clear();
        }
        _clock.Apply(projection.Clock, projection.Meters, _session.Content.Content?.Clock.SecondsPerTick ?? 20);
        ApplyRoads(projection);
        ApplyCharacters(projection);
        ApplyTeams(projection);
        RefreshHighlights();
    }

    private void ApplyRoads(PlayerProjection projection)
    {
        foreach (var road in projection.Map.Roads)
        {
            if (_stage.RoadNode(road.RoadId) is not GeometryInstance3D node)
            {
                ReportMissing("road:" + road.RoadId);
                continue;
            }
            node.SetInstanceShaderParameter("road_state", road.Status switch { RoadStatus.Restricted => 1f, RoadStatus.Closed => 2f, _ => 0f });
        }
        foreach (var site in projection.Map.Nodes)
            if (!_stage.Sites.ContainsKey(site.NodeId)) ReportMissing("node:" + site.NodeId);
    }

    private void ApplyCharacters(PlayerProjection projection)
    {
        var present = new HashSet<string>(StringComparer.Ordinal);
        var awaiting = projection.AwaitingReplyFrom.ToHashSet(StringComparer.Ordinal);
        foreach (var group in projection.Characters.GroupBy(c => c.NodeId ?? string.Empty))
        {
            if (group.Key.Length == 0) continue;
            var spots = _stage.CharacterSpots(group.Key);
            if (spots.Count == 0) continue;
            var used = new HashSet<int>();
            foreach (var character in group.OrderBy(c => c.AgentId, StringComparer.Ordinal))
            {
                var index = ChooseSpot(spots, character.AgentId, used);
                used.Add(index);
                var spot = spots[index];
                present.Add(character.AgentId);
                if (!_characters.TryGetValue(character.AgentId, out var actor))
                {
                    var asset = _catalog.Resolve(character.AgentId);
                    var model = asset is null ? null : _catalog.Instantiate(asset);
                    if (model is null)
                    {
                        ReportMissing("character:" + character.AgentId);
                        continue;
                    }
                    actor = new CharacterActor(character.AgentId, model, _theme.FactionColor(character.FactionId), asset!.WalkSpeed) { Name = "Character." + character.AgentId };
                    _root.AddChild(actor);
                    actor.PlaceImmediately(spot.Position, spot.YawDegrees);
                    _characters[character.AgentId] = actor;
                }
                actor.MoveTo(spot.Position, spot.YawDegrees);
                actor.SetState(character.Injured, awaiting.Contains(character.AgentId));
            }
        }
        foreach (var (agentId, actor) in _characters)
            actor.Visible = present.Contains(agentId);
    }

    private static int ChooseSpot(IReadOnlyList<StandingSpot> spots, string agentId, HashSet<int> used)
    {
        for (var i = 0; i < spots.Count; i++)
            if (!used.Contains(i) && spots[i].PreferredAgents.Contains(agentId)) return i;
        for (var i = 0; i < spots.Count; i++)
            if (!used.Contains(i) && spots[i].PreferredAgents.Count == 0) return i;
        return Math.Abs(agentId.GetHashCode()) % spots.Count;
    }

    private void ApplyTeams(PlayerProjection projection)
    {
        var ownTasks = projection.Tasks.Where(t => t.Kind == TaskKind.Own && t.TaskStatus == Core.Protocol.TaskStatus.Running).ToDictionary(t => t.TeamId, StringComparer.Ordinal);
        var otherRoutes = projection.Tasks.Where(t => t.Kind == TaskKind.Other && t.Route is { Count: > 0 }).ToDictionary(t => t.TeamId, t => t.Route!, StringComparer.Ordinal);
        foreach (var group in projection.Teams.GroupBy(t => t.NodeId))
        {
            var parking = _stage.TeamSpots(group.Key);
            var slot = 0;
            foreach (var team in group.OrderBy(t => t.TeamId, StringComparer.Ordinal))
            {
                if (!_teams.TryGetValue(team.TeamId, out var actor))
                {
                    actor = TeamActor.Create(team.TeamId, _theme.FactionColor(team.OwnerFactionId));
                    if (actor is null)
                    {
                        ReportMissing("team-asset:" + team.TeamId);
                        continue;
                    }
                    _root.AddChild(actor);
                    _teams[team.TeamId] = actor;
                }
                var park = parking.Count > 0 ? parking[slot++ % parking.Count] : new ParkingSpot(_stage.Sites.TryGetValue(group.Key, out var site) ? site.Center : Vector3.Zero, 0);
                if (ownTasks.TryGetValue(team.TeamId, out var task) && TravelRoute(projection, team.NodeId, task) is { } route)
                {
                    actor.Travel(route, task.DepartTick ?? projection.Clock.WorldTick, task.NominalCompletionTick ?? projection.Clock.WorldTick + 1, _clock);
                }
                else if (otherRoutes.TryGetValue(team.TeamId, out var roads) && RoadsToPath(roads, team.NodeId) is { Count: > 1 } path)
                {
                    // 他派在途队伍只知道路线，不知道时刻：沿路线缓慢往返示意“在路上”。
                    actor.Patrol(path);
                }
                else
                {
                    actor.Park(park.Position, park.YawDegrees, team.Status);
                }
            }
        }
    }

    /// <summary>为我方在途任务推断画面路线：起点为队伍当前所在节点，终点按任务参数取目标节点，沿道路图行程最短。</summary>
    private List<Vector3>? TravelRoute(PlayerProjection projection, string fromNode, TaskView task)
    {
        var destination = task.TaskType switch
        {
            TaskType.Transport => projection.Stockpiles.FirstOrDefault(s => s.StockpileId == task.Params?.ToStockpileId)?.NodeId,
            TaskType.Scout => task.Params?.NodeId,
            TaskType.Rescue => task.Params?.ToNodeId,
            TaskType.Repair => "grayharbor",
            TaskType.Escort => projection.Map.Roads.FirstOrDefault(r => r.RoadId == task.Params?.RoadId) is { } road
                ? (road.FromNodeId == fromNode ? road.ToNodeId : road.FromNodeId) : null,
            _ => null,
        };
        if (destination is null || destination == fromNode) return null;
        var roads = RoadGraph.ShortestRoads(projection.Map, fromNode, destination);
        return roads is null ? null : RoadsToPath(roads, fromNode);
    }

    private List<Vector3> RoadsToPath(IReadOnlyList<string> roads, string startNode)
    {
        var path = new List<Vector3>();
        var current = startNode;
        foreach (var roadId in roads)
        {
            var points = _stage.RoadPath(roadId);
            if (points.Count == 0) continue;
            var forward = _stage.RoadStart(roadId) == current;
            path.AddRange(forward ? points : points.Reverse());
            var road = _state?.Projection.Map.Roads.FirstOrDefault(r => r.RoadId == roadId);
            if (road is not null) current = road.FromNodeId == current ? road.ToNodeId : road.FromNodeId;
        }
        return path;
    }

    private void RefreshHighlights()
    {
        var selected = _selection.Current;
        foreach (var (agentId, actor) in _characters)
            actor.SetHighlight(selected is { Kind: SelectionKind.Character } && selected.Id == agentId ? 1f
                : _selection.ConversationTarget == agentId ? 0.6f : IsHovered(SelectionKind.Character, agentId) ? 0.4f : 0f);
        foreach (var (teamId, team) in _teams)
            team.SetHighlight(selected is { Kind: SelectionKind.Team } && selected.Id == teamId ? 1f : IsHovered(SelectionKind.Team, teamId) ? 0.4f : 0f);
    }

    private bool IsHovered(SelectionKind kind, string id) => _selection.Hovered is { } hover && hover.Kind == kind && hover.Id == id;

    private void ReportMissing(string key)
    {
        if (_reportedMissing.Add(key)) _log("presentation asset missing for " + key);
    }
}

/// <summary>道路图上的最短行程（按 travelTicks），只供画面插值使用。</summary>
public static class RoadGraph
{
    public static List<string>? ShortestRoads(MapView map, string from, string to)
    {
        var distance = new Dictionary<string, int>(StringComparer.Ordinal) { [from] = 0 };
        var previous = new Dictionary<string, (string Node, string Road)>(StringComparer.Ordinal);
        var open = new SortedSet<(int Cost, string Node)> { (0, from) };
        while (open.Count > 0)
        {
            var (cost, node) = open.Min;
            open.Remove(open.Min);
            if (node == to) break;
            foreach (var road in map.Roads.Where(r => r.Status != RoadStatus.Closed && (r.FromNodeId == node || r.ToNodeId == node)))
            {
                var next = road.FromNodeId == node ? road.ToNodeId : road.FromNodeId;
                var candidate = cost + road.TravelTicks;
                if (distance.TryGetValue(next, out var known) && known <= candidate) continue;
                distance[next] = candidate;
                previous[next] = (node, road.RoadId);
                open.Add((candidate, next));
            }
        }
        if (!previous.ContainsKey(to)) return null;
        var roads = new List<string>();
        for (var current = to; current != from; current = previous[current].Node) roads.Add(previous[current].Road);
        roads.Reverse();
        return roads;
    }
}
