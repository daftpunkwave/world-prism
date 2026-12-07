/*
 * 核心职责：3D 场景的碰撞层约定——世界地形与建筑、地点、可拾取的人物与队伍、道路各占一层；
 *          以及命中体上的身份元数据键（人物 ID、队伍 ID、道路 ID）。
 * 交互契约：舞台、场景呈现与拾取三个 provider 按此约定设置与查询碰撞层，并按 PickMeta 的键写入 / 读取命中体身份；
 *          替换任一实现时须保持相同的层含义与键名。
 * 约束与禁忌：碰撞层只用于画面命中与地面高度查询，不参与任何通行或可达性判断。
 */
namespace WorldPrism.Player.Godot.Host.Contracts;

public static class StageCollisionLayers
{
    public const uint World = 1;
    public const uint Sites = 2;
    public const uint Actors = 4;
    public const uint Roads = 8;
}

/// <summary>命中体（StaticBody3D）上的身份元数据键：场景呈现与舞台写入，拾取读取。</summary>
public static class PickMeta
{
    public const string AgentId = "agent_id";
    public const string TeamId = "team_id";
    public const string RoadId = "road_id";
}
