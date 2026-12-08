# 灰港原生玩家端

《炉边议会》序章《水闸之前》的 Godot C# 玩家端。客户端呈现授权投影、提交玩家意图和保存本地偏好；世界、规则、时钟、存档、Agent 与模型由本机 TypeScript 服务端裁决。应用版本为 `0.1.0`，公开协议为 `1`。

## 工具链与启动

- Windows x64；Godot `4.7.2-stable` .NET 编辑器与同版本 .NET 导出模板。
- .NET SDK `11.0.100`，目标 `net11.0`，`global.json` 禁止自动换版。包还原缓存位于本工程 `artifacts/nuget-packages/`，唯一源仍为 `nuget.org`；锁文件使用官方签名包，不能复用编辑器附带的同版本未签名包哈希。
- Node 与 pnpm 版本见仓库根 `package.json`；Windows CI 使用 Node `26.13.1`。
- 环境变量 `WORLD_PRISM_GODOT` 指向本机 Godot 的 `_console.exe`。不使用远程调试或远端文件系统。

在仓库根运行 `pnpm dev`，默认只启动服务端和控制台构建观察，不启动 `5173`。控制台在 `http://127.0.0.1:3000/console/`。玩家可启动 `Player.Godot/project.godot`，在登录页输入本机玩家令牌；自动生成的玩家令牌保存在服务端数据目录的 `dev-tokens.json` 中，不作为原生登录 URL 输出。

在本目录执行原生命令：

```powershell
$godot = $env:WORLD_PRISM_GODOT
dotnet --version
dotnet build Player.Godot/Player.Godot.csproj
& $godot --headless --path Player.Godot --import
& $godot --path Player.Godot
# 无服务端的只读演示
& $godot --path Player.Godot -- --replay
```

`--live` 可从进程环境 `WP_PLAYER_TOKEN` 登录，令牌不放在命令行；`--server=http://127.0.0.1:3000` 指定回环端点。`--exit-after=6` 等有界参数按正常清理流程退出，范围为 1–600 秒。输入地址不得含用户凭据、查询、登录片段或非根路径。

浏览器玩家端保留作回归和回退。仓库根的 `pnpm build:web`、`pnpm dev:web`、`pnpm start:web` 显式运行该模式，也可设置 `WORLD_PRISM_PLAYER_CLIENT=web`。

## 工程边界

```text
apps/player-godot/
  global.json / Directory.Build.props / NuGet.Config
  Player.Core/           公共 JSON DTO、严格解码、投影、玩家意图及只读端口
  Player.Transport/      回环 HTTP/WS、实时会话、命令、运营核对与只读回放
  Player.Godot/
    Host/                组合根、显式 provider 图、挂载槽、主线程派发与装配证据
    Features/            独立 UI、镜头、拾取、场景、音频、天气与规划功能
    Assets/              运行资源、导入设置、字体许可与只读回放
    Verification/        引擎验证场景，不进入 ExportRelease
  Player.Verification/   无引擎的契约、传输、架构和真实服务验证
  ArtSource/             原创制作脚本与资源来源台账
```

`Player.Core` 只依赖 .NET 基础库，`Player.Transport` 只引用 Core。Godot 功能之间经 `Host/Contracts` 和 `Features/Shared` 交互，网络适配器只由组合根及 `Host/Wiring` 使用。C# 工程不作为 pnpm 包；引擎缓存、构建目录、下载缓存、音频 WAV 中间产物与验证证据不提交。

宿主按显式能力图预检后启动 provider，必需缺失、重复、版本不兼容和循环都拒绝就绪。可选依赖缺席不会阻止剩余功能启动。会话卸载屏蔽迟到通知，退出等待后台连接和 provider 清理；不同会话的派发键不复用。

## 协议与玩家操作

- Bearer 登录与一次性 WebSocket 票据；新连接均以空游标订阅，应用完整快照后才允许世界命令。
- 一个会话只持有一个授权投影。增量必须连续，分支由快照声明；缺口或解码失败保留旧游标并重新取得完整基线。
- UI 支持开局、对话、广播、分享证据、派遣与撤回、协议提出/回应/还价、水闸分配、暂停/继续及存档/恢复/重开。
- 回执确定命令受理或业务拒绝；连接重置、发出后的取消、请求超时或不确定的 5xx 均保留原 ID，不能自动重发或换 ID。
- 命令以 `GET /api/v1/commands/:commandId` 核对。运营以 `GET /api/v1/campaign/operations/:operationId` 核对；读取不重放、不切换分支，404 仍为待核对。
- 原生会话装配由发布物拥有。服务端在 `godot` 模式返回空浏览器玩家模块集，控制台装配与 server 冻结摘要不改写。
- 装配证据追加到 `user://evidence/session-assembly.jsonl`，记录去敏端点与能力摘要；写入失败进入错误门禁。

操作：左键选中；右键拖动平移，中键旋转，滚轮缩放；WASD、Q/E 调整镜头；1–6 切侧栏；空格暂停/继续；Esc 按返回栈关闭；F6 在界面区域轮转。规划只做本机预览，不能改变世界。

## 可复现验证

在仓库根运行：

```powershell
pnpm check
pnpm check:native
# 新建隔离的标准十五人服务端；端口被占用时直接失败，不复用用户实例
pnpm check:native --live
# 额外导出并实际运行 Windows 发布包
pnpm check:native --live --export
pnpm test:e2e:native
pnpm check:ports
```

`check:native` 对每个子进程保留完整日志，检查运行与退出期错误，不只信任退出码或提前的 PASS 标记。界面测试缺少截图目录、帧预算不足以完成验证或等待时限时，必须非零退出；两个拒绝反例分别核对预期退出码 1 与具体原因，普通成功用例仍要求退出码 0。证据写入本目录 `artifacts/native-check-*`。原生 Windows CI 运行锁定还原、资源导入、无头验证、隔离服务、实际发布包，以及原生控制台和保留的网页玩家端回归。

在本目录可单独运行：

```powershell
dotnet run --project Player.Verification -- --suite contract
dotnet run --project Player.Verification -- --suite transport
dotnet run --project Player.Verification -- --suite architecture
dotnet run --project Player.Verification -- --suite live
dotnet run --project Player.Verification -- --suite live-workflow
& $godot --headless --path Player.Godot res://Verification/Smoke.tscn -- --shaders
& $godot --headless --path Player.Godot res://Verification/Smoke.tscn -- --composition
& $godot --headless --path Player.Godot res://Verification/Smoke.tscn -- --mode=replay --sidebar-refresh --assert-refresh
& $godot --path Player.Godot --resolution 1280x720 res://Verification/Smoke.tscn -- --mode=replay --ui --shots=../artifacts/ui-720 --frames=5000
```

真实服务套件只使用 `WP_PLAYER_TOKEN` 与 `WP_SERVER`，应对隔离实例运行。`live-workflow` 验证通信、政策、任务、协议提案、重复回应拒绝以及快照、恢复、重开和旧结果只读核对。协议回应的全部规则仍由 TS 的契约与集成用例覆盖。

渲染基准用墙钟与实际绘制帧统计，固定机位、画质和天气；失焦或 GPU 指标不一致必须失败。源工程运行数据不能替代正式包目标机性能验收。

## 导出和美术管线

```powershell
New-Item -ItemType Directory -Force artifacts/windows-x64
& $godot --headless --path Player.Godot --export-release "Windows x64" artifacts/windows-x64/AiNpcDemo.exe
```

分发时必须包含 `.exe`、`.pck` 和 `data_Player.Godot_windows_x86_64` 整个目录。运行期读取的 JSON 与字体许可显式进入包；验证场景、测试脚本和调试符号不进入 ExportRelease。编辑器与导出分别使用匹配的锁文件。

资源来源见 [ASSET-LEDGER.md — 来源与许可](ArtSource/ASSET-LEDGER.md)。GLB、贴图、字体、UI 和音频随源码保存；构建不需要 Blender。重制美术才需要 Blender 5.x 及制作脚本对应依赖。

`ArtSource/blender/glb_images.py` 在 GLB 导出时将金属度/粗糙度/遮蔽 JPEG 规范化为 PNG，回读验证量化误差；几何与材质语义不变。所有 3D 贴图的导入参数必须使用显存压缩和 mipmaps。音频原始 WAV 可由 `synth_*` 脚本重建，运行时 OGG 和来源登记保留。

## 仍需单独验收的范围

- t144 完整表决、席位及实际动作者契约尚未定稿；不因原生目录迁入而声称完整序章已经完成。
- 正式城建、季节、多人和公网服务不在当前公开协议范围；本地规划和群众活动只作表现。
- 正式美术人工确认、真实模型供应商连通性、目标机长期内存与正式包性能需分别留证据。
- 网页玩家端没有删除；退役前仍须验证实际历史存档、回退与所需的 provider 替换演示。
