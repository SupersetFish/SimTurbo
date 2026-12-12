<div align="center">

# SimTurbo

『The Sims 4』의 붐비는 부지에서 심이 행동을 시작하기까지의 대기 시간을 줄입니다.

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest) [![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml) [![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md) · **한국어**

**[↓ Windows용 다운로드](https://github.com/SupersetFish/SimTurbo/releases/latest)**　·　[설치 안내](#설치하기)　·　[측정 결과](#측정-결과)　·　[★ 스타로 응원하기](https://github.com/SupersetFish/SimTurbo)

</div>

> [!IMPORTANT]
> 공식 배포처는 [이 저장소의 Releases](https://github.com/SupersetFish/SimTurbo/releases/latest)뿐입니다. `.pyd`는 게임 권한으로 네이티브 코드를 실행하므로 재배포본과 통합팩은 피하세요.

<details>
<summary><strong>GitHub CLI로 ZIP과 네이티브 라이브러리 검증</strong></summary>

설치 전에 해당 릴리스 커밋의 [Python 소스](src/), [네이티브 소스](native/), [빌드 과정](.github/workflows/ci-release.yml)을 확인하세요. [GitHub CLI](https://cli.github.com/manual/gh_attestation_verify)로 다운로드 폴더에서 ZIP을 검증한 다음 압축을 푼 폴더에서 `.pyd`를 검증하세요. `v1.1.0`은 실제 버전으로 바꿔 주세요.

```powershell
$repo = "SupersetFish/SimTurbo"
$workflow = "$repo/.github/workflows/ci-release.yml"
$verify = @("--repo", $repo, "--signer-workflow", $workflow,
            "--deny-self-hosted-runners")

gh attestation verify .\SimTurbo_v1.1.0.zip @verify
```

압축을 푼 SimTurbo 폴더에서도 확인하세요.

```powershell
gh attestation verify .\simturbo_native_x64.pyd @verify
```

두 결과의 커밋과 워크플로가 해당 릴리스와 일치하는지 확인하세요. 검증에 실패하면 설치하지 마세요. 빌드 출처를 확인해도 코드의 안전성까지 보장되지는 않습니다.

</details>

## 시뮬레이션 처리 시간이 얼마나 줄었나요?

같은 저장 파일에서 Python 가속을 켰을 때 **평균 시뮬레이션 갱신 시간이 49.1% 감소**했습니다. 33ms 이상 걸린 갱신 비율은 **28.3%에서 11.3%**로 줄었습니다.

![Zone.update 36.64 ms → 18.65 ms · ≥33 ms 28.3% → 11.3%](docs/simulation.svg)

Ryzen 7 9800X3D에서 측정한 `Zone.update` 소요 시간입니다. 화면 FPS와 다른 저장 파일에서의 결과는 달라질 수 있습니다.

## 설치하기

**Windows 10 / 11 x64** · The Sims 4 `1.130.84.1020` · CPython 3.7 · C++23 / AVX2

1. 게임을 종료하고 정식 ZIP을 다운로드해 검증하세요. 압축을 푼 **SimTurbo** 폴더를 **Mods** 바로 아래에 넣으세요.
2. 게임 설정 → 기타에서 커스텀 콘텐츠 및 모드와 스크립트 모드를 허용하고 게임을 다시 시작하세요.
3. 가구를 열고 **Ctrl + Shift + C**를 누른 뒤 `simturbo.status`로 엔진을 확인하세요. AVX2가 없어도 Python 가속을 사용할 수 있습니다.

```text
Documents\Electronic Arts\The Sims 4\Mods\SimTurbo\
├── SimTurbo_L1.ts4script
├── simturbo_native_x64.pyd
├── SimTurbo_L1.cfg
└── SimTurbo_Profiler.ts4script    # 선택 사항
```

<details>
<summary><strong>콘솔 명령과 다른 모드 호환성</strong></summary>

| 명령 | 기능 |
| --- | --- |
| `simturbo.status` | 가속 상태, 버전 및 기능을 확인합니다. |
| `simturbo.l1 on` / `simturbo.l1 off` | 같은 저장 파일에서 가속 전후를 비교합니다. |
| `simturbo.l1 save_on` / `simturbo.l1 save_off` | 다시 시작해도 설정을 유지합니다. |
| `simturbo.mod <id> on` / `simturbo.mod <id> off` | 기능을 개별 전환합니다. `simturbo.modules`로 ID를 확인하세요. |
| `simturbo.topk <1–12>` | 같은 종류의 가구 후보 수를 설정합니다. |
| `simturbo.diag` | 시간축 개입 기록을 확인합니다. |
| `simprof.status` / `simprof.dump` | 선택형 프로파일러로 시간을 확인하거나 보고서를 저장합니다. |

**내 저장 파일에서 비교하기**

선택형 프로파일러를 설치한 다음 같은 부지와 게임 속도에서 `simturbo.l1 off`와 `simturbo.l1 on`을 번갈아 사용하세요. `simprof.dump`로 두 구간의 기록을 저장할 수 있습니다.

SFU 또는 Simulation Timeline Unclogger를 감지하면 중복 기능을 양보합니다. 충돌이 의심되면 저장 파일 복사본에서 한 번에 하나씩 테스트하세요.

</details>

## v1.1.0의 새 기능

게임 호환성은 오프라인으로 검사합니다. 업데이트 알림은 선택 사항이며 동의한 경우에만 인터넷에 연결합니다.

Mods 바로 아래에 SimTurbo 폴더를 넣으세요. [오프라인 검사](src/simturbo_l1/compat.py)가 시작 시 94개 항목을 확인하고 변경된 기능을 중지합니다. 게임 아카이브가 없거나 Python ABI가 맞지 않으면 가속을 끕니다. `simturbo.compat` 또는 `SimTurbo_Compatibility.json`에서 확인하세요. 모든 모드와의 호환성을 보장하지는 않습니다.

알림을 원하면 Optional의 [SimTurbo_UpdateChecker.ts4script](src/simturbo_updates/)를 기본 스크립트 옆에 넣으세요. 가구 진입 후 동의하면 24시간에 한 번까지 GitHub에서 최신 정식 버전을 확인합니다. GitHub에는 IP와 일반 요청 헤더가 표시됩니다. 저장 파일, 인증 정보, 모드 목록은 보내지 않으며 자동 설치하지 않습니다. 선택 파일을 제거하면 오프라인으로 쓸 수 있습니다.

94개 항목이 모두 통과했고 게임 버전, 아카이브 메타데이터, SimTurbo 버전과 규칙이 같으면 이전 결과를 재사용합니다. 보고서가 없거나 손상 또는 실패한 경우 다시 검사합니다. 강제 재검사하려면 게임 종료 후 `SimTurbo_Compatibility.json`을 삭제하세요.

`simturbo.help` · `simturbo.status` · `simturbo.modules` · `simturbo.stats` · `simturbo.counters` · `simprof.status`

`simturbo.updates status` · `simturbo.updates on` · `simturbo.updates off` · `simturbo.updates check` · `simturbo.updates skip` · `simturbo.updates unskip`

`SimTurbo_Updates.json` · [GitHub API](https://api.github.com/repos/SupersetFish/SimTurbo/releases/latest)

## 측정 결과

<details>
<summary><strong>게임 내 측정 결과 보기</strong></summary>

> **테스트 환경**: AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · *The Sims 4* `v1.130.84.1020` (118 DLC + 58 스크립트 모드).

| 실측 시나리오 | 지표 | EA 순정 기준 | SimTurbo 적용 | 개선 효과 |
| :--- | :--- | ---: | ---: | :--- |
| **동일 세이브 실시간 A/B 전환 (L1 Python)** | 평균 `Zone.update` 프레임 시간 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **동일 세이브 실시간 A/B 전환 (L1 Python)** | `>= 33 ms` 지연 프레임 비율 | `28.3%` | **`11.3%`** | **60.1% 감소** |
| **동일 세이브 실시간 A/B 전환 (L1 Python)** | `clear_all_caches` 호출 빈도 | `191.1 회/초` | **`104.1 회/초`** | **45.5% 감소** |
| **코퍼데일 고등학교 (3,642 오브젝트, 54분)** | 1배속(`NORMAL`) 최악 정지 피크 | `8,878.2 ms` | **`698.0 ms`** | **피크 정지 12.7× 감소** |
| **코퍼데일 고등학교 (3,642 오브젝트, 54분)** | 심각 정지 밀도 (`>= 500 ms`) | `0.158%` (122 프레임) | **`0.018%`** (10 / 54,207) | **정지 프레임 비율 약 89% 감소** |
| **주거 부지 (26분, 20,775 활성 프레임)** | 전체 / 1배속 평균 `Zone.update` | — | **`6.11 ms` / `2.98 ms`** (`P50 < 2 ms`) | **`>= 33 ms` 비율 3.1%** |

</details>

<details>
<summary><strong>v1.0.1 마이크로 벤치마크 19개</strong></summary>

이전 버전의 함수별 측정값입니다. J는 분기만 측정했으며 현재 테스트는 호환성 검사가 포함된 래퍼도 따로 측정합니다.

| 벤치마크 | 작업 | 기준 시간 | SimTurbo `v1.0.1` | 가속 배율 |
| :--- | :--- | ---: | ---: | :---: |
| **Bench A** | `configparser.read` 반복 읽기 (×1,500) | `669.8 ms` | **`7.7 ms`** | **87.2×** |
| **Bench B** | `@cached_test` 디스크립터 (×60k) | `31.7 ms` | **`15.0 ms`** | **2.11×** |
| **Bench C** | `Broadcaster` 공간 필터링 (1,525 × 30 × 20) | `170.2 ms` | **`27.3 ms`** | **6.23×** |
| **Bench D** | 동일 가구 Top-K 가지치기 (500 × 50, 상주 SoA) | `30.5 ms` (Py) | **`0.74 ms`** (핫 `0.58 ms`) | **41.1× – 52.7×** |
| **Bench E** | 대형 부지 Top-K 가지치기 (3,500 × 20, 상주 SoA) | `93.8 ms` (Py) | **`2.42 ms`** | **38.8×** |
| **Bench F** | `PostureGraph` A* 1000×1000 휴리스틱 (AVX2) | `130.3 ms` | **`0.42 ms`** | **312×** |
| **Bench G** | `CallableTestList.__call__` (×100k) | `46.4 ms` | **`18.4 ms`** | **2.53×** |
| **Bench H** | `Posture.is_valid_target` 고속 경로 (×100k) | `17.5 ms` | **`11.6 ms`** | **1.51×** |
| **Bench I** | `enumdict.items` 네이티브 이터레이터 (×100k) | `56.1 ms` | **`27.8 ms`** | **2.01×** |
| **Bench J** | 빈 예약 분기만 측정, 래퍼와 통계 처리 제외 (×50k) | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT (×200k) | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` 네이티브 단락 (×200k) | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` 네이티브 A* (120노드 × 400) | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 4-in-1 평가 (×150k) | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 배정밀도 보간 (×300k) | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | HotPack 4종 복합 (Tags / Avail / Desire / Event ×200k) | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP (×150k) | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances` (20개 × 60k) | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` 메모화 (×150k) | `88.1 ms` | **`16.9 ms`** | **5.21×** |

</details>

## 작동 원리

가구 후보를 좁히고 범위 밖 효과를 걸러 내며 경로 탐색 거리를 C++23으로 일괄 계산합니다. `Game/Bin`의 게임 파일은 수정하지 않습니다.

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
<summary><strong>구조와 네이티브 모듈</strong></summary>

| 모듈 (`native/`) | 역할 | 핵심 기법 |
| :--- | :--- | :--- |
| [CPythonAbi.ixx](native/CPythonAbi.ixx) | 자체 완결 CPython 3.7 x64 ABI 바인딩 | RAII `PyRef`, `GilReleaseGuard`, `PyBufferGuard` |
| [SpatialKernel.ixx](native/SpatialKernel.ixx) | 브로드캐스터 일괄 공간 컬링, Top-K 버킷팅 | **AVX2 256-bit SIMD**, **GIL 해제 실행**, $O(N)$ `std::nth_element` |
| [LotSpatialRegistry.ixx](native/LotSpatialRegistry.ixx) | 상주 SoA 공간 레지스트리(제로 마샬링) | 증분 더티 플래그 동기화, 슬롯 재활용 |
| [PostureHeuristic.ixx](native/PostureHeuristic.ixx) | `PostureGraph` A* 휴리스틱 일괄 사전 계산 | 직접 좌표 추출 + AVX2 허용 하한 계산 |
| [FastGraphSearch.ixx](native/FastGraphSearch.ixx) | `algos.shortest_path_gen` 네이티브 대체 | C++23 이진 최소 힙 + 직접 `Path` 이터레이터 |
| [FastCache.ixx](native/FastCache.ixx) | `@cached_test`(302개) 및 `@cached`(67개) 대체 | 네이티브 `tp_call`, `WeakSet`, 직접 버전 비교 |
| [FastDispatch.ixx](native/FastDispatch.ixx) | 고빈도 콜백·디스크립터·복합 테스트 가속 | `CallableTestList`, 256슬롯 `Age` LUT, `CompoundTestList.run_tests` |
| [FastEvalKernel.ixx](native/FastEvalKernel.ixx) | 10종 핵심 평가·보간·이벤트 고속 경로 | 4-in-1 `Resolver.__call__`, `TestSetInstance.__new__`, 배정밀도 `LinearCurve.get` |
| [FastAopPipeline.ixx](native/FastAopPipeline.ixx) | 상호작용 열거, AOP 생성, 자세 교집합 메모화 | 풀링 C 이터레이터, `PyWeakref_NewRef`, 4096 정적 캐시, 8192 `FastPairMemo` |
| [TimelineEngine.ixx](native/TimelineEngine.ixx) | 폐루프 적응형 페이싱 및 결정론적 라이브락 감시 | QPC 비대칭 EWMA, 1.5초 플레이어 VIP 버스트, 16슬롯 진단 링 |

</details>

<details>
<summary><strong>측정 기록 및 병목</strong></summary>

Ryzen 7 9800X3D, RTX 5080, 32 GB RAM 같은 최상위 시스템에서도 대형 부지나 다수의 모드가 설치된 환경에서는 심의 장시간 멈춤, 행동 취소 지연, 배속 시 심각한 프레임 스파이크가 반복 발생합니다.

근본 원인은 아키텍처 제약에 있습니다. **전체 게임플레이 시뮬레이션이 GIL에 묶인 단일 스레드 내장 CPython 3.7.0 인터프리터에서 실행됩니다.** 전체 118 DLC 세이브의 코퍼데일 고등학교(3,640+ 오브젝트, 20+ 심)를 저오버헤드 프로파일러(`Zone.update` 텔레메트리 + `_lsprof` 샘플링)로 계측한 결과, **단 20초 동안 61,039,480회의 Python 함수 호출(단일 코어 초당 약 305만 회)**이 기록되었습니다.

프로파일링으로 확인된 7가지 핵심 병목은 다음과 같습니다:

1. **동일 가구 $O(N)$ 전수 평가(시뮬레이션 CPU의 43.7% – 59.6%)**: `FullAutonomy._run_gen`이 기능이 동일한 책상·의자·컴퓨터 수십 개를 매번 모두 평가하며, 요청당 최대 **1,972개 오브젝트**와 단일 호출 최대 **2,909 ms** 정지를 유발합니다.
2. **초당 수백 회 전역 캐시 무효화(`clear_all_caches` 스톰)**: 상태 변경, 이벤트 전파, 심지어 툴팁 갱신까지 `clear_all_caches()`를 **초당 103 – 191회** 호출하여 `caches.py:133(wrapper)`가 20초간 **330,779회 / 누적 7.15초**를 허비합니다.
3. **자세 그래프 $O(N \times M)$ 거리 질의 및 순수 Python A* 탐색**: `_pathing.estimate_distance_between_multiple_points`가 **6,238회 / 20초**(자체 시간 1위), `algos.shortest_path_gen` 순수 Python 우선순위 큐 탐색이 **누적 3.58초 / 20초**를 점유합니다.
4. **마이크로 핫패스의 인터프리터 프레임 폭증**: 20초간 `Sim.sim_info` / `species` / `age`(**520만 회+**), `classproperty.__get__`(**105.7만 회**), `BaseObject.ref` + `AOP.target`(**114.8만 회**), `SuperInteraction.potential_interactions`(**74.0만 회**), `LinearCurve.get`(**63.5만 회**), `ScriptObject.super_affordances`(**54.2만 회**), `CallableTestList.__call__`(**52.8만 회**), `AffordanceObjectPair.__init__`(**37.8만 회**) 등이 순수 Python으로 반복 실행됩니다.
5. **브로드캐스터 $O(N \times B)$ 공간 매칭**: `BroadcasterService._update` 비용이 오브젝트 수와 브로드캐스터 수의 곱에 비례해 증가합니다.
6. **서드파티 스크립트 모드의 동기 디스크 I/O**: 단일 대형 모드가 **15초 동안 동기 `configparser.read()`를 1,784회** 호출해 **2.08초(활성 시뮬레이션의 약 30%)**를 소비하는 현상이 확인되었습니다.
7. **정적 타임슬라이스 및 데드락 보호 부재**: `TimeService.update`가 프레임 부하나 플레이어 명령 우선순위에 적응하지 못하며, 코루틴 무진행 라이브락 발생 시 원인 모드를 식별할 수 없습니다.

</details>

<details>
<summary><strong>소스 빌드 및 테스트</strong></summary>

Windows x64, C++23 모듈을 지원하는 MSVC, 64비트 Python 3.7이 필요합니다. 테스트용은 표준 Python에, 게임용은 `python37_x64.dll`에 연결됩니다.

- **테스트 범위** 기능 테스트 41개 그룹을 실행합니다. 게임 파일이 있으면 EA v1.130 바이트코드 계약 94개도 확인합니다. 게임 파일이 없는 CI에서는 이 검사를 건너뜁니다. 네이티브 라이브러리를 스크립트 패키지와 같은 폴더에 두고 `simturbo.stats`로 로드 경로를 확인하세요.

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

## 심은 앉고 문서 폴더는 이사하고

EA 덕분에 우리 심은 어디에 앉을지 정하는 데 오후를 다 씁니다. 반면 Microsoft는 제게 묻지도 않고 문서 폴더가 이사 갈 곳을 정해 주더군요. 그래서 각각 도구를 하나씩 만들었습니다.

심이 드디어 앉았다면 [SimTurbo](https://github.com/SupersetFish/SimTurbo)에 별을 눌러 주세요. Windows 사용자 폴더를 PC로 되돌리고 싶다면 [Fuck-OneDrive](https://github.com/SupersetFish/Fuck-OneDrive)도 살펴보세요. 도움이 됐다면 그쪽에도 별 하나 부탁드려요. 별은 키트 할인 기간이 아니어도 무료입니다.

## 개발 및 기여

**[SupersetFish](https://github.com/SupersetFish)** · 프로젝트 기획, 게임 플레이 테스트 및 릴리스 결정

**개발을 지원한 AI**

- **[Gemini 4 Neon](https://github.com/gemini-code-assist)** (Google Antigravity) · C++23 및 AVX2 기반 초기 구현, 프로파일러와 회귀 테스트
- **[GPT-6.3 Astra](https://github.com/codex)** (OpenAI Codex) · 독립 코드 검토, 성능 개선, 호환성 검사, 업데이트 알림 및 릴리스 검증

## 라이선스 및 면책 조항

본 프로젝트는 독립 오픈소스 성능 최적화 모드이며 Electronic Arts Inc. 또는 Maxis와 무관합니다. [MIT License](LICENSE)로 배포됩니다.
