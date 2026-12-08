/*
 * 核心职责：会话层对话 provider——底部对话面板：对象名片（派系徽记、宋体名字、派系 · 职责、当面/经中继标签）、按 seq 排列的会话行
 *          （对方左侧派系色竖线、己方右侧琥珀浅底）、分页读取更早记录、“正在回应”状态、输入与发送（dialogue.say），以及出示证据与提出协议的快捷入口。
 * 交互契约：会话行的唯一来源是按对象分页的会话接口（会话行本身不带对方 ID）；打开时读最新一页，送达与该对象或玩家相关的新行时重读最新一页，
 *          向前翻页读更早记录；按 dialogueId 去重，切换对象或分支时以请求代次丢弃迟到结果。
 *          发送受理后显示“已提交，等待同步”，回执拒绝显示原因；新回话在面板关闭时以提醒形式出现。
 *          输入框上方的意图片（询问/请求/提议/承诺/致谢）只往输入框里写一个句首，不改变发送的命令；回放模式显示“只读”。
 *          面板打开时把占用的底边登记给镜头，焦点随之上移到未遮挡区域。
 *          实时会话中时钟暂停时，输入区上方提示“暂停期间发言会被拒绝”并给出“继续时钟”（规则：暂停时一切玩家命令以 paused 拒绝，
 *          因此不做“交谈时自动暂停”）。
 * 约束与禁忌：不在客户端生成或预测回话；“正在回应”只反映投影 awaitingReplyFrom。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Projection;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;
using WorldPrism.Player.Godot.Host.Slots;

namespace WorldPrism.Player.Godot.Features.Dialogue;

public sealed partial class DialoguePanelProvider : IClientProvider
{
    private const int PageSize = 30;
    private readonly List<IDisposable> _subscriptions = [];
    private readonly SortedDictionary<long, ConversationLine> _lines = new();
    private readonly HashSet<string> _lineIds = new(StringComparer.Ordinal);
    private ISessionServices _session = null!;
    private ISelectionPort _selection = null!;
    private IUiTheme _theme = null!;
    private ILocalizer _text = null!;
    private IActionLauncher _actions = null!;
    private INotificationPort _notifications = null!;
    private ICameraPort _camera = null!;
    private HBoxContainer _intents = null!;
    private Control _readonlyChip = null!;
    private ProjectionText _names = null!;
    private UiSlots _slots = null!;
    private Control _root = null!;
    private GlassFrame _panel = null!;
    private Control _portraitHolder = null!;
    private string? _portraitAgentId;
    private Label _title = null!;
    private Label _subtitle = null!;
    private Control _channelHolder = null!;
    private ScrollContainer _scroll = null!;
    private VBoxContainer _list = null!;
    private Label _status = null!;
    private Control _pausedRow = null!;
    private Button _resume = null!;
    private Control _statusRow = null!;
    private LineEdit _input = null!;
    private Button _send = null!;
    private string? _target;
    private int _generation;
    private bool _historyExhausted;
    private bool _showingAwaiting;
    private IDisposable? _back;

    public void Start(ProviderContext context)
    {
        _session = context.Require<ISessionServices>(CapabilityIds.Session);
        _selection = context.Require<ISelectionPort>(CapabilityIds.Selection);
        _theme = context.Require<IUiTheme>(CapabilityIds.UiTheme);
        _text = context.Require<ILocalizer>(CapabilityIds.Localization);
        _actions = context.Require<IActionLauncher>(CapabilityIds.Actions);
        _notifications = context.Require<INotificationPort>(CapabilityIds.Notifications);
        _camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        _names = new ProjectionText(_text);
        _slots = context.Slots;
        Build();
        _slots.Mount(SlotName.Dialogue, _root);
        _subscriptions.Add(_selection.SubscribeConversation(Open));
        _subscriptions.Add(_session.Projection.Subscribe(OnProjection));
        _subscriptions.Add(_session.Projection.SubscribeEvents(OnEvent));
        _subscriptions.Add(_session.Connection.Subscribe(_ => RefreshComposer()));
        _root.Visible = false;
    }

    public void Dispose()
    {
        // 返回栈与提醒栈属于宿主与外壳层：会话结束时出栈并让提醒栈落回底部。
        _back?.Dispose();
        _back = null;
        _notifications.SetBottomInset(0);
        _theme.Changed -= Relayout;
        _camera.ObstructionChanged -= OnObstructionChanged;
        _camera.SetObstruction("dialogue", Side.Bottom, 0);
        foreach (var subscription in _subscriptions) subscription.Dispose();
        _slots.Unmount(_root);
    }

    private int S(int pixels) => UiKit.Scaled(_theme, pixels);

    /// <summary>对话面板占据侧栏左侧的底部区域；高度随字号偏好重算，右边界取侧栏登记的实际占用（收起时随之加宽）。</summary>
    private void Relayout()
    {
        _panel.OffsetLeft = UiTokens.SafeMargin;
        var occupied = _camera.Obstruction(Side.Right);
        _panel.OffsetRight = -(occupied > 0 ? occupied : UiTokens.SafeMargin);
        _panel.OffsetBottom = -UiTokens.SafeMargin;
        _panel.OffsetTop = -S(UiTokens.DialogueHeight) - UiTokens.SafeMargin;
        ReportObstruction();
    }

    /// <summary>只有右侧（侧栏）占用变化时才重排；自己登记的底边占用变化不触发重排，避免往返。</summary>
    private void OnObstructionChanged()
    {
        var right = _camera.Obstruction(Side.Right);
        if (Mathf.IsEqualApprox(right, _appliedRight)) return;
        _appliedRight = right;
        Relayout();
    }

    private float _appliedRight = -1f;

    private void ReportObstruction()
    {
        var occupied = _root is { Visible: true } ? S(UiTokens.DialogueHeight) + UiTokens.SafeMargin + UiTokens.PanelGap : 0;
        _camera.SetObstruction("dialogue", Side.Bottom, occupied);
        _notifications.SetBottomInset(occupied > 0 ? occupied - UiTokens.SafeMargin : 0);
    }

    private void Build()
    {
        _root = new Control { Name = "Dialogue", MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _panel = UiKit.GlassPanel(_theme, GlassTone.Raised, marks: FrameMarks.Feature | FrameMarks.Steel, padH: 0, padV: 0);
        _panel.Name = "DialoguePanel";
        _panel.SetAnchorsPreset(Control.LayoutPreset.BottomWide);
        Relayout();
        _theme.Changed += Relayout;
        _camera.ObstructionChanged += OnObstructionChanged;
        _root.AddChild(_panel);
        var column = UiKit.Column(0);
        _panel.AddChild(column);

        // 名片：徽记 + 宋体名字 + 派系 · 职责 + 通话方式；右侧是快捷动作与关闭。
        _portraitHolder = new Control { CustomMinimumSize = new Vector2(S(46), S(46)), MouseFilter = Control.MouseFilterEnum.Ignore };
        _portraitHolder.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _title = UiKit.Title(_theme, string.Empty, UiTokens.SizeHeading + 2, strong: true);
        _subtitle = UiKit.Small(_theme, string.Empty, UiTokens.TextSecondary, false);
        _subtitle.MouseFilter = Control.MouseFilterEnum.Pass;
        _channelHolder = UiKit.Row(0);
        var identity = UiKit.Column(S(2), UiKit.Row(S(12), _title, _channelHolder), _subtitle);
        identity.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        var header = UiKit.Row(S(14), _portraitHolder, identity, UiKit.Spacer());
        var share = UiKit.Ghost(_theme, _text.T("dialogue.share"), () => _actions.OpenShareEvidence(null, _target), IconGlyph.Evidence);
        var propose = UiKit.Ghost(_theme, _text.T("dialogue.propose"), () => _actions.OpenAgreement(_target), IconGlyph.Propose);
        foreach (var button in new[] { share, propose }) button.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        header.AddChild(share);
        header.AddChild(propose);
        header.AddChild(Rule.Upright(S(28)));
        header.AddChild(UiKit.IconButton(_theme, IconGlyph.Close, _text.T("dialogue.close"), () => _selection.OpenConversation(null), 40));
        column.AddChild(UiKit.Margin(header, S(20), S(12), S(14), S(10)));
        column.AddChild(Rule.Horizontal());

        _scroll = new ScrollContainer { HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        _scroll.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
        _list = UiKit.Column(S(14));
        _list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var listMargin = UiKit.Margin(_list, S(20), S(14), S(20), S(10));
        listMargin.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _scroll.AddChild(listMargin);
        column.AddChild(_scroll);

        _status = UiKit.Text(_theme, string.Empty, UiFontRole.SansMedium, UiTokens.SizeLabel, UiTokens.Sodium);
        _statusRow = UiKit.Row(S(8), UiIcons.View(IconGlyph.Clock, S(15), UiTokens.Sodium), _status);
        _statusRow.Visible = false;
        column.AddChild(UiKit.Margin(_statusRow, S(20), 0, S(20), S(6)));

        _input = new LineEdit
        {
            MaxLength = SpeakToCharacterIntent.MaxTextLength,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            ClearButtonEnabled = true,
            CustomMinimumSize = new Vector2(0, S(UiTokens.ControlHeight)),
        };
        _input.TextSubmitted += _ => Send();
        _send = UiKit.Button(_theme, _text.T("dialogue.send"), Send, primary: true, icon: IconGlyph.Send);
        _send.CustomMinimumSize = new Vector2(S(112), S(UiTokens.ControlHeight));
        var composer = UiKit.Row(S(10), _input, _send);
        _readonlyChip = UiKit.Chip(_theme, _text.T("dialogue.readonly"), UiTokens.Frost, icon: IconGlyph.History);
        _readonlyChip.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        composer.AddChild(_readonlyChip);
        // 意图片：点一下把对应句首写进输入框（已有句首则替换），光标放到句末，方便接着打字。
        _intents = UiKit.Row(S(6));
        foreach (var intent in new[] { "ask", "request", "offer", "promise", "thanks" })
        {
            var chip = UiKit.Ghost(_theme, _text.T("intent." + intent), () => ApplyIntent(intent));
            chip.CustomMinimumSize = new Vector2(0, S(30));
            chip.FocusMode = Control.FocusModeEnum.None;
            chip.TooltipText = _text.T("intent." + intent + ".prefix");
            _intents.AddChild(chip);
        }
        var composerHolder = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        var composerBox = new StyleBoxFlat { BgColor = new Color(0, 0, 0, 0.16f), BorderColor = UiTokens.Hairline, BorderWidthTop = 1 };
        composerBox.ContentMarginLeft = S(20);
        composerBox.ContentMarginRight = S(16);
        composerBox.ContentMarginTop = S(8);
        composerBox.ContentMarginBottom = S(12);
        composerHolder.AddThemeStyleboxOverride("panel", composerBox);
        var pausedText = UiKit.Small(_theme, _text.T("dialogue.paused"), UiTokens.Strained.Lightened(0.15f), false);
        pausedText.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        pausedText.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _resume = UiKit.Ghost(_theme, _text.T("dialogue.resume"), Resume, IconGlyph.Play);
        _resume.CustomMinimumSize = new Vector2(0, S(30));
        _pausedRow = UiKit.Row(S(8), UiIcons.View(IconGlyph.Pause, S(15), UiTokens.Strained), pausedText, _resume);
        _pausedRow.Visible = false;
        composerHolder.AddChild(UiKit.Column(S(6), _pausedRow, _intents, composer));
        column.AddChild(composerHolder);
    }

    private void Open(string? agentId)
    {
        _generation++;
        var wasHidden = !_root.Visible;
        _target = agentId;
        _lines.Clear();
        _lineIds.Clear();
        _historyExhausted = false;
        SetStatus(string.Empty);
        _root.Visible = agentId is not null;
        ReportObstruction();
        _back?.Dispose();
        _back = agentId is null ? null : _slots.PushBack(() =>
        {
            _back = null;
            _selection.OpenConversation(null);
        });
        if (agentId is null) return;
        if (wasHidden) UiKit.FadeIn(_panel, _theme.ReduceMotion, UiTokens.MotionBase, 18f);
        if (_session.Projection.Current is { } state) OnProjection(state);
        UiKit.ClearChildren(_list);
        // 读取中占位：会话页是异步读取的，避免面板先空白一下。
        var loading = UiKit.Row(S(8), UiIcons.View(IconGlyph.History, S(16), UiTokens.TextMuted), UiKit.Small(_theme, _text.T("dialogue.loading"), UiTokens.TextMuted, false));
        loading.Alignment = BoxContainer.AlignmentMode.Center;
        _list.AddChild(UiKit.Margin(loading, 0, S(28), 0, 0));
        LoadPage(null, replaceExhaustion: true);
        if (_input.Editable) _input.GrabFocus();
    }

    private void ApplyIntent(string intent)
    {
        if (!_input.Editable) return;
        var prefixes = new[] { "ask", "request", "offer", "promise", "thanks" }.Select(key => _text.T("intent." + key + ".prefix")).ToArray();
        var text = _input.Text;
        foreach (var existing in prefixes)
        {
            if (!text.StartsWith(existing, StringComparison.Ordinal)) continue;
            text = text[existing.Length..];
            break;
        }
        _input.Text = _text.T("intent." + intent + ".prefix") + text;
        _input.GrabFocus();
        _input.CaretColumn = _input.Text.Length;
    }

    private void OnProjection(ProjectionState state)
    {
        RefreshPausedNotice();
        if (_target is null) return;
        var projection = state.Projection;
        var person = projection.Characters.FirstOrDefault(c => c.AgentId == _target);
        var name = person?.Name ?? _target;
        if (_portraitAgentId != _target || _title.Text != name)
        {
            UiKit.ClearChildren(_portraitHolder);
            var portrait = CharacterArt.Portrait(_target, person is null ? UiTokens.TextSecondary : _theme.FactionColor(person.FactionId), S(46));
            portrait.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            _portraitHolder.AddChild(portrait);
            _portraitAgentId = _target;
        }
        _title.Text = name;
        var faceToFace = person?.NodeId == "grayharbor";
        _subtitle.Text = person is null ? string.Empty : $"{_names.Faction(person.FactionId)} · {person.Role}";
        UiKit.ClearChildren(_channelHolder);
        if (person is not null)
        {
            var chip = UiKit.Chip(_theme, _text.T(faceToFace ? "dialogue.channel.face-to-face" : "dialogue.channel.relay"), faceToFace ? UiTokens.Verdigris : UiTokens.Frost,
                icon: faceToFace ? IconGlyph.Person : IconGlyph.Signal);
            chip.TooltipText = faceToFace ? string.Empty : _text.T("dialogue.relay_note");
            chip.MouseFilter = Control.MouseFilterEnum.Pass;
            _channelHolder.AddChild(chip);
        }
        if (_session.Mode != SessionMode.Replay) _input.PlaceholderText = _text.Format("dialogue.placeholder", name);
        var awaiting = projection.AwaitingReplyFrom.Contains(_target);
        if (awaiting) SetStatus(_text.Format("dialogue.waiting", name));
        else if (_showingAwaiting) SetStatus(string.Empty);
        _showingAwaiting = awaiting;
        RefreshComposer();
    }

    private void OnEvent(ProjectionEvent projectionEvent)
    {
        if (projectionEvent is not DialogueArrived arrived) return;
        var line = arrived.Line;
        if (_target is not null && (line.SpeakerId == _target || line.SpeakerId == Principals.Player))
        {
            LoadLatest();
            return;
        }
        if (line.SpeakerId == Principals.Player) return;
        var speaker = line.SpeakerId;
        _notifications.Show(ToastLevel.Info, _text.Format("toast.dialogue_from", SpeakerName(line)), line.Text, () =>
        {
            _selection.Select(new SelectionTarget(SelectionKind.Character, speaker));
            _selection.OpenConversation(speaker);
        });
    }

    private void Add(ConversationLine line)
    {
        if (!_lineIds.Add(line.DialogueId)) return;
        _lines[line.Seq] = line;
    }

    private void LoadLatest() => LoadPage(null, replaceExhaustion: false);

    private void LoadOlder()
    {
        if (_historyExhausted) return;
        LoadPage(_lines.Count > 0 ? _lines.Keys.First() : null, replaceExhaustion: true);
    }

    private async void LoadPage(long? before, bool replaceExhaustion)
    {
        if (_target is null) return;
        var generation = _generation;
        var page = await _session.Conversations.LoadAsync(_target, before, PageSize, CancellationToken.None);
        if (generation != _generation || !GodotObject.IsInstanceValid(_list)) return;
        if (page.Value is not { } value)
        {
            // 读取失败：撤掉读取中占位，按现有记录渲染（没有记录时显示空状态）。
            Render();
            return;
        }
        foreach (var line in value.Lines) Add(line);
        if (replaceExhaustion || (before is null && _lines.Count == value.Lines.Count)) _historyExhausted = value.Lines.Count < PageSize;
        if (value.Lines.Count > 0 && value.Lines[^1].SpeakerId == _target && _status.Text == _text.T("action.submitted")) SetStatus(string.Empty);
        Render();
    }

    private void Render()
    {
        UiKit.ClearChildren(_list);
        if (!_historyExhausted && _lines.Count > 0)
        {
            var more = UiKit.Ghost(_theme, _text.T("dialogue.history_more"), LoadOlder, IconGlyph.History);
            more.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
            _list.AddChild(more);
        }
        if (_lines.Count == 0)
        {
            var empty = UiKit.Column(S(8), UiIcons.View(IconGlyph.Send, S(28), UiTokens.TextMuted with { A = 0.6f }),
                UiKit.Small(_theme, _text.T("dialogue.empty"), UiTokens.TextMuted, false));
            if (_input.Editable) empty.AddChild(UiKit.Small(_theme, _text.T("dialogue.empty.hint"), UiTokens.Sodium, false));
            empty.Alignment = BoxContainer.AlignmentMode.Center;
            foreach (var child in empty.GetChildren()) ((Control)child).SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
            empty.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            _list.AddChild(UiKit.Margin(empty, 0, S(28), 0, 0));
        }
        foreach (var line in _lines.Values) _list.AddChild(Line(line));
        ScrollToEnd();
    }

    /// <summary>新会话行要等排版完成才有最终高度：排版后滚到最底。</summary>
    private void ScrollToEnd() => UiKit.AfterLayout(_scroll, () => _scroll.ScrollVertical = (int)_scroll.GetVScrollBar().MaxValue);

    /// <summary>对话行时间：当天只显示钟点，跨天显示“第 N 日 HH:00”。</summary>
    private string LineTime(int tick)
    {
        if (_session.Projection.Current?.Projection.Clock is not { } clock) return string.Empty;
        var when = _names.When(clock, tick);
        return clock.WorldTick - tick < clock.Hour + 1 && tick <= clock.WorldTick ? when[(when.LastIndexOf(' ') + 1)..] : when;
    }

    /// <summary>一条会话：对方居左，左侧派系色竖线；己方居右，琥珀浅底与右侧琥珀竖线；元信息为名字 · 时间 · 通道。
    /// 气泡宽度随内容收缩（短句不再拉成长条），上限为面板宽度的 68%。</summary>
    private Control Line(ConversationLine line)
    {
        var mine = line.SpeakerId == Principals.Player;
        var accent = mine ? UiTokens.Sodium : SpeakerColor(line.SpeakerId);
        var holder = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        var box = new StyleBoxFlat { BgColor = mine ? UiTokens.Sodium with { A = 0.1f } : new Color(1, 1, 1, 0.03f), BorderColor = accent with { A = 0.85f } };
        if (mine) box.BorderWidthRight = 2;
        else box.BorderWidthLeft = 2;
        box.ContentMarginLeft = S(mine ? 14 : 16);
        box.ContentMarginRight = S(mine ? 16 : 14);
        box.ContentMarginTop = S(9);
        box.ContentMarginBottom = S(11);
        holder.AddThemeStyleboxOverride("panel", box);
        var speaker = UiKit.Text(_theme, mine ? _text.T("dialogue.you") : SpeakerName(line), UiFontRole.SansStrong, UiTokens.SizeLabel, mine ? UiTokens.SodiumBright : accent.Lightened(0.3f));
        var meta = UiKit.Mono(_theme, $"{LineTime(line.WorldTick)} · {_text.T("dialogue.channel." + ProjectionText.Kebab(line.Channel))}", UiTokens.TextMuted, UiTokens.SizeMicro);
        var metaRow = UiKit.Row(S(10), speaker, meta);
        if (mine) metaRow.Alignment = BoxContainer.AlignmentMode.End;
        var body = UiKit.Body(_theme, line.Text);
        if (mine) body.HorizontalAlignment = HorizontalAlignment.Right;
        holder.AddChild(UiKit.Column(S(4), metaRow, body));
        var maxWidth = Mathf.Min(Mathf.Max(S(360), _panel.Size.X * 0.68f), S(760));
        var font = _theme.Font(UiFontRole.Sans);
        var textWidth = font.GetStringSize(line.Text, HorizontalAlignment.Left, -1, S(UiTokens.SizeBody)).X;
        var metaWidth = font.GetStringSize(speaker.Text + meta.Text, HorizontalAlignment.Left, -1, S(UiTokens.SizeLabel)).X + S(24);
        var padding = box.ContentMarginLeft + box.ContentMarginRight + S(6);
        holder.CustomMinimumSize = new Vector2(Mathf.Clamp(Mathf.Max(textWidth, metaWidth) + padding, S(180), maxWidth), 0);
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        if (mine) row.AddChild(UiKit.Spacer());
        row.AddChild(holder);
        if (!mine) row.AddChild(UiKit.Spacer());
        return row;
    }

    private Color SpeakerColor(string speakerId)
    {
        var faction = _session.Projection.Current?.Projection.Characters.FirstOrDefault(c => c.AgentId == speakerId)?.FactionId;
        return faction is null ? UiTokens.Frost : _theme.FactionColor(faction);
    }

    private string SpeakerName(ConversationLine line)
    {
        if (_session.Projection.Current?.Projection is { } projection)
        {
            var name = _names.Principal(projection, line.SpeakerId);
            if (name != line.SpeakerId) return name;
        }
        return line.SpeakerName;
    }
}
