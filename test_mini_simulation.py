"""
Mini Simulation Test
Small-scale test with 10 taxis, 30 minutes

Windows compatible
"""

import os
import sys
import time
import warnings

# Windows asyncio policy
if sys.platform == 'win32':
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

os.chdir(os.path.dirname(os.path.abspath(__file__)))
warnings.filterwarnings('ignore')

print("=" * 50)
print("  DTUMOS Mini Simulation Test")
print("=" * 50)

# =========== CONFIGURATION ===========
RAW_DATA_PATH = "data/etc/Seongnam_Taxi_20240418.csv"
BOUNDARY_PATH = "data/etc/seongnam_boundary.geojson"
BASE_DATE = "2024-04-18"

# Mini settings (reduced from original)
TIME_RANGE_START = 1080  # 18:00
TIME_RANGE_END = 1110    # 18:30 (30 minutes only)
NUM_TAXIS = 10           # 10 taxis (reduced from 950)
USE_SHIFT = False        # Simple schedule
RANDOM_SEED = 42

print(f"\n[CONFIG]")
print(f"  - Time: {TIME_RANGE_START//60:02d}:00 ~ {TIME_RANGE_END//60:02d}:30")
print(f"  - Taxis: {NUM_TAXIS}")
print(f"  - Mode: haversine_distance (no OSRM required)")

# =========== IMPORTS ===========
print("\n[LOADING] Importing modules...")
start = time.time()

import pandas as pd
from modules.engine.simulator import Simulator
from modules.engine.config_manager import base_configs
from modules.preprocess.passenger_preprocessor import preprocess_passengers
from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
from modules.preprocess.data_preprocessor import get_preprocessed_data

print(f"  Done ({time.time()-start:.1f}s)")

# =========== PREPROCESS ===========
print("\n[PREPROCESS] Generating data...")
start = time.time()

try:
    passenger_df, sgn_union = preprocess_passengers(
        raw_data_path=RAW_DATA_PATH,
        boundary_path=BOUNDARY_PATH,
        base_date=BASE_DATE,
        start_min=TIME_RANGE_START,
        end_min=TIME_RANGE_END,
        output_dir="./data/agents"
    )
    print(f"  - Passengers: {len(passenger_df)}")

    vehicle_df = preprocess_vehicles(
        sgn_union=sgn_union,
        n_total=NUM_TAXIS,
        start_min=TIME_RANGE_START,
        end_min=TIME_RANGE_END,
        use_shift=USE_SHIFT,
        seed=RANDOM_SEED,
        output_dir="./data/agents"
    )
    print(f"  - Vehicles: {len(vehicle_df)}")
    print(f"  Done ({time.time()-start:.1f}s)")

except Exception as e:
    print(f"  [FAIL] Preprocess error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# =========== SIMULATION ===========
print("\n[SIMULATION] Running...")

simul_configs = base_configs.copy()
simul_configs['target_region'] = 'Seongnam, South Korea'
simul_configs['base_date'] = BASE_DATE
simul_configs['relocation_region'] = 'seongnam'
simul_configs['additional_path'] = 'test_mini'
simul_configs['dispatch_mode'] = 'in_order'
simul_configs['time_range'] = [TIME_RANGE_START, TIME_RANGE_END]
simul_configs['matrix_mode'] = 'haversine_distance'  # No OSRM needed
simul_configs['add_board_time'] = 0.2
simul_configs['add_disembark_time'] = 0.2

# Load preprocessed data
passengers = pd.read_csv('./data/agents/passenger/passenger_data.csv')
vehicles = pd.read_csv('./data/agents/vehicle/vehicle_data.csv')

# Limit to config
if NUM_TAXIS and NUM_TAXIS < len(vehicles):
    vehicles = vehicles.head(NUM_TAXIS).reset_index(drop=True)

passengers, vehicles = get_preprocessed_data(passengers, vehicles, simul_configs)

print(f"  - Active passengers: {len(passengers)}")
print(f"  - Active vehicles: {len(vehicles)}")

try:
    start = time.time()
    simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=simul_configs)
    results = simulator.run()
    elapsed = time.time() - start

    print(f"\n[RESULT]")
    print(f"  - Simulation time: {elapsed:.1f}s")
    print(f"  - Failed passengers: {len(results['fail_passenger'])}")
    print(f"  - Active vehicles at end: {len(results['active_vehicle'])}")

    # Check output files
    save_path = simul_configs['save_path']
    if os.path.exists(save_path):
        files = os.listdir(save_path)
        print(f"  - Output files: {files}")

    print("\n  [OK] Mini simulation completed successfully!")

except Exception as e:
    print(f"\n  [FAIL] Simulation error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 50)
print("  Test Complete")
print("=" * 50)
