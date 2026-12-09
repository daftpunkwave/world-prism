/*
 * 核心职责：协议里固定的主体 ID——玩家席位在世界里的主体（发言者、提案人、义务人、受众）。
 * 交互契约：依据 docs/architecture/domain-model.md：玩家命令的 principalId 恒为 player-1，玩家占公社席时由它承担该席的玩家行为。
 * 约束与禁忌：只放协议常量；界面与表单比较“是不是玩家自己”时一律用这里的常量，不写字符串字面量。
 */
namespace WorldPrism.Player.Core.Protocol;

public static class Principals
{
    public const string Player = "player-1";
}
