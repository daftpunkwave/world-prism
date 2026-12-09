/**
 * 核心职责：定义玩家运营操作的只读结果核对契约，供丢失响应后的原 operationId 查询。
 * 交互契约：世界与主体由认证会话限定；成功载荷按操作种类严格区分，失败返回已记录的安全错误，未记录返回 404。
 * 约束与禁忌：不提供重发或写操作，不暴露请求哈希、控制台操作、凭据和存储内部字段。
 */
import { z } from "zod";
import { errorCodeSchema } from "./errors";
import { idSchemas } from "./ids";
import { clockViewSchema } from "./projection";

export const playerOperationKindSchema = z.enum(["pause", "resume", "snapshot", "restore", "reset"]);
export type PlayerOperationKind = z.infer<typeof playerOperationKindSchema>;

const success = {
  operationId: idSchemas.op,
  status: z.literal("succeeded"),
  error: z.null(),
};

const branchResult = z.object({ branchId: idSchemas.br, clock: clockViewSchema }).strict();
const successfulReceipt = z.discriminatedUnion("operationKind", [
  z.object({ ...success, operationKind: z.literal("pause"), result: clockViewSchema }).strict(),
  z.object({ ...success, operationKind: z.literal("resume"), result: clockViewSchema }).strict(),
  z.object({ ...success, operationKind: z.literal("snapshot"), result: z.object({
    snapshotId: idSchemas.snap,
    worldTick: z.number().int().nonnegative(),
  }).strict() }).strict(),
  z.object({ ...success, operationKind: z.literal("restore"), result: branchResult }).strict(),
  z.object({ ...success, operationKind: z.literal("reset"), result: z.object({ branchId: idSchemas.br }).strict() }).strict(),
]);

const failedReceipt = z.object({
  operationId: idSchemas.op,
  operationKind: playerOperationKindSchema,
  status: z.literal("failed"),
  result: z.null(),
  error: z.object({
    code: errorCodeSchema,
    retryable: z.boolean(),
    safeMessage: z.string().min(1),
  }).strict(),
}).strict();

export const playerOperationReceiptSchema = z.union([successfulReceipt, failedReceipt]);
export type PlayerOperationReceipt = z.infer<typeof playerOperationReceiptSchema>;
