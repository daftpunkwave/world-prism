/**
 * 验证冻结 turn 输入时当事协议的推导：只回放 Agent 截至冻结水位的协议观察，提案建立待处理协议、生效转为生效中、
 * 关闭类观察移出，按协议 ID 升序；不读取协议聚合的实时状态。
 * 依赖记录 SQL 与参数的事务假实现，按水位过滤内联的观察行夹具。
 * 禁止启动 SQLite、计时器或网络资源。
 */
import { describe, expect, it } from "vitest";
import type { Json, StorageRawRow, StorageTransaction, StorageValue } from "@world-prism/contracts";
import { perceivedAgreements } from "../src/turn-input";

const self = "human-independent";
const agrA = "agr-aaaaaaaaaaaa";
const agrB = "agr-bbbbbbbbbbbb";
const agrC = "agr-cccccccccccc";

interface ObservationRow {
  readonly seq: number;
  readonly eventType: string;
  readonly facts: Json;
}

interface QueryRecord {
  readonly sql: string;
  readonly params: readonly StorageValue[];
}

/** 只实现 `all` 的事务假实现：按参数中的水位返回观察行（已按 seq 升序），其余成员一律抛错暴露误用。 */
function recordingTransaction(rows: readonly ObservationRow[]): { readonly tx: StorageTransaction; readonly queries: QueryRecord[] } {
  const queries: QueryRecord[] = [];
  const unused = (): never => {
    throw new Error("agreement derivation must use a single raw query");
  };
  const tx: StorageTransaction = {
    get: unused,
    all: (sql: string, params: readonly StorageValue[] = []): readonly StorageRawRow[] => {
      queries.push({ sql, params });
      const throughSeq = Number(params[2]);
      return rows.filter(({ seq }) => seq <= throughSeq)
        .map(({ eventType, facts }) => ({ event_type: eventType, facts_json: JSON.stringify(facts) }));
    },
    run: unused,
    rows: unused,
    branch: unused,
    savepoint: unused,
  };
  return { tx, queries };
}

const term = {
  kind: "deliver", obligorId: "player-1", resource: "supply", amount: 8,
  fromStockpileId: "sp-commons", toStockpileId: "sp-rubble", byTick: 36,
} satisfies Json;

function proposed(seq: number, agreementId: string, parties: readonly string[] = ["player-1", self]): ObservationRow {
  return {
    seq, eventType: "AgreementProposed",
    facts: { agreementId, version: 1, proposerId: "player-1", parties: [...parties], terms: [term], expiresAtTick: 26, supersedesId: null },
  };
}

function activated(seq: number, agreementId: string): ObservationRow {
  return { seq, eventType: "AgreementActivated", facts: { agreementId, version: 1, parties: ["player-1", self], terms: [term] } };
}

function closed(seq: number, eventType: string, agreementId: string): ObservationRow {
  return { seq, eventType, facts: { agreementId, byId: null } };
}

describe("perceivedAgreements", () => {
  it("提案建立待处理协议，生效观察转为生效中，按协议 ID 升序；查询以冻结水位为上界并按 seq 升序回放", () => {
    const { tx, queries } = recordingTransaction([proposed(1, agrB), proposed(2, agrA), activated(3, agrB)]);
    expect(perceivedAgreements(tx, "br-1", self, 3)).toEqual([
      { agreementId: agrA, proposerId: "player-1", status: "proposed", parties: ["player-1", self], expiresAtTick: 26 },
      { agreementId: agrB, proposerId: "player-1", status: "active", parties: ["player-1", self], expiresAtTick: 26 },
    ]);
    expect(queries).toHaveLength(1);
    expect(queries[0]?.sql).toContain("FROM observations");
    expect(queries[0]?.sql).toContain("observation_seq <= ?");
    expect(queries[0]?.sql).toContain("ORDER BY observation_seq ASC");
    expect(queries[0]?.params).toEqual(["br-1", self, 3]);
  });

  it("生效观察尚未达到冻结水位时仍按待处理展示，不提前读取协议的实时状态", () => {
    const { tx } = recordingTransaction([proposed(1, agrA), activated(5, agrA)]);
    expect(perceivedAgreements(tx, "br-1", self, 4)).toEqual([
      expect.objectContaining({ agreementId: agrA, status: "proposed" }),
    ]);
  });

  it.each(["AgreementRejected", "AgreementExpired", "AgreementSuperseded", "AgreementFulfilled", "AgreementBreached"])(
    "%s 观察把协议移出待办", (eventType) => {
      const { tx } = recordingTransaction([proposed(1, agrA), activated(2, agrA), closed(3, eventType, agrA), proposed(4, agrC)]);
      expect(perceivedAgreements(tx, "br-1", self, 4).map(({ agreementId }) => agreementId)).toEqual([agrC]);
    },
  );

  it("还价产生的新版本取代旧版本：旧协议被替代后移出，新提案进入待办", () => {
    const { tx } = recordingTransaction([
      proposed(1, agrA), closed(2, "AgreementSuperseded", agrA),
      { seq: 3, eventType: "AgreementProposed", facts: {
        agreementId: agrB, version: 2, proposerId: self, parties: ["player-1", self], terms: [term], expiresAtTick: 26, supersedesId: agrA,
      } },
    ]);
    expect(perceivedAgreements(tx, "br-1", self, 3)).toEqual([
      { agreementId: agrB, proposerId: self, status: "proposed", parties: ["player-1", self], expiresAtTick: 26 },
    ]);
  });

  it("没有观察到提案的协议、自己不是当事人的提案与载荷不合法的观察都不列入", () => {
    const { tx } = recordingTransaction([
      activated(1, agrA),
      proposed(2, agrB, ["player-1", "human-earth-alliance"]),
      { seq: 3, eventType: "AgreementProposed", facts: { agreementId: agrC } },
      { seq: 4, eventType: "AgreementActivated", facts: "not-an-object" },
    ]);
    expect(perceivedAgreements(tx, "br-1", self, 4)).toEqual([]);
  });
});
