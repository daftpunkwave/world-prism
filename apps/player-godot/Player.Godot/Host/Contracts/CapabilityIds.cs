/*
 * 核心职责：列出客户端能力 ID（版本化的能力契约名），供 provider 描述符、依赖声明与会话装配证据使用。
 * 交互契约：能力 ID 一经发布不改名；破坏性接口变化提升 provider 主版本，依赖方以最低主版本声明兼容性。
 * 约束与禁忌：这里只放标识符常量，不放实现。
 */
namespace WorldPrism.Player.Godot.Host.Contracts;

public static class CapabilityIds
{
    public const string HostLifecycle = "client.host";
    public const string Localization = "client.localization";
    public const string UiTheme = "client.ui-theme";
    public const string Preferences = "player.preferences";
    public const string Stage = "client.stage";
    public const string Camera = "client.camera";
    public const string Notifications = "client.notifications";
    public const string Settings = "client.settings";
    public const string Boot = "client.boot";

    public const string Session = "player.session";
    public const string Selection = "client.selection";
    public const string ScenePresentation = "client.scene";
    public const string Picking = "client.picking";
    public const string Hud = "client.hud";
    public const string Sidebar = "client.sidebar";
    public const string Dialogue = "client.dialogue";
    public const string Actions = "client.actions";
    public const string CampaignStart = "client.campaign-start";
    public const string CampaignOperations = "client.campaign-ops";
    public const string WorldLabels = "client.world-labels";
    public const string CityPlanning = "client.city-planning";
    public const string Crowd = "client.crowd";
    public const string Weather = "client.weather";
    public const string Audio = "client.audio";
}
