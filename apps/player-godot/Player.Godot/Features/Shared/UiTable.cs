/*
 * 核心职责：轻量数据表——表头（小号字重、弱化色、底部细线）+ 斑马纹数据行；列宽按内容自适应，可指定一列伸展占满余宽。
 * 交互契约：UiTable.Create(theme, headers, expandColumn) 建表；AddRow(cells) 追加一行（单元格可为任意控件，数量须与表头一致）；
 *          Text/Mono 生成常用文字单元格。用于侧栏地点页的道路与库存、派遣表单的路程与风险。
 * 约束与禁忌：只负责排版，不做排序、筛选与数据换算；颜色与字号取自 UiTokens；新增文字经 UiKit 生成以便字号偏好实时生效。
 */
using System;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Shared;

public sealed class UiTable
{
    private readonly IUiTheme _theme;
    private readonly int _columns;
    private readonly int _expand;
    private int _rows;

    private UiTable(IUiTheme theme, GridContainer grid, int columns, int expand)
    {
        _theme = theme;
        Grid = grid;
        _columns = columns;
        _expand = expand;
    }

    public GridContainer Grid { get; }

    public static UiTable Create(IUiTheme theme, string[] headers, int expandColumn = 0)
    {
        var grid = new GridContainer { Columns = headers.Length, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore };
        grid.AddThemeConstantOverride("h_separation", 0);
        grid.AddThemeConstantOverride("v_separation", 0);
        var table = new UiTable(theme, grid, headers.Length, expandColumn);
        for (var column = 0; column < headers.Length; column++)
        {
            var label = UiKit.Text(theme, headers[column], UiFontRole.Label, UiTokens.SizeMicro, UiTokens.TextMuted);
            var box = new StyleBoxFlat { BgColor = Colors.Transparent, BorderColor = UiTokens.HairlineStrong, BorderWidthBottom = 1 };
            box.ContentMarginLeft = box.ContentMarginRight = UiKit.Scaled(theme, 6);
            box.ContentMarginBottom = UiKit.Scaled(theme, 4);
            grid.AddChild(table.Wrap(label, box, column));
        }
        return table;
    }

    /// <summary>追加一行：偶数行带极淡底色（斑马纹），便于横向对读。</summary>
    public void AddRow(params Control[] cells)
    {
        if (cells.Length != _columns) throw new ArgumentException($"expected {_columns} cells, got {cells.Length}");
        var stripe = _rows % 2 == 1 ? new Color(1f, 1f, 1f, 0.035f) : Colors.Transparent;
        for (var column = 0; column < cells.Length; column++)
        {
            var box = new StyleBoxFlat { BgColor = stripe };
            box.ContentMarginLeft = box.ContentMarginRight = UiKit.Scaled(_theme, 6);
            box.ContentMarginTop = UiKit.Scaled(_theme, 4);
            box.ContentMarginBottom = UiKit.Scaled(_theme, 4);
            Grid.AddChild(Wrap(cells[column], box, column));
        }
        _rows++;
    }

    public Label Text(string text, Color? color = null, bool strong = false) =>
        UiKit.Text(_theme, text, strong ? UiFontRole.SansMedium : UiFontRole.Sans, UiTokens.SizeLabel, color ?? UiTokens.TextPrimary);

    public Label Mono(string text, Color? color = null) => UiKit.Mono(_theme, text, color ?? UiTokens.TextSecondary, UiTokens.SizeMicro);

    private PanelContainer Wrap(Control content, StyleBox box, int column)
    {
        var holder = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        holder.AddThemeStyleboxOverride("panel", box);
        if (column == _expand) holder.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        content.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        holder.AddChild(content);
        return holder;
    }
}
