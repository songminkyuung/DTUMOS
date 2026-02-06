# DTUMOS v2 Development Guide

Claude Code가 코드 작업 시 참고할 프로젝트 컨텍스트입니다.

---

## 프로젝트 개요

**DTUMOS** = Digital Twin Urban Mobility Operating System

도시 모빌리티 시뮬레이션 플랫폼. 택시/버스/지하철 등 교통수단의 배차, 라우팅, 수요 예측을 시뮬레이션합니다.

```bash
python main.py              # 시뮬레이션 실행
dtumos run                  # CLI로 실행
pip install -e ".[all]"     # 패키지 설치
```

---

## 폴더 구조

```
DTUMOS_v2/
├── modules/                 ← 레거시 엔진 (현재 실제 동작)
│   ├── engine/              - Simulator, config_manager
│   ├── routing/             - OSRM 클라이언트, 캐시
│   ├── dispatch/            - 배차 알고리즘
│   ├── preprocess/          - 데이터 전처리
│   ├── analytics/           - 대시보드, 차트
│   └── utils/               - 유틸리티
│
├── src/dtumos/              ← 새 패키지 (pip install)
│   ├── core/                - 추상화, 스키마, 타입
│   ├── modes/taxi/          - 택시 모드 구현
│   ├── mcp/                 - MCP 서버
│   ├── cli/                 - CLI 명령어
│   ├── agentic/             - LangGraph 에이전트
│   └── api/                 - FastAPI REST API
│
├── frontend/                ← React 웹 앱 (시각화 + 에이전트)
├── docs/                    ← mdBook 문서
├── data/                    ← 입력 데이터
└── docker/                  ← Docker 설정
```

---

## 개발 규칙

### modules/ vs src/dtumos/

```
[사용자]
    ↓
[인터페이스 층] ← src/dtumos/ (CLI, MCP, API, Agentic)
    ↓
[엔진 층] ← modules/ (simulator, dispatch, routing)
```

| 작업 | 위치 |
|------|------|
| 기존 시뮬레이션 로직 수정 | `modules/` |
| 새 인터페이스/기능 추가 | `src/dtumos/` |

**마이그레이션 워크플로우:**
1. `modules/`에서 개발 및 테스트
2. 안정화 후 `src/dtumos/`로 마이그레이션
3. Pydantic 스키마, 타입 힌트, 테스트 추가

### 커밋 규칙

- **커밋 시 `CHANGELOG.md` 업데이트 필수**: Change Log 섹션에 변경 내용을 간략히 추가
- 형식: `### YYYY-MM-DD: 간략한 제목` 아래 bullet points
- 다른 브랜치에서 main으로 merge 시에도 동일하게 기록
- 사소한 수정(오타, 포맷)은 생략 가능하지만, 기능 추가/변경/버그 수정은 반드시 기록

### 코드 스타일

- 타입 힌트 사용
- Pydantic으로 데이터 검증
- async/await 패턴 (OSRM 호출 등)

---

## 핵심 파일

### 진입점
| 파일 | 설명 |
|------|------|
| `main.py` | 시뮬레이션 실행 (레거시) |
| `src/dtumos/cli/main.py` | CLI 진입점 |
| `src/dtumos/mcp/server.py` | MCP 서버 |
| `src/dtumos/api/main.py` | REST API |

### 설정
| 파일 | 설명 |
|------|------|
| `config.py` | 시뮬레이션 설정 |
| `pyproject.toml` | 패키지 설정 |
| `.env` | 환경변수 (API 키 등) |

### 핵심 모듈
| 모듈 | 파일 | 설명 |
|------|------|------|
| Simulator | `modules/engine/simulator.py` | 시뮬레이션 엔진 |
| Dispatch | `modules/dispatch/dispatch_flow.py` | 배차 흐름 |
| OSRM | `modules/routing/osrm_client.py` | 라우팅 API |
| Schemas | `src/dtumos/core/schemas.py` | 결과 스키마 |

---

## 외부 의존성

### OSRM (라우팅 엔진)
```bash
# Docker로 실행
docker-compose -f docker/docker-compose.osrm.yml up -d

# 상태 확인
curl http://localhost:5001/health
```

### Mapbox (시각화)
- `MAPBOX_TOKEN` 환경변수 필요
- `frontend/public/data/sim_config.json`에서 설정

---

## Data Module (데이터 관리)

시뮬레이션 데이터를 자동으로 다운로드/생성/변환하는 모듈.

```
[사용자 요청: "서울 택시 시뮬레이션"]
     ↓
[Data Module] ← dtumos data prepare --city Seoul
     ├── OSM 도로망 다운로드 & 캐시
     ├── 수요 데이터 변환 or 합성 생성
     └── 차량 초기 위치 생성
     ↓
[표준 포맷] ← data/cities/{city}/
     ↓
[Simulator] ← 전처리 스킵, 바로 실행
```

### 데이터 구조

```
data/cities/{city}/
├── network.pkl        # OSM 도로망 (캐시)
├── boundary.geojson   # 도시 경계
├── demand.csv         # 수요 (id, request_time, o_lat, o_lon, d_lat, d_lon)
└── vehicles.csv       # 차량 (id, work_start, work_end, lat, lon)
```

### CLI

```bash
dtumos data prepare --city "Seongnam, South Korea"  # 도시 데이터 준비
dtumos data generate-demand --city seongnam --count 1000  # 합성 수요
dtumos data status  # 캐시 상태 확인
```

### 코드 위치

```
src/dtumos/data/
├── manager.py    # DataManager (메인 인터페이스)
├── network.py    # OSM 다운로드/캐시
├── demand.py     # 수요 로드/생성
└── vehicle.py    # 차량 생성
```

---

## Agentic AI 시스템

> 상세 문서: `agentic_ai_development.md`

### Claude Code vs Agent 역할 구분

| 작업 | 도구 | 이유 |
|------|------|------|
| 코드 수정, 디버깅, 리팩토링 | **Claude Code** | 코드베이스 전체 접근, 직접 편집 |
| 모듈 마이그레이션 | **Claude Code** | 여러 파일 구조적 변경 |
| 알고리즘 A/B 테스트 자동화 | **Agent** | 자율적 멀티스텝 루프 |
| 배치 시나리오 실험 | **Agent** | N개 설정 비교, 수동 개입 불필요 |
| 비개발자 접근 | **Agent (대시보드)** | 자연어 인터페이스 |

**핵심 원칙**: Claude Code는 엔진룸(개발), Agent는 조종실(운영)

### 아키텍처

```
[진입점] Claude Code │ Dashboard Agent │ REST API │ CLI
                            ↓
[공통 AI 레이어] SKILL 파일 (도메인 지식) + MCP 도구 (구조화된 액션)
                            ↓
[시뮬레이션 엔진] modules/ (Simulator, Dispatch, Routing)
```

### MCP 도구 (AI의 손)

| 도구 | 기능 |
|------|------|
| `run_simulation` | 정의된 파라미터로 시뮬레이션 실행 |
| `run_experiment` | 설정 간 A/B 테스트 |
| `optimize_algorithm` | 배차 알고리즘 생성 및 평가 |
| `list_algorithms` | 알고리즘 레지스트리 조회 |

### SKILL 파일 (AI의 뇌)

- 개념 모델과 용어 정의
- 알고리즘 개발 패턴과 제약조건
- 결과 해석 가이드라인
- 시나리오 설계 원칙

### 코드 위치

```
src/dtumos/
├── agentic/          # LangGraph 에이전트
│   ├── agent.py      # 메인 에이전트
│   └── tools.py      # 에이전트 도구
├── mcp/              # MCP 서버
│   └── server.py     # MCP 도구 정의
└── api/              # REST API
    └── main.py       # FastAPI 앱
```

---

## 배포 전략

**목표**: Docker 패키지 + 온프레미스 배포

### 배포 아키텍처

```
┌─────────────────────────────────────────────────────┐
│                 Docker Compose                       │
├─────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │
│  │   DTUMOS    │  │    OSRM     │  │    Redis    │  │
│  │  (API/MCP)  │  │  (Routing)  │  │   (Cache)   │  │
│  │   :8000     │  │   :5001     │  │   :6379     │  │
│  └─────────────┘  └─────────────┘  └─────────────┘  │
│  ┌─────────────┐  ┌─────────────┐                   │
│  │  Frontend   │  │   Celery   │                   │
│  │   (React)   │  │  (Worker)   │                   │
│  │   :3000     │  │             │                   │
│  └─────────────┘  └─────────────┘                   │
└─────────────────────────────────────────────────────┘
```

### 컨테이너 구성

| 서비스 | 이미지 | 역할 |
|--------|--------|------|
| `dtumos` | 자체 빌드 | API, MCP, CLI, Agent |
| `osrm` | `osrm/osrm-backend` | 라우팅 엔진 |
| `redis` | `redis:alpine` | 캐시, Celery 브로커 |
| `frontend` | 자체 빌드 (React) | 웹 앱 (시각화 + 에이전트) |
| `worker` | 자체 빌드 | 배치 작업 (Celery) |

### 배포 요구사항

- Docker + Docker Compose
- 최소 8GB RAM (OSRM 메모리 맵)
- 지역별 OSRM 데이터 (`*.osrm` 파일)
- `.env` 파일 (API 키, 설정)

### 온프레미스 배포 시나리오

```bash
# 1. 저장소 클론
git clone https://github.com/DTUMOS/DTUMOS_v2.git
cd DTUMOS_v2

# 2. 환경변수 설정
cp .env.example .env
# .env 편집 (MAPBOX_TOKEN, ANTHROPIC_API_KEY 등)

# 3. OSRM 데이터 준비 (한국 기준)
./scripts/prepare-osrm.sh south-korea

# 4. 전체 스택 실행
docker-compose up -d

# 5. 상태 확인
docker-compose ps
curl http://localhost:8000/health
```

### Docker 관련 파일

```
docker/
├── Dockerfile              # DTUMOS 메인 이미지
├── Dockerfile.frontend     # React 웹 앱 이미지
├── docker-compose.yml      # 전체 스택
├── docker-compose.osrm.yml # OSRM 단독
└── docker-compose.dev.yml  # 개발용 (볼륨 마운트)
```

---

## Pending Tasks

### Phase C: Multi-modal (별도 브랜치)
| Task | Status | 담당 |
|------|--------|------|
| GTFS loader | ⬚ | 다른 팀 |
| Bus mode | ⬚ | 다른 팀 |
| Subway mode | ⬚ | 다른 팀 |
| Rideshare mode | ⬚ | 다른 팀 |

### Phase H: modules/ → src/dtumos/ 마이그레이션
| Task | Status | 설명 |
|------|--------|------|
| engine | ⬚ | Simulator, config_manager, state_updater |
| routing | ⬚ | osrm_client, osrm_table, cache |
| dispatch | ⬚ | dispatch_flow, dispatch_algorithms, cost_matrix |
| preprocess | ⬚ | data/passenger/vehicle_preprocessor |
| analytics | ⬚ | dashboard, charts |
| utils | ⬚ | distance_utils |
| CLI/MCP import 변경 | ⬚ | 위 완료 후 |

> **마이그레이션 원칙**: Pydantic 적용, 타입 힌트, 테스트 작성 후 modules/ 코드 제거

### Phase D: Docker 패키징 & 온프레미스 배포
| Task | Status | 설명 |
|------|--------|------|
| Dockerfile 작성 | ⬚ | DTUMOS 메인 이미지 |
| docker-compose.yml 통합 | ⬚ | 전체 스택 (API, OSRM, Redis, Viz) |
| OSRM 데이터 준비 스크립트 | ⬚ | 지역별 osrm 파일 다운로드/빌드 |
| 환경변수 관리 | ⬚ | .env 템플릿, 시크릿 처리 |
| 헬스체크 & 모니터링 | ⬚ | /health 엔드포인트, 로깅 |
| 배포 문서 | ⬚ | 설치 가이드, 트러블슈팅 |

---

## 참고

- 완료된 작업 이력: `CHANGELOG.md`
- Agentic AI 방향성: `agentic_ai_development.md`
- 사용자 문서: `docs/` (mdBook)
- 배포 URL: https://DTUMOS.github.io/docs/
