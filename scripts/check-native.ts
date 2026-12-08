/**
 * 核心职责：原生玩家端的可复现构建、契约、运行与隔离服务联调门禁。
 * 交互契约：从仓库根运行，WORLD_PRISM_GODOT 指向匹配的 .NET 控制台程序；--live 新建隔离实例，--export 验证实际发布包。
 * 约束与禁忌：不复用或重启用户服务，不忽略退出期错误，不记录令牌，不把缺少工具或未运行用例当作通过。
 */
import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { join, resolve } from "node:path";
import { startHost, type RunningHost } from "@world-prism/app-server";
import { isDirectExecution } from "./direct-execution";
import { snapshot } from "./check-ports";
import { projectRoot, terminateProcess } from "./processes";

const nativeRoot = resolve(projectRoot, "apps/player-godot");
const godotRoot = join(nativeRoot, "Player.Godot");
const verification = join(nativeRoot, "Player.Verification/Player.Verification.csproj");
export function hasNativeEngineErrors(output: string): boolean {
  return output.split(/\r?\n/u).some((line) => line.startsWith("ERROR:") || line.startsWith("SCRIPT ERROR:")
    || (line.startsWith("WARNING:") && line.includes("leaked"))
    || line.includes("resources still in use") || line.includes("RID allocations"));
}

interface CheckStep {
  readonly name: string;
  readonly exitCode: number;
  readonly expectedExitCode: number;
  readonly log: string;
}

/** 运行一个有期限的子进程；完整日志在退出后检查，不只信任引擎退出码。 */
async function run(executable: string, args: readonly string[], name: string, directory: string,
  env: NodeJS.ProcessEnv, steps: CheckStep[], inspectClient = false, expectedExitCode = 0): Promise<string> {
  let output = "";
  let inspected = false;
  let inspectionError: Error | null = null;
  const child = spawn(executable, [...args], { cwd: nativeRoot, env, windowsHide: true, stdio: ["ignore", "pipe", "pipe"] });
  const append = (chunk: Buffer): void => {
    output += chunk.toString("utf8");
    if (inspectClient && !inspected && output.includes("provider started client.sidebar") && child.pid !== undefined) {
      inspected = true;
      try {
        const state = snapshot(child.pid);
        if (!state.processes.some((item) => item.pid === child.pid)) throw new Error("Godot exited before topology could be verified");
        if (state.listeners.length !== 0) throw new Error("Godot process tree opened a TCP listener");
      } catch (error) { inspectionError = error instanceof Error ? error : new Error(String(error)); }
    }
  };
  child.stdout?.on("data", append);
  child.stderr?.on("data", append);
  const code = await new Promise<number>((resolveExit, reject) => {
    const timer = setTimeout(() => { terminateProcess({ label: name, child }); reject(new Error(`${name} timed out`)); }, 15 * 60_000);
    child.once("error", (error) => { clearTimeout(timer); reject(error); });
    child.once("close", (exitCode) => { clearTimeout(timer); resolveExit(exitCode ?? 1); });
  });
  const path = join(directory, `${name}.log`);
  writeFileSync(path, output, "utf8");
  steps.push({ name, exitCode: code, expectedExitCode, log: path });
  process.stdout.write(`[native] ${name}: exit=${code}, expected=${expectedExitCode}\n`);
  if (code !== expectedExitCode || hasNativeEngineErrors(output)) throw new Error(`${name} failed; see ${path}`);
  if (inspectionError !== null) throw inspectionError;
  if (inspectClient && !inspected) throw new Error(`${name} did not reach the client-ready marker`);
  return output;
}

async function requireFreeServerPort(): Promise<void> {
  const probe = createServer();
  await new Promise<void>((resolveListen, reject) => {
    probe.once("error", reject);
    probe.listen(3000, "127.0.0.1", () => probe.close((error) => error === undefined ? resolveListen() : reject(error)));
  });
}

export async function checkNative(args: readonly string[] = process.argv.slice(2)): Promise<void> {
  const executable = process.env["WORLD_PRISM_GODOT"];
  if (executable === undefined || !existsSync(executable)) throw new Error("WORLD_PRISM_GODOT must name the installed .NET Godot console executable");
  if (resolve(process.cwd()).toLowerCase() !== projectRoot.toLowerCase()) throw new Error("run check:native from the repository root");
  const artifacts = join(nativeRoot, "artifacts");
  mkdirSync(artifacts, { recursive: true });
  const directory = mkdtempSync(join(artifacts, "native-check-"));
  const steps: CheckStep[] = [];
  const env: NodeJS.ProcessEnv = { ...process.env };
  let host: RunningHost | null = null;
  try {
    const version = await run(executable, ["--version"], "godot-version", directory, env, steps);
    if (!version.includes("4.7.2.stable.mono")) throw new Error("Godot editor and SDK must both be 4.7.2 .NET");
    const sdk = await run("dotnet", ["--version"], "dotnet-version", directory, env, steps);
    if (sdk.trim() !== "11.0.100") throw new Error("native SDK must be the locked 11.0.100 version");
    await run("dotnet", ["build", join(godotRoot, "Player.Godot.csproj"), "--no-incremental"], "build-godot", directory, env, steps);
    await run("dotnet", ["build", verification, "--no-incremental"], "build-verification", directory, env, steps);
    for (const suite of ["contract", "transport", "architecture"]) {
      await run("dotnet", ["run", "--no-build", "--project", verification, "--", "--suite", suite], suite, directory, env, steps);
    }
    await run(executable, ["--headless", "--path", godotRoot, "--import"], "import", directory, env, steps);
    for (const flag of ["--shaders", "--composition"]) {
      await run(executable, ["--headless", "--path", godotRoot, "res://Verification/Smoke.tscn", "--", flag], flag.slice(2), directory, env, steps);
    }
    await run(executable, ["--headless", "--path", godotRoot, "res://Verification/Smoke.tscn", "--", "--mode=replay", "--hold=6"], "replay", directory, env, steps, true);
    await run(executable, ["--headless", "--path", godotRoot, "res://Verification/Smoke.tscn", "--", "--mode=replay", "--sidebar-refresh", "--assert-refresh"], "sidebar-refresh", directory, env, steps);
    const missingShots = await run(executable, ["--headless", "--path", godotRoot, "res://Verification/Smoke.tscn", "--", "--ui"],
      "ui-argument-rejection", directory, env, steps, false, 1);
    if (!missingShots.includes("UI validation requires a screenshot directory"))
      throw new Error("UI argument rejection did not identify the missing screenshot directory");
    const incomplete = await run(executable, ["--headless", "--path", godotRoot, "res://Verification/Smoke.tscn", "--", "--mode=replay", "--hold=600", "--frames=600"],
      "frame-budget-rejection", directory, env, steps, false, 1);
    if (!incomplete.includes("validation did not settle within frame budget"))
      throw new Error("Frame budget rejection did not identify unfinished validation");
    if (args.includes("--live")) {
      await requireFreeServerPort();
      env["WP_PLAYER_TOKEN"] = randomBytes(32).toString("base64url");
      env["WP_SERVER"] = "http://127.0.0.1:3000";
      const dataDir = join(directory, "server-data");
      host = await startHost({ dataDir, assemblyRef: "local-slg-test-v1", modelLayoutRef: "deterministic-model-layout-v1",
        rosterRef: "standard-15", playerClient: "godot", playerToken: env["WP_PLAYER_TOKEN"]!,
        consoleToken: randomBytes(32).toString("base64url"), rateLimits: { read: 1000, write: 200 } });
      await host.listen();
      for (const suite of ["live", "live-workflow"]) {
        await run("dotnet", ["run", "--no-build", "--project", verification, "--", "--suite", suite], suite, directory, env, steps);
      }
      await run(executable, ["--headless", "--path", godotRoot, "res://Verification/Smoke.tscn", "--", "--mode=live", "--hold=6"], "live-godot", directory, env, steps, true);
      const listeners = snapshot(process.pid).listeners;
      if (listeners.length !== 1 || listeners[0]?.port !== 3000 || listeners[0]?.address !== "127.0.0.1")
        throw new Error("native integration must have exactly one loopback TS listener");
    }
    if (args.includes("--export")) {
      const output = join(directory, "windows-x64");
      mkdirSync(output);
      const binary = join(output, "AiNpcDemo.exe");
      await run(executable, ["--headless", "--path", godotRoot, "--export-release", "Windows x64", binary], "export", directory, env, steps);
      await run(binary, ["--headless", "--", "--replay", "--exit-after=6"], "exported-replay", directory, env, steps, true);
      if (host !== null) await run(binary, ["--headless", "--", "--live", "--exit-after=6"], "exported-live", directory, env, steps, true);
    }
  } finally {
    if (host !== null) await host.close();
  }
  writeFileSync(join(directory, "result.json"), JSON.stringify({ passed: true, live: args.includes("--live"), steps }, null, 2) + "\n", "utf8");
  process.stdout.write(`[native] PASS; evidence ${directory}\n`);
}

if (isDirectExecution(import.meta.url)) {
  checkNative().catch((error: unknown) => { console.error(`[native] ${error instanceof Error ? error.message : String(error)}`); process.exitCode = 1; });
}
