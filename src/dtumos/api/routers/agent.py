"""
Agent API Router.

Endpoints:
- POST /optimize: Run agentic optimization workflow
- GET /status/{task_id}: Get optimization task status
- WebSocket /ws/{task_id}: Stream optimization progress
- POST /chat: SSE streaming chat with simulation interpreter
- GET /simulations: List available simulations
- DELETE /chat/{conversation_id}: Delete chat session
"""

import json
import asyncio
import logging
import uuid
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# Store for active tasks
_active_tasks: Dict[str, Dict[str, Any]] = {}

# Store for chat sessions (conversation_id -> ChatSession)
_chat_sessions: Dict[str, Any] = {}


class ChatSession:
    """Wraps OrchestratorAgent + InterpreterAgent for a conversation."""

    def __init__(self, orchestrator, interpreter, simulation_ids=None):
        self.orchestrator = orchestrator
        self.interpreter = interpreter
        self.simulation_ids = simulation_ids or []

    @property
    def all_simulation_ids(self):
        return list(set(self.simulation_ids + self.orchestrator.simulation_ids))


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


# ============================================================
# Chat / Interpreter endpoints
# ============================================================

class ChatRequest(BaseModel):
    message: str
    simulation_ids: List[str] = []
    conversation_id: Optional[str] = None


def _get_or_create_session(
    conversation_id: Optional[str],
    simulation_ids: List[str],
) -> tuple:
    """Get existing session or create a new one.

    Returns (conversation_id, session, is_new_selection).
    """
    from dtumos.agentic.agents.interpreter import InterpreterAgent
    from dtumos.agentic.agents.orchestrator import OrchestratorAgent

    cid = conversation_id or str(uuid.uuid4())[:12]
    is_new_selection = False

    if cid in _chat_sessions:
        session = _chat_sessions[cid]
        # Reload interpreter if simulation selection changed
        if simulation_ids and sorted(simulation_ids) != sorted(session.interpreter.simulation_ids):
            session.interpreter.load_data(simulation_ids)
            session.simulation_ids = simulation_ids
            is_new_selection = True
    else:
        interpreter = InterpreterAgent(
            simulation_ids=simulation_ids if simulation_ids else None
        )
        orchestrator = OrchestratorAgent(interpreter=interpreter)
        session = ChatSession(
            orchestrator=orchestrator,
            interpreter=interpreter,
            simulation_ids=simulation_ids or [],
        )
        _chat_sessions[cid] = session
        is_new_selection = bool(simulation_ids)

    return cid, session, is_new_selection


@router.post("/chat")
async def chat_stream(request: ChatRequest, req: Request):
    """SSE streaming chat with orchestrator + interpreter agents.

    Handles mixed event types: token, progress, sim_complete, done, error.
    """

    async def event_generator():
        try:
            cid, session, is_new_sel = _get_or_create_session(
                request.conversation_id, request.simulation_ids
            )

            # Send metadata
            yield {
                "event": "metadata",
                "data": json.dumps({
                    "conversation_id": cid,
                    "simulation_ids": session.all_simulation_ids,
                }),
            }

            # If new simulation selection and no explicit message, auto-summarize
            if is_new_sel and not request.message.strip():
                async for token in session.interpreter.get_summary():
                    if await req.is_disconnected():
                        return
                    yield {"event": "token", "data": token}
                yield {"event": "done", "data": ""}
                return

            if not request.message.strip():
                yield {"event": "error", "data": json.dumps({"error": "메시지를 입력해주세요."})}
                return

            # Route through OrchestratorAgent (handles both execution and analysis)
            async for event in session.orchestrator.chat(request.message):
                if await req.is_disconnected():
                    return

                evt_type = event.get("event", "token")

                # Track new simulation IDs
                if evt_type == "sim_complete":
                    try:
                        data = json.loads(event["data"])
                        new_id = data.get("simulation_id")
                        if new_id and new_id not in session.simulation_ids:
                            session.simulation_ids.append(new_id)
                    except (json.JSONDecodeError, KeyError):
                        pass

                yield event

        except FileNotFoundError as e:
            yield {"event": "error", "data": json.dumps({"error": str(e)})}
        except Exception as e:
            logger.exception("Chat stream error")
            yield {"event": "error", "data": json.dumps({"error": f"서버 오류: {str(e)}"})}

    return EventSourceResponse(event_generator())


@router.get("/simulations")
async def list_simulations():
    """List available simulation results."""
    try:
        from dtumos.agentic.agents.interpreter import ResultLoader

        loader = ResultLoader()
        sims = loader.list_simulations()
        return {"simulations": sims}
    except Exception as e:
        logger.exception("Failed to list simulations")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/context")
async def get_context_data(simulation_ids: str):
    """Get pre-aggregated KPI data for the context panel.

    Args:
        simulation_ids: Comma-separated simulation IDs.
    """
    try:
        from dtumos.agentic.agents.interpreter import ResultLoader

        ids = [s.strip() for s in simulation_ids.split(",") if s.strip()]
        if not ids:
            raise HTTPException(status_code=400, detail="No simulation IDs provided")

        loader = ResultLoader()
        contexts = loader.load_multiple(ids)
        return {"simulations": [c.to_summary_dict() for c in contexts]}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Failed to load context data")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/chat/{conversation_id}")
async def delete_chat_session(conversation_id: str):
    """Delete a chat session."""
    if conversation_id not in _chat_sessions:
        raise HTTPException(status_code=404, detail=f"Session not found: {conversation_id}")

    del _chat_sessions[conversation_id]
    return {"status": "deleted", "conversation_id": conversation_id}
