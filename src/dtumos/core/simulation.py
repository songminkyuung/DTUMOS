"""
Shared simulation execution functions.

Extracted from MCP server for reuse across MCP, REST API, and OrchestratorAgent.
"""

import os
import sys
import json
import asyncio
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import pandas as pd

from modules.engine.config_manager import base_configs


def build_simulation_configs(
    city: Optional[str] = None,
    region: str = "Seongnam, South Korea",
    taxis: int = 100,
    time_start: int = 1080,
    time_end: int = 1440,
    dispatch_mode: str = "in_order",
    algorithm_name: Optional[str] = None,
    fast_routing: bool = False,
    scenario_name: str = "scenario_base",
    matrix_mode: str = "street_distance",
    add_board_time: float = 0.2,
    add_alight_time: float = 0.2,
    viz_ratio: float = 1.0,
) -> dict:
    """Build simulation config dict from parameters."""
    configs = base_configs.copy()
    configs["target_region"] = region
    configs["base_date"] = "2024-04-18"
    configs["relocation_region"] = city or "seongnam"
    configs["additional_path"] = scenario_name
    configs["dispatch_mode"] = dispatch_mode
    configs["time_range"] = [time_start, time_end]
    configs["matrix_mode"] = matrix_mode
    configs["fast_routing"] = fast_routing
    configs["add_board_time"] = add_board_time
    configs["add_alight_time"] = add_alight_time
    configs["viz_ratio"] = viz_ratio
    if algorithm_name:
        configs["algorithm_name"] = algorithm_name
    return configs


def load_simulation_data(
    configs: dict,
    city: Optional[str] = None,
    taxis: int = 100,
    time_start: int = 1080,
    time_end: int = 1440,
    seed: int = 42,
    fleet_schedule: Optional[dict] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load passenger and vehicle data from cached city data or legacy preprocessing."""
    if city:
        from dtumos.data import DataManager

        dm = DataManager(city)
        if not dm.demand_path.exists() or not dm.vehicles_path.exists():
            raise FileNotFoundError(
                f"Cached data not found for city '{city}'. Run prepare_city_data first."
            )

        demand_df = pd.read_csv(dm.demand_path)
        demand_df = demand_df[
            (demand_df["request_time"] >= time_start)
            & (demand_df["request_time"] < time_end)
        ].reset_index(drop=True)

        passengers = pd.DataFrame(
            {
                "ID": demand_df["id"].values,
                "ride_time": demand_df["request_time"].values,
                "dispatch_time": 0,
                "ride_lat": demand_df["origin_lat"].values,
                "ride_lon": demand_df["origin_lon"].values,
                "alight_lat": demand_df["dest_lat"].values,
                "alight_lon": demand_df["dest_lon"].values,
                "taxi_type": 0,
                "type": 0,
            }
        )

        vehicle_df = pd.read_csv(dm.vehicles_path)
        if taxis < len(vehicle_df):
            vehicle_df = vehicle_df.head(taxis).reset_index(drop=True)

        vehicles = pd.DataFrame(
            {
                "vehicle_id": vehicle_df["id"].values,
                "work_start": vehicle_df["work_start"].values,
                "work_end": vehicle_df["work_end"].values,
                "temporary_stopTime": 0,
                "taxi_type": 0,
                "lat": vehicle_df["lat"].values,
                "lon": vehicle_df["lon"].values,
                "cartype": 0,
            }
        )
    else:
        from modules.preprocess.passenger_preprocessor import preprocess_passengers
        from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
        from modules.preprocess.data_preprocessor import get_preprocessed_data

        raw_data_path = "data/etc/Seongnam_Taxi_20240418.csv"
        boundary_path = "data/etc/seongnam_boundary.geojson"
        agents_output_dir = "./data/agents"

        passenger_df, sgn_union = preprocess_passengers(
            raw_data_path=raw_data_path,
            boundary_path=boundary_path,
            base_date="2024-04-18",
            start_min=time_start,
            end_min=time_end,
            output_dir=agents_output_dir,
        )

        vehicle_df = preprocess_vehicles(
            sgn_union=sgn_union,
            n_total=taxis,
            start_min=time_start,
            end_min=time_end,
            fleet_schedule=fleet_schedule,
            seed=seed,
            output_dir=agents_output_dir,
        )

        passengers = pd.read_csv(f"{agents_output_dir}/passenger/passenger_data.csv")
        vehicles = pd.read_csv(f"{agents_output_dir}/vehicle/vehicle_data.csv")

        if taxis < len(vehicles):
            vehicles = vehicles.head(taxis).reset_index(drop=True)

        passengers, vehicles = get_preprocessed_data(passengers, vehicles, configs)

    return passengers, vehicles


def run_simulation_core(
    passengers: pd.DataFrame,
    vehicles: pd.DataFrame,
    configs: dict,
    progress_callback: Optional[Callable] = None,
) -> dict:
    """Run simulation and return summary dict.

    Args:
        passengers: Passenger DataFrame.
        vehicles: Vehicle DataFrame.
        configs: Simulation configuration dict.
        progress_callback: Optional callback(current, total, time, waiting, failed)
            called each timestep for progress reporting.

    Returns:
        Dict with simulation_id, status, parameters, results, output_path.
    """
    from modules.engine.simulator import Simulator

    simulator = Simulator(
        passengers=passengers,
        vehicles=vehicles,
        configs=configs,
        progress_callback=progress_callback,
    )
    simulator.run()

    save_path = configs["save_path"]
    simulation_id = os.path.basename(save_path)

    return {
        "simulation_id": simulation_id,
        "save_path": save_path,
        "total_passengers": len(passengers),
        "configs": configs,
    }


def postprocess_results(save_path: str, configs: dict) -> dict:
    """Generate result.json and return summary statistics."""
    from modules.analytics.dashboard import generate_simulation_result_json

    passengers_j = pd.read_json(os.path.join(save_path, "passenger_marker.json"))
    trip_j = pd.read_json(os.path.join(save_path, "trip.json"))
    records_csv = pd.read_csv(os.path.join(save_path, "record.csv"))

    result = generate_simulation_result_json(
        passengers_j, trip_j, records_csv, time_range=configs["time_range"]
    )
    result = result.fillna(value=pd.NA).replace({pd.NA: None})
    result.to_json(
        os.path.join(save_path, "result.json"), orient="records", default_handler=str
    )

    total_passengers = len(passengers_j)
    failed = int(records_csv["fail_passenger_cnt"].iloc[-1]) if not records_csv.empty else 0
    success_rate = (
        (total_passengers - failed) / total_passengers * 100
        if total_passengers > 0
        else 0
    )

    simulation_id = os.path.basename(save_path)
    time_start = configs["time_range"][0]
    time_end = configs["time_range"][1]

    return {
        "simulation_id": simulation_id,
        "status": "completed",
        "parameters": {
            "taxis": configs.get("num_taxis", len(passengers_j)),
            "time_range": f"{time_start // 60:02d}:00 - {time_end // 60:02d}:00",
            "dispatch_mode": configs.get("dispatch_mode", "in_order"),
            "fast_routing": configs.get("fast_routing", False),
        },
        "results": {
            "total_passengers": total_passengers,
            "served_passengers": total_passengers - failed,
            "failed_passengers": failed,
            "success_rate": f"{success_rate:.1f}%",
        },
        "output_path": save_path,
    }
