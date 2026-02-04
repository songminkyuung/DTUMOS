"""
Designer Agent for DTUMOS Agentic AI System.

The Designer agent:
1. Takes objective and constraints from planner
2. Generates algorithm code using templates/LLM
3. Validates generated code
4. Iterates on improvements based on analysis
"""

from typing import Dict, Any, Optional, List
import logging

from dtumos.agentic.state import DTUMOSState, WorkflowPhase, DesignerOutput
from dtumos.agentic.generator import AlgorithmGenerator
from dtumos.agentic.validator import CodeValidator

logger = logging.getLogger(__name__)


class DesignerAgent:
    """
    Agent for designing and generating algorithm code.

    Can use:
    - Template-based generation (fast, deterministic)
    - LLM-based generation (flexible, requires API)
    """

    def __init__(
        self,
        llm_client: Optional[Any] = None,
        use_templates: bool = True,
    ):
        """
        Initialize Designer agent.

        Args:
            llm_client: Optional LLM client for code generation
            use_templates: Use template-based generation as fallback
        """
        self.llm_client = llm_client
        self.use_templates = use_templates
        self.generator = AlgorithmGenerator(llm_client=llm_client)
        self.validator = CodeValidator()

    async def design(self, state: DTUMOSState) -> DTUMOSState:
        """
        Generate algorithm code based on plan.

        Args:
            state: Current workflow state

        Returns:
            Updated state with generated algorithm
        """
        algorithm_type = state.get("algorithm_type", "dispatch")
        objective = state.get("objective", "minimize wait time")
        constraints = state.get("constraints", [])
        approach = state.get("selected_approach", "greedy")
        iteration = state.get("iteration", 0)

        # Generate algorithm name
        name = self._generate_name(algorithm_type, objective, iteration)

        # Check if this is a refinement iteration
        if iteration > 0 and state.get("analysis"):
            # Incorporate analysis feedback
            hints = self._extract_improvement_hints(state.get("analysis", ""))
        else:
            hints = None

        try:
            # Generate code
            result = await self.generator.generate(
                algorithm_type=algorithm_type,
                objective=objective,
                constraints=constraints,
                name=name,
                hints=hints,
            )

            if result.success:
                output = DesignerOutput(
                    algorithm_code=result.code,
                    algorithm_name=result.algorithm_name,
                    validation_passed=True,
                )
            else:
                output = DesignerOutput(
                    algorithm_code="",
                    algorithm_name=name,
                    validation_passed=False,
                    validation_errors=[result.error or "Generation failed"],
                )

        except Exception as e:
            logger.error(f"Algorithm generation failed: {e}")
            output = DesignerOutput(
                algorithm_code="",
                algorithm_name=name,
                validation_passed=False,
                validation_errors=[str(e)],
            )

        # Update state
        if output.validation_passed:
            state["algorithm_code"] = output.algorithm_code
            state["algorithm_name"] = output.algorithm_name
            state["validation_result"] = {"passed": True}
            state["phase"] = WorkflowPhase.SIMULATING

            state["messages"].append({
                "role": "designer",
                "content": f"Generated algorithm: {output.algorithm_name}",
            })
        else:
            state["validation_result"] = {
                "passed": False,
                "errors": output.validation_errors,
            }
            state["errors"].extend(output.validation_errors)

            # Try fallback to built-in algorithm
            fallback = self._get_fallback_algorithm(algorithm_type, approach)
            if fallback:
                state["algorithm_code"] = fallback["code"]
                state["algorithm_name"] = fallback["name"]
                state["phase"] = WorkflowPhase.SIMULATING
                state["messages"].append({
                    "role": "designer",
                    "content": f"Using fallback algorithm: {fallback['name']}",
                })
            else:
                state["phase"] = WorkflowPhase.FAILED

        return state

    def _generate_name(
        self,
        algorithm_type: str,
        objective: str,
        iteration: int,
    ) -> str:
        """Generate algorithm name."""
        # Extract key words
        words = objective.lower().split()
        keywords = [w.capitalize() for w in words if len(w) > 3][:2]

        suffix = {
            "dispatch": "Dispatcher",
            "relocation": "Relocator",
            "multimodal": "Planner",
        }.get(algorithm_type, "Algorithm")

        name = "".join(keywords) + suffix
        if iteration > 0:
            name += f"V{iteration + 1}"

        return name

    def _extract_improvement_hints(self, analysis: str) -> str:
        """Extract improvement hints from analysis."""
        hints = []

        analysis_lower = analysis.lower()

        # Look for improvement suggestions
        if "pickup time" in analysis_lower or "wait time" in analysis_lower:
            if "high" in analysis_lower or "increase" in analysis_lower:
                hints.append("Prioritize nearby vehicles to reduce pickup time")

        if "utilization" in analysis_lower:
            if "low" in analysis_lower:
                hints.append("Balance load across vehicles to improve utilization")

        if "failed" in analysis_lower or "unserved" in analysis_lower:
            hints.append("Increase assignment radius or use optimal matching")

        return "; ".join(hints) if hints else None

    def _get_fallback_algorithm(
        self,
        algorithm_type: str,
        approach: str,
    ) -> Optional[Dict[str, Any]]:
        """Get fallback built-in algorithm."""
        from dtumos.agentic.builtins import (
            FIFODispatcher,
            NearestDispatcher,
            ORToolsDispatcher,
            DemandBasedRelocator,
            SimpleMultimodalPlanner,
        )
        import inspect

        if algorithm_type == "dispatch":
            if approach == "optimal":
                algo = ORToolsDispatcher
            elif approach == "fifo":
                algo = FIFODispatcher
            else:
                algo = NearestDispatcher
        elif algorithm_type == "relocation":
            algo = DemandBasedRelocator
        elif algorithm_type == "multimodal":
            algo = SimpleMultimodalPlanner
        else:
            return None

        # Get source code
        try:
            source = inspect.getsource(algo)
            return {
                "name": algo.__name__,
                "code": source,
            }
        except Exception:
            return None

    async def refine(
        self,
        state: DTUMOSState,
        improvements: List[str],
    ) -> DTUMOSState:
        """
        Refine algorithm based on feedback.

        Args:
            state: Current state
            improvements: List of improvement suggestions

        Returns:
            Updated state with refined algorithm
        """
        # Increment iteration
        state["iteration"] = state.get("iteration", 0) + 1

        # Add improvements to constraints
        current_constraints = state.get("constraints", [])
        state["constraints"] = current_constraints + improvements

        # Re-run design with updated constraints
        return await self.design(state)
