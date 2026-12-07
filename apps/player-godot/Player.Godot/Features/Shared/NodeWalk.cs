/*
 * 核心职责：场景子树遍历的公共小工具——按类型收集后代节点（含根自身）、找第一个某类型的后代；
 *          角色、队伍、群众、舞台实例与规划预览共用，替代各功能里各写一份的递归遍历。
 * 交互契约：Collect 把结果追加进调用方给的列表（可复用、不产生迭代器分配）；First 深度优先返回第一个匹配。
 * 约束与禁忌：只读遍历，不改节点；需要每帧使用时由调用方缓存结果，不要每帧遍历整棵子树。
 */
using System.Collections.Generic;
using Godot;

namespace WorldPrism.Player.Godot.Features.Shared;

public static class NodeWalk
{
    /// <summary>把 root（含自身）下所有 T 类型节点按深度优先顺序追加到 into。</summary>
    public static List<T> Collect<T>(Node root, List<T>? into = null) where T : class
    {
        into ??= [];
        if (root is T self) into.Add(self);
        var count = root.GetChildCount();
        for (var i = 0; i < count; i++) Collect(root.GetChild(i), into);
        return into;
    }

    /// <summary>root（含自身）下第一个 T 类型节点；没有时为 null。</summary>
    public static T? First<T>(Node root) where T : class
    {
        if (root is T self) return self;
        var count = root.GetChildCount();
        for (var i = 0; i < count; i++)
            if (First<T>(root.GetChild(i)) is { } found) return found;
        return null;
    }
}
