# DTUMOS Changelog

완료된 작업과 변경 이력을 기록합니다.

---

## Completed Phases

### Phase A: OSRM 최적화 ✅
| # | Task | 완료 |
|---|------|------|
| 1 | 중복 루프 제거, 세션 재사용 | ✅ |
| 2 | Multi-level cache (L1 LRU + L2 Disk) | ✅ |
| 3 | Table API + aiohttp + 최적화 | ✅ |
| 4 | Local OSRM Docker 설정 | ✅ |
| 5 | osrm_routing_batch aiohttp + 로드밸런싱 | ✅ |
| 6 | ETA cost_matrix Table API 최적화 | ✅ |

### Phase B: 구조 개선 ✅
| # | Task | 완료 |
|---|------|------|
| 5 | src layout + pyproject.toml | ✅ |
| 6 | Core abstractions + Pydantic | ✅ |
| 7 | Taxi mode 마이그레이션 | ✅ |

### Phase D: 배포 ✅
| # | Task | 완료 |
|---|------|------|
| 12 | CLI (click) | ✅ |
| 13 | PyPI package | ✅ |
| 14 | MCP server | ✅ |

### Phase E: 시각화/대시보드 개선 ✅
| # | Task | 완료 |
|---|------|------|
| 15 | Result JSON Schema 설계 | ✅ |
| 16 | 정적 대시보드 + React 통합 | ✅ |
| 17 | 설정 하드코딩 제거 (Mapbox 토큰 등) | ✅ |
| 18 | NaN 직렬화 수정 (JSON export) | ✅ |
| 19 | 색상 팔레트 통일 | ✅ |
| 20 | 반응형 레이아웃 추가 | ✅ |
| 21 | viz_ratio 옵션 | ✅ |

### Phase F: Documentation ✅
| # | Task | 완료 |
|---|------|------|
| 22 | mdBook 기본 구조 설정 | ✅ |
| 23 | Getting Started 가이드 | ✅ |
| 24 | CLI 사용법 문서 | ✅ |
| 25 | MCP 연동 가이드 | ✅ |
| 26 | API Reference | ✅ |
| 27 | GitHub Pages 배포 | ✅ |

### Phase G: Agentic AI System ✅
| # | Task | 완료 |
|---|------|------|
| 28 | Base Algorithm Classes | ✅ |
| 29 | Algorithm I/O Schemas (Pydantic) | ✅ |
| 30 | Algorithm Registry | ✅ |
| 31 | Code Generator + Validator | ✅ |
| 32 | Sandbox Execution | ✅ |
| 33 | LangGraph Agents | ✅ |
| 34 | MCP Tools 확장 | ✅ |
| 35 | CLI `dtumos agent` 명령 | ✅ |
| 36 | REST API (FastAPI) | ✅ |
| 37 | React Agent UI | ✅ |
| 38 | Docker Compose 배포 | ✅ |

---

## Change Log

### 2024-XX-XX: Phase A (OSRM 최적화)
- `simulator.py:125-161` 중복 루프 삭제, `get_results()` 추가
- `osrm_client.py` 모듈 레벨 세션, `@cached_route` 데코레이터
- `cache.py` 신규: LRUCache(10k), DiskCache(24h TTL)
- `osrm_table.py` 신규: Table API + aiohttp 클라이언트
- Chunk 최적화, 로드밸런싱 지원
- `docker/docker-compose.osrm.yml`: 4개 인스턴스 설정
- `osrm_client.py`: `osrm_routing_batch` aiohttp + 로드밸런싱 업그레이드
- `cost_matrix.py`: ETA 모드 Table API 최적화
- `dispatch_flow.py`: ETA distance batch 최적화

### 2024-XX-XX: Phase B (구조 개선)
- `pyproject.toml`: pip install -e . 지원
- `src/dtumos/core/`: base.py, config.py, types.py
- `src/dtumos/modes/taxi/`: TaxiMode, TaxiVehicle, TaxiDispatcher

### 2024-XX-XX: Phase E (시각화 통합)
- `src/dtumos/core/schemas.py`: SimulationResult JSON 스키마
- React 통합 앱: Navigation.js, Dashboard.js
- `dashboard.py`: `launch_visualization()`, `serve_visualization()` 추가
- `main.py`: `AUTO_LAUNCH_VIZ` 옵션 추가

### 2024-XX-XX: Phase G (Agentic AI)
- `src/dtumos/agentic/`: 전체 패키지 생성
  - base_algorithms.py, schemas.py, registry.py
  - generator.py, validator.py, sandbox.py
  - state.py, graph.py
  - agents/: planner, designer, simulator, analyzer
- `src/dtumos/api/`: FastAPI REST API
- `.claude/skills/`: simulate.md, optimize.md, compare.md
- React Agent UI: Chat.js, AlgorithmEditor.js, Experiments.js
- docker-compose.yml, Dockerfile.api

---

## References

- 논문: `papers/sulaiman_paper_1.pdf` - OSRM 최적화 10.8x 속도 향상
- OSRM Table API: https://project-osrm.org/docs/v5.24.0/api/#table-service
- LangGraph: https://langchain-ai.github.io/langgraph/
