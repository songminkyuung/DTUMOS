"""
Agent API Router.

Endpoints:
- POST /optimize: Run agentic optimization workflow
- GET /status/{task_id}: Get optimization task status
- WebSocket /ws/{task_id}: Stream optimization progress
"""

import json
import asyncio
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

router = APIRouter()

# Store for active tasks
_active_tasks: Dict[str, Dict[str, Any]] = {}


class OptimizationRequest(BaseModel):
    objective: str
    constraints: List[str] = []
    algorithm_type: str = "dispatch"
    max_iterations: int = 3


class OptimizationResponse(BaseModel):
    task_id: str
    status: str
    message: str


@router.post("/optimize", response_model=OptimizationResponse)
async def start_optimization(request: OptimizationRequest):
    """Start agentic optimization workflow."""
    import uuid

    task_id = str(uuid.uuid4())[:8]

    try:
        from dtumos.agentic.graph import run_optimization
        from dtumos.agentic.state import WorkflowPhase

        # Store task
        _active_tasks[task_id] = {
            "status": "running",
            "request": request.dict(),
            "result": None,
        }

        # Run optimization (could be async background task)
        result = await run_optimization(
            request=f"{request.objective}. Constraints: {', '.join(request.constraints)}",
            max_iterations=request.max_iterations,
            fast_mode=True,
        )

        # Extract phase value
        phase = result.get("phase")
        if hasattr(phase, 'value'):
            phase = phase.value

        _active_tasks[task_id]["status"] = phase
        _active_tasks[task_id]["result"] = {
            "phase": phase,
            "iterations": result.get("iteration", 0) + 1,
            "algorithm_name": result.get("algorithm_name"),
            "best_metrics": result.get("best_metrics", {}),
            "insights": result.get("insights", []),
            "recommendations": result.get("recommendations", []),
        }

        return OptimizationResponse(
            task_id=task_id,
            status=phase,
            message=f"Optimization completed in {result.get('iteration', 0) + 1} iterations",
        )

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Agentic module not installed. Install with: pip install dtumos[agentic]"
        )
    except Exception as e:
        _active_tasks[task_id] = {
            "status": "failed",
            "error": str(e),
        }
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status/{task_id}")
async def get_optimization_status(task_id: str):
    """Get optimization task status."""
    if task_id not in _active_tasks:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    return _active_tasks[task_id]


@router.get("/result/{task_id}")
async def get_optimization_result(task_id: str):
    """Get optimization result."""
    if task_id not in _active_tasks:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    task = _active_tasks[task_id]
    if task["status"] == "running":
        return {"status": "running", "message": "Optimization still in progress"}

    return task.get("result", task)


@router.post("/natural")
async def natural_language_request(request: str):
    """Process natural language request."""
    try:
        from dtumos.agentic.agents.planner import PlannerAgent
        from dtumos.agentic.state import create_initial_state

        planner = PlannerAgent()
        state = create_initial_state(request)
        state = await planner.plan(state)

        return {
            "objective": state.get("objective"),
            "constraints": state.get("constraints"),
            "algorithm_type": state.get("algorithm_type"),
            "approach": state.get("selected_approach"),
            "configuration": state.get("configuration"),
            "plan": state.get("plan"),
        }

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Agentic module not installed"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.websocket("/ws/{task_id}")
async def websocket_progress(websocket: WebSocket, task_id: str):
    """WebSocket endpoint for streaming optimization progress."""
    await websocket.accept()

    try:
        # Check if task exists
        if task_id not in _active_tasks:
            await websocket.send_json({"error": f"Task not found: {task_id}"})
            await websocket.close()
            return

        # Stream updates
        last_status = None
        while True:
            if task_id not in _active_tasks:
                break

            task = _active_tasks[task_id]
            status = task.get("status")

            if status != last_status:
                await websocket.send_json({
                    "task_id": task_id,
                    "status": status,
                    "result": task.get("result"),
                })
                last_status = status

            if status in ["completed", "failed"]:
                break

            await asyncio.sleep(0.5)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.send_json({"error": str(e)})
    finally:
        await websocket.close()


@router.get("/tasks")
async def list_tasks():
    """List all optimization tasks."""
    return {
        "tasks": [
            {
                "task_id": tid,
                "status": task.get("status"),
            }
            for tid, task in _active_tasks.items()
        ]
    }


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """Delete a task."""
    if task_id not in _active_tasks:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    del _active_tasks[task_id]
    return {"status": "deleted", "task_id": task_id}
