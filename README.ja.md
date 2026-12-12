<div align="center">

# SimTurbo

『The Sims 4』の混雑した区画で、シムが動き出すまでの待ち時間を短くします。

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest) [![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml) [![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · **日本語** · [한국어](README.ko.md)

**[↓ Windows 版をダウンロード](https://github.com/SupersetFish/SimTurbo/releases/latest)**　·　[導入手順](#インストール)　·　[実測結果](#実測結果)　·　[★ スターで応援](https://github.com/SupersetFish/SimTurbo)

</div>

> [!IMPORTANT]
> 公式配布先は[このリポジトリの Releases](https://github.com/SupersetFish/SimTurbo/releases/latest) のみです。`.pyd` はゲームと同じ権限で動作します。転載版や再配布パックは避けてください。

<details>
<summary><strong>GitHub CLI で ZIP とネイティブライブラリを検証</strong></summary>

導入前にリリース時のコミットで [Python コード](src/)、[ネイティブコード](native/)、[ビルド手順](.github/workflows/ci-release.yml) を確認してください。[GitHub CLI](https://cli.github.com/manual/gh_attestation_verify) を使い、ダウンロード先で ZIP を、展開先で `.pyd` を検証します。`v1.1.0` は実際のバージョンに置き換えてください。

```powershell
$repo = "SupersetFish/SimTurbo"
$workflow = "$repo/.github/workflows/ci-release.yml"
$verify = @("--repo", $repo, "--signer-workflow", $workflow,
            "--deny-self-hosted-runners")

gh attestation verify .\SimTurbo_v1.1.0.zip @verify
```

展開した SimTurbo フォルダーでも検証します。

```powershell
gh attestation verify .\simturbo_native_x64.pyd @verify
```

両方のコミットとワークフローがリリースと一致するか確認し、検証できなければ導入を見送ってください。ビルドの出所を確認できても、コードの安全性までは保証されません。

</details>

## シミュレーションの処理時間は？

同じセーブで Python 高速化をオンにすると、**シミュレーション更新の平均時間が 49.1% 短縮**されました。33 ミリ秒以上かかった更新の割合は **28.3% から 11.3%** になりました。

![Zone.update 36.64 ms → 18.65 ms · ≥33 ms 28.3% → 11.3%](docs/simulation.svg)

Ryzen 7 9800X3D で `Zone.update` を計測。描画 FPS への効果や別のセーブでの結果は異なります。

## インストール

**Windows 10 / 11 x64** · The Sims 4 `1.130.84.1020` · CPython 3.7 · C++23 / AVX2

1. ゲームを終了し、正式版 ZIP をダウンロードして検証します。展開した **SimTurbo** フォルダーを **Mods** の直下に置きます。
2. ゲームオプション → その他でカスタムコンテンツとスクリプト Mod を許可し、再起動します。
3. 世帯を開き **Ctrl + Shift + C** で `simturbo.status` を入力して動作を確認します。AVX2 非対応でも Python 層が使えます。

```text
Documents\Electronic Arts\The Sims 4\Mods\SimTurbo\
├── SimTurbo_L1.ts4script
├── simturbo_native_x64.pyd
├── SimTurbo_L1.cfg
└── SimTurbo_Profiler.ts4script    # 計測用・任意
```

<details>
<summary><strong>コマンドと他の Mod との併用</strong></summary>

| コマンド | 機能 |
| --- | --- |
| `simturbo.status` | 動作状況、バージョン、各機能を確認します。 |
| `simturbo.l1 on` / `simturbo.l1 off` | 同じセーブで高速化の有無を比較します。 |
| `simturbo.l1 save_on` / `simturbo.l1 save_off` | 再起動後も設定を保持します。 |
| `simturbo.mod <id> on` / `simturbo.mod <id> off` | 個別の機能を切り替えます。`simturbo.modules` で ID を確認できます。 |
| `simturbo.topk <1–12>` | 同種の家具の候補数を指定します。 |
| `simturbo.diag` | タイムラインへの介入記録を表示します。 |
| `simprof.status` / `simprof.dump` | 計測結果の表示と書き出しには計測用 Mod が必要です。 |

**自分のセーブで比較する**

計測用 Mod を導入し、同じ区画とゲーム速度で `simturbo.l1 off` と `simturbo.l1 on` を切り替えます。`simprof.dump` で両方の記録を書き出せます。

SFU や Simulation Timeline Unclogger の検出時は重複する処理を譲ります。競合が疑われる場合はセーブのコピーで個別に確認してください。

</details>

## v1.1.0 の新機能

ゲームの互換性はオフラインで確認します。更新通知は任意で、同意した場合のみ通信します。

Mods 直下に SimTurbo フォルダーを置きます。[オフライン検査](src/simturbo_l1/compat.py) が起動時に 94 項目を確認し、変更のある機能を停止します。ゲームのアーカイブがない場合や Python ABI が合わない場合は加速を停止します。`simturbo.compat` または `SimTurbo_Compatibility.json` で結果を確認できます。すべての Mod との互換性を保証するものではありません。

通知が必要なら Optional の [SimTurbo_UpdateChecker.ts4script](src/simturbo_updates/) をメインスクリプトと同じ場所に置きます。世帯を開いて同意すると、24 時間に最大 1 回 GitHub で最新の正式版を確認します。GitHub には IP と通常のヘッダーが伝わります。セーブ、認証情報、Mod 一覧は送信しません。自動インストールはありません。ファイルを外せばオフラインで使えます。

94 項目に合格し、ゲームの版、アーカイブ情報、SimTurbo の版と検査規則に変更がなければ、前回の結果を再利用します。欠損・破損時や不合格時は再検査します。強制的に再検査するにはゲーム終了後に `SimTurbo_Compatibility.json` を削除します。

`simturbo.help` · `simturbo.status` · `simturbo.modules` · `simturbo.stats` · `simturbo.counters` · `simprof.status`

`simturbo.updates status` · `simturbo.updates on` · `simturbo.updates off` · `simturbo.updates check` · `simturbo.updates skip` · `simturbo.updates unskip`

`SimTurbo_Updates.json` · [GitHub API](https://api.github.com/repos/SupersetFish/SimTurbo/releases/latest)

## 実測結果

<details>
<summary><strong>ゲーム内での計測結果を表示</strong></summary>

> **計測環境**：AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · *The Sims 4* `v1.130.84.1020`（全 118 DLC + 58 スクリプト Mod）。

| 実測シナリオ | 指標 | EA 標準ベースライン | SimTurbo 適用後 | 改善幅 |
| :--- | :--- | ---: | ---: | :--- |
| **同一セーブ熱切替 A/B（L1 Python 段階）** | `Zone.update` 平均フレーム時間 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **同一セーブ熱切替 A/B（L1 Python 段階）** | `>= 33 ms` 遅延フレーム率 | `28.3%` | **`11.3%`** | **60.1% 削減** |
| **同一セーブ熱切替 A/B（L1 Python 段階）** | `clear_all_caches` 頻度 | `191.1 回/秒` | **`104.1 回/秒`** | **45.5% 削減** |
| **コッパーデール高校（3,642 物体・54 分）** | 1 倍速（`NORMAL`）最大停止時間 | `8,878.2 ms` | **`698.0 ms`** | **ピーク停止 12.7× 低減** |
| **コッパーデール高校（3,642 物体・54 分）** | 重度停止密度（`>= 500 ms`） | `0.158%`（122 枠） | **`0.018%`**（10 / 54,207 枠） | **停止フレームの割合が約 89% 減少** |
| **住宅区画（26 分・20,775 アクティブ枠）** | 全体 / 1 倍速 `Zone.update` 平均 | — | **`6.11 ms` / `2.98 ms`**（`P50 < 2 ms`） | **`>= 33 ms` 枠 3.1%** |

</details>

<details>
<summary><strong>v1.0.1 のマイクロベンチマーク 19 項目</strong></summary>

過去の関数別の測定値です。J は分岐だけの測定です。現在は互換性検査を含む実装も個別に計測します。

| ベンチマーク | 負荷 | ベースライン | SimTurbo `v1.0.1` | 高速化倍率 |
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
| **Bench J** | 空き判定のみ。ラッパーと統計処理を除く (×50k) | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT（×200k） | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` ネイティブ短絡（×200k） | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` ネイティブ A*（120 頂点 × 400） | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 4-in-1 評価（×150k） | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 倍精度補間（×300k） | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | HotPack 4 種複合（Tags / Avail / Desire / Event ×200k） | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP（×150k） | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances`（20 項目 × 60k） | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` メモ化（×150k） | `88.1 ms` | **`16.9 ms`** | **5.21×** |

</details>

## 仕組み

家具の候補を絞り、範囲外の効果を除き、経路探索の距離を C++23 で一括計算します。`Game/Bin` のゲームファイルは変更しません。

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
<summary><strong>構成図とネイティブモジュール</strong></summary>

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

</details>

<details>
<summary><strong>計測メモとボトルネック</strong></summary>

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

</details>

<details>
<summary><strong>ソースのビルドとテスト</strong></summary>

Windows x64、C++23 モジュール対応の MSVC、64 ビット版 Python 3.7 を使用します。テスト版は標準 Python、ゲーム版は `python37_x64.dll` にリンクします。

- **テスト範囲** 機能テストは 41 組です。ゲームファイルがある場合は EA v1.130 のバイトコードを 94 項目検証します。ゲームのない CI ではこの検証を省略します。ネイティブライブラリはスクリプトと同じフォルダーに配置し、`simturbo.stats` で読み込み先を確認できます。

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

## シムの椅子とドキュメントの引っ越し

EA のシムは座る場所を決めるのに午後を丸ごと使います。一方、Microsoft は私に聞く間もなく「ドキュメント」の引っ越し先を決めてくれました。それぞれにツールを作りました。

シムがやっと座れたら [SimTurbo](https://github.com/SupersetFish/SimTurbo) にスターをぜひ。Windows のユーザーフォルダーを PC に戻したい方は [Fuck-OneDrive](https://github.com/SupersetFish/Fuck-OneDrive) もどうぞ。役に立ったら、こちらにもスターをお願いします。スターはセールを待たずに無料です。

## 開発とクレジット

**[SupersetFish](https://github.com/SupersetFish)** · プロジェクトの企画、実機テスト、リリース判断

**開発を支援した AI**

- **[Gemini 4 Neon](https://github.com/gemini-code-assist)** (Google Antigravity) · C++23 と AVX2 による初期実装、プロファイラー、回帰テスト
- **[GPT-6.3 Astra](https://github.com/codex)** (OpenAI Codex) · 独立したコードレビュー、性能改善、互換性チェック、更新通知、リリース検証

## ライセンスと免責事項

本プロジェクトは独立したオープンソース最適化 Mod であり、Electronic Arts Inc. および Maxis とは一切関係ありません。[MIT License](LICENSE) の下で公開されています。
