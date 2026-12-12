<div align="center">

# SimTurbo

**Native C++23 + AVX2 Simulation Runtime Accelerator for *The Sims 4***

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml)
[![C++23](https://img.shields.io/badge/C%2B%2B23-Named%20Modules%20%2B%20AVX2-00599C?style=flat-square&logo=cplusplus&logoColor=white)](#architecture--native-modules)
[![Target](https://img.shields.io/badge/The%20Sims%204-v1.130%20%7C%20CPython%203.7%20x64-16a34a?style=flat-square)](#installation)
[![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

**English** · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

</div>

---

## Overview

**SimTurbo** is an open-source, drop-in performance runtime for *The Sims 4* (Windows x64) that migrates the game's highest-frequency Python simulation bottlenecks to a **C++23 + AVX2 native CPython 3.7 extension** (`simturbo_native_x64.pyd`).

Unlike traditional script mods that only adjust scheduling slices or forcibly discard delayed timeline elements, SimTurbo targets the root computational cost directly: reducing algorithmic complexity on dense lots, eliminating millions of Python interpreter frames and temporary allocations per minute, and introducing a hardware-clock closed-loop pacing controller alongside a deterministic livelock watchdog with culprit attribution.

- **Zero binary modification**: Never patches `Game/Bin` executables or DLLs.
- **Reproducible cloud builds & attestation**: Release binaries are statically linked against the MSVC runtime (`/MT`, zero extra `MSVCP140.dll` redistributable required), compiled directly on GitHub Actions (`windows-latest`, MSVC `/W4 /WX`), and cryptographically signed with [GitHub Build Provenance Attestation](https://github.com/SupersetFish/SimTurbo/attestations) (`gh attestation verify SimTurbo_v1.0.1.zip --repo SupersetFish/SimTurbo`).
- **Semantics-preserving**: Verified against 75 EA `v1.130` bytecode contracts and 19 equivalence/regression/refcount-leak test suites; no gameplay systems are stripped or simplified.
- **Language-agnostic**: Operates purely on internal engine symbols (zero STBL overrides), compatible with all 18 official *The Sims 4* language editions. In-game console feedback automatically localizes for `en`, `zh-CN`, `zh-TW`, `ja`, and `ko`.
- **Reversible at runtime**: Toggle cleanly between native acceleration and stock EA implementations live via `simturbo.l1 off` / `simturbo.l1 on`.

---

## Root-Cause Analysis: Why *The Sims 4* Suffers from Simulation Lag

Even on flagship desktop hardware (e.g., Ryzen 7 9800X3D, RTX 5080, 32 GB RAM), *The Sims 4* frequently exhibits multi-second Sim idle stalls, delayed action cancellations, and severe frame-time spikes on large or heavily modded lots.

The underlying constraint is architectural: **the entire gameplay simulation layer executes on a single thread inside an embedded CPython 3.7.0 interpreter bound by the GIL**. Instrumenting a live 118-DLC save at Copperdale Highschool (3,640+ lot objects, 20+ Sims) with our low-overhead profiler (`Zone.update` telemetry + `_lsprof` sampling) recorded **61,039,480 Python function calls within a single 20-second window** (~3.05M calls/sec on one core).

Profiling isolates seven primary structural bottlenecks:

### 1. Unpruned $O(N)$ Autonomy Candidate Evaluation (43.7% – 59.6% of Simulation CPU)
When an NPC invokes `FullAutonomy._run_gen`, the engine enumerates and scores every matching object on the lot—even when dozens of functionally identical desks, chairs, or computers exist. Live telemetry measured up to **1,972 scored objects per autonomy request**, with single `FullAutonomy._run_gen` invocations stalling up to **2,909 ms**.

### 2. High-Frequency Global Cache Invalidation (`clear_all_caches` Storm)
Although 300+ test classes use `@cached_test`, routine state transitions, statistic updates, event dispatches, and even hover tooltip refreshes invoke `clear_all_caches()` **103 – 191 times per second**. Cache entries are evicted milliseconds after insertion, leaving `caches.py:133(wrapper)` burning **330,779 calls / 7.15 s cumulative time per 20 s**.

### 3. Posture Graph $O(N \times M)$ Distance Queries & Pure-Python A* Search
During posture transitions, `PostureGraphService` repeatedly dispatches Python-loop distance queries to `_pathing.estimate_distance_between_multiple_points` (**6,238 calls / 20 s**, #1 by self-time), while `algos.shortest_path_gen` executes A*/Dijkstra priority-queue traversal in pure Python (**3.58 s cumulative / 20 s**). `PostureScoring.build_relationship_bonuses` additionally rescans lot Sims without spatial caching.

### 4. Interpreter Frame & Allocation Overhead on Micro-Hotspots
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

### 5. $O(N \times B)$ Broadcaster Spatial Pairing
`BroadcasterService._update` evaluates Python-level distance checks across every object and active broadcaster (environment score, audio, scent, buffs), scaling quadratically on large lots.

### 6. Synchronous Disk I/O from Third-Party Script Mods
Several large gameplay mods invoke `configparser.read()` inside per-interaction test callbacks. Live sampling captured **1,784 synchronous `.ini` disk reads within 15 seconds** from a single mod, consuming **2.08 s (~30% of active simulation time)**.

### 7. Static Time-Slicing & Unprotected Timeline Livelocks
`TimeService.update` passes a static `MAX_TIME_SLICE_MILLISECONDS` budget to `sim_timeline.simulate` without reacting to real frame-time pressure or prioritizing player pie-menu actions over background NPC autonomy. If a broken mod coroutine enters a zero-progress loop at a fixed `sim_now`, the timeline stalls indefinitely without identifying the offending module.

---

## How SimTurbo Solves It

SimTurbo addresses these bottlenecks across three coordinated engineering layers:

1. **Algorithmic Work Reduction**: Replaces exhaustive scans with bounded spatial pruning (persistent SoA Top-K object selection, AVX2 broadcaster culling, admissible Euclidean + floor-penalty A* heuristics, $O(1)$ empty-reservation fast paths, cheap-first SimFilter gate reordering, and `(mtime, size)`-keyed transparent `configparser` caching).
2. **Native C++23 CPython Elevation**: Compiles 10 C++23 named modules (`.ixx`) into a single x64 extension (`simturbo_native_x64.pyd`, 45 exported primitives). Custom CPython `PyTypeObject` descriptors (`tp_call`, `tp_descr_get`, `tp_iternext`), object pools, 256-slot $O(1)$ enum lookup tables, and GIL-released AVX2 kernels bypass interpreter frame overhead while maintaining strict reference-count neutrality.
3. **Closed-Loop Timeline Control & Diagnostics**: Implements a hardware-clock (`QueryPerformanceCounter`) asymmetric EWMA pacing controller with a 1.5 s player-command VIP burst window and anti-starvation draining pulses, paired with a deterministic `(timeline_id, head_handle_id, sim_now_ticks)` livelock watchdog that isolates wedged elements via EA's official `Timeline.hard_stop` and logs culprit attribution for `simturbo.diag`.

---

## Architecture & Native Modules

```mermaid
flowchart TB
    Game["The Sims 4 (CPython 3.7.0 x64 Simulation Loop)"] --> Bridge["simturbo_l1 Bridge & Fault Isolation"]
    Bridge --> Native["simturbo_native_x64.pyd (10 C++23 Modules / AVX2 / 48 Exports)"]
    Bridge --> Coexist["Soft Coexistence Detector (SFU v3 / Unclogger)"]

    subgraph NativeCore["C++23 + AVX2 Native Runtime"]
        M1["SpatialKernel + LotSpatialRegistry (Persistent SoA + AVX2 SIMD)"]
        M2["PostureHeuristic + FastGraphSearch (Admissible A* + C++ Min-Heap)"]
        M3["FastCache + FastDispatch (Native tp_call + 256-Slot Enum LUT)"]
        M4["FastEvalKernel (4-in-1 Resolver + LinearCurve + HotPack)"]
        M5["FastAopPipeline (Zero-Gen AOP Factory + Cached super_affordances + PairMemo)"]
        M6["TimelineEngine (QPC EWMA Pacing + Deterministic Watchdog)"]
    end

    Native --> M1
    Native --> M2
    Native --> M3
    Native --> M4
    Native --> M5
    Native --> M6
    M6 --> Diag["simturbo.diag (16-Entry Culprit Ring Buffer)"]
```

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

---

## Performance Results

> **Test Environment**: AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · *The Sims 4* `v1.130.84.1020` (all 118 DLCs + 58 script mods).

### A. In-Game Telemetry (Live Saves)

| Live Benchmark Scenario | Metric | Stock EA Baseline | With SimTurbo | Observed Improvement |
| :--- | :--- | ---: | ---: | :--- |
| **Same-save live A/B toggle (L1 Python stage)** | Mean `Zone.update` frame time | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **Same-save live A/B toggle (L1 Python stage)** | Frames `>= 33 ms` | `28.3%` | **`11.3%`** | **-60.1% frame drops** |
| **Same-save live A/B toggle (L1 Python stage)** | `clear_all_caches` rate | `191.1 /s` | **`104.1 /s`** | **-45.5% churn** |
| **Copperdale Highschool (3,642 objects, 54 min)** | Worst 1x-speed (`NORMAL`) stall | `8,878.2 ms` | **`698.0 ms`** | **12.7× lower peak stall** |
| **Copperdale Highschool (3,642 objects, 54 min)** | Severe freeze density (`>= 500 ms`) | `0.158%` (122 frames) | **`0.018%`** (10 / 54,207 frames) | **18× fewer severe stalls** |
| **Copperdale Highschool (3,642 objects, 54 min)** | Broadcaster invalid pairs culled | `0` | **`1,479,008 pairs`** | **Dropped out of Top-6 CPU** |
| **Copperdale Highschool (3,642 objects, 54 min)** | Empty reservation fast paths / pruned objects | `0` / `0` | **`5,636,654`** / **`177,971`** | **Zero handler allocations** |
| **Residential lot (26 min, 20,775 active frames)** | Mean `Zone.update` (overall / 1x speed) | — | **`6.11 ms` / `2.98 ms`** (`P50 < 2 ms`) | **Only 3.1% frames `>= 33 ms`** |

### B. Reproducible CPython 3.7.0 Micro-Benchmarks (`v1.0.1`)

Executed directly on the game's embedded CPython 3.7.0 interpreter via `tests/test_simturbo_all.py`:

| Benchmark | Workload (Bit-Exact Parity Verified) | Baseline | SimTurbo `v1.0.1` | Speedup |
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
| **Bench J** | `ReservationMixin.may_reserve` empty fast path (×50k) | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT descriptors (×200k) | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` native short-circuit (×200k) | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` native A* search (120 nodes × 400) | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 4-in-1 evaluation (×150k) | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` native double interp (×300k) | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | HotPack 4-op suite (Tags / Avail / Desire / Event ×200k) | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP (×150k) | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances` (20 affordances × 60k) | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` memoized (×150k) | `88.1 ms` | **`16.9 ms`** | **5.21×** |

> All 48 native exports pass 5,000–10,000-iteration CPython reference-count neutrality tests (`sys.getrefcount` delta = 0). Micro-benchmark speedups measure isolated subsystem throughput; whole-frame gains depend on lot density, active mod count, and CPU single-core performance.

---

## Installation

### Requirements
- Windows 10 / 11 (64-bit); statically linked (`/MT`) with zero external VC++ Redistributable dependency. AVX2-capable CPU (Intel Haswell 2013+ / AMD Ryzen+) is recommended for the native engine (older non-AVX2 CPUs are safely detected via runtime CPUID and gracefully fall back to the pure-Python L1.5 engine)
- *The Sims 4* (all 18 official game languages supported)

### Steps
1. Download `SimTurbo_v1.0.1.zip` from the [Latest Release](https://github.com/SupersetFish/SimTurbo/releases/latest).
2. Extract into `Documents\Electronic Arts\The Sims 4\Mods\` so that `.ts4script` and `.pyd` reside at most **one subfolder deep**:
   ```text
   Documents\Electronic Arts\The Sims 4\Mods\
   └── SimTurbo\
       ├── SimTurbo_L1.ts4script          # Main acceleration engine
       ├── simturbo_native_x64.pyd        # C++23 + AVX2 native extension (must stay alongside .ts4script)
       ├── SimTurbo_L1.cfg                # Runtime configuration
       └── SimTurbo_Profiler.ts4script    # [Optional] Frame telemetry & cProfile tool
   ```
3. Delete `Documents\Electronic Arts\The Sims 4\localthumbcache.package`.
4. Launch the game with **Custom Content / Mods** and **Script Mods** enabled.

### In-Game Cheat Console Commands (`Ctrl + Shift + C`)

| Command | Description |
| :--- | :--- |
| `simturbo.status` | Print runtime version, native module status, EWMA pacing budget, watchdog counters, and SoA registry hit rate |
| `simturbo.diag` | Display recent deterministic livelock interventions with culprit module, element type, and generator/callback name |
| `simturbo.l1 off` / `on` | Live-toggle acceleration and cleanly restore stock EA functions for instant A/B comparison |
| `simturbo.l1 save_on` / `save_off` | Toggle and persist master switch to `SimTurbo_L1.cfg` |
| `simturbo.mod <module> on\|off` | Enable or disable an individual subsystem at runtime |
| `simturbo.topk <1-12>` | Adjust Top-K retention count for identical objects (default: NPC `3`, Player `4`) |
| `simprof.dump` / `simprof.cprof 15` | (Optional Profiler) Export telemetry report or run a 15-second `_lsprof` capture to `SimTurbo_Reports/` |

---

## Compatibility & Coexistence

SimTurbo `v1.0.1` is self-contained and designed to run standalone. If other simulation-scheduling mods are present, bidirectional soft detection automatically yields overlapping hooks regardless of load order:

| Configuration | SimTurbo Behavior | `simturbo.status` Indicator |
| :--- | :--- | :--- |
| **SimTurbo standalone (Recommended)** | Full ownership of all 15 subsystems and 45 native exports | `pacing_controller=ON(OK)` · `timeline_guard=ON(OK)` |
| **With Simulation Flow Unleashed (SFU v3) / Simulation Lag Fix** | `pacing_controller` yields `TimeService.update`; all other C++23 engines remain active | `pacing_controller=ON(COEXIST(SFU))` |
| **With Simulation Timeline Unclogger** | `timeline_guard` yields `Timeline.simulate`; all other C++23 engines remain active | `timeline_guard=ON(COEXIST(Unclogger))` |
| **MCCC / WW / Major Gameplay Overhauls** | Fully compatible; transparent `configparser` caching also accelerates mod config reads | All modules `OK` |

---

## Building & Verification from Source

### Prerequisites
- Windows 10/11 x64 with Visual Studio 2022 / 2026 (MSVC x64 C++23 module support)
- Python 3.7.0 x64 (or the game's embedded `python37_x64.dll`) for `.ts4script` compilation and contract testing

```powershell
# 1. Build the C++23 + AVX2 native extension (/W4 /WX, 0 warnings; standalone, no game install required)
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1

# 2. Package .ts4script archives and default configuration into dist/
python .\tools\build.py

# 3. Execute the 4-stage verification suite (AST check, 75 EA bytecode contracts, 18 test suites, 19 benchmarks)
$env:SIMS4_DIR = "C:\Program Files\EA Games\The Sims 4"
python .\tests\test_simturbo_all.py
```

---

## Disclaimer & License

- This project is an independent open-source performance mod and is not affiliated with or endorsed by Electronic Arts Inc. or Maxis. No proprietary game assets or binaries are distributed in this repository.
- Licensed under the [MIT License](LICENSE).
