# Python API

Use DTUMOS directly in your Python code for custom workflows and integration.

## Installation

```bash
pip install dtumos
```

## Quick Start

```python
import os
import sys

# Ensure project root is in path
sys.path.insert(0, '/path/to/DTUMOS')
os.chdir('/path/to/DTUMOS')

import pandas as pd
from modules.engine.simulator import Simulator
from modules.engine.config_manager import base_configs
from modules.preprocess.data_preprocessor import get_preprocessed_data

# Load preprocessed data
passengers = pd.read_csv('data/agents/passenger/passenger_data.csv')
vehicles = pd.read_csv('data/agents/vehicle/vehicle_data.csv')

# Configure simulation
configs = base_configs.copy()
configs['time_range'] = [1080, 1200]  # 18:00 - 20:00
configs['dispatch_mode'] = 'in_order'

# Preprocess
passengers, vehicles = get_preprocessed_data(passengers, vehicles, configs)

# Run simulation
simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=configs)
simulator.run()

# Results are saved to configs['save_path']
print(f"Results: {configs['save_path']}")
```

## Core Modules

### modules.engine.simulator

The main simulation engine.

```python
from modules.engine.simulator import Simulator

simulator = Simulator(
    passengers=passengers_df,
    vehicles=vehicles_df,
    configs=configs_dict
)

# Run the simulation
simulator.run()
```

### modules.engine.config_manager

Configuration management.

```python
from modules.engine.config_manager import base_configs

# Get default configuration
configs = base_configs.copy()

# Modify as needed
configs['dispatch_mode'] = 'ortools'
configs['matrix_mode'] = 'ETA'
configs['time_range'] = [1080, 1440]
```

### modules.preprocess

Data preprocessing functions.

```python
from modules.preprocess.passenger_preprocessor import preprocess_passengers
from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
from modules.preprocess.data_preprocessor import get_preprocessed_data

# Preprocess raw data
passengers, boundary = preprocess_passengers(
    raw_data_path="data/etc/Seongnam_Taxi_20240418.csv",
    boundary_path="data/etc/seongnam_boundary.geojson",
    base_date="2024-04-18",
    start_min=1080,
    end_min=1440,
    output_dir="./data/agents"
)

vehicles = preprocess_vehicles(
    sgn_union=boundary,
    n_total=100,
    start_min=1080,
    end_min=1440,
    use_shift=True,
    seed=42,
    output_dir="./data/agents"
)
```

### modules.analytics.dashboard

Result processing and visualization.

```python
from modules.analytics.dashboard import (
    generate_simulation_result_json,
    generate_dashboard_materials,
    sync_to_npm,
    launch_visualization
)

# Generate result JSON
result = generate_simulation_result_json(
    passengers_j,
    trip_j,
    records_csv,
    time_range=[1080, 1440]
)

# Launch visualization
launch_visualization(mode='dev', open_browser=True)
```

## Package Structure (src/dtumos/)

The new package structure provides cleaner imports:

### Core Classes

```python
from dtumos.core.base import VehicleBase, PassengerRequest, BaseDispatcher
from dtumos.core.config import SimulationConfig, OSRMConfig
from dtumos.core.types import Coordinate, DistanceMatrix
```

### Taxi Mode

```python
from dtumos.modes.taxi import TaxiMode, TaxiVehicle, TaxiDispatcher
```

### MCP Server

```python
from dtumos.mcp import server, run

# Run MCP server programmatically
run()
```

## Configuration Options

```python
configs = {
    # Region
    'target_region': 'Seongnam, South Korea',
    'relocation_region': 'seongnam',

    # Time
    'base_date': '2024-04-18',
    'time_range': [1080, 1440],

    # Fleet
    'num_taxis': 100,

    # Algorithm
    'dispatch_mode': 'in_order',  # or 'ortools'
    'matrix_mode': 'street_distance',  # or 'haversine_distance', 'ETA'

    # Routing
    'fast_routing': False,

    # Timing
    'add_board_time': 0.2,
    'add_disembark_time': 0.2,

    # Output
    'additional_path': 'scenario_base',
}
```

## Working with Results

### Loading Results

```python
import pandas as pd
import json

# Load time-series data
records = pd.read_csv('simul_result/scenario_base/simulation_1/record.csv')

# Load trip data
with open('simul_result/scenario_base/simulation_1/trip.json') as f:
    trips = json.load(f)

# Load aggregated results
with open('simul_result/scenario_base/simulation_1/result.json') as f:
    results = json.load(f)
```

### Analyzing Results

```python
# Service metrics
total_passengers = len(passengers)
failed = records['fail_passenger_cnt'].iloc[-1]
success_rate = (total_passengers - failed) / total_passengers * 100

print(f"Success Rate: {success_rate:.1f}%")

# Fleet utilization
avg_driving = records['driving_vehicle_cnt'].mean()
avg_empty = records['empty_vehicle_cnt'].mean()
utilization = avg_driving / (avg_driving + avg_empty) * 100

print(f"Fleet Utilization: {utilization:.1f}%")
```

## Example: Batch Simulations

Run multiple simulations with different parameters:

```python
import pandas as pd
from modules.engine.simulator import Simulator
from modules.engine.config_manager import base_configs
from modules.preprocess.data_preprocessor import get_preprocessed_data

def run_simulation(num_taxis, dispatch_mode):
    """Run a single simulation with given parameters."""

    # Load data
    passengers = pd.read_csv('data/agents/passenger/passenger_data.csv')
    vehicles = pd.read_csv('data/agents/vehicle/vehicle_data.csv')

    # Configure
    configs = base_configs.copy()
    configs['time_range'] = [1080, 1200]
    configs['dispatch_mode'] = dispatch_mode
    configs['additional_path'] = f'batch_{num_taxis}_{dispatch_mode}'

    # Limit vehicles
    vehicles = vehicles.head(num_taxis)

    # Preprocess
    passengers, vehicles = get_preprocessed_data(passengers, vehicles, configs)

    # Run
    simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=configs)
    simulator.run()

    # Get results
    records = pd.read_csv(f"{configs['save_path']}/record.csv")
    failed = records['fail_passenger_cnt'].iloc[-1]

    return {
        'taxis': num_taxis,
        'dispatch': dispatch_mode,
        'failed': failed,
        'success_rate': (len(passengers) - failed) / len(passengers) * 100
    }

# Run batch
results = []
for taxis in [50, 100, 200]:
    for dispatch in ['in_order', 'ortools']:
        result = run_simulation(taxis, dispatch)
        results.append(result)
        print(f"Taxis: {taxis}, Dispatch: {dispatch}, Success: {result['success_rate']:.1f}%")

# Analyze
results_df = pd.DataFrame(results)
print(results_df)
```

## Error Handling

```python
try:
    simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=configs)
    simulator.run()
except FileNotFoundError as e:
    print(f"Data file not found: {e}")
except Exception as e:
    print(f"Simulation failed: {e}")
```

## Next Steps

- [MCP Server](./mcp.md) - LLM integration
- [CLI Commands](../guide/cli.md) - Command line interface
- [API Reference](../reference/api.md) - Full API documentation
