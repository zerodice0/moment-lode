# MomentLode 기능 설계 초안

MomentLode는 긴 영상을 로컬 AI로 분석해서 사람이 놓치기 쉬운 흥미 장면을 찾고, 사용자가 원하는 클립만 골라 export할 수 있게 하는 로컬 워크벤치다.

초기 대상은 게임 플레이 영상과 스쿠버다이빙 영상이다. 제품의 핵심 가치는 "긴 영상을 끝까지 보지 않아도, 검토할 만한 후보 장면을 빠르게 찾고 정리하는 것"이다.

## 제품 원칙

- 로컬 우선: 원본 영상과 분석 결과는 기본적으로 로컬에 남긴다.
- 긴 작업 신뢰성: 분석이 멈춘 것처럼 보이지 않아야 하고, 중단 후 재개할 수 있어야 한다.
- 사람이 최종 선택: AI는 후보를 찾고 근거를 제시하며, 최종 keep/reject는 사용자가 결정한다.
- 근거가 보이는 분석: 각 클립은 어떤 신호 때문에 후보가 되었는지 보여줘야 한다.
- 모델 교체 가능: MiniCPM-V 4.5, Qwen3-VL-8B, 향후 Gemma 계열을 같은 파이프라인에 붙일 수 있어야 한다.
- 단순한 첫 버전: 처음부터 편집툴 전체를 만들지 않고, 후보 탐색과 export에 집중한다.

## 핵심 사용자 흐름

```mermaid
flowchart TD
    A["영상 선택"] --> B["분석 프로필 선택"]
    B --> C["모델 모드 선택"]
    C --> D["분석 시작"]
    D --> E["진행 화면"]
    E --> F["후보 클립 생성"]
    F --> G["결과 검토"]
    G --> H{"사용자 선택"}
    H --> I["개별 클립 export"]
    H --> J["선택 클립 합쳐서 하이라이트 영상 생성"]
    H --> K["JSON/CSV/HTML 리포트 export"]
```

## 주요 화면

### 1. 영상 선택 화면

필수 기능:
- 파일 선택 버튼
- 드래그앤드롭
- 최근 작업 목록
- 지원 포맷 안내: `mp4`, `mov`, `mkv` 등 ffmpeg가 읽을 수 있는 포맷

있으면 좋은 기능:
- 영상 길이, 해상도, FPS 미리 표시
- 이전 분석 결과가 있으면 이어서 열기

### 2. 분석 설정 화면

필수 기능:
- 분석 프로필: `게임`, `스쿠버`, `일반`
- 모델 모드:
  - `Fast`: MiniCPM-V 4.5 중심
  - `Deep`: Qwen3-VL-8B 중심
  - `Compare`: 같은 후보를 두 모델이 모두 분석
  - `Cascade`: MiniCPM-V 4.5로 1차 탐색 후 Qwen3-VL-8B로 상위 후보 재분석
- 샘플링 강도: 빠름, 보통, 정밀
- 클립 앞뒤 여유 시간: 예를 들어 `3초`, `5초`, `10초`

나중 기능:
- 커스텀 프롬프트
- 게임별/다이빙 유형별 프리셋
- GPU/메모리 사용량 기반 자동 설정

### 3. 진행 화면

필수 기능:
- 전체 진행률
- 현재 단계 표시
- 현재 처리 중인 타임스탬프
- 처리한 window 수와 전체 window 수
- 예상 남은 시간
- 취소 버튼
- 최근 로그 5개

권장 단계 표시:
- 영상 정보 읽기
- 프레임/window 추출
- 빠른 후보 탐색
- 모델 분석
- 클립 병합
- 리포트 생성

미니게임은 선택 기능으로 둔다. 진행 화면 중앙에 작은 canvas 게임을 넣을 수 있지만, GPU/CPU 사용량이 모델 분석을 방해하지 않아야 한다.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> VideoSelected
    VideoSelected --> Queued
    Queued --> Probing
    Probing --> Sampling
    Sampling --> CandidateScan
    CandidateScan --> ModelAnalysis
    ModelAnalysis --> ClipMerging
    ClipMerging --> Ready
    Ready --> Exporting
    Exporting --> Completed
    Probing --> Error
    Sampling --> Error
    CandidateScan --> Error
    ModelAnalysis --> Error
    Ready --> Cancelled
    Queued --> Cancelled
    Sampling --> Cancelled
    ModelAnalysis --> Cancelled
```

### 4. 결과 검토 화면

필수 기능:
- 클립 카드 목록
- 각 카드에 썸네일, 시작/끝 시간, 흥미도 점수, 태그, AI 근거 표시
- 후보 선정 기준 표시: 예를 들어 `물고기 감지`, `웃음 소리`, `큰 움직임`, `희귀 객체`, `UI 변화`, `모델 간 합의`
- 원본 영상 구간 미리보기
- `keep`, `reject`, `maybe` 상태 표시
- 점수순, 시간순, 모델 합의순 정렬
- 도메인 태그 필터
- 분석 신호별 필터: 시각, 오디오, 움직임, OCR/UI, 모델 추론

Compare 모드에서는 MiniCPM-V 4.5와 Qwen3-VL-8B의 결과를 나란히 표시한다.

```mermaid
flowchart LR
    A["후보 클립"] --> B["미리보기"]
    B --> C{"사용자 판단"}
    C --> D["keep"]
    C --> E["maybe"]
    C --> F["reject"]
    D --> G["export 대상"]
    E --> G
    F --> H["숨김 또는 보관"]
```

## 분석 신호와 후보 선정 기준

각 클립은 "흥미로움" 점수만 갖지 않고, 어떤 기준으로 후보가 되었는지 구조화된 신호를 함께 가진다. 이 신호는 사용자에게 신뢰 근거를 보여주고, 필터링/정렬/모델 비교에도 사용한다.

```mermaid
flowchart TD
    A["Video Window"] --> B["Visual Signals"]
    A --> C["Audio Signals"]
    A --> D["Motion Signals"]
    A --> E["OCR / UI Signals"]
    B --> F["Candidate Score"]
    C --> F
    D --> F
    E --> F
    F --> G["Model Analysis"]
    G --> H["Clip Result with Evidence"]
```

### 신호 유형

| 유형 | 예시 | 초기 구현 난이도 | 비고 |
| --- | --- | --- | --- |
| 시각 신호 | 물고기, 적 캐릭터, 희귀 객체, 손 신호, 장비 이상 | 중간 | VLM 분석 결과에서 시작 |
| 오디오 신호 | 웃음, 환호, 비명, 큰 소리, 호흡/버블 변화 | 중간-높음 | MVP는 볼륨 피크부터 시작 가능 |
| 움직임 신호 | 갑작스러운 카메라 이동, 빠른 객체 이동, 장면 전환 | 낮음 | 프레임 차이로 시작 가능 |
| OCR/UI 신호 | 게임 HUD 변화, 점수 변화, 퀘스트 문구, 경고 문구 | 중간 | 게임 영상에 중요 |
| 모델 추론 신호 | MiniCPM/Qwen 둘 다 흥미롭다고 판단, 한 모델만 높은 점수 | 낮음 | Compare 모드에서 유용 |

### 도메인별 예시

게임 영상:
- `enemy_spotted`: 화면 가장자리의 적 또는 투사체
- `hud_change`: 체력, 탄약, 점수, 목표 표시 변화
- `rare_event`: 버그, 특이한 물리 현상, 희귀 아이템
- `high_reaction_audio`: 웃음, 환호, 놀람 소리

스쿠버 영상:
- `marine_life`: 물고기, 거북이, 문어, 작은 생물
- `camouflaged_animal`: 배경에 숨어 있는 생물
- `diver_signal`: 손 신호 또는 버디 확인 장면
- `gear_or_safety`: 장비 이상, 과도한 부유물, 시야 저하
- `composition`: 시각적으로 좋은 구도나 희귀한 행동

### UI 표시 방식

클립 카드에는 다음 정보를 함께 보여준다.

- 후보 선정 기준 배지: `물고기 감지`, `웃음 소리`, `큰 움직임`
- 신호별 confidence: 예를 들어 `물고기 0.82`, `오디오 피크 0.76`
- 근거 위치: `00:03:12.4 프레임`, `00:03:13.0 오디오`
- 모델 설명: 왜 이 장면이 검토할 가치가 있는지
- 원본 신호: 모델 이름, cheap scan 점수, 오디오/모션 수치

중요한 점은 신호를 "확정 사실"처럼 보여주지 않는 것이다. 예를 들어 `물고기 감지 가능성 82%`처럼 표현하고, 사용자가 원본 프레임을 바로 확인할 수 있어야 한다.

### 5. Export 화면

필수 기능:
- 선택한 클립을 개별 mp4로 export
- 선택한 클립을 하나의 하이라이트 영상으로 합치기
- export 폴더 선택
- 파일명 규칙: 원본명, 타임스탬프, 점수 포함
- JSON 리포트 export

나중 기능:
- 자막/타임스탬프 오버레이
- 클립 사이 전환 효과
- 세로/가로 리프레임
- YouTube Shorts/TikTok용 preset

## 시스템 구조

```mermaid
flowchart TD
    UI["Local Web UI"] --> API["Python Backend API"]
    API --> Jobs["Job Manager"]
    Jobs --> Store["Project Store / Cache"]
    Jobs --> Video["Video Processor"]
    Video --> Probe["ffprobe metadata"]
    Video --> Frames["ffmpeg frame/window extraction"]
    Frames --> Signals["Signal Extractors"]
    Signals --> Scan["Cheap Candidate Scanner"]
    Scan --> Windows["Candidate Windows"]
    Windows --> Router["Model Router"]
    Router --> MiniCPM["MiniCPM-V 4.5 Adapter"]
    Router --> Qwen["Qwen3-VL-8B Adapter"]
    MiniCPM --> Ranker["Clip Ranker / Merger"]
    Qwen --> Ranker
    Ranker --> Report["Report Builder"]
    Report --> UI
    Report --> Exporter["ffmpeg Exporter"]
```

## 모델 모드

| 모드 | 목적 | 장점 | 비용 |
| --- | --- | --- | --- |
| Fast | 빠르게 후보 찾기 | 긴 영상 처리에 적합 | 품질 검증 필요 |
| Deep | 정밀 분석 | 설명과 추론 품질 기대 | 느릴 수 있음 |
| Compare | 모델 비교 | 어떤 모델이 맞는지 측정 가능 | 가장 느림 |
| Cascade | 실사용 기본 후보 | 비용과 품질 균형 | 라우팅 튜닝 필요 |

초기 기본값은 `Cascade` 후보로 두되, 실제 벤치마크 전에는 `Compare`를 쉽게 켤 수 있게 한다.

## 필요한 데이터 구조

### Project

- 원본 영상 경로
- 생성 시각
- 분석 설정
- 작업 상태
- 모델별 실행 정보
- 결과 클립 목록
- 사용자 라벨

### Candidate Window

- window id
- 시작/끝 시간
- 대표 프레임 경로
- 포함 프레임 경로 목록
- 분석 신호 목록
- cheap scan 점수
- 모델 분석 상태

### Clip Result

- 시작/끝 시간
- 점수
- 후보 선정 기준
- 분석 신호 목록
- 태그
- 설명
- 놓치기 쉬운 디테일
- 근거
- 모델별 원본 응답
- 사용자 상태: `unreviewed`, `keep`, `maybe`, `reject`

## 우선순위

### MVP 1

- CLI 기반 end-to-end 분석
- 영상 선택
- 분석 설정
- 터미널 진행률/ETA/취소
- MiniCPM 또는 mock adapter 기반 분석
- 기본 분석 신호: VLM 태그, 프레임 차이 기반 움직임, 오디오 볼륨 피크
- 결과 클립 목록
- keep/reject/maybe
- 개별 클립 export
- JSON/HTML 리포트

### MVP 2

- Local API와 Web UI
- Qwen adapter 추가
- Compare 모드
- 분석 신호별 필터와 정렬
- 게임 UI/OCR 신호
- 선택 클립 합쳐서 하이라이트 영상 생성
- 분석 캐시와 재개
- 결과 필터/정렬 개선

### MVP 3

- Cascade 모드
- 오디오 이벤트 감지: 웃음, 환호, 비명 등
- 도메인별 신호 extractor 고도화
- 사용자 라벨 기반 모델 품질 리포트
- 미니게임
- 커스텀 프롬프트/프리셋
- export preset

## 첫 구현에서 제외할 것

- 클라우드 업로드
- 협업 기능
- 타임라인 기반 전문 영상 편집기
- 자동 쇼츠 생성 전체 파이프라인
- 모델 fine-tuning
- 안전 인증 수준의 스쿠버 판단

## 첫 번째 검증 기준

- 10분짜리 영상에서 진행률이 멈추지 않고 업데이트된다.
- 분석 중 취소해도 앱이 깨지지 않는다.
- 완료 후 후보 클립이 시간순/점수순으로 표시된다.
- 각 후보 클립에 최소 하나 이상의 후보 선정 기준이 표시된다.
- 사용자가 keep/reject/maybe를 저장할 수 있다.
- 선택한 클립을 개별 mp4로 export할 수 있다.
- 선택한 클립 여러 개를 하나의 mp4로 합칠 수 있다.
- Compare 모드에서 모델별 결과와 처리 시간이 함께 기록된다.

## 열린 결정 사항

1. 첫 UI는 local web app으로 갈지, Tauri/Electron 데스크톱 앱으로 시작할지.
2. 첫 모델 실행 방식은 `transformers` 직접 로딩으로 할지, vLLM/SGLang 같은 로컬 서버 방식으로 할지.
3. candidate scan을 단순 프레임 간 차이로 시작할지, OCR/객체 탐지까지 넣을지.
4. 미니게임을 MVP에 포함할지, 진행 화면 안정화 후 넣을지.
5. 결과 클립 편집을 trim 정도만 허용할지, merge/split까지 넣을지.
