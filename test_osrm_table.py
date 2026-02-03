"""
OSRM Table API Test Script
Windows compatible

Test order:
1. Basic connection test (fallback without OSRM server)
2. Table API client test
3. Small-scale simulation test
"""

import os
import sys
import asyncio

# Windows asyncio event loop policy
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

os.chdir(os.path.dirname(os.path.abspath(__file__)))

print("=" * 50)
print("  DTUMOS OSRM Table API Test")
print("=" * 50)

# Test 1: Import test
print("\n[Test 1] Import test...")
try:
    from modules.routing.osrm_table import (
        OSRMTableClient,
        OSRMTableConfig,
        TABLE_API_AVAILABLE
    )
    if TABLE_API_AVAILABLE:
        print("  [OK] aiohttp installed")
    else:
        print("  [FAIL] aiohttp not installed - run: pip install aiohttp")
        sys.exit(1)
except ImportError as e:
    print(f"  [FAIL] Import error: {e}")
    sys.exit(1)

print("  [OK] osrm_table module imported")

# Test 2: Configuration test
print("\n[Test 2] Configuration test...")
config = OSRMTableConfig(
    servers=["http://localhost:5000"],
    max_concurrent=4,
    chunk_sources=10,
    request_timeout=5.0,
)
print(f"  - Servers: {config.servers}")
print(f"  - Max concurrent: {config.max_concurrent}")
print(f"  - Chunk size: {config.chunk_sources}")
print("  [OK] Config created")

# Test 3: OSRM server connection test
print("\n[Test 3] OSRM server connection test...")
import aiohttp

async def test_osrm_connection():
    """Send simple request to OSRM server"""
    urls_to_try = [
        "http://localhost:5000",
        "http://localhost:5001",
        "http://router.project-osrm.org"
    ]

    for url in urls_to_try:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
                # Seoul coordinates for simple table request
                test_url = f"{url}/table/v1/driving/127.0,37.5;127.1,37.6"
                async with session.get(test_url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get('code') == 'Ok':
                            print(f"  [OK] {url} connected!")
                            return url
                        else:
                            print(f"  - {url}: OSRM code {data.get('code')}")
                    else:
                        print(f"  - {url}: HTTP {resp.status}")
        except asyncio.TimeoutError:
            print(f"  - {url}: Timeout")
        except aiohttp.ClientConnectorError:
            print(f"  - {url}: Connection failed (no server)")
        except Exception as e:
            print(f"  - {url}: Error - {e}")

    return None

working_server = asyncio.run(test_osrm_connection())

if working_server:
    print(f"\n  -> Available server: {working_server}")
else:
    print("\n  [WARN] No OSRM server - Haversine fallback will be used")
    print("  -> See docker/README.md for Docker OSRM setup")

# Test 4: Table API client test (only if server available)
if working_server:
    print("\n[Test 4] Table API client test...")

    async def test_table_api():
        config = OSRMTableConfig(
            servers=[working_server],
            max_concurrent=4,
            chunk_sources=5,
        )

        # Test coordinates (Seongnam area)
        sources = [
            (37.4020, 127.1086),  # Bundang
            (37.4380, 127.1378),  # Pangyo
            (37.4449, 127.1388),  # Jeongja
        ]
        destinations = [
            (37.4563, 127.1497),  # Sunae
            (37.3945, 127.1108),  # Yatap
        ]

        try:
            async with OSRMTableClient(config) as client:
                result = await client.get_distance_matrix(sources, destinations)
                print(f"  - Duration matrix shape: {result.durations.shape}")
                print(f"  - Distance matrix shape: {result.distances.shape}")
                print(f"  - Sample duration (min): {result.durations[0][0]/60:.1f}")
                print(f"  - Sample distance (km): {result.distances[0][0]/1000:.1f}")
                print("  [OK] Table API test passed!")
                return True
        except Exception as e:
            print(f"  [FAIL] Table API error: {e}")
            return False

    asyncio.run(test_table_api())

# Test 5: cost_matrix integration test
print("\n[Test 5] cost_matrix integration test...")
try:
    from modules.dispatch.cost_matrix import TABLE_API_AVAILABLE as COST_MATRIX_TABLE_API
    if COST_MATRIX_TABLE_API:
        print("  [OK] Table API available in cost_matrix")
    else:
        print("  - cost_matrix using fallback mode")
except ImportError as e:
    print(f"  - cost_matrix import failed: {e}")

# Test 6: Small-scale simulation test
print("\n[Test 6] Small-scale simulation test...")
print("  (haversine_distance mode - no OSRM required)")

try:
    import pandas as pd
    import time
    from modules.engine.simulator import Simulator
    from modules.engine.config_manager import base_configs
    from modules.preprocess.data_preprocessor import get_preprocessed_data

    # Mini configuration
    test_configs = base_configs.copy()
    test_configs['target_region'] = 'Test'
    test_configs['base_date'] = '2024-04-18'
    test_configs['additional_path'] = 'test_run'
    test_configs['dispatch_mode'] = 'in_order'
    test_configs['time_range'] = [1080, 1090]  # 10 minutes only
    test_configs['matrix_mode'] = 'haversine_distance'  # Test without OSRM

    # Load data (if exists)
    passenger_path = './data/agents/passenger/passenger_data.csv'
    vehicle_path = './data/agents/vehicle/vehicle_data.csv'

    if os.path.exists(passenger_path) and os.path.exists(vehicle_path):
        passengers = pd.read_csv(passenger_path)
        vehicles = pd.read_csv(vehicle_path)

        # Reduce to small scale
        passengers = passengers.head(50)
        vehicles = vehicles.head(10)

        print(f"  - Passengers: {len(passengers)}")
        print(f"  - Vehicles: {len(vehicles)}")
        print(f"  - Time range: 10 minutes")

        passengers, vehicles = get_preprocessed_data(passengers, vehicles, test_configs)

        start = time.time()
        simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=test_configs)
        simulator.run()
        elapsed = time.time() - start

        print(f"  [OK] Simulation completed! ({elapsed:.1f}s)")
    else:
        print("  - Data files not found (run main.py first)")
        print(f"    Required: {passenger_path}")
        print(f"    Required: {vehicle_path}")

except Exception as e:
    print(f"  [FAIL] Simulation error: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 50)
print("  Test Complete")
print("=" * 50)
