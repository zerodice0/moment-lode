# MomentLode 구현 순서 초안

이 문서는 긴 영상에서 흥미로운 장면을 찾는 로컬 분석 워크벤치 `MomentLode`를 단계적으로 구현하기 위한 계획이다.

핵심 방향은 Python 백엔드를 단위 기능별 모듈로 나누고, CLI/API/UI는 그 모듈들을 조립해서 실행하는 것이다. 이렇게 하면 각 모듈을 독립 테스트할 수 있고, 실제 모델이 없어도 mock adapter로 전체 흐름을 검증할 수 있다.

## 개발 전략

1차 목표는 CLI에서 핵심 기능을 구현하고 테스트하는 것이다. 영상 입력, window 추출, 분석 신호 생성, mock/model adapter 실행, 진행률 출력, 결과 저장, clip export까지 CLI에서 먼저 검증한다.

2차 목표는 UI를 붙이는 것이다. UI는 새 분석 로직을 다시 만들지 않고, 1차에서 검증한 job runner와 project store를 호출한다. 이렇게 하면 UI 구현 중에도 분석 품질 문제와 화면 문제를 분리해서 디버깅할 수 있다.

```mermaid
flowchart LR
    A["Phase 1: CLI Pipeline"] --> B["Unit / Integration Tests"]
    B --> C["Phase 2: Local API"]
    C --> D["Phase 3: Web UI"]
    D --> E["Phase 4: Real Model Benchmark"]
```

## 구현 원칙

- 작은 모듈 우선: 영상 처리, 신호 추출, 모델 호출, 랭킹, export를 분리한다.
- 순수 함수 우선: 점수 계산, 병합, 정렬, schema 변환은 파일 시스템이나 모델에 의존하지 않게 만든다.
- 외부 의존성 경계 분리: `ffmpeg`, 모델 런타임, 파일 저장소는 adapter로 감싼다.
- mock 가능성: 무거운 모델 없이도 job 진행률, 리포트, export 흐름을 테스트할 수 있어야 한다.
- 로컬 파일 기반 시작: 처음부터 DB 서버를 두지 않고 project 폴더와 JSON 상태 파일로 시작한다.

## 권장 모듈 구조

```text
moment_lode/
  core/
    schema.py          # Project, Window, Signal, ClipResult dataclass/Pydantic model
    scoring.py         # signal score -> candidate score 계산
    merging.py         # 가까운 후보 window를 clip으로 병합
    prompts.py         # 도메인별 모델 프롬프트
  video/
    probe.py           # ffprobe metadata
    frames.py          # ffmpeg frame/window extraction
    export.py          # 개별 clip / highlight reel export
  signals/
    motion.py          # 프레임 차이 기반 움직임 신호
    audio.py           # 볼륨 피크 기반 오디오 신호
    vlm_tags.py        # VLM 응답 태그를 signal로 변환
    ocr.py             # 나중 단계
  models/
    base.py            # ModelAdapter interface
    mock.py            # 테스트용 adapter
    minicpm.py         # MiniCPM-V 4.5 adapter
    qwen.py            # Qwen3-VL-8B adapter
    router.py          # fast/deep/compare/cascade 실행
  jobs/
    runner.py          # 분석 job orchestration
    progress.py        # stage/progress/ETA 이벤트
    store.py           # project 상태 저장/재개
  reports/
    html.py
    json_report.py
  api/
    app.py             # local web backend
  cli.py               # 개발/테스트용 CLI
```

처음부터 이 구조 전체를 만들 필요는 없다. 다만 파일 경계는 이 방향을 따라가면 나중에 웹 UI와 모델 adapter를 붙이기 쉽다.

## 처리 파이프라인

```mermaid
flowchart TD
    A["Video Input"] --> B["Probe Metadata"]
    B --> C["Extract Windows"]
    C --> D["Extract Signals"]
    D --> E["Build Candidate Scores"]
    E --> F["Model Analysis"]
    F --> G["Merge Windows into Clips"]
    G --> H["Review State"]
    H --> I["Export Clips / Reel"]
```

## 단계별 구현 순서

### Phase 0: 현재 CLI 정리

목표:
- 기존 CLI 초안을 유지하면서 core 로직을 테스트 가능한 모듈로 정리한다.
- 패키지와 CLI 이름은 `moment_lode` / `moment-lode` 기준으로 유지한다.

작업:
- schema를 명시적으로 정리한다.
- 분석 결과에 `signals`와 `selection_reasons` 필드를 추가한다.
- 기존 JSON/HTML report가 새 필드를 표시하게 만든다.

검증:
- 모델 없이 `--mock`으로 report 생성 가능
- 단위 테스트에서 score clamp, JSON parsing, clip merge 검증

### Phase 1: CLI 기반 Window와 Signal 후보 탐색

목표:
- 단일 프레임 분석에서 window 단위 분석으로 이동한다.
- AI 모델 전에 cheap signal로 후보를 줄인다.
- CLI 명령만으로 분석 결과와 export까지 검증한다.

작업:
- 영상에서 `t-2s, t, t+2s` 같은 window 프레임 묶음을 추출한다.
- 프레임 차이 기반 `motion` signal을 만든다.
- 오디오 볼륨 피크 기반 `audio_peak` signal을 만든다.
- VLM 태그를 `visual` signal로 변환한다.
- candidate score 계산 규칙을 만든다.
- CLI에서 progress, summary, JSON/HTML report를 출력한다.
- CLI에서 선택된 clip을 개별 export하거나 highlight reel로 합친다.

검증:
- 짧은 테스트 영상에서 window 목록 생성
- motion/audio score가 deterministic하게 계산됨
- 각 후보에 최소 하나 이상의 selection reason이 붙음
- mock adapter만으로 end-to-end CLI 테스트 통과

### Phase 2: CLI Job Runner와 진행률/재개

목표:
- 긴 작업이 멈추지 않았음을 UI/API에서 확인할 수 있게 한다.
- UI 없이도 CLI에서 긴 작업의 상태, 취소, 재개를 검증한다.

작업:
- `JobRunner`가 stage 이벤트를 발생시킨다.
- 진행률 단위를 window 수 기준으로 계산한다.
- ETA는 최근 N개 window 처리 시간으로 단순 계산한다.
- cancel flag를 두고 stage 사이에서 안전하게 중단한다.
- project 상태 JSON을 저장해서 재개 가능하게 한다.

검증:
- mock adapter로 100개 window job 실행
- progress event가 지속적으로 발생
- cancel 요청 후 상태가 `cancelled`로 저장
- 중단된 project를 CLI에서 재개 가능

### Phase 3: Local Web Backend

목표:
- CLI에서 검증된 job runner를 API로 감싼다.
- UI가 영상 선택, 분석 시작, 진행률 조회, 결과 조회, export 요청을 할 수 있게 한다.

작업:
- local API 엔드포인트 추가
- project 생성/열기
- job 시작/취소
- progress stream 또는 polling
- clip label update: `keep`, `maybe`, `reject`
- export 실행

검증:
- API 테스트에서 mock job 시작 후 완료 상태 확인
- label 변경이 project state에 저장됨
- API 결과가 CLI 결과 schema와 동일함

### Phase 4: Web UI MVP

목표:
- 사용자가 실제로 영상을 넣고 결과를 검토할 수 있는 화면을 만든다.
- 분석 로직은 UI에 넣지 않고 backend API만 호출한다.

작업:
- 영상 선택 화면
- 분석 설정 화면
- 진행 화면: progress, ETA, 현재 stage, 최근 로그
- 결과 화면: clip cards, preview, keep/maybe/reject
- export 화면: 선택 클립 개별 export, highlight reel export

검증:
- 10분 영상 기준 진행률이 멈추지 않음
- 완료 후 결과 카드가 표시됨
- 선택한 클립 export 가능

### Phase 5: Model Adapter 확장

목표:
- MiniCPM-V 4.5와 Qwen3-VL-8B를 같은 interface로 실행한다.
- 먼저 CLI에서 실제 모델 adapter를 검증하고, 이후 UI에 노출한다.

작업:
- `ModelAdapter.analyze_window(window, prompt) -> ModelResult` interface 확정
- MiniCPM adapter 구현
- Qwen adapter 구현
- `fast`, `deep`, `compare`, `cascade` router 구현
- 모델별 latency, 실패, raw response 기록

검증:
- mock/minicpm/qwen adapter가 같은 schema를 반환
- compare mode에서 두 모델 결과가 나란히 저장됨
- cascade mode에서 상위 후보만 2차 분석됨

### Phase 6: 품질 비교와 튜닝

목표:
- 어떤 모델과 scoring 방식이 실제로 유용한지 측정한다.

작업:
- 사용자 keep/reject 라벨 저장
- 모델별 keep rate 계산
- false positive 후보 샘플링
- signal별 기여도 리포트
- 도메인별 scoring weight 조정

검증:
- 같은 영상에서 MiniCPM/Qwen 결과 비교 가능
- keep된 클립의 공통 signal 확인 가능

## 테스트 전략

### 단위 테스트

대상:
- schema validation
- timestamp/window 계산
- signal score 계산
- candidate score 계산
- clip merge
- selection reason 생성
- export filename 생성

특징:
- 모델과 ffmpeg 없이 대부분 실행 가능해야 한다.

### 통합 테스트

대상:
- ffmpeg로 짧은 fixture 영상 생성
- frame/window extraction
- mock adapter 분석
- JSON/HTML report 생성
- 개별 clip export
- highlight reel export

특징:
- 실제 모델은 사용하지 않는다.
- CI나 로컬에서 빠르게 돌아야 한다.

### 수동 품질 테스트

대상:
- 게임 영상 3개
- 스쿠버 영상 3개
- 일반 영상 1개

측정:
- 상위 10개 후보 중 볼 가치 있는 클립 수
- obvious miss 개수
- window당 처리 시간
- 모델별 실패율
- 사용자가 근거를 보고 이해할 수 있는지

## 단위 모듈 실행 예시

개발 중에는 전체 앱을 띄우지 않고 다음처럼 개별 모듈을 실행할 수 있게 한다.

```bash
python -m moment_lode.video.probe sample.mp4
python -m moment_lode.video.frames sample.mp4 --every 5 --out tmp/windows
python -m moment_lode.signals.motion tmp/windows
python -m moment_lode.models.mock tmp/windows/window_0001.json
python -m moment_lode.jobs.runner sample.mp4 --mock
```

이 방식은 디버깅에 유리하다. 어떤 단계에서 문제가 생겼는지 바로 분리할 수 있다.

## 복잡도를 늦추는 결정

- DB는 처음에 쓰지 않는다. project 폴더와 JSON 상태 파일로 충분하다.
- 모델 서버 abstraction은 필요한 만큼만 만든다. 처음엔 `ModelAdapter` interface 하나면 된다.
- 미니게임은 진행률과 cancel이 안정화된 뒤 넣는다.
- OCR과 웃음 감지는 MVP 2 이후로 둔다. MVP 1은 오디오 볼륨 피크와 VLM 태그로 시작한다.
- 전문 편집 타임라인은 만들지 않는다. trim/export/highlight reel에 집중한다.

## 첫 번째 구현 목표

가장 먼저 만들 목표는 다음 하나다.

```text
CLI에서 영상 하나를 넣으면 mock model로 window 분석 job이 돌고,
진행률이 터미널에 표시되며,
완료 후 selection reason이 붙은 후보 클립 목록과 report가 생성되고,
선택된 클립을 개별 export하거나 highlight reel로 합칠 수 있다.
```

이 목표가 통과하면 실제 MiniCPM/Qwen adapter를 붙여도 전체 제품 흐름은 흔들리지 않는다.
