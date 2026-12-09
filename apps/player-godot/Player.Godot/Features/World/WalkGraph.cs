/*
 * 核心职责：群众步行网络——节点邻接、每条边的累计长度与按距离取点、闲逛时的随机选边（不误入活动点支路）、
 *          到指定节点的最短路线（Dijkstra，按边长）、活动点的就近查找与占用登记（每处同时容纳的人数有限，
 *          每人在预约时分到一个固定站位号，离开时归还，先后到达的人不会站到同一处）。
 * 交互契约：由 CrowdProvider 按 WalkZone 构建，同区的行人与队列共享一份；路线为 (边, 是否正向) 序列；活动点下标对应 Zone.Spots；
 *          Reserve 给出活动点与站位号，Release 须带回同一站位号。
 * 约束与禁忌：只做几何与占用簿记，不持有节点也不读投影；随机数由调用方传入，保证同一种子可复现；
 *          只在主线程使用（闲逛与预约复用内部缓冲，不做每次调用的分配）。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.World;

public sealed class WalkGraph
{
    // 每处活动点已被占用的站位（位掩码，容量不超过 Capacity）。
    private readonly int[] _taken;
    private readonly bool[] _spotNode;
    private readonly List<int> _options = [];

    public WalkGraph(WalkZone zone)
    {
        Zone = zone;
        Lengths = zone.Edges.Select(edge =>
        {
            var cumulative = new float[edge.Points.Count];
            for (var i = 1; i < edge.Points.Count; i++) cumulative[i] = cumulative[i - 1] + edge.Points[i - 1].DistanceTo(edge.Points[i]);
            return cumulative;
        }).ToList();
        Adjacency = Enumerable.Range(0, zone.Nodes.Count).Select(_ => new List<int>()).ToList();
        for (var e = 0; e < zone.Edges.Count; e++)
        {
            Adjacency[zone.Edges[e].A].Add(e);
            Adjacency[zone.Edges[e].B].Add(e);
        }
        _spotNode = new bool[zone.Nodes.Count];
        foreach (var spot in zone.Spots)
            if (spot.Node >= 0 && spot.Node < _spotNode.Length) _spotNode[spot.Node] = true;
        _taken = new int[zone.Spots.Count];
    }

    public WalkZone Zone { get; }

    public IReadOnlyList<float[]> Lengths { get; }

    public IReadOnlyList<List<int>> Adjacency { get; }

    public float Length(int edge) => Lengths[edge][^1];

    public int Other(int edge, int node) => Zone.Edges[edge].A == node ? Zone.Edges[edge].B : Zone.Edges[edge].A;

    /// <summary>边是否通向活动点（活动点支路只在有目的时才走）。</summary>
    public bool IsSpotEdge(int edge) => _spotNode[Zone.Edges[edge].A] || _spotNode[Zone.Edges[edge].B];

    public bool IsSpotNode(int node) => _spotNode[node];

    /// <summary>边上距起点 distance 处的位置与切线（XZ）。</summary>
    public (Vector3 Position, Vector3 Tangent) Sample(int edge, float distance)
    {
        var points = Zone.Edges[edge].Points;
        var lengths = Lengths[edge];
        var d = Mathf.Clamp(distance, 0f, lengths[^1]);
        var i = 1;
        while (i < lengths.Length - 1 && lengths[i] < d) i++;
        var span = Mathf.Max(lengths[i] - lengths[i - 1], 0.001f);
        var t = (d - lengths[i - 1]) / span;
        var tangent = points[i] - points[i - 1];
        tangent.Y = 0;
        return (points[i - 1].Lerp(points[i], t), tangent.LengthSquared() > 1e-6f ? tangent.Normalized() : Vector3.Forward);
    }

    /// <summary>闲逛选边：避开刚走过的边与活动点支路；死路时掉头。</summary>
    public int Wander(int node, int fromEdge, RandomNumberGenerator random)
    {
        _options.Clear();
        foreach (var e in Adjacency[node])
            if (e != fromEdge && !IsSpotEdge(e)) _options.Add(e);
        if (_options.Count == 0)
            foreach (var e in Adjacency[node])
                if (!IsSpotEdge(e)) _options.Add(e);
        if (_options.Count == 0) return fromEdge >= 0 ? fromEdge : Adjacency[node].Count > 0 ? Adjacency[node][0] : -1;
        return _options[random.RandiRange(0, _options.Count - 1)];
    }

    /// <summary>从 start 到 goal 的最短路线（边下标与方向）；不可达时为 null。活动点支路只允许作为最后一段。</summary>
    public List<(int Edge, bool Forward)>? Route(int start, int goal)
    {
        if (start == goal) return [];
        var distance = new float[Zone.Nodes.Count];
        var via = new int[Zone.Nodes.Count];
        Array.Fill(distance, float.MaxValue);
        Array.Fill(via, -1);
        distance[start] = 0f;
        var queue = new PriorityQueue<int, float>();
        queue.Enqueue(start, 0f);
        while (queue.TryDequeue(out var node, out var cost))
        {
            if (node == goal) break;
            if (cost > distance[node]) continue;
            foreach (var edge in Adjacency[node])
            {
                var next = Other(edge, node);
                if (IsSpotNode(next) && next != goal) continue;
                var total = cost + Length(edge);
                if (total >= distance[next]) continue;
                distance[next] = total;
                via[next] = edge;
                queue.Enqueue(next, total);
            }
        }
        if (via[goal] < 0) return null;
        var route = new List<(int, bool)>();
        for (var node = goal; node != start;)
        {
            var edge = via[node];
            var previous = Other(edge, node);
            route.Add((edge, Zone.Edges[edge].A == previous));
            node = previous;
        }
        route.Reverse();
        return route;
    }

    public static int Capacity(string kind) => kind switch { "gather" => 4, "door" => 3, _ => 1 };

    /// <summary>
    /// 就近找一个空闲、种类符合的活动点并登记占用，slot 为分到的站位号（围火分站一圈、门口并排）；找不到返回 -1。
    /// 只在离 near 一定路程内、最近的 4 处里随机挑：路程短、待的时间长，营地里随时都有人在火边与手头有活，也不会全区人挤向同一处。
    /// </summary>
    public int Reserve(Vector3 near, Func<string, bool> accepts, RandomNumberGenerator random, out int slot, float reach = 70f)
    {
        Span<int> nearest = stackalloc int[4];
        Span<float> distances = stackalloc float[4];
        var count = 0;
        for (var i = 0; i < Zone.Spots.Count; i++)
        {
            var spot = Zone.Spots[i];
            if (!accepts(spot.Kind) || System.Numerics.BitOperations.PopCount((uint)_taken[i]) >= Capacity(spot.Kind)) continue;
            var d = Zone.Nodes[spot.Node].DistanceSquaredTo(near);
            if (d > reach * reach || (count == 4 && d >= distances[3])) continue;
            // 插入排序维持最近的 4 处（升序）。
            var at = Math.Min(count, 3);
            while (at > 0 && distances[at - 1] > d)
            {
                if (at < 4) (nearest[at], distances[at]) = (nearest[at - 1], distances[at - 1]);
                at--;
            }
            (nearest[at], distances[at]) = (i, d);
            count = Math.Min(count + 1, 4);
        }
        slot = -1;
        if (count == 0) return -1;
        var pick = nearest[random.RandiRange(0, count - 1)];
        slot = 0;
        while ((_taken[pick] & (1 << slot)) != 0) slot++;
        _taken[pick] |= 1 << slot;
        return pick;
    }

    public void Release(int spot, int slot)
    {
        if (spot < 0 || spot >= _taken.Length || slot < 0) return;
        _taken[spot] &= ~(1 << slot);
    }

    public int Occupied => _taken.Sum(mask => System.Numerics.BitOperations.PopCount((uint)mask));
}
