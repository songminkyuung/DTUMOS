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
├── visualization/           ← React 시각화 앱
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
- `visualization/simulation/public/data/sim_config.json`에서 설정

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

---

## 참고

- 완료된 작업 이력: `CHANGELOG.md`
- 사용자 문서: `docs/` (mdBook)
- 배포 URL: https://DTUMOS.github.io/docs/
