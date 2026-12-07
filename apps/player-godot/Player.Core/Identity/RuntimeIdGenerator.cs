/*
 * 核心职责：生成并校验客户端发起的运行时 ID（命令 cmd-、运营操作 op-）。
 * 交互契约：格式为 "<前缀>-<12 位小写 Crockford base32>"；随机源可注入，测试使用确定性序列。
 * 约束与禁忌：ID 只用于标识与幂等，禁止参与排序、随机种子或业务判断。
 */
using System;
using System.Security.Cryptography;
using System.Text.RegularExpressions;

namespace WorldPrism.Player.Core.Identity;

public interface IRuntimeIdSource
{
    string NewCommandId();

    string NewOperationId();
}

public sealed partial class RuntimeIdGenerator : IRuntimeIdSource
{
    public const string CommandPrefix = "cmd";
    public const string OperationPrefix = "op";
    private const string CrockfordAlphabet = "0123456789abcdefghjkmnpqrstvwxyz";
    private const int SuffixLength = 12;
    private readonly Func<int, int> _nextIndex;

    public RuntimeIdGenerator()
        : this(static exclusiveMax => RandomNumberGenerator.GetInt32(exclusiveMax))
    {
    }

    public RuntimeIdGenerator(Func<int, int> nextIndex)
    {
        _nextIndex = nextIndex;
    }

    public string NewCommandId() => Create(CommandPrefix);

    public string NewOperationId() => Create(OperationPrefix);

    public static bool IsValid(string prefix, string id) =>
        id.StartsWith(prefix + "-", StringComparison.Ordinal) && SuffixPattern().IsMatch(id.AsSpan(prefix.Length + 1));

    private string Create(string prefix)
    {
        Span<char> suffix = stackalloc char[SuffixLength];
        for (var index = 0; index < SuffixLength; index++)
            suffix[index] = CrockfordAlphabet[_nextIndex(CrockfordAlphabet.Length)];
        return string.Concat(prefix, "-", suffix);
    }

    [GeneratedRegex("^[0-9abcdefghjkmnpqrstvwxyz]{12}$", RegexOptions.CultureInvariant)]
    private static partial Regex SuffixPattern();
}
