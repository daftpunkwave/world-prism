/**
 * 核心职责：把采集到的真实服务端玩家频道帧整理为客户端离线回放录像。
 * 交互契约：输入为 Fixtures/live-capture 下的 prologue-session.json、http-session.json、http-campaign-running.json、http-content.json
 *          与 http-conversation-page.json；输出 Player.Godot/Assets/replay/prologue-session.json。
 *          从重开后的新分支快照开始截取，丢弃 ping/pong 等传输帧，保留全部 snapshot/delta/append 的原始内容。
 * 约束与禁忌：不改写任何投影内容、不合成新帧；会话描述中的服务端装配原样保留，令牌类字段在采集时已去除。
 */
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const capture = join(here, "..", "live-capture");
const output = join(here, "..", "..", "..", "Player.Godot", "Assets", "replay", "prologue-session.json");
const read = (name) => JSON.parse(readFileSync(join(capture, name), "utf8"));

const recording = read("prologue-session.json");
const lastSnapshot = recording.frames.map((entry, index) => ({ entry, index })).filter(({ entry }) => entry.frame.type === "snapshot").at(-1);
const projectionFrames = recording.frames
  .slice(lastSnapshot.index)
  .filter(({ frame }) => frame.type === "snapshot" || frame.type === "delta" || frame.type === "append");
const origin = projectionFrames[0].atMs;
const conversation = read("http-conversation-page.json");

const replay = {
  schemaVersion: 1,
  description: "Grayharbor prologue recorded from an isolated deterministic world-prism server (player channel, t0-t168).",
  session: read("http-session.json").body,
  campaign: read("http-campaign-running.json").body,
  content: read("http-content.json").body,
  conversationPages: { "npc-wenzhao": conversation.body },
  frames: projectionFrames.map(({ atMs, frame }) => ({ atMs: atMs - origin, frame })),
};
mkdirSync(dirname(output), { recursive: true });
writeFileSync(output, JSON.stringify(replay) + "\n", "utf8");
console.log(`replay frames=${replay.frames.length} durationMs=${replay.frames.at(-1).atMs}`);
