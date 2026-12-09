# 美术资产来源与许可台账

本台账列出 `Player.Godot/Assets/` 中每一类资产的来源、许可与生成方式。机器可读的逐项清单与校验和见文末列出的 JSON 文件。

## 许可核对结论

| 来源 | 许可 | 可商用 | 可随游戏再分发 | 是否需署名 | 核对依据 |
|---|---|---|---|---|---|
| ambientCG（PBR 贴图） | CC0 1.0 Universal | 是 | 是 | 否 | https://docs.ambientcg.com/license/ |
| Poly Haven（道具与岩石模型） | CC0 1.0 Universal | 是 | 是 | 否 | https://polyhaven.com/license |
| Poly Haven 公开 API（获取方式） | API 服务条款，允许商业用途 | 是 | — | 仅在软件内实时调用 API 时需要；本工程只离线下载资产，不在游戏内调用 API | https://github.com/Poly-Haven/Public-API/blob/master/ToS.md |
| Noto Sans SC / Noto Serif SC / JetBrains Mono（字体） | SIL Open Font License 1.1 | 是 | 是（随附许可文本） | 否 | 许可原文随字体放在 `Player.Godot/Assets/ui/fonts/OFL-*.txt` |
| 本工程程序化生成 | 原创 | 是 | 是 | — | 生成脚本在 `ArtSource/blender/` |
| 界面贴图套件（派生自 ambientCG CC0 源图） | 原创衍生作品；源图 CC0 1.0 | 是 | 是 | 否 | 生成脚本在 `ArtSource/ui/`；所用源图见下文“界面贴图套件”一节 |

## 资产分类

| 类别 | 位置 | 来源 | 说明 |
|---|---|---|---|
| 地形、水体、远景山环 | `Assets/environments/grayharbor/env.grayharbor.terrain.glb` | 原创（`build_terrain.py`） | 2.5 米网格、49 个 120 米分块，顶点色写入岩、泥、苔与暖区权重；碰撞代理 `UCX_*` |
| 地表分区图 | `Assets/environments/grayharbor/surface-map.png` | 原创（`world_surface.py`，由 `build_stage_layout.py` 同步生成） | 1201×1041 RGBA = 沙 / 碎石 / 冻原 / 风蚀，按海岸距离、河湖岸、坡度、海拔、坡向、地形位置与侵蚀成因计算 |
| 地貌成因图 | `Assets/environments/grayharbor/surface-map-b.png` | 原创（`world_surface.py` + `world_erosion.py`） | 1201×1041 RGBA = 积雪偏置（0.5 中性）/ 冲沟 / 山脊石棱 / 保留；侵蚀为流功率律下切 + 冲沟噪声 + 热侵蚀，确定性种子 |
| 九条道路与两座桥 | `Assets/environments/grayharbor/env.grayharbor.roads.glb`、`road-paths.json` | 原创（`build_roads.py`） | 以服务端 `roadId` 命名，路面状态由着色器参数表达 |
| 舞台布局 | `Assets/environments/grayharbor/stage-layout.json` | 原创（`build_stage_layout.py`） | 六处地点锚点、站位、建筑摆放、散布、灯光与特效挂点 |
| 降落锚 | `Assets/buildings/landing-anchor/` | 原创（`build_landmarks.py`） | 地标，带 `socket.*` 挂点 |
| 高精度建筑 18 件（第七版） | `Assets/buildings/{relay-furnace,council-hall,clinic,canteen,radio-station,watchtower,heat-station,archive-vault,archive,embassy,housing,greenhouse,workshop,warehouse,pump-house}/bld.<id>.t<n>.lod0.glb` | 原创（`build_buildings_hd.py` + `kit_hd.py`、`kit_hd_fixtures.py` 与 `buildings_hd_*.py` 共 30 个模块） | 程序化硬表面建模：斜接线脚、拱洞与拱券石、凹槽柱、宝瓶栏杆、瓦层错台、立边与真实瓦楞、圆角管道与阀、格构桅杆、搭接板墙、隅石与烟囱；地标 93k–112k 三角面 4 槽，其余 10k–40k 三角面 3 槽，均在《建模规格》4.1 预算与占地格内；`socket.smoke.*`/`socket.steam.*`/`socket.door` 挂点；小于 0.9 米的连通块拆为子网格 `Detail` 供引擎按画质淡出；只引用材质库现有表面，未用任何外部模型或贴图；评审图 `ArtSource/work/previews/buildings-hd/` 与 `artifacts/hd-buildings-*.png` |
| 旧堤水闸坝体与四孔闸门 | `Assets/environments/watergate/` | 原创（`build_landmarks.py`） | 闸门为独立对象 |
| 十二类建筑与营地构件（第一版；居所、议事厅、医务所、食堂、广播站、仓库、热站、哨塔、工坊、泵房、温室、档案库已被第七版高精度版本取代，旧脚本只再导出密集居所与营地构件） | `Assets/buildings/*/`、`Assets/props/life/prop.life.tent.*`、`Assets/props/military/prop.military.{palisade,checkpoint}.*` | 原创（`kit_architecture.py`、`buildings_civic.py`、`buildings_works.py`） | 模块化套件拼装，三材质槽，成因遮罩顶点色 |
| 城建建筑补齐 · 民生与市政 8 类 | `Assets/buildings/{shelter,quarantine,market,memorial,plaza,relay-annex,training-ground,windbreak}/bld.<id>.t1.lod0.glb` | 原创（`build_buildings_civic2.py` + `buildings_civic2.py`/`civic2b.py`/`civic2c.py`） | 10.7k–34.8k 三角面；占地落在建筑表格数 ×8 米内 ±0.3 米；灯罩与窗面写入遮罩 B 通道走夜间窗光；中继附属的 signal 槽随 gh_signal 脉冲；隔离所、中继附属、防风墙用 4 个材质槽（警示红条、信号、雪坡各一槽），防风墙背风雪坡为固定雪体量 |
| 城建建筑补齐 · 生产与后勤 7 类 | `Assets/buildings/{prefab-plant,quarry,mine,hunting-hut,salvage-yard,water-station,garage}/bld.<id>.t1.lod0.glb` | 原创（`build_buildings_works2.py` + `buildings_works2*.py` 共 7 个模块） | 10.7k–32.8k 三角面；4 个材质槽；矿井绞轮为独立子节点 `Rotor`（绕本地 X 轴，引擎按 2.6 rad/s 转动）；model.json 记 `sockets`（烟、尘、火星挂点）与 `rotatingNodes`；采石场坑底 −3 米，`terrainCutout` 记录挖方范围（原型未挖地形，规划预览中坑口由模型自带坑沿面遮住） |
| 十五个上场角色 | `Assets/characters/<characterId>/` | 原创（`ArtSource/blender/characters/`） | 4 材质槽、共享骨架、idle/walk/talk 三段动画；第八版收尾：追风、青枝、洛按物种解剖重做（`chr_leader_*.py`） |
| 具名角色 UI 头像 15 张 | `Assets/ui/portraits/<characterId>.png` | 原创（`ArtSource/blender/characters/chr_portrait.py` 渲染角色 GLB） | 256×256 透明背景头肩像；第八版收尾补齐可复现脚本，只重渲了三位族长 |
| 二十一个群众原型（第八版） | `Assets/characters/crowd/<crowdId>/<crowdId>.glb`、`model.json` | 原创（`ArtSource/blender/characters/` 的 `chr_roster_c*.py`、`chr_species_*.py`、`chr_crowd_kit.py`，`build_characters.py --crowd` 构建；生物 `build_creatures.py` + `cre_*.py`） | 灰港 5；巡裔牧者、向导、长者、少年；根庭园护 2、长者、幼芽；泊星者技工 2、观察使、外骨骼工（人 7,000–9,500 三角面，idle/walk/talk/work/sit，按《建模规格》9.1/9.4 的种族比例与“可信生物学”建模）；巡裔驮兽两款、根庭幼体、泊星者维护无人机（3.5k–10.8k，idle/walk/work）；4 材质槽 `mat.chr.<crowdId>.*`；model.json 带 species/kind/locomotion；未使用任何外部模型、贴图或旧原型资料 |
| 三族领地高精度资产 37 件（第八版） | `Assets/buildings/{fauna,flora,alien}-*/<key>.glb` 与同目录 `model.json` | 原创（`build_frontier_hd.py` + `frontier_hd_catalog_*.py` 与 `frontier_hd_{fauna,flora,alien}_*.py`） | 巡裔岩洞居所、岩棚、议事场、半地下石屋、家帐、窝棚、兽栏、晾肉架、干石墙、骨门、路标；根庭大根厅、藤桥、深根井、幼体池、根室两款、菌棚、粮仓、园圃、根拱、菌光路灯；泊星者议会、主工坊、观测塔（`Scanner`）、居住舱、管廊、六边形甲板、粮仓、能源锚桩（`Rotor`）、天线阵；收尾重建灰角渡口站、残轨场的系缆柱桁架、轨道环壳段、断轨、拆解龙门吊与新增核心托架；1.5k–91k 三角面，3–4 槽，发光角色 `hearth` / `bio-glow` / `anchor-light`，根庭池水 `shader=water`；挂点 `socket.door/seat/work/fire/smoke/steam/glow/spore/beast/grub` 供布局放火光、烟汽与群众活动点；小于 0.9 米的连通块拆为 `Detail`；评审图 `ArtSource/work/previews/frontier-hd/`、`artifacts/frontier-territories-{day,night}.jpg` |
| 暖谷植被 11 件（第八版） | `Assets/environments/grayharbor/vegetation/env.warmvale.*.glb`、`warmvale.model.json` | 原创（`build_vegetation_warmvale.py` + `veg_warmvale_*.py`） | 芦苇两款、睡莲、蕨两款、苔垫、发光菌簇、树蕨、气根榕两款、根膝；430–7,600 三角面，单网格供 MultiMesh 散布；`gc-` 前缀为不投影的地被；植被着色器风摆、不积雪 |
| 外域三方据点 17 件（巡裔 7、根庭 4、泊星者 6；第二版源码保留，17 个键已全部被第八版取代，`build_frontier.py` 运行时跳过） | `Assets/buildings/{fauna,flora,alien}-*/<id>.glb` 与同目录 `model.json` | 原创（`build_frontier.py`、`frontier_kit.py`、`frontier_finish.py`、`frontier_{fauna,fauna_works,flora,flora_fungus,alien,alien_salvage}.py`） | 凸包毛石干砌、扫掠根/绳/型材、回转体、带厚度皮张与钢板，全部程序化生成；三材质槽 + 可选发光槽（根庭 radiator、泊星者 anchor-light/signal），只引用材质库现有表面；观测塔扫描头为独立子节点 `Scanner`，深根井带 `socket.steam`（steamAnchor）；评审拼版 `ArtSource/work/previews/frontier-sheet.png` |
| 果树、针叶树、履带运输车 | `Assets/environments/grayharbor/vegetation/env.{orchard,grayharbor.conifer}.*`、`Assets/vehicles/hauler/` | 原创（`build_props.py`） | |
| 道具与岩石 20+8 件 | `Assets/props/**`、`Assets/environments/grayharbor/vegetation/env.grayharbor.{rock,boulder,shrub,dead-trunk,tree-stump}*` | Poly Haven CC0 | 归一化轴心、按散布预算减面、嵌入 1K 贴图 |
| PBR 材质库 27 套 | `Assets/materials/textures/<assetId>/` | ambientCG CC0 | 规范命名 `<assetId>_<BC|N|R|AO|M>_<res>.png`；第八版新增 `trim.metal.composite`（Metal044B，浅色缎面金属，泊星者外壳；不导出金属度图，金属度由绑定给定）；地表新增 `env.grayharbor.sand`（Ground080）、`env.grayharbor.scree`（Ground110）、`env.grayharbor.tundra`（Snow015），均为 https://ambientcg.com/ CC0 1.0 |
| 界面字体 3 套 | `Assets/ui/fonts/` | Google Fonts 仓库，OFL 1.1 | |
| 着色器 13 个 | `Assets/materials/shaders/`、`Assets/ui/shaders/` | 原创 | GH 系列：标准不透明、地形混合、道路、水、植被、天空、角色、全息、地块网格；界面：玻璃面板、纸面、背景虚化、暴风雪屏幕雪幕 |
| 离线回放录像 | `Assets/replay/prologue-session.json` | 原创（真实服务端录制） | 由 `Player.Verification/Fixtures/capture/` 下的脚本从隔离的确定性服务端采集 |
| 界面贴图套件 28 张 | `Assets/ui/kit/*.png`、`ui-kit.json` | 原创（`ArtSource/ui/build_ui_kit.py`），材质派生自 ambientCG CC0 | “霜港调度台”九宫格框体、按钮、页签、输入框、显示屏、平铺件与指示灯；切片与内容边距见 `ui-kit.json` |

## 界面贴图套件（霜港调度台）

`Player.Godot/Assets/ui/kit/` 下的 28 张 PNG 由 `ArtSource/ui/build_ui_kit.py`（numpy + Pillow，确定性）生成，属于原创作品：几何（倒角高度场、台阶、沉槽、螺丝、铆钉、指示灯、背光缝）、光照、磨损与锈污分布全部由脚本计算，下列 ambientCG CC0 源图只作为“材料”被采样、重着色与混合，未整张复用。未使用任何生成式图像模型，未读取 `assets/`、`assets.local/` 与旧原型目录。源图已在 `ArtSource/pipeline/sources.json` 登记（CC0 1.0，https://docs.ambientcg.com/license/），本套件没有新增下载。

| 贴图 | 派生自的 CC0 源图（ambientCG） | 用到的通道与作用 |
|---|---|---|
| `panel-frame`、`panel-frame-raised`、`panel-header`、`corner-bracket` | PaintedMetal006、MetalPlates013、CorrugatedSteel005、Rust009、Metal064 | PaintedMetal006 的 Color 提取崩漆形状、Roughness/NormalGL 作漆面质感；MetalPlates013 的 Color 作漆色起伏与锈流走向；CorrugatedSteel005 的 Color/Roughness/NormalGL 作崩漆处露出的亮钢；Rust009 的 Color 作锈色；Metal064 的 Color/NormalGL 作螺丝钢头 |
| `display-inset`、`input-field`、`input-field-focus`、`tab-normal`、`tab-selected`、`chip` | PaintedMetal006、MetalPlates013、CorrugatedSteel005 | 同上（漆面、崩漆、亮钢、暗玻璃与凹槽底材的细微起伏） |
| `button-*`（9 张） | PaintedMetal006、MetalPlates013、CorrugatedSteel005 | 同上；危险按钮两端斜纹为程序化模板喷涂 |
| `icon-plate`、`icon-plate-hover`、`icon-plate-pressed` | PaintedMetal006、MetalPlates013、CorrugatedSteel005、Metal035 | 另取 Metal035 的 NormalGL 作凹槽底面细纹 |
| `hazard-stripe` | PaintedMetal006、MetalPlates013、CorrugatedSteel005 | 斜纹为程序化；漆面与崩漆同上，横向周期化后无缝 |
| `grime-overlay` | Rust009、MetalPlates013 | Rust009 的 Displacement 与 MetalPlates013 的 Roughness（整张缩放，保持无缝）作污渍云斑；划痕与斑点为程序化回绕绘制 |
| `paper-texture` | Plaster001、Fabric086 | Plaster001 的 Color 作纸面云斑、Fabric086 的 Color 作极细纤维底纹；纤维线、水渍、折痕与霉点为程序化 |
| `scanlines`、`led-amber`、`led-cyan` | 无 | 纯程序化 |

源图链接：https://ambientcg.com/view?id=PaintedMetal006 、MetalPlates013、CorrugatedSteel005、Metal064、Metal035、Rust009、Plaster001、Fabric086（同一 URL 模式）。预览样张：`ArtSource/work/previews/ui-kit-sheet.png`（联系表 + 1080p 模拟合成）。

## 序章徽记、插画与图表

| 资源 | 用途与来源 |
|---|---|
| `Assets/ui/emblems/grayharbor-commune.png` | 灰港公社开局席位徽记。使用 ImageGen 生成中继炉铜质圆徽，256×256 PNG 带透明边缘，在席位卡上以 56×56 的逻辑尺寸呈现。 |
| `Assets/ui/illustrations/prologue-grayharbor.png` | 灰港冬夜气氛插画，1672×941 PNG。使用 ImageGen 生成，可用于章节背景。 |
| `Assets/ui/icons/prologue/` | 供给、能源、医疗、中继稳定度、果园水量、迁徙安全六枚自绘 SVG。HUD 的公社委托余额使用供给、能源和医疗图标。 |
| `ArtSource/ui/charts/` | 序章近城道路图与开局读数图。图表沿用钢框、内凹暗屏与 HUD 分段刻度，提供可编辑 SVG 与 1280×720 PNG。图中数据来自第 1 日 00:00 的客户端快照。 |

逐项规格、生成提示词和文件校验和见 [序章视觉素材清单](ui/prologue-visuals.json)。

## 主动排除的来源

| 资产 | 原因 |
|---|---|
| Poly Haven `fir_tree_01`、`pine_tree_01`、`pine_sapling_medium` | 许可合规，但源几何为数百 MB 的摄影扫描网格，超出散布预算几个数量级；改为程序化针叶树 |
| 仓库内 `assets/`、`assets.local/` 与旧原型目录 | 按任务要求不读取、不参考、不复用 |

## 机器可读清单

- `ArtSource/pipeline/sources.json`：下载来源、许可分类与排除项
- `ArtSource/downloads/fetch-record.json`：下载文件的 SHA-256（下载缓存不入库，可由 `fetch_sources.py` 重新获取）
- `Player.Godot/Assets/materials/textures/textures.license.json`：每套贴图的来源链接与许可
- `Player.Godot/Assets/props/props.license.json`：每件道具与植被的来源、许可与面数
- 各资产目录下的 `model.json`：面数、材质槽、挂点、轴心、许可与生成脚本
- `Player.Godot/Assets/ui/kit/ui-kit.json`：界面贴图套件逐张尺寸、九宫格切片、内容边距、拉伸方式、用途、对比度实测与源图链接

## 音频

首版只做冬季：环境 4 条、音乐 1 条、界面音效 12 条、世界音效 8 条，共 25 条，运行时为 `Player.Godot/Assets/audio/{ambience,music,sfx}/<id>.ogg`（48 kHz OGG Vorbis），机器可读清单为 `Player.Godot/Assets/audio/audio-manifest.json`。外部素材只用页面上逐条核实为 CC0 1.0 的 Kenney 与 OpenGameArt 条目，其余为 numpy/scipy 原创合成；未使用生成式音频模型，未读取 `assets/`、`assets.local/` 与旧原型目录。

| 来源 | 许可 | 核对依据 |
|---|---|---|
| Kenney Interface Sounds / UI Audio / Impact Sounds / RPG Audio | CC0 1.0 | 各包页面 https://kenney.nl/assets/interface-sounds 、ui-audio、impact-sounds、rpg-audio 的许可链接指向 creativecommons.org/publicdomain/zero/1.0/；包内 `License.txt` 同为 CC0 |
| OpenGameArt：children-voices（yaroslavnovikov）、crowd-shoutingspeaking-ambience（starninjas）、dog-sounds（pauliuw）、general-household-sound-effects（bretbernhoft）、door-open-door-close-set 与 4-dry-snow-steps（qubodup） | CC0 1.0 | 各页面 https://opengameart.org/content/<slug> 的 License(s) 栏只列 CC0 |
| 本工程原创合成 | 原创 | 脚本在 `ArtSource/audio/synth_*.py` |

| 资产 | 路径 | 来源与许可 | 处理说明 |
|---|---|---|---|
| `amb.winter.base` 环境底层 | `Assets/audio/ambience/amb.winter.base.ogg` | 原创合成（`synth_ambience.py`）+ Kenney Impact Sounds `impactPlate_light_*`（CC0） | 96 s 立体声环：周期粉噪风体、随阵风上扬的时变带通呼啸、雪粒颗粒；5 次远处铁件呻吟（非谐分音 + 粘滑颤动 + 远距混响）与 4 次铁皮连击（铁板轻击降调）；-23 LUFS |
| `amb.winter.city` 城市中层 | `Assets/audio/ambience/amb.winter.city.ogg` | 原创合成 + Kenney Impact Sounds `impactMetal_light/medium_*`、`impactPlate_medium_*` + OpenGameArt 人群录音（starninjas），均 CC0 | 84 s：中继 55 Hz 基频与谐波 + 失谐 10/84 Hz 的第二机组（8.4 s 拍频）缓慢起伏；2.1 s 节律的远处水泵（合成重击/泄气 + 金属轻击降调）；人群录音带通 170–850 Hz + 长混响作模糊人声；金属/铁板中击作远处敲击；-23 LUFS |
| `amb.winter.life` 生活顶层 | `Assets/audio/ambience/amb.winter.life.ogg` | 原创编排 + OpenGameArt（bretbernhoft `fryingpan01`/`forkonplate01`/`clangingglass01`、yaroslavnovikov `children`、pauliuw `Dog 2`、qubodup 门与干雪脚步、starninjas 人群）+ Kenney RPG Audio `metalPot1–3`、Impact Sounds `footstep_snow_*`，均 CC0 | 72 s：灶台录音两段拼接后等功率交叉淡化成环、闷声人语作底；锅碗片段、远处孩子与狗吠（低通 + 远距混响）、三段走过的雪地脚步（声像移动）、两次门开合，稀疏环形放置；-24 LUFS |
| `amb.weather.blizzard` 暴风雪 | `Assets/audio/ambience/amb.weather.blizzard.ogg` | 原创合成（`synth_ambience.py`） | 90 s：强阵风宽带主体、三层时变带通呼啸/尖啸、22 次撕扯阵风（8–16 Hz 拍打）、70 Hz 以下低频压迫与 31 Hz 次声、密集雪粒；-22 LUFS |
| `mus.winter.theme` 冬季氛围乐 | `Assets/audio/music/mus.winter.theme.ogg` | 原创合成（`synth_music.py`） | 150 s：D 持续低音、8 段 D 多利亚和声垫（7 s 起 8 s 收）、只取当前和弦音的稀疏金属棒击音、弓弦泛音、低频金属共鸣、6 s 环形混响；无旋律动机；-20 LUFS |
| `ui.click` | `Assets/audio/sfx/ui.click.ogg` | Kenney UI Audio `click3`（CC0） | 150 Hz 高通；单声道；峰值 -3 dBFS |
| `ui.hover` | `Assets/audio/sfx/ui.hover.ogg` | Kenney Interface Sounds `tick_002`（CC0） | 600 Hz 高通；峰值 -12 dBFS（极轻） |
| `ui.toggle` | `Assets/audio/sfx/ui.toggle.ogg` | Kenney Interface Sounds `switch_004`（CC0） | 机械开关按下 + 回弹两声 |
| `ui.confirm` | `Assets/audio/sfx/ui.confirm.ogg` | 原创合成（`synth_ui.py`）+ Kenney UI Audio `click1`（CC0） | D5→A5 两声冷钢片音 + 轻点击 |
| `ui.cancel` | `Assets/audio/sfx/ui.cancel.ogg` | 原创合成 | A4→D4 下行、低通的钢片音 |
| `ui.warning` | `Assets/audio/sfx/ui.warning.ogg` | 原创合成 | 两声 415/392 Hz 方波蜂鸣，带通 280–3200 Hz |
| `ui.pass` | `Assets/audio/sfx/ui.pass.ogg` | 原创合成 + Kenney Impact Sounds `impactWood_heavy_002`（CC0） | 木槌一记 + D/A 两口钟（纯五度）齐鸣，2.2 s |
| `ui.veto` | `Assets/audio/sfx/ui.veto.ogg` | 原创合成 + Kenney Impact Sounds `impactPlate_heavy_001`（CC0） | 铁板重击降调 + D2/E♭2 小二度低音 + 低钟余响，1.8 s |
| `ui.knell` | `Assets/audio/sfx/ui.knell.ogg` | 原创合成 | 单口低钟（标称 D3、哼音 D2，小三度钟分音 + 敲击噪声），2.4 s 内淡出 |
| `ui.page` | `Assets/audio/sfx/ui.page.ogg` | Kenney RPG Audio `bookFlip1`（CC0） | 截取翻页尾段 0.36 s，180 Hz 高通 |
| `ui.coin` | `Assets/audio/sfx/ui.coin.ogg` | Kenney RPG Audio `handleCoins2`（CC0） | 300 Hz 高通 |
| `ui.notify` | `Assets/audio/sfx/ui.notify.ogg` | 原创合成 | D6 + A5 轻钢片音 |
| `sfx.build.place` | `Assets/audio/sfx/sfx.build.place.ogg` | Kenney RPG Audio `metalLatch` + Impact Sounds `impactPlank_medium_002`、`impactWood_medium_001`（CC0） | 金属卡扣 + 木料落地，小空间混响 |
| `sfx.build.remove` | `Assets/audio/sfx/sfx.build.remove.ogg` | Kenney RPG Audio `creak3`、`drawKnife3` + Impact Sounds `impactWood_light_003`（CC0） | 撬开吱嘎（降调）→ 崩开 → 抽走摩擦 |
| `sfx.radio.open` | `Assets/audio/sfx/sfx.radio.open.ogg` | 原创合成（`synth_world.py`）+ Kenney Interface Sounds `switch_002`（CC0） | 按键咔哒 + 带通静电与爆裂 + 外差哨音 + 静噪尾 |
| `sfx.dispatch.horn` | `Assets/audio/sfx/sfx.dispatch.horn.ogg` | 原创合成 | E♭3/G3 两支低音号，起音滑音与颤动，远距低通 + 3.2 s 混响，2.9 s |
| `sfx.relay.shift` | `Assets/audio/sfx/sfx.relay.shift.ogg` | 原创合成 + Kenney RPG Audio `metalClick`（CC0） | 继电器两声咔哒 + 55 Hz 嗡鸣 55→47→58→55 Hz 起伏 |
| `sfx.step.snow` | `Assets/audio/sfx/sfx.step.snow.ogg` | Kenney Impact Sounds `footstep_snow_000`（CC0） | 70 Hz 高通，单步 |
| `sfx.door.metal` | `Assets/audio/sfx/sfx.door.metal.ogg` | Kenney RPG Audio `metalLatch`、`creak2`、`metalClick` + Impact Sounds `impactMetal_heavy_003`、`impactPlate_heavy_002`（CC0） | 门闩、铰链吱呀（降调）、合门铁板撞击与门闩回落，1.8 s |
| `sfx.save.stamp` | `Assets/audio/sfx/sfx.save.stamp.ogg` | Kenney Impact Sounds `impactPunch_medium_001` + RPG Audio `bookPlace1`（CC0） | 章面闷击 + 纸面拍落 |

处理流程（全部确定性、可重复运行）：`fetch_audio.py` 按 `ArtSource/audio/audio-sources.json` 获取素材并校验 SHA-256（缓存在 `ArtSource/downloads/audio/`，不入库）→ `synth_ambience.py`、`synth_music.py`、`synth_ui.py`、`synth_world.py` 重采样到 48 kHz 并合成/拼接，写出 WAV 源 `ArtSource/audio/src/<id>.wav`（浮点）与逐条来源登记 `src/<id>.json` → `build_audio.py` 母带处理并导出 OGG 与清单 → `check_audio.py` 解码回读自检并写 `ArtSource/audio/loudness-report.md`。环境与音乐为立体声，按循环长度环形合成（周期噪声、整数周期的持续音、事件与混响尾巴回绕到开头，长录音底噪等功率交叉淡化成环），循环长度误差 0 样本；环境按 -24 到 -22 LUFS、音乐 -20 LUFS 归一。音效为单声道，-60 dBFS 修剪首尾、12 ms 淡出，采样峰值上限 -3 dBFS，较长音效另把 400 ms 瞬时响度压在 -16 LUFS 以下。

主动排除：OpenGameArt `dog-barking-mono`（同时列 CC0 与 OGA-BY 3.0，为免歧义改用仅 CC0 的 `dog-sounds`）；Kenney Sci-fi Sounds（下载不完整且无必需素材）；Freesound、Pixabay、Sonniss（需登录或许可带附加条款）。

音频机器可读清单：`Player.Godot/Assets/audio/audio-manifest.json`（逐条路径、类型、循环、响度/峰值、时长、许可、来源、作者与 `components` 明细）、`ArtSource/audio/audio-sources.json`（素材页面、许可依据、SHA-256 与用到的文件）、`ArtSource/downloads/audio/fetch-record.json`（获取记录）。
