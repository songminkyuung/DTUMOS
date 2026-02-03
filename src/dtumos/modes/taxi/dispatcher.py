"""
Taxi dispatcher - matching passengers to vehicles.

Supports two algorithms:
- in_order: FIFO (First-In-First-Out) dispatch
- optimization: OR-Tools MIP solver for optimal matching
"""

from typing import List, Tuple, Dict, Any, Optional
from dataclasses import dataclass
import numpy as np
import pandas as pd

from dtumos.core.base import BaseDispatcher


@dataclass
class DispatchResult:
    """Result of a dispatch operation."""
    passenger_id: str
    vehicle_id: str
    pickup_distance: float
    pickup_duration: float
    trip_distance: float
    trip_duration: float
    route: List[Tuple[float, float]]
    timestamps: List[float]


class TaxiDispatcher(BaseDispatcher):
    """
    Taxi dispatch algorithm.

    Matches waiting passengers to available vehicles using
    either FIFO or optimization-based matching.
    """

    def __init__(self, mode: str = "in_order"):
        """
        Initialize dispatcher.

        Args:
            mode: "in_order" for FIFO, "optimization" for MIP solver
        """
        self.mode = mode

    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
    ) -> List[Tuple[int, int]]:
        """
        Compute optimal assignment of requests to vehicles.

        Args:
            requests: Passenger requests DataFrame
            vehicles: Available vehicles DataFrame
            cost_matrix: Cost/distance matrix [requests x vehicles]

        Returns:
            List of (request_index, vehicle_index) assignments
        """
        if len(requests) == 0 or len(vehicles) == 0:
            return []

        if self.mode == "in_order":
            return self._dispatch_fifo(requests, vehicles, cost_matrix)
        elif self.mode == "optimization":
            return self._dispatch_optimization(requests, vehicles, cost_matrix)
        else:
            raise ValueError(f"Unknown dispatch mode: {self.mode}")

    def _dispatch_fifo(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
    ) -> List[Tuple[int, int]]:
        """
        FIFO dispatch - assign nearest vehicle to each request in order.

        Simple greedy algorithm:
        1. For each request (in order of request time)
        2. Find the nearest available vehicle
        3. Assign and remove vehicle from pool
        """
        assignments = []
        available_vehicles = set(range(len(vehicles)))

        # Process one request at a time (FIFO)
        for req_idx in range(min(len(requests), len(vehicles))):
            if not available_vehicles:
                break

            # Find nearest available vehicle
            if cost_matrix.ndim == 1:
                # Single request case
                costs = cost_matrix
            else:
                costs = cost_matrix[req_idx]

            best_vehicle = None
            best_cost = float("inf")

            for veh_idx in available_vehicles:
                cost = costs[veh_idx] if len(costs) > veh_idx else float("inf")
                if cost < best_cost:
                    best_cost = cost
                    best_vehicle = veh_idx

            if best_vehicle is not None:
                assignments.append((req_idx, best_vehicle))
                available_vehicles.remove(best_vehicle)

        return assignments

    def _dispatch_optimization(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
    ) -> List[Tuple[int, int]]:
        """
        Optimization-based dispatch using OR-Tools MIP solver.

        Minimizes total pickup distance/time across all assignments.
        """
        try:
            from ortools.linear_solver import pywraplp
        except ImportError:
            # Fallback to FIFO if OR-Tools not available
            return self._dispatch_fifo(requests, vehicles, cost_matrix)

        n_requests = len(requests)
        n_vehicles = len(vehicles)

        # Create solver
        solver = pywraplp.Solver.CreateSolver("SCIP")
        if not solver:
            return self._dispatch_fifo(requests, vehicles, cost_matrix)

        # Decision variables: x[i][j] = 1 if request i assigned to vehicle j
        x = {}
        for i in range(n_requests):
            for j in range(n_vehicles):
                x[i, j] = solver.IntVar(0, 1, f"x_{i}_{j}")

        # Constraint: Each request assigned to at most one vehicle
        for i in range(n_requests):
            solver.Add(sum(x[i, j] for j in range(n_vehicles)) <= 1)

        # Constraint: Each vehicle serves at most one request
        for j in range(n_vehicles):
            solver.Add(sum(x[i, j] for i in range(n_requests)) <= 1)

        # Objective: Minimize total cost
        objective = solver.Objective()
        for i in range(n_requests):
            for j in range(n_vehicles):
                cost = cost_matrix[i][j] if cost_matrix.ndim == 2 else cost_matrix[j]
                objective.SetCoefficient(x[i, j], float(cost))
        objective.SetMinimization()

        # Solve
        status = solver.Solve()

        if status == pywraplp.Solver.OPTIMAL:
            assignments = []
            for i in range(n_requests):
                for j in range(n_vehicles):
                    if x[i, j].solution_value() > 0.5:
                        assignments.append((i, j))
            return assignments
        else:
            # Fallback to FIFO
            return self._dispatch_fifo(requests, vehicles, cost_matrix)

    def compute_cost(
        self,
        vehicle_location: Tuple[float, float],
        request_origin: Tuple[float, float],
    ) -> float:
        """
        Compute cost (distance) from vehicle to request pickup.

        Uses haversine distance by default.
        """
        from math import radians, cos, sin, asin, sqrt

        lat1, lon1 = vehicle_location
        lat2, lon2 = request_origin

        # Haversine formula
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * asin(sqrt(a))
        km = 6371 * c  # Earth radius in km

        return km
