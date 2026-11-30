/**
 * 核心职责：安全模板逐级退让——完整模板、去掉事实摘要、无事实提示语，取第一个通过对白守卫的候选；都不通过时报告扣留。
 * 交互契约：输入已过滤的事实、模板参数与调用方给出的守卫校验函数；输出选中的正文、终检结果与逐级检查明细。
 * 约束与禁忌：不批准任何未通过守卫的正文，不调用模型、不写存储；扣留不是 turn 失败，也不是取消。
 */
import type { ContentPack, Json } from "@world-prism/contracts";
import type { SpeechFact } from "./disclosure";
import type { SpeechValidation } from "./speech-guards";
import { renderNoFactsSpeech, renderSafeSpeech, type SafeSpeechInput } from "./speech-template";

/** 对白被扣留时写入 turn 证据的明细；字段都是 JSON，可直接作为阶段的 effective。 */
export interface SpeechWithheldOutcome {
  readonly fallback: true;
  readonly reason: "safe-speech-guard-failed";
  readonly templateAttempts: Json[];
  readonly [key: string]: Json;
}

/**
 * 安全模板三级候选都未通过对白守卫：没有可批准的正文。调用方应不发布对白、把结果记为 fallback，
 * 并把 `templateAttempts` 写入证据；它不是 turn 失败，也不是取消。
 */
export class SpeechWithheld extends Error {
  readonly reason = "safe-speech-guard-failed" as const;

  constructor(readonly templateAttempts: readonly Json[]) {
    super("safe speech template failed its guard checks; speech withheld");
    this.name = "SpeechWithheld";
  }

  /** 写入证据的扣留明细。 */
  outcome(): SpeechWithheldOutcome {
    return { fallback: true, reason: this.reason, templateAttempts: [...this.templateAttempts] };
  }
}

export interface GuardedTemplateInput {
  readonly template: Omit<SafeSpeechInput, "facts">;
  readonly facts: readonly SpeechFact[];
  readonly prompts: ContentPack["prompts"];
  readonly maxChars: number;
  /** 与模型对白同一套守卫：schema、引用、泄密与状态声明。 */
  readonly validate: (utterance: string) => SpeechValidation;
}

/**
 * 依次渲染并校验三级候选，取第一个通过守卫的候选。事实摘要来自观察与记忆，可能含完成声明或受限秘密的 leakTerms，
 * 模板本身无法预知；每级候选的失败检查项与模型对白 `attempts[].failedChecks` 同一口径写入 `attempts`。
 * 三级都不通过（内容包的无事实提示语本身违反守卫）时抛 `SpeechWithheld` 带上逐级明细。
 */
export function renderGuardedTemplate(input: GuardedTemplateInput): {
  readonly text: string;
  readonly validation: SpeechValidation;
  readonly attempts: readonly Json[];
} {
  const candidates: readonly (readonly [string, () => string])[] = [
    ["full", () => renderSafeSpeech({ ...input.template, facts: input.facts })],
    ["without-facts", () => renderSafeSpeech({ ...input.template, facts: [] })],
    ["no-facts-line", () => renderNoFactsSpeech(input.prompts, input.maxChars)],
  ];
  const attempts: Json[] = [];
  for (const [candidate, render] of candidates) {
    const text = render();
    const validation = input.validate(text);
    attempts.push({
      candidate,
      status: validation.ok ? "passed" : "failed",
      failedChecks: validation.checks.filter((check) => !check.passed).map((check) => check.name),
    });
    if (validation.ok) return { text, validation, attempts };
  }
  throw new SpeechWithheld(attempts);
}
