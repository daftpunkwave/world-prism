/*
 * 核心职责：验证程序入口——按 --suite contract|architecture|transport|live|live-workflow 运行对应用例集，打印逐条结果并以退出码报告。
 * 交互契约：contract 与 architecture 不需要服务端；live 需要已启动的隔离回环服务端，玩家令牌只从环境变量 WP_PLAYER_TOKEN 读取。
 *          全部通过返回 0；任一失败返回 1；参数错误返回 2。
 * 约束与禁忌：不打印令牌、票据或会话标识；用例之间互不依赖。
 */
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using WorldPrism.Player.Verification.Suites;

namespace WorldPrism.Player.Verification;

public static class Program
{
    public static async Task<int> Main(string[] args)
    {
        var suiteIndex = Array.IndexOf(args, "--suite");
        var suite = suiteIndex >= 0 && suiteIndex + 1 < args.Length ? args[suiteIndex + 1] : null;
        IReadOnlyList<VerificationCase>? cases = suite switch
        {
            "contract" => ContractSuite.Cases(),
            "architecture" => ArchitectureSuite.Cases(),
            "transport" => TransportSuite.Cases(),
            "live" => LiveSuite.Cases(),
            "live-workflow" => LiveWorkflowSuite.Cases(),
            _ => null,
        };
        if (cases is null)
        {
            Console.Error.WriteLine("usage: Player.Verification --suite contract|architecture|transport|live|live-workflow");
            return 2;
        }

        var failures = 0;
        foreach (var testCase in cases)
        {
            try
            {
                await testCase.Run();
                Console.WriteLine($"PASS {testCase.Name}");
            }
            catch (Exception error)
            {
                failures++;
                Console.WriteLine($"FAIL {testCase.Name}: {error.GetType().Name}: {error.Message}");
            }
        }
        Console.WriteLine($"{suite}: {cases.Count - failures}/{cases.Count} passed");
        return failures == 0 ? 0 : 1;
    }
}

public sealed record VerificationCase(string Name, Func<Task> Run)
{
    public static VerificationCase Sync(string name, Action run) => new(name, () =>
    {
        run();
        return Task.CompletedTask;
    });
}

public static class Assert
{
    public static void True(bool condition, string message)
    {
        if (!condition) throw new VerificationFailure(message);
    }

    public static void Equal<T>(T expected, T actual, string what)
    {
        if (!EqualityComparer<T>.Default.Equals(expected, actual)) throw new VerificationFailure($"{what}: expected {expected}, got {actual}");
    }

    public static TException Throws<TException>(Action action, string what) where TException : Exception
    {
        try
        {
            action();
        }
        catch (TException error)
        {
            return error;
        }
        catch (Exception other)
        {
            throw new VerificationFailure($"{what}: expected {typeof(TException).Name}, got {other.GetType().Name}");
        }
        throw new VerificationFailure($"{what}: expected {typeof(TException).Name}, nothing thrown");
    }

    public static void Sequence<T>(IEnumerable<T> expected, IEnumerable<T> actual, string what)
    {
        if (!expected.SequenceEqual(actual)) throw new VerificationFailure($"{what}: [{string.Join(",", actual)}] != [{string.Join(",", expected)}]");
    }
}

public sealed class VerificationFailure(string message) : Exception(message);
