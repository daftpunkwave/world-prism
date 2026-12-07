/**
 * 核心职责：以原生单监听部署运行控制台浏览器端到端验收。
 * 交互契约：复用既有测试配置和隔离数据策略，仅选择 godot 部署并排除保留的网页玩家测试。
 * 约束与禁忌：不启动 5173、不复用未知服务；Godot 玩家交互由原生验证入口独立验收。
 */
import { createE2EConfig } from "./playwright.config";

export default createE2EConfig("godot");
