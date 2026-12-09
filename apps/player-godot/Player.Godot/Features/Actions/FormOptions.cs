/*
 * 核心职责：表单选项构件——从投影集合生成下拉选项，并保证总有一个有效的默认选择。
 * 交互契约：selected 返回 true 的第一项被预选；没有命中时选第一项；空集合时 Selected 为 -1，由调用方拒绝提交。
 * 约束与禁忌：只构建控件，不持有数据副本。
 */
using System;
using System.Collections.Generic;
using Godot;

namespace WorldPrism.Player.Godot.Features.Actions;

public static class FormOptions
{
    public static OptionButton Build<T>(IEnumerable<T> items, Func<T, string> label, Func<T, bool>? selected = null)
    {
        var option = new OptionButton();
        var index = 0;
        var chosen = -1;
        foreach (var item in items)
        {
            option.AddItem(label(item));
            if (chosen < 0 && selected?.Invoke(item) == true) chosen = index;
            index++;
        }
        option.Selected = chosen >= 0 ? chosen : option.ItemCount > 0 ? 0 : -1;
        return option;
    }
}
