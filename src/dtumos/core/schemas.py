"""
DTUMOS Result JSON Schema

Unified schema for simulation results that supports:
- MCP server (LLM agent consumption)
- Web dashboard (human visualization)
- CLI summary output
- Multi-modal transportation (taxi, bus, subway, rideshare)
"""

from typing import Dict, List, Optional, Any, Literal
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


# =============================================================================
# Enums
# =============================================================================

class TransportMode(str, Enum):
    """Supported transport modes."""
    TAXI = "taxi"
    BUS = "bus"
    SUBWAY = "subway"
    RIDESHARE = "rideshare"


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


# =============================================================================
# Meta Section
# =============================================================================

class SimulationMeta(BaseModel):
    """Simulation metadata."""

    simulation_id: str = Field(..., description="Unique simulation identifier")
    name: Optional[str] = Field(None, description="Human-readable simulation name")

    # Time configuration
    start_time: int = Field(..., description="Simulation start time (minutes from midnight)")
    end_time: int = Field(..., description="Simulation end time (minutes from midnight)")
    time_step: int = Field(1, description="Time step in minutes")

    # Region
    region: str = Field(..., description="Region name (e.g., 'seoul', 'gangnam')")
    bounds: Optional[Dict[str, float]] = Field(
        None,
        description="Geographic bounds: {min_lat, max_lat, min_lon, max_lon}"
    )

    # Configuration
    modes_enabled: List[TransportMode] = Field(..., description="Active transport modes")
    dispatch_algorithm: str = Field("in_order", description="Dispatch algorithm used")

    # Execution info
    created_at: datetime = Field(default_factory=datetime.now)
    execution_time_seconds: Optional[float] = None
    version: str = Field("2.0.0", description="DTUMOS version")


# =============================================================================
# Summary Section (LLM Quick Interpretation)
# =============================================================================

class ServiceSummary(BaseModel):
    """High-level service metrics for quick LLM interpretation."""

    # Demand & Supply
    total_requests: int = Field(..., description="Total passenger requests")
    total_served: int = Field(..., description="Successfully served passengers")
    total_rejected: int = Field(0, description="Rejected/unserved passengers")
    service_rate: float = Field(..., description="Served / Total (0-1)")

    # Time metrics (in minutes)
    avg_wait_time: float = Field(..., description="Average wait time")
    avg_trip_time: float = Field(..., description="Average trip duration")
    avg_total_time: float = Field(..., description="Wait + trip time")

    # Percentiles for distribution understanding
    wait_time_p50: Optional[float] = None
    wait_time_p90: Optional[float] = None
    wait_time_p95: Optional[float] = None

    # Distance metrics (in km)
    avg_trip_distance: Optional[float] = None
    total_passenger_km: Optional[float] = None


class FleetSummary(BaseModel):
    """Fleet utilization metrics."""

    total_vehicles: int
    active_vehicles: int = Field(..., description="Vehicles that served at least 1 request")

    # Utilization
    avg_utilization: float = Field(..., description="Time occupied / Total time (0-1)")
    avg_trips_per_vehicle: float

    # Distance
    total_vehicle_km: Optional[float] = None
    total_empty_km: Optional[float] = None  # Deadhead distance
    empty_ratio: Optional[float] = None  # Empty km / Total km


class OverallSummary(BaseModel):
    """Overall simulation summary - designed for LLM quick parsing."""

    service: ServiceSummary
    fleet: FleetSummary

    # One-line interpretation (pre-computed for LLM)
    interpretation: str = Field(
        ...,
        description="Natural language summary of results"
    )

    # Key insights (bullet points for LLM)
    key_findings: List[str] = Field(
        default_factory=list,
        description="Top 3-5 insights from the simulation"
    )


# =============================================================================
# Mode-Specific Metrics
# =============================================================================

class TaxiModeMetrics(BaseModel):
    """Taxi-specific metrics."""

    mode: Literal["taxi"] = "taxi"

    # Service
    requests: int
    served: int
    service_rate: float

    # Time (minutes)
    avg_pickup_time: float = Field(..., description="Time to reach passenger")
    avg_wait_time: float = Field(..., description="Passenger wait time")
    avg_trip_time: float

    # Distance (km)
    avg_pickup_distance: Optional[float] = None
    avg_trip_distance: Optional[float] = None

    # Fleet
    vehicles: int
    avg_trips_per_vehicle: float
    utilization: float


class BusModeMetrics(BaseModel):
    """Bus-specific metrics (for future multi-modal)."""

    mode: Literal["bus"] = "bus"

    # Service
    total_boardings: int = 0
    total_alightings: int = 0

    # Routes
    routes_active: int = 0
    avg_passengers_per_trip: float = 0.0
    avg_occupancy: float = 0.0  # Passengers / Capacity

    # Time
    avg_wait_time: float = 0.0  # At stop
    avg_trip_time: float = 0.0
    on_time_performance: float = 0.0  # % of stops on schedule


class SubwayModeMetrics(BaseModel):
    """Subway-specific metrics (for future multi-modal)."""

    mode: Literal["subway"] = "subway"

    # Service
    total_entries: int = 0
    total_exits: int = 0
    total_transfers: int = 0

    # Network
    stations_used: int = 0
    lines_used: int = 0

    # Time
    avg_access_time: float = 0.0  # Walking to station
    avg_wait_time: float = 0.0
    avg_in_vehicle_time: float = 0.0
    avg_transfer_time: float = 0.0


class RideshareModeMetrics(BaseModel):
    """Rideshare-specific metrics (for future multi-modal)."""

    mode: Literal["rideshare"] = "rideshare"

    # Service
    requests: int = 0
    served: int = 0
    service_rate: float = 0.0

    # Pooling efficiency
    avg_passengers_per_trip: float = 0.0  # >1 means pooling success
    pooling_rate: float = 0.0  # % of trips with 2+ passengers
    avg_detour_ratio: float = 0.0  # Actual / Direct distance

    # Time
    avg_wait_time: float = 0.0
    avg_trip_time: float = 0.0

    # Fleet
    vehicles: int = 0
    utilization: float = 0.0


class ModeMetrics(BaseModel):
    """Container for all mode metrics."""

    taxi: Optional[TaxiModeMetrics] = None
    bus: Optional[BusModeMetrics] = None
    subway: Optional[SubwayModeMetrics] = None
    rideshare: Optional[RideshareModeMetrics] = None


# =============================================================================
# Time Series Data (for animations and charts)
# =============================================================================

class TimeSeriesPoint(BaseModel):
    """Single time point data."""

    time: int = Field(..., description="Minutes from midnight")

    # Demand
    requests: int = 0
    served: int = 0
    waiting: int = 0

    # Fleet state
    vehicles_idle: int = 0
    vehicles_pickup: int = 0  # En route to pickup
    vehicles_occupied: int = 0  # With passenger

    # Cumulative
    cumulative_requests: int = 0
    cumulative_served: int = 0


class VehicleTrajectory(BaseModel):
    """Vehicle movement data for animation."""

    vehicle_id: str
    mode: TransportMode

    # Trajectory: list of (time, lat, lon, status)
    trajectory: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="[{time, lat, lon, status, passenger_id?}, ...]"
    )


class TimeSeriesData(BaseModel):
    """Time series data for visualization."""

    # Aggregated time series (for charts)
    interval_minutes: int = Field(1, description="Aggregation interval")
    series: List[TimeSeriesPoint] = Field(default_factory=list)

    # Vehicle trajectories (for map animation)
    # Note: Can be large, consider separate file for web
    trajectories: Optional[List[VehicleTrajectory]] = None
    trajectories_file: Optional[str] = Field(
        None,
        description="Path to separate trajectories file if too large"
    )


# =============================================================================
# Spatial Data (for maps)
# =============================================================================

class HeatmapData(BaseModel):
    """Heatmap data for spatial visualization."""

    name: str  # e.g., "pickup_density", "wait_time"

    # Grid-based heatmap
    grid_size: float = Field(0.01, description="Grid cell size in degrees (~1km)")
    data: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="[{lat, lon, value}, ...]"
    )

    # Stats
    min_value: float = 0
    max_value: float = 0
    unit: str = ""  # e.g., "requests", "minutes"


class ZonalMetrics(BaseModel):
    """Metrics aggregated by zone/district."""

    zone_id: str
    zone_name: str

    # Geometry (GeoJSON)
    geometry: Optional[Dict[str, Any]] = None

    # Metrics
    requests: int = 0
    served: int = 0
    service_rate: float = 0.0
    avg_wait_time: float = 0.0

    # Supply-demand balance
    pickups: int = 0
    dropoffs: int = 0
    net_flow: int = 0  # dropoffs - pickups


class SpatialData(BaseModel):
    """Spatial data for map visualizations."""

    # Heatmaps
    heatmaps: Dict[str, HeatmapData] = Field(
        default_factory=dict,
        description="Named heatmaps: pickup_density, dropoff_density, wait_time, etc."
    )

    # Zonal analysis
    zones: List[ZonalMetrics] = Field(default_factory=list)

    # OD matrix (origin-destination)
    od_matrix: Optional[Dict[str, Any]] = Field(
        None,
        description="Origin-destination flow matrix"
    )


# =============================================================================
# Alerts & Recommendations (for LLM decision support)
# =============================================================================

class Alert(BaseModel):
    """Alert for anomaly or issue detection."""

    severity: AlertSeverity
    category: str = Field(..., description="e.g., 'high_wait', 'low_supply', 'imbalance'")
    message: str

    # Context
    affected_area: Optional[str] = None
    affected_time: Optional[str] = None  # e.g., "08:00-09:00"
    metric_name: Optional[str] = None
    metric_value: Optional[float] = None
    threshold: Optional[float] = None


class Recommendation(BaseModel):
    """Actionable recommendation based on analysis."""

    priority: int = Field(..., ge=1, le=5, description="1=highest priority")
    action: str = Field(..., description="Recommended action")
    rationale: str = Field(..., description="Why this is recommended")

    # Impact estimation
    expected_impact: Optional[str] = None
    affected_metric: Optional[str] = None


class AlertsAndRecommendations(BaseModel):
    """Alerts and recommendations for LLM/human decision support."""

    alerts: List[Alert] = Field(default_factory=list)
    recommendations: List[Recommendation] = Field(default_factory=list)

    # Summary for quick parsing
    critical_count: int = 0
    warning_count: int = 0


# =============================================================================
# Raw Data References
# =============================================================================

class RawDataReferences(BaseModel):
    """References to raw data files for detailed analysis."""

    # File paths (relative to output directory)
    passengers_file: Optional[str] = None  # All passenger records
    vehicles_file: Optional[str] = None  # All vehicle records
    trips_file: Optional[str] = None  # Completed trips

    # Database connection (if applicable)
    database_uri: Optional[str] = None

    # Data counts
    total_passenger_records: int = 0
    total_vehicle_records: int = 0
    total_trip_records: int = 0


# =============================================================================
# Main Result Schema
# =============================================================================

class SimulationResult(BaseModel):
    """
    Complete simulation result schema.

    Designed for:
    - MCP server: summary + alerts for quick LLM interpretation
    - Web dashboard: timeseries + spatial for visualization
    - CLI: summary for text output
    - Multi-modal: extensible modes section
    """

    # Core sections
    meta: SimulationMeta
    summary: OverallSummary
    modes: ModeMetrics

    # Visualization data
    timeseries: Optional[TimeSeriesData] = None
    spatial: Optional[SpatialData] = None

    # Decision support
    alerts: AlertsAndRecommendations = Field(default_factory=AlertsAndRecommendations)

    # Raw data references
    raw: Optional[RawDataReferences] = None

    class Config:
        json_schema_extra = {
            "example": {
                "meta": {
                    "simulation_id": "sim_20240101_001",
                    "start_time": 420,
                    "end_time": 540,
                    "region": "gangnam",
                    "modes_enabled": ["taxi"]
                },
                "summary": {
                    "service": {
                        "total_requests": 695,
                        "total_served": 650,
                        "service_rate": 0.935,
                        "avg_wait_time": 4.2,
                        "avg_trip_time": 12.5
                    },
                    "fleet": {
                        "total_vehicles": 100,
                        "active_vehicles": 95,
                        "avg_utilization": 0.72
                    },
                    "interpretation": "Service rate 93.5% is good. Average wait time 4.2 min is acceptable.",
                    "key_findings": [
                        "Peak demand at 08:00-08:30 caused 15% service degradation",
                        "Gangnam area has 2x higher wait times than average"
                    ]
                }
            }
        }


# =============================================================================
# Comparison Schema (for multi-simulation analysis)
# =============================================================================

class SimulationComparison(BaseModel):
    """Schema for comparing multiple simulations."""

    simulations: List[str] = Field(..., description="List of simulation IDs being compared")

    # Metric comparisons
    metrics_comparison: Dict[str, Dict[str, float]] = Field(
        default_factory=dict,
        description="{metric_name: {sim_id: value, ...}, ...}"
    )

    # Relative changes
    baseline_id: Optional[str] = Field(None, description="Baseline simulation for % change")
    relative_changes: Optional[Dict[str, Dict[str, float]]] = None

    # Statistical tests
    significant_differences: List[Dict[str, Any]] = Field(default_factory=list)

    # Summary
    comparison_summary: str = ""


# =============================================================================
# Export helpers
# =============================================================================

def create_empty_result(
    simulation_id: str,
    region: str,
    start_time: int,
    end_time: int,
    modes: List[TransportMode],
) -> SimulationResult:
    """Create an empty result structure to be filled during simulation."""

    return SimulationResult(
        meta=SimulationMeta(
            simulation_id=simulation_id,
            region=region,
            start_time=start_time,
            end_time=end_time,
            modes_enabled=modes,
        ),
        summary=OverallSummary(
            service=ServiceSummary(
                total_requests=0,
                total_served=0,
                service_rate=0.0,
                avg_wait_time=0.0,
                avg_trip_time=0.0,
                avg_total_time=0.0,
            ),
            fleet=FleetSummary(
                total_vehicles=0,
                active_vehicles=0,
                avg_utilization=0.0,
                avg_trips_per_vehicle=0.0,
            ),
            interpretation="",
            key_findings=[],
        ),
        modes=ModeMetrics(),
    )
