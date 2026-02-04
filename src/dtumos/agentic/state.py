"""
LangGraph State Definitions for DTUMOS Agentic AI System.

Defines the state that flows through the agent workflow:
- DTUMOSState: Main workflow state
- PlannerState: Planning agent state
- DesignerState: Algorithm design state
- SimulatorState: Simulation execution state
- AnalyzerState: Analysis state

Usage:
    from dtumos.agentic.state import DTUMOSState

    state = DTUMOSState(
        user_request="optimize dispatch for low wait times",
        iteration=0,
    )
"""

from typing import TypedDict, List, Dict, Any, Optional, Annotated
from dataclasses import dataclass, field
from enum import Enum
import operator


class WorkflowPhase(str, Enum):
    """Current phase in the agent workflow."""
    PLANNING = "planning"
    DESIGNING = "designing"
    SIMULATING = "simulating"
    ANALYZING = "analyzing"
    ITERATING = "iterating"
    COMPLETED = "completed"
    FAILED = "failed"


class DTUMOSState(TypedDict, total=False):
    """
    Main state for the DTUMOS agentic workflow.

    This state is passed between agents in the LangGraph workflow.
    Each agent updates relevant fields based on its processing.
    """

    # =========== User Input ===========
    user_request: str  # Original user request
    objective: str  # Parsed optimization objective
    constraints: List[str]  # Parsed constraints
    algorithm_type: str  # "dispatch", "relocation", "multimodal"

    # =========== Planning ===========
    plan: Dict[str, Any]  # Generated plan
    selected_approach: str  # Chosen approach (e.g., "greedy", "optimal")
    configuration: Dict[str, Any]  # Simulation configuration

    # =========== Algorithm Design ===========
    algorithm_code: str  # Generated algorithm code
    algorithm_name: str  # Algorithm name
    algorithm_version: str  # Version string
    validation_result: Dict[str, Any]  # Code validation result

    # =========== Simulation ===========
    simulation_id: str  # Current simulation ID
    simulation_config: Dict[str, Any]  # Simulation parameters
    simulation_status: str  # "pending", "running", "completed", "failed"

    # =========== Results ===========
    simulation_results: Annotated[List[Dict[str, Any]], operator.add]  # Accumulating results
    current_metrics: Dict[str, float]  # Latest metrics
    best_metrics: Dict[str, float]  # Best metrics so far
    best_algorithm: str  # Best algorithm code so far

    # =========== Analysis ===========
    analysis: str  # Analysis text
    insights: List[str]  # Key insights
    recommendations: List[str]  # Recommendations

    # =========== Workflow Control ===========
    phase: WorkflowPhase  # Current workflow phase
    iteration: int  # Current iteration count
    max_iterations: int  # Maximum iterations allowed
    should_continue: bool  # Whether to continue iterating

    # =========== Errors & Messages ===========
    errors: Annotated[List[str], operator.add]  # Accumulated errors
    messages: Annotated[List[Dict[str, str]], operator.add]  # Agent messages


@dataclass
class PlannerOutput:
    """Output from the Planner agent."""
    plan: Dict[str, Any]
    objective: str
    constraints: List[str]
    algorithm_type: str
    approach: str
    configuration: Dict[str, Any]


@dataclass
class DesignerOutput:
    """Output from the Designer agent."""
    algorithm_code: str
    algorithm_name: str
    validation_passed: bool
    validation_errors: List[str] = field(default_factory=list)


@dataclass
class SimulatorOutput:
    """Output from the Simulator agent."""
    simulation_id: str
    status: str
    metrics: Dict[str, float]
    raw_results: Optional[Dict[str, Any]] = None


@dataclass
class AnalyzerOutput:
    """Output from the Analyzer agent."""
    analysis: str
    insights: List[str]
    recommendations: List[str]
    should_iterate: bool
    improvement_suggestions: Optional[str] = None


def create_initial_state(
    user_request: str,
    max_iterations: int = 5,
) -> DTUMOSState:
    """
    Create initial workflow state.

    Args:
        user_request: User's natural language request
        max_iterations: Maximum optimization iterations

    Returns:
        Initialized DTUMOSState
    """
    return DTUMOSState(
        user_request=user_request,
        objective="",
        constraints=[],
        algorithm_type="dispatch",
        plan={},
        selected_approach="",
        configuration={},
        algorithm_code="",
        algorithm_name="",
        algorithm_version="1.0.0",
        validation_result={},
        simulation_id="",
        simulation_config={},
        simulation_status="pending",
        simulation_results=[],
        current_metrics={},
        best_metrics={},
        best_algorithm="",
        analysis="",
        insights=[],
        recommendations=[],
        phase=WorkflowPhase.PLANNING,
        iteration=0,
        max_iterations=max_iterations,
        should_continue=True,
        errors=[],
        messages=[],
    )


def get_phase_description(phase: WorkflowPhase) -> str:
    """Get human-readable description of workflow phase."""
    descriptions = {
        WorkflowPhase.PLANNING: "Understanding requirements and planning approach",
        WorkflowPhase.DESIGNING: "Generating algorithm code",
        WorkflowPhase.SIMULATING: "Running simulation with generated algorithm",
        WorkflowPhase.ANALYZING: "Analyzing results and identifying improvements",
        WorkflowPhase.ITERATING: "Refining algorithm based on analysis",
        WorkflowPhase.COMPLETED: "Workflow completed successfully",
        WorkflowPhase.FAILED: "Workflow failed",
    }
    return descriptions.get(phase, "Unknown phase")


def should_terminate(state: DTUMOSState) -> bool:
    """Check if workflow should terminate."""
    # Check explicit termination conditions
    if state.get("phase") in [WorkflowPhase.COMPLETED, WorkflowPhase.FAILED]:
        return True

    # Check iteration limit
    if state.get("iteration", 0) >= state.get("max_iterations", 5):
        return True

    # Check if user requested stop
    if not state.get("should_continue", True):
        return True

    return False


def update_state_phase(state: DTUMOSState, phase: WorkflowPhase) -> DTUMOSState:
    """Update state with new phase."""
    state["phase"] = phase
    state["messages"].append({
        "role": "system",
        "content": f"Transitioning to phase: {get_phase_description(phase)}",
    })
    return state
