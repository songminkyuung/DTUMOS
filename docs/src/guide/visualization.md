# Visualization

DTUMOS provides an interactive visualization built with React, Deck.gl, and Mapbox.

## Overview

The visualization has two main views accessible via tabs:

1. **Simulation**: Real-time trip animation on a map
2. **Dashboard**: Charts and statistics

## Launching the Visualization

### Automatic Launch

After running a simulation, visualization launches automatically:

```bash
dtumos run  # Visualization opens in browser
```

To disable auto-launch:
```bash
dtumos run --no-viz
```

### Manual Launch

```bash
# Development mode (hot reload, recommended for development)
dtumos viz --mode dev

# Simple HTTP server (no Node.js required)
dtumos viz --mode serve

# Don't open browser automatically
dtumos viz --no-browser
```

## Simulation View

The simulation view shows an animated map of vehicle movements.

### Map Elements

| Element | Appearance | Description |
|---------|------------|-------------|
| Occupied Vehicle | Cyan trail | Vehicle with passenger onboard |
| Dispatched Vehicle | Pink trail | Vehicle heading to pickup |
| Idle Vehicle | White dot | Vehicle waiting for dispatch |
| Passenger | Yellow marker | Passenger waiting for pickup |

### Controls

| Control | Action |
|---------|--------|
| Play/Pause button | Start or stop animation |
| Timeline slider | Jump to specific time |
| Mouse drag | Pan the map |
| Mouse scroll | Zoom in/out |
| Right-click drag | Rotate view (3D) |

### Time Display

The current simulation time is shown in the top-right corner in HH:MM format.

### Animation Speed

The animation runs at 2x real-time by default. One minute of simulation time takes 30 seconds of real time.

## Dashboard View

Click the **"Dashboard"** tab to access analytics charts.

### Service Level Charts

- **Passengers Over Time**: Shows waiting, served, and failed passengers
- **Wait Time Distribution**: Histogram of passenger wait times
- **Service Rate**: Percentage of successfully served passengers

### Fleet Operation Charts

- **Vehicle Status**: Stacked area chart showing occupied, dispatched, and idle vehicles
- **Utilization Rate**: Fleet utilization percentage over time

### Summary Statistics

At the top of the dashboard:

| Metric | Description |
|--------|-------------|
| Total Calls | Total passenger requests |
| Failed Calls | Passengers who didn't get a ride |
| Failure Rate | Percentage of failed requests |
| Vehicles Driven | Number of vehicles that served passengers |

## Data Files

The visualization reads data from `visualization/simulation/public/data/`:

| File | Content |
|------|---------|
| `trip.json` | Vehicle trip paths with timestamps |
| `result.json` | Per-minute aggregated statistics |
| `sim_config.json` | Simulation configuration |
| `passenger_marker.json` | Passenger locations and times |
| `vehicle_marker.json` | Vehicle positions over time |

### trip.json Structure

```json
[
  {
    "vehicle_id": 1,
    "trip": [[127.12, 37.42], [127.13, 37.43], ...],
    "timestamp": [1080.0, 1080.5, 1081.0, ...],
    "board": 1  // 1 = occupied, 0 = dispatched
  }
]
```

### result.json Structure

```json
[
  {
    "time": 1080,
    "driving_vehicle_num": 45,
    "dispatched_vehicle_num": 23,
    "occupied_vehicle_num": 22,
    "empty_vehicle_num": 55,
    "waiting_passenger_num": 12,
    "average_waiting_time": 3.5
  }
]
```

## Customization

### Map Style

The map uses a custom Mapbox style. To use your own:

1. Create a style at [Mapbox Studio](https://studio.mapbox.com/)
2. Set `MAPBOX_STYLE` in config.py or sim_config.json

### Map Center

Default view centers on Seongnam, South Korea. To change:

```python
# In config.py
MAP_CENTER_LON = 127.12  # Longitude
MAP_CENTER_LAT = 37.42   # Latitude
MAP_ZOOM = 11            # Zoom level
```

### Colors

Vehicle trail colors are defined in `Trip.js`:

```javascript
const TRIP_COLOR_PALETTE = {
  occupied: [0, 200, 255],    // Cyan
  dispatched: [255, 20, 147], // Pink
  idle: [128, 128, 128],      // Gray
};
```

## Troubleshooting

### Visualization not loading

1. **Check data files exist:**
   ```bash
   ls visualization/simulation/public/data/
   ```

2. **Try serve mode:**
   ```bash
   dtumos viz --mode serve
   ```

3. **Check browser console** for JavaScript errors

### Map not showing

1. **Check Mapbox token** is valid
2. **Check network connectivity** to Mapbox servers
3. **Try a different browser**

### Animation stuttering

1. **Reduce time range** for fewer data points
2. **Close other browser tabs**
3. **Use Chrome** for best performance

### No vehicles visible

1. **Check time range** matches simulation data
2. **Verify trip.json** has data
3. **Check browser console** for data loading errors

## Technical Details

### Stack

- **React 18**: UI framework
- **Deck.gl 8.9**: WebGL-powered visualization
- **Mapbox GL 2.15**: Map rendering
- **Chart.js 4.4**: Dashboard charts
- **MUI**: UI components (slider)

### Performance

- Handles 500+ simultaneous vehicle trails
- 60 FPS animation on modern hardware
- WebGL acceleration for smooth rendering

## Next Steps

- [Dashboard](./dashboard.md) - Detailed dashboard guide
- [CLI Commands](./cli.md) - All CLI options
