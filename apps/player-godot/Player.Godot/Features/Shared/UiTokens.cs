/*
 * 核心职责：界面设计令牌——“霜港调度台”视觉语言的唯一取值来源：玻璃层与纸层配色、文字对比度阶梯、字号阶梯、间距阶梯、版面尺寸与派系点缀色。
 * 交互契约：主题 provider 与界面构件只从这里取值；派系色只用于人物、队伍、徽记与票块点缀，不覆盖场景主色；钠灯琥珀只标记“当前、激活、主操作”。
 * 约束与禁忌：颜色保持低饱和的灰、蓝、褐，热区用琥珀与暖白；禁止霓虹色；状态不只靠颜色表达，须配形状或文字；
 *            正文对比度 ≥4.5:1（TextMuted 在玻璃底上约 5.4:1，是允许的最暗文字色）；正文字号以 1080p 为基准不低于 18px。
 */
using Godot;

namespace WorldPrism.Player.Godot.Features.Shared;

public static class UiTokens
{
    // 玻璃层：冷烟玻璃，底色 alpha 决定玻璃浓度（越高越不透）。
    public static readonly Color GlassBase = new(0.043f, 0.058f, 0.071f, 0.8f);
    public static readonly Color GlassRaised = new(0.05f, 0.066f, 0.08f, 0.88f);
    public static readonly Color GlassOpaque = new(0.055f, 0.07f, 0.082f, 0.98f);
    public static readonly Color GlassInset = new(0f, 0f, 0f, 0.28f);
    public static readonly Color Hairline = new(0.78f, 0.88f, 0.93f, 0.13f);
    public static readonly Color HairlineStrong = new(0.78f, 0.88f, 0.93f, 0.26f);
    public static readonly Color Bracket = new(0.86f, 0.93f, 0.96f, 0.62f);
    public static readonly Color TopLight = new(0.8f, 0.92f, 1f, 0.2f);
    public static readonly Color Hover = new(1f, 1f, 1f, 0.045f);
    public static readonly Color Selected = new(1f, 1f, 1f, 0.07f);

    // 兼容旧名：描边色。
    public static readonly Color EdgeCold = Hairline;
    public static readonly Color EdgeColdStrong = HairlineStrong;

    // 文字阶梯（玻璃底上）：主 15:1、次 9:1、弱 5.4:1。
    public static readonly Color TextPrimary = new(0.925f, 0.937f, 0.941f);
    public static readonly Color TextSecondary = new(0.7f, 0.737f, 0.757f);
    public static readonly Color TextMuted = new(0.545f, 0.59f, 0.616f);

    // 点缀：琥珀（钠灯）= 当前/激活/主操作；铜绿 = 信息与可用；霜蓝 = 中性冷光。
    public static readonly Color Sodium = new(0.902f, 0.651f, 0.318f);
    public static readonly Color SodiumBright = new(0.96f, 0.74f, 0.42f);
    public static readonly Color SodiumDim = new(0.62f, 0.45f, 0.24f);
    public static readonly Color SodiumInk = new(0.11f, 0.075f, 0.03f);
    public static readonly Color Verdigris = new(0.49f, 0.75f, 0.68f);
    public static readonly Color Frost = new(0.64f, 0.8f, 0.9f);
    public static readonly Color Lantern = new(0.86f, 0.38f, 0.29f);

    // 等级：颜色之外必须配形状（实心圆 / 半环 / 三角）与文字。
    public static readonly Color Stable = new(0.5f, 0.76f, 0.62f);
    public static readonly Color Strained = new(0.93f, 0.73f, 0.34f);
    public static readonly Color Critical = new(0.91f, 0.4f, 0.31f);

    // 纸层：暖纸、墨线、朱印。InkSoft 在纸面上约 6:1。
    public static readonly Color Paper = new(0.918f, 0.886f, 0.82f);
    public static readonly Color PaperShade = new(0.8f, 0.75f, 0.66f);
    public static readonly Color PaperInset = new(0.27f, 0.2f, 0.12f, 0.06f);
    public static readonly Color Ink = new(0.15f, 0.13f, 0.11f);
    public static readonly Color InkSoft = new(0.37f, 0.33f, 0.28f);
    public static readonly Color InkRule = new(0.2f, 0.16f, 0.12f, 0.2f);
    public static readonly Color InkGreen = new(0.2f, 0.42f, 0.3f);
    public static readonly Color InkAmber = new(0.55f, 0.36f, 0.1f);
    public static readonly Color Seal = new(0.66f, 0.18f, 0.14f);

    // 圆角：容器锐角（工程感），控件微圆角。
    public const int RadiusPanel = 0;
    public const int Radius = 2;
    public const int RadiusLarge = 4;

    // 间距阶梯（4 的倍数）。
    public const int Space1 = 4;
    public const int Space2 = 8;
    public const int Space3 = 12;
    public const int Space4 = 16;
    public const int Space5 = 20;
    public const int Space6 = 24;
    public const int Space8 = 32;
    public const int Space10 = 40;
    public const int Gap = Space2;
    public const int Pad = Space5;

    // 版面（1080p 基准；文档“最小安全边距 24px、4K 按比例放大”由 canvas_items 拉伸保证）。
    public const int SafeMargin = 24;
    public const int HudTop = 16;
    public const int HudHeight = 68;
    public const int SidebarWidth = 404;
    public const int DialogueHeight = 316;
    public const int PanelGap = 16;
    public const int ToastWidth = 404;
    public const int ControlHeight = 44;
    public const int IconButtonSize = 44;

    /// <summary>侧栏实际宽度：大字号时不整体放大（会吃掉地图），只按 (字号倍率 − 1) × 200 加宽；小窗口的显示补偿则整体等比放大。</summary>
    public static int SidebarWidthAt(Host.Contracts.IUiTheme theme)
    {
        var display = theme.DisplayScale <= 0f ? 1f : theme.DisplayScale;
        var text = theme.Scale / display;
        return (int)System.MathF.Round((SidebarWidth + ((text - 1f) * 200f)) * display);
    }

    /// <summary>HUD 底边：侧栏与提醒栈从这里往下排。</summary>
    public const int HudBottom = HudTop + HudHeight;

    // 字号阶梯（1080p 基准，再乘字号偏好 100/115/130%）。
    public const int SizeDisplay = 72;
    public const int SizeHero = 48;
    public const int SizeTitle = 28;
    public const int SizeHeading = 22;
    public const int SizeSubheading = 19;
    public const int SizeBody = 18;
    public const int SizeSmall = 16;
    public const int SizeLabel = 14;
    public const int SizeCaption = 14;
    public const int SizeMono = 14;
    public const int SizeMicro = 14;

    // 动效时长（文档：120/200/320ms 三档缓出）。
    public const float MotionFast = 0.12f;
    public const float MotionBase = 0.2f;
    public const float MotionSlow = 0.32f;

    public static Color Faction(string factionId) => factionId switch
    {
        "human-neutral" => new Color(0.8f, 0.66f, 0.36f),
        "human-independent" => new Color(0.78f, 0.38f, 0.29f),
        "human-earth-alliance" => new Color(0.42f, 0.66f, 0.52f),
        "human-pacifist" => new Color(0.84f, 0.77f, 0.52f),
        "human-alien-accord" => new Color(0.62f, 0.56f, 0.78f),
        "species-fauna" => new Color(0.8f, 0.54f, 0.32f),
        "species-flora" => new Color(0.38f, 0.7f, 0.62f),
        "species-extraterrestrial" => new Color(0.44f, 0.76f, 0.86f),
        _ => TextSecondary,
    };
}
