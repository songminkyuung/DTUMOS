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

### 2025-02-06: API 서버 자동 시작
- `main.py`: 시뮬레이션 완료 후 API 서버(`:8000`)를 백그라운드로 자동 시작
- `npm start`: `concurrently`로 React 프론트엔드 + API 서버 동시 실행
- 별도 터미널에서 `dtumos-api`를 수동으로 띄울 필요 없음

### 2025-01-XX: 시각화 개선 및 시뮬레이션 엔진 수정
- deck.gl 기반 차량 상태 색상 표시 (ScatterplotLayer)
- vehicle_id 정수 변환, idle 차량 단일 색상 처리
- 시뮬레이션 성능 최적화 및 viz_ratio 컨트롤 추가
- OSRM v6 ARM64 네이티브 이미지 전환, 경로 설정 가능하게 변경
- OSRM 자동 감지 및 public fallback 적용

### 2025-01-XX: 프로젝트 구조 정리
- `visualization/simulation/` → `frontend/`로 리네임
- vehicle state 용어 통일 (standardize terminology)
- vehicle `work_start` 단위 변환 및 누락된 passenger 컬럼 수정

### 2025-02-06: Agentic Chat 시스템 (SSE 스트리밍)
- OrchestratorAgent + InterpreterAgent: LLM function calling 기반 시뮬레이션 실행/분석
- LLM 클라이언트 추상화 (`src/dtumos/agentic/llm.py`) — Gemini 스트리밍 지원
- SSE 기반 채팅 엔드포인트 (`POST /api/agent/chat`), context/simulations API 추가
- Data router (`/api/data/`) 시뮬레이션 파일 서빙
- ContextPanel (KPI 표시), ParameterSidebar (파라미터 설정 UI) 신규
- SpatialMap 컴포넌트 (deck.gl H3 헥사곤) 신규
- MCP 서버를 공유 simulation core 사용하도록 리팩토링
- Dashboard 차트 개선 및 time bin 컨트롤 추가
- App 레이아웃: Chat + Dashboard 탭 구조, 사이드바 통합

### 2025-02-06: Direct Simulation Run (LLM 우회)
- `POST /api/simulation/run-stream`: SSE 스트리밍 시뮬레이션 실행 엔드포인트
- ParameterSidebar "Run" → LLM 거치지 않고 직접 API 호출
- `build_simulation_configs`: `matrix_mode`, `add_board_time`, `add_alight_time`, `viz_ratio` 파라미터화
- `load_simulation_data`: `seed`, `fleet_schedule` 파라미터 추가
- 완료 시 ContextPanel 자동 표시 및 결과 요약 직접 구성

---

## References

- 논문: `papers/sulaiman_paper_1.pdf` - OSRM 최적화 10.8x 속도 향상
- OSRM Table API: https://project-osrm.org/docs/v5.24.0/api/#table-service
- LangGraph: https://langchain-ai.github.io/langgraph/
