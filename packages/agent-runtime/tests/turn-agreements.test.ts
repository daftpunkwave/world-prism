/**
 * 验证冻结 turn 输入时当事协议的收窄：只保留 Agent 截至记忆水位已感知过的协议，按协议 ID 升序。
 * 依赖记录 SQL 与参数的事务假实现，按查询参数里的协议 ID 应答已感知集合。
 * 禁止启动 SQLite、计时器或网络资源。
 */
import { describe, expect, it } from "vitest";
import type { StorageRawRow, StorageTransaction, StorageValue } from "@world-prism/contracts";
import { perceivedAgreements, type TurnAgreementView } from "../src/turn-input";

interface QueryRecord {
  readonly sql: string;
  readonly params: readonly StorageValue[];
}

/** 只实现 `all` 的事务假实现：返回参数中属于 `perceived` 的协议 ID，其余成员一律抛错暴露误用。 */
function recordingTransaction(perceived: ReadonlySet<string>): { readonly tx: StorageTransaction; readonly queries: QueryRecord[] } {
  const queries: QueryRecord[] = [];
  const unused = (): never => {
    throw new Error("agreement narrowing must use a single raw query");
  };
  const tx: StorageTransaction = {
    get: unused,
    all: (sql: string, params: readonly StorageValue[] = []): readonly StorageRawRow[] => {
      queries.push({ sql, params });
      return params.slice(3).filter((id): id is string => typeof id === "string" && perceived.has(id))
        .map((id) => ({ agreement_id: id }));
    },
    run: unused,
    rows: unused,
    branch: unused,
    savepoint: unused,
  };
  return { tx, queries };
}

function agreement(agreementId: string, status: TurnAgreementView["status"] = "proposed"): TurnAgreementView {
  return { agreementId, proposerId: "player-1", status, parties: ["player-1", "human-independent"], expiresAtTick: 26 };
}

describe("perceivedAgreements", () => {
  it("只保留已有观察引用过的协议，按协议 ID 升序，查询以记忆水位为上界", () => {
    const { tx, queries } = recordingTransaction(new Set(["agr-b", "agr-a"]));
    const result = perceivedAgreements(tx, "br-1", "human-independent", 12, [
      agreement("agr-c"), agreement("agr-b", "active"), agreement("agr-a"),
    ]);
    expect(result.map(({ agreementId }) => agreementId)).toEqual(["agr-a", "agr-b"]);
    expect(result[1]).toEqual(agreement("agr-b", "active"));
    expect(queries).toHaveLength(1);
    expect(queries[0]?.sql).toContain("FROM observations");
    expect(queries[0]?.sql).toContain("observation_seq <= ?");
    expect(queries[0]?.sql).toContain("$.refs.agreementId");
    expect(queries[0]?.params).toEqual(["br-1", "human-independent", 12, "agr-c", "agr-b", "agr-a"]);
  });

  it("没有候选协议时不查询；候选都未被感知时返回空列表", () => {
    const empty = recordingTransaction(new Set());
    expect(perceivedAgreements(empty.tx, "br-1", "human-independent", 12, [])).toEqual([]);
    expect(empty.queries).toHaveLength(0);
    const unseen = recordingTransaction(new Set());
    expect(perceivedAgreements(unseen.tx, "br-1", "human-independent", 12, [agreement("agr-a")])).toEqual([]);
    expect(unseen.queries).toHaveLength(1);
  });

  it("同一协议重复给出时查询参数去重", () => {
    const { tx, queries } = recordingTransaction(new Set(["agr-a"]));
    perceivedAgreements(tx, "br-1", "human-independent", 3, [agreement("agr-a"), agreement("agr-a")]);
    expect(queries[0]?.params).toEqual(["br-1", "human-independent", 3, "agr-a"]);
  });
});
