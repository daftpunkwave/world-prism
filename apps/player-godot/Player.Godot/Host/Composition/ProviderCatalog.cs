/*
 * 核心职责：客户端发布物的显式 provider 登记表——列出外壳层与会话层每个能力选用的实现、版本、依赖与是否必需。
 * 交互契约：宿主只从这里取描述符；会话层的会话 provider 按登录选择（实时服务端或离线回放）二选一，其余实现固定。
 * 约束与禁忌：禁止反射扫描或动态加载未知程序集；新增或替换实现只改本表一行；服务端响应只提供数据，不参与装配选择。
 */
using System;
using System.Collections.Generic;
using WorldPrism.Player.Core.Identity;
using WorldPrism.Player.Godot.Features.Actions;
using WorldPrism.Player.Godot.Features.Audio;
using WorldPrism.Player.Godot.Features.Boot;
using WorldPrism.Player.Godot.Features.Camera;
using WorldPrism.Player.Godot.Features.Campaign;
using WorldPrism.Player.Godot.Features.CityPlanning;
using WorldPrism.Player.Godot.Features.Dialogue;
using WorldPrism.Player.Godot.Features.Feedback;
using WorldPrism.Player.Godot.Features.Hud;
using WorldPrism.Player.Godot.Features.Localization;
using WorldPrism.Player.Godot.Features.Notifications;
using WorldPrism.Player.Godot.Features.Picking;
using WorldPrism.Player.Godot.Features.Preferences;
using WorldPrism.Player.Godot.Features.Selection;
using WorldPrism.Player.Godot.Features.Settings;
using WorldPrism.Player.Godot.Features.Sidebar;
using WorldPrism.Player.Godot.Features.Stage;
using WorldPrism.Player.Godot.Features.Theme;
using WorldPrism.Player.Godot.Features.Weather;
using WorldPrism.Player.Godot.Features.World;
using WorldPrism.Player.Godot.Features.WorldLabels;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Wiring;
using static WorldPrism.Player.Godot.Host.Contracts.CapabilityIds;

namespace WorldPrism.Player.Godot.Host.Composition;

public static class ProviderCatalog
{
    public const string SessionFeedback = "client.session-feedback";

    public static IReadOnlyList<ProviderDescriptor> ShellLayer() =>
    [
        Describe(Localization, "client.localization.translation-server", "1.0.0", AssemblyLayer.Shell, true, [], () => new TranslationLocalizerProvider()),
        Describe(Preferences, "player.preferences.config-file", "1.0.0", AssemblyLayer.Shell, true, [], () => new ConfigFilePreferenceProvider()),
        Describe(UiTheme, "client.ui-theme.glass", "1.0.0", AssemblyLayer.Shell, true, [Preferences], () => new GlassThemeProvider()),
        Describe(Stage, "client.stage.grayharbor-3d", "1.0.0", AssemblyLayer.Shell, true, [Preferences], () => new GrayharborStageProvider()),
        Describe(Camera, "client.camera.oblique-orbit", "1.0.0", AssemblyLayer.Shell, true, [Stage, Preferences], () => new ObliqueCameraProvider()),
        Describe(Notifications, "client.notifications.toast", "1.0.0", AssemblyLayer.Shell, true, [UiTheme, Preferences, Localization, Camera], () => new ToastNotificationProvider()),
        Describe(Settings, "client.settings.standard", "1.0.0", AssemblyLayer.Shell, false, [UiTheme, Preferences, Localization], () => new SettingsPanelProvider()),
        Describe(Boot, "client.boot.login", "1.0.0", AssemblyLayer.Shell, true, [HostLifecycle, UiTheme, Localization, Camera, Preferences], () => new LoginScreenProvider()),
        Describe(Crowd, "client.crowd.walkers", "1.0.0", AssemblyLayer.Shell, false, [Stage, Preferences, Camera], () => new CrowdProvider()),
    ];

    public static IReadOnlyList<ProviderDescriptor> SessionLayer(SessionRequest request)
    {
        if (request.Mode == SessionMode.Live)
            request = request with { ServerAddress = LoopbackAddress.Normalize(request.ServerAddress)
                ?? throw new ArgumentException("server address must be a credential-free loopback HTTP root URI") };
        var session = request.Mode == SessionMode.Live
            ? Describe(Session, "player.session.live", "1.0.0", AssemblyLayer.Session, true, [], () => new LiveSessionProvider(request))
                with { EffectiveConfig = new Dictionary<string, string> { ["serverAddress"] = request.ServerAddress } }
            : Describe(Session, "player.session.replay", "1.0.0", AssemblyLayer.Session, true, [], () => new ReplaySessionProvider())
                with { EffectiveConfig = new Dictionary<string, string> { ["recording"] = ReplaySessionProvider.RecordingPath } };
        return
        [
            session,
            Describe(Selection, "client.selection.standard", "1.0.0", AssemblyLayer.Session, true, [Session], () => new SelectionStateProvider()),
            Describe(ScenePresentation, "client.scene.grayharbor-presenter", "1.0.0", AssemblyLayer.Session, true,
                [Session, Stage, Selection, Preferences, UiTheme], () => new WorldPresenterProvider()),
            Describe(Weather, "client.weather.dynamic", "1.0.0", AssemblyLayer.Session, false,
                [Session, Stage, Camera, ScenePresentation, Preferences], () => new WeatherProvider()),
            Describe(Picking, "client.picking.raycast", "1.0.0", AssemblyLayer.Session, true,
                [Camera, Stage, ScenePresentation, Selection, Session, UiTheme, Localization], () => new ScenePickingProvider()),
            Describe(Actions, "client.actions.dialogs", "1.0.0", AssemblyLayer.Session, true, [Session, UiTheme, Localization, Notifications, Selection, Audio], () => new ActionDialogsProvider()),
            Describe(CampaignOperations, "client.campaign-ops.save-load", "1.0.0", AssemblyLayer.Session, true, [Session, UiTheme, Localization, Notifications, Audio], () => new SaveLoadProvider()),
            Describe(WorldLabels, "client.world-labels.billboard", "1.0.0", AssemblyLayer.Session, false,
                [Session, Stage, Camera, UiTheme, ScenePresentation, Selection, Localization], () => new WorldLabelProvider()),
            Describe(Audio, "client.audio.winter", "1.0.0", AssemblyLayer.Session, false,
                [Session, Stage, Camera, Selection, Preferences], () => new AudioProvider()),
            Describe(CityPlanning, "client.city-planning.plot-grid", "1.0.0", AssemblyLayer.Session, false,
                [Session, Stage, Camera, UiTheme, Localization, Notifications, Selection, Audio], () => new CityPlanningProvider()),
            Describe(Hud, "client.hud.standard", "1.0.0", AssemblyLayer.Session, true,
                [Session, UiTheme, Localization, CampaignOperations, Actions, Settings, HostLifecycle, CityPlanning, Camera, Weather], () => new TopBarProvider()),
            Describe(Sidebar, "client.sidebar.tabs", "1.0.0", AssemblyLayer.Session, true,
                [Session, Selection, UiTheme, Localization, Actions, Camera, Stage, ScenePresentation, CityPlanning], () => new SidebarProvider()),
            Describe(Dialogue, "client.dialogue.standard", "1.0.0", AssemblyLayer.Session, true,
                [Session, Selection, UiTheme, Localization, Actions, Notifications, Camera], () => new DialoguePanelProvider()),
            Describe(CampaignStart, "client.campaign-start.commune", "1.0.0", AssemblyLayer.Session, true,
                [Session, UiTheme, Localization, Notifications, Camera], () => new StartScreenProvider()),
            Describe(SessionFeedback, "client.session-feedback.standard", "1.0.0", AssemblyLayer.Session, true,
                [Session, Notifications, Localization, HostLifecycle, Camera, Stage, Selection], () => new SessionFeedbackProvider()),
        ];
    }

    private static ProviderDescriptor Describe(string capabilityId, string implementationId, string version, AssemblyLayer layer, bool required,
        string[] requires, Func<IClientProvider> factory) =>
        new(capabilityId, implementationId, Version.Parse(version), layer, required,
            Array.ConvertAll(requires, id => new CapabilityRequirement(id, Optional: id is Settings or Audio or CityPlanning or Weather or WorldLabels or Crowd)), factory);
}
