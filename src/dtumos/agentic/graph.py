"""
LangGraph Workflow for DTUMOS Agentic AI System.

Defines the state machine for the agentic optimization workflow:
    Plan → Design → Simulate → Analyze → (Iterate or Complete)

Usage:
    from dtumos.agentic.graph import create_dtumos_graph, run_optimization

    # Create and run graph
    graph = create_dtumos_graph()
    result = await graph.ainvoke({"user_request": "optimize dispatch..."})

    # Convenience function
    result = await run_optimization("minimize wait time with 200 taxis")
"""

from typing import Dict, Any, Optional, Literal
import logging

from dtumos.agentic.state import (
    DTUMOSState,
    WorkflowPhase,
    create_initial_state,
    should_terminate,
)
from dtumos.agentic.agents import (
    PlannerAgent,
    DesignerAgent,
    SimulatorAgent,
    AnalyzerAgent,
)

logger = logging.getLogger(__name__)

# Try to import langgraph, provide fallback if not available
try:
    from langgraph.graph import StateGraph, END
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    logger.warning("langgraph not installed. Using fallback workflow.")


def create_dtumos_graph(
    llm_client: Optional[Any] = None,
    fast_mode: bool = True,
) -> Any:
    """
    Create the DTUMOS agentic workflow graph.

    Args:
        llm_client: Optional LLM client for agents
        fast_mode: Use fast routing in simulations

    Returns:
        Compiled LangGraph StateGraph (or FallbackGraph if langgraph not available)
    """
    if not LANGGRAPH_AVAILABLE:
        return FallbackGraph(llm_client=llm_client, fast_mode=fast_mode)

    # Create agents
    planner = PlannerAgent(llm_client=llm_client)
    designer = DesignerAgent(llm_client=llm_client)
    simulator = SimulatorAgent(fast_mode=fast_mode)
    analyzer = AnalyzerAgent(llm_client=llm_client)

    # Create graph
    graph = StateGraph(DTUMOSState)

    # Add nodes
    graph.add_node("plan", planner.plan)
    graph.add_node("design", designer.design)
    graph.add_node("simulate", simulator.simulate)
    graph.add_node("analyze", analyzer.analyze)

    # Add edges
    graph.add_edge("plan", "design")
    graph.add_edge("design", "simulate")
    graph.add_edge("simulate", "analyze")

    # Conditional edge from analyze
    def route_after_analysis(state: DTUMOSState) -> Literal["design", "__end__"]:
        if state.get("phase") == WorkflowPhase.ITERATING:
            return "design"
        return END

    graph.add_conditional_edges(
        "analyze",
        route_after_analysis,
        {
            "design": "design",
            END: END,
        }
    )

    # Set entry point
    graph.set_entry_point("plan")

    return graph.compile()


class FallbackGraph:
    """
    Fallback workflow when langgraph is not available.

    Provides similar interface but runs sequentially.
    """

    def __init__(
        self,
        llm_client: Optional[Any] = None,
        fast_mode: bool = True,
    ):
        self.planner = PlannerAgent(llm_client=llm_client)
        self.designer = DesignerAgent(llm_client=llm_client)
        self.simulator = SimulatorAgent(fast_mode=fast_mode)
        self.analyzer = AnalyzerAgent(llm_client=llm_client)

    async def ainvoke(self, state: DTUMOSState) -> DTUMOSState:
        """Run the workflow asynchronously."""
        # Initialize if needed
        if "phase" not in state:
            state = {**create_initial_state(state.get("user_request", "")), **state}

        max_iterations = state.get("max_iterations", 5)

        for iteration in range(max_iterations):
            state["iteration"] = iteration

            # Plan (only first iteration)
            if iteration == 0:
                state = await self.planner.plan(state)
                if state.get("phase") == WorkflowPhase.FAILED:
                    break

            # Design
            state = await self.designer.design(state)
            if state.get("phase") == WorkflowPhase.FAILED:
                break

            # Simulate
            state = await self.simulator.simulate(state)
            if state.get("phase") == WorkflowPhase.FAILED:
                break

            # Analyze
            state = await self.analyzer.analyze(state)

            # Check termination
            if state.get("phase") in [WorkflowPhase.COMPLETED, WorkflowPhase.FAILED]:
                break

            if not state.get("should_continue", True):
                break

        return state

    def invoke(self, state: DTUMOSState) -> DTUMOSState:
        """Run the workflow synchronously."""
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(self.ainvoke(state))
        finally:
            loop.close()


async def run_optimization(
    request: str,
    llm_client: Optional[Any] = None,
    max_iterations: int = 5,
    fast_mode: bool = True,
) -> Dict[str, Any]:
    """
    Convenience function to run optimization workflow.

    Args:
        request: Natural language optimization request
        llm_client: Optional LLM client
        max_iterations: Maximum optimization iterations
        fast_mode: Use fast routing

    Returns:
        Final state with results
    """
    graph = create_dtumos_graph(llm_client=llm_client, fast_mode=fast_mode)

    initial_state = create_initial_state(request, max_iterations=max_iterations)

    if hasattr(graph, 'ainvoke'):
        result = await graph.ainvoke(initial_state)
    else:
        result = graph.invoke(initial_state)

    return result


def run_optimization_sync(
    request: str,
    llm_client: Optional[Any] = None,
    max_iterations: int = 5,
    fast_mode: bool = True,
) -> Dict[str, Any]:
    """Synchronous version of run_optimization."""
    import asyncio
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(
            run_optimization(request, llm_client, max_iterations, fast_mode)
        )
    finally:
        loop.close()


def get_workflow_summary(state: DTUMOSState) -> str:
    """Get human-readable summary of workflow execution."""
    lines = []

    lines.append(f"Request: {state.get('user_request', 'N/A')}")
    lines.append(f"Status: {state.get('phase', 'unknown')}")
    lines.append(f"Iterations: {state.get('iteration', 0) + 1}")
    lines.append("")

    if state.get("best_metrics"):
        lines.append("Best Results:")
        for key, value in state["best_metrics"].items():
            if isinstance(value, float):
                lines.append(f"  {key}: {value:.2f}")
            else:
                lines.append(f"  {key}: {value}")
        lines.append("")

    if state.get("insights"):
        lines.append("Insights:")
        for insight in state["insights"]:
            lines.append(f"  - {insight}")
        lines.append("")

    if state.get("recommendations"):
        lines.append("Recommendations:")
        for rec in state["recommendations"]:
            lines.append(f"  - {rec}")

    return "\n".join(lines)
