"""
Mode Comparison Test: haversine vs street_distance
Compare simulation time between two distance calculation modes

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

print("=" * 60)
print("  DTUMOS Mode Comparison: haversine vs street_distance")
print("=" * 60)

# =========== CONFIGURATION ===========
RAW_DATA_PATH = "data/etc/Seongnam_Taxi_20240418.csv"
BOUNDARY_PATH = "data/etc/seongnam_boundary.geojson"
BASE_DATE = "2024-04-18"

# Test settings - small scale for quick comparison
TIME_RANGE_START = 1080  # 18:00
TIME_RANGE_END = 1095    # 18:15 (15 minutes)
NUM_TAXIS = 5            # 5 taxis
NUM_PASSENGERS = 30      # Limit passengers for faster test
USE_SHIFT = False
RANDOM_SEED = 42

print(f"\n[CONFIG]")
print(f"  - Time: {TIME_RANGE_START//60:02d}:00 ~ {TIME_RANGE_END//60:02d}:{TIME_RANGE_END%60:02d} (15 min)")
print(f"  - Taxis: {NUM_TAXIS}")
print(f"  - Passengers: ~{NUM_PASSENGERS} (limited)")

# =========== IMPORTS ===========
print("\n[LOADING] Importing modules...")
import pandas as pd
from modules.engine.simulator import Simulator
from modules.engine.config_manager import base_configs
from modules.preprocess.passenger_preprocessor import preprocess_passengers
from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
from modules.preprocess.data_preprocessor import get_preprocessed_data

# Check Table API availability
from modules.dispatch.cost_matrix import TABLE_API_AVAILABLE
print(f"  - Table API available: {TABLE_API_AVAILABLE}")

# =========== PREPROCESS (once) ===========
print("\n[PREPROCESS] Generating data...")
start = time.time()

passenger_df, sgn_union = preprocess_passengers(
    raw_data_path=RAW_DATA_PATH,
    boundary_path=BOUNDARY_PATH,
    base_date=BASE_DATE,
    start_min=TIME_RANGE_START,
    end_min=TIME_RANGE_END,
    output_dir="./data/agents"
)

vehicle_df = preprocess_vehicles(
    sgn_union=sgn_union,
    n_total=NUM_TAXIS,
    start_min=TIME_RANGE_START,
    end_min=TIME_RANGE_END,
    use_shift=USE_SHIFT,
    seed=RANDOM_SEED,
    output_dir="./data/agents"
)

print(f"  Done ({time.time()-start:.1f}s)")

# Load and limit data
passengers_full = pd.read_csv('./data/agents/passenger/passenger_data.csv')
vehicles_full = pd.read_csv('./data/agents/vehicle/vehicle_data.csv')

# Limit for testing
passengers_full = passengers_full.head(NUM_PASSENGERS)
vehicles_full = vehicles_full.head(NUM_TAXIS)

print(f"  - Test passengers: {len(passengers_full)}")
print(f"  - Test vehicles: {len(vehicles_full)}")

# =========== TEST FUNCTION ===========
def run_simulation(mode_name, matrix_mode):
    """Run simulation with specified matrix mode"""
    print(f"\n[TEST] {mode_name} mode...")

    configs = base_configs.copy()
    configs['target_region'] = 'Test'
    configs['base_date'] = BASE_DATE
    configs['additional_path'] = f'test_{mode_name}'
    configs['dispatch_mode'] = 'in_order'
    configs['time_range'] = [TIME_RANGE_START, TIME_RANGE_END]
    configs['matrix_mode'] = matrix_mode
    configs['add_board_time'] = 0.2
    configs['add_disembark_time'] = 0.2

    # Fresh copy of data
    passengers = passengers_full.copy()
    vehicles = vehicles_full.copy()

    passengers, vehicles = get_preprocessed_data(passengers, vehicles, configs)

    print(f"  - Matrix mode: {matrix_mode}")
    print(f"  - Passengers: {len(passengers)}, Vehicles: {len(vehicles)}")

    start = time.time()
    try:
        simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=configs)
        results = simulator.run()
        elapsed = time.time() - start

        return {
            'mode': mode_name,
            'time': elapsed,
            'success': True,
            'failed_passengers': len(results['fail_passenger']),
        }
    except Exception as e:
        elapsed = time.time() - start
        print(f"  [ERROR] {e}")
        return {
            'mode': mode_name,
            'time': elapsed,
            'success': False,
            'error': str(e),
        }

# =========== RUN TESTS ===========
results = []

# Test 1: Haversine (baseline)
result1 = run_simulation('haversine', 'haversine_distance')
results.append(result1)

# Test 2: Street distance (OSRM Table API)
result2 = run_simulation('street_distance', 'street_distance')
results.append(result2)

# =========== RESULTS ===========
print("\n" + "=" * 60)
print("  COMPARISON RESULTS")
print("=" * 60)

print(f"\n{'Mode':<20} {'Time':<12} {'Status':<10} {'Failed':<10}")
print("-" * 52)

for r in results:
    status = "OK" if r['success'] else "FAIL"
    failed = r.get('failed_passengers', 'N/A')
    print(f"{r['mode']:<20} {r['time']:.2f}s{'':<6} {status:<10} {failed:<10}")

# Calculate speedup/slowdown
if results[0]['success'] and results[1]['success']:
    t1 = results[0]['time']
    t2 = results[1]['time']

    print(f"\n[ANALYSIS]")
    print(f"  - Haversine time: {t1:.2f}s")
    print(f"  - Street distance time: {t2:.2f}s")

    if t2 > t1:
        ratio = t2 / t1
        print(f"  - Street distance is {ratio:.1f}x slower")
    else:
        ratio = t1 / t2
        print(f"  - Street distance is {ratio:.1f}x faster")

    print(f"\n  Note: Street distance uses OSRM Table API")
    print(f"        with public server (router.project-osrm.org)")
    print(f"        Local OSRM server would be much faster!")

print("\n" + "=" * 60)
