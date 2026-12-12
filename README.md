<div align="center">

# SimTurbo

Reduce simulation lag on busy lots in *The Sims 4*.

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest) [![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml) [![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

**English** · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

**[↓ Download for Windows](https://github.com/SupersetFish/SimTurbo/releases/latest)**　·　[Install](#quick-start)　·　[Test results](#test-results)　·　[★ Star SimTurbo](https://github.com/SupersetFish/SimTurbo)

</div>

> [!IMPORTANT]
> Only download from [this repository’s Releases](https://github.com/SupersetFish/SimTurbo/releases/latest). A `.pyd` runs native code with the game’s permissions. Avoid mirrors and repacks.

<details>
<summary><strong>Verify the ZIP and native library with GitHub CLI</strong></summary>

Before installing, review the [source](src/), [native code](native/) and [build workflow](.github/workflows/ci-release.yml) at the release commit. With [GitHub CLI](https://cli.github.com/manual/gh_attestation_verify), run these commands in the download folder, then in the extracted folder. Replace `v1.1.0` with your version.

```powershell
$repo = "SupersetFish/SimTurbo"
$workflow = "$repo/.github/workflows/ci-release.yml"
$verify = @("--repo", $repo, "--signer-workflow", $workflow,
            "--deny-self-hosted-runners")

gh attestation verify .\SimTurbo_v1.1.0.zip @verify
```

Run the verifier in the extracted SimTurbo folder as well.

```powershell
gh attestation verify .\simturbo_native_x64.pyd @verify
```

Check that both results point to the expected release commit and workflow. If either check fails, stop. Provenance confirms the build’s origin. It cannot guarantee that the code is safe.

</details>

## How much faster was the simulation?

With the Python layer enabled, **average simulation time fell 49.1%** in a live comparison on one save. The share of updates taking at least 33 ms fell from **28.3% to 11.3%**.

![Zone.update 36.64 ms → 18.65 ms · ≥33 ms 28.3% → 11.3%](docs/simulation.svg)

Measured in `Zone.update` on a Ryzen 7 9800X3D. This measures simulation work. FPS and results on other saves can vary.

## Quick start

**Windows 10 / 11 x64** · The Sims 4 `1.130.84.1020` · CPython 3.7 · C++23 / AVX2

1. Close the game. Download and verify the release ZIP. Put the extracted **SimTurbo** folder directly inside **Mods**, one level deep.
2. Enable **Custom Content and Mods** and **Script Mods Allowed** in Game Options → Other. Restart the game.
3. Open a household, press **Ctrl + Shift + C** and enter `simturbo.status`. Check the engine line. Without AVX2, the Python layer can still run.

```text
Documents\Electronic Arts\The Sims 4\Mods\SimTurbo\
├── SimTurbo_L1.ts4script
├── simturbo_native_x64.pyd
├── SimTurbo_L1.cfg
└── SimTurbo_Profiler.ts4script    # Optional profiler
```

<details>
<summary><strong>Console commands and mod compatibility</strong></summary>

| Command | What it does |
| --- | --- |
| `simturbo.status` | Check the accelerator, version and active modules. |
| `simturbo.l1 on` / `simturbo.l1 off` | Switch acceleration on or off for a same-save comparison. |
| `simturbo.l1 save_on` / `simturbo.l1 save_off` | Keep the setting after restarting. |
| `simturbo.mod <id> on` / `simturbo.mod <id> off` | Toggle a module using the ID shown by `simturbo.modules`. |
| `simturbo.topk <1–12>` | Set the candidate limit for identical furniture. |
| `simturbo.diag` | Show recorded timeline interventions. |
| `simprof.status` / `simprof.dump` | Show timing data or export a report with the optional profiler. |

**Compare on your own save**

With the optional profiler installed, use `simturbo.l1 off` and `simturbo.l1 on` on the same lot at the same speed. Run `simprof.dump` to compare the two phases.

With SFU or Simulation Timeline Unclogger, SimTurbo tries to yield overlapping hooks. If a mod conflicts, test one at a time with a copy of your save.

</details>

## What’s new in v1.1.0

Game compatibility checks run offline. Release notifications are optional and require your permission.

Install the SimTurbo folder directly under Mods. At startup [the offline checker](src/simturbo_l1/compat.py) compares 94 script contracts with the reviewed game build before loading native code. A mismatch disables the affected optimizations for that session. Missing game archives or an unsupported Python ABI disable acceleration. Check `simturbo.compat` or `SimTurbo_Compatibility.json`. A match cannot guarantee compatibility with every save or third-party mod.

For updates, copy [SimTurbo_UpdateChecker.ts4script](src/simturbo_updates/) from Optional next to the main script. When you enter a household, choose whether to enable checks. With permission it checks the latest public GitHub release over HTTPS at most once every 24 hours. GitHub sees the IP and standard request headers. No save data, tokens or mod lists are sent. Nothing installs automatically. Remove this optional file for offline use.

The next launch reuses a successful 94/94 check while the game build, archive metadata and SimTurbo version and rules match. Missing or invalid results trigger a full check. To force a fresh scan, remove only `SimTurbo_Compatibility.json` while the game is closed.

`simturbo.help` · `simturbo.status` · `simturbo.modules` · `simturbo.stats` · `simturbo.counters` · `simprof.status`

`simturbo.updates status` · `simturbo.updates on` · `simturbo.updates off` · `simturbo.updates check` · `simturbo.updates skip` · `simturbo.updates unskip`

`SimTurbo_Updates.json` · [GitHub API](https://api.github.com/repos/SupersetFish/SimTurbo/releases/latest)

## Test results

<details>
<summary><strong>View the full in-game comparison</strong></summary>

> **Test Environment**: AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · *The Sims 4* `v1.130.84.1020` (all 118 DLCs + 58 script mods).

| Live Benchmark Scenario | Metric | Stock EA Baseline | With SimTurbo | Observed Improvement |
| :--- | :--- | ---: | ---: | :--- |
| **Same-save live A/B toggle (L1 Python stage)** | Mean `Zone.update` frame time | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **Same-save live A/B toggle (L1 Python stage)** | Frames `>= 33 ms` | `28.3%` | **`11.3%`** | **17 percentage points lower** |
| **Same-save live A/B toggle (L1 Python stage)** | `clear_all_caches` rate | `191.1 /s` | **`104.1 /s`** | **-45.5% churn** |
| **Copperdale High School (3,642 objects, 54 min)** | Worst 1x-speed (`NORMAL`) stall | `8,878.2 ms` | **`698.0 ms`** | **12.7× lower peak stall** |
| **Copperdale High School (3,642 objects, 54 min)** | Severe freeze density (`>= 500 ms`) | `0.158%` (122 frames) | **`0.018%`** (10 / 54,207 frames) | **About 89% lower rate** |
| **Copperdale High School (3,642 objects, 54 min)** | Broadcaster invalid pairs culled | `0` | **`1,479,008 pairs`** | **Dropped out of Top-6 CPU** |
| **Copperdale High School (3,642 objects, 54 min)** | Empty reservation fast paths / pruned objects | `0` / `0` | **`5,636,654`** / **`177,971`** | **Zero handler allocations** |
| **Residential lot (26 min, 20,775 active frames)** | Mean `Zone.update` (overall / 1x speed) | — | **`6.11 ms` / `2.98 ms`** (`P50 < 2 ms`) | **Only 3.1% frames `>= 33 ms`** |

</details>

<details>
<summary><strong>19 microbenchmarks from v1.0.1</strong></summary>

These historical timings cover individual functions. Bench J measures an isolated branch. The current suite also times the installed wrapper with its compatibility checks.

| Benchmark | Workload | Baseline | SimTurbo `v1.0.1` | Speedup |
| :--- | :--- | ---: | ---: | :---: |
| **Bench A** | `configparser.read` repeated reads (×1,500) | `669.8 ms` | **`7.7 ms`** | **87.2×** |
| **Bench B** | `@cached_test` descriptor dispatch (×60k) | `31.7 ms` | **`15.0 ms`** | **2.11×** |
| **Bench C** | `Broadcaster` spatial filter (1,525 objs × 30 bcs × 20) | `170.2 ms` | **`27.3 ms`** | **6.23×** |
| **Bench D** | Top-K object pruning (500 objs × 50, persistent SoA) | `30.5 ms` (Py) | **`0.74 ms`** (`0.58 ms` hot) | **41.1× – 52.7×** |
| **Bench E** | Large-lot Top-K pruning (3,500 objs × 20, persistent SoA) | `93.8 ms` (Py) | **`2.42 ms`** | **38.8×** |
| **Bench F** | `PostureGraph` A* 1000×1000 heuristic precompute (AVX2) | `130.3 ms` | **`0.42 ms`** | **312×** |
| **Bench G** | `CallableTestList.__call__` (×100k) | `46.4 ms` | **`18.4 ms`** | **2.53×** |
| **Bench H** | `Posture.is_valid_target` fast path (×100k) | `17.5 ms` | **`11.6 ms`** | **1.51×** |
| **Bench I** | `enumdict.items` native iterator (×100k) | `56.1 ms` | **`27.8 ms`** | **2.01×** |
| **Bench J** | Isolated empty branch only, excludes wrapper and telemetry (×50k) | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT descriptors (×200k) | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` native short-circuit (×200k) | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` native A* search (120 nodes × 400) | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 4-in-1 evaluation (×150k) | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` native double interp (×300k) | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | HotPack 4-op suite (Tags / Avail / Desire / Event ×200k) | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP (×150k) | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances` (20 affordances × 60k) | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` memoized (×150k) | `88.1 ms` | **`16.9 ms`** | **5.21×** |

</details>

## How it works

SimTurbo narrows down the furniture a Sim evaluates, skips distant area effects and batches path calculations in C++23. It leaves the files in `Game/Bin` untouched.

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
<summary><strong>Architecture and native modules</strong></summary>

| Module (`native/`) | Responsibility | Key Techniques |
| :--- | :--- | :--- |
| [CPythonAbi.ixx](native/CPythonAbi.ixx) | Self-contained CPython 3.7 x64 ABI bindings | RAII `PyRef`, `GilReleaseGuard`, `PyBufferGuard` |
| [SpatialKernel.ixx](native/SpatialKernel.ixx) | Batch broadcaster culling, Top-K bucketing, 3D point-set min distance | **AVX2 256-bit SIMD**, **GIL-free execution**, $O(N)$ `std::nth_element` |
| [LotSpatialRegistry.ixx](native/LotSpatialRegistry.ixx) | Persistent zero-marshalling SoA spatial registry | Incremental dirty-bit updates, slot recycling |
| [PostureHeuristic.ixx](native/PostureHeuristic.ixx) | Batch A* heuristic precomputation for `PostureGraph` | Direct coordinate extraction + AVX2 admissible lower bound |
| [FastGraphSearch.ixx](native/FastGraphSearch.ixx) | Native replacement for `algos.shortest_path_gen` | C++23 binary min-heap + direct `Path` iterator |
| [FastCache.ixx](native/FastCache.ixx) | Native wrappers for `@cached_test` (302 classes) & `@cached` (67 funcs) | Native `tp_call`, `WeakSet` tracking, direct version check |
| [FastDispatch.ixx](native/FastDispatch.ixx) | High-frequency callback, descriptor, and compound-test acceleration | Stack-snapshotted `CallableTestList`, 256-slot `Age` LUT, native `CompoundTestList.run_tests` |
| [FastEvalKernel.ixx](native/FastEvalKernel.ixx) | 10 core evaluation, math, and event fast paths | Inline 4-in-1 `Resolver.__call__`, `TestSetInstance.__new__`, double-precision `LinearCurve.get` |
| [FastAopPipeline.ixx](native/FastAopPipeline.ixx) | Interaction enumeration, AOP construction, and posture memoization | Pooled single-item C iterator, `PyWeakref_NewRef`, 4096-entry static SA cache, 8192-entry `FastPairMemo` |
| [TimelineEngine.ixx](native/TimelineEngine.ixx) | Adaptive pacing controller & deterministic livelock watchdog | QPC asymmetric EWMA, 1.5 s VIP burst, anti-starvation pulse, 16-entry culprit ring |

</details>

<details>
<summary><strong>Profiling notes and bottlenecks</strong></summary>

Even on flagship desktop hardware (e.g., Ryzen 7 9800X3D, RTX 5080, 32 GB RAM), *The Sims 4* frequently exhibits multi-second Sim idle stalls, delayed action cancellations, and severe frame-time spikes on large or heavily modded lots.

The underlying constraint is architectural: **the entire gameplay simulation layer executes on a single thread inside an embedded CPython 3.7.0 interpreter bound by the GIL**. Instrumenting a live 118-DLC save at Copperdale Highschool (3,640+ lot objects, 20+ Sims) with our low-overhead profiler (`Zone.update` telemetry + `_lsprof` sampling) recorded **61,039,480 Python function calls within a single 20-second window** (~3.05M calls/sec on one core).

Profiling isolates seven primary structural bottlenecks:

#### 1. Unpruned $O(N)$ Autonomy Candidate Evaluation (43.7% – 59.6% of Simulation CPU)
When an NPC invokes `FullAutonomy._run_gen`, the engine enumerates and scores every matching object on the lot—even when dozens of functionally identical desks, chairs, or computers exist. Live telemetry measured up to **1,972 scored objects per autonomy request**, with single `FullAutonomy._run_gen` invocations stalling up to **2,909 ms**.

#### 2. High-Frequency Global Cache Invalidation (`clear_all_caches` Storm)
Although 300+ test classes use `@cached_test`, routine state transitions, statistic updates, event dispatches, and even hover tooltip refreshes invoke `clear_all_caches()` **103 – 191 times per second**. Cache entries are evicted milliseconds after insertion, leaving `caches.py:133(wrapper)` burning **330,779 calls / 7.15 s cumulative time per 20 s**.

#### 3. Posture Graph $O(N \times M)$ Distance Queries & Pure-Python A* Search
During posture transitions, `PostureGraphService` repeatedly dispatches Python-loop distance queries to `_pathing.estimate_distance_between_multiple_points` (**6,238 calls / 20 s**, #1 by self-time), while `algos.shortest_path_gen` executes A*/Dijkstra priority-queue traversal in pure Python (**3.58 s cumulative / 20 s**). `PostureScoring.build_relationship_bonuses` additionally rescans lot Sims without spatial caching.

#### 4. Interpreter Frame & Allocation Overhead on Micro-Hotspots
High-frequency primitives that require only a few CPU instructions are implemented as nested Python descriptors, generators, and temporary containers:

| Profiled Hotspot (20 s Live Sample) | Calls / 20 s | Structural Overhead in Stock Python |
| :--- | ---: | :--- |
| `Sim.sim_info`, `.species`, `.age`, `Enum.__call__` | **5,200,000+** | Multi-hop `@property` / `Field` descriptors + Python enum instantiation |
| `sims4.utils.classproperty.__get__` | **1,057,656** | Python frame dispatch on every class property access |
| `BaseObject.ref` + `AffordanceObjectPair.target` | **1,148,801** | Wraps `protected_callback(None)` even when no callback is provided |
| `SuperInteraction.potential_interactions` | **740,839** | Allocates a generator frame + 5 nested calls merely to yield one AOP |
| `sims4.math.LinearCurve.get` | **635,016** | Pure-Python loop and tuple unpacking for piecewise linear interpolation |
| `ScriptObject.super_affordances` | **542,384** | Rebuilds `itertools.chain` and calls `is_affordance_available` per affordance |
| `CallableTestList.__call__` | **528,947** | Slices the list and allocates a generator expression on every invocation |
| `CompoundTestList.run_tests` + `Resolver.__call__` | **590,000+** | 4-level Python dispatch stack + millions of `TestResult.__bool__` calls |
| `AffordanceObjectPair.__init__` | **378,975** | Dynamic Python `__init__` assigning 14 attributes per candidate interaction |
| `ReservationMixin.may_reserve` | **High-frequency** | Allocates and discards `ReservationHandler` objects on unreserved objects |

#### 5. $O(N \times B)$ Broadcaster Spatial Pairing
`BroadcasterService._update` evaluates Python-level distance checks across every object and active broadcaster (environment score, audio, scent, buffs), scaling quadratically on large lots.

#### 6. Synchronous Disk I/O from Third-Party Script Mods
Several large gameplay mods invoke `configparser.read()` inside per-interaction test callbacks. Live sampling captured **1,784 synchronous `.ini` disk reads within 15 seconds** from a single mod, consuming **2.08 s (~30% of active simulation time)**.

#### 7. Static Time-Slicing & Unprotected Timeline Livelocks
`TimeService.update` passes a static `MAX_TIME_SLICE_MILLISECONDS` budget to `sim_timeline.simulate` without reacting to real frame-time pressure or prioritizing player pie-menu actions over background NPC autonomy. If a broken mod coroutine enters a zero-progress loop at a fixed `sim_now`, the timeline stalls indefinitely without identifying the offending module.

</details>

<details>
<summary><strong>Build and test the source</strong></summary>

Use Windows x64, MSVC with C++23 modules and 64-bit Python 3.7. The test extension targets stock Python. The game loads the separate build linked to `python37_x64.dll`.

- **Test coverage** The local suite checks 94 EA v1.130 bytecode contracts when the game archives are present and runs 41 test groups. CI skips the archive checks when game files are unavailable. The native library must sit next to the script archive. Use `simturbo.stats` to check its path.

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

## Two small favors

EA gave my Sims a whole afternoon to decide where to sit. Microsoft gave my Documents folder a place to live without asking. I wrote a tool for each.

If your Sims finally sat down, [star SimTurbo](https://github.com/SupersetFish/SimTurbo). If you want your Windows folders back on your PC, take a look at [Fuck-OneDrive](https://github.com/SupersetFish/Fuck-OneDrive) and give it a star if it helps. Stars are free, even outside a kit sale.

## Project credits

**[SupersetFish](https://github.com/SupersetFish)** · Project lead, gameplay testing and release decisions

**AI-assisted development**

- **[Gemini 4 Neon](https://github.com/gemini-code-assist)** (Google Antigravity) · Initial C++23 and AVX2 implementation, profiler and regression testing
- **[GPT-6.3 Astra](https://github.com/codex)** (OpenAI Codex) · Independent review, performance tuning, compatibility checks, update notifications and release verification

## Disclaimer & License

- This project is an independent open-source performance mod and is not affiliated with or endorsed by Electronic Arts Inc. or Maxis. No proprietary game assets or binaries are distributed in this repository.
- Licensed under the [MIT License](LICENSE).
