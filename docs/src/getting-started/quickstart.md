# Quick Start

This guide will help you run your first DTUMOS simulation in under 5 minutes.

## 1. Run a Simulation

```bash
# Basic simulation with default settings
dtumos run

# Custom: 200 taxis, 18:00-20:00
dtumos run --taxis 200 --time 1080-1200

# With OR-Tools optimization
dtumos run --taxis 100 --dispatch ortools
```

## 2. View Results

After simulation completes, the visualization automatically launches:

![Simulation View](../images/simulation-view.png)

### Navigation

- **Simulation Tab**: Real-time trip animation on map
- **Dashboard Tab**: Service level and fleet operation charts

### Controls

- **Play/Pause**: Control animation playback
- **Timeline Slider**: Jump to specific time
- **Zoom/Pan**: Navigate the map

## 3. Explore the Dashboard

The dashboard shows:

- **Service Level**: Wait times, success rates
- **Fleet Operation**: Vehicle utilization, dispatch patterns
- **Spatial Analysis**: Pickup/dropoff heatmaps

## 4. Check Results

Results are saved in `simul_result/scenario_base/simulation_N/`:

```
simulation_1/
├── trip.json           # Vehicle trips
├── passenger_marker.json  # Passenger data
├── vehicle_marker.json    # Vehicle positions
├── record.csv          # Time-series stats
└── result.json         # Aggregated results
```

## Example Scenarios

### Peak Hour Analysis

```bash
# Morning rush (7:00-9:00)
dtumos run --taxis 300 --time 420-540

# Evening rush (18:00-20:00)
dtumos run --taxis 300 --time 1080-1200
```

### Fleet Size Comparison

```bash
# Small fleet
dtumos run --taxis 100 --time 1080-1200 --scenario small_fleet

# Large fleet
dtumos run --taxis 500 --time 1080-1200 --scenario large_fleet
```

## Next Steps

- [CLI Commands](../guide/cli.md) - Learn all available options
- [Configuration](./configuration.md) - Customize settings
- [MCP Integration](../integration/mcp.md) - Connect with Claude
