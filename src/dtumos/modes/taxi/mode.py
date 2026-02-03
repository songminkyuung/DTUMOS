"""
Taxi transport mode implementation.

Single-passenger taxi service with dynamic OSRM routing.
"""

from typing import Tuple, Dict, Any, Optional
import pandas as pd
import numpy as np

from dtumos.core.base import BaseTransportMode
from dtumos.modes.taxi.dispatcher import TaxiDispatcher


class TaxiMode(BaseTransportMode):
    """
    Taxi transport mode.

    Features:
    - Single passenger per vehicle
    - Dynamic routing via OSRM
    - FIFO or optimization-based dispatch
    """

    mode_name = "taxi"
    route_type = "dynamic"

    def __init__(
        self,
        dispatch_mode: str = "in_order",
        matrix_mode: str = "haversine_distance",
    ):
        """
        Initialize taxi mode.

        Args:
            dispatch_mode: "in_order" (FIFO) or "optimization" (MIP)
            matrix_mode: "haversine_distance", "street_distance", or "ETA"
        """
        self.dispatch_mode = dispatch_mode
        self.matrix_mode = matrix_mode
        self.dispatcher = TaxiDispatcher(mode=dispatch_mode)

    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        time: int,
        config: Dict[str, Any],
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Dispatch taxis to serve passenger requests.

        This method wraps the legacy dispatch logic for compatibility.

        Args:
            requests: Pending passenger requests (requested_passenger)
            vehicles: Available vehicles (empty_vehicle)
            time: Current simulation time
            config: Simulation configuration

        Returns:
            Tuple of (remaining_requests, active_vehicles, remaining_empty_vehicles)
        """
        # Import legacy dispatch function
        try:
            from modules.dispatch.dispatch_flow import dispatch_main
            return dispatch_main(requests, pd.DataFrame(), vehicles, config, time)
        except ImportError:
            # Fallback to new implementation
            return self._dispatch_new(requests, vehicles, time, config)

    def _dispatch_new(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        time: int,
        config: Dict[str, Any],
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        New dispatch implementation (standalone, no legacy dependency).
        """
        if len(requests) == 0 or len(vehicles) == 0:
            return requests, pd.DataFrame(), vehicles

        # Compute cost matrix
        cost_matrix = self._compute_cost_matrix(requests, vehicles)

        # Get assignments
        assignments = self.dispatcher.dispatch(requests, vehicles, cost_matrix)

        if not assignments:
            return requests, pd.DataFrame(), vehicles

        # Process assignments
        assigned_req_indices = set()
        assigned_veh_indices = set()
        active_vehicles_list = []

        for req_idx, veh_idx in assignments:
            assigned_req_indices.add(req_idx)
            assigned_veh_indices.add(veh_idx)

            # Create active vehicle record
            req = requests.iloc[req_idx]
            veh = vehicles.iloc[veh_idx]

            active_record = veh.to_dict()
            active_record["P_ID"] = req.get("ID", req.name)
            active_record["P_ride_lat"] = req["ride_lat"]
            active_record["P_ride_lon"] = req["ride_lon"]
            active_record["P_alight_lat"] = req["alight_lat"]
            active_record["P_alight_lon"] = req["alight_lon"]
            active_record["P_request_time"] = req.get("ride_time", time)
            active_record["dispatch_time"] = time

            active_vehicles_list.append(active_record)

        # Split DataFrames
        remaining_requests = requests.drop(requests.index[list(assigned_req_indices)])
        remaining_vehicles = vehicles.drop(vehicles.index[list(assigned_veh_indices)])
        active_vehicles = pd.DataFrame(active_vehicles_list)

        return remaining_requests, active_vehicles, remaining_vehicles

    def _compute_cost_matrix(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
    ) -> np.ndarray:
        """Compute distance cost matrix between requests and vehicles."""
        # Extract coordinates
        req_coords = requests[["ride_lat", "ride_lon"]].values
        veh_coords = vehicles[["lat", "lon"]].values

        # Compute haversine distance matrix
        n_req = len(req_coords)
        n_veh = len(veh_coords)
        cost_matrix = np.zeros((n_req, n_veh))

        for i in range(n_req):
            for j in range(n_veh):
                cost_matrix[i, j] = self.dispatcher.compute_cost(
                    (veh_coords[j, 0], veh_coords[j, 1]),
                    (req_coords[i, 0], req_coords[i, 1]),
                )

        return cost_matrix

    def update(
        self,
        active_vehicles: pd.DataFrame,
        time: int,
        config: Dict[str, Any],
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Update taxi vehicle states.

        Handles:
        - Pickup completion (passenger boards)
        - Dropoff completion (passenger alights, taxi becomes empty)

        Args:
            active_vehicles: Currently active (occupied) taxis
            time: Current simulation time
            config: Simulation configuration

        Returns:
            Tuple of (still_active_vehicles, newly_empty_vehicles)
        """
        if len(active_vehicles) == 0:
            return active_vehicles, pd.DataFrame()

        # Import legacy update function
        try:
            from modules.engine.state_updater import update_vehicle
            # Legacy function has different signature, adapt here
            # This is a simplified version
            pass
        except ImportError:
            pass

        # Check for completed trips
        board_time = config.get("add_board_time", 0.2)
        alight_time = config.get("add_disembark_time", 0.2)

        completed_mask = active_vehicles["P_disembark_time"] <= time
        still_active = active_vehicles[~completed_mask].copy()
        newly_empty = active_vehicles[completed_mask].copy()

        # Update newly empty vehicles
        if len(newly_empty) > 0:
            # Update location to dropoff location
            newly_empty["lat"] = newly_empty["P_alight_lat"]
            newly_empty["lon"] = newly_empty["P_alight_lon"]
            newly_empty["temporary_stopTime"] = time

            # Remove passenger info
            for col in ["P_ID", "P_ride_lat", "P_ride_lon", "P_alight_lat",
                        "P_alight_lon", "P_request_time", "P_disembark_time"]:
                if col in newly_empty.columns:
                    newly_empty[col] = np.nan

        return still_active, newly_empty


# Legacy compatibility wrapper
def create_taxi_mode_from_config(config: Dict[str, Any]) -> TaxiMode:
    """Create TaxiMode from legacy config dict."""
    return TaxiMode(
        dispatch_mode=config.get("dispatch_mode", "in_order"),
        matrix_mode=config.get("matrix_mode", "haversine_distance"),
    )
