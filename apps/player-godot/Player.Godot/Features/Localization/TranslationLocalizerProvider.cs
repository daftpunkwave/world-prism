/*
 * 核心职责：外壳层本地化 provider——基于 Godot TranslationServer 的界面文案查表、格式化与服务端原因码提示。
 * 交互契约：界面文案键放在 Assets/ui/locale/ui.csv（键为英文、值为中文）；原因码键为 reason.<code>，缺失时回退服务端安全文案。
 * 约束与禁忌：代码中只出现文案键，禁止硬编码面向玩家的中文；服务端内容（人名、地名、对白）原样显示，不经翻译表。
 */
using System;
using System.Globalization;
using Godot;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Localization;

public sealed class TranslationLocalizerProvider : IClientProvider, ILocalizer
{
    public void Start(ProviderContext context)
    {
        TranslationServer.SetLocale("zh_CN");
        context.Provide<ILocalizer>(this);
    }

    public string T(string key)
    {
        var text = TranslationServer.Translate(key).ToString();
        return string.IsNullOrEmpty(text) ? key : text;
    }

    public string Format(string key, params object[] args)
    {
        try
        {
            return string.Format(CultureInfo.InvariantCulture, T(key), args);
        }
        catch (FormatException)
        {
            return T(key);
        }
    }

    public string Reason(string? reasonCode, string? safeMessage)
    {
        if (reasonCode is null) return safeMessage ?? T("reason.unknown");
        var key = "reason." + reasonCode;
        var text = T(key);
        if (text != key) return text;
        return string.IsNullOrWhiteSpace(safeMessage) ? Format("reason.code", reasonCode) : safeMessage;
    }

    public void Dispose()
    {
    }
}
