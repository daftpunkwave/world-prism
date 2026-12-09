/**
 * 核心职责：验证原生进程门禁不会被引擎的成功退出码或提前 PASS 标记误导。
 * 交互契约：只调用公开日志判定函数；运行期、脚本与退出期泄漏都必须失败，普通状态行不误报。
 * 约束与禁忌：不运行引擎、不忽略退出错误，不以宽松字符串匹配伪造资源检查通过。
 */
import { describe, expect, it } from "vitest";
import { hasNativeEngineErrors } from "@world-prism/scripts/check-native";

describe("原生完整日志门禁", () => {
  it.each([
    "[smoke] PASS\nERROR: 2 resources still in use at exit.",
    "[smoke] PASS\nWARNING: 42 RIDs of type CanvasItem were leaked.",
    "SCRIPT ERROR: invalid callback\n[smoke] PASS",
    "ERROR: shader compilation failed",
  ])("保留错误和退出期泄漏：%s", (log) => {
    expect(hasNativeEngineErrors(log)).toBe(true);
  });

  it("大型重复警告按行判定，仍能保留真正泄漏", () => {
    const repeated = "WARNING:".repeat(100_000);
    expect(hasNativeEngineErrors(repeated)).toBe(false);
    expect(hasNativeEngineErrors(repeated + "\nWARNING: 1 RID was leaked")).toBe(true);
  });

  it("不把正常诊断或普通警告当成引擎错误", () => {
    expect(hasNativeEngineErrors("[smoke] PASS\n[benchmark] frames=300\nWARNING: optional setting unavailable")).toBe(false);
  });
});
