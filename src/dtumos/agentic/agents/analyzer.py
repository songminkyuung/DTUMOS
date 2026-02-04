"""
Analyzer Agent for DTUMOS Agentic AI System.

The Analyzer agent:
1. Examines simulation results
2. Compares against objectives and constraints
3. Identifies areas for improvement
4. Decides whether to iterate or complete
"""

from typing import Dict, Any, Optional, List
import logging

from dtumos.agentic.state import DTUMOSState, WorkflowPhase, AnalyzerOutput

logger = logging.getLogger(__name__)


class AnalyzerAgent:
    """
    Agent for analyzing simulation results and providing insights.

    Can use:
    - Rule-based analysis (fast, deterministic)
    - LLM-based analysis (rich insights, requires API)
    """

    # Thresholds for metrics evaluation
    THRESHOLDS = {
        "success_rate": {
            "excellent": 0.98,
            "good": 0.95,
            "acceptable": 0.90,
            "poor": 0.80,
        },
        "utilization_rate": {
            "high": 0.80,
            "good": 0.60,
            "acceptable": 0.40,
            "low": 0.20,
        },
        "avg_pickup_time": {  # in minutes
            "excellent": 3,
            "good": 5,
            "acceptable": 8,
            "poor": 12,
        },
    }

    def __init__(
        self,
        llm_client: Optional[Any] = None,
        improvement_threshold: float = 0.05,
    ):
        """
        Initialize Analyzer agent.

        Args:
            llm_client: Optional LLM client for rich analysis
            improvement_threshold: Minimum improvement to continue iterating
        """
        self.llm_client = llm_client
        self.improvement_threshold = improvement_threshold

    async def analyze(self, state: DTUMOSState) -> DTUMOSState:
        """
        Analyze simulation results.

        Args:
            state: Current workflow state

        Returns:
            Updated state with analysis
        """
        metrics = state.get("current_metrics", {})
        objective = state.get("objective", "")
        constraints = state.get("constraints", [])
        iteration = state.get("iteration", 0)
        max_iterations = state.get("max_iterations", 5)

        if not metrics:
            state["errors"].append("No metrics available for analysis")
            state["phase"] = WorkflowPhase.FAILED
            return state

        # Perform analysis
        if self.llm_client:
            output = await self._analyze_with_llm(metrics, objective, constraints)
        else:
            output = self._analyze_rule_based(metrics, objective, constraints)

        # Update state
        state["analysis"] = output.analysis
        state["insights"] = output.insights
        state["recommendations"] = output.recommendations

        # Check if we should iterate
        should_iterate = output.should_iterate
        can_iterate = iteration < max_iterations - 1

        # Check improvement trend
        if len(state.get("simulation_results", [])) >= 2:
            improvement = self._calculate_improvement(state["simulation_results"])
            if improvement < self.improvement_threshold:
                should_iterate = False
                state["messages"].append({
                    "role": "analyzer",
                    "content": f"Stopping: improvement ({improvement:.1%}) below threshold",
                })

        if should_iterate and can_iterate:
            state["phase"] = WorkflowPhase.ITERATING
            state["should_continue"] = True
            state["messages"].append({
                "role": "analyzer",
                "content": f"Iteration {iteration + 1}: {output.analysis[:100]}...",
            })
        else:
            state["phase"] = WorkflowPhase.COMPLETED
            state["should_continue"] = False
            state["messages"].append({
                "role": "analyzer",
                "content": f"Completed: {output.analysis[:100]}...",
            })

        return state

    def _analyze_rule_based(
        self,
        metrics: Dict[str, float],
        objective: str,
        constraints: List[str],
    ) -> AnalyzerOutput:
        """Rule-based analysis."""
        insights = []
        recommendations = []
        should_iterate = False

        # Analyze success rate
        success_rate = metrics.get("success_rate", 0)
        if success_rate >= self.THRESHOLDS["success_rate"]["excellent"]:
            insights.append(f"Excellent service rate: {success_rate:.1%}")
        elif success_rate >= self.THRESHOLDS["success_rate"]["good"]:
            insights.append(f"Good service rate: {success_rate:.1%}")
        elif success_rate >= self.THRESHOLDS["success_rate"]["acceptable"]:
            insights.append(f"Acceptable service rate: {success_rate:.1%}")
            recommendations.append("Consider using optimal matching algorithm")
            should_iterate = True
        else:
            insights.append(f"Low service rate: {success_rate:.1%}")
            recommendations.append("Increase fleet size or improve dispatch algorithm")
            should_iterate = True

        # Analyze utilization
        utilization = metrics.get("utilization_rate", 0)
        if utilization >= self.THRESHOLDS["utilization_rate"]["high"]:
            insights.append(f"High fleet utilization: {utilization:.1%}")
            if success_rate < self.THRESHOLDS["success_rate"]["good"]:
                recommendations.append("Fleet may be undersized for demand")
        elif utilization >= self.THRESHOLDS["utilization_rate"]["good"]:
            insights.append(f"Good fleet utilization: {utilization:.1%}")
        elif utilization >= self.THRESHOLDS["utilization_rate"]["acceptable"]:
            insights.append(f"Moderate fleet utilization: {utilization:.1%}")
            recommendations.append("Consider vehicle relocation to high-demand areas")
            should_iterate = True
        else:
            insights.append(f"Low fleet utilization: {utilization:.1%}")
            recommendations.append("Fleet is oversized or demand is low")

        # Analyze pickup time
        pickup_time = metrics.get("avg_pickup_time", 0)
        if pickup_time > 0:
            if pickup_time <= self.THRESHOLDS["avg_pickup_time"]["excellent"]:
                insights.append(f"Excellent pickup time: {pickup_time:.1f} min")
            elif pickup_time <= self.THRESHOLDS["avg_pickup_time"]["good"]:
                insights.append(f"Good pickup time: {pickup_time:.1f} min")
            elif pickup_time <= self.THRESHOLDS["avg_pickup_time"]["acceptable"]:
                insights.append(f"Acceptable pickup time: {pickup_time:.1f} min")
                recommendations.append("Optimize dispatch for lower wait times")
                should_iterate = True
            else:
                insights.append(f"High pickup time: {pickup_time:.1f} min")
                recommendations.append("Use nearest-vehicle dispatch strategy")
                should_iterate = True

        # Check against constraints
        for constraint in constraints:
            constraint_lower = constraint.lower()
            if "pickup" in constraint_lower or "wait" in constraint_lower:
                # Extract target value if present
                import re
                match = re.search(r"(\d+)", constraint)
                if match:
                    target = float(match.group(1))
                    if pickup_time > target:
                        insights.append(f"Pickup time ({pickup_time:.1f}) exceeds target ({target})")
                        should_iterate = True

            if "utilization" in constraint_lower:
                match = re.search(r"(\d+)", constraint)
                if match:
                    target = float(match.group(1)) / 100
                    if utilization < target:
                        insights.append(f"Utilization ({utilization:.1%}) below target ({target:.0%})")
                        should_iterate = True

        # Build analysis text
        analysis = self._build_analysis_text(metrics, insights, recommendations)

        return AnalyzerOutput(
            analysis=analysis,
            insights=insights,
            recommendations=recommendations,
            should_iterate=should_iterate,
        )

    async def _analyze_with_llm(
        self,
        metrics: Dict[str, float],
        objective: str,
        constraints: List[str],
    ) -> AnalyzerOutput:
        """LLM-based analysis."""
        prompt = f"""Analyze these mobility simulation results:

Metrics:
- Success Rate: {metrics.get('success_rate', 0):.1%}
- Utilization: {metrics.get('utilization_rate', 0):.1%}
- Avg Pickup Time: {metrics.get('avg_pickup_time', 0):.1f} min
- Failed Passengers: {metrics.get('failed_passengers', 0)}

Objective: {objective}
Constraints: {', '.join(constraints) if constraints else 'None specified'}

Provide:
1. Brief analysis (2-3 sentences)
2. 2-3 key insights
3. 1-2 recommendations for improvement
4. Whether to iterate (yes/no)

Format as JSON:
{{
    "analysis": "...",
    "insights": ["...", "..."],
    "recommendations": ["..."],
    "should_iterate": true/false
}}
"""
        try:
            if hasattr(self.llm_client, 'messages'):
                response = await self.llm_client.messages.create(
                    model="claude-3-5-sonnet-20241022",
                    max_tokens=1024,
                    messages=[{"role": "user", "content": prompt}],
                )
                result_text = response.content[0].text
            else:
                result_text = await self.llm_client(prompt)

            import json
            result = json.loads(result_text)

            return AnalyzerOutput(
                analysis=result.get("analysis", ""),
                insights=result.get("insights", []),
                recommendations=result.get("recommendations", []),
                should_iterate=result.get("should_iterate", False),
            )

        except Exception as e:
            logger.warning(f"LLM analysis failed, falling back to rule-based: {e}")
            return self._analyze_rule_based(metrics, objective, constraints)

    def _build_analysis_text(
        self,
        metrics: Dict[str, float],
        insights: List[str],
        recommendations: List[str],
    ) -> str:
        """Build human-readable analysis text."""
        parts = []

        # Summary
        success = metrics.get("success_rate", 0)
        util = metrics.get("utilization_rate", 0)
        parts.append(
            f"Simulation completed with {success:.1%} service rate "
            f"and {util:.1%} fleet utilization."
        )

        # Key insight
        if insights:
            parts.append(f"Key finding: {insights[0]}")

        # Recommendation
        if recommendations:
            parts.append(f"Recommendation: {recommendations[0]}")

        return " ".join(parts)

    def _calculate_improvement(
        self,
        results: List[Dict[str, Any]],
    ) -> float:
        """Calculate improvement between last two iterations."""
        if len(results) < 2:
            return 1.0  # Assume improvement if first iteration

        prev = results[-2].get("metrics", {})
        curr = results[-1].get("metrics", {})

        # Primary metric: success rate
        prev_success = prev.get("success_rate", 0)
        curr_success = curr.get("success_rate", 0)

        if prev_success == 0:
            return 1.0 if curr_success > 0 else 0

        return (curr_success - prev_success) / prev_success


def compare_results(
    results_a: Dict[str, float],
    results_b: Dict[str, float],
) -> Dict[str, Any]:
    """
    Compare two simulation results.

    Args:
        results_a: First result metrics
        results_b: Second result metrics

    Returns:
        Comparison dict with differences and winner
    """
    comparison = {
        "metrics_diff": {},
        "winner": None,
        "explanation": "",
    }

    # Compare each metric
    for key in set(results_a.keys()) | set(results_b.keys()):
        val_a = results_a.get(key, 0)
        val_b = results_b.get(key, 0)
        diff = val_b - val_a
        comparison["metrics_diff"][key] = {
            "a": val_a,
            "b": val_b,
            "diff": diff,
            "percent": (diff / val_a * 100) if val_a != 0 else 0,
        }

    # Determine winner (primary: success rate)
    success_a = results_a.get("success_rate", 0)
    success_b = results_b.get("success_rate", 0)

    if success_b > success_a:
        comparison["winner"] = "b"
        comparison["explanation"] = f"B has higher success rate ({success_b:.1%} vs {success_a:.1%})"
    elif success_a > success_b:
        comparison["winner"] = "a"
        comparison["explanation"] = f"A has higher success rate ({success_a:.1%} vs {success_b:.1%})"
    else:
        # Tie-breaker: utilization
        util_a = results_a.get("utilization_rate", 0)
        util_b = results_b.get("utilization_rate", 0)
        if util_b > util_a:
            comparison["winner"] = "b"
            comparison["explanation"] = "Equal success rate, B has higher utilization"
        elif util_a > util_b:
            comparison["winner"] = "a"
            comparison["explanation"] = "Equal success rate, A has higher utilization"
        else:
            comparison["winner"] = "tie"
            comparison["explanation"] = "Results are equivalent"

    return comparison
