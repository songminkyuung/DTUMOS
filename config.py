"""
DTUMOS Simulation Configuration
시뮬레이션 설정 파일

이 파일에서 시뮬레이션 파라미터를 수정하세요.
"""
import os
from pathlib import Path

# .env 파일 로드 (있으면)
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent / '.env'
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    pass  # python-dotenv 없으면 환경변수만 사용

# =========== DATA PATHS ===========
RAW_DATA_PATH = "data/etc/Seongnam_Taxi_20240418.csv"
BOUNDARY_PATH = "data/etc/seongnam_boundary.geojson"

# =========== TIME SETTINGS ===========
BASE_DATE = "2024-04-18"
TIME_RANGE_START = 1080  # 18:00 (분 단위)
TIME_RANGE_END = 1260    # 18:30 (분 단위)

# =========== FLEET SETTINGS ===========
NUM_TAXIS = 100          # 택시 대수 (전체: 950)
RANDOM_SEED = 42         # 재현성을 위한 난수 시드

# Fleet Schedule: 시간대별 가용 차량 비율 조절
# None이면 전 시간 100% (기존 방식)
# 사용 예시:
#   FLEET_SCHEDULE = {
#       "interval": 30,  # 컨트롤 간격 (분): 10, 30, 60 등
#       "ratios": [0.3, 0.5, 0.8, 1.0, 0.8, 0.5]  # 각 구간별 비율
#   }
# ratios 길이가 구간 수와 다르면 자동으로 interpolate됨
FLEET_SCHEDULE = None

# =========== DISPATCH SETTINGS ===========
DISPATCH_MODE = 'in_order'       # 'in_order' | 'ortools'
MATRIX_MODE = 'street_distance'  # 'haversine_distance' | 'street_distance' | 'ETA'
FAST_ROUTING = False              # True: 직선 경로, False: 도로망 경로

# =========== SERVICE SETTINGS ===========
# 승객 승하차 시 추가되는 정차 시간 (분)
ADD_BOARD_TIME = 0.2      # 승차 정차 시간 (분)
ADD_ALIGHT_TIME = 0.2     # 하차 정차 시간 (분)

# =========== REGION SETTINGS ===========
TARGET_REGION = 'Seongnam, South Korea'
RELOCATION_REGION = 'seongnam'
SCENARIO_NAME = 'scenario_base'

# =========== VISUALIZATION ===========
AUTO_LAUNCH_VIZ = True   # 시뮬레이션 후 자동 시각화 실행
VIZ_MODE = 'dev'          # 'dev' | 'serve'
VIZ_RATIO = 1.0           # 시각화 비율 (0~1), 0.1이면 10%만 시각화 (OSRM 호출 최적화)

# 시각화 레이어 모드
# 'auto': 줌 레벨에 따라 자동 전환 (LOD)
#   - zoom < 11: ScatterplotLayer (작은 점, 광역 뷰)
#   - zoom 11-13: ScatterplotLayer (중간 점)
#   - zoom > 13: TripsLayer (경로 애니메이션)
# 'trips': 항상 TripsLayer (소규모 시뮬레이션용)
# 'heatmap': 항상 ScatterplotLayer (대규모 시뮬레이션용)
VIZ_LAYER_MODE = 'auto'

# Mapbox 설정 (.env 파일 또는 환경변수에서 로드)
# .env 파일에 MAPBOX_TOKEN=pk.xxx 형식으로 입력하세요
MAPBOX_TOKEN = os.environ.get('MAPBOX_TOKEN', '')
MAPBOX_STYLE = os.environ.get('MAPBOX_STYLE', 'mapbox://styles/mapbox/dark-v11')

# 지도 초기 뷰 설정 (성남시 중심)
MAP_CENTER_LON = 127.12
MAP_CENTER_LAT = 37.42
MAP_ZOOM = 11

# =========== OUTPUT PATHS ===========
AGENTS_OUTPUT_DIR = "./data/agents"

# =========== OSRM ROUTING ENGINE ===========
# OSRM Docker 컨테이너 설정
# 이 설정은 자동으로 docker/.env 파일에 동기화됩니다.
#
# OSRM 데이터 준비 방법:
#   1. OSM 데이터 다운로드: wget https://download.geofabrik.de/asia/south-korea-latest.osm.pbf
#   2. OSRM 형식으로 변환: docker run -t -v ./data/osrm:/data osrm/osrm-backend osrm-extract -p /opt/car.lua /data/south-korea-latest.osm.pbf
#   3. 컨테이너 시작: docker-compose -f docker/docker-compose.osrm-scaled.yml up -d

OSRM_DATA_PATH = os.environ.get('OSRM_DATA_PATH', str(Path(__file__).parent / 'data' / 'osrm'))
OSRM_DATA_FILE = "south-korea-latest.osrm"  # OSRM 데이터 파일명 (.osrm 확장자 포함)
OSRM_THREADS = 3                             # 컨테이너당 스레드 수 (CPU 코어 수에 맞게 조정)
OSRM_INSTANCES = 4                           # 컨테이너 수 (scaled 모드에서 사용)

# OSRM API 최적화 (자동 적용됨)
# - Time-only: overview=false, steps=false, annotations=false (duration만 필요할 때)
# - Viz mode: overview=simplified, geometries=polyline (시각화용, full 대비 65% 작은 payload)


# =========== AUTO-SYNC .env FILE ===========
def _sync_env_file():
    """config.py 설정을 .env 파일로 동기화 (Docker용)"""
    env_path = Path(__file__).parent / '.env'
    docker_env_path = Path(__file__).parent / 'docker' / '.env'

    env_content = f"""# Auto-generated from config.py
# Do not edit directly. Modify config.py instead.

MAPBOX_TOKEN={MAPBOX_TOKEN}
MAPBOX_STYLE={MAPBOX_STYLE}
OSRM_DATA_PATH={OSRM_DATA_PATH}
OSRM_DATA_FILE={OSRM_DATA_FILE}
OSRM_THREADS={OSRM_THREADS}
OSRM_ALGORITHM=mld
"""

    # 루트 .env 파일 업데이트
    env_path.write_text(env_content, encoding='utf-8')

    # docker/.env 파일도 동기화
    docker_env_path.parent.mkdir(exist_ok=True)
    docker_env_path.write_text(env_content, encoding='utf-8')


# 모듈 로드 시 자동 동기화 (MAPBOX_TOKEN이 설정된 경우에만)
if MAPBOX_TOKEN:
    try:
        _sync_env_file()
    except Exception:
        pass  # 실패해도 무시
