/*
 * 核心职责：Smoke 运行期的引擎错误收集器：经 OS.AddLogger 接收引擎错误流，记下引擎错误、脚本错误（含 C# 回调里未处理的异常）
 *          与着色器编译错误，供 Smoke 结束时判定失败——Godot 在这些错误之后照常运行并以 0 退出，只看退出码会漏掉。
 * 交互契约：Smoke._Ready 创建并注册、Finish 时读取 Snapshot 并注销；警告不计入；同一条错误（来源文件、行与内容相同）只记一次，
 *          最多保留 Limit 条，Total 为去重后的总条数。
 * 约束与禁忌：引擎可能从其他线程回调，记录要加锁；回调里不得再打印或推送错误（会递归），只存字符串。
 */
using System.Collections.Generic;
using Godot;

namespace WorldPrism.Player.Godot.Verification;

public sealed partial class SmokeLog : Logger
{
    private const int Limit = 40;
    private readonly object _gate = new();
    private readonly List<string> _errors = [];
    private readonly HashSet<string> _seen = [];

    public int Total
    {
        get
        {
            lock (_gate) return _seen.Count;
        }
    }

    public override void _LogError(string function, string file, int line, string code, string rationale, bool editorNotify, int errorType,
        global::Godot.Collections.Array<ScriptBacktrace> scriptBacktraces)
    {
        if (errorType == (int)ErrorType.Warning) return;
        var kind = errorType switch { (int)ErrorType.Script => "script", (int)ErrorType.Shader => "shader", _ => "engine" };
        var message = string.IsNullOrEmpty(rationale) ? code : rationale;
        var entry = $"{kind}: {message} ({file}:{line} {function})";
        lock (_gate)
        {
            if (_seen.Add(entry) && _errors.Count < Limit) _errors.Add(entry);
        }
    }

    public IReadOnlyList<string> Snapshot()
    {
        lock (_gate) return _errors.ToArray();
    }
}
