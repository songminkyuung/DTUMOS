# Dispatch Algorithms

DTUMOS uses dispatch algorithms to match passenger requests with available vehicles. This guide explains the built-in algorithms and how to implement custom dispatchers.

## Overview

The dispatch system consists of three main components:

1. **Cost Matrix**: Calculates the "cost" (distance, time, or ETA) of assigning each vehicle to each passenger
2. **Dispatch Algorithm**: Solves the assignment problem using the cost matrix
3. **Dispatch Flow**: Coordinates the matching process and updates vehicle states

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Passengers │────▶│ Cost Matrix │────▶│  Dispatch   │
│  (pending)  │     │ Calculation │     │  Algorithm  │
└─────────────┘     └─────────────┘     └─────────────┘
                           │                    │
┌─────────────┐            │                    │
│  Vehicles   │────────────┘                    ▼
│   (idle)    │                        ┌─────────────┐
└─────────────┘                        │ Assignments │
                                       │ (v, p) pairs│
                                       └─────────────┘
```

---

## Built-in Algorithms

### in_order (FIFO)

First-In-First-Out greedy matching. Processes passengers in request order.

```bash
dtumos run --dispatch in_order
```

**Algorithm:**
```
for each passenger (in request order):
    find nearest available vehicle
    assign vehicle to passenger
    remove vehicle from available pool
```

**Characteristics:**
| Aspect | Value |
|--------|-------|
| Time Complexity | O(n × m) |
| Optimality | Local (not global) |
| Speed | Fast |
| Best For | Real-time, low-latency |

**Code Reference:** `modules/dispatch/dispatch_algorithms.py:79`

```python
def in_order_dispatch(active_ps, empty_vh, time, simul_configs):
    for idx, row in active_passengers.iterrows():
        if len(empty_vehicles) != 0:
            # Calculate cost to all vehicles
            cost_matrix = dispatch_cost_matrix(P_geo, V_geo, time, simul_configs)

            # Find closest vehicle
            cost_min_idx = np.argmin(cost_matrix)
            vehicle_idx = empty_vehicles.iloc[[cost_min_idx]].index[0]

            # Remove from pool and record match
            empty_vehicles = empty_vehicles.loc[(empty_vehicles.index != vehicle_idx)]
            vehicle_iloc.append(vehicle_idx)
```

**Pros:**
- Simple implementation
- Fast execution
- Low memory usage
- Deterministic results

**Cons:**
- Suboptimal total distance
- Order-dependent results
- May cause longer wait times for later passengers

---

### ortools (MIP Optimization)

Mixed Integer Programming solver using Google OR-Tools. Finds globally optimal assignment.

```bash
dtumos run --dispatch optimization
```

**Mathematical Formulation:**

```
Minimize: Σᵢ Σⱼ cᵢⱼ × xᵢⱼ

Subject to:
  Σⱼ xᵢⱼ ≤ 1   ∀i (each request → at most one vehicle)
  Σᵢ xᵢⱼ = 1   ∀j (each vehicle → exactly one request, if |V| ≤ |P|)
  xᵢⱼ ∈ {0,1}  (binary decision variables)

Where:
  cᵢⱼ = cost of assigning vehicle j to passenger i
  xᵢⱼ = 1 if vehicle j assigned to passenger i, 0 otherwise
```

**Characteristics:**
| Aspect | Value |
|--------|-------|
| Time Complexity | O(n³) worst case (typically faster) |
| Optimality | Global |
| Speed | Moderate |
| Best For | Fleet efficiency, research |

**Code Reference:** `modules/dispatch/dispatch_algorithms.py:11`

```python
def ortools_dispatch(active_passenger, empty_vehicle, cost_matrix):
    # Create MIP solver with SCIP backend
    solver = pywraplp.Solver.CreateSolver('SCIP')

    # Binary decision variables
    for t, p in zip(A_idx, B_idx):
        x[t, p] = solver.IntVar(0, 1, '')

    # Constraints
    for i in range(A_cnt):
        solver.Add(solver.Sum([x[i, j] for j in range(B_cnt)]) <= 1)
    for j in range(B_cnt):
        solver.Add(solver.Sum([x[i, j] for i in range(A_cnt)]) == 1)

    # Minimize total cost
    solver.Minimize(solver.Sum(objective_terms))
    solver.Solve()
```

**Pros:**
- Globally optimal solution
- Minimizes total fleet distance
- Better passenger wait times on average

**Cons:**
- Slower for large fleets (>500 vehicles)
- Requires OR-Tools dependency
- May timeout on very large instances

---

## Cost Matrix Modes

The cost matrix defines the "distance" between vehicles and passengers. Three modes are available:

### haversine_distance (Default)

Straight-line distance using the Haversine formula.

```python
configs['matrix_mode'] = 'haversine_distance'
```

**Formula:**
```
a = sin²(Δlat/2) + cos(lat₁) × cos(lat₂) × sin²(Δlon/2)
c = 2 × arcsin(√a)
d = R × c  (R = 6371 km)
```

**Use When:**
- OSRM not available
- Quick prototyping
- Approximate results acceptable

### street_distance

Real road network distance via OSRM routing.

```python
configs['matrix_mode'] = 'street_distance'
```

**Implementation:**
- Uses OSRM Table API for batch processing
- Falls back to sequential `/route` calls if Table API unavailable
- Returns distance in kilometers

**Code Reference:** `modules/dispatch/cost_matrix.py:197`

```python
if TABLE_API_AVAILABLE:
    sources = [(p[0], p[1]) for p in active_passenger]
    destinations = [(v[0], v[1]) for v in empty_vehicle]
    cost_matrix = table_api_cost_matrix(sources, destinations)
```

**Use When:**
- Accurate routing needed
- OSRM server available
- Production simulations

### ETA (Estimated Time of Arrival)

ML-based travel time prediction considering traffic patterns.

```python
configs['matrix_mode'] = 'ETA'
```

**Features Used:**
| Feature | Description |
|---------|-------------|
| `minute` | Minute of hour (0-59) |
| `hour` | Hour of day (0-23) |
| `weekday` | Day of week (0-6) |
| `holiday` | Weekend/holiday flag |
| `straight_distance` | Haversine distance |
| `osrm_distance` | Road network distance |

**Code Reference:** `modules/dispatch/cost_matrix.py:58`

**Use When:**
- Traffic-aware dispatch needed
- Pre-trained ETA model available
- Time-critical applications

---

## Performance Optimization

### Table API Batch Processing

For large-scale simulations, DTUMOS uses OSRM Table API instead of individual route calls.

**Before (Sequential):**
```
M passengers × N vehicles = M×N route calls
Example: 1000 × 200 = 200,000 API calls (~4 hours)
```

**After (Batched):**
```
1 Table API call (with chunking for large matrices)
Example: 1000 × 200 = ~30 seconds
```

**Configuration:**
```python
from dtumos.core.config import OSRMConfig

osrm = OSRMConfig(
    servers=["http://localhost:5001"],
    max_concurrent=16,
    chunk_sources=100,  # Sources per Table API call
)
```

### Multi-Server Load Balancing

For very large simulations, run multiple OSRM instances:

```yaml
# docker/docker-compose.osrm.yml
services:
  osrm-1:
    ports: ["5001:5000"]
  osrm-2:
    ports: ["5002:5000"]
  osrm-3:
    ports: ["5003:5000"]
  osrm-4:
    ports: ["5004:5000"]
```

The routing client automatically load-balances across available servers.

---

## Custom Dispatcher Implementation

### Using BaseDispatcher

Create custom dispatchers by extending `BaseDispatcher`:

```python
from dtumos.core.base import BaseDispatcher
import numpy as np
import pandas as pd

class PriorityDispatcher(BaseDispatcher):
    """
    Dispatch based on passenger priority levels.

    Higher priority passengers get assigned first,
    to the nearest available vehicle.
    """

    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray
    ) -> list:
        """
        Compute assignments.

        Returns:
            List of (request_idx, vehicle_idx) tuples
        """
        assignments = []
        available = set(range(len(vehicles)))

        # Sort by priority (assuming 'priority' column exists)
        sorted_requests = requests.sort_values('priority', ascending=False)

        for req_idx in sorted_requests.index:
            if not available:
                break

            # Find nearest available vehicle
            costs = cost_matrix[req_idx]
            best_vehicle = min(available, key=lambda v: costs[v])

            assignments.append((req_idx, best_vehicle))
            available.remove(best_vehicle)

        return assignments

    def compute_cost(self, vehicle_loc, request_loc) -> float:
        """Compute single assignment cost."""
        # Haversine distance
        lat1, lon1 = vehicle_loc
        lat2, lon2 = request_loc
        # ... calculation ...
        return distance_km
```

### Using with Legacy Modules

For integration with existing `modules/dispatch/`:

```python
# modules/dispatch/my_dispatcher.py

def my_custom_dispatch(active_passenger, empty_vehicle, cost_matrix):
    """
    Custom dispatch following legacy interface.

    Returns:
        dict with keys: 'vehicle', 'passenger', 'distance'
    """
    vehicle_iloc = []
    passenger_iloc = []
    iloc_distance = []

    # Your custom logic here
    # ...

    return {
        'vehicle': vehicle_iloc,
        'passenger': passenger_iloc,
        'distance': iloc_distance
    }
```

Then modify `dispatch_flow.py:273`:

```python
def select_dispatch_method(requested_passenger, empty_vehicle, simul_configs, time):
    if simul_configs['dispatch_mode'] == 'my_custom':
        from modules.dispatch.my_dispatcher import my_custom_dispatch
        cost_matrix = dispatch_cost_matrix(...)
        dispatch_result = my_custom_dispatch(requested_passenger, empty_vehicle, cost_matrix)
    # ...
```

---

## Dispatch Flow

The complete dispatch process in `dispatch_flow.py`:

```
1. dispatch_main()
   │
   ├── Check: passengers > 0 AND vehicles > 0?
   │
   ├── select_dispatch_method()
   │   ├── Compute cost_matrix
   │   ├── Run dispatch algorithm
   │   └── Extract matched pairs
   │
   ├── address_current_active_vehicle()
   │   ├── Get routing (OSRM or fast fallback)
   │   ├── Apply ETA model (if configured)
   │   ├── Calculate disembark times
   │   └── Save trip/marker data
   │
   └── Return updated: passengers, active_vehicles, empty_vehicles
```

**Code Reference:** `modules/dispatch/dispatch_flow.py:327`

---

## Algorithm Comparison

| Metric | in_order | optimization |
|--------|----------|--------------|
| Total Distance | Higher (+15-25%) | Optimal |
| Computation Time | O(n×m) | O(n³) |
| Wait Time Variance | Higher | Lower |
| Implementation | Simple | Complex |
| Dependencies | None | OR-Tools |
| Best Fleet Size | Any | < 500 |

### When to Use Each

**Use `in_order` when:**
- Real-time response required
- Fleet size > 500 vehicles
- Approximate results acceptable
- OR-Tools not available

**Use `optimization` when:**
- Fleet efficiency is priority
- Batch processing acceptable
- Research/analysis scenarios
- Fleet size < 500 vehicles

---

## Configuration Reference

```python
configs = {
    # Dispatch algorithm
    'dispatch_mode': 'in_order',  # or 'optimization'

    # Cost calculation
    'matrix_mode': 'haversine_distance',  # or 'street_distance', 'ETA'

    # Timing parameters
    'add_board_time': 0.2,      # minutes for passenger boarding
    'add_disembark_time': 0.2,  # minutes for passenger alighting

    # Failure handling
    'dispatch_fail_time': 10,   # minutes before request marked failed

    # Routing
    'fast_routing': False,      # True to use straight lines instead of OSRM
}
```

---

## Next Steps

- [OSRM Setup](./osrm.md) - Configure local OSRM server
- [Configuration](../guide/configuration.md) - Full config options
- [API Reference](../reference/api.md) - Dispatcher class documentation
