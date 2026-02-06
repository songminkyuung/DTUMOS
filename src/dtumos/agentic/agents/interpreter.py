"""
Simulation Result Interpreter Agent.

Loads simulation results, builds context for LLM, and provides
streaming Q&A about simulation outcomes. Supports single and
multi-simulation comparison.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional

import pandas as pd

from dtumos.agentic.llm import LLMClient, LLMMessage, create_llm_client

# Default simulation result base directory
SIMUL_RESULT_DIR = Path(os.environ.get("SIMUL_RESULT_DIR", "simul_result"))


def _min_to_time_str(minutes: int) -> str:
    """Convert minute-of-day to HH:MM string."""
    return f"{int(minutes) // 60}:{int(minutes) % 60:02d}"


@dataclass
class SimulationContext:
    """Pre-aggregated simulation data for LLM context injection."""

    simulation_id: str
    summary: Dict[str, Any] = field(default_factory=dict)
    time_series_sample: List[Dict] = field(default_factory=list)
    passenger_stats: Dict[str, Any] = field(default_factory=dict)
    config_info: Dict[str, Any] = field(default_factory=dict)

    def to_context_string(self) -> str:
        """Build structured text for LLM system prompt (~2000-3000 tokens)."""
        s = self.summary
        lines = [
            f"=== 시뮬레이션: {self.simulation_id} ===",
        ]

        time_start = s.get("time_start", 0)
        time_end = s.get("time_end", 0)
        lines.append(
            f"- 시간: {_min_to_time_str(time_start)} ~ {_min_to_time_str(time_end)} "
            f"({time_start}~{time_end}분)"
        )

        lines.append(
            f"- 차량: {s.get('num_vehicles', '?')}대 | "
            f"총 승객: {s.get('total_passengers', '?')}건"
        )

        served = s.get("served_passengers", 0)
        total = s.get("total_passengers", 1)
        service_rate = (served / total * 100) if total > 0 else 0
        lines.append(
            f"- 서비스율: {service_rate:.1f}% | "
            f"서비스: {served}명 | 실패: {s.get('failed_passengers', 0)}명"
        )

        lines.append(
            f"- 평균 대기: {s.get('avg_wait', 0):.1f}분 | "
            f"최대: {s.get('max_wait', 0):.1f}분"
        )

        peak = s.get("peak_info", {})
        if peak:
            lines.append(
                f"- 피크: {peak.get('time_str', '?')} "
                f"(대기 {peak.get('waiting', '?')}명, 빈차 {peak.get('empty', '?')}대)"
            )

        # Time series table
        lines.append("")
        lines.append("시간  | 대기승객 | 평균대기 | 운행차량 | 빈차 | 누적실패")

        for row in self.time_series_sample:
            t = row.get("time", 0)
            lines.append(
                f"{_min_to_time_str(t)}  | {row.get('waiting', 0):>6} | "
                f"{row.get('avg_wait', 0):>6.1f} | "
                f"{row.get('driving', 0):>6} | "
                f"{row.get('empty', 0):>4} | "
                f"{row.get('cum_fail', 0):>6}"
            )

        return "\n".join(lines)

    def to_summary_dict(self) -> Dict[str, Any]:
        """Return summary data suitable for JSON API response (context panel)."""
        s = self.summary
        total = s.get("total_passengers", 1)
        served = s.get("served_passengers", 0)
        return {
            "simulation_id": self.simulation_id,
            "name": self.simulation_id.split("/")[-1],
            "time_range": f"{_min_to_time_str(s.get('time_start', 0))} ~ {_min_to_time_str(s.get('time_end', 0))}",
            "num_vehicles": s.get("num_vehicles", 0),
            "total_passengers": s.get("total_passengers", 0),
            "served_passengers": served,
            "failed_passengers": s.get("failed_passengers", 0),
            "service_rate": round(served / total * 100, 1) if total > 0 else 0,
            "avg_wait": round(s.get("avg_wait", 0), 1),
            "max_wait": round(s.get("max_wait", 0), 1),
            "peak_time": s.get("peak_info", {}).get("time_str", ""),
            "peak_waiting": s.get("peak_info", {}).get("waiting", 0),
            "time_series": self.time_series_sample,
        }


class ResultLoader:
    """Loads and pre-aggregates simulation result files."""

    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = base_dir or SIMUL_RESULT_DIR

    def list_simulations(self) -> List[Dict[str, Any]]:
        """Scan all scenario directories for simulation folders."""
        results = []

        if not self.base_dir.exists():
            return results

        for scenario_dir in sorted(self.base_dir.iterdir()):
            if not scenario_dir.is_dir():
                continue

            for sim_dir in sorted(scenario_dir.iterdir()):
                if not sim_dir.is_dir():
                    continue

                record_path = sim_dir / "record.csv"
                if not record_path.exists():
                    continue

                sim_id = f"{scenario_dir.name}/{sim_dir.name}"
                mtime = record_path.stat().st_mtime
                results.append({
                    "id": sim_id,
                    "scenario": scenario_dir.name,
                    "name": sim_dir.name,
                    "modified": mtime,
                    "has_result": (sim_dir / "result.json").exists(),
                    "has_passenger": (sim_dir / "passenger_marker.json").exists(),
                })

        results.sort(key=lambda x: x["modified"], reverse=True)
        return results

    def load(self, simulation_id: Optional[str] = None) -> SimulationContext:
        """Load simulation data and build context."""
        if simulation_id is None:
            sims = self.list_simulations()
            if not sims:
                raise FileNotFoundError("No simulation results found")
            simulation_id = sims[0]["id"]

        sim_dir = self.base_dir / simulation_id
        if not sim_dir.exists():
            raise FileNotFoundError(f"Simulation directory not found: {sim_dir}")

        context = SimulationContext(simulation_id=simulation_id)

        record_path = sim_dir / "record.csv"
        if record_path.exists():
            df = pd.read_csv(record_path)
            self._process_record(df, context)

        result_path = sim_dir / "result.json"
        if result_path.exists():
            with open(result_path) as f:
                result_data = json.load(f)
            self._process_result(result_data, context)

        passenger_path = sim_dir / "passenger_marker.json"
        if passenger_path.exists():
            with open(passenger_path) as f:
                passenger_data = json.load(f)
            self._process_passengers(passenger_data, context)

        return context

    def load_multiple(self, simulation_ids: List[str]) -> List[SimulationContext]:
        """Load multiple simulations."""
        return [self.load(sid) for sid in simulation_ids]

    def _process_record(self, df: pd.DataFrame, context: SimulationContext):
        if df.empty:
            return

        context.summary["time_start"] = int(df["time"].min())
        context.summary["time_end"] = int(df["time"].max())

        if "driving_vehicle_cnt" in df.columns and "empty_vehicle_cnt" in df.columns:
            context.summary["num_vehicles"] = int(
                (df["driving_vehicle_cnt"] + df["empty_vehicle_cnt"]).max()
            )

        if "fail_passenger_cnt" in df.columns:
            context.summary["failed_passengers"] = int(df["fail_passenger_cnt"].iloc[-1])

        if "waiting_passenger_cnt" in df.columns:
            peak_idx = df["waiting_passenger_cnt"].idxmax()
            peak_time = int(df.loc[peak_idx, "time"])
            context.summary["peak_info"] = {
                "time": peak_time,
                "time_str": _min_to_time_str(peak_time),
                "waiting": int(df.loc[peak_idx, "waiting_passenger_cnt"]),
                "empty": int(df.loc[peak_idx, "empty_vehicle_cnt"])
                if "empty_vehicle_cnt" in df.columns
                else 0,
            }

    def _process_result(self, data: list, context: SimulationContext):
        if not data:
            return

        all_times = {entry["time"]: entry for entry in data}
        time_min = min(all_times.keys())
        time_max = max(all_times.keys())

        sampled = []
        t = time_min
        while t <= time_max:
            closest = min(all_times.keys(), key=lambda x: abs(x - t))
            entry = all_times[closest]
            sampled.append({
                "time": entry["time"],
                "waiting": entry.get("waiting_passenger_num", 0),
                "avg_wait": entry.get("average_waiting_time", 0),
                "driving": entry.get("driving_vehicle_num", 0),
                "empty": entry.get("empty_vehicle_num", 0),
                "cum_fail": entry.get("fail_passenger_cumNum", 0),
                "dispatched": entry.get("dispatched_vehicle_num", 0),
                "occupied": entry.get("occupied_vehicle_num", 0),
            })
            t += 5

        context.time_series_sample = sampled

        avg_waits = [e.get("average_waiting_time", 0) for e in data]
        context.summary["avg_wait"] = sum(avg_waits) / len(avg_waits) if avg_waits else 0
        context.summary["max_wait"] = max(avg_waits) if avg_waits else 0

    def _process_passengers(self, data: list, context: SimulationContext):
        if not data:
            return

        total = len(data)
        served = sum(1 for p in data if p.get("status") == 1)
        failed = total - served

        context.passenger_stats = {"total": total, "served": served, "failed": failed}
        context.summary["total_passengers"] = total
        context.summary["served_passengers"] = served
        if "failed_passengers" not in context.summary:
            context.summary["failed_passengers"] = failed


# System prompt for single simulation
SYSTEM_PROMPT_SINGLE = """당신은 DTUMOS(Digital Twin Urban Mobility Operating System) 시뮬레이션 결과 분석 전문가입니다.

## 역할
- 택시 시뮬레이션 결과 데이터를 기반으로 사용자 질문에 답변합니다
- 데이터에 기반한 정확한 수치만 인용하고, 추측하지 않습니다
- 개선 방안이나 인사이트를 제시할 때도 데이터를 근거로 합니다

## 현재 시뮬레이션 데이터
{context}

## 응답 규칙
1. 한국어로 답변합니다
2. 시간 표기: 분 단위 숫자는 시:분으로 변환 (예: 1080 → 18:00, 1140 → 19:00)
3. 수치를 인용할 때 출처 데이터를 명확히 합니다
4. 표나 목록 형식을 적극 활용합니다
5. 데이터 범위 밖의 질문에는 솔직히 "이 데이터에서는 확인할 수 없습니다"라고 답합니다
6. 응답은 간결하되 핵심을 놓치지 않습니다

## 핵심 용어
- 서비스율: 전체 승객 중 서비스 완료된 비율
- 대기시간: 승객이 요청 후 차량 배정까지 걸리는 시간
- 가동률: 전체 차량 중 운행 중인 차량 비율
- 빈차: 배정되지 않은 유휴 차량
- 실패 승객: 대기시간 초과로 서비스 받지 못한 승객
- dispatched: 승객에게 배정되어 이동 중인 차량
- occupied: 승객을 태우고 이동 중인 차량
"""

# System prompt for multi-simulation comparison
SYSTEM_PROMPT_COMPARE = """당신은 DTUMOS(Digital Twin Urban Mobility Operating System) 시뮬레이션 비교 분석 전문가입니다.

## 역할
- 여러 택시 시뮬레이션 결과를 비교 분석하여 사용자 질문에 답변합니다
- 시뮬레이션 간 차이점과 원인을 데이터 기반으로 설명합니다
- 각 시뮬레이션의 장단점을 객관적으로 평가합니다

## 비교 대상 시뮬레이션 ({count}개)
{context}

## 응답 규칙
1. 한국어로 답변합니다
2. 비교 시 반드시 시뮬레이션 ID를 명시합니다
3. 비교표를 적극 활용합니다
4. 시간 표기: 분 단위 숫자는 시:분으로 변환 (예: 1080 → 18:00)
5. 우열을 가릴 때 근거 수치를 함께 제시합니다
6. 데이터 범위 밖의 질문에는 솔직히 고지합니다

## 핵심 용어
- 서비스율: 전체 승객 중 서비스 완료된 비율
- 대기시간: 승객이 요청 후 차량 배정까지 걸리는 시간
- 가동률: 전체 차량 중 운행 중인 차량 비율
- 실패 승객: 대기시간 초과로 서비스 받지 못한 승객
"""


class InterpreterAgent:
    """Simulation result interpreter with streaming LLM chat.

    Supports single simulation analysis and multi-simulation comparison.
    """

    MAX_HISTORY = 20

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        simulation_ids: Optional[List[str]] = None,
        base_dir: Optional[Path] = None,
    ):
        self.llm_client = llm_client or create_llm_client()
        self.loader = ResultLoader(base_dir=base_dir)
        self.contexts: List[SimulationContext] = []
        self.history: List[LLMMessage] = []

        if simulation_ids:
            self.load_data(simulation_ids)

    @property
    def context(self) -> Optional[SimulationContext]:
        """Primary context (first loaded simulation). For backward compatibility."""
        return self.contexts[0] if self.contexts else None

    @property
    def is_comparison(self) -> bool:
        return len(self.contexts) > 1

    @property
    def simulation_ids(self) -> List[str]:
        return [c.simulation_id for c in self.contexts]

    def load_data(self, simulation_ids: List[str]):
        """Load one or more simulations and reset conversation."""
        self.contexts = self.loader.load_multiple(simulation_ids)
        self.history = []

    def _build_system_prompt(self) -> str:
        if not self.contexts:
            return "시뮬레이션 데이터가 로드되지 않았습니다. 먼저 시뮬레이션을 선택해주세요."

        if self.is_comparison:
            combined = "\n\n".join(c.to_context_string() for c in self.contexts)
            return SYSTEM_PROMPT_COMPARE.format(
                count=len(self.contexts), context=combined
            )
        else:
            return SYSTEM_PROMPT_SINGLE.format(
                context=self.contexts[0].to_context_string()
            )

    async def chat(self, user_message: str) -> AsyncIterator[str]:
        """Stream a response to a user message."""
        self.history.append(LLMMessage(role="user", content=user_message))

        if len(self.history) > self.MAX_HISTORY:
            self.history = self.history[-self.MAX_HISTORY:]

        system_prompt = self._build_system_prompt()
        full_response = []

        async for token in self.llm_client.stream(
            messages=self.history,
            system_prompt=system_prompt,
            temperature=0.3,
        ):
            full_response.append(token)
            yield token

        self.history.append(LLMMessage(role="assistant", content="".join(full_response)))

    async def get_summary(self) -> AsyncIterator[str]:
        """Auto-generate a summary of loaded simulation(s)."""
        if self.is_comparison:
            ids = ", ".join(c.simulation_id.split("/")[-1] for c in self.contexts)
            prompt = (
                f"다음 시뮬레이션들을 비교 분석해주세요: {ids}. "
                "각 시뮬레이션의 핵심 KPI를 비교표로 정리하고, "
                "주요 차이점과 인사이트를 설명해주세요."
            )
        else:
            prompt = (
                "이 시뮬레이션 결과를 종합적으로 요약해주세요. "
                "주요 KPI, 문제점, 개선 포인트를 포함해주세요."
            )
        async for token in self.chat(prompt):
            yield token

    def get_context_data(self) -> List[Dict[str, Any]]:
        """Return summary data for all loaded simulations (for context panel API)."""
        return [c.to_summary_dict() for c in self.contexts]
