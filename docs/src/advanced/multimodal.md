# Multi-modal Transportation

> **Status**: Multi-modal support is planned for v2.1.0 and under development on the `multi-modal` branch.

## Overview

DTUMOS is designed to support multiple transport modes operating together in a single simulation. This enables realistic urban mobility scenarios with intermodal transfers.

## Planned Modes

| Mode | Route Type | Description | Status |
|------|------------|-------------|--------|
| Taxi | Dynamic | On-demand point-to-point | Available |
| Bus | Fixed | Scheduled routes with stops | Planned |
| Subway | Fixed | Rail with stations | Planned |
| Rideshare | Dynamic | Shared rides with pooling | Planned |

## Architecture

Each mode implements the `BaseTransportMode` abstract class:

```python
from dtumos.core.base import BaseTransportMode

class BusMode(BaseTransportMode):
    mode_name = "bus"
    route_type = "fixed"

    def dispatch(self, requests, vehicles, time, config):
        # Bus boarding at stops
        pass

    def update(self, active_vehicles, time, config):
        # Follow fixed schedule
        pass
```

### Package Structure (Planned)

```
src/dtumos/modes/
├── taxi/        # ✅ Available
├── bus/         # 🚧 Planned
│   ├── mode.py
│   ├── vehicle.py
│   ├── stop.py
│   └── gtfs_loader.py
├── subway/      # 🚧 Planned
│   ├── mode.py
│   ├── station.py
│   └── line.py
└── rideshare/   # 🚧 Planned
    ├── mode.py
    ├── vehicle.py
    └── pooling.py
```

## GTFS Integration

Bus and subway modes will use [GTFS](https://gtfs.org/) (General Transit Feed Specification) data:

- `stops.txt` - Stop locations
- `stop_times.txt` - Arrival/departure times
- `routes.txt` - Route definitions
- `trips.txt` - Trip schedules
- `shapes.txt` - Route geometry

## Intermodal Transfers

Passengers may transfer between modes:

```
Request → Walk → Bus → Subway → Walk → Destination
```

Transfer optimization considers:
- Walking distance to stops/stations
- Wait times
- Total travel time
- Number of transfers

## Configuration

```python
config = SimulationConfig(
    modes=["taxi", "bus", "subway"],
    # Mode-specific settings
    taxi=TaxiConfig(fleet_size=100),
    bus=BusConfig(gtfs_path="data/gtfs/"),
    subway=SubwayConfig(gtfs_path="data/gtfs/"),
)
```

## Contributing

Multi-modal development is tracked on the `multi-modal` branch. See:
- [GitHub Issues](https://github.com/DTUMOS/DTUMOS/issues) with `multimodal` label
- `CLAUDE.md` Phase C tasks

## Resources

- [GTFS Specification](https://gtfs.org/schedule/reference/)
- [Seoul GTFS Data](https://data.seoul.go.kr/)
- [OpenTripPlanner](https://www.opentripplanner.org/) (reference implementation)
