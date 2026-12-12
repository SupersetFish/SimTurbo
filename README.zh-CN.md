<div align="center">

# SimTurbo

**面向《模拟人生 4》（*The Sims 4*）的 C++23 + AVX2 原生模拟运行时加速器**

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml)
[![C++23](https://img.shields.io/badge/C%2B%2B23-Named%20Modules%20%2B%20AVX2-00599C?style=flat-square&logo=cplusplus&logoColor=white)](#架构与原生模块)
[![Target](https://img.shields.io/badge/The%20Sims%204-v1.130%20%7C%20CPython%203.7%20x64-16a34a?style=flat-square)](#安装与使用)
[![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · **简体中文** · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

</div>

---

## 项目概述

**SimTurbo** 是一个开源、零入侵的《模拟人生 4》（Windows x64）原生模拟性能加速器。它将游戏核心 Python 模拟循环中开销最高的热路径重构并编译为 **C++23 + AVX2 原生 CPython 3.7 扩展**（`simturbo_native_x64.pyd`）。

与仅调节时间片参数或基于超时强制清除元素的传统脚本修复不同，SimTurbo 直接针对模拟卡顿的计算根源进行底层治理：降低大型地段的算法复杂度、消除每分钟数百万次 Python 解释器栈帧与临时对象分配，并提供基于硬件单调时钟的闭环自适应节拍器与支持肇事模组溯源的确定性死锁卫士。

- **零二进制修改**：不触碰 `Game/Bin` 下的任何官方可执行文件或动态库。
- **云端公开构建与防篡改签名**：Release 二进制采用 `/MT` 静态链接运行库（零额外 `MSVCP140.dll` 依赖），由 GitHub Actions 官方服务器直接从公开源码自动编译并通过 [Build Provenance Attestation](https://github.com/SupersetFish/SimTurbo/attestations) 密码学签名（可使用 `gh attestation verify SimTurbo_v1.0.1.zip --repo SupersetFish/SimTurbo` 验真）。
- **严格语义等价**：通过 75 项 EA `v1.130` 真实字节码契约校验与 19 组功能/审计回归/零引用泄漏测试，不删减任何游戏机制。
- **全语言版本兼容**：完全工作于引擎内部符号层，不含任何 STBL 文本覆盖，原生兼容《模拟人生 4》全部 18 种官方语言版本；控制台反馈自动适配简体中文、繁體中文、English、日本語与한국어。
- **运行时无损热切换**：随时可通过 `simturbo.l1 off` / `simturbo.l1 on` 在原生加速与 EA 原版实现间无损切换，便于同场景实测对比。

---

## 根因分析：《模拟人生 4》模拟卡顿的底层技术剖析

即使在旗舰级桌面平台上（如 Ryzen 7 9800X3D、RTX 5080、32 GB 内存），《模拟人生 4》在大型地段或重度模组环境下仍常出现模拟市民长时间停滞、取消指令响应迟缓与高倍速帧率剧烈抖动等现象。

其根本瓶颈源于架构约束：**整个 Gameplay 模拟核心运行在单个受 GIL 约束的内嵌 CPython 3.7.0 线程上**。通过低开销帧遥测（`Zone.update`）与 `_lsprof` 深度剖析对全 118 DLC 存档下的科珀代尔高中（3,640+ 物体、20+ 模拟市民）进行实机采样，结果显示：**单次 20 秒窗口内即产生 61,039,480 次 Python 函数调用（单核约 305 万次/秒）**。

采样数据定位出七大核心结构性瓶颈：

### 1. 同类家具 $O(N)$ 全量暴力评估（占模拟总 CPU 的 43.7% – 59.6%）
当 NPC 执行 `FullAutonomy._run_gen` 决策时，引擎会遍历并评分地段上所有同类物体（即便存在数十张属性完全相同的课桌、椅子或电脑）。实机记录单次自主请求最高评分达 **1,972 个候选物体**，单次调用峰值阻塞高达 **2,909 ms**。

### 2. 高频全局缓存失效（`clear_all_caches` 抖动）
虽然 300 余个测试类挂载了 `@cached_test` 缓存装饰器，但常规状态变更、统计量通知、事件派发乃至鼠标悬停刷新 Tooltip 均会触发 `clear_all_caches()`，实机频率高达 **103 – 191 次/秒**。缓存项在写入数毫秒后即被清空，`caches.py:133(wrapper)` 20 秒内空转 **330,779 次**（累计耗时 **7.15 s**）。

### 3. 姿势图 $O(N \times M)$ 距离估算与纯 Python A* 搜索
姿势切换期间，`PostureGraphService` 在 Python 循环中高频调用 `_pathing.estimate_distance_between_multiple_points`（**6,238 次 / 20 s**，居自耗时首位），同时 `algos.shortest_path_gen` 在纯 Python 中维护优先队列执行 A*/Dijkstra 搜索（**累计 3.58 s / 20 s**）；`PostureScoring.build_relationship_bonuses` 亦在无空间缓存下反复遍历全场模拟市民。

### 4. 微热路径上的解释器栈帧与对象分配膨胀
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

### 5. 广播器 $O(N \times B)$ 空间配对开销
`BroadcasterService._update` 需对全地段物体与活跃广播器（环境分、音响、气味、增益等）执行 Python 层距离检测，在大型地段上呈二次方增长。

### 6. 第三方脚本模组的同步磁盘 I/O 热点
部分大型玩法模组在高频互动测试回调中反复执行 `configparser.read()`。实机捕获单一模组在 **15 秒内同步读盘 1,784 次**，单点耗费 **2.08 s（近 30% 活跃模拟帧时间）**。

### 7. 静态时间片分配与缺少死锁保护
`TimeService.update` 向 `sim_timeline.simulate` 传递固定 `MAX_TIME_SLICE_MILLISECONDS` 预算，无法随真实帧耗动态收敛，也不区分玩家主动交互与后台 NPC 自主计算；当第三方协程陷入零模拟时间推进的活锁时，时间轴将持续阻塞且无法定位肇事模块。

---

## 核心技术方案

SimTurbo 从三个工程层级协同解决上述瓶颈：

1. **算法复杂度削减**：以常驻 SoA 空间注册表 + 同款家具 $O(N)$ `nth_element` Top-K 空间剪枝、AVX2 广播器批量空间剔除、姿势图 A* 可采纳欧氏+楼层惩罚下界、空预约 $O(1)$ 直通路径、选角过滤器廉价条件前置重排，以及基于 `(mtime, size)` 的透明 `configparser` 缓存，直接消除大量冗余计算。
2. **CPython 3.7 原生 C++23 提权**：将 10 个 C++23 命名模块（`.ixx`）编译为单一 x64 扩展（`simturbo_native_x64.pyd`，含 48 项导出接口）。利用自定义 `PyTypeObject` 描述符（`tp_call` / `tp_descr_get` / `tp_iternext`）、对象池、256 槽 $O(1)$ 枚举直映表与释放 GIL 的 AVX2 数值核，显著削减解释器开销并确保引用计数零泄漏。
3. **闭环时间轴控制与确定性诊断**：内置基于 Windows `QueryPerformanceCounter` 的非对称 EWMA 自适应节拍器（含 1.5 s 玩家指令 VIP 爆发窗与防饿死周期脉冲），结合按 `(timeline_id, head_handle_id, sim_now_ticks)` 追踪零推进不变量的确定性死锁卫士，调用官方 `Timeline.hard_stop` 安全隔离死锁元素，并通过 `simturbo.diag` 报告肇事模组与协程名。

---

## 架构与原生模块

```mermaid
flowchart TB
    Game["The Sims 4 (CPython 3.7.0 x64 模拟主循环)"] --> Bridge["simturbo_l1 桥接层与异常熔断器"]
    Bridge --> Native["simturbo_native_x64.pyd (10 个 C++23 命名模块 / AVX2 / 48 项导出)"]
    Bridge --> Coexist["双向软检测共存层 (SFU v3 / Unclogger)"]

    subgraph NativeCore["C++23 + AVX2 原生运行时"]
        M1["SpatialKernel + LotSpatialRegistry (常驻 SoA + AVX2 SIMD)"]
        M2["PostureHeuristic + FastGraphSearch (可采纳 A* 下界 + C++ 二叉堆)"]
        M3["FastCache + FastDispatch (原生 tp_call + 256 槽枚举 LUT)"]
        M4["FastEvalKernel (四帧合一 Resolver + LinearCurve + HotPack)"]
        M5["FastAopPipeline (零生成器 AOP 工厂 + 静态过滤缓存 + PairMemo)"]
        M6["TimelineEngine (QPC EWMA 节拍控制器 + 确定性死锁卫士)"]
    end

    Native --> M1
    Native --> M2
    Native --> M3
    Native --> M4
    Native --> M5
    Native --> M6
    M6 --> Diag["simturbo.diag (16 槽坏 Mod 诊断环)"]
```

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

---

## 实测性能数据

> **测试平台**：AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · 《模拟人生 4》`v1.130.84.1020`（全 118 DLC + 58 个脚本模组）。

### A. 实机游戏内长测遥测对比

| 实机测试场景 | 观测指标 | EA 原版基线 | 启用 SimTurbo | 实测改善 |
| :--- | :--- | ---: | ---: | :--- |
| **同存档实时热切换 A/B（L1 Python 阶段）** | `Zone.update` 平均帧耗时 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **同存档实时热切换 A/B（L1 Python 阶段）** | `>= 33 ms` 帧占比 | `28.3%` | **`11.3%`** | **卡顿帧减少 60.1%** |
| **同存档实时热切换 A/B（L1 Python 阶段）** | `clear_all_caches` 频次 | `191.1 次/秒` | **`104.1 次/秒`** | **失效频次降 45.5%** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 1倍速（`NORMAL`）最差单帧峰值 | `8,878.2 ms` | **`698.0 ms`** | **峰值卡顿降 12.7×** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 严重阻塞帧密度（`>= 500 ms`） | `0.158%`（122 帧） | **`0.018%`**（10 / 54,207 帧） | **密度降低 18×** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 广播器跳过无效空间配对 | `0` | **`1,479,008 对`** | **移出前 6 CPU 热点** |
| **科珀代尔高中（3,642 物体，54 分钟长测）** | 空预约快路径命中 / 剪枝候选数 | `0` / `0` | **`5,636,654`** / **`177,971`** | **零预约对象分配** |
| **住宅地段（26 分钟，20,775 活跃帧）** | 全程 / 1倍速 `Zone.update` 均耗时 | — | **`6.11 ms` / `2.98 ms`**（`P50 < 2 ms`） | **`>= 33 ms` 帧仅 3.1%** |

### B. 19 项可复现 CPython 3.7.0 微基准测试（`v1.0.1`）

均运行于游戏内嵌 CPython 3.7.0 解释器，可通过 `tests/test_simturbo_all.py` 完整复现：

| 基准项 | 测试负载（精确语义等价验证通过） | 原版 / Py 基线 | SimTurbo `v1.0.1` | 加速倍率 |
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
| **Bench J** | `ReservationMixin.may_reserve` 空预约直通（×50k） | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT 描述符（×200k） | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` 原生短路（×200k） | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` 原生 A* 搜索（120 节点 × 400） | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 四帧合一评估（×150k） | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 双精度插值（×300k） | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | 热路径四件套（Tags / Avail / Desire / Event ×200k） | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP（×150k） | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances`（20 互动 × 60k） | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` 记忆化（×150k） | `88.1 ms` | **`16.9 ms`** | **5.21×** |

> 全部 48 项原生导出均通过 5,000 – 10,000 次循环的 CPython 引用计数归零校验（无内存泄漏）。微基准衡量独立子系统吞吐提升，整帧实际改善幅度取决于地段密度、第三方模组数量与 CPU 单核性能。

---

## 安装与使用

### 运行环境要求
- Windows 10 / 11（64 位），采用 `/MT` 静态链接零运行库依赖；推荐支持 AVX2 指令集的处理器（Intel Haswell 2013+ / AMD Ryzen 全系），若检测到旧款非 AVX2 处理器将通过运行时 CPUID 安全回退至纯 Python 加速层而不崩溃
- 《模拟人生 4》（支持全部 18 种官方语言版本）

### 安装步骤
1. 前往 [Releases 页面](https://github.com/SupersetFish/SimTurbo/releases/latest) 下载 `SimTurbo_v1.0.1.zip`。
2. 解压至 `文档\Electronic Arts\The Sims 4\Mods\`，确保 `.ts4script` 与 `.pyd` 位于 `Mods` 下**最多 1 层子文件夹内**：
   ```text
   文档\Electronic Arts\The Sims 4\Mods\
   └── SimTurbo\
       ├── SimTurbo_L1.ts4script          # 主加速引擎
       ├── simturbo_native_x64.pyd        # C++23 + AVX2 原生扩展（须与 .ts4script 同目录）
       ├── SimTurbo_L1.cfg                # 配置文件
       └── SimTurbo_Profiler.ts4script    # [可选] 性能遥测与 cProfile 剖析器
   ```
3. 删除 `文档\Electronic Arts\The Sims 4\localthumbcache.package`。
4. 启动游戏，确认游戏选项中已启用 **“自定义内容和模组”** 与 **“脚本模组”**。

### 游戏内控制台命令（`Ctrl + Shift + C`）

| 命令 | 说明 |
| :--- | :--- |
| `simturbo.status` | 查看版本号、原生模块状态、EWMA 动态节拍预算、死锁卫士统计与 SoA 命中率 |
| `simturbo.diag` | 查看确定性死锁卫士熔断历史，输出肇事模组名、元素类型与内部协程/回调函数名 |
| `simturbo.l1 off` / `on` | 运行时热关闭或热开启加速，无损还原 EA 原版实现以进行同场景对比 |
| `simturbo.l1 save_on` / `save_off` | 切换总开关并持久化写入 `SimTurbo_L1.cfg` |
| `simturbo.mod <模块名> on\|off` | 单独热切换指定子模块 |
| `simturbo.topk <1-12>` | 调整同款家具 Top-K 保留数量（默认 NPC `3` / 玩家 `4`） |
| `simprof.dump` / `simprof.cprof 15` | （可选 Profiler）导出当前帧报告或执行 15 秒 `_lsprof` 采样至 `SimTurbo_Reports/` |

---

## 兼容性与共存机制

SimTurbo `v1.0.1` 为独立一体化方案，推荐单独挂载使用。若同时存在其他时间轴调度类模组，内置双向软检测会在任意加载顺序下自动避让：

| 模组组合 | SimTurbo 自动行为 | `simturbo.status` 状态标识 |
| :--- | :--- | :--- |
| **仅安装 SimTurbo（推荐）** | 全部 15 个子模块与 45 项原生导出全速接管 | `pacing_controller=ON(OK)` · `timeline_guard=ON(OK)` |
| **与 Simulation Flow Unleashed (SFU v3) / Simulation Lag Fix 共存** | `pacing_controller` 自动让出 `TimeService.update`，其余 C++23 引擎正常加速 | `pacing_controller=ON(COEXIST(SFU))` |
| **与 Simulation Timeline Unclogger 共存** | `timeline_guard` 自动让出 `Timeline.simulate`，其余 C++23 引擎正常加速 | `timeline_guard=ON(COEXIST(Unclogger))` |
| **MCCC / WW / 各类大型玩法大修** | 完全兼容；透明 `configparser` 缓存可同步消除第三方模组的高频读盘开销 | 全模块 `OK` |

---

## 从源码构建与验证

### 环境准备
- Windows 10/11 x64 与 Visual Studio 2022 / 2026（MSVC x64 C++23 模块工具链）
- Python 3.7.0 x64（或游戏内嵌 `python37_x64.dll`），用于打包 `.ts4script` 与执行字节码契约校验

```powershell
# 1. 编译 C++23 + AVX2 原生扩展（严格 /W4 /WX，0 警告；可独立编译，无需游戏目录）
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1

# 2. 编译打包 .ts4script 与默认配置文件至 dist/
python .\tools\build.py

# 3. 执行四阶段全量校验（AST 静态检查 + 75 项 EA 字节码契约 + 18 组单测 + 19 项微基准）
$env:SIMS4_DIR = "C:\Program Files\EA Games\The Sims 4"
python .\tests\test_simturbo_all.py
```

---

## 免责声明与开源许可

- 本项目为独立社区开源性能优化项目，与 Electronic Arts Inc. 或 Maxis 无任何隶属或授权关系；仓库不包含任何受版权保护的游戏原始资产或二进制文件。
- 采用 [MIT License](LICENSE) 开源许可协议。
