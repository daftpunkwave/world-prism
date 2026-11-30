/**
 * 验证冻结视图中的当事协议进入决策请求与对白素材的方式：待处理与生效中协议在「事务」段的行格式，
 * 以及协议作为对白涉及对象时以当事人为披露范围。
 * 依赖真实内容包与 agent-runtime 的材料构造函数；冻结输入只构造这些函数读取的字段。
 * 禁止启动宿主、访问存储或调用模型。
 */
import { describe, expect, it } from "vitest";
import type { MemoryBundle, ResolvedAgentProfile } from "@world-prism/contracts";
import { loadContentPack } from "@world-prism/experiment";
import { filterDisclosableFacts } from "../src/disclosure";
import { decisionContext } from "../src/model-turn-materials";
import { speechInput } from "../src/turn-materials";
import type { FrozenTurnInput, TurnAgreementView } from "../src/turn-input";

const content = loadContentPack("content", "earth-2964-v1");
const self = "human-independent";

const pending: TurnAgreementView = {
  agreementId: "agr-pendingpendi", proposerId: "player-1", status: "proposed", parties: ["player-1", self], expiresAtTick: 26,
};
const active: TurnAgreementView = {
  agreementId: "agr-activeactive", proposerId: self, status: "active", parties: [self, "player-1"], expiresAtTick: 40,
};

function frozenWith(agreements: readonly TurnAgreementView[]): FrozenTurnInput {
  return {
    scope: { worldId: "wld-000000000001", branchId: "br-000000000001", agentId: self },
    frontier: {
      worldSeq: 10, worldTick: 8, observationSeq: 4, perceptionRevision: 1, memoryRevision: 1,
      conversationCursor: null, knowledgeGrantRevision: 0,
    },
    observations: [], triggerObservations: [],
    world: {
      nodeId: null, injured: false, delegations: [], taskInvitations: [], agreements: [...agreements],
      principalFactions: new Map([["player-1", "human-neutral"], [self, self], ["human-earth-alliance", "human-earth-alliance"]]),
      knowledge: new Map(),
    },
    degraded: null,
  } as unknown as FrozenTurnInput;
}

const profile = {
  profileId: "agent-strategic-default",
  budgets: { maxToolCallsPerRound: 3, reserveOutputTokens: { decision: 1500, speech: 400 } },
  speech: { maxChars: 80 },
  slots: { context: { module: "agent.context.ordered-blocks", config: {
    historyTurns: 0,
    decision: { maxInputTokens: 8000, safetyTokens: 300, toolLoopReserveTokens: 1600, segmentBudgets: {} },
    speech: { maxInputTokens: 2500, safetyTokens: 200, segmentBudgets: {} },
  } } },
} as unknown as ResolvedAgentProfile;

const memory = { items: [], revision: 1 } as unknown as MemoryBundle;
const turn = { runId: "run-000000000001", profileHash: "hash", auth: { turnId: "turn-000000000001" } } as never;

describe("冻结视图中的当事协议", () => {
  it("事务段按协议 ID 列出待处理与生效中协议，Agent 自己写作「你」", () => {
    const request = decisionContext({
      frozen: frozenWith([active, pending]), turn, content, profile, memory, attemptId: "att-000000000001",
      route: { capabilities: { contextWindowTokens: 64000 }, maxOutputTokens: 2000 } as never,
    });
    expect(request.affairsText).toContain(`- [${active.agreementId}] 生效中的协议，当事人：你、党魁[player-1]。`);
    expect(request.affairsText).toContain(
      `- [${pending.agreementId}] 党魁[player-1] 提出的协议，当事人：党魁[player-1]、你；尚未生效，tick 26 过期。`);
  });

  it("没有当事协议时事务段为空", () => {
    const request = decisionContext({
      frozen: frozenWith([]), turn, content, profile, memory, attemptId: "att-000000000001",
      route: { capabilities: { contextWindowTokens: 64000 }, maxOutputTokens: 2000 } as never,
    });
    expect(request.affairsText).toBe("");
  });

  it("协议作为对白涉及对象时以当事人为披露范围：对当事人可说，对非当事人剔除", () => {
    const intent = (audience: readonly string[]) => ({
      kind: "remind" as const, audience: [...audience], tone: "neutral" as const, reasonCode: "none" as const,
      subjectRef: active.agreementId, factRefs: [],
    });
    const forParty = speechInput({ frozen: frozenWith([active]), turn, content, profile, memory, prospective: [], intent: intent(["player-1"]) });
    const fact = forParty.facts.find(({ ref }) => ref === active.agreementId);
    expect(fact).toEqual({
      ref: active.agreementId, releasePolicyId: "parties:human-independent,player-1", summaryZh: "生效中的协议（当事人：岑雁、党魁）",
    });
    expect(forParty.subjectLine).toBe("生效中的协议（当事人：岑雁、党魁）");
    const context = (audience: readonly string[]) => ({
      audience, principalFactions: forParty.principalFactions, heldEvidenceIds: forParty.heldEvidenceIds,
    });
    expect(filterDisclosableFacts(forParty.facts, [active.agreementId], context(["player-1"])).visible.map(({ ref }) => ref))
      .toEqual([active.agreementId]);
    expect(filterDisclosableFacts(forParty.facts, [active.agreementId], context(["human-earth-alliance"])).omitted.map(({ ref }) => ref))
      .toEqual([active.agreementId]);
  });
});
