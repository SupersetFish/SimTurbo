# SimTurbo

<div align="center">

**面向《模拟人生 4》（The Sims 4）的 C++23 + AVX2 原生模拟引擎加速器（All-in-One）**

[![Version](https://img.shields.io/badge/version-v1.0.0-2563eb?style=for-the-badge)](https://github.com/SupersetFish/SimTurbo/releases/tag/v1.0.0)
[![C++23](https://img.shields.io/badge/C%2B%2B-23%20Modules%20%2B%20AVX2-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)](#三simturbo-架构与-10-大原生优化引擎)
[![Target](https://img.shields.io/badge/The%20Sims%204-v1.130%20%2F%20CPython%203.7%20x64-16a34a?style=for-the-badge)](#五安装与使用指南)
[![License](https://img.shields.io/badge/license-MIT-64748b?style=for-the-badge)](LICENSE)

*不糊胶水、不改游戏本体二进制、不删减游戏机制 —— 直接把 EA 十二年未动的核心 Python 模拟热路径降维重写为 C++23 原生代码。*

</div>

---

## 目录

- [一、为什么《模拟人生 4》会越玩越卡？（实机采样深度拆解）](#一为什么模拟人生-4会越玩越卡实机采样深度拆解)
- [二、为什么 SimTurbo 能实质性根治模拟卡顿？](#二为什么-simturbo-能实质性根治模拟卡顿)
- [三、SimTurbo 架构与 10 大原生优化引擎](#三simturbo-架构与-10-大原生优化引擎)
- [四、实机遥测与 19 项可复现性能压测数据](#四实机遥测与-19-项可复现性能压测数据)
- [五、安装与使用指南](#五安装与使用指南)
- [六、与社区模组的智能共存（SFU v3 / Unclogger）](#六与社区模组的智能共存sfu-v3--unclogger)
- [七、从源码构建与验证](#七从源码构建与验证)

---

## 一、为什么《模拟人生 4》会越玩越卡？（实机采样深度拆解）

即便在 **Ryzen 7 9800X3D + RTX 5080 + 32GB RAM** 这样的顶级硬件上，《模拟人生 4》依然频繁出现**“小人拿起盘子原地发呆 5 秒、取消动作迟迟不响、三倍速卡成幻灯片、复杂高校/豪宅地段掉帧冻屏”**。

很多人误以为这是显卡或内存不够，但真相恰恰相反：**《模拟人生 4》的整个 Gameplay 模拟核心运行在一个单线程、受 GIL 锁死的内嵌 CPython 3.7.0 解释器里**（俗称“一核有难，十五核围观”）。

我们编写了低开销内核级剖析器 `SimTurbo_Profiler`（基于 `Zone.update` 帧统计与 CPython `_lsprof` 深度热点采样），对 **118 全 DLC + 重度模组环境下的科珀代尔高中（3,640+ 物体、20+ 小人）** 进行实机取证，发现仅仅 **20 秒内**，EA 的单线程 Python 解释器就疯狂执行了 **6,103 万次函数调用（每秒超 300 万次）**！

造成模拟延迟（Simulation Lag）的 **7 大底层结构性元凶** 如下：

### 1. 同类家具 $O(N)$ 暴力全扫描（占总模拟 CPU 的 43.7% ~ 59.6%）
- **现象**：地段上摆着 40 张完全一样的课桌、30 把餐椅、20 台电脑，每次某个 NPC 触发 `FullAutonomy._run_gen` 思考下一步干什么，EA 都会把当前地段 **多达 1,972 个候选物体** 全部送进 Python 循环逐一枚举互动并评分。
- **后果**：单次自主决策峰值飙到 **2,909 ms（近 3 秒整帧冻结）**，直接导致全地段小人集体发呆。

### 2. 每秒上百次的“全局缓存雪崩”（`clear_all_caches` Storm）
- **现象**：EA 给 300+ 个测试类套了 `@cached_test` 装饰器试图缓存结果，但游戏里几乎任何风吹草动（事件派发、属性微变、甚至仅仅鼠标悬停更新 Tooltip）都会调用 `clear_all_caches()` —— 实机测得每秒清空 **103 ~ 191 次**！
- **后果**：刚填进缓存的数据几毫秒就被清空，`caches.py:133(wrapper)` 20 秒内空转 **330,779 次**，累计白白烧掉 **7.15 秒** CPU 时间。

### 3. 寻路姿势图 $O(N \times M)$ 距离轰炸与纯 Python A* 堆搜索
- **现象**：每当小人决定坐下、拿书或换姿势，`PostureGraphService` 的 A* 启发函数会以纯 Python 循环向 C++ 寻路网格 `_pathing.estimate_distance_between_multiple_points` 猛砸 **6,238 次 / 20s** 全量估算（高居自耗时榜第 1 名），配合 `algos.py:74(shortest_path_gen)` 的纯 Python 优先队列搜索，20 秒累计吃掉 **3.58 秒**；同时 `PostureScoring.build_relationship_bonuses` 在无任何空间缓存的情况下反复遍历全图小人。

### 4. 20 秒千万级的 Python 解释器栈帧爆炸
EA 将大量本该是 2 行 C 指针解引用的微操作写成了层层嵌套的 Python 描述符、生成器与动态集合：
| 实机 20 秒采样热点 | 20 秒调用次数 | EA 原版写法的问题 |
| :--- | ---: | :--- |
| `Sim.sim_info` / `species` / `age` + `Enum.__call__` | **5,200,000+** | 每次读取小人年龄/物种都经过多层 `@property` + `Field` + Python 枚举构造 |
| `sims4.utils.classproperty.__get__` | **1,057,656** | 每次访问类属性都在解释器层新建栈帧并转发 |
| `SuperInteraction.potential_interactions` | **740,839** | 每次仅产 1 个元素却强制创建 Python Generator 对象与 5 层调用栈 |
| `sims4.math.LinearCurve.get` | **635,016** | 纯数值线性插值用 Python 列表遍历 + 拆包循环完成 |
| `BaseObject.ref` + `AffordanceObjectPair.target` | **1,148,801** | 每次无回调弱引用仍强行包装 `protected_callback(None)` |
| `ScriptObject.super_affordances` | **542,384** | 每次都用 `itertools.chain` 重新遍历静态元组并逐个调 `is_affordance_available` |
| `CallableTestList.__call__` | **528,947** | 每次回调都做列表切片 + 启动生成器表达式（单点吃掉 34% 热点样本 CPU） |
| `CompoundTestList.run_tests` + `Resolver.__call__` | **590,000+** | 每项测试经历 4 层 Python 帧分发与数百万次 `TestResult.__bool__` |
| `AffordanceObjectPair.__init__` | **378,975** | 纯 Python `__init__` 逐项动态设置 14 个字典属性 |
| `ReservationMixin.may_reserve` | **高频空查询** | 95% 物体无人预约时仍完整构造 `ReservationHandler` 对象再立即丢弃 |

### 5. 广播器 $O(N \times B)$ 暴力距离配对
- **现象**：气味、音响、装饰环境分等 `Broadcaster` 每次 `_update` 都要让地段上每个物体和每个广播器在 Python 层做一次完整距离判定。物体越多，复杂度呈二次方膨胀。

### 6. 大型脚本模组的“同步硬盘风暴”
- **现象**：部分知名脚本模组在每次互动评分回调里反复调用 `configparser.read()` 同步读取同一份 `.ini` 配置文件。实机抓包曾记录某大型模组 **15 秒内同步读盘 1,784 次**，单这一项就吞掉了 **2.08 秒（近 30% 模拟帧）**！

### 7. 僵化的硬编码时间片与零保护的时间轴
- **现象**：EA 的 `TimeService.update` 对 `sim_timeline.simulate` 使用死板的固定 33ms 切片，不感知帧率抖动，也不区分玩家点击指令与后台 NPC 杂务；一旦某个模组协程出现零时间推进死循环，整个存档时间轴就会永久冻死，且游戏不会告诉你究竟是哪个 Mod 闯了祸。

---

## 二、为什么 SimTurbo 能实质性根治模拟卡顿？

社区传统模拟修复模组大多集中在**“调时间片参数”**或**“超时踢掉卡死元素”**，属于在单线程堵车时“调整红绿灯时长”，却无法减少每帧本身庞大的计算量。

**SimTurbo 采取彻底的底层工程路线 —— 直接减少 60% ~ 90% 的无用计算，并将剩余高频热点整体下沉至 C++23 + AVX2 原生机器码：**

1. **算法降维（砍掉冗余工作量）**：常驻内存的 SoA 空间注册表 + 同款家具 $O(N)$ `nth_element` Top-K 空间剪枝、AVX2 广播器四路 SIMD 批量剔除、姿势图 A* 可采纳欧氏+楼层下界直接替代 99% 的 C++ 寻路网格调用、空预约 $O(1)$ 直通、选角过滤器廉价条件前置重排、`configparser.read` 零盘透明缓存。
2. **原生 CPython C-API 降维打击（消灭千万级 Python 解释器开销）**：用 10 个现代 C++23 命名模块（`.ixx`）编译为原生 x64 扩展 `simturbo_native_x64.pyd`，通过自定义 CPython `PyTypeObject`、`tp_call`、`tp_descr_get`、`tp_iternext`、对象池与 256 槽 $O(1)$ 枚举查找表，彻底消除数百万次 Python 栈帧、生成器与临时对象分配，并在纯数值批处理段主动**释放 GIL**。
3. **闭环自适应调度 + 确定性死锁溯源（既快又稳）**：C++23 `QueryPerformanceCounter` 亚微秒硬件时钟驱动的非对称 EWMA 自适应节拍器 + 玩家指令 1.5s VIP 爆发窗 + NPC 10ms 切片隔离；配以按 `(timeline_id, head_handle_id, sim_now_ticks)` 追踪零时间推进不变量的确定性死锁卫士，**零误杀**且通过 `simturbo.diag` 精准指出肇事 Mod。
4. **100% 语义等价与零入侵安全保障**：
   - 不修改游戏 `Game/Bin` 目录任何官方文件；
   - 不削减玩家小人功能、不砍掉游戏玩法机制；
   - 所有子模块均内置**连续异常自动熔断器**与**游戏内一键无损热还原**（`simturbo.l1 off`）。

---

## 三、SimTurbo 架构与 10 大原生优化引擎

```mermaid
flowchart TB
    Game["The Sims 4 (CPython 3.7.0 x64 Single-Threaded Sim Loop)"] --> Entry["simturbo_l1 Python Bridge & Circuit Breaker"]
    Entry --> Native["simturbo_native_x64.pyd (10 C++23 Named Modules / AVX2 / 45 Exports)"]
    Entry --> Coexist["Smart Soft-Detection (COEXIST with SFU v3 / Unclogger)"]

    subgraph NativeCore["C++23 + AVX2 Native Core"]
        M1["SpatialKernel + LotSpatialRegistry (Persistent SoA + AVX2 SIMD)"]
        M2["PostureHeuristic + FastGraphSearch (A* Admissible Lower Bound + C++ Min-Heap)"]
        M3["FastCache + FastDispatch (Zero-Frame tp_call + 256-Slot Enum LUT)"]
        M4["FastEvalKernel (4-in-1 Resolver + LinearCurve + HotPack)"]
        M5["FastAopPipeline (Zero-Gen potential_interactions + Cached super_affordances + PairMemo)"]
        M6["TimelineEngine (QPC EWMA Pacing Controller + Deterministic Watchdog)"]
    end

    Native --> M1
    Native --> M2
    Native --> M3
    Native --> M4
    Native --> M5
    Native --> M6
    M6 --> Diag["simturbo.diag (16-Slot Culprit Ring Buffer)"]
```

### 原生 C++23 模块清单（`native/`）

| 模块文件 | 核心职责 | 关键技术 |
| :--- | :--- | :--- |
| [CPythonAbi.ixx](native/CPythonAbi.ixx) | 零外部头文件依赖的 CPython 3.7 x64 ABI 绑定 | RAII `PyRef`、`GilReleaseGuard`、`PyBufferGuard` |
| [SpatialKernel.ixx](native/SpatialKernel.ixx) | 广播器批量空间剔除、Top-K 桶剪枝、三维点集最小距离 | **AVX2 256-bit SIMD**、**释放 GIL**、$O(N)$ `std::nth_element` |
| [LotSpatialRegistry.ixx](native/LotSpatialRegistry.ixx) | 零封送地段常驻 SoA 空间注册表 | 增量脏标记同步、空槽回收、免去每帧 Python→C++ 拷贝 |
| [PostureHeuristic.ixx](native/PostureHeuristic.ixx) | `PostureGraph` 左右向 A* 启发批量预计算 | 直接读物体坐标，AVX2 计算可采纳欧氏+楼层惩罚下界 |
| [FastGraphSearch.ixx](native/FastGraphSearch.ixx) | 接管 `algos.shortest_path_gen` 底层图搜索 | 原生 C++23 二叉最小堆 + `Path` 对象直造迭代器 |
| [FastCache.ixx](native/FastCache.ixx) | 接管 `@cached_test`（302 类）与 `@cached`（67 函数） | 原生 `tp_call` + `WeakSet` + 版本号直比，绕过 Python 闭包 |
| [FastDispatch.ixx](native/FastDispatch.ixx) | 高频回调、属性描述符与复合测试原生化 | 栈快照 `CallableTestList`、零帧 `Sim.sim_info`/`species`/`age` 256 槽 LUT、`CompoundTestList.run_tests` |
| [FastEvalKernel.ixx](native/FastEvalKernel.ixx) | 10 项核心评估与数学热路径原生化 | `Resolver.__call__` 四帧合一内联直通、`TestSetInstance.__new__`、纯双精度 `LinearCurve.get`、零分配 `has_build_buy_tag` 等 |
| [FastAopPipeline.ixx](native/FastAopPipeline.ixx) | 互动枚举、AOP 构造与姿势交集记忆化 | 池化单元素 C 迭代器 + `PyWeakref_NewRef` 直造 AOP、4096 项静态过滤缓存、8192 项 `FastPairMemo` |
| [TimelineEngine.ixx](native/TimelineEngine.ixx) | 原创硬件时钟闭环节拍器 & 确定性死锁卫士 | `QueryPerformanceCounter` 非对称 EWMA + 1.5s 玩家 VIP 爆发窗 + 防饿死脉冲 + 16 槽坏 Mod 诊断环 |

---

## 四、实机遥测与 19 项可复现性能压测数据

> **测试硬件与游戏环境**：AMD Ryzen 7 9800X3D (16T) / NVIDIA RTX 5080 16GB / 32GB DDR5 / Windows 11 / The Sims 4 `v1.130.84.1020`（全 118 DLC + 58 个脚本模组重度实机存档）。

### A. 实机游戏内长测遥测对比（真实存档采集）

| 实机测试场景与阶段 | 关键指标 | 优化前（EA 原版基线） | 启用 SimTurbo 后 | 实测提升 |
| :--- | :--- | ---: | ---: | :--- |
| **同存档实时热切换 A/B（L1 阶段）** | `Zone.update` 平均帧耗时 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **同存档实时热切换 A/B（L1 阶段）** | `>=33ms` 掉帧卡顿比例 | `28.3%` | **`11.3%`** | **降低 60.1%** |
| **同存档实时热切换 A/B（L1 阶段）** | `clear_all_caches` 清空频次 | `191.1 次/秒` | **`104.1 次/秒`** | **减少 45.5%** |
| **科珀代尔高中 3,642 物体 54 分钟长测** | 1倍速（NORMAL）最惨单帧冻屏 | `8,878.2 ms`（近 9 秒） | **`698.0 ms`** | **峰值暴降 12.7×** |
| **科珀代尔高中 3,642 物体 54 分钟长测** | `>=500ms` 严重假死帧密度 | `0.158%`（122 帧） | **`0.018%`**（54,207 帧仅 10 帧） | **密度暴降 18×** |
| **科珀代尔高中 3,642 物体 54 分钟长测** | `Broadcaster._update` 累计跳过无效配对 | `0`（全量暴力计算） | **`1,479,008 对`** | **直接跌出耗时前 6 榜** |
| **科珀代尔高中 3,642 物体 54 分钟长测** | 空预约快路径命中 / 冗余家具剪枝 | `0` / `0` | **`5,636,654 次`** / **`177,971 个`** | **零额外对象分配** |
| **2-4-3 若叶森林 26 分钟 20,775 帧长测** | 全程 / 1倍速 `Zone.update` 平均耗时 | — | **`6.11 ms` / `2.98 ms`**（P50 `<2ms`） | **`>=33ms` 帧仅占 3.1%** |

### B. 19 项可复现 Python 3.7.0 引擎微基准压测（`v1.0.0` 实测）

全部基准均运行于游戏自带的 **CPython 3.7.0 x64** 解释器，可通过 `tests/test_simturbo_all.py` 一键复现：

| 基准项 | 测试负载（精确语义等价校验通过） | EA 原版 / Python 基线 | SimTurbo `v1.0.0` | 实测加速倍率 |
| :--- | :--- | ---: | ---: | :---: |
| **Bench A** | `configparser.read` 高频读盘（×1,500） | `669.8 ms` | **`7.7 ms`** | **87.2×** |
| **Bench B** | `@cached_test` 装饰器调用（×60k） | `31.7 ms` | **`15.0 ms`** | **2.11×** |
| **Bench C** | `Broadcaster` 空间筛选（1,525 物体 × 30 广播 × 20 轮） | `170.2 ms` | **`27.3 ms`** | **6.23×** |
| **Bench D** | 同类家具 Top-K 剪枝（500 物体 × 50 轮，常驻 SoA） | `30.5 ms`（Py） | **`0.74 ms`**（热态 `0.58 ms`） | **41.1× ~ 52.7×** |
| **Bench E** | 超大豪宅 Top-K 剪枝（3,500 物体 × 20 轮，常驻 SoA） | `93.8 ms`（Py） | **`2.42 ms`** | **38.8×** |
| **Bench F** | `PostureGraph` A* 1000×1000 启发预计算（AVX2） | `130.3 ms` | **`0.42 ms`** | **312×** |
| **Bench G** | `CallableTestList.__call__`（×100k） | `46.4 ms` | **`18.4 ms`** | **2.53×** |
| **Bench H** | `Posture.is_valid_target` 快路径（×100k） | `17.5 ms` | **`11.6 ms`** | **1.51×** |
| **Bench I** | `enumdict.items` 原生迭代（×100k） | `56.1 ms` | **`27.8 ms`** | **2.01×** |
| **Bench J** | `ReservationMixin.may_reserve` 空预约直通（×50k） | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT 描述符（×200k） | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` 原生双层短路（×200k） | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` 原生图搜索（120 节点 × 400） | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 四帧合一评估（×150k） | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 纯双精度插值（×300k） | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | 热路径四件套（Tags / Avail / Desire / Event ×200k） | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP（×150k） | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances`（20 互动 × 60k） | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` 记忆化（×150k） | `88.1 ms` | **`16.9 ms`** | **5.21×** |

> 全部 45 项 C++23 原生接口均通过 **5,000 ~ 10,000 次循环的 CPython 引用计数零泄漏校验**（`sys.getrefcount` 精确归零），以及 **75 项 EA `v1.130` 真实字节码签名契约校验**。

---

## 五、安装与使用指南

### 玩家快速安装（Windows x64，需支持 AVX2 指令集的 CPU）

1. 前往 [Releases 页面](https://github.com/SupersetFish/SimTurbo/releases/latest) 下载 `SimTurbo_v1.0.0.zip`。
2. 解压到你的《模拟人生 4》模组目录，**确保 `.ts4script` 与 `.pyd` 位于 `Mods` 下最多 1 层子文件夹内**：
   ```text
   文档\Electronic Arts\The Sims 4\Mods\
   └── SimTurbo\
       ├── SimTurbo_L1.ts4script          # 主加速引擎
       ├── simturbo_native_x64.pyd        # C++23 + AVX2 原生扩展（必须与 ts4script 同目录）
       ├── SimTurbo_L1.cfg                # 配置文件（支持自定义开关）
       └── SimTurbo_Profiler.ts4script    # [可选] 性能遥测与 cProfile 剖析器（不需要可删）
   ```
3. 删除 `文档\Electronic Arts\The Sims 4\localthumbcache.package`。
4. 启动游戏，确保游戏选项中已勾选 **“启用自定义内容和模组”** 与 **“已允许脚本模组”**。

### 游戏内控制台命令（按 `Ctrl + Shift + C` 打开）

| 命令 | 说明 |
| :--- | :--- |
| `simturbo.status` | 查看 `[SimTurbo v1.0.0]` 运行状态、原生引擎加载状态、节拍器 EWMA/预算/VIP 爆发次数与死锁卫士状态 |
| `simturbo.diag` | 查看确定性死锁卫士熔断记录，**精准溯源卡死时间轴的坏 Mod 模块名与协程函数** |
| `simturbo.l1 off` | **一键无损热关闭**，实时还原全部 EA 原版函数（方便同场景亲测 A/B 流畅度对比） |
| `simturbo.l1 on` | 一键热开启全部原生加速 |
| `simturbo.l1 save_on` / `save_off` | 切换并持久化写入 `SimTurbo_L1.cfg` |
| `simturbo.mod <模块名> on\|off` | 单独热开关任意子模块（如 `autonomy_pruner`、`pacing_controller`、`timeline_guard` 等） |
| `simturbo.topk <1-12>` | 实时调整同款家具空间 Top-K 保留数量（默认 NPC=3 / 玩家=4） |
| `simprof.dump` / `simprof.cprof 15` | （安装了可选 Profiler 时）立刻导出当前性能报告或采集 15 秒深度 `_lsprof` 热点快照至 `SimTurbo_Reports/` |

---

## 六、与社区模组的智能共存（SFU v3 / Unclogger）

SimTurbo `v1.0.0` 已具备**完整一站式能力**，**单挂即可独立运行，无需再额外搭配其他模拟修复模组**。

如果你希望保留原有模组组合，SimTurbo 内置**双向智能软检测（无论文件加载顺序先后）**：

| 已安装的社区模组 | SimTurbo 自动行为 | 控制台状态标识 |
| :--- | :--- | :--- |
| **仅安装 SimTurbo（推荐）** | 全部 15 个模块与 45 项 C++23 原生接口全速托管 | `pacing_controller=ON(OK)` / `timeline_guard=ON(OK)` |
| 同时装有 **Simulation Flow Unleashed (SFU v3)** / **Simulation Lag Fix** | `pacing_controller` 自动优雅让权，不触碰 `TimeService.update`，其余 C++23 引擎全速运行 | `pacing_controller=ON(COEXIST(SFU))` |
| 同时装有 **Simulation Timeline Unclogger** | `timeline_guard` 自动优雅让权，不触碰 `Timeline.simulate`，其余 C++23 引擎全速运行 | `timeline_guard=ON(COEXIST(Unclogger))` |
| **MCCC / WW / Education Overhaul / 各类玩法大修** | 零冲突兼容；通用 `configparser` 缓存还可顺带消除第三方模组的高频读盘卡顿 | 全模块正常加速 |

---

## 七、从源码构建与验证

### 环境要求
- Windows 10/11 x64
- Visual Studio 2022 / 2026（MSVC x64 C++23 工具链，支持 `/std:c++latest` 模块编译）
- 《模拟人生 4》安装目录（仅编译 `.ts4script` 与运行测试套件时需要，用于调用其内嵌 Python 3.7.0 与核验 EA 字节码契约）

### 构建步骤

```powershell
# 1. 独立编译 C++23 + AVX2 原生扩展（严格 /W4 /WX，0 警告 0 错误，无需游戏目录即可编译）
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1

# 2. 使用 Python 3.7 打包 .ts4script 与默认配置文件到 dist/
python .\tools\build.py

# 3. 运行四阶段全量校验（AST 静态检查 + 75 项 EA 字节码契约 + 18 组单测含零泄漏压测 + 19 项微基准）
$env:SIMS4_DIR = "C:\Program Files\EA Games\The Sims 4"
python .\tests\test_simturbo_all.py
```

---

## 免责声明与开源许可

- 本项目为社区开源性能优化模组，与 Electronic Arts Inc. 或 Maxis 无任何关联，仓库中不包含任何受版权保护的游戏原始资产或二进制文件。
- 本项目基于 [MIT License](LICENSE) 开源，欢迎提交 Issue、实机剖析报告与 Pull Request。
