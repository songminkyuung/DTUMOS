# Visualization

DTUMOS provides an interactive visualization built with React and Deck.gl.

## Overview

The visualization has two main views:

1. **Simulation View**: Real-time trip animation on a map
2. **Dashboard View**: Charts and statistics

## Launching

```bash
# After simulation (automatic)
dtumos run

# Manual launch
dtumos viz

# Development mode with hot reload
dtumos viz --mode dev

# Simple HTTP server
dtumos viz --mode serve
```

## Simulation View

### Map Controls

- **Pan**: Click and drag
- **Zoom**: Scroll wheel or pinch
- **Rotate**: Right-click and drag

### Timeline Controls

- **Play/Pause**: Toggle animation
- **Slider**: Jump to specific time
- **Speed**: Animation runs at 2x real-time

### Color Legend

| Color | Meaning |
|-------|---------|
| Cyan | Occupied (passenger onboard) |
| Pink | Dispatched (heading to pickup) |
| Gray | Idle (waiting for dispatch) |
| Yellow | Passenger marker |

## Dashboard View

See [Dashboard](./dashboard.md) for details.

## Data Files

The visualization reads from `visualization/simulation/public/data/`:

- `trip.json` - Vehicle trip data
- `result.json` - Time-series statistics
- `sim_config.json` - Simulation configuration
- `passenger_marker.json` - Passenger locations
- `vehicle_marker.json` - Vehicle locations
