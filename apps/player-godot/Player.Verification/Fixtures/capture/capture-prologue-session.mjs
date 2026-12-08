/**
 * 核心职责：从隔离的确定性服务端采集一整段序章的玩家频道帧与关键 HTTP 往返，生成契约样本与离线回放录像。
 * 交互契约：需要已启动的回环服务端（127.0.0.1:3000），通过环境变量 CAPTURE_PLAYER_TOKEN 与 CAPTURE_CONSOLE_TOKEN 取得一次性测试令牌；
 *          输出 Fixtures/live-capture/*.json 与 Fixtures/live-capture/prologue-session.json。
 * 约束与禁忌：只用 Node 内置 fetch 与 WebSocket；会话令牌、票据与带票据的 URL 一律不写入输出；只对隔离数据目录的服务端运行，会重开在线战役。
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BASE = "http://127.0.0.1:3000/api/v1";
const OUTPUT_DIR = join(dirname(fileURLToPath(import.meta.url)), "..", "live-capture");
const CROCKFORD = "0123456789abcdefghjkmnpqrstvwxyz";
const playerToken = process.env.CAPTURE_PLAYER_TOKEN;
const consoleToken = process.env.CAPTURE_CONSOLE_TOKEN;
if (!playerToken || !consoleToken) {
  console.error("CAPTURE_PLAYER_TOKEN and CAPTURE_CONSOLE_TOKEN are required");
  process.exit(2);
}

mkdirSync(OUTPUT_DIR, { recursive: true });
const startedAt = Date.now();
const runtimeId = (prefix) => `${prefix}-${Array.from({ length: 12 }, () => CROCKFORD[Math.floor(Math.random() * 32)]).join("")}`;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** 按键名字典序重排，保证样本稳定可比。 */
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort((left, right) => left < right ? -1 : left > right ? 1 : 0).map((key) => [key, canonical(value[key])]));
  }
  return value;
}

function writeFixture(name, value) {
  writeFileSync(join(OUTPUT_DIR, name), JSON.stringify(canonical(value), null, 2) + "\n", "utf8");
}

async function login(token) {
  const response = await fetch(`${BASE}/auth/login`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) });
  const body = await response.json();
  return { status: response.status, body };
}

function client(sessionToken, extraHeaders = {}) {
  const headers = { Authorization: `Bearer ${sessionToken}`, "Content-Type": "application/json", ...extraHeaders };
  return {
    async get(path) {
      const response = await fetch(BASE + path, { headers });
      return { status: response.status, body: await response.json() };
    },
    async post(path, body) {
      const response = await fetch(BASE + path, { method: "POST", headers, body: JSON.stringify(body) });
      return { status: response.status, body: await response.json() };
    },
  };
}

const playerLogin = await login(playerToken);
writeFixture("http-login-response.json", { status: playerLogin.status, body: { ...playerLogin.body, sessionToken: "<redacted>" } });
writeFixture("http-login-rejected.json", await login("not-a-valid-token"));
const player = client(playerLogin.body.sessionToken);
const consoleLogin = await login(consoleToken);
const operator = client(consoleLogin.body.sessionToken, { "X-Active-Role": "operator" });

const frames = [];
const httpLog = [];
let socket = null;
let lastSnapshotBranch = null;

function recordHttp(label, request, response) {
  httpLog.push({ atMs: Date.now() - startedAt, label, request, response });
}

async function openStream() {
  const ticket = await player.post("/streams/ticket", {});
  writeFixture("http-stream-ticket.json", { status: ticket.status, body: { ...ticket.body, ticket: "<redacted>" } });
  const streamUrl = new URL("ws://127.0.0.1:3000/api/v1/streams");
  streamUrl.searchParams.set("ticket", ticket.body.ticket);
  socket = new WebSocket(streamUrl);
  socket.onmessage = (event) => {
    const frame = JSON.parse(event.data);
    frames.push({ atMs: Date.now() - startedAt, frame });
    if (frame.type === "hello") socket.send(JSON.stringify({ type: "subscribe", channel: "player", fromStreamSeq: null }));
    if (frame.type === "ping") socket.send(JSON.stringify({ type: "pong" }));
    if (frame.type === "snapshot") lastSnapshotBranch = frame.branchId;
    if (frame.type === "snapshot" || frame.type === "delta") socket.send(JSON.stringify({ type: "ack", channel: frame.channel, streamSeq: frame.streamSeq }));
  };
  await sleep(1500);
}

async function command(type, payload) {
  const envelope = { commandId: runtimeId("cmd"), type, schemaVersion: 1, payload };
  const result = await player.post("/commands", envelope);
  recordHttp(`command:${type}`, envelope, result);
  console.log(JSON.stringify({ commandType: type, status: result.status, commandStatus: result.body.commandStatus, reasonCode: result.body.reasonCode }));
  return result;
}

async function projection() {
  return (await player.get("/world/view")).body.projection;
}

async function currentClock() {
  return (await operator.get("/console/health")).body.clock;
}

async function waitPaused() {
  for (let attempt = 0; attempt < 400; attempt += 1) {
    const clock = await currentClock();
    if (clock.mode === "paused") return clock;
    await sleep(1000);
  }
  throw new Error("clock did not settle to paused");
}

/** 玩家命令只在时钟运行时被受理，因此以真实运行推进到目标 tick，而不是由控制台单步。 */
async function runTo(targetTick) {
  let clock = await currentClock();
  if (clock.mode === "paused" && clock.worldTick < targetTick) {
    const resumed = await player.post("/campaign/resume", { operationId: runtimeId("op"), expectedRunVersion: clock.runVersion });
    recordHttp("campaign.resume", null, resumed);
  }
  while (clock.worldTick < targetTick) {
    await sleep(2000);
    clock = await currentClock();
  }
  console.log(JSON.stringify({ worldTick: clock.worldTick }));
  return clock;
}

async function pauseNow() {
  const clock = await currentClock();
  if (clock.mode !== "running") return clock;
  const paused = await player.post("/campaign/pause", { operationId: runtimeId("op"), expectedRunVersion: clock.runVersion });
  recordHttp("campaign.pause", null, paused);
  return waitPaused();
}

writeFixture("http-health.json", await (async () => { const r = await fetch(`${BASE}/health`); return { status: r.status, body: await r.json() }; })());
writeFixture("http-error-unauthenticated.json", await (async () => { const r = await fetch(`${BASE}/session`); return { status: r.status, body: await r.json() }; })());
writeFixture("http-error-console-forbidden.json", await player.get("/console/health"));

await openStream();

// 重开在线战役，得到一段从 t0 开始的干净录像；分支切换快照也一并录入。
const beforeReset = await player.get("/campaign");
if (beforeReset.body.campaign) {
  const reset = await player.post("/campaign/reset", { operationId: runtimeId("op") });
  recordHttp("campaign.reset", null, reset);
  writeFixture("http-campaign-reset.json", reset);
  await sleep(3000);
}
writeFixture("http-session.json", await player.get("/session"));
writeFixture("http-campaign-empty.json", await player.get("/campaign"));
writeFixture("http-content.json", await player.get("/content"));
writeFixture("http-receipt-campaign-start.json", await command("campaign.start", { factionId: "human-neutral" }));
writeFixture("http-receipt-campaign-exists.json", await command("campaign.start", { factionId: "human-neutral" }));
await sleep(2000);
writeFixture("http-campaign-running.json", await player.get("/campaign"));
writeFixture("http-world-view-t0.json", await player.get("/world/view"));
writeFixture("http-receipt-paused.json", await command("dialogue.say", { targetAgentId: "npc-wenzhao", text: "Is the agenda ready?" }));

let clock = await runTo(1);
await command("dialogue.say", { targetAgentId: "npc-wenzhao", text: "我们先把本周议程和三票的账算清楚。" });
await command("dialogue.say", { targetAgentId: "npc-wenyuan", text: "仓里能拿出多少供给？我要一份清单。" });
writeFixture("http-receipt-draw-limit.json", await command("task.dispatch", { taskType: "repair", teamId: "team-commons", invitees: ["npc-taoan"], params: { target: "relay", energyStockpileId: "sp-commons", supplyStockpileId: "sp-commons" } }));
writeFixture("http-receipt-transport.json", await command("task.dispatch", { taskType: "transport", teamId: "team-commons", invitees: ["npc-wenyuan"], params: { fromStockpileId: "sp-commons", toStockpileId: "sp-earth", cargo: { supply: 8, energy: 0, medical: 0 } } }));
writeFixture("http-receipt-team-busy.json", await command("task.dispatch", { taskType: "scout", teamId: "team-commons", params: { nodeId: "archive" } }));
writeFixture("http-receipt-agreement.json", await command("agreement.propose", {
  parties: ["player-1", "species-flora"],
  terms: [{ kind: "water-allocation", obligorId: "player-1", policy: "rotation", untilTick: 96 }],
  expiresInTicks: 24,
}));
clock = await runTo(4);
await command("dialogue.say", { targetAgentId: "human-pacifist", text: "隘口的伤员需要止戈的救援队，公社可以出医疗材料。" });
await command("broadcast.say", { text: "公社公告：本周配给照常公开，修复中继所需的能源正在清点。" });
clock = await runTo(12);
const afterTransport = await projection();
writeFixture("projection-after-transport.json", afterTransport);
await command("task.dispatch", { taskType: "scout", teamId: "team-commons", invitees: ["npc-qilu"], params: { nodeId: "archive" } });
await command("dialogue.say", { targetAgentId: "species-flora", text: "轮换供水的条款我已经提出，请回复。" });
clock = await runTo(26);
writeFixture("http-receipt-policy.json", await command("policy.set", { key: "watergate.allocation", value: "rotation" }));
writeFixture("http-receipt-no-change.json", await command("policy.set", { key: "watergate.allocation", value: "rotation" }));
clock = await runTo(30);
await command("dialogue.say", { targetAgentId: "human-alien-accord", text: "洛提出以修复换星图，你怎么看交换的监督条款？" });
await command("dialogue.say", { targetAgentId: "species-extraterrestrial", text: "请定义你们需要的星图范围。" });
const scouted = await projection();
const evidence = (scouted.notebook ?? []).find((entry) => entry.evidenceId === "ev-flood-log");
if (evidence) {
  writeFixture("http-receipt-share.json", await command("information.share", { evidenceId: "ev-flood-log", audience: ["species-fauna", "npc-yinuo"] }));
}
clock = await runTo(50);
await command("dialogue.say", { targetAgentId: "species-fauna", text: "车队延误的记录我已经转给你，没有袭击的痕迹。" });
const saved = await player.post("/campaign/snapshots", { operationId: runtimeId("op"), label: "day 3 checkpoint" });
recordHttp("campaign.snapshot", null, saved);
writeFixture("http-snapshot-created.json", saved);
writeFixture("http-snapshot-list.json", await player.get("/campaign/snapshots"));
clock = await pauseNow();
writeFixture("http-pause-conflict.json", await player.post("/campaign/resume", { operationId: runtimeId("op"), expectedRunVersion: clock.runVersion + 7 }));
clock = await runTo(74);
writeFixture("projection-day4.json", await projection());
clock = await runTo(98);
await command("dialogue.say", { targetAgentId: "human-independent", text: "迁徙季开始了，隘口主路请保持开放。" });
clock = await runTo(146);
await command("dialogue.say", { targetAgentId: "human-pacifist", text: "议事前我会把兑现的条款带上桌。" });
clock = await runTo(168);
await sleep(3000);
writeFixture("http-campaign-evaluated.json", await player.get("/campaign"));
writeFixture("projection-evaluated.json", await projection());
const conversation = await player.get("/conversations/npc-wenzhao?limit=20");
writeFixture("http-conversation-page.json", conversation);
writeFixture("http-receipt-not-found.json", await player.get(`/commands/${runtimeId("cmd")}`));
await sleep(2000);
socket.close(1000);
await sleep(500);

writeFixture("http-exchanges.json", httpLog);
writeFileSync(join(OUTPUT_DIR, "prologue-session.json"), JSON.stringify({
  schemaVersion: 1,
  description: "Player channel frames recorded from an isolated deterministic server across the full prologue.",
  branchId: lastSnapshotBranch,
  frames,
}) + "\n", "utf8");
console.log(`captured ${frames.length} frames in ${(Date.now() - startedAt) / 1000}s`);
