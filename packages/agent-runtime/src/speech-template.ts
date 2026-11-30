/**
 * 核心职责：用内容包安全模板生成兜底对白，并提供无事实提示语作为最后一级候选。
 * 交互契约：只接收已过滤事实、intent、理由、receipt 状态与本 turn 是否有被拒绝的命令。
 * 约束与禁忌：不得拼接未披露秘密、自由文本理由或未来完成承诺；渲染结果仍须由调用方经对白守卫校验。
 */
import type { DialogueIntent, Json } from "@world-prism/contracts";
import type { ContentPack } from "@world-prism/contracts";
import type { SpeechFact } from "./disclosure";
import type { SpeechReceiptState } from "./speech-guards";

export interface SafeSpeechInput {
  readonly intent: DialogueIntent;
  readonly facts: readonly SpeechFact[];
  readonly receipts: readonly SpeechReceiptState[];
  /** 本 turn 是否有被拒绝的工具命令；与对白守卫的状态检查同一口径，未提供时按 false。 */
  readonly rejectedToolCommand?: boolean;
  readonly subject: string;
  readonly maxChars: number;
  readonly prompts: ContentPack["prompts"];
}

function limitText(text: string, maxChars: number): string {
  const characters = Array.from(text);
  return characters.length <= maxChars ? text : `${characters.slice(0, Math.max(0, maxChars - 1)).join("")}…`;
}

function factsText(input: SafeSpeechInput): string {
  const values = input.facts.slice(0, 2).map((fact) => limitText(fact.summaryZh, 40));
  return values.length === 0 ? "" : values.join("；");
}

function receiptText(
  receipts: readonly SpeechReceiptState[],
  prompts: ContentPack["prompts"],
  rejectedToolCommand: boolean,
): string {
  if (receipts.some((receipt) => receipt.commandStatus === "rejected")) return "这项请求被拒绝了。";
  if (receipts.some((receipt) => receipt.taskStatus === "pending" || receipt.taskStatus === "running")) {
    // 本 turn 另有命令被拒绝时，状态守卫禁止「已经安排」类进度声明；
    // 被拒绝的命令可能不在可披露回执里，此处改用不含进度声明的中性说法，与守卫保持同一口径。
    return rejectedToolCommand ? "结果还在确认。" : "已经安排，仍在进行。";
  }
  if (receipts.some((receipt) => receipt.taskStatus === "completed")) return "这件事已经有结果了。";
  if (receipts.some((receipt) => receipt.taskStatus === "failed")) return "这件事没有成功。";
  if (receipts.length > 0) return "结果还在确认。";
  return prompts.speechNoFacts;
}

function replaceToken(template: string, token: string, value: string): string {
  return template.replaceAll(`{${token}}`, value);
}

export function renderSafeSpeech(input: SafeSpeechInput): string {
  const kind = input.intent.kind;
  if (kind === "none") throw new Error("cannot render speech for intent none");
  const facts = factsText(input);
  const reason = input.prompts.speechReasons[input.intent.reasonCode] ?? "";
  const template = input.prompts.speechTemplates[kind];
  let text = template;
  text = replaceToken(text, "facts", facts);
  text = replaceToken(text, "reason", reason);
  text = replaceToken(text, "receipt", receiptText(input.receipts, input.prompts, input.rejectedToolCommand === true));
  text = replaceToken(text, "subject", input.subject.length === 0 ? "我们说好的事" : input.subject);
  if (facts.length === 0 && (kind === "answer" || kind === "inform" || kind === "warn")) {
    text = input.prompts.speechNoFacts;
  }
  // 前置「上一字符非分隔符或位于串首」的断言，等价于只剥离结尾连续段。
  // 直接写 `/[，：:\s]+$/` 时，长分隔符串的失败匹配会从每个起点回溯整段，代价退化为长度平方。
  text = text.replace(/(?<=[^，：:\s]|^)[，：:\s]+$/u, "").trim();
  if (text.length === 0) text = input.prompts.speechNoFacts;
  return limitText(text, input.maxChars);
}

/** 无事实提示语（`speechNoFacts`）按字数上限截断；作为安全模板逐级退让的最后一级候选。 */
export function renderNoFactsSpeech(prompts: ContentPack["prompts"], maxChars: number): string {
  return limitText(prompts.speechNoFacts, maxChars);
}
