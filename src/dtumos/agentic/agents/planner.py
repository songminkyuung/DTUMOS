"""
Planner Agent for DTUMOS Agentic AI System.

The Planner agent:
1. Parses user's natural language request
2. Extracts optimization objective and constraints
3. Determines algorithm type (dispatch, relocation, multimodal)
4. Creates execution plan with approach selection
5. Prepares simulation configuration
"""

from typing import Dict, Any, Optional, List
import re
import logging

from dtumos.agentic.state import DTUMOSState, WorkflowPhase, PlannerOutput

logger = logging.getLogger(__name__)


class PlannerAgent:
    """
    Agent for planning simulation and optimization workflows.

    Parses natural language requests and creates structured execution plans.
    Can use LLM for complex request parsing or rule-based for simple cases.
    """

    # Keywords for algorithm type detection
    DISPATCH_KEYWORDS = [
        "dispatch", "assign", "match", "pickup", "wait time", "ride",
        "passenger", "request", "vehicle assignment"
    ]
    RELOCATION_KEYWORDS = [
        "relocate", "reposition", "idle", "demand", "coverage",
        "empty vehicle", "proactive", "anticipatory"
    ]
    MULTIMODAL_KEYWORDS = [
        "multimodal", "transit", "bus", "subway", "transfer",
        "route planning", "trip", "journey", "mode choice"
    ]

    # Keywords for constraint detection
    CONSTRAINT_PATTERNS = {
        "max_pickup_time": [
            r"pickup\s*(?:time|within)\s*(\d+)\s*(?:min|minute|sec|second)?",
            r"wait\s*(?:time|within)\s*(\d+)\s*(?:min|minute)?",
            r"(\d+)\s*(?:min|minute)\s*(?:max|maximum)\s*(?:wait|pickup)",
        ],
        "max_distance": [
            r"(?:within|max|maximum)\s*(\d+(?:\.\d+)?)\s*(?:km|kilometer)",
            r"(\d+(?:\.\d+)?)\s*(?:km|kilometer)\s*(?:max|maximum)",
        ],
        "utilization": [
            r"utilization\s*(?:above|over|at least|>=?)\s*(\d+)%",
            r"(\d+)%\s*utilization",
        ],
        "balance": [
            r"balance", r"even\s*distribution", r"fair",
        ],
    }

    # Approach selection based on keywords
    APPROACH_KEYWORDS = {
        "optimal": ["optimal", "best", "minimize", "maximize", "ortools"],
        "greedy": ["greedy", "fast", "quick", "simple", "nearest"],
        "balanced": ["balanced", "fair", "even", "distributed"],
        "priority": ["priority", "urgent", "important", "zone"],
    }

    def __init__(self, llm_client: Optional[Any] = None):
        """
        Initialize Planner agent.

        Args:
            llm_client: Optional LLM client for complex parsing
        """
        self.llm_client = llm_client

    async def plan(self, state: DTUMOSState) -> DTUMOSState:
        """
        Process user request and create execution plan.

        Args:
            state: Current workflow state

        Returns:
            Updated state with plan
        """
        user_request = state.get("user_request", "")

        if not user_request:
            state["errors"].append("No user request provided")
            state["phase"] = WorkflowPhase.FAILED
            return state

        # Parse request
        if self.llm_client:
            output = await self._plan_with_llm(user_request)
        else:
            output = self._plan_rule_based(user_request)

        # Update state
        state["objective"] = output.objective
        state["constraints"] = output.constraints
        state["algorithm_type"] = output.algorithm_type
        state["plan"] = output.plan
        state["selected_approach"] = output.approach
        state["configuration"] = output.configuration
        state["phase"] = WorkflowPhase.DESIGNING

        state["messages"].append({
            "role": "planner",
            "content": f"Plan created: {output.algorithm_type} algorithm with {output.approach} approach",
        })

        return state

    def _plan_rule_based(self, request: str) -> PlannerOutput:
        """Parse request using rule-based approach."""
        request_lower = request.lower()

        # Detect algorithm type
        algorithm_type = self._detect_algorithm_type(request_lower)

        # Extract objective
        objective = self._extract_objective(request_lower)

        # Extract constraints
        constraints = self._extract_constraints(request_lower)

        # Select approach
        approach = self._select_approach(request_lower)

        # Build configuration
        configuration = self._build_configuration(
            algorithm_type, objective, constraints, request_lower
        )

        # Build plan
        plan = {
            "steps": [
                {"action": "parse_request", "status": "completed"},
                {"action": "generate_algorithm", "status": "pending"},
                {"action": "run_simulation", "status": "pending"},
                {"action": "analyze_results", "status": "pending"},
            ],
            "algorithm_type": algorithm_type,
            "approach": approach,
            "objective": objective,
            "constraints": constraints,
        }

        return PlannerOutput(
            plan=plan,
            objective=objective,
            constraints=constraints,
            algorithm_type=algorithm_type,
            approach=approach,
            configuration=configuration,
        )

    async def _plan_with_llm(self, request: str) -> PlannerOutput:
        """Parse request using LLM."""
        prompt = f"""Analyze this mobility simulation request and extract:

Request: "{request}"

Provide a JSON response with:
{{
    "objective": "clear optimization objective",
    "constraints": ["list", "of", "constraints"],
    "algorithm_type": "dispatch|relocation|multimodal",
    "approach": "optimal|greedy|balanced|priority",
    "configuration": {{
        "taxis": 100,
        "time_range": [1080, 1440],
        "region": "default"
    }}
}}

Only respond with valid JSON, no explanation.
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

            return PlannerOutput(
                plan={
                    "steps": [
                        {"action": "parse_request", "status": "completed"},
                        {"action": "generate_algorithm", "status": "pending"},
                        {"action": "run_simulation", "status": "pending"},
                        {"action": "analyze_results", "status": "pending"},
                    ],
                    **result,
                },
                objective=result.get("objective", ""),
                constraints=result.get("constraints", []),
                algorithm_type=result.get("algorithm_type", "dispatch"),
                approach=result.get("approach", "greedy"),
                configuration=result.get("configuration", {}),
            )

        except Exception as e:
            logger.warning(f"LLM parsing failed, falling back to rule-based: {e}")
            return self._plan_rule_based(request)

    def _detect_algorithm_type(self, request: str) -> str:
        """Detect algorithm type from request."""
        # Count keyword matches
        dispatch_score = sum(1 for kw in self.DISPATCH_KEYWORDS if kw in request)
        relocation_score = sum(1 for kw in self.RELOCATION_KEYWORDS if kw in request)
        multimodal_score = sum(1 for kw in self.MULTIMODAL_KEYWORDS if kw in request)

        scores = {
            "dispatch": dispatch_score,
            "relocation": relocation_score,
            "multimodal": multimodal_score,
        }

        # Default to dispatch if no clear winner
        max_score = max(scores.values())
        if max_score == 0:
            return "dispatch"

        return max(scores, key=scores.get)

    def _extract_objective(self, request: str) -> str:
        """Extract optimization objective from request."""
        # Look for common objective patterns
        objectives = []

        if any(kw in request for kw in ["minimize", "reduce", "lower", "decrease"]):
            if "wait" in request:
                objectives.append("minimize wait time")
            if "distance" in request:
                objectives.append("minimize distance")
            if "cost" in request:
                objectives.append("minimize cost")
            if "time" in request and "wait" not in request:
                objectives.append("minimize travel time")

        if any(kw in request for kw in ["maximize", "increase", "improve"]):
            if "utilization" in request:
                objectives.append("maximize utilization")
            if "coverage" in request:
                objectives.append("maximize coverage")
            if "throughput" in request or "served" in request:
                objectives.append("maximize throughput")

        if not objectives:
            # Default objective based on algorithm type
            if "relocation" in request:
                objectives.append("improve demand coverage")
            elif "multimodal" in request:
                objectives.append("minimize total trip time")
            else:
                objectives.append("minimize average pickup time")

        return " and ".join(objectives)

    def _extract_constraints(self, request: str) -> List[str]:
        """Extract constraints from request."""
        constraints = []

        for constraint_type, patterns in self.CONSTRAINT_PATTERNS.items():
            for pattern in patterns:
                match = re.search(pattern, request)
                if match:
                    if match.groups():
                        value = match.group(1)
                        constraints.append(f"{constraint_type}: {value}")
                    else:
                        constraints.append(constraint_type)
                    break

        return constraints

    def _select_approach(self, request: str) -> str:
        """Select algorithm approach based on request."""
        for approach, keywords in self.APPROACH_KEYWORDS.items():
            if any(kw in request for kw in keywords):
                return approach
        return "greedy"  # Default

    def _build_configuration(
        self,
        algorithm_type: str,
        objective: str,
        constraints: List[str],
        request: str,
    ) -> Dict[str, Any]:
        """Build simulation configuration."""
        config = {
            "taxis": 100,
            "time_range": [1080, 1440],  # 18:00-24:00
            "dispatch_mode": "in_order",
            "region": "Seongnam, South Korea",
            "algorithm_type": algorithm_type,
        }

        # Extract numbers from request
        taxi_match = re.search(r"(\d+)\s*(?:taxi|vehicle|car)s?", request)
        if taxi_match:
            config["taxis"] = int(taxi_match.group(1))

        # Look for time mentions
        time_match = re.search(r"(\d{1,2}):?(\d{2})?\s*(?:to|-)\s*(\d{1,2}):?(\d{2})?", request)
        if time_match:
            start_h = int(time_match.group(1))
            end_h = int(time_match.group(3))
            config["time_range"] = [start_h * 60, end_h * 60]

        # Set dispatch mode based on approach
        if "ortools" in request or "optimal" in request:
            config["dispatch_mode"] = "ortools"

        return config
