<div align="center">

# SimTurbo

讓《模擬市民 4》的市民在擁擠地段少發呆、早點行動。

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest) [![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml) [![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · **繁體中文** · [日本語](README.ja.md) · [한국어](README.ko.md)

**[↓ 下載 Windows 版](https://github.com/SupersetFish/SimTurbo/releases/latest)**　·　[安裝指南](#快速安裝)　·　[實測數據](#實測數據)　·　[★ 給 SimTurbo 一顆星](https://github.com/SupersetFish/SimTurbo)

</div>

> [!IMPORTANT]
> 唯一官方來源是[本專案的 Releases](https://github.com/SupersetFish/SimTurbo/releases/latest)。`.pyd` 能以遊戲權限執行原生程式碼，請勿使用轉載或整合包。

<details>
<summary><strong>用 GitHub CLI 驗證壓縮檔和原生模組</strong></summary>

安裝前，請查看發布版本對應提交的 [Python 原始碼](src/)、[原生程式碼](native/) 和 [建置流程](.github/workflows/ci-release.yml)。使用 [GitHub CLI](https://cli.github.com/manual/gh_attestation_verify)，先在下載目錄驗證 ZIP，再到解壓縮目錄驗證 `.pyd`。請將 `v1.1.0` 換成實際版本。

```powershell
$repo = "SupersetFish/SimTurbo"
$workflow = "$repo/.github/workflows/ci-release.yml"
$verify = @("--repo", $repo, "--signer-workflow", $workflow,
            "--deny-self-hosted-runners")

gh attestation verify .\SimTurbo_v1.1.0.zip @verify
```

再進入解壓縮後的 SimTurbo 資料夾驗證原生模組。

```powershell
gh attestation verify .\simturbo_native_x64.pyd @verify
```

兩次結果都應對應預期的發布提交與工作流程。任一項無法驗證就先別安裝。建置證明能確認來源，無法保證程式碼安全。

</details>

## 模擬更新快了多少？

在同一存檔中開啟 Python 加速層後，**模擬更新平均耗時減少 49.1%**。耗時至少 33 毫秒的更新比例從 **28.3% 降至 11.3%**。

![Zone.update 36.64 ms → 18.65 ms · ≥33 ms 28.3% → 11.3%](docs/simulation.svg)

在 Ryzen 7 9800X3D 上測量 `Zone.update` 的耗時，無法直接換算為畫面幀率。實際效果因存檔而異。

## 快速安裝

**Windows 10 / 11 x64** · The Sims 4 `1.130.84.1020` · CPython 3.7 · C++23 / AVX2

1. 關閉遊戲，下載並驗證正式版 ZIP。把解壓縮後的 **SimTurbo** 資料夾直接放進 **Mods**，不要再多一層。
2. 在遊戲選項 → 其他中啟用「自訂內容與模組」和「允許指令碼模組」，重新啟動遊戲。
3. 進入家庭後按 **Ctrl + Shift + C** 輸入 `simturbo.status`，確認使用的引擎。沒有 AVX2 也可使用 Python 加速層。

```text
Documents\Electronic Arts\The Sims 4\Mods\SimTurbo\
├── SimTurbo_L1.ts4script
├── simturbo_native_x64.pyd
├── SimTurbo_L1.cfg
└── SimTurbo_Profiler.ts4script    # 選用效能分析工具
```

<details>
<summary><strong>主控台指令與模組相容性</strong></summary>

| 指令 | 用途 |
| --- | --- |
| `simturbo.status` | 查看加速狀態、版本和模組開關。 |
| `simturbo.l1 on` / `simturbo.l1 off` | 在同一存檔切換加速以比較效果。 |
| `simturbo.l1 save_on` / `simturbo.l1 save_off` | 保留設定至下次啟動。 |
| `simturbo.mod <id> on` / `simturbo.mod <id> off` | 切換單項功能。可用 `simturbo.modules` 查看 ID。 |
| `simturbo.topk <1–12>` | 設定同類家具候選數上限。 |
| `simturbo.diag` | 查看時間軸停頓介入紀錄。 |
| `simprof.status` / `simprof.dump` | 查看耗時或匯出報告，需要效能分析工具。 |

**用自己的存檔比較**

安裝選用的效能分析工具，在同一地段以相同遊戲速度分別使用 `simturbo.l1 off` 和 `simturbo.l1 on`，再用 `simprof.dump` 匯出兩階段的紀錄。

與 SFU 或 Simulation Timeline Unclogger 共存時，SimTurbo 會嘗試讓出重疊的排程功能。若有衝突，請用存檔副本逐一測試。

</details>

## v1.1.0 新功能

遊戲相容性檢查全程離線。新版通知為選用元件，只有取得你的同意後才會連線。

將 SimTurbo 資料夾直接放在 Mods 下。[離線檢查器](src/simturbo_l1/compat.py) 在載入原生模組前核對 94 項遊戲腳本契約，當次停用受影響的功能。若缺少遊戲封存檔或 Python ABI 不符，會停用加速。輸入 `simturbo.compat` 或查看 `SimTurbo_Compatibility.json`。通過檢查仍可能遇到其他模組衝突。

將 Optional 內的 [SimTurbo_UpdateChecker.ts4script](src/simturbo_updates/) 放在主腳本旁。進入家庭後可自行選擇是否啟用。同意後每 24 小時最多透過 HTTPS 向 GitHub 查詢一次最新正式版。GitHub 可見 IP 與一般請求標頭，不傳送存檔、帳號憑證或模組清單，不自動下載或安裝。移除此外掛即可保持離線。

若上次 94 項全數通過，且遊戲版本、封存檔中繼資料、SimTurbo 版本與規則未變，下次啟動會沿用結果。報告遺失、損壞或上次未通過時會重新檢查。關閉遊戲後刪除 `SimTurbo_Compatibility.json` 可強制重查。

`simturbo.help` · `simturbo.status` · `simturbo.modules` · `simturbo.stats` · `simturbo.counters` · `simprof.status`

`simturbo.updates status` · `simturbo.updates on` · `simturbo.updates off` · `simturbo.updates check` · `simturbo.updates skip` · `simturbo.updates unskip`

`SimTurbo_Updates.json` · [GitHub API](https://api.github.com/repos/SupersetFish/SimTurbo/releases/latest)

## 實測數據

<details>
<summary><strong>展開遊戲內實測紀錄</strong></summary>

> **測試環境**：AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · 《模擬市民 4》`v1.130.84.1020`（全 118 DLC + 58 腳本模組）。

| 實機測試場景 | 指標 | EA 原版基線 | 啟用 SimTurbo | 實測提升 |
| :--- | :--- | ---: | ---: | :--- |
| **同存檔熱切換 A/B（L1 Python 階段）** | `Zone.update` 平均影格耗時 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **同存檔熱切換 A/B（L1 Python 階段）** | `>= 33 ms` 影格比例 | `28.3%` | **`11.3%`** | **卡頓幀減少 60.1%** |
| **同存檔熱切換 A/B（L1 Python 階段）** | `clear_all_caches` 頻率 | `191.1 次/秒` | **`104.1 次/秒`** | **減少 45.5%** |
| **科珀代爾高中（3,642 物件，54 分鐘）** | 1 倍速（`NORMAL`）最差單幀凍結 | `8,878.2 ms` | **`698.0 ms`** | **峰值下降 12.7×** |
| **科珀代爾高中（3,642 物件，54 分鐘）** | 嚴重凍結密度（`>= 500 ms`） | `0.158%`（122 幀） | **`0.018%`**（10 / 54,207 幀） | **停頓幀占比約降低 89%** |
| **住宅地段（26 分鐘，20,775 活躍幀）** | 全程／1 倍速 `Zone.update` 均耗時 | — | **`6.11 ms` / `2.98 ms`**（`P50 < 2 ms`） | **`>= 33 ms` 幀僅 3.1%** |

</details>

<details>
<summary><strong>v1.0.1 的 19 項微基準</strong></summary>

這組歷史數據僅測量個別函式。J 項只測理想分支，目前的測試也會計時含相容性檢查的包裝函式。

| 基準項 | 測試負載 | 基線耗時 | SimTurbo `v1.0.1` | 加速倍率 |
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
| **Bench J** | 只測空預約分支，未計入包裝函式和統計成本 (×50k) | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT（×200k） | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` 原生短路（×200k） | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` 原生 A*（120 節點 × 400） | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 四幀合一評估（×150k） | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 雙精度插值（×300k） | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | 熱路徑四件套（Tags / Avail / Desire / Event ×200k） | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP（×150k） | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances`（20 互動 × 60k） | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` 記憶化（×150k） | `88.1 ms` | **`16.9 ms`** | **5.21×** |

</details>

## 加速原理

SimTurbo 縮小市民挑選家具時的候選範圍，略過距離過遠的區域效果，再用 C++23 批次計算尋路距離。不改寫 `Game/Bin` 的遊戲檔案。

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
<summary><strong>架構圖與原生模組</strong></summary>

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

</details>

<details>
<summary><strong>取樣紀錄與效能瓶頸</strong></summary>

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

</details>

<details>
<summary><strong>建置及測試原始碼</strong></summary>

使用 Windows x64、支援 C++23 模組的 MSVC 和 64 位元 Python 3.7。測試版使用標準 Python，遊戲版本另連結 `python37_x64.dll`。

- **測試範圍** 本機測試包含 41 組功能檢查。若有遊戲腳本封存檔，還會驗證 94 項 EA v1.130 位元組碼契約。缺少遊戲檔案的 CI 會跳過此步驟。原生模組須與腳本套件放在同一目錄，可用 `simturbo.stats` 查看載入路徑。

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

## 市民坐下了，文件搬家了

EA 讓我的模擬市民花了一下午決定坐哪裡。微軟倒是很果斷，沒問我就替「文件」挑好了住處。於是我各寫了一個工具。

如果市民終於坐下了，歡迎給 [SimTurbo](https://github.com/SupersetFish/SimTurbo) 一顆星。想把 Windows 使用者資料夾搬回本機，也可以看看 [Fuck-OneDrive](https://github.com/SupersetFish/Fuck-OneDrive)，有幫助的話也請給它一顆星。點星免費，不用等套件打折。

## 開發與貢獻

**[SupersetFish](https://github.com/SupersetFish)** · 專案負責人，負責實機測試與版本發布決策

**AI 輔助開發**

- **[Gemini 4 Neon](https://github.com/gemini-code-assist)** (Google Antigravity) · 初版 C++23 與 AVX2 加速引擎、效能分析工具及迴歸測試
- **[GPT-6.3 Astra](https://github.com/codex)** (OpenAI Codex) · 獨立審查、效能最佳化、相容性檢查、更新通知與發布驗證

## 授權與免責聲明

本專案為獨立開源效能專案，與 Electronic Arts Inc. 或 Maxis 無任何關聯，依 [MIT License](LICENSE) 釋出。
