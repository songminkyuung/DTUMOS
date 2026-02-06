"""
DTUMOS - Digital Twin Urban Mobility Operating System
도시 모빌리티 디지털 트윈 시뮬레이션 플랫폼
"""

__version__ = "2.0.0"

# =========== External Library Imports ===========

import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

# Windows asyncio policy (필수 - ProactorEventLoop 문제 방지)
if sys.platform == 'win32':
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import warnings
import pandas as pd

warnings.filterwarnings('ignore')

# =========== Internal Module Imports ===========

from modules.engine.simulator import Simulator
from modules.engine.config_manager import base_configs
from modules.preprocess.passenger_preprocessor import preprocess_passengers
from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
from modules.preprocess.data_preprocessor import get_preprocessed_data
from modules.analytics.dashboard import (
    generate_simulation_result_json,
    sync_to_npm,
    launch_visualization,
)

# =========== Configuration Import ===========

import config as cfg


def build_simul_configs():
    """시뮬레이션 설정 구성"""
    configs = base_configs.copy()
    configs['target_region'] = cfg.TARGET_REGION
    configs['base_date'] = cfg.BASE_DATE
    configs['relocation_region'] = cfg.RELOCATION_REGION
    configs['additional_path'] = cfg.SCENARIO_NAME
    configs['dispatch_mode'] = cfg.DISPATCH_MODE
    configs['time_range'] = [cfg.TIME_RANGE_START, cfg.TIME_RANGE_END]
    configs['matrix_mode'] = cfg.MATRIX_MODE
    configs['add_board_time'] = cfg.ADD_BOARD_TIME
    configs['add_alight_time'] = cfg.ADD_ALIGHT_TIME
    configs['fast_routing'] = cfg.FAST_ROUTING
    configs['viz_ratio'] = cfg.VIZ_RATIO
    configs['viz_layer_mode'] = cfg.VIZ_LAYER_MODE
    # Mapbox 설정
    configs['mapbox_token'] = cfg.MAPBOX_TOKEN
    configs['mapbox_style'] = cfg.MAPBOX_STYLE
    configs['map_center_lon'] = cfg.MAP_CENTER_LON
    configs['map_center_lat'] = cfg.MAP_CENTER_LAT
    configs['map_zoom'] = cfg.MAP_ZOOM
    return configs


def preprocess():
    """데이터 전처리: 승객 및 차량 데이터 생성"""
    print("\n[PREPROCESS]")

    passenger_df, sgn_union = preprocess_passengers(
        raw_data_path=cfg.RAW_DATA_PATH,
        boundary_path=cfg.BOUNDARY_PATH,
        base_date=cfg.BASE_DATE,
        start_min=cfg.TIME_RANGE_START,
        end_min=cfg.TIME_RANGE_END,
        output_dir=cfg.AGENTS_OUTPUT_DIR
    )

    vehicle_df = preprocess_vehicles(
        sgn_union=sgn_union,
        n_total=cfg.NUM_TAXIS,
        start_min=cfg.TIME_RANGE_START,
        end_min=cfg.TIME_RANGE_END,
        fleet_schedule=cfg.FLEET_SCHEDULE,
        seed=cfg.RANDOM_SEED,
        output_dir=cfg.AGENTS_OUTPUT_DIR
    )

    return passenger_df, vehicle_df


def load_data(simul_configs):
    """전처리된 데이터 로드 및 필터링"""
    passengers = pd.read_csv(f'{cfg.AGENTS_OUTPUT_DIR}/passenger/passenger_data.csv')
    vehicles = pd.read_csv(f'{cfg.AGENTS_OUTPUT_DIR}/vehicle/vehicle_data.csv')

    if cfg.NUM_TAXIS and cfg.NUM_TAXIS < len(vehicles):
        vehicles = vehicles.head(cfg.NUM_TAXIS).reset_index(drop=True)

    passengers, vehicles = get_preprocessed_data(passengers, vehicles, simul_configs)

    print("\n[CONFIG]")
    print(f"- Vehicles: {len(vehicles)}")
    print(f"- Time Range: {cfg.TIME_RANGE_START//60:02d}:00 ~ {cfg.TIME_RANGE_END//60:02d}:00")
    print(f"- Passengers: {len(passengers)}")

    return passengers, vehicles


def run_simulation(passengers, vehicles, simul_configs):
    """시뮬레이션 실행"""
    from modules.routing.osrm_client import print_routing_mode
    print_routing_mode(fast_routing=simul_configs.get('fast_routing', False))

    simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=simul_configs)
    simulator.run()

    return simul_configs['save_path']


def postprocess(save_path, simul_configs):
    """결과 처리 및 대시보드 생성"""
    passengers_j = pd.read_json(os.path.join(save_path, 'passenger_marker.json'))
    trip_j = pd.read_json(os.path.join(save_path, 'trip.json'))
    records_csv = pd.read_csv(os.path.join(save_path, 'record.csv'))

    result = generate_simulation_result_json(
        passengers_j, trip_j, records_csv,
        time_range=simul_configs['time_range']
    )
    # NaN을 null로 변환하여 JSON 호환성 보장
    result = result.fillna(value=pd.NA).replace({pd.NA: None})
    result.to_json(os.path.join(save_path, 'result.json'), orient='records', default_handler=str)

    simulation_name = os.path.basename(save_path)
    print("\n[POSTPROCESS]")
    print(f"- Simulation name: {simulation_name}")

    sync_to_npm(simul_configs)

    print("\n[RESULT]")
    print(f"  Data synced to React visualization")

    return simulation_name


def start_api_server():
    """API 서버를 백그라운드로 시작"""
    import subprocess
    import time

    print("\n[API SERVER] Starting on http://localhost:8000 ...")
    api_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "dtumos.api.main:app",
         "--host", "0.0.0.0", "--port", "8000"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 서버 시작 대기
    for _ in range(10):
        try:
            import urllib.request
            urllib.request.urlopen("http://localhost:8000/health", timeout=1)
            print("[API SERVER] Ready")
            return api_process
        except Exception:
            time.sleep(0.5)

    print("[API SERVER] Started (may take a moment)")
    return api_process


def launch_viz():
    """시각화 + API 서버 실행"""
    # API 서버 시작 (프론트엔드에서 시뮬레이션 실행에 필요)
    api_process = None
    try:
        api_process = start_api_server()
    except Exception as e:
        print(f"[API SERVER] Could not start: {e}")
        print("[TIP] Run manually: dtumos-api")

    if cfg.AUTO_LAUNCH_VIZ:
        print("\n[VISUALIZATION] Launching...")
        try:
            server = launch_visualization(mode=cfg.VIZ_MODE, open_browser=True)
            if server and cfg.VIZ_MODE == 'serve':
                print("\n[TIP] Press Enter to stop the server...")
                try:
                    input()
                except EOFError:
                    pass
                server.shutdown()
                print("[SERVER] Stopped")
        except KeyboardInterrupt:
            print("\n[SERVER] Stopped")
        except Exception as e:
            print(f"[ERROR] Visualization launch failed: {e}")
            print("[TIP] Run manually: cd frontend && npm start")
    else:
        print("\n[TIP] Run visualization manually:")
        print("  cd frontend && npm start")

    # API 서버가 떠 있으면 프론트엔드 종료 시까지 유지
    if api_process:
        try:
            print("\n[TIP] Press Ctrl+C to stop all servers...")
            api_process.wait()
        except KeyboardInterrupt:
            api_process.terminate()
            print("\n[API SERVER] Stopped")


def main():
    """메인 실행 함수"""
    print()
    print("=" * 50)
    print("  DTUMOS - Digital Twin Urban Mobility OS")
    print(f"  Version {__version__}")
    print("=" * 50)
    print(f"  Region: {cfg.TARGET_REGION}")
    print(f"  Mode: {cfg.DISPATCH_MODE} / {cfg.MATRIX_MODE}")
    print("=" * 50)

    # 1. 설정 구성
    simul_configs = build_simul_configs()

    # 2. 데이터 전처리
    preprocess()

    # 3. 데이터 로드
    passengers, vehicles = load_data(simul_configs)

    # 4. 시뮬레이션 실행
    save_path = run_simulation(passengers, vehicles, simul_configs)

    # 5. 결과 처리
    postprocess(save_path, simul_configs)

    print()
    print("=" * 50)
    print("  Simulation Complete")
    print("=" * 50)

    # 6. 시각화
    launch_viz()


if __name__ == "__main__":
    main()
