"""
Simulation API Router.

Endpoints:
- POST /run: Run a new simulation
- GET /list: List all simulations
- GET /{id}: Get simulation details
- GET /{id}/summary: Get simulation summary
- POST /experiment: Run A/B experiment
"""

import os
import json
from typing import Optional, List
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

router = APIRouter()


class SimulationRequest(BaseModel):
    region: str = "Seongnam, South Korea"
    taxis: int = 100
    time_start: int = 1080
    time_end: int = 1440
    dispatch_mode: str = "in_order"
    algorithm_name: Optional[str] = None
    fast_routing: bool = False


class ExperimentRequest(BaseModel):
    name: str = "experiment"
    algorithms: List[str]
    taxis: int = 100
    time_start: int = 1080
    time_end: int = 1440


@router.post("/run")
async def run_simulation(request: SimulationRequest, background_tasks: BackgroundTasks):
    """Run a new simulation."""
    try:
        # Import MCP handler
        from dtumos.mcp.server import _run_simulation

        result = await _run_simulation({
            "region": request.region,
            "taxis": request.taxis,
            "time_start": request.time_start,
            "time_end": request.time_end,
            "dispatch_mode": request.dispatch_mode,
            "algorithm_name": request.algorithm_name,
            "fast_routing": request.fast_routing,
        })

        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list")
async def list_simulations(scenario: str = "scenario_base"):
    """List all simulations."""
    try:
        from dtumos.mcp.server import _list_simulations

        result = await _list_simulations({"scenario": scenario})
        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{simulation_id}")
async def get_simulation(simulation_id: str):
    """Get simulation details."""
    scenario = "scenario_base"
    base_path = f"./simul_result/{scenario}/{simulation_id}"

    if not os.path.exists(base_path):
        raise HTTPException(status_code=404, detail=f"Simulation not found: {simulation_id}")

    result = {"simulation_id": simulation_id}

    # Load available files
    result_path = os.path.join(base_path, "result.json")
    record_path = os.path.join(base_path, "record.csv")

    if os.path.exists(result_path):
        with open(result_path, 'r') as f:
            result["result"] = json.load(f)

    if os.path.exists(record_path):
        import pandas as pd
        records = pd.read_csv(record_path)
        result["records_summary"] = {
            "total_rows": len(records),
            "final_state": records.iloc[-1].to_dict() if not records.empty else {}
        }

    return result


@router.get("/{simulation_id}/summary")
async def get_simulation_summary(simulation_id: str):
    """Get simulation summary."""
    try:
        from dtumos.mcp.server import _get_simulation_summary

        result = await _get_simulation_summary({"simulation_id": simulation_id})
        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/experiment")
async def run_experiment(request: ExperimentRequest):
    """Run A/B experiment comparing algorithms."""
    try:
        from dtumos.mcp.server import _run_experiment

        result = await _run_experiment({
            "name": request.name,
            "algorithms": request.algorithms,
            "taxis": request.taxis,
            "time_start": request.time_start,
            "time_end": request.time_end,
        })

        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compare")
async def compare_simulations(simulation_a: str, simulation_b: str):
    """Compare two simulations."""
    try:
        from dtumos.mcp.server import _compare_simulations

        result = await _compare_simulations({
            "simulation_a": simulation_a,
            "simulation_b": simulation_b,
        })

        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{simulation_id}/analyze")
async def analyze_simulation(simulation_id: str, focus: str = "all"):
    """Analyze simulation results."""
    try:
        from dtumos.mcp.server import _analyze_simulation

        result = await _analyze_simulation({
            "simulation_id": simulation_id,
            "focus": focus,
        })

        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
