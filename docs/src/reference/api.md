# API Reference

Complete API documentation for DTUMOS Python package.

## Package Structure

```
dtumos/
├── core/           # Core abstractions and configuration
│   ├── base.py     # Base classes (VehicleBase, PassengerRequest, etc.)
│   ├── config.py   # Pydantic configuration models
│   └── types.py    # Type aliases
├── modes/          # Transport mode implementations
│   └── taxi/       # Taxi mode
├── cli/            # Command-line interface
└── mcp/            # MCP server for LLM integration
```

---

## dtumos.core.base

Base abstractions for all transport modes, vehicles, and dispatchers.

### Enumerations

#### VehicleStatus

```python
from dtumos.core.base import VehicleStatus

class VehicleStatus(str, Enum):
    IDLE = "idle"                    # Available for dispatch
    EN_ROUTE_PICKUP = "en_route_pickup"  # Heading to pickup
    EN_ROUTE_DROPOFF = "en_route_dropoff"  # Carrying passenger
    BOARDING = "boarding"            # Passenger boarding
    ALIGHTING = "alighting"          # Passenger alighting
    OFF_DUTY = "off_duty"            # Not available
```

#### PassengerStatus

```python
from dtumos.core.base import PassengerStatus

class PassengerStatus(str, Enum):
    PENDING = "pending"      # Waiting for assignment
    ASSIGNED = "assigned"    # Assigned to vehicle
    PICKED_UP = "picked_up"  # In vehicle
    COMPLETED = "completed"  # Trip completed
    FAILED = "failed"        # Could not be served
    CANCELLED = "cancelled"  # Request cancelled
```

### Data Classes

#### Location

Geographic coordinate.

```python
from dtumos.core.base import Location

location = Location(lat=37.42, lon=127.12)
print(location.as_tuple())  # (37.42, 127.12)
```

**Attributes:**
| Name | Type | Description |
|------|------|-------------|
| `lat` | float | Latitude |
| `lon` | float | Longitude |

**Methods:**
| Method | Returns | Description |
|--------|---------|-------------|
| `as_tuple()` | Tuple[float, float] | Return (lat, lon) tuple |

#### PassengerRequest

Represents a passenger trip request.

```python
from dtumos.core.base import PassengerRequest, Location

request = PassengerRequest(
    id="P001",
    origin=Location(37.42, 127.12),
    destination=Location(37.45, 127.15),
    request_time=1080,  # 18:00
    allowed_modes=["taxi"]
)
```

**Attributes:**
| Name | Type | Default | Description |
|------|------|---------|-------------|
| `id` | str | required | Unique identifier |
| `origin` | Location | required | Pickup location |
| `destination` | Location | required | Dropoff location |
| `request_time` | int | required | Request time (minutes from midnight) |
| `allowed_modes` | List[str] | ["taxi"] | Allowed transport modes |
| `status` | PassengerStatus | PENDING | Current status |
| `assigned_vehicle_id` | Optional[str] | None | Assigned vehicle ID |
| `pickup_time` | Optional[int] | None | Actual pickup time |
| `dropoff_time` | Optional[int] | None | Actual dropoff time |

**Class Methods:**
| Method | Description |
|--------|-------------|
| `from_dict(data)` | Create from dictionary |

### Abstract Base Classes

#### VehicleBase

Abstract base class for all vehicle types.

```python
from dtumos.core.base import VehicleBase, Location, VehicleStatus

class MyVehicle(VehicleBase):
    def can_serve(self, request):
        return self.status == VehicleStatus.IDLE

    def current_capacity(self):
        return self.capacity - len(self.current_passengers)
```

**Constructor:**
```python
VehicleBase(
    vehicle_id: str,
    capacity: int,
    location: Location,
    status: VehicleStatus = VehicleStatus.IDLE
)
```

**Abstract Methods (must implement):**
| Method | Returns | Description |
|--------|---------|-------------|
| `can_serve(request)` | bool | Check if can serve request |
| `current_capacity()` | int | Available capacity |

**Concrete Methods:**
| Method | Returns | Description |
|--------|---------|-------------|
| `is_available()` | bool | True if IDLE status |

#### BaseTransportMode

Abstract base class for transport modes.

```python
from dtumos.core.base import BaseTransportMode

class MyMode(BaseTransportMode):
    mode_name = "my_mode"
    route_type = "dynamic"  # or "fixed"

    def dispatch(self, requests, vehicles, time, config):
        # Implement dispatch logic
        pass

    def update(self, active_vehicles, time, config):
        # Implement state update logic
        pass
```

**Abstract Methods:**
| Method | Description |
|--------|-------------|
| `dispatch(requests, vehicles, time, config)` | Dispatch vehicles to requests |
| `update(active_vehicles, time, config)` | Update vehicle states |

#### BaseDispatcher

Abstract base class for dispatch algorithms.

```python
from dtumos.core.base import BaseDispatcher

class MyDispatcher(BaseDispatcher):
    def dispatch(self, requests, vehicles, cost_matrix):
        # Return list of (request_idx, vehicle_idx) assignments
        pass

    def compute_cost(self, vehicle_location, request_origin):
        # Return assignment cost
        pass
```

**Abstract Methods:**
| Method | Returns | Description |
|--------|---------|-------------|
| `dispatch(requests, vehicles, cost_matrix)` | List[Tuple[int, int]] | Compute assignments |
| `compute_cost(vehicle_loc, request_loc)` | float | Compute single assignment cost |

#### BaseRouter

Abstract base class for routing services.

```python
from dtumos.core.base import BaseRouter

class MyRouter(BaseRouter):
    def route(self, origin, destination):
        # Return route dict or None
        pass

    async def route_batch(self, pairs):
        # Batch routing
        pass

    async def table(self, origins, destinations):
        # Return (duration_matrix, distance_matrix)
        pass
```

**Abstract Methods:**
| Method | Returns | Description |
|--------|---------|-------------|
| `route(origin, dest)` | Optional[Dict] | Single route |
| `route_batch(pairs)` | List[Optional[Dict]] | Batch routes (async) |
| `table(origins, dests)` | Tuple[ndarray, ndarray] | Distance/duration matrix (async) |

---

## dtumos.core.config

Pydantic configuration models with validation.

### OSRMConfig

OSRM routing server configuration.

```python
from dtumos.core.config import OSRMConfig

osrm_config = OSRMConfig(
    servers=["http://localhost:5001"],
    timeout=10.0,
    max_concurrent=16
)
```

**Fields:**
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `servers` | List[str] | ["localhost:5001", "localhost:5002"] | Server URLs |
| `fallback_server` | str | "router.project-osrm.org" | Public fallback |
| `use_local` | bool | True | Prefer local servers |
| `timeout` | float | 10.0 | Request timeout (seconds) |
| `max_concurrent` | int | 16 | Max concurrent requests |
| `chunk_sources` | int | 100 | Sources per Table API call |

### CacheConfig

Multi-level cache configuration.

```python
from dtumos.core.config import CacheConfig

cache_config = CacheConfig(
    enabled=True,
    l1_max_size=10000,
    l2_ttl_hours=24
)
```

**Fields:**
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `enabled` | bool | True | Enable caching |
| `l1_max_size` | int | 10000 | Memory cache max entries |
| `l2_cache_dir` | str | ".osrm_cache" | Disk cache directory |
| `l2_ttl_hours` | int | 24 | Disk cache TTL |
| `coord_precision` | int | 3 | Coordinate rounding (~100m) |

### DispatchConfig

Dispatch algorithm configuration.

```python
from dtumos.core.config import DispatchConfig

dispatch_config = DispatchConfig(
    mode="optimization",
    fail_time=10,
    matrix_mode="street_distance"
)
```

**Fields:**
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `mode` | Literal["in_order", "optimization"] | "in_order" | Algorithm |
| `fail_time` | int | 10 | Minutes before request fails |
| `board_time` | float | 0.2 | Boarding time (minutes) |
| `alight_time` | float | 0.2 | Alighting time (minutes) |
| `matrix_mode` | Literal[...] | "haversine_distance" | Distance method |

### SimulationConfig

Main simulation configuration.

```python
from dtumos.core.config import SimulationConfig

config = SimulationConfig(
    target_region="Seoul, South Korea",
    base_date="2024-04-18",
    time_range=(1080, 1440),
    modes=["taxi"],
    scenario_name="my_scenario"
)

# Save/load
config.to_yaml("config.yaml")
config.to_json("config.json")

loaded = SimulationConfig.from_yaml("config.yaml")
```

**Fields:**
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `target_region` | str | "Seoul, South Korea" | Region name |
| `base_date` | str | "2024-04-18" | Date (YYYY-MM-DD) |
| `time_range` | Tuple[int, int] | (0, 1440) | Time range (minutes) |
| `modes` | List[str] | ["taxi"] | Active modes |
| `output_dir` | str | "./simul_result" | Output directory |
| `scenario_name` | str | "default" | Scenario name |
| `osrm` | OSRMConfig | OSRMConfig() | OSRM settings |
| `cache` | CacheConfig | CacheConfig() | Cache settings |
| `dispatch` | DispatchConfig | DispatchConfig() | Dispatch settings |

**Methods:**
| Method | Description |
|--------|-------------|
| `to_yaml(path)` | Save to YAML |
| `to_json(path)` | Save to JSON |
| `from_yaml(path)` | Load from YAML |
| `from_json(path)` | Load from JSON |
| `to_legacy_dict()` | Convert to legacy dict format |
| `save_path` | Property: full output path |

---

## dtumos.modes.taxi

Taxi mode implementation.

### TaxiVehicle

```python
from dtumos.modes.taxi import TaxiVehicle

vehicle = TaxiVehicle(
    vehicle_id="T001",
    capacity=4,
    location=Location(37.42, 127.12)
)
```

### TaxiDispatcher

```python
from dtumos.modes.taxi import TaxiDispatcher

dispatcher = TaxiDispatcher(algorithm="ortools")
assignments = dispatcher.dispatch(requests, vehicles, cost_matrix)
```

### TaxiMode

```python
from dtumos.modes.taxi import TaxiMode

taxi_mode = TaxiMode()
updated_requests, active, empty = taxi_mode.dispatch(
    requests, vehicles, time, config
)
```

---

## dtumos.cli

Command-line interface.

```python
from dtumos.cli import main

# Programmatic CLI invocation
main(["run", "--taxis", "200"])
```

See [CLI Commands](../guide/cli.md) for usage.

---

## dtumos.mcp

MCP server for LLM integration.

```python
from dtumos.mcp import run

# Start MCP server
run()
```

See [MCP Integration](../integration/mcp.md) for details.

---

## Legacy Modules (modules/)

The `modules/` directory contains the original implementation, still used by the CLI.

### modules.engine.simulator

```python
from modules.engine.simulator import Simulator

simulator = Simulator(
    passengers=passengers_df,
    vehicles=vehicles_df,
    configs=configs_dict
)
simulator.run()
```

### modules.engine.config_manager

```python
from modules.engine.config_manager import base_configs

configs = base_configs.copy()
configs['time_range'] = [1080, 1440]
```

### modules.preprocess

```python
from modules.preprocess.passenger_preprocessor import preprocess_passengers
from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
from modules.preprocess.data_preprocessor import get_preprocessed_data
```

### modules.analytics.dashboard

```python
from modules.analytics.dashboard import (
    generate_simulation_result_json,
    generate_dashboard_materials,
    launch_visualization
)
```

See [Python API](../integration/python-api.md) for usage examples.
