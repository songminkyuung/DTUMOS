"""
DTUMOS Simulation Configuration
시뮬레이션 설정 파일

이 파일에서 시뮬레이션 파라미터를 수정하세요.
"""

# =========== DATA PATHS ===========
RAW_DATA_PATH = "data/etc/Seongnam_Taxi_20240418.csv"
BOUNDARY_PATH = "data/etc/seongnam_boundary.geojson"

# =========== TIME SETTINGS ===========
BASE_DATE = "2024-04-18"
TIME_RANGE_START = 1080  # 18:00 (분 단위)
TIME_RANGE_END = 1110    # 18:30 (분 단위)

# =========== FLEET SETTINGS ===========
NUM_TAXIS = 100          # 택시 대수 (전체: 950)
USE_SHIFT = True         # 교대 근무 스케줄 사용
RANDOM_SEED = 42         # 재현성을 위한 난수 시드

# =========== SIMULATION SETTINGS ===========
DISPATCH_MODE = 'in_order'       # 'in_order' | 'ortools'
MATRIX_MODE = 'street_distance'  # 'haversine_distance' | 'street_distance' | 'ETA'
FAST_ROUTING = False              # True: 직선 경로, False: 도로망 경로

ADD_BOARD_TIME = 0.2      # 승차 추가 시간 (분)
ADD_DISEMBARK_TIME = 0.2  # 하차 추가 시간 (분)

# =========== REGION SETTINGS ===========
TARGET_REGION = 'Seongnam, South Korea'
RELOCATION_REGION = 'seongnam'
SCENARIO_NAME = 'scenario_base'

# =========== VISUALIZATION ===========
AUTO_LAUNCH_VIZ = True   # 시뮬레이션 후 자동 시각화 실행
VIZ_MODE = 'dev'          # 'dev' | 'serve'
VIZ_RATIO = 1.0           # 시각화 비율 (0~1), 0.1이면 10%만 시각화 (OSRM 호출 최적화)

# Mapbox 설정 (환경변수 우선, 없으면 기본값 사용)
import os
MAPBOX_TOKEN = os.environ.get('MAPBOX_TOKEN', 'pk.eyJ1Ijoic3BlYXI1MzA2IiwiYSI6ImNremN5Z2FrOTI0ZGgycm45Mzh3dDV6OWQifQ.kXGWHPRjnVAEHgVgLzXn2g')
MAPBOX_STYLE = 'mapbox://styles/spear5306/ckzcz5m8w002814o2coz02sjc'

# 지도 초기 뷰 설정 (성남시 중심)
MAP_CENTER_LON = 127.12
MAP_CENTER_LAT = 37.42
MAP_ZOOM = 11

# =========== OUTPUT PATHS ===========
AGENTS_OUTPUT_DIR = "./data/agents"
DASHBOARD_TEMPLATE = "./visualization/dashboard/index_simulation_base.html"
