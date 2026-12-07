/**
 * 核心职责：按部署模式构建并启动隔离测试装配，串行运行网页玩家或原生模式下的控制台关键路径。
 * 交互契约：网页模式使用 5173/3000，原生模式只用 3000；共享 Playwright 用例，不访问真实模型。
 * 约束与禁忌：不复用未知本地服务，不自动改端口，不把测试数据写入常规开发目录。
 */
import { randomUUID } from "node:crypto";
import { resolve } from "node:path";
import { defineConfig, devices } from "@playwright/test";

/** 网页回归与原生控制台共用同一份浏览器验收；数据目录每次新建，不覆盖已有存档。 */
export function createE2EConfig(playerClient: "godot" | "web") {
const dataDir = resolve(process.cwd(), "data-e2e", `run-${randomUUID()}`);
return defineConfig({
  testDir: "./tests/e2e",
  testIgnore: playerClient === "godot" ? ["**/player-*.spec.ts"] : [],
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 45_000,
  expect: { timeout: 12_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: {
    command: playerClient === "godot" ? "pnpm build && pnpm start" : "pnpm build:web && pnpm start",
    url: "http://127.0.0.1:3000/api/v1/health",
    reuseExistingServer: false,
    timeout: 120_000,
    env: {
      WORLD_PRISM_PLAYER_CLIENT: playerClient,
      WORLD_PRISM_SERVER_HOST: "127.0.0.1",
      WORLD_PRISM_SERVER_PORT: "3000",
      WORLD_PRISM_CLIENT_PORT: "5173",
      WORLD_PRISM_DATA_DIR: dataDir,
      WORLD_PRISM_ASSEMBLY: "local-slg-test-v1",
      WORLD_PRISM_MODEL_LAYOUT: "deterministic-model-layout-v1",
      WORLD_PRISM_ROSTER: "core-3",
      WORLD_PRISM_PLAYER_TOKEN: "e2e-player",
      WORLD_PRISM_CONSOLE_TOKEN: "e2e-console",
      WORLD_PRISM_OPERATOR_TOKEN: "e2e-operator",
      WORLD_PRISM_RESEARCHER_TOKEN: "e2e-researcher",
      WORLD_PRISM_EVALUATOR_TOKEN: "e2e-evaluator",
    },
  },
});
}

export default createE2EConfig("web");
