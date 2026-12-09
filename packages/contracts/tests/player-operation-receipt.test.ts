/**
 * 核心职责：验证玩家运营结果的状态、操作种类和严格载荷边界。
 * 交互契约：成功按种类携带结果，已记录失败只携带安全错误；未知操作与内部字段一律拒绝。
 * 约束与禁忌：只校验公开 schema，不伪造存储结果或网络处理成功。
 */
import { describe, expect, it } from "vitest";
import { playerOperationReceiptSchema } from "../src/api-player-operations";

const operationId = "op-000000000001";
const clock = { worldTick: 0, day: 1, hour: 0, mode: "paused", runVersion: 1 };

function receipt(operationKind: string, result: unknown) {
  return { operationId, operationKind, status: "succeeded", result, error: null };
}

describe("玩家运营回执", () => {
  it.each([
    ["pause", clock],
    ["resume", clock],
    ["snapshot", { snapshotId: "snap-000000000001", worldTick: 0 }],
    ["restore", { branchId: "br-000000000001", clock }],
    ["reset", { branchId: "br-000000000001" }],
  ])("成功 %s 必须使用自身载荷", (kind, result) => {
    expect(playerOperationReceiptSchema.parse(receipt(String(kind), result))).toEqual(receipt(String(kind), result));
  });

  it("失败结果显式保留可重试性，但不携带成功载荷", () => {
    const failed = { operationId, operationKind: "snapshot", status: "failed", result: null,
      error: { code: "plugin-failed", retryable: true, safeMessage: "尚未提交" } };
    expect(playerOperationReceiptSchema.parse(failed)).toEqual(failed);
    expect(playerOperationReceiptSchema.safeParse({ ...failed, result: { snapshotId: "snap-000000000001", worldTick: 0 } }).success).toBe(false);
  });

  it("拒绝控制台操作、错配成功载荷与未知内部字段", () => {
    expect(playerOperationReceiptSchema.safeParse(receipt("step", clock)).success).toBe(false);
    expect(playerOperationReceiptSchema.safeParse(receipt("snapshot", clock)).success).toBe(false);
    expect(playerOperationReceiptSchema.safeParse({ ...receipt("pause", clock), requestHash: "private" }).success).toBe(false);
    expect(playerOperationReceiptSchema.safeParse({ ...receipt("pause", clock), error: { code: "validation" } }).success).toBe(false);
  });
});
