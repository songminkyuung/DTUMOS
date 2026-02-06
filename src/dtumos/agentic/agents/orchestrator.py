"""
Orchestrator Agent for simulation execution via chat.

Routes user intent: simulation requests go through function calling + execution,
analysis questions are delegated to InterpreterAgent.

Yields SSE-compatible event dicts: {event, data}.
"""

import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, AsyncIterator, Dict, List, Optional

from dtumos.agentic.agents.interpreter import InterpreterAgent
from dtumos.agentic.llm import LLMClient, LLMMessage, LLMResponse, create_llm_client

logger = logging.getLogger(__name__)

# Prevent concurrent simulations (global _json_buffers is not thread-safe)
_simulation_lock = asyncio.Lock()

# Thread pool for CPU-bound simulation work
_executor = ThreadPoolExecutor(max_workers=1)

# Tool declarations for LLM function calling
TOOL_DECLARATIONS = [
    {
        "name": "run_simulation",
        "description": (
            "Run a taxi simulation. Extract parameters from the user's message. "
            "Use default values for unspecified parameters."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "taxis": {
                    "type": "integer",
                    "description": "Number of taxis (default 100)",
                },
                "time_start": {
                    "type": "integer",
                    "description": "Start time in minutes from midnight (e.g. 1080 for 18:00)",
                },
                "time_end": {
                    "type": "integer",
                    "description": "End time in minutes from midnight (e.g. 1440 for 24:00)",
                },
                "dispatch_mode": {
                    "type": "string",
                    "description": "Dispatch algorithm: in_order or ortools",
                    "enum": ["in_order", "ortools"],
                },
                "fast_routing": {
                    "type": "boolean",
                    "description": "Use fast straight-line routing (default true for speed)",
                },
            },
        },
    },
    {
        "name": "run_batch_simulation",
        "description": (
            "Run multiple simulations to compare different configurations. "
            "Use this when the user wants to compare scenarios."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "scenarios": {
                    "type": "array",
                    "description": "List of scenario configurations to run",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string", "description": "Scenario label"},
                            "taxis": {"type": "integer"},
                            "time_start": {"type": "integer"},
                            "time_end": {"type": "integer"},
                            "dispatch_mode": {"type": "string"},
                            "fast_routing": {"type": "boolean"},
                        },
                    },
                },
            },
            "required": ["scenarios"],
        },
    },
]

SYSTEM_PROMPT = """당신은 DTUMOS 시뮬레이션 운영 에이전트입니다.

## 역할
1. 사용자가 시뮬레이션 실행을 요청하면 → run_simulation 또는 run_batch_simulation 함수를 호출합니다
2. 사용자가 결과 분석 질문을 하면 → 텍스트로 답변합니다 (분석은 내부적으로 InterpreterAgent가 처리)
3. 파라미터가 불명확하면 기본값을 사용합니다

## 기본값
- taxis: 100
- time_start: 1080 (18:00)
- time_end: 1440 (24:00)
- dispatch_mode: in_order
- fast_routing: true

## 시간 변환
- "18시" → 1080, "19시" → 1140, "20시" → 1200, "21시" → 1260, "22시" → 1320, "24시" → 1440

## 응답 규칙
- 한국어로 답변
- 시뮬레이션 실행 요청을 감지하면 반드시 function call을 사용
- 비교 실험 요청 (예: "100대 vs 200대") → run_batch_simulation 사용
- 분석 질문이면 텍스트로 답변 (function call 불필요)
"""


class OrchestratorAgent:
    """Routes between simulation execution and result interpretation."""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        interpreter: Optional[InterpreterAgent] = None,
    ):
        self.llm = llm_client or create_llm_client()
        self.interpreter = interpreter or InterpreterAgent()
        self.history: List[LLMMessage] = []
        self.simulation_ids: List[str] = []

    async def chat(self, message: str) -> AsyncIterator[Dict[str, Any]]:
        """Process user message and yield SSE event dicts.

        Events: {event: "token"|"progress"|"sim_complete"|"done"|"error", data: ...}
        """
        self.history.append(LLMMessage(role="user", content=message))

        # Trim history
        if len(self.history) > 20:
            self.history = self.history[-20:]

        try:
            # Call LLM with function calling
            response = await self.llm.generate_with_tools(
                messages=self.history,
                tools=TOOL_DECLARATIONS,
                system_prompt=SYSTEM_PROMPT,
                temperature=0.3,
            )

            if response.function_call:
                fc = response.function_call
                name = fc["name"]
                args = fc["args"]

                if name == "run_simulation":
                    async for event in self._execute_and_stream(args):
                        yield event
                elif name == "run_batch_simulation":
                    async for event in self._execute_batch_and_stream(args):
                        yield event
                else:
                    yield {"event": "token", "data": f"알 수 없는 함수: {name}"}
            else:
                # Text response → delegate to interpreter if data loaded, else return directly
                text = response.content
                if text:
                    self.history.append(LLMMessage(role="assistant", content=text))

                    if self.interpreter.contexts:
                        # Delegate to interpreter for data-grounded analysis
                        async for token in self.interpreter.chat(message):
                            yield {"event": "token", "data": token}
                    else:
                        yield {"event": "token", "data": text}

        except Exception as e:
            logger.exception("OrchestratorAgent.chat error")
            yield {"event": "error", "data": json.dumps({"error": str(e)})}

        yield {"event": "done", "data": ""}

    async def _execute_and_stream(self, params: dict) -> AsyncIterator[Dict[str, Any]]:
        """Execute a single simulation with progress streaming."""
        import warnings
        warnings.filterwarnings("ignore")

        taxis = int(params.get("taxis", 100))
        time_start = int(params.get("time_start", 1080))
        time_end = int(params.get("time_end", 1440))
        dispatch_mode = params.get("dispatch_mode", "in_order")
        fast_routing = params.get("fast_routing", True)

        yield {
            "event": "progress",
            "data": json.dumps({
                "step": "preparing",
                "message": f"시뮬레이션 준비 중... (택시 {taxis}대, {time_start // 60}:00~{time_end // 60}:00)",
            }),
        }

        try:
            from dtumos.core.simulation import (
                build_simulation_configs,
                load_simulation_data,
                run_simulation_core,
                postprocess_results,
            )

            # Build configs
            configs = build_simulation_configs(
                city="seongnam",
                taxis=taxis,
                time_start=time_start,
                time_end=time_end,
                dispatch_mode=dispatch_mode,
                fast_routing=fast_routing,
            )

            # Progress queue for cross-thread communication
            progress_queue: asyncio.Queue = asyncio.Queue()
            loop = asyncio.get_event_loop()

            def progress_callback(current, total, time, waiting, failed):
                """Thread-safe callback: puts progress into asyncio queue."""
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
                """Run simulation synchronously (in thread)."""
                passengers, vehicles = load_simulation_data(
                    configs, city="seongnam", taxis=taxis,
                    time_start=time_start, time_end=time_end,
                )
                result = run_simulation_core(
                    passengers, vehicles, configs,
                    progress_callback=progress_callback,
                )
                summary = postprocess_results(result["save_path"], configs)
                return summary

            # Run in executor, stream progress events concurrently
            async with _simulation_lock:
                task = loop.run_in_executor(_executor, run_sync)

                # Stream progress until simulation completes
                while not task.done():
                    try:
                        progress = await asyncio.wait_for(
                            progress_queue.get(), timeout=0.5
                        )
                        yield {"event": "progress", "data": json.dumps(progress)}
                    except asyncio.TimeoutError:
                        continue

                # Drain remaining progress events
                while not progress_queue.empty():
                    progress = progress_queue.get_nowait()
                    yield {"event": "progress", "data": json.dumps(progress)}

                summary = await asyncio.wrap_future(task)

            sim_id = summary["simulation_id"]
            self.simulation_ids.append(sim_id)

            yield {
                "event": "sim_complete",
                "data": json.dumps({
                    "simulation_id": sim_id,
                    "summary": summary,
                }),
            }

            # Auto-analyze results with InterpreterAgent
            full_sim_id = f"scenario_base/{sim_id}"
            self.interpreter.load_data([full_sim_id])

            yield {
                "event": "progress",
                "data": json.dumps({"step": "analyzing", "message": "결과 분석 중..."}),
            }

            async for token in self.interpreter.get_summary():
                yield {"event": "token", "data": token}

            self.history.append(LLMMessage(
                role="assistant",
                content=f"[시뮬레이션 {sim_id} 완료 - 결과 분석 제공됨]",
            ))

        except Exception as e:
            logger.exception("Simulation execution failed")
            yield {
                "event": "error",
                "data": json.dumps({"error": f"시뮬레이션 실행 실패: {str(e)}"}),
            }

    async def _execute_batch_and_stream(self, params: dict) -> AsyncIterator[Dict[str, Any]]:
        """Execute multiple simulations sequentially and compare results."""
        scenarios = params.get("scenarios", [])
        if not scenarios:
            yield {"event": "error", "data": json.dumps({"error": "시나리오가 지정되지 않았습니다."})}
            return

        yield {
            "event": "progress",
            "data": json.dumps({
                "step": "batch_start",
                "message": f"배치 실험 시작: {len(scenarios)}개 시나리오",
                "total_scenarios": len(scenarios),
            }),
        }

        completed_ids = []

        for i, scenario in enumerate(scenarios):
            label = scenario.get("label", f"시나리오 {i + 1}")
            yield {
                "event": "progress",
                "data": json.dumps({
                    "step": "batch_scenario",
                    "scenario_index": i,
                    "total_scenarios": len(scenarios),
                    "label": label,
                    "message": f"[{i + 1}/{len(scenarios)}] {label} 실행 중...",
                }),
            }

            async for event in self._execute_and_stream(scenario):
                # Forward all events except done (we handle that at batch level)
                if event["event"] != "done":
                    yield event
                if event["event"] == "sim_complete":
                    data = json.loads(event["data"])
                    completed_ids.append(data["simulation_id"])

        # Load all completed simulations for comparison
        if len(completed_ids) > 1:
            full_ids = [f"scenario_base/{sid}" for sid in completed_ids]
            self.interpreter.load_data(full_ids)

            yield {
                "event": "progress",
                "data": json.dumps({"step": "comparing", "message": "비교 분석 중..."}),
            }

            async for token in self.interpreter.get_summary():
                yield {"event": "token", "data": token}
