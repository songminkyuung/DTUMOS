# Quick Start

Run your first DTUMOS simulation in 5 minutes.

## Prerequisites

- DTUMOS installed ([Installation Guide](./installation.md))
- Sample data (included in repository)

## Step 1: Run a Basic Simulation

```bash
dtumos run
```

This runs a simulation with default settings:
- 100 taxis
- Time range: 18:00 - 18:30
- Region: Seongnam, South Korea
- Dispatch: First-come-first-served

You'll see output like:

```
==================================================
  DTUMOS - Digital Twin Urban Mobility OS
  Version 2.0.0
==================================================
  Region: Seongnam, South Korea
  Mode: in_order / street_distance
==================================================

[PREPROCESS]
- Passengers preprocessed: 847
- Vehicles generated: 100

[CONFIG]
- Vehicles: 100
- Time Range: 18:00 ~ 18:30
- Passengers: 312

[SIMULATION]
- Progress: 100%
- Completed in 45.2 seconds

[RESULT]
  Dashboard: ./visualization/dashboard/assets/html/index_simulation_1.html
```

## Step 2: View the Visualization

After simulation completes, the visualization automatically launches in your browser.

### Simulation View

The main view shows an animated map with:

| Element | Color | Description |
|---------|-------|-------------|
| Vehicle (occupied) | Cyan | Passenger onboard |
| Vehicle (dispatched) | Pink | Heading to pickup |
| Passenger | Yellow | Waiting for pickup |

**Controls:**
- **Play/Pause**: Toggle animation
- **Slider**: Jump to specific time
- **Mouse**: Pan and zoom the map

### Dashboard View

Click the **"Dashboard"** tab to see:

- **Service Level**: Wait times, success rates
- **Fleet Operation**: Vehicle utilization over time
- **Statistics**: Total calls, failures, fleet efficiency

## Step 3: Customize Your Simulation

### Change Fleet Size

```bash
# Small fleet (50 taxis)
dtumos run --taxis 50

# Large fleet (500 taxis)
dtumos run --taxis 500
```

### Change Time Range

Time is specified in minutes from midnight:

| Time | Minutes |
|------|---------|
| 06:00 | 360 |
| 12:00 | 720 |
| 18:00 | 1080 |
| 20:00 | 1200 |
| 24:00 | 1440 |

```bash
# Morning rush (7:00-9:00)
dtumos run --time 420-540

# Evening rush (18:00-20:00)
dtumos run --time 1080-1200

# Full day (6:00-24:00)
dtumos run --time 360-1440
```

### Use Optimized Dispatch

```bash
# OR-Tools optimization (slower but better matching)
dtumos run --dispatch ortools
```

### Fast Mode (No OSRM)

If you don't have OSRM running:

```bash
dtumos run --fast-routing
```

## Step 4: Explore Results

Results are saved in `simul_result/scenario_base/simulation_N/`:

```
simulation_1/
├── trip.json              # Vehicle trip paths
├── passenger_marker.json  # Passenger pickup/dropoff data
├── vehicle_marker.json    # Vehicle position history
├── record.csv             # Time-series statistics
└── result.json            # Aggregated results per minute
```

### Key Metrics in record.csv

| Column | Description |
|--------|-------------|
| `time` | Simulation time (minutes) |
| `empty_vehicle_cnt` | Idle vehicles |
| `driving_vehicle_cnt` | Active vehicles |
| `fail_passenger_cnt` | Cumulative failed requests |

## Example Scenarios

### Scenario 1: Fleet Size Comparison

Compare service levels with different fleet sizes:

```bash
# Run simulations with different fleet sizes
dtumos run --taxis 50 --scenario fleet_50
dtumos run --taxis 100 --scenario fleet_100
dtumos run --taxis 200 --scenario fleet_200
```

### Scenario 2: Algorithm Comparison

Compare dispatch algorithms:

```bash
# FIFO dispatch
dtumos run --dispatch in_order --scenario dispatch_fifo

# Optimized dispatch
dtumos run --dispatch ortools --scenario dispatch_optimal
```

### Scenario 3: Peak Hour Analysis

Analyze rush hour performance:

```bash
# Morning rush
dtumos run --taxis 200 --time 420-540 --scenario morning_rush

# Evening rush
dtumos run --taxis 200 --time 1080-1200 --scenario evening_rush
```

## Quick Reference

| Task | Command |
|------|---------|
| Basic run | `dtumos run` |
| Custom taxis | `dtumos run --taxis 200` |
| Custom time | `dtumos run --time 1080-1200` |
| Optimized dispatch | `dtumos run --dispatch ortools` |
| Fast mode | `dtumos run --fast-routing` |
| Skip visualization | `dtumos run --no-viz` |
| Show help | `dtumos run --help` |

## Next Steps

- [Configuration](./configuration.md) - Detailed configuration options
- [CLI Commands](../guide/cli.md) - Full CLI reference
- [Visualization](../guide/visualization.md) - Understanding the visualization
- [MCP Integration](../integration/mcp.md) - Connect with Claude
