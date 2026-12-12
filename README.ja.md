<div align="center">

# SimTurbo

***The Sims 4* 向けネイティブ C++23 + AVX2 シミュレーションランタイムアクセラレータ**

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml)
[![C++23](https://img.shields.io/badge/C%2B%2B23-Named%20Modules%20%2B%20AVX2-00599C?style=flat-square&logo=cplusplus&logoColor=white)](#アーキテクチャとネイティブモジュール)
[![Target](https://img.shields.io/badge/The%20Sims%204-v1.130%20%7C%20CPython%203.7%20x64-16a34a?style=flat-square)](#インストールと使用方法)
[![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · **日本語** · [한국어](README.ko.md)

</div>

---

## 概要

**SimTurbo** は、*The Sims 4*（Windows x64）向けのオープンソース・ネイティブシミュレーション高速化ランタイムです。ゲーム内の Python シミュレーションループにおける最頻出ホットパスを、**C++23 + AVX2 ネイティブ CPython 3.7 拡張モジュール**（`simturbo_native_x64.pyd`）へと置き換えます。

タイムスライス値の調整やタイムアウト強制破棄のみを行う従来のスクリプト Mod とは異なり、SimTurbo は大規模区画における計算量そのものを削減し、1 分間に数百万回発生する Python インタプリタフレームおよび一時オブジェクト割り当てを排除します。さらに、ハードウェア単調クロックに基づく閉ループ適応ペーシング制御と、原因 Mod を特定できる決定論的ライブロック監視機能（`simturbo.diag`）を統合しています。

- **ゲーム本体のバイナリ改変なし**：`Game/Bin` 配下の公式ファイルには一切手を加えません。
- **再現可能なクラウドビルドと署名証明**：Release バイナリは `/MT` 静的リンク（外部 VC++ ランタイム不要）で GitHub Actions 上で公開ソースから自動ビルドされ、[Build Provenance Attestation](https://github.com/SupersetFish/SimTurbo/attestations) により暗号署名されます。
- **厳密なセマンティクス等価性**：75 件の EA `v1.130` バイトコード契約検査と 19 組の等価性・監査回帰・参照カウントリーク検証を通過しており、ゲームプレイ仕様の削減はありません。
- **全 18 言語版に完全対応**：エンジン内部シンボルのみを扱うため STBL 文字列の上書きがなく、すべての公式言語版 *The Sims 4* で動作します。チートコンソール出力は `en` / `zh-CN` / `zh-TW` / `ja` / `ko` を自動判別します。
- **実行時の無損失ホット切替**：ゲーム内で `simturbo.l1 off` / `simturbo.l1 on` を実行することで、標準実装とのリアルタイム A/B 比較が可能です。

---

## 原因分析：*The Sims 4* でシミュレーション遅延が発生する構造的要因

Ryzen 7 9800X3D・RTX 5080・32 GB RAM といったハイエンド環境でも、大規模区画や多数の Mod 導入環境ではシムの長時間硬直、行動キャンセルの遅延、倍速時のフレームスパイクが発生します。

根本原因はアーキテクチャにあります。**ゲームプレイシミュレーション全体が、GIL に制約された単一スレッドの組み込み CPython 3.7.0 インタプリタ上で実行されています。** 全 118 DLC 導入セーブのコッパーデール高校（3,640+ オブジェクト・20+ シム）を低オーバーヘッドプロファイラ（`Zone.update` 計測 + `_lsprof` サンプリング）で実測したところ、**わずか 20 秒間で 61,039,480 回の Python 関数呼び出し（1 コアあたり約 305 万回/秒）**が観測されました。

計測により、以下の 7 つの構造的ボトルネックが特定されています。

1. **同一オブジェクトに対する $O(N)$ 全探索（シミュレーション CPU の 43.7% – 59.6%）**：`FullAutonomy._run_gen` が同一機能の机・椅子・PC をすべて毎回スコア評価し、1 リクエストあたり最大 **1,972 オブジェクト**、単一呼び出しで最大 **2,909 ms** の停止を引き起こします。
2. **高頻度なグローバルキャッシュ全消去（`clear_all_caches` ストーム）**：状態変化・イベント通知・ツールチップ更新により `clear_all_caches()` が **毎秒 103 – 191 回**呼び出され、`caches.py:133(wrapper)` が 20 秒間で **330,779 回 / 累積 7.15 秒**を空費します。
3. **姿勢グラフ $O(N \times M)$ 距離問い合わせと純 Python A* 探索**：`_pathing.estimate_distance_between_multiple_points` が **6,238 回 / 20 秒**（自己時間 1 位）、`algos.shortest_path_gen` の純 Python 優先度キュー探索が **累積 3.58 秒 / 20 秒**を占有します。
4. **マイクロホットパスでのフレーム・オブジェクト割り当て膨張**：20 秒間で `Sim.sim_info` / `species` / `age`（**520 万回以上**）、`classproperty.__get__`（**105.7 万回**）、`BaseObject.ref` + `AOP.target`（**114.8 万回**）、`SuperInteraction.potential_interactions`（**74.0 万回**）、`LinearCurve.get`（**63.5 万回**）、`ScriptObject.super_affordances`（**54.2 万回**）、`CallableTestList.__call__`（**52.8 万回**）、`AffordanceObjectPair.__init__`（**37.8 万回**）が純 Python で実行されます。
5. **ブロードキャスターの $O(N \times B)$ 空間ペア判定**：`BroadcasterService._update` の負荷がオブジェクト数とブロードキャスター数の積に比例して増大します。
6. **サードパーティ Mod による同期ディスク I/O**：単一の大型 Mod が **15 秒間に 1,784 回の同期 `configparser.read()`** を発行し、**2.08 秒（アクティブフレームの約 30%）**を占有する事例を確認しました。
7. **固定タイムスライスとデッドロック保護の欠如**：`TimeService.update` が負荷変動やプレイヤー操作優先を考慮せず、コルーチンのゼロ進行ライブロック発生時に原因 Mod を特定できません。

---

## アーキテクチャとネイティブモジュール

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

| モジュール（`native/`） | 担当領域 | 主な実装技術 |
| :--- | :--- | :--- |
| [CPythonAbi.ixx](native/CPythonAbi.ixx) | 自己完結型 CPython 3.7 x64 ABI バインディング | RAII `PyRef`、`GilReleaseGuard`、`PyBufferGuard` |
| [SpatialKernel.ixx](native/SpatialKernel.ixx) | ブロードキャスター一括空間カリング・Top-K 枝刈り | **AVX2 256-bit SIMD**、**GIL 解放実行**、$O(N)$ `std::nth_element` |
| [LotSpatialRegistry.ixx](native/LotSpatialRegistry.ixx) | 常駐 SoA 空間レジストリ（ゼロマーシャリング） | 差分ダーティフラグ更新、破棄スロット再利用 |
| [PostureHeuristic.ixx](native/PostureHeuristic.ixx) | `PostureGraph` A* ヒューリスティック一括前計算 | 直接座標読み出し + AVX2 許容距離下界 |
| [FastGraphSearch.ixx](native/FastGraphSearch.ixx) | `algos.shortest_path_gen` ネイティブ置換 | C++23 二分最小ヒープ + 直接 `Path` イテレータ |
| [FastCache.ixx](native/FastCache.ixx) | `@cached_test`（302 クラス）および `@cached`（67 関数） | ネイティブ `tp_call`、`WeakSet` 管理、バージョン直比較 |
| [FastDispatch.ixx](native/FastDispatch.ixx) | 高頻度コールバック・ディスクリプタ・複合テスト高速化 | `CallableTestList`、256 スロット `Age` LUT、`CompoundTestList.run_tests` |
| [FastEvalKernel.ixx](native/FastEvalKernel.ixx) | 10 種の評価・補間・イベント高速パス | 4-in-1 `Resolver.__call__`、`TestSetInstance.__new__`、倍精度 `LinearCurve.get` |
| [FastAopPipeline.ixx](native/FastAopPipeline.ixx) | インタラクション列挙・AOP 生成・姿勢交差メモ化 | プール化 C イテレータ、`PyWeakref_NewRef`、4096 静的キャッシュ、8192 `FastPairMemo` |
| [TimelineEngine.ixx](native/TimelineEngine.ixx) | 適応ペーシング制御 & 決定論的デッドロック監視 | QPC 非対称 EWMA、1.5 秒プレイヤー VIP バースト、16 枠原因診断リング |

---

## パフォーマンス実測結果

> **計測環境**：AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · *The Sims 4* `v1.130.84.1020`（全 118 DLC + 58 スクリプト Mod）。

### A. 実機ゲーム内テレメトリ

| 実測シナリオ | 指標 | EA 標準ベースライン | SimTurbo 適用後 | 改善幅 |
| :--- | :--- | ---: | ---: | :--- |
| **同一セーブ熱切替 A/B（L1 Python 段階）** | `Zone.update` 平均フレーム時間 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **同一セーブ熱切替 A/B（L1 Python 段階）** | `>= 33 ms` 遅延フレーム率 | `28.3%` | **`11.3%`** | **60.1% 削減** |
| **同一セーブ熱切替 A/B（L1 Python 段階）** | `clear_all_caches` 頻度 | `191.1 回/秒` | **`104.1 回/秒`** | **45.5% 削減** |
| **コッパーデール高校（3,642 物体・54 分）** | 1 倍速（`NORMAL`）最大停止時間 | `8,878.2 ms` | **`698.0 ms`** | **ピーク停止 12.7× 低減** |
| **コッパーデール高校（3,642 物体・54 分）** | 重度停止密度（`>= 500 ms`） | `0.158%`（122 枠） | **`0.018%`**（10 / 54,207 枠） | **密度 18× 低減** |
| **住宅区画（26 分・20,775 アクティブ枠）** | 全体 / 1 倍速 `Zone.update` 平均 | — | **`6.11 ms` / `2.98 ms`**（`P50 < 2 ms`） | **`>= 33 ms` 枠 3.1%** |

### B. 再現可能な CPython 3.7.0 マイクロベンチマーク（全 19 項目・`v1.0.1`）

| ベンチマーク | ワークロード（完全等価性検証済み） | ベースライン | SimTurbo `v1.0.1` | 高速化倍率 |
| :--- | :--- | ---: | ---: | :---: |
| **Bench A** | `configparser.read` 反復読み込み（×1,500） | `669.8 ms` | **`7.7 ms`** | **87.2×** |
| **Bench B** | `@cached_test` ディスクリプタ（×60k） | `31.7 ms` | **`15.0 ms`** | **2.11×** |
| **Bench C** | `Broadcaster` 空間フィルタ（1,525 × 30 × 20） | `170.2 ms` | **`27.3 ms`** | **6.23×** |
| **Bench D** | 同一家具 Top-K 枝刈り（500 × 50・常駐 SoA） | `30.5 ms` (Py) | **`0.74 ms`**（ホット `0.58 ms`） | **41.1× – 52.7×** |
| **Bench E** | 大規模区画 Top-K 枝刈り（3,500 × 20・常駐 SoA） | `93.8 ms` (Py) | **`2.42 ms`** | **38.8×** |
| **Bench F** | `PostureGraph` A* 1000×1000 ヒューリスティック（AVX2） | `130.3 ms` | **`0.42 ms`** | **312×** |
| **Bench G** | `CallableTestList.__call__`（×100k） | `46.4 ms` | **`18.4 ms`** | **2.53×** |
| **Bench H** | `Posture.is_valid_target` 高速パス（×100k） | `17.5 ms` | **`11.6 ms`** | **1.51×** |
| **Bench I** | `enumdict.items` ネイティブ反復（×100k） | `56.1 ms` | **`27.8 ms`** | **2.01×** |
| **Bench J** | `ReservationMixin.may_reserve` 空予約パス（×50k） | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT（×200k） | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` ネイティブ短絡（×200k） | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` ネイティブ A*（120 頂点 × 400） | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 4-in-1 評価（×150k） | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 倍精度補間（×300k） | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | HotPack 4 種複合（Tags / Avail / Desire / Event ×200k） | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP（×150k） | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances`（20 項目 × 60k） | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` メモ化（×150k） | `88.1 ms` | **`16.9 ms`** | **5.21×** |

---

## インストールと使用方法

1. [Releases](https://github.com/SupersetFish/SimTurbo/releases/latest) から `SimTurbo_v1.0.1.zip` をダウンロードします（Windows 10/11 64-bit・`/MT` 静的リンク、非 AVX2 CPU では実行時 CPUID 検出により純 Python エンジンへ自動フォールバック）。
2. `ドキュメント\Electronic Arts\The Sims 4\Mods\` へ展開し、`.ts4script` と `.pyd` が **`Mods` 直下から最大 1 階層以内**（`Mods\SimTurbo\`）に配置されていることを確認します。
3. `localthumbcache.package` を削除し、ゲーム設定でカスタムコンテンツとスクリプト Mod を有効にして起動します。
4. ゲーム内で `Ctrl + Shift + C` を押し、`simturbo.status` / `simturbo.diag` / `simturbo.l1 off|on` / `simturbo.mod <module> on|off` / `simturbo.topk <1-12>` を利用できます。

### 他 Mod との共存
SimTurbo 単体での運用を推奨しますが、**Simulation Flow Unleashed (SFU v3)** または **Simulation Timeline Unclogger** が同時導入されている場合は、読み込み順に関わらず自動検出し該当フックのみ `COEXIST` モードへ安全に譲歩します。

---

## ソースからのビルド

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1
python .\tools\build.py
$env:SIMS4_DIR = "C:\Program Files\EA Games\The Sims 4"
python .\tests\test_simturbo_all.py
```

---

## ライセンスと免責事項

本プロジェクトは独立したオープンソース最適化 Mod であり、Electronic Arts Inc. および Maxis とは一切関係ありません。[MIT License](LICENSE) の下で公開されています。
