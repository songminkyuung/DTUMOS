"""
Data API Router - Cross-tab data serving for visualization.

Serves simulation result files (trip, passenger_marker, vehicle_marker, result)
via FileResponse for efficient large-file delivery with browser caching.

Endpoints:
- GET /simulations: List all available simulations
- GET /{scenario}/{sim_id}/config: Dynamic sim_config (time range + mapbox)
- GET /{scenario}/{sim_id}/trip: trip.json (FileResponse)
- GET /{scenario}/{sim_id}/passenger_marker: passenger_marker.json
- GET /{scenario}/{sim_id}/vehicle_marker: vehicle_marker.json
- GET /{scenario}/{sim_id}/result: result.json
"""

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter()

SIMUL_RESULT_DIR = Path(os.environ.get("SIMUL_RESULT_DIR", "simul_result"))


def _sim_dir(scenario: str, sim_id: str) -> Path:
    return SIMUL_RESULT_DIR / scenario / sim_id


def _file_response(path: Path) -> FileResponse:
    """Return FileResponse with cache headers."""
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {path.name}")
    return FileResponse(
        path=str(path),
        media_type="application/json",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/simulations")
async def list_simulations():
    """List all available simulations with metadata."""
    results = []

    if not SIMUL_RESULT_DIR.exists():
        return {"simulations": []}

    for scenario_dir in sorted(SIMUL_RESULT_DIR.iterdir()):
        if not scenario_dir.is_dir():
            continue

        for sim_dir in sorted(scenario_dir.iterdir()):
            if not sim_dir.is_dir() or not sim_dir.name.startswith("simulation_"):
                continue

            record_path = sim_dir / "record.csv"
            if not record_path.exists():
                continue

            stat = record_path.stat()
            has_files = {
                "result": (sim_dir / "result.json").exists(),
                "trip": (sim_dir / "trip.json").exists(),
                "passenger_marker": (sim_dir / "passenger_marker.json").exists(),
                "vehicle_marker": (sim_dir / "vehicle_marker.json").exists(),
            }

            # Get file sizes for the big files
            sizes = {}
            for name in ["trip.json", "result.json"]:
                fpath = sim_dir / name
                if fpath.exists():
                    sizes[name] = fpath.stat().st_size

            results.append({
                "id": sim_dir.name,
                "scenario": scenario_dir.name,
                "name": sim_dir.name,
                "modified": stat.st_mtime,
                "has_files": has_files,
                "sizes": sizes,
            })

    results.sort(key=lambda x: x["modified"], reverse=True)
    return {"simulations": results}


@router.get("/{scenario}/{sim_id}/config")
async def get_sim_config(scenario: str, sim_id: str):
    """Build dynamic sim_config from record.csv and environment."""
    sim_path = _sim_dir(scenario, sim_id)
    record_path = sim_path / "record.csv"

    if not record_path.exists():
        raise HTTPException(status_code=404, detail=f"Simulation not found: {sim_id}")

    import pandas as pd

    records = pd.read_csv(record_path)
    time_start = int(records["time"].min()) if not records.empty else 0
    time_end = int(records["time"].max()) + 1 if not records.empty else 1440

    config = {
        "TIME_RANGE_START": time_start,
        "TIME_RANGE_END": time_end,
        "MAPBOX_TOKEN": os.environ.get("MAPBOX_TOKEN", ""),
        "MAPBOX_STYLE": os.environ.get(
            "MAPBOX_STYLE", "mapbox://styles/mapbox/dark-v11"
        ),
        "MAP_CENTER_LON": float(os.environ.get("MAP_CENTER_LON", "127.05")),
        "MAP_CENTER_LAT": float(os.environ.get("MAP_CENTER_LAT", "37.42")),
        "MAP_ZOOM": float(os.environ.get("MAP_ZOOM", "12")),
    }

    return config


@router.get("/{scenario}/{sim_id}/trip")
async def get_trip(scenario: str, sim_id: str):
    """Serve trip.json via FileResponse (large file)."""
    return _file_response(_sim_dir(scenario, sim_id) / "trip.json")


@router.get("/{scenario}/{sim_id}/passenger_marker")
async def get_passenger_marker(scenario: str, sim_id: str):
    """Serve passenger_marker.json."""
    return _file_response(_sim_dir(scenario, sim_id) / "passenger_marker.json")


@router.get("/{scenario}/{sim_id}/vehicle_marker")
async def get_vehicle_marker(scenario: str, sim_id: str):
    """Serve vehicle_marker.json."""
    return _file_response(_sim_dir(scenario, sim_id) / "vehicle_marker.json")


@router.get("/{scenario}/{sim_id}/result")
async def get_result(scenario: str, sim_id: str):
    """Serve result.json."""
    return _file_response(_sim_dir(scenario, sim_id) / "result.json")
