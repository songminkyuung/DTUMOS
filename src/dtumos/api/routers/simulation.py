"""
Simulation API Router.

Endpoints:
- POST /run: Run a new simulation (sync)
- POST /run-stream: Run a simulation with SSE progress streaming (direct, no LLM)
- GET /list: List all simulations
- GET /{id}: Get simulation details
- GET /{id}/summary: Get simulation summary
- POST /experiment: Run A/B experiment
"""

import asyncio
import logging
import os
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Optional, List

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Thread pool for CPU-bound simulation work
_stream_executor = ThreadPoolExecutor(max_workers=1)

# Prevent concurrent simulations
_stream_sim_lock = asyncio.Lock()

router = APIRouter()


class SimulationRequest(BaseModel):
    region: str = "Seongnam, South Korea"
    taxis: int = 100
    time_start: int = 1080
    time_end: int = 1440
    dispatch_mode: str = "in_order"
    algorithm_name: Optional[str] = None
    fast_routing: bool = False


class SimulationRunStreamRequest(BaseModel):
    taxis: int = 100
    time_start: int = 1080
    time_end: int = 1440
    random_seed: int = 42
    dispatch_mode: str = "in_order"
    matrix_mode: str = "street_distance"
    add_board_time: float = 0.2
    add_alight_time: float = 0.2
    fast_routing: bool = False
    viz_ratio: float = 1.0
    fleet_schedule: Optional[dict] = None


class ExperimentRequest(BaseModel):
    name: str = "experiment"
    algorithms: List[str]
    taxis: int = 100
    time_start: int = 1080
    time_end: int = 1440


@router.post("/run-stream")
async def run_simulation_stream(request: SimulationRunStreamRequest):
    """Run a simulation with SSE progress streaming. No LLM involved."""

    async def event_generator():
        try:
            from dtumos.core.simulation import (
                build_simulation_configs,
                load_simulation_data,
                run_simulation_core,
                postprocess_results,
            )

            yield f"event: progress\ndata: {json.dumps({'step': 'preparing', 'message': '데이터 준비 중...'})}\n\n"

            configs = build_simulation_configs(
                city="seongnam",
                taxis=request.taxis,
                time_start=request.time_start,
                time_end=request.time_end,
                dispatch_mode=request.dispatch_mode,
                fast_routing=request.fast_routing,
                matrix_mode=request.matrix_mode,
                add_board_time=request.add_board_time,
                add_alight_time=request.add_alight_time,
                viz_ratio=request.viz_ratio,
            )

            progress_queue: asyncio.Queue = asyncio.Queue()
            loop = asyncio.get_event_loop()

            def progress_callback(current, total, time, waiting, failed):
                loop.call_soon_threadsafe(
                    progress_queue.put_nowait,
                    {
                        "step": "simulating",
                        "progress": current,
                        "total": total,
                        "time_minute": time,
                        "waiting_passengers": waiting,
                        "failed_passengers": failed,
                    },
                )

            def run_sync():
                passengers, vehicles = load_simulation_data(
                    configs,
                    city="seongnam",
                    taxis=request.taxis,
                    time_start=request.time_start,
                    time_end=request.time_end,
                    seed=request.random_seed,
                    fleet_schedule=request.fleet_schedule,
                )
                result = run_simulation_core(
                    passengers, vehicles, configs,
                    progress_callback=progress_callback,
                )
                summary = postprocess_results(result["save_path"], configs)
                return summary

            async with _stream_sim_lock:
                task = loop.run_in_executor(_stream_executor, run_sync)

                while not task.done():
                    try:
                        progress = await asyncio.wait_for(
                            progress_queue.get(), timeout=0.5
                        )
                        yield f"event: progress\ndata: {json.dumps(progress)}\n\n"
                    except asyncio.TimeoutError:
                        continue

                # Drain remaining progress events
                while not progress_queue.empty():
                    progress = progress_queue.get_nowait()
                    yield f"event: progress\ndata: {json.dumps(progress)}\n\n"

                summary = await asyncio.wrap_future(task)

            sim_id = summary["simulation_id"]
            yield f"event: sim_complete\ndata: {json.dumps({'simulation_id': sim_id, 'summary': summary})}\n\n"
            yield f"event: done\ndata: \n\n"

        except Exception as e:
            logger.exception("run-stream error")
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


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
