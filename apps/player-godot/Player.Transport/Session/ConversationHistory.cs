/*
 * 核心职责：玩家与某个角色会话的分页读取端口。
 * 交互契约：按 agentId、beforeSeq 与 limit（1–100）读取服务端已授权的会话行；失败以错误码返回。
 * 约束与禁忌：只读；调用方须按自己的请求代次丢弃切换角色后的迟到结果。
 */
using System.Threading;
using System.Threading.Tasks;
using WorldPrism.Player.Core.Commands;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Core.Protocol;
using WorldPrism.Player.Transport.Http;

namespace WorldPrism.Player.Transport.Session;

public sealed class ConversationHistory : IConversationHistoryPort
{
    private readonly PlayerApiClient _api;

    public ConversationHistory(PlayerApiClient api)
    {
        _api = api;
    }

    public async Task<OperationOutcome<ConversationPageView>> LoadAsync(string agentId, long? beforeSeq, int limit, CancellationToken cancellationToken)
    {
        var result = await _api.ConversationAsync(agentId, beforeSeq, limit, cancellationToken).ConfigureAwait(false);
        if (result.Value is { } page) return OperationOutcome<ConversationPageView>.Success(page);
        if (result.Error is { } error) return OperationOutcome<ConversationPageView>.Failure(error.Code, error.SafeMessage, error.Retryable);
        return OperationOutcome<ConversationPageView>.Failure("server-unavailable", null, true);
    }
}
