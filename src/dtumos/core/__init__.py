"""
Core module - Base abstractions, configuration, types, and schemas.
"""

from dtumos.core.base import (
    VehicleBase,
    PassengerRequest,
    BaseTransportMode,
    BaseDispatcher,
    BaseRouter,
)
from dtumos.core.config import (
    SimulationConfig,
    OSRMConfig,
    CacheConfig,
    DispatchConfig,
)
from dtumos.core.schemas import (
    SimulationResult,
    SimulationMeta,
    OverallSummary,
    ServiceSummary,
    FleetSummary,
    ModeMetrics,
    TaxiModeMetrics,
    BusModeMetrics,
    SubwayModeMetrics,
    RideshareModeMetrics,
    TimeSeriesData,
    SpatialData,
    Alert,
    Recommendation,
    TransportMode,
    create_empty_result,
)

__all__ = [
    # Base classes
    "VehicleBase",
    "PassengerRequest",
    "BaseTransportMode",
    "BaseDispatcher",
    "BaseRouter",
    # Config
    "SimulationConfig",
    "OSRMConfig",
    "CacheConfig",
    "DispatchConfig",
    # Schemas
    "SimulationResult",
    "SimulationMeta",
    "OverallSummary",
    "ServiceSummary",
    "FleetSummary",
    "ModeMetrics",
    "TaxiModeMetrics",
    "BusModeMetrics",
    "SubwayModeMetrics",
    "RideshareModeMetrics",
    "TimeSeriesData",
    "SpatialData",
    "Alert",
    "Recommendation",
    "TransportMode",
    "create_empty_result",
]
