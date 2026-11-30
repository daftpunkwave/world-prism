/**
 * 运营操作的幂等执行：暂停/继续、受控单步、快照、恢复与重开按 operationId 复用首次结果，冲突或失败记录同键。
 * 依赖运营幂等日志、基础操作、存档 InTransaction 方法与生命周期的事务内时钟控制；不重算业务结果。
 * 禁止在业务写入之外单独提交成功结果，或让不可重试失败与已提交成功结果被后续重试覆盖。
 */
/* eslint-disable no-unused-vars, @typescript-eslint/no-unused-vars -- 接口与回调类型签名中的参数名用于表达调用契约。 */
import { DomainError, canonicalJson, type ClockView, type StoragePort } from "@world-prism/contracts";
import { clockView } from "./clock-view";
import { switchLiveBranch, type LiveRunState } from "./live-state";
import type {
  IdempotentOperationsDriver,
  OperationRequest,
  RestoreInput,
  ServerRuntime,
  SnapshotInput,
} from "./module-catalog";
import type { ClockControlMode, ClockControlSteps } from "./lifecycle";
import type { OperationJournal, OperationKey } from "./operation-journal";
import {
  decodeBranchClockOutcome,
  decodeClockOutcome,
  decodeSnapshotOutcome,
  toJsonResult,
} from "./operation-journal";
import { readOnlineEntry } from "./online-entry";
import type { OperationsPrimitives } from "./operations-primitives";

export interface IdempotentOperationsInput {
  readonly storage: StoragePort;
  readonly runtime: ServerRuntime;
  readonly active: LiveRunState;
  readonly journal: OperationJournal;
  readonly primitives: OperationsPrimitives;
  /**
   * 事务内时钟控制：先完成入口检查与 worker 恢复，再在同一存储事务内查已提交结果、执行时钟转移并写入结果。
   * step 时 ticks 为本步推进的 tick 数。
   */
  readonly controlInTransaction: <T>(
    mode: ClockControlMode,
    expectedRunVersion: number,
    ticks: number | undefined,
    steps: ClockControlSteps<T>,
  ) => T;
}

/** 构造幂等执行入口；每个操作先查首次结果，再在业务事务内写入首次记录。 */
export function createIdempotentOperations(input: IdempotentOperationsInput): IdempotentOperationsDriver {
  const { storage, runtime, active, journal, primitives, controlInTransaction } = input;
  const save = runtime.save;

  /**
   * 时钟控制的幂等执行（暂停/继续/单步）：时钟变更与首次结果在同一存储事务提交，
   * 提交前进程退出时二者都不落库，原请求可以按原版本重试；提交后重试返回首次结果。
   * 事务内再查一次已提交结果，并发的同键请求只会有一个执行时钟转移。
   */
  const controlOperation = (
    kind: "pause" | "resume" | "step",
    expectedRunVersion: number,
    operation: OperationRequest,
    ticks?: number,
  ): ClockView => {
    const key: OperationKey = primitives.operationKeyFor(kind, operation.principalId, operation.operationId, {
      expectedRunVersion,
      ...(ticks === undefined ? {} : { ticks }),
    });
    const replayed = journal.replay(key, decodeClockOutcome);
    if (replayed !== null) {
      return replayed;
    }
    const mode: ClockControlMode = kind === "resume" ? "start" : kind;
    try {
      return controlInTransaction(mode, expectedRunVersion, kind === "step" ? ticks ?? 0 : undefined, {
        replay: (tx) => {
          const stored = journal.read(tx, key);
          return stored === null ? null : journal.materialize(stored, decodeClockOutcome);
        },
        commit: (tx, clock) => {
          const result = toJsonResult(clock);
          try {
            journal.recordSuccess(tx, key, result);
          } catch (error) {
            // 结果持久化失败会回滚整个时钟事务，允许原请求重试；领域拒绝与序列化错误不改分类。
            // 回滚本身失败时，存储会以连接不可用的领域错误替换本错误。
            if (error instanceof DomainError) throw error;
            throw new DomainError("plugin-failed", "Failed to persist clock operation result.", {
              retryable: true, cause: error,
            });
          }
          return clock;
        },
      });
    } catch (error) {
      journal.recordFailure(key, error);
      throw error;
    }
  };

  /** 快照的幂等执行：首次结果与冻结分支、快照行在同一事务提交。 */
  const snapshotOperation = (
    operation: OperationRequest,
    snapshotInput: SnapshotInput,
  ): { readonly snapshotId: string; readonly worldTick: number } => {
    const key = primitives.operationKeyFor("snapshot", operation.principalId, operation.operationId, {
      label: snapshotInput.label,
    });
    const replayed = journal.replay(key, decodeSnapshotOutcome);
    if (replayed !== null) {
      return replayed;
    }
    try {
      primitives.prepareSnapshot();
      return storage.transact((tx) => {
        const stored = journal.read(tx, key);
        if (stored !== null) {
          return journal.materialize(stored, decodeSnapshotOutcome);
        }
        const created = save.createSnapshotInTransaction(tx, {
          sourceBranchId: active.branchId,
          label: snapshotInput.label,
          createdBy: snapshotInput.createdBy,
        });
        const outcome = { snapshotId: created.snapshotId, worldTick: created.worldTick };
        journal.recordSuccess(tx, key, toJsonResult(outcome));
        return outcome;
      });
    } catch (error) {
      journal.recordFailure(key, error);
      throw error;
    }
  };

  /** 恢复的幂等执行：首次结果、后继分支/run 与别名切换在同一事务提交。 */
  const restoreOperation = (
    operation: OperationRequest,
    restoreInput: RestoreInput,
  ): { readonly branchId: string; readonly clock: ClockView; readonly applied?: boolean } => {
    const key = primitives.operationKeyFor("restore", operation.principalId, operation.operationId, {
      snapshotId: restoreInput.snapshotId,
      ...(restoreInput.runId === undefined ? {} : { runId: restoreInput.runId }),
    });
    const replayed = journal.replay(key, decodeBranchClockOutcome);
    if (replayed !== null) {
      // 重放不切换分支：返回首次结果供调用方读取，同时标记本次没有应用切换。
      return { ...replayed, applied: false };
    }
    try {
      const committed = storage.transact((tx) => {
        const stored = journal.read(tx, key);
        if (stored !== null) {
          return { outcome: journal.materialize(stored, decodeBranchClockOutcome), applied: false as const };
        }
        const inspection = save.inspectRestoreInTransaction(tx, restoreInput.snapshotId);
        primitives.validateRestoreSource(inspection);
        const restored = save.restoreSnapshotInTransaction(tx, {
          snapshotId: restoreInput.snapshotId,
          createdBy: restoreInput.createdBy,
          ...(restoreInput.runId === undefined ? {} : { runId: restoreInput.runId }),
          expected: {
            sourceRunId: inspection.sourceRun.runId,
            canonicalRunSpec: canonicalJson(inspection.sourceRun.runSpec),
            manifestHash: inspection.sourceRun.manifestHash,
            worldSeq: inspection.worldSeq,
            worldTick: inspection.worldTick,
          },
        });
        primitives.activateRestoredRoster(tx, restored.branchId);
        const outcome = {
          branchId: restored.branchId,
          clock: clockView(runtime.clock.readInTransaction(tx, restored.branchId)),
        };
        journal.recordSuccess(tx, key, toJsonResult(outcome));
        return { outcome, applied: true as const, worldId: restored.worldId };
      });
      if (committed.applied) {
        switchLiveBranch(active, committed.outcome.branchId, committed.worldId);
      }
      return { ...committed.outcome, applied: committed.applied };
    } catch (error) {
      journal.recordFailure(key, error);
      throw error;
    }
  };

  /** 重开的幂等执行：重开前的快照与分支切换同事务，结果同事务写入。 */
  const resetOperation = (operation: OperationRequest): {
    readonly branchId: string;
    readonly clock: ClockView;
    readonly applied?: boolean;
  } => {
    const key = primitives.operationKeyFor("reset", operation.principalId, operation.operationId, {});
    const replayed = journal.replay(key, decodeBranchClockOutcome);
    if (replayed !== null) {
      // 重放不切换分支：返回首次结果供调用方读取，同时标记本次没有应用切换。
      return { ...replayed, applied: false };
    }
    try {
      const online = storage.transact(readOnlineEntry);
      if (online === null) {
        throw new DomainError("invalid-state", "没有 world_aliases('online')，拒绝重开");
      }
      if (online.branchId !== active.branchId) {
        throw new DomainError(
          "invalid-state",
          `在线别名指向 ${online.branchId}，与宿主分支 ${active.branchId} 不一致；拒绝重开`,
        );
      }
      primitives.prepareSnapshot();
      const committed = storage.transact((tx) => {
        const stored = journal.read(tx, key);
        if (stored !== null) {
          return { outcome: journal.materialize(stored, decodeBranchClockOutcome), applied: false as const };
        }
        const outcome = primitives.resetInTransaction(tx, operation.principalId);
        journal.recordSuccess(tx, key, toJsonResult(outcome));
        return { outcome, applied: true as const };
      });
      if (committed.applied) {
        switchLiveBranch(active, committed.outcome.branchId);
      }
      return { ...committed.outcome, applied: committed.applied };
    } catch (error) {
      journal.recordFailure(key, error);
      throw error;
    }
  };

  return {
    pause: (operation, expected) => controlOperation("pause", expected, operation),
    resume: (operation, expected) => controlOperation("resume", expected, operation),
    step: (operation, expected, ticks) => controlOperation("step", expected, operation, ticks),
    snapshot: (operation, snapshotInput) => snapshotOperation(operation, snapshotInput),
    restore: (operation, restoreInput) => restoreOperation(operation, restoreInput),
    reset: (operation) => resetOperation(operation),
  };
}
