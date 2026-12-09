/*
 * 核心职责：主题类型变体名与跨功能节点元数据键的唯一出处——主题 provider 用它们定义样式，界面构件用它们套用样式，
 *          音频按变体名挑界面音、按提醒级别挑提示音。
 * 交互契约：按钮变体（PrimaryButton / GhostButton / IconButton / IconPrimaryButton / DangerButton / TabButton）由 GlassThemeProvider 定义；
 *          ToastLevelMeta 由提醒 provider 写在提醒卡片上（值为 ToastLevel 的整数），音频读取。
 * 约束与禁忌：只放常量；新增变体时主题与使用方都改用这里的常量，不再写字符串字面量。
 */
namespace WorldPrism.Player.Godot.Features.Shared;

public static class UiVariants
{
    public const string PrimaryButton = "PrimaryButton";
    public const string GhostButton = "GhostButton";
    public const string IconButton = "IconButton";
    public const string IconPrimaryButton = "IconPrimaryButton";
    public const string DangerButton = "DangerButton";
    public const string TabButton = "TabButton";

    /// <summary>提醒卡片上的级别元数据（Variant 整数，对应 ToastLevel）。</summary>
    public const string ToastLevelMeta = "wp_toast_level";
}
