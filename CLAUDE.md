# DTUMOS v2 Development Guide

## Quick Reference

**Run**: `python main.py`
**Structure**: modules/{engine,routing,dispatch,preprocess,analytics,utils}
**Data Flow**: preprocess → Simulator.run() → analytics/dashboard

---

## File Map

```
main.py (orchestrator) - 105:Simulator, 116:generate_simulation_result_json

ENGINE:
  simulator.py      - 32:Simulator, 73:run, 128:get_results
  config_manager.py - 6:base_configs, 27:extract_selector, 32:dispatch_selector
  state_updater.py  - 8:update_passenger, 51:update_vehicle
  io_manager.py     - 9:generate_path_to_save, 60:checking_progress

ROUTING:
  osrm_client.py    - 42:osrm_routing_machine, 99:get_res, 17:get_session
  osrm_table.py     - NEW: Table API + aiohttp 클라이언트
  cache.py          - 36:LRUCache, 83:DiskCache, 167:MultiLevelCache, 252:cached_route

DISPATCH:
  dispatch_flow.py       - 206:select_dispatch_method, 260:dispatch_main
  dispatch_algorithms.py - 11:ortools_dispatch, 79:in_order_dispatch
  cost_matrix.py         - 100:dispatch_cost_matrix

PREPROCESS:
  data_preprocessor.py      - 68:crop_data_by_timerange, 86:extract_main
  passenger_preprocessor.py - 101:preprocess_passengers
  vehicle_preprocessor.py   - 224:preprocess_vehicles

ANALYTICS:
  dashboard.py      - 28:generate_dashboard_materials, 127:generate_simulation_result_json
  service_charts.py - 12:figure_1, 96:figure_2, 232:figure_3
  fleet_charts.py   - 11:figure_4, 88:figure_5
  spatial_charts.py - 13:figure_6_7_N_8_9

UTILS:
  distance_utils.py - 18:calculate_straight_distance, 52:filter_outside_region
```

---

## Progress Tracker

### Phase A: OSRM 최적화
| # | Task | Status |
|---|------|--------|
| 1 | 중복 루프 제거, 세션 재사용 | ✅ |
| 2 | Multi-level cache (L1 LRU + L2 Disk) | ✅ |
| 3 | Table API + aiohttp + 최적화 | ✅ |
| 4 | Local OSRM Docker 설정 | ✅ |
| 5 | osrm_routing_batch aiohttp + 로드밸런싱 | ✅ |
| 6 | ETA cost_matrix Table API 최적화 | ✅ |

### Phase B: 구조 개선
| # | Task | Status |
|---|------|--------|
| 5 | src layout + pyproject.toml | ✅ |
| 6 | Core abstractions + Pydantic | ✅ |
| 7 | Taxi mode 마이그레이션 | ✅ |

### Phase C: Multi-modal (별도 브랜치: multi-modal)
| # | Task | Status | 담당 |
|---|------|--------|------|
| 8 | GTFS loader | ⬚ | 다른 팀 |
| 9 | Bus mode | ⬚ | 다른 팀 |
| 10 | Subway mode | ⬚ | 다른 팀 |
| 11 | Rideshare mode | ⬚ | 다른 팀 |

### Phase D: 배포
| # | Task | Status |
|---|------|--------|
| 12 | CLI (click) | ✅ |
| 13 | PyPI package | ✅ |
| 14 | MCP server | ✅ |

### Phase E: 시각화/대시보드 개선
| # | Task | Status |
|---|------|--------|
| 15 | Result JSON Schema 설계 | Done |
| 16 | 정적 대시보드 + React 통합 | Done |
| 17 | 설정 하드코딩 제거 (Mapbox 토큰 등) | ✅ |
| 18 | NaN 직렬화 수정 (JSON export) | ✅ |
| 19 | 색상 팔레트 통일 (Trip.js/Report.js) | Done (Dashboard.js에서 통일) |
| 20 | 반응형 레이아웃 추가 | Done (dashboard.css에 @media 추가) |

### Phase F: Documentation (User Guide)
| # | Task | Status |
|---|------|--------|
| 22 | mdBook 기본 구조 설정 | ✅ |
| 23 | Getting Started 가이드 | ✅ |
| 24 | CLI 사용법 문서 | ✅ |
| 25 | MCP 연동 가이드 | ✅ |
| 26 | API Reference | ✅ (기본) |
| 27 | GitHub Pages 배포 (Actions) | ✅ |

> **Note**: 새 기능 추가 시 반드시 User Guide도 함께 업데이트할 것!
> 문서 위치: `docs/` (mdBook)
> 배포 URL: https://DTUMOS.github.io/docs/

---

## OSRM 최적화 전략 (논문 기반 + 추가 최적화)

### 핵심 변경: /route → /table API
```
Before: N×M 개별 /route 호출 → 260시간
After:  Batched /table 호출 → ~15초 (목표)
```

### 최적화 구성
```yaml
# 1. Table API + aiohttp
- 요청 수: N×M → N/chunk_size (300배 감소)
- 동시성: aiohttp + asyncio.Semaphore

# 2. Chunk 최적화
- sources: 100개씩
- destinations: 전체 (vehicles)
- --max-table-size: 10000+

# 3. Concurrency 튜닝
- 기본값: CPU_CORES × 2
- 벤치마크로 조정

# 4. MLD 백엔드
- Table API에 최적화
- osrm-customize로 가중치 빠르게 변경

# 5. Shared Memory
- osrm-datastore → osrm-routed --shared-memory
- 디스크 I/O 제거

# 6. 다중 인스턴스
- 포트 5001~5004
- 클라이언트 로드밸런싱
```

### 예상 성능
| 최적화 단계 | 요청 수 | 시간 |
|------------|---------|------|
| 현재 (순차 /route) | 3.6M | 260시간 |
| Table + aiohttp | 36K | ~30분 |
| + Chunk 최적화 | 120 | ~1분 |
| + 다중 인스턴스 | 120 | ~15초 |

---

## Docker OSRM 설정

```bash
# 시작
docker-compose -f docker/docker-compose.osrm.yml up -d

# 상태 확인
curl http://localhost:5001/health
```

### 한국 데이터 준비
```bash
# 1. 다운로드
wget https://download.geofabrik.de/asia/south-korea-latest.osm.pbf

# 2. 전처리 (MLD)
docker run -v $(pwd):/data osrm/osrm-backend osrm-extract -p /opt/car.lua /data/south-korea-latest.osm.pbf
docker run -v $(pwd):/data osrm/osrm-backend osrm-partition /data/south-korea-latest.osrm
docker run -v $(pwd):/data osrm/osrm-backend osrm-customize /data/south-korea-latest.osrm
```

---

## Key Changes Log

### 2024-XX-XX: Phase A Steps 1-2
- `simulator.py:125-161` 중복 루프 삭제, `get_results()` 추가
- `osrm_client.py` 모듈 레벨 세션, `@cached_route` 데코레이터
- `cache.py` 신규: LRUCache(10k), DiskCache(24h TTL)

### 2024-XX-XX: Phase A Step 3-4
- `osrm_table.py` 신규: Table API + aiohttp 클라이언트
- Chunk 최적화, 로드밸런싱 지원
- `docker/docker-compose.osrm.yml`: 4개 인스턴스 설정

### 2024-XX-XX: Phase A Step 5-6
- `osrm_client.py`: `osrm_routing_batch` aiohttp + 로드밸런싱 업그레이드
  - `_osrm_routing_batch_async`: aiohttp 기반 비동기 batch
  - `_detect_available_servers`: 4개 인스턴스 자동 감지
  - `_parse_osrm_response`: 응답 파싱 분리
  - 캐시 적중 시 OSRM 호출 스킵
- `cost_matrix.py`: ETA 모드 Table API 최적화
  - `eta_cost_matrix`: M×N 개별 호출 → Table API 1회 호출
  - `_eta_fallback_distance_matrix`: Table API 실패 시 fallback
- `dispatch_flow.py`: ETA distance batch 최적화 (aiohttp 활용)

### 2024-XX-XX: Phase B 완료
- `pyproject.toml`: pip install -e . 지원
- `src/dtumos/core/`: base.py, config.py, types.py
- `src/dtumos/modes/taxi/`: TaxiMode, TaxiVehicle, TaxiDispatcher

### 2024-XX-XX: Phase E 시각화 통합
- `src/dtumos/core/schemas.py`: SimulationResult JSON 스키마
- React 통합 앱:
  - `Navigation.js`: 탭 네비게이션 (Simulation/Dashboard)
  - `Dashboard.js`: Service/Fleet 차트 (Chart.js)
  - `app.css`, `dashboard.css`, `navigation.css`: 스타일
- `package.json`: 의존성 명시
- `dashboard.py`: `launch_visualization()`, `serve_visualization()` 추가
- `main.py`: `AUTO_LAUNCH_VIZ` 옵션 추가

---

## Visualization Structure (v2 - 통합)

```
visualization/simulation/    <- 통합 React 앱
├── package.json            <- 의존성 (deck.gl, chart.js, mapbox-gl 등)
├── public/
│   └── data/               <- 시뮬레이션 결과 (sync_to_npm으로 복사)
│       ├── trip.json
│       ├── result.json
│       └── sim_config.json
└── src/
    ├── App.js              <- 메인 앱 (탭 네비게이션)
    ├── components/
    │   ├── Navigation.js   <- [NEW] 탭 전환 (Simulation/Dashboard)
    │   ├── Dashboard.js    <- [NEW] 대시보드 차트 (Chart.js)
    │   ├── Trip.js         <- Deck.gl 차량 애니메이션
    │   ├── Report.js       <- 실시간 리포트
    │   └── Splash.js       <- 로딩 화면
    └── css/
        ├── app.css, navigation.css, dashboard.css
        ├── trip.css, report.css
        └── splash.css
```

**탭 구조**:
- **Simulation**: Trip.js (지도 애니메이션) + Report.js (실시간 통계)
- **Dashboard**: Service Level 차트 + Fleet Operation 차트

**기술 스택**:
- React 18, Deck.gl 8.9, Chart.js 4.4, Mapbox GL 2.15
- MUI Slider (타임라인 컨트롤)

**실행 방법**:
```bash
# 자동 실행 (main.py 실행 후)
AUTO_LAUNCH_VIZ = True  # main.py 설정

# 수동 실행
cd visualization/simulation
npm install
npm start
```

---

## New Package Structure (src/dtumos/)

```
src/dtumos/           <- pip install -e . 로 설치
├── __init__.py       - v2.0.0, lazy imports
├── core/
│   ├── base.py       - VehicleBase, PassengerRequest, BaseTransportMode, BaseDispatcher, BaseRouter
│   ├── config.py     - SimulationConfig, OSRMConfig, CacheConfig, DispatchConfig (Pydantic)
│   ├── types.py      - Coordinate, DistanceMatrix, RouteResult type aliases
│   └── schemas.py    - SimulationResult, ModeMetrics, Alert, Recommendation (결과 JSON 스키마)
├── models/           - (pending)
├── modes/
│   ├── taxi/
│   │   ├── __init__.py  - TaxiMode, TaxiVehicle, TaxiDispatcher exports
│   │   ├── mode.py      - TaxiMode(BaseTransportMode)
│   │   ├── vehicle.py   - TaxiVehicle(VehicleBase)
│   │   └── dispatcher.py- TaxiDispatcher(BaseDispatcher), FIFO/MIP
│   ├── bus/          - (pending)
│   ├── subway/       - (pending)
│   └── rideshare/    - (pending)
├── engine/           - (pending migration)
├── dispatch/         - (pending migration)
├── routing/          - (pending migration)
├── preprocess/       - (pending migration)
├── analytics/        - (pending migration)
├── mcp/              - (pending)
└── cli/              - (pending)
```

**Usage after install:**
```python
from dtumos import Simulator, SimulationConfig
from dtumos.core.config import OSRMConfig
```

---

## Result JSON Schema (v2.0)

통합 결과 스키마: MCP 서버, 웹 대시보드, CLI가 동일한 데이터를 사용.

```
SimulationResult
├── meta/           - 시뮬레이션 메타데이터 (ID, 시간, 지역, 모드)
├── summary/        - LLM 빠른 해석용
│   ├── service     - 요청/서비스율/대기시간/이동시간
│   ├── fleet       - 차량수/활성차량/가동률
│   ├── interpretation - 자연어 요약 (1줄)
│   └── key_findings   - 핵심 인사이트 (3-5개)
├── modes/          - 모드별 상세
│   ├── taxi        - pickup_time, trip_distance, utilization
│   ├── bus         - boardings, on_time_performance (pending)
│   ├── subway      - transfers, access_time (pending)
│   └── rideshare   - pooling_rate, detour_ratio (pending)
├── timeseries/     - 시계열 데이터 (차트/애니메이션)
├── spatial/        - 공간 데이터 (히트맵/존별 분석)
├── alerts/         - 이상 탐지 (severity, category, message)
└── raw/            - 원본 데이터 파일 참조
```

**Usage:**
```python
from dtumos.core import SimulationResult, create_empty_result

# 결과 생성
result = create_empty_result("sim_001", "gangnam", 420, 540, ["taxi"])

# JSON 내보내기
result.model_dump_json(indent=2)

# MCP 서버에서 사용
@mcp_tool
def get_simulation_summary():
    return result.summary.model_dump()
```

**소비자별 사용:**
| 소비자 | 사용 섹션 | 용도 |
|--------|-----------|------|
| MCP/LLM | summary, alerts | 빠른 해석, 의사결정 |
| Web Dashboard | timeseries, spatial | 시각화 |
| CLI | summary | 텍스트 출력 |
| 비교 분석 | SimulationComparison | A/B 테스트 |

---

## References

- 논문: `papers/sulaiman_paper_1.pdf` - OSRM 최적화 10.8x 속도 향상
- OSRM Table API: https://project-osrm.org/docs/v5.24.0/api/#table-service
