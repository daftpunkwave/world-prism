/**
 * 核心职责：根据玩家部署模式生成启动入口说明；原生玩家不输出带凭据的 URL，网页回退仍使用既有登录地址。
 * 交互契约：只消费已解析的配置与凭据来源信息，控制台登录继续复用唯一服务端监听。
 * 约束与禁忌：不读取或持久化凭据、不启动进程；已配置或重用的令牌不得再次输出。
 */
import type { DeploymentConfig, LoginLinks, StartupLogInput } from "./config";
import type { PlayerClientKind } from "./deployment-defaults";

export function loginLinks(
  config: Pick<DeploymentConfig, "serverHost" | "serverPort" | "clientPort"> & { readonly playerClient?: PlayerClientKind },
): LoginLinks {
  const server = `http://${config.serverHost}:${config.serverPort}`;
  return {
    server,
    player: config.playerClient === "godot" ? server : `http://${config.serverHost}:${config.clientPort}/`,
    console: `${server}/console/`,
  };
}

export function startupLogLines(input: StartupLogInput): readonly string[] {
  const links = loginLinks(input.config);
  const lines: string[] = [`[world-prism] server ready: ${links.server}`];
  if (input.config.playerClient === "godot") {
    lines.push(`[world-prism] native player: open apps/player-godot/Player.Godot; server ${links.server}`);
    if (input.generated.includes("player")) lines.push("[world-prism] player credential saved as playerToken in the data directory dev-tokens.json");
  } else if (input.generated.includes("player")) {
    lines.push(`[world-prism] player  login: ${links.player}#token=${encodeURIComponent(input.tokens.player)}`);
  }
  if (input.generated.includes("console")) {
    lines.push(`[world-prism] console login: ${links.console}#token=${encodeURIComponent(input.tokens.console)}`);
  }
  return lines;
}
