/*
 * 核心职责：架构用例集——核对工程引用白名单、程序集实际引用、Godot 功能模块不直接依赖传输层、源码文件头三要素、
 *          provider 登记表无重复能力，以及 SDK、RID 与锁定还原等工具链固定项；三维贴图的导入设置（显存压缩 + 多级纹理）；
 *          单文件不超过 500 行（C# 源码、着色器与 ArtSource 生成脚本）。
 * 交互契约：从输出目录向上定位客户端工程根（含 global.json）；读取 .csproj、源码与已编译程序集，不运行游戏。
 * 约束与禁忌：只读检查；失败信息指明具体文件与违规项。
 */
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Xml.Linq;

namespace WorldPrism.Player.Verification.Suites;

public static partial class ArchitectureSuite
{
    private static readonly Dictionary<string, string[]> AllowedProjectReferences = new()
    {
        ["Player.Core"] = [],
        ["Player.Transport"] = ["Player.Core"],
        ["Player.Godot"] = ["Player.Core", "Player.Transport"],
        ["Player.Verification"] = ["Player.Core", "Player.Transport"],
    };

    public static IReadOnlyList<VerificationCase> Cases() =>
    [
        VerificationCase.Sync("project references follow the whitelist", ProjectReferences),
        VerificationCase.Sync("no third-party package references", PackageReferences),
        VerificationCase.Sync("compiled assemblies reference only allowed assemblies", CompiledReferences),
        VerificationCase.Sync("Godot features do not use the transport layer", FeatureIsolation),
        VerificationCase.Sync("features do not reach into other feature implementations", CrossFeatureImports),
        VerificationCase.Sync("source files carry the three-part header", SourceHeaders),
        VerificationCase.Sync("no leftover debug output or TODO markers", NoLeftovers),
        VerificationCase.Sync("provider catalog has unique capabilities per layer", CatalogUniqueness),
        VerificationCase.Sync("toolchain is pinned (SDK, RID, locked restore)", ToolchainPins),
        VerificationCase.Sync("asset licenses are recorded for third-party content", AssetLicenses),
        VerificationCase.Sync("3D textures import VRAM-compressed with mipmaps", TextureImports),
        VerificationCase.Sync("source files stay within 500 lines", FileLength),
    ];

    private static string Root()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null && !File.Exists(Path.Combine(directory.FullName, "global.json"))) directory = directory.Parent;
        return directory?.FullName ?? throw new VerificationFailure("client root with global.json not found");
    }

    private static IEnumerable<string> Sources(string project) =>
        Directory.EnumerateFiles(Path.Combine(Root(), project), "*.cs", SearchOption.AllDirectories)
            .Where(f => !f.Contains($"{Path.DirectorySeparatorChar}obj{Path.DirectorySeparatorChar}") && !f.Contains($"{Path.DirectorySeparatorChar}bin{Path.DirectorySeparatorChar}")
                        && !f.Contains($"{Path.DirectorySeparatorChar}.godot{Path.DirectorySeparatorChar}"));

    private static void ProjectReferences()
    {
        foreach (var (project, allowed) in AllowedProjectReferences)
        {
            var document = XDocument.Load(Path.Combine(Root(), project, project + ".csproj"));
            var references = document.Descendants("ProjectReference").Select(r => Path.GetFileNameWithoutExtension(r.Attribute("Include")!.Value)).ToList();
            var illegal = references.Except(allowed).ToList();
            Assert.True(illegal.Count == 0, $"{project} references {string.Join(",", illegal)}");
        }
    }

    private static void PackageReferences()
    {
        foreach (var project in AllowedProjectReferences.Keys)
        {
            var document = XDocument.Load(Path.Combine(Root(), project, project + ".csproj"));
            var packages = document.Descendants("PackageReference").Select(p => p.Attribute("Include")!.Value).ToList();
            Assert.True(packages.Count == 0, $"{project} declares packages {string.Join(",", packages)}");
        }
    }

    private static void CompiledReferences()
    {
        var core = typeof(WorldPrism.Player.Core.Protocol.WireJson).Assembly;
        var transport = typeof(WorldPrism.Player.Transport.Http.PlayerApiClient).Assembly;
        Assert.True(!References(core).Any(n => n.StartsWith("Player.", StringComparison.Ordinal) || n.StartsWith("Godot", StringComparison.Ordinal)), "Player.Core references no player or Godot assembly");
        var transportPlayer = References(transport).Where(n => n.StartsWith("Player.", StringComparison.Ordinal) || n.StartsWith("Godot", StringComparison.Ordinal)).ToList();
        Assert.Sequence(["Player.Core"], transportPlayer, "Player.Transport references");
        var godotDll = Path.Combine(Root(), "Player.Godot", ".godot", "mono", "temp", "bin", "Debug", "Player.Godot.dll");
        if (File.Exists(godotDll))
        {
            var names = MetadataReferences(godotDll);
            var unexpected = names.Where(n => !(n.StartsWith("System", StringComparison.Ordinal) || n is "netstandard" or "GodotSharp" or "Player.Core" or "Player.Transport"
                                                || n.StartsWith("Microsoft.", StringComparison.Ordinal))).ToList();
            Assert.True(unexpected.Count == 0, "Player.Godot references " + string.Join(",", unexpected));
        }
    }

    private static IEnumerable<string> References(Assembly assembly) => assembly.GetReferencedAssemblies().Select(a => a.Name ?? string.Empty);

    private static IReadOnlyList<string> MetadataReferences(string path)
    {
        using var stream = File.OpenRead(path);
        using var reader = new System.Reflection.PortableExecutable.PEReader(stream);
        var metadata = System.Reflection.Metadata.PEReaderExtensions.GetMetadataReader(reader);
        return metadata.AssemblyReferences.Select(h => metadata.GetString(metadata.GetAssemblyReference(h).Name)).ToList();
    }

    private static void FeatureIsolation()
    {
        var violations = Sources(Path.Combine("Player.Godot", "Features"))
            .Where(f => File.ReadAllText(f).Contains("WorldPrism.Player.Transport.Http", StringComparison.Ordinal)
                        || File.ReadAllText(f).Contains("WorldPrism.Player.Transport.Session", StringComparison.Ordinal)
                        || File.ReadAllText(f).Contains("WorldPrism.Player.Transport.Streams", StringComparison.Ordinal))
            .Select(f => Path.GetRelativePath(Root(), f)).ToList();
        Assert.True(violations.Count == 0, "features import transport: " + string.Join(", ", violations));
        var hostWiring = Sources(Path.Combine("Player.Godot", "Host")).Where(f => File.ReadAllText(f).Contains("WorldPrism.Player.Transport", StringComparison.Ordinal))
            .Select(f => Path.GetFileName(f)).OrderBy(f => f).ToList();
        Assert.True(hostWiring.All(f => f is "LiveSessionProvider.cs" or "ReplaySessionProvider.cs" or "PlayerHost.cs"), "transport used outside composition wiring: " + string.Join(",", hostWiring));
    }

    /// <summary>功能模块之间只能经 Host.Contracts 与 Features.Shared 交互，不得引用其他功能目录的命名空间。</summary>
    private static void CrossFeatureImports()
    {
        var featuresRoot = Path.Combine(Root(), "Player.Godot", "Features");
        var violations = new List<string>();
        foreach (var file in Sources(Path.Combine("Player.Godot", "Features")))
        {
            var feature = Path.GetRelativePath(featuresRoot, file).Split(Path.DirectorySeparatorChar)[0];
            if (feature == "Shared") continue;
            foreach (Match match in FeatureUsing().Matches(File.ReadAllText(file)))
            {
                var target = match.Groups[1].Value;
                if (target != feature && target != "Shared") violations.Add($"{Path.GetRelativePath(Root(), file)} -> {target}");
            }
        }
        Assert.True(violations.Count == 0, "cross-feature imports: " + string.Join("; ", violations));
    }

    private static void SourceHeaders()
    {
        var missing = new List<string>();
        foreach (var project in AllowedProjectReferences.Keys)
        {
            foreach (var file in Sources(project))
            {
                var head = string.Join("\n", File.ReadLines(file).Take(12));
                if (!(head.Contains("核心职责") && head.Contains("交互契约") && head.Contains("约束与禁忌"))) missing.Add(Path.GetRelativePath(Root(), file));
            }
        }
        Assert.True(missing.Count == 0, "headers missing in: " + string.Join(", ", missing));
    }

    private static void NoLeftovers()
    {
        // 验证程序以控制台输出报告结果，不参与此项检查。
        var offenders = AllowedProjectReferences.Keys.Where(p => p != "Player.Verification").SelectMany(Sources)
            .Where(f => LeftoverPattern().IsMatch(File.ReadAllText(f)))
            .Select(f => Path.GetRelativePath(Root(), f)).ToList();
        Assert.True(offenders.Count == 0, "leftover markers in: " + string.Join(", ", offenders));
    }

    private static void CatalogUniqueness()
    {
        var catalog = File.ReadAllText(Path.Combine(Root(), "Player.Godot", "Host", "Composition", "ProviderCatalog.cs"));
        foreach (var layer in new[] { "ShellLayer", "SessionLayer" })
        {
            var start = catalog.IndexOf("IReadOnlyList<ProviderDescriptor> " + layer, StringComparison.Ordinal);
            var end = catalog.IndexOf("    ];", start, StringComparison.Ordinal);
            var block = catalog[start..end];
            var capabilities = DescribeCapability().Matches(block).Select(m => m.Groups[1].Value).ToList();
            // 会话层的会话 provider 以条件表达式二选一（实时 / 回放），两处声明属于互斥分支，只计一次。
            var alternatives = AlternativeSession().Matches(block).Count;
            if (alternatives == 2) capabilities.Remove("Session");
            var duplicates = capabilities.GroupBy(c => c).Where(g => g.Count() > 1).Select(g => g.Key).ToList();
            Assert.True(duplicates.Count == 0, $"{layer} duplicates {string.Join(",", duplicates)}");
        }
    }

    private static void ToolchainPins()
    {
        using var global = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root(), "global.json")));
        var sdk = global.RootElement.GetProperty("sdk");
        Assert.Equal("disable", sdk.GetProperty("rollForward").GetString(), "rollForward");
        Assert.Equal(false, sdk.GetProperty("allowPrerelease").GetBoolean(), "allowPrerelease");
        var props = File.ReadAllText(Path.Combine(Root(), "Directory.Build.props"));
        Assert.True(props.Contains("<RuntimeIdentifier>win-x64</RuntimeIdentifier>") && props.Contains("<RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>")
                    && props.Contains("RestoreLockedMode"), "Directory.Build.props pins RID and locked restore");
        Assert.True(props.Contains("<RestorePackagesPath>$(MSBuildThisFileDirectory)artifacts/nuget-packages</RestorePackagesPath>"),
                    "package cache is isolated from editor-injected global packages");
        foreach (var project in AllowedProjectReferences.Keys)
            Assert.True(File.Exists(Path.Combine(Root(), project, "packages.lock.json")), project + " has packages.lock.json");
        var godot = XDocument.Load(Path.Combine(Root(), "Player.Godot", "Player.Godot.csproj"));
        Assert.Equal("Godot.NET.Sdk/4.7.2", godot.Root!.Attribute("Sdk")!.Value, "Godot SDK pin");
        Assert.True(godot.Descendants("TargetFramework").All(t => t.Value == "net11.0"), "net11.0 target");
    }

    private static void AssetLicenses()
    {
        var assets = Path.Combine(Root(), "Player.Godot", "Assets");
        using var textures = JsonDocument.Parse(File.ReadAllText(Path.Combine(assets, "materials", "textures", "textures.license.json")));
        Assert.True(textures.RootElement.GetProperty("textures").EnumerateArray().All(t => t.GetProperty("license").GetString() == "CC0 1.0 Universal"), "textures are CC0");
        using var props = JsonDocument.Parse(File.ReadAllText(Path.Combine(assets, "props", "props.license.json")));
        Assert.True(props.RootElement.GetProperty("assets").EnumerateArray().All(a => a.GetProperty("license").GetString() is "CC0 1.0 Universal" or "original work"), "props are CC0 or original");
        foreach (var font in new[] { "OFL-NotoSansSC.txt", "OFL-NotoSerifSC.txt", "OFL-JetBrainsMono.txt" })
            Assert.True(File.Exists(Path.Combine(assets, "ui", "fonts", font)), "font license " + font);
    }

    /// <summary>界面图（ui/）与地表分区数据图（surface-map*.png，着色器按精确掩码读取）之外的贴图都要显存压缩并生成多级纹理，
    /// 否则远处闪烁且多占显存；法线贴图（_nor_ / _N_）还要开 normal_map。</summary>
    private static void TextureImports()
    {
        var assets = Path.Combine(Root(), "Player.Godot", "Assets");
        var offenders = new List<string>();
        foreach (var file in Directory.EnumerateFiles(assets, "*.import", SearchOption.AllDirectories))
        {
            var name = Path.GetFileName(file);
            if (!(name.EndsWith(".png.import", StringComparison.Ordinal) || name.EndsWith(".jpg.import", StringComparison.Ordinal))) continue;
            var relative = Path.GetRelativePath(assets, file).Replace('\\', '/');
            if (relative.StartsWith("ui/", StringComparison.Ordinal) || name.StartsWith("surface-map", StringComparison.Ordinal)) continue;
            var text = File.ReadAllText(file);
            if (!text.Contains("importer=\"texture\"", StringComparison.Ordinal)) continue;
            var normal = name.Contains("_nor_", StringComparison.Ordinal) || name.Contains("_N_", StringComparison.Ordinal);
            if (!text.Contains("\ncompress/mode=2", StringComparison.Ordinal) || !text.Contains("\nmipmaps/generate=true", StringComparison.Ordinal)
                || (normal && !text.Contains("\ncompress/normal_map=1", StringComparison.Ordinal)))
                offenders.Add(relative);
        }
        Assert.True(offenders.Count == 0, $"{offenders.Count} textures not VRAM-compressed with mipmaps: {string.Join(", ", offenders.Take(5))}");
    }

    /// <summary>单文件不超过 500 行：超了就按职责拆成 partial 文件或子模块（验证场景、HUD 与建模脚本同样适用）。</summary>
    private static void FileLength()
    {
        const int limit = 500;
        var separator = Path.DirectorySeparatorChar;
        var files = AllowedProjectReferences.Keys.SelectMany(Sources)
            .Concat(Directory.EnumerateFiles(Path.Combine(Root(), "Player.Godot", "Assets"), "*.gdshader", SearchOption.AllDirectories))
            .Concat(Directory.EnumerateFiles(Path.Combine(Root(), "ArtSource"), "*.py", SearchOption.AllDirectories)
                .Where(f => !f.Contains($"{separator}work{separator}", StringComparison.Ordinal)));
        var offenders = files.Select(f => (Name: f, Count: File.ReadLines(f).Count())).Where(x => x.Count > limit)
            .Select(x => $"{Path.GetRelativePath(Root(), x.Name)} ({x.Count})").ToList();
        Assert.True(offenders.Count == 0, $"files over {limit} lines: " + string.Join(", ", offenders));
    }

    [GeneratedRegex(@"using\s+WorldPrism\.Player\.Godot\.Features\.(\w+)")]
    private static partial Regex FeatureUsing();

    [GeneratedRegex(@"Console\.WriteLine|Debug\.WriteLine|\bTODO\b|\bFIXME\b|login-trace")]
    private static partial Regex LeftoverPattern();

    [GeneratedRegex(@"Describe\((\w+),")]
    private static partial Regex DescribeCapability();

    [GeneratedRegex(@"Describe\(Session, ""player\.session\.(live|replay)""")]
    private static partial Regex AlternativeSession();
}
