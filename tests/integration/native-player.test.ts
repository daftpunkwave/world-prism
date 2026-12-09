/**
 * 核心职责：验证原生玩家部署、浏览器兼容装配、Origin 边界与玩家运营结果只读核对。
 * 交互契约：使用真实 TS 宿主、隔离 SQLite 和 HTTP 注入；核对按认证主体和世界查询，跨分支与重启保留首次结果。
 * 约束与禁忌：不访问真实模型、不复用开发数据，不把模块清单或界面可打开当成权威结果证明。
 */
import { afterEach, describe, expect, it } from "vitest";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { loginResponseSchema, playerOperationReceiptSchema, type PlayerOperationReceipt } from "@world-prism/contracts";
import { allModuleDefinitions, loadAssembly, resolveServerAssembly, resolveSessionAssemblies, serverModuleDefinitions,
  startHost, type RunningHost } from "@world-prism/app-server";
import { gameCommandEnvelope } from "./game-support";

const hosts: RunningHost[] = [];
const dirs: string[] = [];

afterEach(async () => {
  const closed = await Promise.allSettled(hosts.splice(0).map((host) => host.close()));
  const failures = closed.filter((result) => result.status === "rejected");
  for (const dir of dirs.splice(0)) rmSync(dir, { recursive: true, force: true });
  if (failures.length > 0) throw new AggregateError(failures, "原生联调宿主清理失败");
});

async function create(dataDir?: string, readLimit?: number) {
  const directory = dataDir ?? mkdtempSync(join(tmpdir(), "world-prism-native-test-"));
  if (dataDir === undefined) dirs.push(directory);
  const host = await startHost({ dataDir: directory, assemblyRef: "local-slg-test-v1",
    modelLayoutRef: "deterministic-model-layout-v1", rosterRef: "standard-15",
    playerClient: "godot", playerToken: "native-player-test", consoleToken: "native-console-test",
    ...(readLimit === undefined ? {} : { rateLimits: { read: readLimit } }) });
  hosts.push(host);
  return { host, directory };
}

async function login(host: RunningHost, token = "native-player-test"): Promise<string> {
  const response = await host.app.inject({ method: "POST", url: "/api/v1/auth/login", payload: { token } });
  expect(response.statusCode).toBe(200);
  return loginResponseSchema.parse(response.json()).sessionToken;
}

function post(host: RunningHost, token: string, path: string, payload: unknown) {
  return host.app.inject({ method: "POST", url: path, headers: { authorization: `Bearer ${token}` }, payload });
}

function query(host: RunningHost, token: string, operationId: string) {
  return host.app.inject({ method: "GET", url: `/api/v1/campaign/operations/${operationId}`,
    headers: { authorization: `Bearer ${token}` } });
}

function footprint(host: RunningHost) {
  return host.storage.transact((tx) => ({
    operations: tx.rows("operation_idempotency").count(),
    snapshots: tx.rows("snapshots").count(),
    branches: tx.rows("branches").count(),
    alias: tx.rows("world_aliases").get({ alias: "online" }),
  }));
}

async function assertReceipt(host: RunningHost, token: string, id: string): Promise<PlayerOperationReceipt> {
  const response = await query(host, token, id);
  expect(response.statusCode).toBe(200);
  const receipt = playerOperationReceiptSchema.parse(response.json());
  expect(receipt.operationId).toBe(id);
  return receipt;
}

describe("原生玩家和服务端", () => {
  it("原生会话无浏览器模块，控制台与 server 冻结摘要不变，网页模式仍完整校验", async () => {
    const assembly = loadAssembly("local-slg-test-v1");
    const server = await resolveServerAssembly(assembly, serverModuleDefinitions);
    const native = await resolveSessionAssemblies(assembly, allModuleDefinitions, { playerClient: "godot" });
    const web = await resolveSessionAssemblies(assembly, allModuleDefinitions, { playerClient: "web" });
    expect(native.client.modules).toEqual([]);
    expect(native.client.capabilities).toEqual([]);
    expect(native.console).toEqual(web.console);
    expect(web.client.modules.length).toBeGreaterThan(0);
    expect((await resolveServerAssembly(assembly, serverModuleDefinitions)).assemblyHash).toBe(server.assemblyHash);
    const missing = { ...assembly, realms: { ...assembly.realms, client: { ...assembly.realms.client, bindings: [] } } };
    await expect(resolveSessionAssemblies(missing, allModuleDefinitions, { playerClient: "web" })).rejects.toThrow();
  });

  it("原生连接可省略 Origin，旧网页 Origin 被拒绝，控制台同源仍可用", async () => {
    const { host } = await create();
    const token = await login(host);
    const session = await host.app.inject({ method: "GET", url: "/api/v1/session", headers: { authorization: `Bearer ${token}` } });
    expect(session.statusCode).toBe(200);
    expect(session.json<{ clientAssembly: { modules: unknown[] } }>().clientAssembly.modules).toEqual([]);
    const blocked = await host.app.inject({ method: "GET", url: "/api/v1/session",
      headers: { authorization: `Bearer ${token}`, origin: "http://127.0.0.1:5173" } });
    expect(blocked.statusCode).toBe(403);
    const consoleToken = await login(host, "native-console-test");
    const health = await host.app.inject({ method: "GET", url: "/api/v1/console/health",
      headers: { authorization: `Bearer ${consoleToken}`, "x-active-role": "operator", origin: "http://127.0.0.1:3000" } });
    expect(health.statusCode).toBe(200);
    expect(health.json<{ playerClient: string }>().playerClient).toBe("godot");
  });

  it("运营查询默认受统一主体读取配额保护，超限返回 429 且不改变世界", async () => {
    const { host } = await create(undefined, 2);
    const token = await login(host);
    const before = footprint(host);
    expect((await query(host, token, "op-000000000009")).statusCode).toBe(404);
    expect((await query(host, token, "op-000000000009")).statusCode).toBe(404);
    const limited = await query(host, token, "op-000000000009");
    expect(limited.statusCode).toBe(429);
    expect(limited.json()).toMatchObject({ error: { code: "budget-exhausted", retryable: true } });
    expect(footprint(host)).toEqual(before);
  });

  it("玩家核对暂停和快照结果只读取原记录，不重放或再次写入", async () => {
    const { host } = await create();
    const token = await login(host);
    const started = await post(host, token, "/api/v1/commands", gameCommandEnvelope("campaign.start", { factionId: "human-neutral" }, "cmd-000000000001"));
    expect(started.statusCode).toBe(200);
    const paused = await post(host, token, "/api/v1/campaign/pause", { operationId: "op-000000000001", expectedRunVersion: 0 });
    expect(paused.statusCode).toBe(200);
    const saved = await post(host, token, "/api/v1/campaign/snapshots", { operationId: "op-000000000002", label: "native test" });
    expect(saved.statusCode).toBe(200);
    const before = footprint(host);
    expect((await assertReceipt(host, token, "op-000000000001")).status).toBe("succeeded");
    const receipt = await assertReceipt(host, token, "op-000000000002");
    expect(receipt.operationKind).toBe("snapshot");
    expect(receipt.result).toEqual(saved.json());
    expect(footprint(host)).toEqual(before);
  });

  it("已记录失败、未记录与非法 ID 清楚区分，控制台主体不能查询玩家结果", async () => {
    const { host } = await create();
    const token = await login(host);
    const denied = await post(host, token, "/api/v1/campaign/pause", { operationId: "op-000000000003", expectedRunVersion: 999 });
    expect(denied.statusCode).toBe(409);
    const receipt = await assertReceipt(host, token, "op-000000000003");
    expect(receipt).toMatchObject({ status: "failed", result: null, error: { code: "version-conflict", retryable: false } });
    expect((await query(host, token, "op-000000000004")).statusCode).toBe(404);
    expect((await query(host, token, "invalid-id")).statusCode).toBe(400);
    const consoleToken = await login(host, "native-console-test");
    expect((await query(host, consoleToken, "op-000000000003")).statusCode).toBe(403);
    const unauthed = await host.app.inject({ method: "GET", url: "/api/v1/campaign/operations/op-000000000003" });
    expect(unauthed.statusCode).toBe(401);
  });

  it("恢复和重开的旧结果跨分支、重启可核对，核对不把在线入口切回旧分支", async () => {
    const { host, directory } = await create();
    const token = await login(host);
    await post(host, token, "/api/v1/commands", gameCommandEnvelope("campaign.start", { factionId: "human-neutral" }, "cmd-000000000001"));
    const saved = await post(host, token, "/api/v1/campaign/snapshots", { operationId: "op-000000000005", label: "restore test" });
    const snapshotId = saved.json<{ snapshotId: string }>().snapshotId;
    const restored = await post(host, token, "/api/v1/campaign/restore", { operationId: "op-000000000006", snapshotId });
    expect(restored.statusCode).toBe(200);
    const reset = await post(host, token, "/api/v1/campaign/reset", { operationId: "op-000000000007" });
    expect(reset.statusCode).toBe(200);
    const current = host.branchId;
    expect((await assertReceipt(host, token, "op-000000000006")).result).toEqual(restored.json());
    expect(host.branchId).toBe(current);
    await host.close();
    hosts.splice(hosts.indexOf(host), 1);
    const restarted = await create(directory);
    const freshToken = await login(restarted.host);
    const before = footprint(restarted.host);
    expect((await assertReceipt(restarted.host, freshToken, "op-000000000007")).result).toEqual(reset.json());
    expect((await assertReceipt(restarted.host, freshToken, "op-000000000006")).result).toEqual(restored.json());
    expect(restarted.host.branchId).toBe(current);
    expect(footprint(restarted.host)).toEqual(before);
  });
});
