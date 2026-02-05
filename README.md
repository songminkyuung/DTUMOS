# DTUMOS (Digital Twin for Large-scale Urban Mobility Operating System)

**Urban Mobility Simulation and Optimization System**

DTUMOS is a comprehensive digital twin system for simulating and optimizing large-scale urban mobility operations. The system provides advanced passenger-vehicle matching optimization based on real operational data, along with powerful visualization and analysis capabilities for simulation results.

---

## Quick Start

```bash
# 1. 저장소 클론 & 패키지 설치
git clone <repository-url>
cd DTUMOS
pip install -e ".[all]"

# 2. 환경변수 설정
cp .env.example .env   # MAPBOX_TOKEN, OSRM 경로 등 입력

# 3. OSRM Docker 설치 & 실행 (초기 세팅은 아래 OSRM 섹션 참고)
docker compose -f docker/docker-compose.osrm.yml --env-file .env up -d

# 4. 시뮬레이션 실행
python main.py
```

> OSRM Docker를 먼저 실행한 뒤 `python main.py`를 실행합니다.
> OSRM 초기 설치 방법은 [OSRM 설정](#osrm-routing-engine-optional)을 참고하세요.
> Docker 없이도 실행은 되지만 public 서버 fallback으로 느립니다.

---

## Table of Contents

- [Quick Start](#quick-start)
- [Installation](#installation)
- [Configuration](#configuration)
- [OSRM Routing Engine (Optional)](#osrm-routing-engine-optional)
- [Visualization](#visualization)
- [Project Structure](#project-structure)
- [Module Description](#module-description)
- [Core Algorithms](#core-algorithms)
- [Simulation Process](#simulation-process)
- [Simulation Metrics](#simulation-metrics)

---

## Installation

### Prerequisites

- **Python 3.10+** (conda 또는 venv)
- **Node.js 18+** (시각화용, 선택)
- **Docker** (OSRM 로컬 실행용, 선택)

### Step 1: Python 환경

```bash
# conda 사용 시
conda create -n dtumos python=3.12
conda activate dtumos

# 또는 venv 사용 시
python -m venv venv
source venv/bin/activate  # macOS/Linux
venv\Scripts\activate     # Windows
```

### Step 2: 패키지 설치

```bash
pip install -e ".[all]"
```

설치 옵션:

| 명령어 | 설명 |
|--------|------|
| `pip install -e .` | 코어만 (시뮬레이션 실행) |
| `pip install -e ".[api]"` | + REST API (FastAPI) |
| `pip install -e ".[mcp]"` | + MCP 서버 |
| `pip install -e ".[agentic]"` | + LangGraph 에이전트 |
| `pip install -e ".[all]"` | 전부 설치 |

### Step 3: 환경변수 설정

```bash
cp .env.example .env  # 또는 직접 생성
```

`.env` 파일:
```
MAPBOX_TOKEN=pk.your_mapbox_token     # 시각화 지도용 (필수)
OSRM_DATA_PATH=/path/to/osrm/data    # OSRM 데이터 경로 (선택, 기본: data/osrm)
OSRM_ALGORITHM=mld                    # OSRM 알고리즘 (선택, mld 또는 ch)
OSRM_SERVER=http://localhost:5001     # 커스텀 OSRM 서버 URL (선택)
ANTHROPIC_API_KEY=sk-ant-...          # Agentic AI용 (선택)
```

Mapbox 토큰은 [mapbox.com](https://account.mapbox.com/access-tokens/)에서 무료로 발급받을 수 있습니다.

---

## Configuration

시뮬레이션 설정은 `config.py`에서 수정합니다:

```python
# 시간 설정 (분 단위, 자정 기준)
TIME_RANGE_START = 1080  # 18:00
TIME_RANGE_END = 1260    # 21:00

# 차량 설정
NUM_TAXIS = 100          # 택시 대수

# 배차 알고리즘
DISPATCH_MODE = 'in_order'       # 'in_order' | 'optimization'
MATRIX_MODE = 'street_distance'  # 'haversine_distance' | 'street_distance' | 'ETA'

# 라우팅
FAST_ROUTING = False  # True: 직선 경로 (빠름), False: 도로망 경로 (정확)
```

### Dispatch Mode

| 모드 | 설명 | 속도 |
|------|------|------|
| `in_order` | 순차 배차 (FIFO) | 빠름 |
| `optimization` | OR-Tools 최적화 배차 | 느리지만 최적 |

### Matrix Mode

| 모드 | 설명 | 요구사항 |
|------|------|----------|
| `haversine_distance` | 직선 거리 | 없음 |
| `street_distance` | 도로망 거리 (OSRM) | OSRM 서버 |
| `ETA` | 도착 예정 시간 | OSRM + ETA 모델 |

### Time Configuration

시간은 **자정 기준 분 단위**로 입력합니다:

| 값 | 시각 |
|----|------|
| `0` | 00:00 |
| `480` | 08:00 |
| `1080` | 18:00 |
| `1440` | 24:00 |

---

## OSRM Routing Engine (Optional)

OSRM은 도로망 기반 경로/거리 계산에 사용됩니다.

### OSRM 없이 실행

**아무 설정 없이 실행 가능합니다.** OSRM 서버가 없으면 자동으로 public 서버(`router.project-osrm.org`)를 사용합니다. 단, public 서버는 속도가 느리고 rate limit이 있어 대규모 시뮬레이션에는 적합하지 않습니다.

### 서버 감지 우선순위

```
1. OSRM_SERVER 환경변수 (사용자 지정)
2. 로컬 Docker OSRM (localhost:5001~5004)
3. Public OSRM 서버 (자동 fallback)
```

### 로컬 OSRM Docker 설정 (권장)

로컬 OSRM은 public 대비 **10배 이상 빠릅니다**.

#### 0. Docker 설치

Docker가 없다면 먼저 설치합니다:

- **macOS**: [Docker Desktop for Mac](https://docs.docker.com/desktop/install/mac-install/) 설치 후 실행
- **Ubuntu/Linux**: `sudo apt-get install docker.io docker-compose-plugin`
- **Windows**: [Docker Desktop for Windows](https://docs.docker.com/desktop/install/windows-install/) 설치

```bash
# 설치 확인
docker --version
docker compose version
```

#### 1. 한국 OSM 데이터 다운로드 (~200MB)

```bash
mkdir -p data/osrm && cd data/osrm
wget https://download.geofabrik.de/asia/south-korea-latest.osm.pbf
```

> 다른 지역: [download.geofabrik.de](https://download.geofabrik.de/)에서 원하는 지역의 `.osm.pbf` 파일을 다운로드

#### 2. OSRM 전처리 (최초 1회, ~10분)

다운로드한 OSM 데이터를 OSRM이 사용할 수 있는 형식으로 변환합니다:

```bash
# Extract: OSM에서 도로망 추출
docker run -t -v $(pwd):/data osrm/osrm-backend \
  osrm-extract -p /opt/car.lua /data/south-korea-latest.osm.pbf

# Partition: 그래프 분할 (MLD 알고리즘)
docker run -t -v $(pwd):/data osrm/osrm-backend \
  osrm-partition /data/south-korea-latest.osrm

# Customize: 가중치 계산
docker run -t -v $(pwd):/data osrm/osrm-backend \
  osrm-customize /data/south-korea-latest.osrm
```

완료 후 `data/osrm/` 폴더에 `south-korea-latest.osrm` 등 여러 파일이 생성됩니다 (~2.4GB).
이 전처리는 최초 1회만 실행하면 됩니다.

#### 3. `.env`에 OSRM 경로 설정

OSRM 데이터를 기본 경로(`data/osrm/`)가 아닌 다른 곳에 저장했다면 `.env`에 지정합니다:

```bash
# .env
OSRM_DATA_PATH=/your/osrm/data/path    # OSRM 데이터 경로
OSRM_ALGORITHM=mld                       # 전처리에 사용한 알고리즘 (mld 또는 ch)
```

> 기본 경로(`data/osrm/`)에 데이터가 있고 MLD로 전처리했다면 설정 불필요

#### 4. OSRM 서버 실행

프로젝트 루트에서 실행합니다:

```bash
docker compose -f docker/docker-compose.osrm.yml --env-file .env up -d
```

기본 4개 인스턴스가 포트 5001~5004에서 실행됩니다. CPU 코어 수에 따라 `docker-compose.osrm.yml`에서 인스턴스 수를 조정할 수 있습니다.

#### 5. 동작 확인

```bash
curl "http://localhost:5001/table/v1/driving/127.0,37.5;127.1,37.6"
# {"code":"Ok", "durations":[[0,1038.7],[1059.1,0]], ...} 형태로 응답되면 정상
```

#### 6. 서버 관리

```bash
docker compose -f docker/docker-compose.osrm.yml --env-file .env up -d    # 시작
docker compose -f docker/docker-compose.osrm.yml --env-file .env down      # 중지
docker compose -f docker/docker-compose.osrm.yml logs -f    # 로그 확인
```

OSRM 서버가 실행 중이면 `python main.py` 시 자동으로 감지됩니다.
자세한 설정은 `docker/README.md`를 참고하세요.

### 커스텀 OSRM 서버

원격 서버 또는 다른 포트를 사용하려면:

```bash
# .env에 설정
OSRM_SERVER=http://your-server:5000

# 또는 실행 시 지정
OSRM_SERVER=http://192.168.1.100:5001 python main.py
```

---

## Visualization

### 시뮬레이션 맵 시각화 (React)

```bash
cd visualization/simulation
npm install   # 최초 1회
npm start     # http://localhost:3000
```

시뮬레이션 실행 후 자동으로 `visualization/simulation/public/data/`에 결과가 복사되며,
`config.py`에서 `AUTO_LAUNCH_VIZ = True`로 설정하면 시뮬레이션 완료 후 자동 실행됩니다.

### 대시보드 (HTML)

시뮬레이션 완료 시 자동 생성됩니다:

```bash
open visualization/dashboard/assets/html/index_<simulation_name>.html
```

### 결과 파일 구조

```
simul_result/scenario_base/<simulation_name>/
├── passenger_marker.json   # 승객 위치/상태
├── vehicle_marker.json     # 차량 위치/상태
├── trip.json               # 운행 기록
├── record.csv              # 시뮬레이션 지표 (시계열)
└── result.json             # 종합 결과
```

---

## Project Structure

```
DTUMOS/
├── main.py                     # 시뮬레이션 실행 진입점
├── config.py                   # 시뮬레이션 설정
├── pyproject.toml              # 패키지 설정 & 의존성
│
├── modules/                    # 시뮬레이션 엔진 (코어)
│   ├── engine/                 # Simulator, config, state
│   ├── dispatch/               # 배차 알고리즘
│   ├── routing/                # OSRM 클라이언트
│   ├── preprocess/             # 데이터 전처리
│   ├── analytics/              # 대시보드, 차트
│   └── utils/                  # 유틸리티
│
├── src/dtumos/                 # 패키지 인터페이스
│   ├── cli/                    # CLI (dtumos 명령어)
│   ├── mcp/                    # MCP 서버
│   ├── api/                    # REST API (FastAPI)
│   ├── agentic/                # LangGraph 에이전트
│   ├── core/                   # 스키마, 타입, 설정
│   └── data/                   # 데이터 관리
│
├── visualization/              # 시각화
│   ├── simulation/             # React 맵 시각화
│   └── dashboard/              # HTML 대시보드
│
├── data/                       # 입력 데이터
├── docker/                     # Docker 설정
└── docs/                       # 문서 (mdBook)
```

---

## Module Description

### Preprocess
- `passenger_preprocessor.py`: 승객 데이터 전처리 (지역 필터, 시간 필터)
- `vehicle_preprocessor.py`: 차량 초기 위치 생성, 교대 스케줄
- `data_preprocessor.py`: 통합 데이터 전처리

### Engine
- `simulator.py`: 시뮬레이션 루프 (분 단위 시간 진행)
- `config_manager.py`: 설정 관리
- `state_updater.py`: 승객/차량 상태 업데이트
- `io_manager.py`: 결과 저장

### Dispatch
- `dispatch_flow.py`: 배차 흐름 제어
- `dispatch_algorithms.py`: OR-Tools 최적화 알고리즘
- `cost_matrix.py`: 비용 행렬 계산 (Haversine / OSRM Table API)

### Routing
- `osrm_client.py`: OSRM 라우팅 (경로, 거리, 시간)
- `osrm_table.py`: OSRM Table API (배치 거리 행렬)
- `osrm_docker.py`: Docker OSRM 자동 관리

### Analytics
- `dashboard.py`: 대시보드 생성
- `service_charts.py`: 서비스 지표 차트
- `fleet_charts.py`: 차량 운영 차트
- `spatial_charts.py`: 공간 분석 (Mapbox 지도)

---

## Core Algorithms

### OR-Tools Based Dispatch Optimization

**Objective Function:**
```
Minimize: Sigma cost[i,j] * x[i,j]
```

**Constraints:**
```
Sigma_j x[i,j] <= 1   for all i  (차량당 최대 1명 배정)
Sigma_i x[i,j] = 1    for all j  (승객당 정확히 1대 배정)
x[i,j] in {0, 1}
```

**Cost Matrix:**
- 차량-승객 간 거리 또는 시간
- Haversine (직선) 또는 OSRM (도로망) 기반
- 현재 차량 위치 기준 실시간 계산

---

## Simulation Process

```
1. 데이터 전처리
   ├── 원시 데이터 로드 (택시 운행 기록)
   ├── 지역 경계 필터링
   └── 차량 초기 위치 생성 (OSM 도로망 기반)

2. 시뮬레이션 실행 (분 단위 루프)
   ├── 신규 승객 요청 추출
   ├── 차량 상태 업데이트 (위치, 가용 여부)
   ├── 배차 알고리즘 실행
   ├── 승객-차량 매칭
   └── 지표 기록

3. 결과 분석 및 시각화
   ├── KPI 계산
   ├── 대시보드 차트 생성
   └── 시각화 데이터 생성
```

---

## Simulation Metrics

| 지표 | 설명 |
|------|------|
| `waiting_passenger_cnt` | 대기 승객 수 (시간별) |
| `fail_passenger_cnt` | 서비스 실패 승객 수 (누적) |
| `empty_vehicle_cnt` | 유휴 차량 수 |
| `driving_vehicle_cnt` | 운행 중 차량 수 |
| `iter_time(second)` | 시뮬레이션 스텝 처리 시간 |

### 분석 지표
- 서비스 성공률
- 평균 대기 시간
- 차량 가동률
- 공차/실차 거리 비율
- 시간/지역별 수요 패턴

---

## Troubleshooting

### `ModuleNotFoundError: No module named 'pandas'`
패키지가 설치되지 않은 상태입니다:
```bash
pip install -e ".[all]"
```

### `OSRM request failed: Cannot connect to host localhost:5001`
로컬 OSRM이 없습니다. **정상 동작** - public 서버로 자동 fallback됩니다.
속도가 필요하면 [OSRM Docker 설정](#로컬-osrm-docker-설정-권장)을 참고하세요.

### `Invalid value for 'accesstoken' property of layout.mapbox`
Mapbox 토큰이 설정되지 않았습니다:
```bash
echo "MAPBOX_TOKEN=pk.your_token" > .env
```

### `npm error: Could not read package.json`
시각화 의존성이 설치되지 않았습니다:
```bash
cd visualization/simulation
npm install
```

### `python: command not found` (conda 사용 시)
conda base 환경이 활성화되지 않은 상태입니다:
```bash
conda activate base
# 또는 자동 활성화 설정
conda config --set auto_activate_base true
```

---

## License

Please check the repository for license information.

---

## Acknowledgments

- [OSRM](http://project-osrm.org/) - Open Source Routing Machine
- [OR-Tools](https://developers.google.com/optimization) - Google Optimization Tools
- [OpenStreetMap](https://www.openstreetmap.org/) - Geographic data
- [Mapbox](https://www.mapbox.com/) - Map visualization
- [deck.gl](https://deck.gl/) - WebGL-powered visualization

---

**Last Updated**: 2025-02-05
