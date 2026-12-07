/**
 * 核心职责：注册玩家自助的 campaign 时钟暂停/继续、快照创建与列表、恢复与重新开局入口。
 * 交互契约：依赖玩家入口守卫与共享的 campaign 运营路由注册器；路径固定在 /api/v1/campaign。
 * 约束与禁忌：禁止在此重算幂等结果、直接改在线分支或跳过玩家入口裁决。
 */
import { idSchemas, playerOperationReceiptSchema } from "@world-prism/contracts";
import { registerCampaignOperations } from "./campaign-operations";
import { authenticate, requirePlayer, sendHttpError } from "./context";
import type { RouteContext } from "./context";

export function registerOperationsRoutes(context: RouteContext): void {
  registerCampaignOperations(context, {
    prefix: "/api/v1/campaign",
    authorize: (_context, _request, session, reply) => requirePlayer(context, session, reply),
    includeReset: true,
  });
  context.app.get("/api/v1/campaign/operations/:operationId", (request, reply) => {
    const session = authenticate(context, request, reply);
    if (session === null || !requirePlayer(context, session, reply)) return;
    const params = request.params as { readonly operationId: string };
    const parsed = idSchemas.op.safeParse(params.operationId);
    if (!parsed.success) return sendHttpError(reply, "validation", "运营操作 ID 不合法");
    const port = context.options.operationReceipts;
    if (port === undefined) return sendHttpError(reply, "not-ready", "运营结果读取尚未就绪");
    const result = port.read(session.auth.worldId, session.auth.principalId, parsed.data);
    if (result === null) return sendHttpError(reply, "not-found", "运营结果尚未记录");
    return playerOperationReceiptSchema.parse(result);
  });
}
