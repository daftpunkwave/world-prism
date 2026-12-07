/*
 * 核心职责：会话层开局 provider——战役为空时显示席位选择：眉题、宋体章节名、开局简报，服务端给出的开放席位卡（徽记、席位名、首个委托、接触人物、开局键），
 *          以及“仅开放部分席位”的说明与开局状态。
 * 交互契约：席位只来自 GET /campaign 的 starts；点击开局经 IPlayerSessionPort.StartCampaignAsync 提交 campaign.start，
 *          受理并收到有效快照后由会话负责显式继续一次；已有战役或回放时不显示。
 * 约束与禁忌：不在客户端列出未开放的席位；开局失败显示服务端原因，不重试。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Campaign;

public sealed class StartScreenProvider : IClientProvider
{
    private readonly List<IDisposable> _subscriptions = [];
    private ISessionServices _session = null!;
    private IUiTheme _theme = null!;
    private ILocalizer _text = null!;
    private ICameraPort _camera = null!;
    private UiSlots _slots = null!;
    private Control _root = null!;
    private Control _column = null!;
    private HFlowContainer _cards = null!;
    private Label _status = null!;
    private Label _kicker = null!;
    private Label _title = null!;
    private Label _briefing = null!;

    public void Start(ProviderContext context)
    {
        _session = context.Require<ISessionServices>(CapabilityIds.Session);
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        context.Require<INotificationPort>(CapabilityIds.Notifications);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _slots = context.Slots;
        Build();
        _slots.Mount(SlotName.Overlay, _root);
        _subscriptions.Add(_session.Session.SubscribeCampaign(Apply));
        _subscriptions.Add(_session.Projection.Subscribe(state => _root.Visible = state.Projection.Campaign is null && _session.Session.Campaign?.Campaign is null));
        Apply(_session.Session.Campaign);
    }

    public void Dispose()
    {
        foreach (var subscription in _subscriptions) subscription.Dispose();
        _slots.Unmount(_root);
    }

    private int S(int pixels) => UiKit.Scaled(_theme, pixels);

    private void Build()
    {
        _root = new Control { Name = "StartScreen", MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        var shade = new TextureRect
        {
            Texture = new GradientTexture2D
            {
                Width = 64, Height = 256, FillFrom = new Vector2(0.5f, 0), FillTo = new Vector2(0.5f, 1),
                Gradient = new Gradient
                {
                    Colors = [new Color(0.015f, 0.02f, 0.025f, 0.55f), new Color(0.015f, 0.02f, 0.025f, 0.82f), new Color(0.01f, 0.012f, 0.016f, 0.95f)],
                    Offsets = [0f, 0.45f, 1f],
                },
            },
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
            StretchMode = TextureRect.StretchModeEnum.Scale,
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(shade);

        var center = new CenterContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(center);
        var column = UiKit.Column(0);
        column.CustomMinimumSize = new Vector2(S(1080), 0);
        center.AddChild(column);
        _column = column;
        _kicker = UiKit.Kicker(_theme, _text.T("campaign.start.kicker"), UiTokens.Sodium);
        column.AddChild(_kicker);
        column.AddChild(UiKit.Gap(0, S(10)));
        _title = UiKit.Display(_theme, string.Empty, UiTokens.SizeHero + 8, new Color(0.96f, 0.95f, 0.92f));
        column.AddChild(_title);
        column.AddChild(UiKit.Gap(0, S(12)));
        column.AddChild(new ColorRect { Color = UiTokens.Sodium, CustomMinimumSize = new Vector2(S(56), 2), SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin, MouseFilter = Control.MouseFilterEnum.Ignore });
        column.AddChild(UiKit.Gap(0, S(18)));
        var briefing = UiKit.Body(_theme, string.Empty, UiTokens.TextSecondary);
        _briefing = briefing;
        briefing.CustomMinimumSize = new Vector2(S(820), 0);
        briefing.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
        column.AddChild(briefing);
        column.AddChild(UiKit.Gap(0, S(36)));
        column.AddChild(UiKit.SectionHeader(_theme, _text.T("campaign.start.title"), color: UiTokens.TextSecondary));
        column.AddChild(UiKit.Gap(0, S(16)));
        _cards = new HFlowContainer();
        _cards.AddThemeConstantOverride("h_separation", S(18));
        _cards.AddThemeConstantOverride("v_separation", S(18));
        column.AddChild(_cards);
        column.AddChild(UiKit.Gap(0, S(18)));
        column.AddChild(UiKit.Row(S(10), UiIcons.View(IconGlyph.Info, S(16), UiTokens.TextMuted), UiKit.Small(_theme, _text.T("campaign.start.only_open"), UiTokens.TextMuted, false)));
        column.AddChild(UiKit.Gap(0, S(10)));
        _status = UiKit.Body(_theme, string.Empty, UiTokens.Strained, true, UiTokens.SizeSmall);
        column.AddChild(_status);
    }

    /// <summary>内容包在登录完成后才到达：每次战役状态更新时重读章节眉题、标题与简报。</summary>
    private void RefreshContent()
    {
        if (_session.Content.Content is not { } content) return;
        _kicker.Text = content.Ui.ChapterKicker;
        _title.Text = content.ChapterTitle;
        _briefing.Text = content.Ui.StartBriefing;
    }

    private void Apply(CampaignStatusView? campaign)
    {
        RefreshContent();
        var show = campaign is { Campaign: null } && _session.Mode == SessionMode.Live;
        var wasVisible = _root.Visible;
        _root.Visible = show;
        if (!show) return;
        _camera.FocusOn(new Vector3(0, 10, 0), 260f);
        UiKit.ClearChildren(_cards);
        foreach (var start in campaign!.Starts) _cards.AddChild(StartCard(start));
        if (!wasVisible) UiKit.FadeIn(_column, _theme.ReduceMotion, 0.5f, 16f);
    }

    /// <summary>席位卡：派系徽记 + 席位名（宋体），首个委托与接触人物两段，底部整宽开局键。</summary>
    private Control StartCard(StartOptionView start)
    {
        var color = _theme.FactionColor(start.FactionId);
        var card = UiKit.GlassPanel(_theme, GlassTone.Accent, marks: FrameMarks.Feature | FrameMarks.SteelHeavy, padH: 30, padV: 30);
        card.CustomMinimumSize = new Vector2(S(530), 0);
        var column = UiKit.Column(S(16));
        card.AddChild(column);
        var name = UiKit.Title(_theme, start.Name, UiTokens.SizeTitle + 2, strong: true);
        name.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        var emblem = start.FactionId == "human-neutral"
            ? UiIcons.View(GD.Load<Texture2D>("res://Assets/ui/emblems/grayharbor-commune.png"), S(56), Colors.White)
            : UiIcons.View(IconGlyph.People, S(56), color);
        emblem.Name = "FactionEmblem";
        column.AddChild(UiKit.Row(S(16), emblem, name));
        column.AddChild(Rule.Horizontal());
        column.AddChild(UiKit.Column(S(6), UiKit.Kicker(_theme, _text.T("campaign.start.commission"), UiTokens.TextMuted), UiKit.Body(_theme, start.Commission)));
        var contacts = new HFlowContainer();
        contacts.AddThemeConstantOverride("h_separation", S(8));
        contacts.AddThemeConstantOverride("v_separation", S(8));
        foreach (var contact in start.Contacts)
            contacts.AddChild(UiKit.Chip(_theme, contact.Name, UiTokens.Verdigris, icon: IconGlyph.Person, portrait: CharacterArt.Texture(contact.AgentId)));
        column.AddChild(UiKit.Column(S(8), UiKit.Kicker(_theme, _text.T("campaign.start.contacts"), UiTokens.TextMuted), contacts));
        Button begin = null!;
        begin = UiKit.Button(_theme, _text.T("campaign.start.begin"), () => Begin(start.FactionId, begin), primary: true, icon: IconGlyph.ArrowRight);
        begin.IconAlignment = HorizontalAlignment.Right;
        begin.CustomMinimumSize = new Vector2(0, S(50));
        begin.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        column.AddChild(UiKit.Gap(0, S(4)));
        column.AddChild(begin);
        return card;
    }

    private async void Begin(string factionId, Button button)
    {
        button.Disabled = true;
        _status.Text = _text.T("campaign.start.starting");
        var outcome = await _session.Session.StartCampaignAsync(factionId, CancellationToken.None);
        if (!GodotObject.IsInstanceValid(button)) return;
        button.Disabled = false;
        _status.Text = outcome.Kind == CommandOutcomeKind.Accepted ? string.Empty : _text.Reason(outcome.ReasonCode, outcome.SafeMessage);
    }
}
