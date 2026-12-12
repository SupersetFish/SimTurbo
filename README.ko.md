<div align="center">

# SimTurbo

***The Sims 4*용 네이티브 C++23 + AVX2 시뮬레이션 런타임 가속기**

[![Release](https://img.shields.io/github/v/release/SupersetFish/SimTurbo?style=flat-square&color=2563eb)](https://github.com/SupersetFish/SimTurbo/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/SupersetFish/SimTurbo/ci-release.yml?style=flat-square&label=CI%20%26%20Attestation)](https://github.com/SupersetFish/SimTurbo/actions/workflows/ci-release.yml)
[![C++23](https://img.shields.io/badge/C%2B%2B23-Named%20Modules%20%2B%20AVX2-00599C?style=flat-square&logo=cplusplus&logoColor=white)](#아키텍처-및-네이티브-모듈)
[![Target](https://img.shields.io/badge/The%20Sims%204-v1.130%20%7C%20CPython%203.7%20x64-16a34a?style=flat-square)](#설치-및-사용법)
[![License](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md) · **한국어**

</div>

---

## 개요

**SimTurbo**는 *The Sims 4*(Windows x64)의 핵심 Python 시뮬레이션 루프에서 가장 비용이 큰 핫패스를 **C++23 + AVX2 네이티브 CPython 3.7 확장 모듈**(`simturbo_native_x64.pyd`)로 이전하는 오픈소스 성능 런타임입니다.

타임슬라이스 수치만 조정하거나 타임아웃으로 요소를 강제 제거하는 기존 스크립트 모드와 달리, SimTurbo는 대형 부지의 알고리즘 복잡도를 직접 낮추고 분당 수백만 회 발생하는 Python 인터프리터 스택 프레임 및 임시 객체 할당을 제거합니다. 또한 하드웨어 단조 클록 기반 폐루프 적응형 페이싱 제어기와 문제 모드를 추적하는 결정론적 라이브락 감시기(`simturbo.diag`)를 통합 제공합니다.

- **게임 바이너리 무수정**: `Game/Bin` 내 공식 실행 파일이나 DLL을 일절 수정하지 않습니다.
- **재현 가능한 클라우드 빌드 및 증명 서명**: Release 바이너리는 `/MT` 정적 링크(추가 VC++ 런타임 불필요)로 GitHub Actions에서 공개 소스로부터 자동 빌드되며 [Build Provenance Attestation](https://github.com/SupersetFish/SimTurbo/attestations)으로 암호화 서명됩니다.
- **엄격한 의미적 동등성**: 75개 EA `v1.130` 바이트코드 계약 검증과 19개 동등성/회귀/참조 카운트 누수 테스트를 통과했으며 게임플레이 기능을 축소하지 않습니다.
- **모든 공식 언어 호환**: 엔진 내부 심볼 계층에서만 동작(STBL 문자열 덮어쓰기 없음)하여 *The Sims 4*의 18개 공식 언어 버전 모두와 호환됩니다. 콘솔 응답은 `en`, `zh-CN`, `zh-TW`, `ja`, `ko`를 자동 감지합니다.
- **실시간 무손실 전환**: `simturbo.l1 off` / `simturbo.l1 on`으로 게임 도중 순정 구현과 즉시 비교할 수 있습니다.

---

## 원인 분석: *The Sims 4* 시뮬레이션 렉의 구조적 병목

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

---

## 아키텍처 및 네이티브 모듈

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

---

## 실측 성능 결과

> **테스트 환경**: AMD Ryzen 7 9800X3D (16T) · NVIDIA RTX 5080 16 GB · 32 GB DDR5 · Windows 11 · *The Sims 4* `v1.130.84.1020` (118 DLC + 58 스크립트 모드).

### A. 인게임 실측 텔레메트리

| 실측 시나리오 | 지표 | EA 순정 기준 | SimTurbo 적용 | 개선 효과 |
| :--- | :--- | ---: | ---: | :--- |
| **동일 세이브 실시간 A/B 전환 (L1 Python)** | 평균 `Zone.update` 프레임 시간 | `36.64 ms` | **`18.65 ms`** | **-49.1%** |
| **동일 세이브 실시간 A/B 전환 (L1 Python)** | `>= 33 ms` 지연 프레임 비율 | `28.3%` | **`11.3%`** | **60.1% 감소** |
| **동일 세이브 실시간 A/B 전환 (L1 Python)** | `clear_all_caches` 호출 빈도 | `191.1 회/초` | **`104.1 회/초`** | **45.5% 감소** |
| **코퍼데일 고등학교 (3,642 오브젝트, 54분)** | 1배속(`NORMAL`) 최악 정지 피크 | `8,878.2 ms` | **`698.0 ms`** | **피크 정지 12.7× 감소** |
| **코퍼데일 고등학교 (3,642 오브젝트, 54분)** | 심각 정지 밀도 (`>= 500 ms`) | `0.158%` (122 프레임) | **`0.018%`** (10 / 54,207) | **밀도 18× 감소** |
| **주거 부지 (26분, 20,775 활성 프레임)** | 전체 / 1배속 평균 `Zone.update` | — | **`6.11 ms` / `2.98 ms`** (`P50 < 2 ms`) | **`>= 33 ms` 비율 3.1%** |

### B. 재현 가능한 CPython 3.7.0 마이크로 벤치마크 (19종, `v1.0.1`)

| 벤치마크 | 워크로드 (완전 동등성 검증 완료) | 기준 시간 | SimTurbo `v1.0.1` | 가속 배율 |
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
| **Bench J** | `ReservationMixin.may_reserve` 빈 예약 경로 (×50k) | `47.3 ms` | **`3.1 ms`** | **15.2×** |
| **Bench K** | `Sim.sim_info` / `species` / `age` LUT (×200k) | `158.5 ms` | **`44.6 ms`** | **3.55×** |
| **Bench L** | `CompoundTestList.run_tests` 네이티브 단락 (×200k) | `151.9 ms` | **`44.9 ms`** | **3.38×** |
| **Bench M** | `algos.shortest_path_gen` 네이티브 A* (120노드 × 400) | `45.7 ms` | **`11.3 ms`** | **4.04×** |
| **Bench N** | `Resolver.__call__` 4-in-1 평가 (×150k) | `185.1 ms` | **`44.3 ms`** | **4.18×** |
| **Bench O** | `sims4.math.LinearCurve.get` 배정밀도 보간 (×300k) | `124.4 ms` | **`30.5 ms`** | **4.08×** |
| **Bench P** | HotPack 4종 복합 (Tags / Avail / Desire / Event ×200k) | `163.0 ms` | **`67.2 ms`** | **2.43×** |
| **Bench Q** | `SuperInteraction.potential_interactions` + AOP (×150k) | `132.0 ms` | **`47.3 ms`** | **2.79×** |
| **Bench R** | `ScriptObject.super_affordances` (20개 × 60k) | `127.8 ms` | **`21.8 ms`** | **5.88×** |
| **Bench S** | `PostureManifestEntry.intersect` 메모화 (×150k) | `88.1 ms` | **`16.9 ms`** | **5.21×** |

---

## 설치 및 사용법

1. [Releases](https://github.com/SupersetFish/SimTurbo/releases/latest)에서 `SimTurbo_v1.0.1.zip`을 다운로드합니다 (Windows 10/11 64-bit, `/MT` 정적 링크; 구형 비-AVX2 CPU는 런타임 CPUID 감지 후 순수 Python 엔진으로 안전 폴백).
2. `문서\Electronic Arts\The Sims 4\Mods\`에 압축을 풀어 `.ts4script`와 `.pyd`가 **`Mods` 기준 최대 1단계 하위 폴더**(`Mods\SimTurbo\`)에 위치하도록 배치합니다.
3. `localthumbcache.package`를 삭제하고, 게임 설정에서 커스텀 콘텐츠 및 스크립트 모드를 활성화한 뒤 실행합니다.
4. 게임 내 치트 콘솔(`Ctrl + Shift + C`): `simturbo.status`, `simturbo.diag`, `simturbo.l1 off|on`, `simturbo.mod <module> on|off`, `simturbo.topk <1-12>`.

### 모드 공존
단독 사용을 권장하지만, **Simulation Flow Unleashed (SFU v3)** 또는 **Simulation Timeline Unclogger**가 함께 설치되어 있을 경우 로드 순서와 관계없이 자동 감지하여 중첩 훅만 `COEXIST` 모드로 안전하게 양보합니다.

---

## 소스에서 빌드

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\native\build_native.ps1
python .\tools\build.py
$env:SIMS4_DIR = "C:\Program Files\EA Games\The Sims 4"
python .\tests\test_simturbo_all.py
```

---

## 라이선스 및 면책 조항

본 프로젝트는 독립 오픈소스 성능 최적화 모드이며 Electronic Arts Inc. 또는 Maxis와 무관합니다. [MIT License](LICENSE)로 배포됩니다.
