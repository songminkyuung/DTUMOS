"""
Base Algorithm Classes for DTUMOS Agentic AI System.

These abstract classes define the interfaces for all algorithm types:
- DispatchAlgorithm: Vehicle-to-request matching
- RelocationAlgorithm: Idle vehicle repositioning
- MultimodalAlgorithm: Multi-mode trip planning

All algorithms must implement the `run()` method and can optionally
override validation and cost computation methods.
"""

from abc import ABC, abstractmethod
from typing import List, Tuple, Dict, Any, Optional, TYPE_CHECKING
from dataclasses import dataclass, field
import pandas as pd
import numpy as np

if TYPE_CHECKING:
    from dtumos.agentic.schemas import AlgorithmInput, AlgorithmOutput


@dataclass
class AlgorithmMetadata:
    """Metadata for algorithm registration and discovery."""
    name: str
    version: str
    description: str
    author: str = "unknown"
    tags: List[str] = field(default_factory=list)

    # Performance hints
    time_complexity: str = "unknown"  # e.g., "O(n*m)", "O(n^2)"
    supports_batch: bool = True
    requires_cost_matrix: bool = True


class BaseAlgorithm(ABC):
    """
    Abstract base class for all DTUMOS algorithms.

    All algorithms share a common interface:
    - run(input_data) -> output_data
    - validate_input(input_data) -> bool
    - get_metadata() -> AlgorithmMetadata

    Subclasses must define:
    - algorithm_type: str ("dispatch", "relocation", "multimodal")
    - run(): Main algorithm logic
    """

    algorithm_type: str  # "dispatch", "relocation", "multimodal"

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize algorithm with optional configuration.

        Args:
            config: Algorithm-specific configuration parameters
        """
        self.config = config or {}
        self._metadata: Optional[AlgorithmMetadata] = None

    @abstractmethod
    def run(self, input_data: "AlgorithmInput") -> "AlgorithmOutput":
        """
        Execute the algorithm.

        Args:
            input_data: Validated input data conforming to algorithm schema

        Returns:
            Output data conforming to algorithm schema
        """
        pass

    def validate_input(self, input_data: "AlgorithmInput") -> Tuple[bool, str]:
        """
        Validate input data before algorithm execution.

        Args:
            input_data: Input data to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Default implementation - subclasses can override
        if input_data is None:
            return False, "Input data is None"
        return True, ""

    def get_metadata(self) -> AlgorithmMetadata:
        """Get algorithm metadata for registry."""
        if self._metadata is None:
            self._metadata = AlgorithmMetadata(
                name=self.__class__.__name__,
                version="1.0.0",
                description=self.__doc__ or "No description",
            )
        return self._metadata

    def set_metadata(self, metadata: AlgorithmMetadata):
        """Set algorithm metadata."""
        self._metadata = metadata


class DispatchAlgorithm(BaseAlgorithm):
    """
    Base class for dispatch (vehicle assignment) algorithms.

    Dispatch algorithms match pending passenger requests to available
    vehicles based on cost optimization (distance, time, etc.).

    Required method:
        dispatch(requests, vehicles, cost_matrix, constraints) -> assignments

    The `run()` method wraps `dispatch()` with I/O schema handling.

    Example:
        class MyDispatcher(DispatchAlgorithm):
            def dispatch(self, requests, vehicles, cost_matrix, constraints):
                assignments = []
                for i, req in requests.iterrows():
                    # Simple nearest vehicle assignment
                    costs = cost_matrix[i, :]
                    best_vehicle = np.argmin(costs)
                    assignments.append((i, best_vehicle))
                return assignments
    """

    algorithm_type = "dispatch"

    @abstractmethod
    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, int]]:
        """
        Compute vehicle-to-request assignments.

        Args:
            requests: DataFrame with columns [id, origin_lat, origin_lon,
                      destination_lat, destination_lon, request_time, ...]
            vehicles: DataFrame with columns [id, lat, lon, status, capacity, ...]
            cost_matrix: 2D array of shape (n_requests, n_vehicles) with
                        assignment costs (lower is better)
            constraints: Dict with constraint parameters like:
                        - max_pickup_time: int (seconds)
                        - max_detour_ratio: float
                        - capacity_limit: int

        Returns:
            List of (request_index, vehicle_index) tuples representing assignments.
            Unassigned requests are not included.
        """
        pass

    def compute_cost(
        self,
        vehicle_location: Tuple[float, float],
        request_origin: Tuple[float, float],
        method: str = "euclidean",
    ) -> float:
        """
        Compute cost of assigning a vehicle to a request.

        Args:
            vehicle_location: (lat, lon) of vehicle
            request_origin: (lat, lon) of pickup point
            method: Cost computation method ("euclidean", "manhattan", "haversine")

        Returns:
            Cost value (lower is better)
        """
        lat1, lon1 = vehicle_location
        lat2, lon2 = request_origin

        if method == "euclidean":
            # Simple Euclidean distance (for testing)
            return np.sqrt((lat2 - lat1) ** 2 + (lon2 - lon1) ** 2)
        elif method == "manhattan":
            return abs(lat2 - lat1) + abs(lon2 - lon1)
        elif method == "haversine":
            # Haversine formula for great-circle distance
            R = 6371  # Earth radius in km
            dlat = np.radians(lat2 - lat1)
            dlon = np.radians(lon2 - lon1)
            a = np.sin(dlat/2)**2 + np.cos(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.sin(dlon/2)**2
            return 2 * R * np.arcsin(np.sqrt(a))
        else:
            raise ValueError(f"Unknown cost method: {method}")

    def run(self, input_data: "AlgorithmInput") -> "AlgorithmOutput":
        """Execute dispatch algorithm with schema validation."""
        from dtumos.agentic.schemas import DispatchInput, DispatchOutput
        import time

        start_time = time.time()

        # Validate input
        is_valid, error = self.validate_input(input_data)
        if not is_valid:
            return DispatchOutput(
                algorithm_name=self.__class__.__name__,
                algorithm_version=self.get_metadata().version,
                execution_time_ms=0,
                status="failed",
                metrics={"error": error},
                assignments=[],
                unassigned_requests=[],
                avg_pickup_time=0,
                total_distance=0,
                utilization_rate=0,
            )

        # Convert input to DataFrames
        requests_df = pd.DataFrame(input_data.requests)
        vehicles_df = pd.DataFrame(input_data.vehicles)

        # Get cost matrix
        if input_data.cost_matrix is not None:
            cost_matrix = np.array(input_data.cost_matrix)
        else:
            # Compute simple cost matrix if not provided
            cost_matrix = self._compute_default_cost_matrix(requests_df, vehicles_df)

        # Run dispatch
        assignments = self.dispatch(
            requests=requests_df,
            vehicles=vehicles_df,
            cost_matrix=cost_matrix,
            constraints=input_data.constraints,
        )

        execution_time = (time.time() - start_time) * 1000

        # Identify unassigned requests
        assigned_requests = {a[0] for a in assignments}
        unassigned = [i for i in range(len(requests_df)) if i not in assigned_requests]

        # Format assignments
        assignment_dicts = [
            {
                "request_id": int(requests_df.iloc[req_idx].get("id", req_idx)),
                "vehicle_id": int(vehicles_df.iloc[veh_idx].get("id", veh_idx)),
                "pickup_eta": cost_matrix[req_idx, veh_idx] if cost_matrix is not None else 0,
            }
            for req_idx, veh_idx in assignments
        ]

        return DispatchOutput(
            algorithm_name=self.__class__.__name__,
            algorithm_version=self.get_metadata().version,
            execution_time_ms=execution_time,
            status="success",
            metrics={
                "total_requests": len(requests_df),
                "assigned_requests": len(assignments),
                "unassigned_requests": len(unassigned),
            },
            assignments=assignment_dicts,
            unassigned_requests=unassigned,
            avg_pickup_time=np.mean([a["pickup_eta"] for a in assignment_dicts]) if assignment_dicts else 0,
            total_distance=sum(a["pickup_eta"] for a in assignment_dicts),
            utilization_rate=len(assignments) / max(len(vehicles_df), 1),
        )

    def _compute_default_cost_matrix(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame
    ) -> np.ndarray:
        """Compute default Euclidean cost matrix."""
        n_requests = len(requests)
        n_vehicles = len(vehicles)
        cost_matrix = np.zeros((n_requests, n_vehicles))

        for i, (_, req) in enumerate(requests.iterrows()):
            req_loc = (req.get("origin_lat", req.get("ride_lat", 0)),
                       req.get("origin_lon", req.get("ride_lon", 0)))
            for j, (_, veh) in enumerate(vehicles.iterrows()):
                veh_loc = (veh.get("lat", veh.get("vehicle_lat", 0)),
                           veh.get("lon", veh.get("vehicle_lon", 0)))
                cost_matrix[i, j] = self.compute_cost(veh_loc, req_loc)

        return cost_matrix


class RelocationAlgorithm(BaseAlgorithm):
    """
    Base class for vehicle relocation (repositioning) algorithms.

    Relocation algorithms move idle vehicles to areas with predicted
    high demand to reduce pickup times and improve service quality.

    Required method:
        relocate(idle_vehicles, demand_forecast, zone_info, constraints)
            -> relocations

    Example:
        class MyRelocator(RelocationAlgorithm):
            def relocate(self, idle_vehicles, demand_forecast, zone_info, constraints):
                relocations = []
                for i, veh in idle_vehicles.iterrows():
                    # Find zone with highest predicted demand
                    best_zone = np.argmax(demand_forecast[:, 0])
                    target = zone_info["centroids"][best_zone]
                    relocations.append((i, target))
                return relocations
    """

    algorithm_type = "relocation"

    @abstractmethod
    def relocate(
        self,
        idle_vehicles: pd.DataFrame,
        demand_forecast: np.ndarray,
        zone_info: Dict[str, Any],
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, Tuple[float, float]]]:
        """
        Compute vehicle relocation targets.

        Args:
            idle_vehicles: DataFrame with columns [id, lat, lon, idle_time, ...]
            demand_forecast: 2D array of shape (n_zones, n_time_steps) with
                           predicted demand per zone per time step
            zone_info: Dict with zone information:
                      - centroids: List[(lat, lon)] of zone centers
                      - boundaries: List[geometry] of zone polygons
                      - names: List[str] of zone names
            constraints: Dict with constraint parameters:
                        - min_idle_time: int (seconds before relocation)
                        - max_relocation_distance: float (km)
                        - balance_factor: float (0-1, prefer balanced distribution)

        Returns:
            List of (vehicle_index, (target_lat, target_lon)) tuples
        """
        pass

    def predict_demand(
        self,
        historical_data: pd.DataFrame,
        current_time: int,
        horizon: int = 30,
    ) -> np.ndarray:
        """
        Simple demand prediction based on historical data.

        Args:
            historical_data: DataFrame with [zone_id, time, demand] columns
            current_time: Current time in minutes
            horizon: Prediction horizon in minutes

        Returns:
            2D array of shape (n_zones, horizon) with predicted demand
        """
        # Default implementation: use historical average
        # Subclasses can override with ML models
        if historical_data.empty:
            return np.zeros((1, horizon))

        zones = historical_data["zone_id"].unique()
        n_zones = len(zones)

        forecast = np.zeros((n_zones, horizon))
        for i, zone in enumerate(zones):
            zone_data = historical_data[historical_data["zone_id"] == zone]
            avg_demand = zone_data["demand"].mean()
            forecast[i, :] = avg_demand

        return forecast

    def run(self, input_data: "AlgorithmInput") -> "AlgorithmOutput":
        """Execute relocation algorithm with schema validation."""
        from dtumos.agentic.schemas import RelocationInput, RelocationOutput
        import time

        start_time = time.time()

        # Validate input
        is_valid, error = self.validate_input(input_data)
        if not is_valid:
            return RelocationOutput(
                algorithm_name=self.__class__.__name__,
                algorithm_version=self.get_metadata().version,
                execution_time_ms=0,
                status="failed",
                metrics={"error": error},
                relocations=[],
                expected_improvement=0,
            )

        # Convert input
        idle_vehicles = pd.DataFrame(input_data.vehicles)
        demand_forecast = np.array(input_data.demand_forecast) if input_data.demand_forecast else np.zeros((1, 30))
        zone_info = input_data.zone_definitions or {}

        # Run relocation
        relocations = self.relocate(
            idle_vehicles=idle_vehicles,
            demand_forecast=demand_forecast,
            zone_info=zone_info,
            constraints=input_data.constraints,
        )

        execution_time = (time.time() - start_time) * 1000

        # Format relocations
        relocation_dicts = [
            {
                "vehicle_id": int(idle_vehicles.iloc[veh_idx].get("id", veh_idx)),
                "target_lat": target[0],
                "target_lon": target[1],
            }
            for veh_idx, target in relocations
        ]

        return RelocationOutput(
            algorithm_name=self.__class__.__name__,
            algorithm_version=self.get_metadata().version,
            execution_time_ms=execution_time,
            status="success",
            metrics={
                "total_idle": len(idle_vehicles),
                "relocated": len(relocations),
            },
            relocations=relocation_dicts,
            expected_improvement=0.0,  # Subclasses should compute this
        )


class MultimodalAlgorithm(BaseAlgorithm):
    """
    Base class for multimodal trip planning algorithms.

    Multimodal algorithms find optimal routes combining multiple
    transportation modes (taxi, bus, subway, rideshare).

    Required method:
        route(request, available_modes, mode_schedules, constraints)
            -> multimodal_route

    Example:
        class MyPlanner(MultimodalAlgorithm):
            def route(self, request, available_modes, mode_schedules, constraints):
                segments = []
                # Plan trip using taxi + subway
                if "subway" in available_modes:
                    segments.append({"mode": "taxi", "to": "station_A"})
                    segments.append({"mode": "subway", "from": "station_A", "to": "station_B"})
                    segments.append({"mode": "taxi", "from": "station_B"})
                return {"segments": segments}
    """

    algorithm_type = "multimodal"

    @abstractmethod
    def route(
        self,
        request: Dict[str, Any],
        available_modes: List[str],
        mode_schedules: Dict[str, Any],
        constraints: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Plan a multimodal trip.

        Args:
            request: Dict with trip request info:
                    - origin: (lat, lon)
                    - destination: (lat, lon)
                    - departure_time: int (minutes from midnight)
                    - preferences: Dict (e.g., minimize_transfers, minimize_walking)
            available_modes: List of available mode names ["taxi", "bus", "subway"]
            mode_schedules: Dict with schedule information per mode:
                          - bus: {routes: [...], stops: [...], timetable: [...]}
                          - subway: {lines: [...], stations: [...], headways: [...]}
            constraints: Dict with constraint parameters:
                        - max_walking_distance: float (km)
                        - max_transfers: int
                        - transfer_penalty: float (minutes)

        Returns:
            Dict with multimodal route:
            - segments: List[Dict] with mode, origin, destination, duration per segment
            - total_time: float (minutes)
            - total_cost: float
            - transfers: int
        """
        pass

    def compute_transfer_cost(
        self,
        from_mode: str,
        to_mode: str,
        transfer_location: Tuple[float, float],
        base_penalty: float = 5.0,
    ) -> float:
        """
        Compute transfer cost between modes.

        Args:
            from_mode: Origin mode name
            to_mode: Destination mode name
            transfer_location: (lat, lon) of transfer point
            base_penalty: Base transfer time penalty in minutes

        Returns:
            Transfer cost in minutes
        """
        # Default: flat penalty + walking estimate
        mode_factors = {
            ("taxi", "subway"): 1.0,
            ("subway", "taxi"): 1.0,
            ("bus", "subway"): 1.2,
            ("subway", "bus"): 1.2,
            ("taxi", "bus"): 1.5,
            ("bus", "taxi"): 1.5,
        }
        factor = mode_factors.get((from_mode, to_mode), 1.0)
        return base_penalty * factor

    def run(self, input_data: "AlgorithmInput") -> "AlgorithmOutput":
        """Execute multimodal planning with schema validation."""
        from dtumos.agentic.schemas import MultimodalInput, MultimodalOutput
        import time

        start_time = time.time()

        # Validate input
        is_valid, error = self.validate_input(input_data)
        if not is_valid:
            return MultimodalOutput(
                algorithm_name=self.__class__.__name__,
                algorithm_version=self.get_metadata().version,
                execution_time_ms=0,
                status="failed",
                metrics={"error": error},
                route={},
                segments=[],
                total_time=0,
                total_cost=0,
            )

        # Prepare request
        if input_data.requests:
            request = input_data.requests[0]  # Single trip planning
        else:
            return MultimodalOutput(
                algorithm_name=self.__class__.__name__,
                algorithm_version=self.get_metadata().version,
                execution_time_ms=0,
                status="failed",
                metrics={"error": "No request provided"},
                route={},
                segments=[],
                total_time=0,
                total_cost=0,
            )

        # Get available modes
        available_modes = getattr(input_data, "available_modes", ["taxi"])
        mode_schedules = {}  # TODO: Load from input

        # Run routing
        route_result = self.route(
            request=request,
            available_modes=available_modes,
            mode_schedules=mode_schedules,
            constraints=input_data.constraints,
        )

        execution_time = (time.time() - start_time) * 1000

        return MultimodalOutput(
            algorithm_name=self.__class__.__name__,
            algorithm_version=self.get_metadata().version,
            execution_time_ms=execution_time,
            status="success",
            metrics={
                "modes_used": len(route_result.get("segments", [])),
                "transfers": route_result.get("transfers", 0),
            },
            route=route_result,
            segments=route_result.get("segments", []),
            total_time=route_result.get("total_time", 0),
            total_cost=route_result.get("total_cost", 0),
        )
