# Python API

Use DTUMOS directly in your Python code.

## Installation

```bash
pip install dtumos
```

## Basic Usage

```python
from dtumos import Simulator
from dtumos.core.config import SimulationConfig

# Create configuration
config = SimulationConfig(
    target_region="Seongnam, South Korea",
    time_range=(1080, 1200),  # 18:00 - 20:00
    num_taxis=200,
    dispatch_mode="ortools"
)

# Run simulation
# (Full API documentation coming soon)
```

## Core Classes

### SimulationConfig

Configuration for simulations.

```python
from dtumos.core.config import SimulationConfig, OSRMConfig

config = SimulationConfig(
    target_region="Seongnam, South Korea",
    time_range=(1080, 1440),
    dispatch_mode="in_order",
    matrix_mode="street_distance"
)
```

### VehicleBase

Base class for vehicles.

```python
from dtumos.core.base import VehicleBase
```

### PassengerRequest

Passenger trip request.

```python
from dtumos.core.base import PassengerRequest
```

## Modes

### TaxiMode

```python
from dtumos.modes.taxi import TaxiMode, TaxiVehicle, TaxiDispatcher
```

## Full API Reference

See [API Reference](../reference/api.md) for complete documentation.
