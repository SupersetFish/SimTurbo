<div align="center">

# SimTurbo

**面向《模擬市民 4》（*The Sims 4*）的 C++23 + AVX2 原生模擬執行期加速器**

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml)
[![C++23](https://img.shields.io/badge/C%2B%2B23-Named%20Modules%20%2B%20AVX2-00599C?style=flat-square&logo=cplusplus&logoColor=white)](#架構與原生模組)
[![Target](https://img.shields.io/badge/The%20Sims%204-v1.130%20%7C%20CPython%203.7%20x64-16a34a?style=flat-square)](#安裝與使用)
[![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · **繁體中文** · [日本語](README.ja.md) · [한국어](README.ko.md)

</div>

---

## 專案概述

**SimTurbo** 是一個開源、零侵入的《模擬市民 4》（Windows x64）原生模擬效能加速器。它將遊戲核心 Python 模擬迴圈中成本最高的熱路徑重構並編譯為 **C++23 + AVX2 原生 CPython 3.7 擴充模組**（`simturbo_native_x64.pyd`）。

相較於僅調整排程時間片或依逾時強制移除元素的傳統腳本修復，SimTurbo 直接針對模擬延遲的計算根源進行底層最佳化：降低大型地段的演算法複雜度、消除每分鐘數百萬次 Python 直譯器堆疊幀與暫時物件配置，並整合硬體單調時鐘閉環自適應節拍器與支援肇事模組溯源的確定性死鎖衛士。

- **零二進位檔案修改**：不更動 `Game/Bin` 目錄下任何官方執行檔或動態連結庫。
- **雲端公開建置與防竄改簽章**：Release 二進位檔採用 `/MT` 靜態連結（免額外安裝 VC++ 執行階段庫），由 GitHub Actions 官方環境直接自公開原始碼自動編譯，並附帶 [Build Provenance Attestation](https://github.com/SupersetFish/SimTurbo/attestations) 密碼學證明。
- **嚴格語意等價**：通過 75 項 EA `v1.130` 位元組碼契約驗證與 19 組等價性／稽核回歸／零參考計數洩漏測試，不縮減任何遊戲機制。
- **全語言版本相容**：僅運作於引擎內部符號層（無 STBL 字串覆蓋），原生支援《模擬市民 4》全部 18 種官方語言版本；遊戲內主控台輸出自動適配繁體中文、简体中文、English、日本語與한국어。
- **執行期無損熱切換**：隨時可透過 `simturbo.l1 off` / `simturbo.l1 on` 在原生加速與 EA 原版實作間無損切換比對。

---

## 根因分析：《模擬市民 4》模擬延遲的底層剖析

即使在旗艦級桌面硬體上（例如 Ryzen 7 9800X3D、RTX 5080、32 GB RAM），《模擬市民 4》在大型地段或重度模組環境中仍經常出現模擬市民原地停滯、取消動作延遲與高倍速影格劇烈抖動等問題。

其核心限制來自底層架構：**整個 Gameplay 模擬核心執行於單一受 GIL 鎖定的內嵌 CPython 3.7.0 執行緒中**。透過低開銷影格遙測（`Zone.update`）與 `_lsprof` 採樣，對全 118 DLC 存檔的科珀代爾高中（3,640+ 物件、20+ 模擬市民）實測顯示：**單次 20 秒視窗內即產生 61,039,480 次 Python 函式呼叫（單核心每秒約 305 萬次）**。

採樣結果歸納出七項結構性效能瓶頸：

1. **同類家具 $O(N)$ 全量暴力評分（佔模擬總 CPU 43.7% – 59.6%）**：`FullAutonomy._run_gen` 每次決策皆遍歷地段上所有同類物件，實測單次請求最高評分達 **1,972 個物件**，峰值阻塞高達 **2,909 ms**。
2. **高頻全域快取失效（`clear_all_caches` 抖動）**：狀態變動、事件派發甚至滑鼠懸停更新 Tooltip 皆會觸發 `clear_all_caches()`，實測頻率達 **103 – 191 次／秒**，`caches.py:133(wrapper)` 20 秒內空轉 **330,779 次**（累計 **7.15 s**）。
3. **姿勢圖 $O(N \times M)$ 距離查詢與純 Python A* 搜尋**：`_pathing.estimate_distance_between_multiple_points` 20 秒內被呼叫 **6,238 次**（自耗時第 1 名）；`algos.shortest_path_gen` 純 Python 優先佇列搜尋累計耗時 **3.58 s / 20 s**。
4. **微熱路徑直譯器堆疊幀膨脹**：20 秒內包含 `Sim.sim_info`/`species`/`age`（**520 萬+ 次**）、`classproperty.__get__`（**105.7 萬次**）、`BaseObject.ref` + `AOP.target`（**114.8 萬次**）、`SuperInteraction.potential_interactions`（**74.0 萬次**）、`LinearCurve.get`（**63.5 萬次**）、`ScriptObject.super_affordances`（**54.2 萬次**）、`CallableTestList.__call__`（**52.8 萬次**）與 `AffordanceObjectPair.__init__`（**37.8 萬次**）。
5. **廣播器 $O(N \times B)$ 空間配對**：`BroadcasterService._update` 隨地段物件與廣播器數量呈二次方膨脹。
6. **第三方腳本模組同步磁碟 I/O**：實測單一大型玩法模組於 **15 秒內同步執行 `configparser.read()` 1,784 次**，單點耗費 **2.08 s（近 30% 活躍模擬影格）**。
7. **固定時間片與缺乏死鎖保護**：`TimeService.update` 使用靜態時間片且不優先回應玩家操作；當模組協程陷入零模擬時間推進活鎖時，時間軸將無限停滯且無法追蹤來源模組。

---

## 架構與原生模組

```mermaid
flowchart TB
    Game["The Sims 4 (CPython 3.7.0 x64 模擬主迴圈)"] --> Bridge["simturbo_l1 橋接層與異常熔斷器"]
    Bridge --> Native["simturbo_native_x64.pyd (10 個 C++23 命名模組 / AVX2 / 48 項匯出)"]
    Bridge --> Coexist["雙向軟偵測共存層 (SFU v3 / Unclogger)"]

    subgraph NativeCore["C++23 + AVX2 原生執行期"]
        M1["SpatialKernel + LotSpatialRegistry (常駐 SoA + AVX2 SIMD)"]
        M2["PostureHeuristic + FastGraphSearch (可採納 A* 下界 + C++ 二元堆積)"]
        M3["FastCache + FastDispatch (原生 tp_call + 256 槽列舉 LUT)"]
        M4["FastEvalKernel (四幀合一 Resolver + LinearCurve + HotPack)"]
        M5["FastAopPipeline (零產生器 AOP 工廠 + 靜態過濾快取 + PairMemo)"]
        M6["TimelineEngine (QPC EWMA 節拍控制器 + 確定性死鎖衛士)"]
    end

    Native --> M1
    Native --> M2
    Native --> M3
    Native --> M4
    Native --> M5
    Native --> M6
    M6 --> Diag["simturbo.diag (16 槽異常模組診斷環)"]
```

| 原生模組（`native/`） | 核心職責 | 關鍵技術 |
| :--- | :--- | :--- |
| [CPythonAbi.ixx](native/CPythonAbi.ixx) | 自包含 CPython 3.7 x64 ABI 繫結 | RAII `PyRef`、`GilReleaseGuard`、`PyBufferGuard` |
| [SpatialKernel.ixx](native/SpatialKernel.ixx) | 廣播器批次剔除、Top-K 分桶、3D 點集最小距離 | **AVX2 256-bit SIMD**、**釋放 GIL**、$O(N)$ `std::nth_element` |
| [LotSpatialRegistry.ixx](native/LotSpatialRegistry.ixx) | 零封送常駐 SoA 地段空間註冊表 | 增量髒位同步、物件銷毀回收 |
| [PostureHeuristic.ixx](native/PostureHeuristic.ixx) | `PostureGraph` A* 啟發批次預計算 | 直接座標存取 + AVX2 可採納歐氏與樓層下界 |
| [FastGraphSearch.ixx](native/FastGraphSearch.ixx) | `algos.shortest_path_gen` 原生圖搜尋實作 | C++23 二元最小堆積 + 原生 `Path` 疊代器 |
| [FastCache.ixx](native/FastCache.ixx) | 接管 `@cached_test`（302 類別）與 `@cached`（67 函式） | 原生 `tp_call`、`WeakSet` 管理、版本號直比 |
| [FastDispatch.ixx](native/FastDispatch.ixx) | 高頻回呼、屬性描述器與複合測試原生化 | 堆疊快照 `CallableTestList`、256 槽 `Age` LUT、`CompoundTestList.run_tests` |
| [FastEvalKernel.ixx](native/FastEvalKernel.ixx) | 10 項核心評估、數學插值與事件快路徑 | 內聯四幀合一 `Resolver.__call__`、`TestSetInstance.__new__`、雙精度 `LinearCurve.get` |
| [FastAopPipeline.ixx](native/FastAopPipeline.ixx) | 互動列舉、AOP 建構與姿勢交集記憶化 | 池化單元素 C 疊代器、`PyWeakref_NewRef`、4096 靜態快取、8192 `FastPairMemo` |
| [TimelineEngine.ixx](native/TimelineEngine.ixx) | 自適應節拍控制器與確定性死鎖衛士 | QPC 非對稱 EWMA、1.5 s 玩家 VIP 爆發窗、防餓死脈衝、16 槽診斷環 |

---

## 實測效能數據

> **測試環境**：AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · 《模擬市民 4》`v1.130.84.1020`（全 118 DLC + 58 腳本模組）。

### A. 實機遊戲內長測遙測

| 實機測試場景 | 指標 | EA 原版基線 | 啟用 SimTurbo | 實測提升 |
| :--- | :--- | ---: | ---: | :--- |
| **同存檔熱切換 A/B（L1 Python 階段）** | `Zone.update` 平均影格耗時 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **同存檔熱切換 A/B（L1 Python 階段）** | `>= 33 ms` 影格比例 | `28.3%` | **`11.3%`** | **卡頓幀減少 60.1%** |
| **同存檔熱切換 A/B（L1 Python 階段）** | `clear_all_caches` 頻率 | `191.1 次/秒` | **`104.1 次/秒`** | **減少 45.5%** |
| **科珀代爾高中（3,642 物件，54 分鐘）** | 1 倍速（`NORMAL`）最差單幀凍結 | `8,878.2 ms` | **`698.0 ms`** | **峰值下降 12.7×** |
| **科珀代爾高中（3,642 物件，54 分鐘）** | 嚴重凍結密度（`>= 500 ms`） | `0.158%`（122 幀） | **`0.018%`**（10 / 54,207 幀） | **密度下降 18×** |
| **住宅地段（26 分鐘，20,775 活躍幀）** | 全程／1 倍速 `Zone.update` 均耗時 | — | **`6.11 ms` / `2.98 ms`**（`P50 < 2 ms`） | **`>= 33 ms` 幀僅 3.1%** |

### B. 19 項可重現 CPython 3.7.0 微基準測試（`v1.0.1`）

| 基準項 | 負載（語意等價驗證通過） | 基線耗時 | SimTurbo `v1.0.1` | 加速倍率 |
| :--- | :--- | ---: | ---: | :---: |
| **Bench A** | `configparser.read` 重複讀取（×1,500） | `669.8 ms` | **`7.7 ms`** | **87.2×** |
| **Bench B** | `@cached_test` 描述器分派（×60k） | `31.7 ms` | **`15.0 ms`** | **2.11×** |
| **Bench C** | `Broadcaster` 空間篩選（1,525 × 30 × 20） | `170.2 ms` | **`27.3 ms`** | **6.23×** |
| **Bench D** | 同類家具 Top-K 剪枝（500 × 50，常駐 SoA） | `30.5 ms`（Py） | **`0.74 ms`**（熱態 `0.58 ms`） | **41.1× – 52.7×** |
| **Bench E** | 大型地段 Top-K 剪枝（3,500 × 20，常駐 SoA） | `93.8 ms`（Py） | **`2.42 ms`** | **38.8×** |
| **Bench F** | `PostureGraph` A* 1000×1000 啟發預計算（AVX2） | `130.3 ms` | **`0.42 ms`** | **312×** |
| **Bench G** | `CallableTestList.__call__`（×100k） | `46.4 ms` | **`18.4 ms`** | **2.53×** |
| **Bench H** | `Posture.is_valid_target` 快路徑（×100k） | `17.5 ms` | **`11.6 ms`** | **1.51×** |
| **Bench I** | `enumdict.items` 原生疊代（×100k） | `56.1 ms` | **`27.8 ms`** | **2.01×** |
| **Bench J** | `ReservationMixin.may_reserve` 空預約直通（×50k） | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT（×200k） | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` 原生短路（×200k） | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` 原生 A*（120 節點 × 400） | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 四幀合一評估（×150k） | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 雙精度插值（×300k） | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | 熱路徑四件套（Tags / Avail / Desire / Event ×200k） | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP（×150k） | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances`（20 互動 × 60k） | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` 記憶化（×150k） | `88.1 ms` | **`16.9 ms`** | **5.21×** |

---

## 安裝與使用

1. 自 [Releases 頁面](https://github.com/SupersetFish/SimTurbo/releases/latest) 下載 `SimTurbo_v1.0.1.zip`（需 Windows 10/11 64 位元，採 `/MT` 靜態連結；舊款無 AVX2 處理器將自動安全回退至純 Python 加速層）。
2. 解壓縮至 `文件\Electronic Arts\The Sims 4\Mods\`，確保 `.ts4script` 與 `.pyd` 位於 `Mods` 下**最多一層子資料夾內**（`Mods\SimTurbo\`）。
3. 刪除 `文件\Electronic Arts\The Sims 4\localthumbcache.package`，啟動遊戲並確認已開啟自訂內容與腳本模組。
4. 按 `Ctrl + Shift + C` 開啟主控台，常用指令：`simturbo.status`、`simturbo.diag`、`simturbo.l1 off|on`、`simturbo.mod <模組> on|off`、`simturbo.topk <1-12>`。

### 模組共存
推薦單獨掛載使用；若同時安裝 **Simulation Flow Unleashed (SFU v3)** 或 **Simulation Timeline Unclogger**，SimTurbo 會於任意載入順序下自動偵測並將重疊子模組切換至 `COEXIST` 無衝突模式，其餘 C++23 引擎持續運作。

---

## 從原始碼建置

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1
python .\tools\build.py
$env:SIMS4_DIR = "C:\Program Files\EA Games\The Sims 4"
python .\tests\test_simturbo_all.py
```

---

## 授權與免責聲明

本專案為獨立開源效能專案，與 Electronic Arts Inc. 或 Maxis 無任何關聯，依 [MIT License](LICENSE) 釋出。
