<div align="center">

# SimTurbo

让《模拟人生 4》里的小人在拥挤地段少发呆，早点行动。

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest) [![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml) [![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · **简体中文** · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

**[↓ 下载 Windows 版](https://github.com/SupersetFish/SimTurbo/releases/latest)**　·　[安装指南](#快速安装)　·　[实测数据](#实测数据)　·　[★ 给 SimTurbo 点星](https://github.com/SupersetFish/SimTurbo)

</div>

> [!IMPORTANT]
> 唯一官方渠道是[本仓库的 Releases](https://github.com/SupersetFish/SimTurbo/releases/latest)。`.pyd` 能以游戏权限执行原生代码，请勿使用转载、整合包或来路不明的文件。

<details>
<summary><strong>用 GitHub CLI 核验压缩包和原生库</strong></summary>

安装前请在发布版本对应的提交中检查 [Python 源码](src/)、[原生源码](native/) 和 [构建流程](.github/workflows/ci-release.yml)。使用 [GitHub CLI](https://cli.github.com/manual/gh_attestation_verify)，先在下载目录验证 ZIP，再到解压目录验证 `.pyd`。请把 `v1.1.0` 换成实际版本。

```powershell
$repo = "SupersetFish/SimTurbo"
$workflow = "$repo/.github/workflows/ci-release.yml"
$verify = @("--repo", $repo, "--signer-workflow", $workflow,
            "--deny-self-hosted-runners")

gh attestation verify .\SimTurbo_v1.1.0.zip @verify
```

再进入解压出的 SimTurbo 文件夹验证原生库。

```powershell
gh attestation verify .\simturbo_native_x64.pyd @verify
```

两次结果都应对应预期的发布提交和工作流。任一项无法验证就先别安装。构建证明能确认来源，不能保证代码安全。

</details>

## 模拟更新快了多少？

同一存档内切换 Python 加速层后，**模拟更新平均耗时减少了 49.1%**。耗时至少 33 毫秒的更新占比从 **28.3% 降至 11.3%**。

![Zone.update 36.64 ms → 18.65 ms · ≥33 ms 28.3% → 11.3%](docs/simulation.svg)

测试使用 Ryzen 7 9800X3D。图中记录的是 `Zone.update` 的耗时，不能直接换算成画面帧率。不同存档的表现会有差异。

## 快速安装

**Windows 10 / 11 x64** · The Sims 4 `1.130.84.1020` · CPython 3.7 · C++23 / AVX2

1. 退出游戏，下载并核验正式版 ZIP。把解压后的 **SimTurbo** 文件夹直接放进 **Mods**，不要再套一层。
2. 在游戏选项 → 其他中，启用「自定义内容与模组」和「允许脚本模组」，重启游戏。
3. 进入家庭，按 **Ctrl + Shift + C** 输入 `simturbo.status`，查看当前引擎。处理器不支持 AVX2 时仍可使用 Python 加速层。

```text
Documents\Electronic Arts\The Sims 4\Mods\SimTurbo\
├── SimTurbo_L1.ts4script
├── simturbo_native_x64.pyd
├── SimTurbo_L1.cfg
└── SimTurbo_Profiler.ts4script    # 可选性能分析器
```

<details>
<summary><strong>控制台命令与模组共存</strong></summary>

| 命令 | 用途 |
| --- | --- |
| `simturbo.status` | 查看加速状态、版本及模块开关。 |
| `simturbo.l1 on` / `simturbo.l1 off` | 在同一存档中切换加速，对比前后表现。 |
| `simturbo.l1 save_on` / `simturbo.l1 save_off` | 将总开关设置保存到下次启动。 |
| `simturbo.mod <id> on` / `simturbo.mod <id> off` | 切换单项功能。可用 `simturbo.modules` 查看 ID。 |
| `simturbo.topk <1–12>` | 设置同类家具候选数上限。 |
| `simturbo.diag` | 查看时间轴卡顿干预记录。 |
| `simprof.status` / `simprof.dump` | 查看耗时或导出报告，需要性能分析器。 |

**用自己的存档对比**

安装可选性能分析器后，在同一地段、相同游戏速度下分别使用 `simturbo.l1 off` 和 `simturbo.l1 on`，再用 `simprof.dump` 导出两个阶段的记录。

遇到 SFU 或 Simulation Timeline Unclogger，SimTurbo 会尝试让出重叠的调度功能。怀疑有冲突时，用存档副本逐个启用模组排查。

</details>

## v1.1.0 新功能

游戏兼容性检查全程离线。新版提醒是可选组件，只有你同意后才会联网。

将 SimTurbo 文件夹直接放在 Mods 下。启动时，[本地检查器](src/simturbo_l1/compat.py) 会先核对 94 项游戏脚本契约，再决定是否加载原生库。检测到差异时，本次运行跳过相关优化。找不到游戏归档或 Python ABI 不匹配时，停用加速。用 `simturbo.compat` 或同目录的 `SimTurbo_Compatibility.json` 查看结果。通过检查不保证所有存档和其他模组都能兼容。

需要新版提醒时，把 Optional 里的 [SimTurbo_UpdateChecker.ts4script](src/simturbo_updates/) 放到主脚本旁边。进入家庭后自行选择是否开启。同意后每 24 小时最多通过 HTTPS 查询一次 GitHub 最新正式版。GitHub 可见 IP 和常规请求头，不发送存档、账号凭据或模组列表。可以查看发布页、明天提醒或跳过该版，不会自动下载或安装。移除可选组件即可保持离线。

上次 94 项全部通过，且游戏版本、游戏归档元数据、SimTurbo 版本与检查规则未变时，下次启动直接复用结果。报告缺失、损坏或上次未通过时自动完整检查。想强制重查，退出游戏后仅删除 `SimTurbo_Compatibility.json` 即可。

`simturbo.help` · `simturbo.status` · `simturbo.modules` · `simturbo.stats` · `simturbo.counters` · `simprof.status`

`simturbo.updates status` · `simturbo.updates on` · `simturbo.updates off` · `simturbo.updates check` · `simturbo.updates skip` · `simturbo.updates unskip`

`SimTurbo_Updates.json` · [GitHub API](https://api.github.com/repos/SupersetFish/SimTurbo/releases/latest)

## 实测数据

<details>
<summary><strong>展开游戏内实测记录</strong></summary>

> **测试平台**：AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · 《模拟人生 4》`v1.130.84.1020`（全 118 DLC + 58 个脚本模组）。

| 实机测试场景 | 观测指标 | EA 原版基线 | 启用 SimTurbo | 实测改善 |
| :--- | :--- | ---: | ---: | :--- |
| **同存档实时热切换 A/B（L1 Python 阶段）** | `Zone.update` 平均帧耗时 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **同存档实时热切换 A/B（L1 Python 阶段）** | `>= 33 ms` 帧占比 | `28.3%` | **`11.3%`** | **卡顿帧减少 60.1%** |
| **同存档实时热切换 A/B（L1 Python 阶段）** | `clear_all_caches` 频次 | `191.1 次/秒` | **`104.1 次/秒`** | **失效频次降 45.5%** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 1倍速（`NORMAL`）最差单帧峰值 | `8,878.2 ms` | **`698.0 ms`** | **峰值卡顿降 12.7×** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 严重阻塞帧密度（`>= 500 ms`） | `0.158%`（122 帧） | **`0.018%`**（10 / 54,207 帧） | **阻塞帧占比约降低 89%** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 广播器跳过无效空间配对 | `0` | **`1,479,008 对`** | **移出前 6 CPU 热点** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 空预约快路径命中 / 剪枝候选数 | `0` / `0` | **`5,636,654`** / **`177,971`** | **零预约对象分配** |
| **住宅地段（26 分钟，20,775 活跃帧）** | 全程 / 1倍速 `Zone.update` 均耗时 | — | **`6.11 ms` / `2.98 ms`**（`P50 < 2 ms`） | **`>= 33 ms` 帧仅 3.1%** |

</details>

<details>
<summary><strong>v1.0.1 的 19 项微基准</strong></summary>

这组历史数据只测单个函数。J 项仅测理想分支，当前测试还单独计时带兼容检查的实际包装函数。

| 基准项 | 测试负载 | 原版 / Py 基线 | SimTurbo `v1.0.1` | 加速倍率 |
| :--- | :--- | ---: | ---: | :---: |
| **Bench A** | `configparser.read` 高频重复读取（×1,500） | `669.8 ms` | **`7.7 ms`** | **87.2×** |
| **Bench B** | `@cached_test` 装饰器分发（×60k） | `31.7 ms` | **`15.0 ms`** | **2.11×** |
| **Bench C** | `Broadcaster` 空间筛查（1,525 物体 × 30 广播 × 20） | `170.2 ms` | **`27.3 ms`** | **6.23×** |
| **Bench D** | 同款家具 Top-K 剪枝（500 物体 × 50，常驻 SoA） | `30.5 ms`（Py） | **`0.74 ms`**（热态 `0.58 ms`） | **41.1× – 52.7×** |
| **Bench E** | 大型地段 Top-K 剪枝（3,500 物体 × 20，常驻 SoA） | `93.8 ms`（Py） | **`2.42 ms`** | **38.8×** |
| **Bench F** | `PostureGraph` A* 1000×1000 启发预计算（AVX2） | `130.3 ms` | **`0.42 ms`** | **312×** |
| **Bench G** | `CallableTestList.__call__`（×100k） | `46.4 ms` | **`18.4 ms`** | **2.53×** |
| **Bench H** | `Posture.is_valid_target` 快路径（×100k） | `17.5 ms` | **`11.6 ms`** | **1.51×** |
| **Bench I** | `enumdict.items` 原生迭代（×100k） | `56.1 ms` | **`27.8 ms`** | **2.01×** |
| **Bench J** | 仅测空预约分支，不含插件包装与统计开销 (×50k) | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT 描述符（×200k） | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` 原生短路（×200k） | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` 原生 A* 搜索（120 节点 × 400） | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 四帧合一评估（×150k） | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 双精度插值（×300k） | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | 热路径四件套（Tags / Avail / Desire / Event ×200k） | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP（×150k） | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances`（20 互动 × 60k） | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` 记忆化（×150k） | `88.1 ms` | **`16.9 ms`** | **5.21×** |

</details>

## 加速原理

SimTurbo 给小人挑家具时先缩小候选范围，跳过距离过远的范围效果，再用 C++23 批量计算寻路距离。它不会改写 `Game/Bin` 里的游戏文件。

```mermaid
flowchart TB
    Game["The Sims 4 · CPython 3.7"] --> Check["SimTurbo · compatibility check"]
    Check --> Python["Python hooks"]
    Check --> Native["C++23 · AVX2"]
    Python --> UI["Console & diagnostics"]
    Native --> Space["Spatial filters & pathfinding"]
    Native --> Cache["Caches & interaction tests"]
    Native --> Clock["Pacing & timeline monitor"]
```

<details>
<summary><strong>架构图与原生模块</strong></summary>

| 原生模块（`native/`） | 职责范围 | 关键实现 |
| :--- | :--- | :--- |
| [CPythonAbi.ixx](native/CPythonAbi.ixx) | 零外部头文件依赖的 CPython 3.7 x64 ABI 绑定 | RAII `PyRef`、`GilReleaseGuard`、`PyBufferGuard` |
| [SpatialKernel.ixx](native/SpatialKernel.ixx) | 广播器批量空间剔除、Top-K 桶剪枝、三维点集最小距离 | **AVX2 256-bit SIMD**、**释放 GIL 执行**、$O(N)$ `std::nth_element` |
| [LotSpatialRegistry.ixx](native/LotSpatialRegistry.ixx) | 零封送常驻 SoA 地段空间注册表 | 增量脏位同步、销毁槽位回收 |
| [PostureHeuristic.ixx](native/PostureHeuristic.ixx) | `PostureGraph` 左右向 A* 启发批量预计算 | 直接提取对象坐标 + AVX2 可采纳距离下界 |
| [FastGraphSearch.ixx](native/FastGraphSearch.ixx) | `algos.shortest_path_gen` 原生图搜索替代 | C++23 二叉最小堆 + 原生 `Path` 迭代器 |
| [FastCache.ixx](native/FastCache.ixx) | 接管 `@cached_test`（302 类）与 `@cached`（67 函数） | 原生 `tp_call`、`WeakSet` 管理、全局版本号直比 |
| [FastDispatch.ixx](native/FastDispatch.ixx) | 高频回调、属性描述符与复合测试原生加速 | 栈快照 `CallableTestList`、256 槽 `Age` LUT、原生 `CompoundTestList.run_tests` |
| [FastEvalKernel.ixx](native/FastEvalKernel.ixx) | 10 项核心评估、数学插值与事件快路径 | 内联四帧合一 `Resolver.__call__`、`TestSetInstance.__new__`、双精度 `LinearCurve.get` |
| [FastAopPipeline.ixx](native/FastAopPipeline.ixx) | 互动枚举、AOP 构造与姿势交集记忆化 | 池化单元素 C 迭代器、`PyWeakref_NewRef`、4096 项静态过滤缓存、8192 项 `FastPairMemo` |
| [TimelineEngine.ixx](native/TimelineEngine.ixx) | 自适应时间片节拍器与确定性死锁卫士 | QPC 非对称 EWMA、1.5 s VIP 爆发窗、防饿死脉冲、16 槽诊断环 |

</details>

<details>
<summary><strong>采样记录与性能瓶颈</strong></summary>

即使在旗舰级桌面平台上（如 Ryzen 7 9800X3D、RTX 5080、32 GB 内存），《模拟人生 4》在大型地段或重度模组环境下仍常出现模拟市民长时间停滞、取消指令响应迟缓与高倍速帧率剧烈抖动等现象。

其根本瓶颈源于架构约束：**整个 Gameplay 模拟核心运行在单个受 GIL 约束的内嵌 CPython 3.7.0 线程上**。通过低开销帧遥测（`Zone.update`）与 `_lsprof` 深度剖析对全 118 DLC 存档下的科珀代尔高中（3,640+ 物体、20+ 模拟市民）进行实机采样，结果显示：**单次 20 秒窗口内即产生 61,039,480 次 Python 函数调用（单核约 305 万次/秒）**。

采样数据定位出七大核心结构性瓶颈：

#### 1. 同类家具 $O(N)$ 全量暴力评估（占模拟总 CPU 的 43.7% – 59.6%）
当 NPC 执行 `FullAutonomy._run_gen` 决策时，引擎会遍历并评分地段上所有同类物体（即便存在数十张属性完全相同的课桌、椅子或电脑）。实机记录单次自主请求最高评分达 **1,972 个候选物体**，单次调用峰值阻塞高达 **2,909 ms**。

#### 2. 高频全局缓存失效（`clear_all_caches` 抖动）
虽然 300 余个测试类挂载了 `@cached_test` 缓存装饰器，但常规状态变更、统计量通知、事件派发乃至鼠标悬停刷新 Tooltip 均会触发 `clear_all_caches()`，实机频率高达 **103 – 191 次/秒**。缓存项在写入数毫秒后即被清空，`caches.py:133(wrapper)` 20 秒内空转 **330,779 次**（累计耗时 **7.15 s**）。

#### 3. 姿势图 $O(N \times M)$ 距离估算与纯 Python A* 搜索
姿势切换期间，`PostureGraphService` 在 Python 循环中高频调用 `_pathing.estimate_distance_between_multiple_points`（**6,238 次 / 20 s**，居自耗时首位），同时 `algos.shortest_path_gen` 在纯 Python 中维护优先队列执行 A*/Dijkstra 搜索（**累计 3.58 s / 20 s**）；`PostureScoring.build_relationship_bonuses` 亦在无空间缓存下反复遍历全场模拟市民。

#### 4. 微热路径上的解释器栈帧与对象分配膨胀
大量底层仅需数条机器指令的读取与判定操作被实现为多层 Python 描述符、生成器与临时集合：

| 实机 20 秒采样热点 | 20 秒调用次数 | EA 原版实现开销来源 |
| :--- | ---: | :--- |
| `Sim.sim_info`、`.species`、`.age`、`Enum.__call__` | **5,200,000+** | 多跳 `@property` / `Field` 描述符与 Python 枚举构造 |
| `sims4.utils.classproperty.__get__` | **1,057,656** | 每次访问类属性均在解释器层建帧转发 |
| `BaseObject.ref` + `AffordanceObjectPair.target` | **1,148,801** | 无回调弱引用仍强制经过 `protected_callback(None)` 包装 |
| `SuperInteraction.potential_interactions` | **740,839** | 仅为产出单个 AOP 而创建 Python 生成器与 5 层调用栈 |
| `sims4.math.LinearCurve.get` | **635,016** | 纯 Python 循环与元组解包执行分段线性插值 |
| `ScriptObject.super_affordances` | **542,384** | 每次重建 `itertools.chain` 并逐个调用 `is_affordance_available` |
| `CallableTestList.__call__` | **528,947** | 每次回调执行列表切片并创建生成器表达式 |
| `CompoundTestList.run_tests` + `Resolver.__call__` | **590,000+** | 4 层 Python 评估分发与数百万次 `TestResult.__bool__` 调用 |
| `AffordanceObjectPair.__init__` | **378,975** | 动态 Python `__init__` 为每个候选交互写入 14 项字典属性 |
| `ReservationMixin.may_reserve` | **高频空查询** | 物体无人预约时仍完整分配并立即丢弃 `ReservationHandler` |

#### 5. 广播器 $O(N \times B)$ 空间配对开销
`BroadcasterService._update` 需对全地段物体与活跃广播器（环境分、音响、气味、增益等）执行 Python 层距离检测，在大型地段上呈二次方增长。

#### 6. 第三方脚本模组的同步磁盘 I/O 热点
部分大型玩法模组在高频互动测试回调中反复执行 `configparser.read()`。实机捕获单一模组在 **15 秒内同步读盘 1,784 次**，单点耗费 **2.08 s（近 30% 活跃模拟帧时间）**。

#### 7. 静态时间片分配与缺少死锁保护
`TimeService.update` 向 `sim_timeline.simulate` 传递固定 `MAX_TIME_SLICE_MILLISECONDS` 预算，无法随真实帧耗动态收敛，也不区分玩家主动交互与后台 NPC 自主计算；当第三方协程陷入零模拟时间推进的活锁时，时间轴将持续阻塞且无法定位肇事模块。

</details>

<details>
<summary><strong>编译与测试源码</strong></summary>

使用 Windows x64、支持 C++23 模块的 MSVC 和 64 位 Python 3.7。测试库链接标准 Python，游戏加载的版本单独链接 `python37_x64.dll`。

- **测试覆盖** 本地测试包含 41 组功能检查。游戏脚本归档可用时，还会核验 94 项 EA v1.130 字节码契约。缺少游戏文件的 CI 会跳过这一步。原生库应与脚本包同目录，可用 `simturbo.stats` 查看实际加载路径。

```powershell
.\native\build_native.ps1
python .\tools\build.py

$env:SIMS4_DIR = "C:\Program Files\EA Games\The Sims 4"
$env:SIMTURBO_NATIVE_PYD = "$PWD\native\build\ci_test_simturbo_native_x64.pyd"
.\native\build_native.ps1 -PythonDllName python37.dll `
    -OutPydPath $env:SIMTURBO_NATIVE_PYD

python .\tests\test_simturbo_all.py
python .\tests\test_notifications.py
python .\tests\bench_native.py
Remove-Item Env:SIMTURBO_NATIVE_PYD
```

</details>

## 小人坐下了，文档搬家了

EA 让我的小人花一下午决定坐哪儿。微软倒是很果断，没问我就替「文档」选好了住处。于是我各写了个工具。

如果小人终于坐下了，欢迎给 [SimTurbo](https://github.com/SupersetFish/SimTurbo) 点颗星。想把 Windows 用户文件夹搬回本机，也可以看看 [Fuck-OneDrive](https://github.com/SupersetFish/Fuck-OneDrive)，帮上忙的话也请给它点颗星。点星免费，不用等套件打折。

## 开发与贡献

**[SupersetFish](https://github.com/SupersetFish)** · 项目负责人，负责实机测试和版本发布决策

**AI 辅助开发**

- **[Gemini 4 Neon](https://github.com/gemini-code-assist)** (Google Antigravity) · 初版 C++23 与 AVX2 加速引擎、性能分析器及回归测试
- **[GPT-6.3 Astra](https://github.com/codex)** (OpenAI Codex) · 独立审计、性能优化、兼容性检查、更新提醒和发布验证

## 免责声明与开源许可

- 本项目为独立社区开源性能优化项目，与 Electronic Arts Inc. 或 Maxis 无任何隶属或授权关系；仓库不包含任何受版权保护的游戏原始资产或二进制文件。
- 采用 [MIT License](LICENSE) 开源许可协议。
