/*
 * 核心职责：声明 Godot 功能模块之间唯一允许的交互端口（宿主生命周期、会话服务、选择、镜头、舞台、场景呈现、通知、行动面板、主题与本地化）。
 * 交互契约：所有回调都在 Godot 主线程触发；会话服务中的端口已由宿主切回主线程。功能模块只依赖这些接口与 Player.Core 端口。
 * 约束与禁忌：端口不暴露 Node 树内部结构或其他模块的实现类型；禁止通过端口取得网络适配器或令牌。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;

namespace WorldPrism.Player.Godot.Host.Contracts;

public enum SessionMode { Live, Replay }

public sealed record SessionRequest(SessionMode Mode, string? PlayerToken, string ServerAddress);

/// <summary>宿主自身提供：登录界面据此请求装配会话层，会话界面据此退出。</summary>
public interface IHostLifecycle
{
    bool SessionActive { get; }

    /// <summary>默认服务端回环地址（可由命令行 --server= 覆盖）。</summary>
    string DefaultServerAddress { get; }

    void BeginSession(SessionRequest request);

    /// <summary>在受控边界卸载会话层；reasonKey 为本地化键，供登录界面说明为何回到登录。</summary>
    void EndSession(string? reasonKey = null);

    event Action<string>? AssemblyFailed;

    event Action<string?>? SessionEnded;

    event Action? SessionStarted;
}

public interface ISettingsUi
{
    void Open();
}

/// <summary>会话层 provider 提供的玩家会话端口集合（已切回主线程）。</summary>
public interface ISessionServices
{
    SessionMode Mode { get; }

    IPlayerSessionPort Session { get; }

    IConnectionStatusPort Connection { get; }

    IProjectionPort Projection { get; }

    IPlayerCommandPort Commands { get; }

    ICampaignControlPort Campaign { get; }

    IConversationHistoryPort Conversations { get; }

    IContentPort Content { get; }
}

public enum SelectionKind { Node, Character, Team, Task, Agreement, Evidence }

public sealed record SelectionTarget(SelectionKind Kind, string Id);

public interface ISelectionPort
{
    SelectionTarget? Current { get; }

    /// <summary>当前对话对象（agentId），与地图选择独立。</summary>
    string? ConversationTarget { get; }

    void Select(SelectionTarget? target);

    void OpenConversation(string? agentId);

    /// <summary>鼠标悬停的世界对象（只用于高亮与提示，不是选择）。</summary>
    SelectionTarget? Hovered { get; }

    void Hover(SelectionTarget? target);

    IDisposable SubscribeHover(Action<SelectionTarget?> listener);

    IDisposable Subscribe(Action<SelectionTarget?> listener);

    IDisposable SubscribeConversation(Action<string?> listener);
}

public sealed record SiteAnchor(string NodeId, Vector3 Center, Vector3 Focus, Vector3 Label, float HitRadius);

public sealed record StandingSpot(string Id, Vector3 Position, float YawDegrees, IReadOnlyList<string> PreferredAgents);

public sealed record ParkingSpot(Vector3 Position, float YawDegrees);

/// <summary>静态世界舞台：地形、道路、建筑与地点锚点；不含任何投影状态。</summary>
public interface IWorldStage
{
    Node3D Root { get; }

    IReadOnlyDictionary<string, SiteAnchor> Sites { get; }

    IReadOnlyList<StandingSpot> CharacterSpots(string nodeId);

    IReadOnlyList<ParkingSpot> TeamSpots(string nodeId);

    /// <summary>道路中心线（展示插值用），从 fromNodeId 指向 toNodeId。</summary>
    IReadOnlyList<Vector3> RoadPath(string roadId);

    Node3D? RoadNode(string roadId);

    Node3D? Landmark(string assetKey);

    float GroundHeight(Vector3 position);

    global::Godot.Environment Environment { get; }

    DirectionalLight3D Sun { get; }

    IStageAtmosphere Atmosphere { get; }

    /// <summary>道路路径的起点地点（路径点从该地点指向另一端）。</summary>
    string? RoadStart(string roadId);

    /// <summary>材质库贴图查询（表面族、通道 BC/N/R/AO/M、分辨率）；供角色与载具等呈现层材质复用同一套贴图。</summary>
    Texture2D? SurfaceTexture(string surface, string channel, string resolution);

    /// <summary>镜头可活动的不规则边界（Godot XZ 平面上的多边形顶点）。</summary>
    IReadOnlyList<Vector2> PlayBounds { get; }

    /// <summary>外域节点名牌（表现层，非服务端节点）。</summary>
    IReadOnlyList<WorldLandmark> Landmarks { get; }

    /// <summary>灰港城地块与 8 米摆放网格；布局缺失时为 null。</summary>
    CityGrid? City { get; }

    /// <summary>群众步行区。</summary>
    IReadOnlyList<WalkZone> WalkZones { get; }

    /// <summary>按舞台材质库实例化一个资产（相对 Assets/ 的路径，如 "buildings/mine/bld.mine.t1.lod0.glb"）；资源缺失时为 null。
    /// 供评审与预览摆放真实材质的模型；调用方负责挂入场景与释放。</summary>
    Node3D? InstantiateAsset(string asset);
}

/// <summary>舞台氛围的可调参数：由呈现层按投影读数驱动，舞台本身不读取投影。</summary>
public interface IStageAtmosphere
{
    /// <summary>当前天气调制量（天气功能缺席时为 WeatherLook.Neutral）；昼夜时钟据此合成最终光照。</summary>
    WeatherLook Weather { get; }

    /// <summary>天气功能每帧写入：舞台据此调整深度雾、体积雾、云量与风暴感、烟柱随风偏斜与旗面摆幅。</summary>
    void SetWeather(in WeatherLook look);

    void SetRelaySteam(float stability01);

    /// <summary>当前夜色（0 白天 – 1 深夜），由昼夜时钟经 SetNight 写入；声音等表现层读取。</summary>
    float Night { get; }

    void SetNight(float night);
}

public interface ICameraPort
{
    Camera3D Camera { get; }

    void FocusOn(Vector3 target, float? distance = null);

    void ReturnToPreviousFocus();

    void SetAttractMode(bool enabled);

    /// <summary>缩放一步：factor &lt; 1 拉近，&gt; 1 拉远。</summary>
    void Zoom(float factor);

    /// <summary>回到城中心的默认俯视。</summary>
    void ResetView();

    /// <summary>常驻面板占用的屏幕边距（视口像素，按占用方登记，pixels ≤ 0 即撤销）；镜头把焦点放在剩余区域的中心。</summary>
    void SetObstruction(string owner, Side side, float pixels);

    /// <summary>某一边当前被占用的宽度（各占用方取最大，视口像素）：提醒栈、对话面板与地图标签据此避让，侧栏收起时随之让出空间。</summary>
    float Obstruction(Side side);

    /// <summary>任一边的占用实际变化时触发（同值重复登记不触发）。</summary>
    event Action? ObstructionChanged;

    /// <summary>暂时让出镜头旋转键（Q/E）与 Shift+滚轮给其他功能（如规划时转动建筑）；false 时恢复。</summary>
    void SuppressRotateKeys(bool suppressed);
}

public interface IScenePresentation
{
    /// <summary>返回角色或队伍当前的展示位置；未呈现时为 null。</summary>
    Vector3? ActorPosition(SelectionTarget target);

    /// <summary>画面时间（tick，带 tick 间插值）；只供天气等表现层对齐时间，绝不回写世界时钟。</summary>
    double VisualTick { get; }
}

public enum ToastLevel { Info, Success, Warning, Urgent }

public interface INotificationPort
{
    void Show(ToastLevel level, string title, string? body = null, Action? onActivate = null);

    /// <summary>屏幕底部被常驻面板占用的高度（视口像素，0 为无）：提醒栈抬到它上方（对话面板打开时调用）。</summary>
    void SetBottomInset(float pixels);
}

/// <summary>行动面板入口：侧栏、对话与 HUD 通过它打开派遣、协议、分享、广播与水闸面板。</summary>
public interface IActionLauncher
{
    void OpenDispatch(string? teamId = null, string? targetNodeId = null);

    void OpenAgreement(string? counterpartyId = null);

    void OpenRespond(string agreementId);

    void OpenShareEvidence(string? evidenceId = null, string? audienceId = null);

    void OpenBroadcast();

    void OpenWatergate();

    /// <summary>撤回一项任务（不开面板）：受理后由投影体现，被拒、未发出或待核对时以提醒说明原因。</summary>
    void CancelTask(string taskId);
}

public interface ICampaignOperationsUi
{
    void OpenSaveLoad();
}

public interface ILocalizer
{
    string T(string key);

    string Format(string key, params object[] args);

    /// <summary>服务端原因码的固定提示；未知码回退到服务端给出的安全文案。</summary>
    string Reason(string? reasonCode, string? safeMessage);
}

/// <summary>城市规划模式：显示地块网格、选择建筑类型并在 8 米格上预览摆放（本地预览，不提交服务端）。</summary>
public interface ICityPlanningUi
{
    bool Active { get; }

    void SetActive(bool active);

    /// <summary>验证与教学用：用世界坐标代替鼠标作为摆放光标（null 恢复鼠标），并可按 Confirm 放下当前预览。</summary>
    void SetCursorOverride(Vector3? world);

    /// <summary>按 Id 选择要摆放的建筑类型（null 取消）。</summary>
    void ChooseBuilding(string? buildingId);

    /// <summary>放下当前预览（与左键等价）；返回是否放下。</summary>
    bool ConfirmPlacement();

    /// <summary>沿 from → to 成排放下当前建筑（与拖放等价，整排一个批次）；返回放下的座数。</summary>
    int PlaceRow(Vector3 from, Vector3 to);

    /// <summary>拆掉该点处的本地规划（与悬停后按 Delete 等价）；返回是否拆掉。</summary>
    bool RemovePlannedAt(Vector3 world);

    event Action<bool>? ActiveChanged;
}

/// <summary>
/// 界面主题：玻璃层与纸层两套 Theme（同一实例在偏好变化时原地重建，挂在控件上的引用自动生效）、字体角色、背景材质与字号倍率。
/// </summary>
public interface IUiTheme
{
    /// <summary>玻璃层控件主题（按钮、输入、页签、滚动条……及其类型变体）。</summary>
    Theme Theme { get; }

    /// <summary>纸层控件主题：墨色文字、下划线输入、朱印主按钮。</summary>
    Theme PaperTheme { get; }

    Font SerifFont { get; }

    Font SansFont { get; }

    Font MonoFont { get; }

    /// <summary>按角色取字体（字重与字距已设定）。</summary>
    Font Font(UiFontRole role);

    Color FactionColor(string factionId);

    /// <summary>玻璃底板 StyleBox（不含描边与阴影，描边与角标由面板装饰层绘制）。</summary>
    StyleBox Glass(GlassTone tone = GlassTone.Normal);

    /// <summary>纸面底板 StyleBox。</summary>
    StyleBox Paper();

    /// <summary>玻璃层背景模糊材质；高对比度或不支持时为 null，面板退化为不透明底色。</summary>
    Material? GlassMaterial { get; }

    /// <summary>纸面纹理材质（纤维、颗粒与边缘暗角）；带折痕的版本用于整页文书。</summary>
    Material? PaperMaterial(bool creased);

    /// <summary>模态遮罩材质：模糊并压暗背后的画面。</summary>
    Material? BackdropMaterial { get; }

    /// <summary>界面总倍率 = 字号偏好 × 显示倍率；所有构件尺寸都乘以它（UiKit.Scaled）。</summary>
    float Scale { get; }

    /// <summary>
    /// 显示补偿倍率：画布按 1920×1080 设计并随窗口等比拉伸（2K/4K 自动放大）；窗口小到拉伸系数低于 0.78 时，
    /// 文字会小到难读，此时按 0.78 ÷ 拉伸系数放大界面构件（最多 1.45 倍），与字号偏好相乘。
    /// </summary>
    float DisplayScale { get; }

    bool HighContrast { get; }

    bool ReduceMotion { get; }

    event Action? Changed;
}

public enum GlassTone { Normal, Raised, Urgent, Accent }

/// <summary>字体角色：宋体用于叙事标题，黑体用于结构与正文，等宽用于数值与编号，Label 为带字距的小号标签。</summary>
public enum UiFontRole { Serif, SerifStrong, Sans, SansMedium, SansStrong, Mono, MonoStrong, Label }
