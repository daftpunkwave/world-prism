/*
 * 核心职责：任务页签——我派遣的任务（类型、状态、队伍、随队、参数、出发与名义完成 tick、延误公告、撤销）与他派在途队伍路线；
 *          以及本会话命令账本中“已提交，等待同步 / 结果待核对”的条目与只读核对按钮。
 * 交互契约：撤销直接提交 task.cancel 意图；核对调用 IPlayerCommandPort.VerifyAsync；标题主动作“派遣队伍”打开派遣面板。
 * 约束与禁忌：状态以投影为准；客户端不推断任务结果；待核对的命令不会被自动重发。
 */
using System.Linq;
using System.Threading;
using Godot;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Godot.Features.Shared;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Sidebar;

public sealed class TasksTab(SidebarContext context) : SidebarTab(context)
{
    public override string TitleKey => "sidebar.tasks";

    public override IconGlyph Icon => IconGlyph.Tasks;

    public override TabAction? HeaderAction => new("tasks.dispatch_new", IconGlyph.Dispatch, () => Context.Actions.OpenDispatch());

    public override int? Count(PlayerProjection projection) => projection.Tasks.Count(t => t.Kind == TaskKind.Own);

    public override bool Accepts(SelectionTarget target) => target.Kind == SelectionKind.Task;

    /// <summary>日期与名义完成倒计时原位刷新；命令账本另由侧栏订阅即时刷新，不等待下一跳投影。</summary>
    public override object RenderKey(PlayerProjection projection) =>
        (projection.Tasks, projection.Teams, projection.Characters, projection.Stockpiles, projection.Map, Context.CanAct);

    public override Control? Render(VBoxContainer container, PlayerProjection projection)
    {
        var own = projection.Tasks.Where(t => t.Kind == TaskKind.Own).OrderByDescending(t => t.DepartTick).ToList();
        container.AddChild(Section(Text.T("tasks.own"), own.Count));
        if (own.Count == 0) container.AddChild(Empty("empty.tasks", "empty.tasks.action", () => Context.Actions.OpenDispatch(), IconGlyph.Dispatch));
        foreach (var task in own) container.AddChild(OwnTask(projection, task));

        var pending = Context.Session.Commands.Ledger.Where(r => r.State is CommandRecordState.Submitting or CommandRecordState.Unconfirmed or CommandRecordState.Superseded).ToList();
        foreach (var record in pending) container.AddChild(PendingCommand(record));

        var others = projection.Tasks.Where(t => t.Kind == TaskKind.Other).ToList();
        if (others.Count > 0)
        {
            container.AddChild(Section(Text.T("tasks.other"), others.Count));
            foreach (var task in others)
            {
                var team = projection.Teams.FirstOrDefault(t => t.TeamId == task.TeamId);
                var route = task.Route is { Count: > 0 } roads ? string.Join(" → ", roads.Select(r => Context.Names.Road(projection, r))) : "—";
                var color = team is null ? (Color?)null : Theme.FactionColor(team.OwnerFactionId);
                var row = Row(false, null, color);
                var title = UiKit.Strong(Theme, team is null ? task.TeamId : Context.Names.Faction(team.OwnerFactionId), UiTokens.TextPrimary, UiTokens.SizeSmall);
                row.AddChild(UiKit.Column(S(4), UiKit.Row(S(8), UiIcons.View(IconGlyph.Team, S(16), color ?? UiTokens.TextMuted), title),
                    Meta(IconGlyph.Dispatch, route)));
                container.AddChild(row);
            }
        }
        return null;
    }

    private Control OwnTask(PlayerProjection projection, TaskView task)
    {
        var status = task.TaskStatus ?? Core.Protocol.TaskStatus.Pending;
        var color = status switch
        {
            Core.Protocol.TaskStatus.Completed => UiTokens.Stable,
            Core.Protocol.TaskStatus.Failed => UiTokens.Critical,
            Core.Protocol.TaskStatus.Cancelled => UiTokens.TextMuted,
            Core.Protocol.TaskStatus.Running => UiTokens.Sodium,
            _ => UiTokens.Verdigris,
        };
        var row = Row(false, () => FocusTeam(task.TeamId), color);
        var column = UiKit.Column(S(6));
        column.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var header = UiKit.Row(S(8), UiKit.Title(Theme, Context.Names.TaskType(task.TaskType ?? TaskType.Transport), UiTokens.SizeSubheading + 1, strong: true));
        header.AddChild(UiKit.Spacer());
        header.AddChild(UiKit.Chip(Theme, Context.Names.TaskStatus(status), color));
        column.AddChild(header);
        var team = projection.Teams.FirstOrDefault(t => t.TeamId == task.TeamId);
        column.AddChild(KeyValue(Text.T("action.dispatch.team"), team is null ? task.TeamId : Context.Names.Faction(team.OwnerFactionId)));
        if (task.Participants is { Count: > 0 } participants)
            column.AddChild(KeyValue(Text.T("tasks.participants"), string.Join("、", participants.Select(p => Context.Names.Principal(projection, p)))));
        if (task.Params is { } parameters && Describe(projection, task.TaskType, parameters) is { Length: > 0 } description)
            column.AddChild(Meta(IconGlyph.Dispatch, description));
        string Timing(PlayerProjection current)
        {
            var depart = task.DepartTick is { } departTick ? Text.Format("tasks.depart", Context.Names.When(current.Clock, departTick)) : Text.T("tasks.depart_pending");
            return task.NominalCompletionTick is { } nominal
                ? $"{depart}  ·  {Text.Format("tasks.nominal", Context.Names.Remaining(nominal, current.Clock.WorldTick))}" : depart;
        }
        var timingText = TimeLabel(UiKit.Mono(Theme, Timing(projection), UiTokens.TextSecondary, UiTokens.SizeMicro), Timing);
        timingText.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        timingText.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        var timingRow = UiKit.Row(S(8), UiIcons.View(IconGlyph.Clock, S(15), UiTokens.TextMuted), timingText);
        if (task.DelayNoticeSent == true) timingRow.AddChild(UiKit.Chip(Theme, Text.T("tasks.delayed"), UiTokens.Strained));
        column.AddChild(timingRow);
        if ((status is Core.Protocol.TaskStatus.Pending or Core.Protocol.TaskStatus.Running) && task.TaskId is { } taskId)
        {
            var cancel = UiKit.Danger(Theme, Text.T("tasks.cancel"), () => Context.Actions.CancelTask(taskId), IconGlyph.Close);
            cancel.CustomMinimumSize = new Vector2(0, S(38));
            cancel.Disabled = !Context.CanAct;
            column.AddChild(Actions(cancel));
        }
        row.AddChild(column);
        return row;
    }

    private string Describe(PlayerProjection projection, TaskType? type, TaskParamsView parameters) => type switch
    {
        TaskType.Transport => $"{Context.Names.Stockpile(projection, parameters.FromStockpileId ?? string.Empty)} → {Context.Names.Stockpile(projection, parameters.ToStockpileId ?? string.Empty)}"
            + (parameters.Cargo is { } cargo ? $"（{Text.T("hud.supply")} {cargo.Supply} · {Text.T("hud.energy")} {cargo.Energy} · {Text.T("hud.medical")} {cargo.Medical}）" : string.Empty),
        TaskType.Escort => Context.Names.Road(projection, parameters.RoadId),
        TaskType.Rescue => $"{parameters.GroupId} → {Context.Names.Node(projection, parameters.ToNodeId)}",
        TaskType.Repair => Text.T("term.kind.repair-relay"),
        TaskType.Scout => Context.Names.Node(projection, parameters.NodeId),
        _ => string.Empty,
    };

    private Control PendingCommand(CommandRecord record)
    {
        var color = record.State == CommandRecordState.Submitting ? UiTokens.Verdigris : UiTokens.Strained;
        var row = Row(false, null, color);
        var key = record.State switch
        {
            CommandRecordState.Submitting => "action.submitted",
            CommandRecordState.Superseded => "reason.branch-switched",
            _ => "action.unconfirmed",
        };
        var icon = record.State == CommandRecordState.Submitting ? IconGlyph.Clock : IconGlyph.Warning;
        var column = UiKit.Column(S(4),
            UiKit.Row(S(8), UiIcons.View(icon, S(16), color), UiKit.Strong(Theme, Text.T(key), UiTokens.TextPrimary, UiTokens.SizeSmall)),
            UiKit.Mono(Theme, $"{record.CommandType} · {record.CommandId}", UiTokens.TextMuted, UiTokens.SizeMicro));
        if (record.State == CommandRecordState.Unconfirmed)
            column.AddChild(Actions(Small(Text.T("action.verify"), () => _ = Context.Session.Commands.VerifyAsync(record.CommandId, CancellationToken.None), icon: IconGlyph.Check)));
        row.AddChild(column);
        return row;
    }

    private void FocusTeam(string teamId)
    {
        Context.Selection.Select(new SelectionTarget(SelectionKind.Team, teamId));
        if (Context.Scene.ActorPosition(new SelectionTarget(SelectionKind.Team, teamId)) is { } position) Context.Camera.FocusOn(position, 60f);
    }

}
