"""
Built-in Algorithms for DTUMOS Agentic AI System.

These are ready-to-use implementations of common algorithms:
- FIFODispatcher: First-In-First-Out dispatch
- NearestDispatcher: Nearest vehicle assignment
- ORToolsDispatcher: Google OR-Tools based optimal dispatch
- DemandBasedRelocator: Demand-based vehicle relocation
"""

from typing import List, Tuple, Dict, Any
import numpy as np
import pandas as pd

from dtumos.agentic.base_algorithms import (
    DispatchAlgorithm,
    RelocationAlgorithm,
    MultimodalAlgorithm,
    AlgorithmMetadata,
)


class FIFODispatcher(DispatchAlgorithm):
    """
    First-In-First-Out dispatch algorithm.

    Assigns requests to vehicles in order of request arrival time,
    with each request assigned to the nearest available vehicle.

    Simple but effective for low-demand scenarios.
    """

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._metadata = AlgorithmMetadata(
            name="FIFODispatcher",
            version="1.0.0",
            description="First-In-First-Out dispatch with nearest vehicle",
            tags=["simple", "fast", "baseline"],
            time_complexity="O(n*m)",
        )

    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, int]]:
        """Assign requests to nearest available vehicle in FIFO order."""
        assignments = []
        assigned_vehicles = set()
        max_pickup_time = constraints.get("max_pickup_time", float("inf"))

        # Sort requests by request time (FIFO)
        request_order = requests.sort_values(
            by=requests.columns[requests.columns.str.contains("time", case=False)].tolist()[0]
            if any(requests.columns.str.contains("time", case=False))
            else requests.index
        ).index.tolist()

        for req_idx in request_order:
            if req_idx >= cost_matrix.shape[0]:
                continue

            # Find nearest available vehicle
            costs = cost_matrix[req_idx, :]
            best_vehicle = None
            best_cost = float("inf")

            for veh_idx in range(len(vehicles)):
                if veh_idx in assigned_vehicles:
                    continue
                if costs[veh_idx] < best_cost and costs[veh_idx] <= max_pickup_time:
                    best_cost = costs[veh_idx]
                    best_vehicle = veh_idx

            if best_vehicle is not None:
                assignments.append((req_idx, best_vehicle))
                assigned_vehicles.add(best_vehicle)

        return assignments


class NearestDispatcher(DispatchAlgorithm):
    """
    Nearest vehicle dispatch algorithm.

    Globally optimizes by sorting all request-vehicle pairs by cost
    and greedily assigning the best pairs first.

    Better than FIFO for high-demand scenarios.
    """

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._metadata = AlgorithmMetadata(
            name="NearestDispatcher",
            version="1.0.0",
            description="Global nearest-first greedy dispatch",
            tags=["greedy", "fast"],
            time_complexity="O(n*m*log(n*m))",
        )

    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, int]]:
        """Assign requests globally by nearest distance."""
        assignments = []
        assigned_requests = set()
        assigned_vehicles = set()
        max_pickup_time = constraints.get("max_pickup_time", float("inf"))

        # Create sorted list of all (cost, request, vehicle) tuples
        n_requests, n_vehicles = cost_matrix.shape
        pairs = []
        for i in range(n_requests):
            for j in range(n_vehicles):
                if cost_matrix[i, j] <= max_pickup_time:
                    pairs.append((cost_matrix[i, j], i, j))

        # Sort by cost (ascending)
        pairs.sort(key=lambda x: x[0])

        # Greedy assignment
        for cost, req_idx, veh_idx in pairs:
            if req_idx in assigned_requests or veh_idx in assigned_vehicles:
                continue
            assignments.append((req_idx, veh_idx))
            assigned_requests.add(req_idx)
            assigned_vehicles.add(veh_idx)

        return assignments


class ORToolsDispatcher(DispatchAlgorithm):
    """
    Google OR-Tools based optimal dispatch algorithm.

    Uses linear assignment solver for globally optimal matching.
    Minimizes total assignment cost across all request-vehicle pairs.

    Best for scenarios where optimal matching is critical.
    """

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._metadata = AlgorithmMetadata(
            name="ORToolsDispatcher",
            version="1.0.0",
            description="Optimal dispatch using Google OR-Tools",
            tags=["optimal", "ortools", "linear-assignment"],
            time_complexity="O(n^3)",
        )

    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, int]]:
        """Compute optimal assignment using OR-Tools."""
        try:
            from ortools.linear_solver import pywraplp
        except ImportError:
            # Fallback to nearest if OR-Tools not available
            return NearestDispatcher(self.config).dispatch(
                requests, vehicles, cost_matrix, constraints
            )

        n_requests, n_vehicles = cost_matrix.shape
        max_pickup_time = constraints.get("max_pickup_time", float("inf"))

        # Create solver
        solver = pywraplp.Solver.CreateSolver("SCIP")
        if not solver:
            return NearestDispatcher(self.config).dispatch(
                requests, vehicles, cost_matrix, constraints
            )

        # Decision variables: x[i][j] = 1 if request i assigned to vehicle j
        x = {}
        for i in range(n_requests):
            for j in range(n_vehicles):
                if cost_matrix[i, j] <= max_pickup_time:
                    x[i, j] = solver.IntVar(0, 1, f"x[{i},{j}]")

        # Constraint: Each request assigned to at most one vehicle
        for i in range(n_requests):
            solver.Add(
                sum(x[i, j] for j in range(n_vehicles) if (i, j) in x) <= 1
            )

        # Constraint: Each vehicle assigned to at most one request
        for j in range(n_vehicles):
            solver.Add(
                sum(x[i, j] for i in range(n_requests) if (i, j) in x) <= 1
            )

        # Objective: Minimize total cost
        objective = solver.Objective()
        for (i, j), var in x.items():
            objective.SetCoefficient(var, cost_matrix[i, j])
        objective.SetMinimization()

        # Solve
        status = solver.Solve()

        if status not in [pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE]:
            return NearestDispatcher(self.config).dispatch(
                requests, vehicles, cost_matrix, constraints
            )

        # Extract solution
        assignments = []
        for (i, j), var in x.items():
            if var.solution_value() > 0.5:
                assignments.append((i, j))

        return assignments


class DemandBasedRelocator(RelocationAlgorithm):
    """
    Demand-based vehicle relocation algorithm.

    Relocates idle vehicles to zones with predicted high demand
    and low vehicle coverage.

    Balances between demand-driven and uniform distribution
    based on the balance_factor parameter.
    """

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._metadata = AlgorithmMetadata(
            name="DemandBasedRelocator",
            version="1.0.0",
            description="Demand-based idle vehicle relocation",
            tags=["demand", "relocation"],
            time_complexity="O(n*z)",
        )

    def relocate(
        self,
        idle_vehicles: pd.DataFrame,
        demand_forecast: np.ndarray,
        zone_info: Dict[str, Any],
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, Tuple[float, float]]]:
        """Relocate vehicles to high-demand zones."""
        relocations = []

        if idle_vehicles.empty or demand_forecast.size == 0:
            return relocations

        min_idle_time = constraints.get("min_idle_time", 300)
        max_distance = constraints.get("max_relocation_distance", 5.0)
        balance_factor = constraints.get("balance_factor", 0.5)

        # Get zone centroids
        centroids = zone_info.get("centroids", [])
        if not centroids:
            return relocations

        n_zones = len(centroids)

        # Calculate zone scores (demand / current_coverage)
        # Sum forecast over time horizon
        zone_demand = demand_forecast.sum(axis=1) if demand_forecast.ndim > 1 else demand_forecast

        # Count vehicles per zone (simplified - based on nearest centroid)
        zone_vehicle_count = np.zeros(n_zones)
        for _, veh in idle_vehicles.iterrows():
            veh_loc = (veh.get("lat", 0), veh.get("lon", 0))
            distances = [
                self._haversine(veh_loc, centroid)
                for centroid in centroids
            ]
            nearest_zone = np.argmin(distances)
            zone_vehicle_count[nearest_zone] += 1

        # Calculate relocation scores
        # Higher score = more need for vehicles
        zone_scores = zone_demand / (zone_vehicle_count + 1)

        # Apply balance factor
        uniform_score = 1.0 / n_zones
        zone_scores = (1 - balance_factor) * zone_scores + balance_factor * uniform_score

        # Normalize
        zone_scores = zone_scores / (zone_scores.sum() + 1e-6)

        # Assign vehicles to zones based on scores
        for idx, (_, veh) in enumerate(idle_vehicles.iterrows()):
            # Check idle time
            idle_time = veh.get("idle_time", 0)
            if idle_time < min_idle_time:
                continue

            veh_loc = (veh.get("lat", 0), veh.get("lon", 0))

            # Find best zone (highest score within max_distance)
            best_zone = None
            best_score = -1

            for zone_idx, centroid in enumerate(centroids):
                distance = self._haversine(veh_loc, centroid)
                if distance <= max_distance and zone_scores[zone_idx] > best_score:
                    best_score = zone_scores[zone_idx]
                    best_zone = zone_idx

            if best_zone is not None:
                target = centroids[best_zone]
                relocations.append((idx, target))
                # Update zone vehicle count
                zone_vehicle_count[best_zone] += 1
                # Recalculate score for this zone
                zone_scores[best_zone] = zone_demand[best_zone] / (zone_vehicle_count[best_zone] + 1)

        return relocations

    @staticmethod
    def _haversine(loc1: Tuple[float, float], loc2: Tuple[float, float]) -> float:
        """Calculate haversine distance in km."""
        R = 6371  # Earth radius in km
        lat1, lon1 = np.radians(loc1)
        lat2, lon2 = np.radians(loc2)

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
        return 2 * R * np.arcsin(np.sqrt(a))


class SimpleMultimodalPlanner(MultimodalAlgorithm):
    """
    Simple multimodal trip planner.

    Plans trips using available modes, preferring direct taxi
    for short trips and multimodal for longer trips.
    """

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._metadata = AlgorithmMetadata(
            name="SimpleMultimodalPlanner",
            version="1.0.0",
            description="Simple multimodal trip planning",
            tags=["multimodal", "simple"],
            time_complexity="O(m)",
        )

    def route(
        self,
        request: Dict[str, Any],
        available_modes: List[str],
        mode_schedules: Dict[str, Any],
        constraints: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Plan a simple multimodal route."""
        origin = (
            request.get("origin_lat", request.get("ride_lat", 0)),
            request.get("origin_lon", request.get("ride_lon", 0)),
        )
        destination = (
            request.get("destination_lat", request.get("alight_lat", 0)),
            request.get("destination_lon", request.get("alight_lon", 0)),
        )

        # Calculate direct distance
        distance = self._haversine(origin, destination)

        # For short trips, use taxi only
        if distance < 3.0 or available_modes == ["taxi"]:
            return {
                "segments": [{
                    "mode": "taxi",
                    "origin_lat": origin[0],
                    "origin_lon": origin[1],
                    "destination_lat": destination[0],
                    "destination_lon": destination[1],
                    "duration": distance * 3,  # ~3 min per km
                    "distance": distance,
                }],
                "total_time": distance * 3,
                "total_cost": distance * 1000,  # ~1000 won per km
                "transfers": 0,
            }

        # For longer trips, use taxi + subway if available
        if "subway" in available_modes:
            # Simplified: assume midpoint has subway station
            midpoint = (
                (origin[0] + destination[0]) / 2,
                (origin[1] + destination[1]) / 2,
            )

            first_leg = self._haversine(origin, midpoint)
            second_leg = self._haversine(midpoint, destination)

            return {
                "segments": [
                    {
                        "mode": "taxi",
                        "origin_lat": origin[0],
                        "origin_lon": origin[1],
                        "destination_lat": midpoint[0],
                        "destination_lon": midpoint[1],
                        "duration": first_leg * 3,
                        "distance": first_leg,
                    },
                    {
                        "mode": "subway",
                        "origin_lat": midpoint[0],
                        "origin_lon": midpoint[1],
                        "destination_lat": midpoint[0],
                        "destination_lon": midpoint[1],
                        "duration": distance * 2,  # ~2 min per km for subway
                        "distance": distance,
                    },
                    {
                        "mode": "taxi",
                        "origin_lat": midpoint[0],
                        "origin_lon": midpoint[1],
                        "destination_lat": destination[0],
                        "destination_lon": destination[1],
                        "duration": second_leg * 3,
                        "distance": second_leg,
                    },
                ],
                "total_time": first_leg * 3 + distance * 2 + second_leg * 3 + 10,  # +10 for transfers
                "total_cost": (first_leg + second_leg) * 1000 + 1500,  # subway fare
                "transfers": 2,
            }

        # Default: taxi only
        return {
            "segments": [{
                "mode": "taxi",
                "origin_lat": origin[0],
                "origin_lon": origin[1],
                "destination_lat": destination[0],
                "destination_lon": destination[1],
                "duration": distance * 3,
                "distance": distance,
            }],
            "total_time": distance * 3,
            "total_cost": distance * 1000,
            "transfers": 0,
        }

    @staticmethod
    def _haversine(loc1: Tuple[float, float], loc2: Tuple[float, float]) -> float:
        """Calculate haversine distance in km."""
        R = 6371
        lat1, lon1 = np.radians(loc1)
        lat2, lon2 = np.radians(loc2)

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
        return 2 * R * np.arcsin(np.sqrt(a))
