"""
Taxi mode - Single passenger, dynamic routing with OSRM.

Usage:
    from dtumos.modes.taxi import TaxiMode, TaxiVehicle, TaxiDispatcher

    mode = TaxiMode(dispatch_mode="in_order")
    results = mode.dispatch(requests, vehicles, time, config)
"""

from dtumos.modes.taxi.mode import TaxiMode, create_taxi_mode_from_config
from dtumos.modes.taxi.vehicle import TaxiVehicle
from dtumos.modes.taxi.dispatcher import TaxiDispatcher, DispatchResult

__all__ = [
    "TaxiMode",
    "TaxiVehicle",
    "TaxiDispatcher",
    "DispatchResult",
    "create_taxi_mode_from_config",
]
