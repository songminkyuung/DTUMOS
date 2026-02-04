"""
Algorithm Input/Output Schemas for DTUMOS Agentic AI System.

These Pydantic models define the standard data formats for all algorithms:
- AlgorithmInput/Output: Base schemas for all algorithm types
- DispatchInput/Output: Dispatch algorithm specific schemas
- RelocationInput/Output: Relocation algorithm specific schemas
- MultimodalInput/Output: Multimodal planning specific schemas

All schemas support JSON serialization for API transport and storage.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from enum import Enum


class AlgorithmType(str, Enum):
    """Algorithm type enumeration."""
    DISPATCH = "dispatch"
    RELOCATION = "relocation"
    MULTIMODAL = "multimodal"
    ROUTING = "routing"


class AlgorithmStatus(str, Enum):
    """Algorithm execution status."""
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


# =============================================================================
# Base Input/Output Schemas
# =============================================================================

class AlgorithmInput(BaseModel):
    """
    Base input schema for all algorithms.

    Contains common fields used by all algorithm types.
    Specific algorithm types extend this with additional fields.
    """

    # Time context
    timestamp: datetime = Field(default_factory=datetime.now, description="Input creation time")
    region: str = Field(default="unknown", description="Geographic region name")
    time_window: Tuple[int, int] = Field(
        default=(0, 1440),
        description="Time window (start_min, end_min) from midnight"
    )

    # Spatial data
    requests: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of passenger/trip requests"
    )
    vehicles: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of available vehicles"
    )

    # Cost/distance matrix (optional, can be computed)
    cost_matrix: Optional[List[List[float]]] = Field(
        default=None,
        description="Pre-computed cost matrix (n_requests x n_vehicles)"
    )

    # Constraints and configuration
    constraints: Dict[str, Any] = Field(
        default_factory=dict,
        description="Algorithm constraints and parameters"
    )

    # Demand forecasting (for relocation)
    demand_forecast: Optional[List[List[float]]] = Field(
        default=None,
        description="Demand forecast matrix (n_zones x n_timesteps)"
    )

    # Zone definitions (for spatial algorithms)
    zone_definitions: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Zone geometry and metadata"
    )

    class Config:
        """Pydantic configuration."""
        json_schema_extra = {
            "example": {
                "timestamp": "2024-04-18T18:00:00",
                "region": "Seongnam, South Korea",
                "time_window": [1080, 1440],
                "requests": [
                    {
                        "id": 1,
                        "origin_lat": 37.42,
                        "origin_lon": 127.12,
                        "destination_lat": 37.45,
                        "destination_lon": 127.15,
                        "request_time": 1080
                    }
                ],
                "vehicles": [
                    {
                        "id": 1,
                        "lat": 37.43,
                        "lon": 127.13,
                        "status": "idle",
                        "capacity": 4
                    }
                ],
                "constraints": {
                    "max_pickup_time": 600
                }
            }
        }


class AlgorithmOutput(BaseModel):
    """
    Base output schema for all algorithms.

    Contains common result fields. Specific algorithm types extend
    this with type-specific result fields.
    """

    # Algorithm identification
    algorithm_name: str = Field(description="Name of the algorithm that produced this output")
    algorithm_version: str = Field(default="1.0.0", description="Algorithm version")

    # Execution info
    execution_time_ms: float = Field(description="Execution time in milliseconds")
    status: AlgorithmStatus = Field(description="Execution status")

    # Performance metrics
    metrics: Dict[str, Any] = Field(
        default_factory=dict,
        description="Algorithm-specific performance metrics"
    )

    # Metadata
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata (debug info, warnings, etc.)"
    )

    class Config:
        """Pydantic configuration."""
        use_enum_values = True


# =============================================================================
# Dispatch Algorithm Schemas
# =============================================================================

class DispatchInput(AlgorithmInput):
    """
    Input schema for dispatch algorithms.

    Extends AlgorithmInput with dispatch-specific parameters.
    """

    dispatch_mode: str = Field(
        default="minimize_wait_time",
        description="Optimization objective: minimize_wait_time, minimize_distance, maximize_throughput"
    )
    max_pickup_time: int = Field(
        default=600,
        description="Maximum pickup time in seconds"
    )
    allow_reassignment: bool = Field(
        default=False,
        description="Allow reassigning already-assigned requests"
    )
    batch_size: Optional[int] = Field(
        default=None,
        description="Process requests in batches (None = all at once)"
    )


class Assignment(BaseModel):
    """Single vehicle-to-request assignment."""
    request_id: int = Field(description="Request identifier")
    vehicle_id: int = Field(description="Assigned vehicle identifier")
    pickup_eta: float = Field(default=0, description="Estimated pickup time (seconds)")
    dropoff_eta: Optional[float] = Field(default=None, description="Estimated dropoff time")
    cost: Optional[float] = Field(default=None, description="Assignment cost")


class DispatchOutput(AlgorithmOutput):
    """
    Output schema for dispatch algorithms.

    Contains vehicle assignments and dispatch-specific metrics.
    """

    # Core results
    assignments: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of request-to-vehicle assignments"
    )
    unassigned_requests: List[int] = Field(
        default_factory=list,
        description="List of request IDs that could not be assigned"
    )

    # Performance metrics
    avg_pickup_time: float = Field(default=0, description="Average pickup time (seconds)")
    total_distance: float = Field(default=0, description="Total distance traveled")
    utilization_rate: float = Field(
        default=0,
        ge=0,
        le=1,
        description="Fleet utilization rate (0-1)"
    )

    class Config:
        """Pydantic configuration."""
        json_schema_extra = {
            "example": {
                "algorithm_name": "ORToolsDispatcher",
                "algorithm_version": "1.0.0",
                "execution_time_ms": 45.2,
                "status": "success",
                "assignments": [
                    {"request_id": 1, "vehicle_id": 5, "pickup_eta": 180},
                    {"request_id": 2, "vehicle_id": 3, "pickup_eta": 240}
                ],
                "unassigned_requests": [],
                "avg_pickup_time": 210.0,
                "total_distance": 5.4,
                "utilization_rate": 0.75,
                "metrics": {
                    "total_requests": 2,
                    "assigned_requests": 2
                }
            }
        }


# =============================================================================
# Relocation Algorithm Schemas
# =============================================================================

class RelocationInput(AlgorithmInput):
    """
    Input schema for relocation algorithms.

    Extends AlgorithmInput with relocation-specific parameters.
    """

    forecast_horizon: int = Field(
        default=30,
        description="Demand forecast horizon in minutes"
    )
    min_idle_time: int = Field(
        default=300,
        description="Minimum idle time (seconds) before relocation"
    )
    max_relocation_distance: float = Field(
        default=5.0,
        description="Maximum relocation distance in kilometers"
    )
    balance_factor: float = Field(
        default=0.5,
        ge=0,
        le=1,
        description="Balance factor: 0=demand-driven, 1=uniform distribution"
    )


class Relocation(BaseModel):
    """Single vehicle relocation command."""
    vehicle_id: int = Field(description="Vehicle identifier")
    target_lat: float = Field(description="Target latitude")
    target_lon: float = Field(description="Target longitude")
    zone_id: Optional[str] = Field(default=None, description="Target zone identifier")
    priority: Optional[int] = Field(default=1, description="Relocation priority (1=highest)")


class RelocationOutput(AlgorithmOutput):
    """
    Output schema for relocation algorithms.

    Contains vehicle relocation commands and expected improvements.
    """

    # Core results
    relocations: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of vehicle relocation commands"
    )

    # Expected impact
    expected_improvement: float = Field(
        default=0,
        description="Expected improvement in service quality (%)"
    )
    demand_coverage_before: Optional[float] = Field(
        default=None,
        description="Demand coverage before relocation (%)"
    )
    demand_coverage_after: Optional[float] = Field(
        default=None,
        description="Expected demand coverage after relocation (%)"
    )

    class Config:
        """Pydantic configuration."""
        json_schema_extra = {
            "example": {
                "algorithm_name": "DemandBasedRelocator",
                "algorithm_version": "1.0.0",
                "execution_time_ms": 120.5,
                "status": "success",
                "relocations": [
                    {"vehicle_id": 5, "target_lat": 37.42, "target_lon": 127.13, "zone_id": "zone_A"},
                    {"vehicle_id": 8, "target_lat": 37.45, "target_lon": 127.15, "zone_id": "zone_B"}
                ],
                "expected_improvement": 12.5,
                "metrics": {
                    "total_idle": 10,
                    "relocated": 2
                }
            }
        }


# =============================================================================
# Multimodal Algorithm Schemas
# =============================================================================

class MultimodalInput(AlgorithmInput):
    """
    Input schema for multimodal trip planning algorithms.

    Extends AlgorithmInput with multimodal-specific parameters.
    """

    available_modes: List[str] = Field(
        default_factory=lambda: ["taxi"],
        description="List of available transport modes"
    )
    transfer_penalty: float = Field(
        default=5.0,
        description="Transfer penalty in minutes"
    )
    mode_preferences: Dict[str, float] = Field(
        default_factory=dict,
        description="Mode preference weights (higher = preferred)"
    )
    max_walking_distance: float = Field(
        default=0.5,
        description="Maximum walking distance in kilometers"
    )
    max_transfers: int = Field(
        default=3,
        description="Maximum number of transfers"
    )


class TripSegment(BaseModel):
    """Single segment of a multimodal trip."""
    mode: str = Field(description="Transport mode for this segment")
    origin_lat: float = Field(description="Segment origin latitude")
    origin_lon: float = Field(description="Segment origin longitude")
    destination_lat: float = Field(description="Segment destination latitude")
    destination_lon: float = Field(description="Segment destination longitude")
    duration: float = Field(description="Segment duration in minutes")
    distance: Optional[float] = Field(default=None, description="Segment distance in km")
    cost: Optional[float] = Field(default=None, description="Segment cost")
    departure_time: Optional[int] = Field(default=None, description="Departure time (minutes)")
    arrival_time: Optional[int] = Field(default=None, description="Arrival time (minutes)")
    route_id: Optional[str] = Field(default=None, description="Route/line identifier")
    instructions: Optional[str] = Field(default=None, description="Human-readable instructions")


class MultimodalOutput(AlgorithmOutput):
    """
    Output schema for multimodal trip planning algorithms.

    Contains the complete trip route with all segments.
    """

    # Core results
    route: Dict[str, Any] = Field(
        default_factory=dict,
        description="Complete route information"
    )
    segments: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of trip segments"
    )

    # Summary metrics
    total_time: float = Field(default=0, description="Total trip time in minutes")
    total_cost: float = Field(default=0, description="Total trip cost")
    total_distance: Optional[float] = Field(default=None, description="Total distance in km")
    transfers: Optional[int] = Field(default=None, description="Number of transfers")
    walking_distance: Optional[float] = Field(default=None, description="Total walking distance in km")

    class Config:
        """Pydantic configuration."""
        json_schema_extra = {
            "example": {
                "algorithm_name": "MultimodalPlanner",
                "algorithm_version": "1.0.0",
                "execution_time_ms": 85.3,
                "status": "success",
                "segments": [
                    {
                        "mode": "taxi",
                        "origin_lat": 37.42,
                        "origin_lon": 127.12,
                        "destination_lat": 37.43,
                        "destination_lon": 127.13,
                        "duration": 8.5,
                        "instructions": "Take taxi to Bundang Station"
                    },
                    {
                        "mode": "subway",
                        "origin_lat": 37.43,
                        "origin_lon": 127.13,
                        "destination_lat": 37.50,
                        "destination_lon": 127.02,
                        "duration": 25.0,
                        "route_id": "line_bundang",
                        "instructions": "Take Bundang Line to Gangnam"
                    }
                ],
                "total_time": 33.5,
                "total_cost": 3500,
                "transfers": 1,
                "metrics": {
                    "modes_used": 2
                }
            }
        }


# =============================================================================
# Experiment/Comparison Schemas
# =============================================================================

class ExperimentConfig(BaseModel):
    """Configuration for running algorithm experiments."""
    name: str = Field(description="Experiment name")
    description: Optional[str] = Field(default=None, description="Experiment description")
    algorithms: List[str] = Field(description="List of algorithm names to compare")
    scenarios: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of scenario configurations"
    )
    metrics_to_compare: List[str] = Field(
        default_factory=lambda: ["avg_pickup_time", "utilization_rate"],
        description="Metrics to compare across algorithms"
    )
    n_runs: int = Field(default=1, ge=1, description="Number of runs per scenario")


class ExperimentResult(BaseModel):
    """Results from an algorithm experiment."""
    experiment_name: str = Field(description="Experiment name")
    timestamp: datetime = Field(default_factory=datetime.now)
    algorithms: List[str] = Field(description="Algorithms tested")
    results: Dict[str, List[AlgorithmOutput]] = Field(
        default_factory=dict,
        description="Results per algorithm"
    )
    comparison: Dict[str, Dict[str, Any]] = Field(
        default_factory=dict,
        description="Comparison summary"
    )
    winner: Optional[str] = Field(default=None, description="Best performing algorithm")
    notes: Optional[str] = Field(default=None, description="Experiment notes")


# =============================================================================
# Algorithm Definition Schema (for code generation)
# =============================================================================

class AlgorithmDefinition(BaseModel):
    """
    Schema for defining algorithms (for LLM code generation).

    This is used to specify what algorithm to generate.
    """
    name: str = Field(description="Algorithm name")
    type: AlgorithmType = Field(description="Algorithm type")
    objective: str = Field(description="Optimization objective in natural language")
    constraints: List[str] = Field(
        default_factory=list,
        description="List of constraints in natural language"
    )
    hints: Optional[str] = Field(
        default=None,
        description="Implementation hints for the LLM"
    )
    base_class: Optional[str] = Field(
        default=None,
        description="Base class to extend (auto-detected from type if not specified)"
    )
