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
| 3 | Table API + aiohttp + 최적화 | 🔄 |
| 4 | Local OSRM (MLD + shared-memory + multi-instance) | ⬚ |

### Phase B: 구조 개선
| # | Task | Status |
|---|------|--------|
| 5 | src layout + pyproject.toml | ✅ |
| 6 | Core abstractions + Pydantic | ✅ |
| 7 | Taxi mode 마이그레이션 | ✅ |

### Phase C: Multi-modal
| # | Task | Status |
|---|------|--------|
| 8 | GTFS loader | ⬚ |
| 9 | Bus mode | ⬚ |
| 10 | Subway mode | ⬚ |
| 11 | Rideshare mode | ⬚ |

### Phase D: 배포
| # | Task | Status |
|---|------|--------|
| 12 | CLI (click) | ⬚ |
| 13 | PyPI package | ⬚ |
| 14 | MCP server | ⬚ |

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

### 2024-XX-XX: Phase A Step 3 (진행중)
- `osrm_table.py` 신규: Table API + aiohttp 클라이언트
- Chunk 최적화, 로드밸런싱 지원

---

## New Package Structure (src/dtumos/)

```
src/dtumos/           <- pip install -e . 로 설치
├── __init__.py       - v2.0.0, lazy imports
├── core/
│   ├── base.py       - VehicleBase, PassengerRequest, BaseTransportMode, BaseDispatcher, BaseRouter
│   ├── config.py     - SimulationConfig, OSRMConfig, CacheConfig, DispatchConfig (Pydantic)
│   └── types.py      - Coordinate, DistanceMatrix, RouteResult type aliases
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

## References

- 논문: `papers/sulaiman_paper_1.pdf` - OSRM 최적화 10.8x 속도 향상
- OSRM Table API: https://project-osrm.org/docs/v5.24.0/api/#table-service
