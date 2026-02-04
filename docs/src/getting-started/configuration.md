# Configuration

DTUMOS can be configured via CLI options, config file, or environment variables.

## Configuration Priority

1. CLI options (highest)
2. Environment variables
3. config.py file
4. Default values (lowest)

## config.py

The main configuration file at project root:

```python
# Data paths
RAW_DATA_PATH = "data/etc/Seongnam_Taxi_20240418.csv"
BOUNDARY_PATH = "data/etc/seongnam_boundary.geojson"

# Time settings
BASE_DATE = "2024-04-18"
TIME_RANGE_START = 1080  # 18:00
TIME_RANGE_END = 1440    # 24:00

# Fleet settings
NUM_TAXIS = 100
USE_SHIFT = True
RANDOM_SEED = 42

# Simulation settings
DISPATCH_MODE = 'in_order'  # 'in_order' | 'ortools'
MATRIX_MODE = 'street_distance'  # 'haversine_distance' | 'street_distance' | 'ETA'
FAST_ROUTING = False

# Visualization
AUTO_LAUNCH_VIZ = True
VIZ_MODE = 'dev'  # 'dev' | 'serve'

# Mapbox (use environment variable for production)
MAPBOX_TOKEN = os.environ.get('MAPBOX_TOKEN', 'default_token')
```

## CLI Overrides

Override any setting via CLI:

```bash
dtumos run \
  --taxis 200 \
  --time 1080-1200 \
  --dispatch ortools \
  --matrix ETA \
  --fast-routing
```

## Environment Variables

```bash
# Mapbox token (for map visualization)
export MAPBOX_TOKEN="pk.your_token_here"

# OSRM server URL
export OSRM_SERVER="http://localhost:5001"
```

## Time Format

Time is specified in minutes from midnight:

| Time | Minutes |
|------|---------|
| 00:00 | 0 |
| 06:00 | 360 |
| 12:00 | 720 |
| 18:00 | 1080 |
| 24:00 | 1440 |

Example: `--time 1080-1200` means 18:00 to 20:00

## Dispatch Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| `in_order` | FIFO matching | Fast, simple scenarios |
| `ortools` | MIP optimization | Optimal matching, slower |

## Matrix Modes

| Mode | Description | Accuracy | Speed |
|------|-------------|----------|-------|
| `haversine_distance` | Straight-line | Low | Fast |
| `street_distance` | Road network | High | Medium |
| `ETA` | Time-based | Highest | Slow |
