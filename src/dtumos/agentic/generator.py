"""
LLM-based Code Generator for DTUMOS Agentic AI System.

The generator creates algorithm code based on natural language specifications.
It uses templates and patterns to guide the LLM output.

Usage:
    from dtumos.agentic.generator import AlgorithmGenerator

    generator = AlgorithmGenerator()

    # Generate dispatch algorithm
    code = await generator.generate(
        algorithm_type="dispatch",
        objective="minimize average pickup time",
        constraints=["max pickup time 10 minutes", "balance load across vehicles"],
    )

    # Validate and register
    if generator.validate_code(code):
        AlgorithmRegistry.register_generated(code, "MyDispatcher", "dispatch")
"""

import re
import ast
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
import logging

from dtumos.agentic.templates import get_template, TEMPLATES
from dtumos.agentic.templates.dispatch import DISPATCH_PATTERNS
from dtumos.agentic.templates.relocation import RELOCATION_PATTERNS
from dtumos.agentic.templates.multimodal import MULTIMODAL_PATTERNS

logger = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    """Result of code generation."""
    success: bool
    code: str
    algorithm_name: str
    algorithm_type: str
    error: Optional[str] = None
    warnings: List[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


class AlgorithmGenerator:
    """
    Generate algorithm code from natural language specifications.

    Uses LLM to fill in algorithm templates based on:
    - Objective function description
    - Constraints
    - Example patterns

    The generator validates output for:
    - Syntax correctness
    - Safety (no forbidden imports/calls)
    - Proper inheritance from base classes
    """

    # Patterns for each algorithm type
    PATTERNS = {
        "dispatch": DISPATCH_PATTERNS,
        "relocation": RELOCATION_PATTERNS,
        "multimodal": MULTIMODAL_PATTERNS,
    }

    def __init__(
        self,
        llm_client: Optional[Any] = None,
        validate_output: bool = True,
    ):
        """
        Initialize generator.

        Args:
            llm_client: LLM client for code generation (e.g., Claude, GPT)
                       If None, uses template-based generation
            validate_output: Whether to validate generated code
        """
        self.llm_client = llm_client
        self.validate_output = validate_output

    async def generate(
        self,
        algorithm_type: str,
        objective: str,
        constraints: Optional[List[str]] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
        hints: Optional[str] = None,
        use_simple_template: bool = False,
    ) -> GenerationResult:
        """
        Generate algorithm code.

        Args:
            algorithm_type: "dispatch", "relocation", or "multimodal"
            objective: Natural language objective description
            constraints: List of constraint descriptions
            name: Algorithm name (auto-generated if None)
            description: Algorithm description
            hints: Additional hints for generation
            use_simple_template: Use simplified template

        Returns:
            GenerationResult with generated code
        """
        # Generate name if not provided
        if name is None:
            name = self._generate_name(algorithm_type, objective)

        # Get template
        template = get_template(algorithm_type, simple=use_simple_template)

        # Format constraints
        constraints_str = "\n".join(f"- {c}" for c in (constraints or []))

        # Select appropriate pattern
        pattern = self._select_pattern(algorithm_type, objective, constraints or [])

        # Generate code using LLM or template
        if self.llm_client:
            code = await self._generate_with_llm(
                algorithm_type=algorithm_type,
                template=template,
                name=name,
                objective=objective,
                constraints=constraints_str,
                description=description or objective,
                pattern=pattern,
                hints=hints,
            )
        else:
            # Template-based generation (no LLM)
            code = self._generate_from_template(
                algorithm_type=algorithm_type,
                template=template,
                name=name,
                objective=objective,
                constraints=constraints_str,
                description=description or objective,
                pattern=pattern,
            )

        # Validate if requested
        if self.validate_output:
            from dtumos.agentic.validator import CodeValidator
            validator = CodeValidator()
            is_valid, errors = validator.validate(code)

            if not is_valid:
                return GenerationResult(
                    success=False,
                    code=code,
                    algorithm_name=name,
                    algorithm_type=algorithm_type,
                    error=f"Validation failed: {', '.join(errors)}",
                )

        return GenerationResult(
            success=True,
            code=code,
            algorithm_name=name,
            algorithm_type=algorithm_type,
        )

    def generate_sync(
        self,
        algorithm_type: str,
        objective: str,
        constraints: Optional[List[str]] = None,
        name: Optional[str] = None,
        **kwargs,
    ) -> GenerationResult:
        """Synchronous version of generate()."""
        import asyncio

        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(
                self.generate(algorithm_type, objective, constraints, name, **kwargs)
            )
        finally:
            loop.close()

    def _generate_name(self, algorithm_type: str, objective: str) -> str:
        """Generate algorithm name from type and objective."""
        # Extract key words from objective
        words = objective.lower().split()
        keywords = [w for w in words if len(w) > 3 and w not in ["the", "and", "for", "with"]]

        # Capitalize and combine
        name_parts = [w.capitalize() for w in keywords[:2]]
        type_suffix = {
            "dispatch": "Dispatcher",
            "relocation": "Relocator",
            "multimodal": "Planner",
        }.get(algorithm_type, "Algorithm")

        return "".join(name_parts) + type_suffix if name_parts else f"Custom{type_suffix}"

    def _select_pattern(
        self,
        algorithm_type: str,
        objective: str,
        constraints: List[str],
    ) -> str:
        """Select best pattern based on objective and constraints."""
        objective_lower = objective.lower()
        patterns = self.PATTERNS.get(algorithm_type, {})

        # Keyword matching for pattern selection
        if algorithm_type == "dispatch":
            if "fifo" in objective_lower or "first" in objective_lower:
                return patterns.get("fifo", "")
            elif "balance" in objective_lower or "load" in objective_lower:
                return patterns.get("balanced", "")
            elif "zone" in objective_lower:
                return patterns.get("zone_priority", "")
            else:
                return patterns.get("greedy", "")

        elif algorithm_type == "relocation":
            if "uniform" in objective_lower or "even" in objective_lower:
                return patterns.get("uniform", "")
            elif "hotspot" in objective_lower or "high demand" in objective_lower:
                return patterns.get("hotspot", "")
            else:
                return patterns.get("demand_based", "")

        elif algorithm_type == "multimodal":
            if "cost" in objective_lower or "cheap" in objective_lower:
                return patterns.get("minimize_cost", "")
            elif "subway" in objective_lower:
                return patterns.get("taxi_subway_taxi", "")
            else:
                return patterns.get("taxi_only", "")

        return ""

    def _generate_from_template(
        self,
        algorithm_type: str,
        template: str,
        name: str,
        objective: str,
        constraints: str,
        description: str,
        pattern: str,
    ) -> str:
        """Generate code by filling in template with pattern."""
        # Determine code placeholder names based on type
        if algorithm_type == "dispatch":
            code_placeholder = "dispatch_code"
            cost_placeholder = "cost_code"
            placeholders = {
                code_placeholder: pattern or "pass  # TODO: Implement dispatch logic",
                cost_placeholder: "return base_cost",
            }
        elif algorithm_type == "relocation":
            code_placeholder = "relocate_code"
            score_placeholder = "score_code"
            placeholders = {
                code_placeholder: pattern or "pass  # TODO: Implement relocation logic",
                score_placeholder: "return demand / (vehicle_count + 1)",
            }
        elif algorithm_type == "multimodal":
            code_placeholder = "route_code"
            time_placeholder = "time_code"
            cost_placeholder = "cost_code"
            mode_speeds = {
                "taxi": 3.0,
                "bus": 4.0,
                "subway": 2.0,
                "walk": 12.0,
            }
            placeholders = {
                code_placeholder: pattern or "pass  # TODO: Implement routing logic",
                time_placeholder: f"""
        speeds = {mode_speeds}
        return distance * speeds.get(mode, 3.0)
""",
                cost_placeholder: """
        costs = {"taxi": 1000, "bus": 1200, "subway": 1500, "walk": 0}
        return distance * costs.get(mode, 1000)
""",
            }
        else:
            placeholders = {}

        # Fill template
        try:
            code = template.format(
                class_name=name,
                objective=objective,
                constraints=constraints or "None",
                description=description,
                tags=["generated", algorithm_type],
                **placeholders,
            )
        except KeyError as e:
            logger.warning(f"Missing template placeholder: {e}")
            # Try with minimal placeholders
            code = template.format(
                class_name=name,
                objective=objective,
                constraints=constraints or "None",
                description=description,
                tags=["generated"],
                dispatch_code=pattern or "pass",
                relocate_code=pattern or "pass",
                route_code=pattern or "pass",
                cost_code="return base_cost",
                score_code="return demand",
                time_code="return distance * 3",
            )

        return code

    async def _generate_with_llm(
        self,
        algorithm_type: str,
        template: str,
        name: str,
        objective: str,
        constraints: str,
        description: str,
        pattern: str,
        hints: Optional[str] = None,
    ) -> str:
        """Generate code using LLM."""
        # Build prompt
        prompt = self._build_llm_prompt(
            algorithm_type=algorithm_type,
            name=name,
            objective=objective,
            constraints=constraints,
            pattern=pattern,
            hints=hints,
        )

        # Call LLM
        try:
            if hasattr(self.llm_client, 'messages'):
                # Anthropic-style client
                response = await self.llm_client.messages.create(
                    model="claude-3-5-sonnet-20241022",
                    max_tokens=4096,
                    messages=[{"role": "user", "content": prompt}],
                )
                llm_code = response.content[0].text
            elif hasattr(self.llm_client, 'generate'):
                # LangChain-style client
                response = await self.llm_client.generate(prompt)
                llm_code = response
            else:
                # Generic callable
                llm_code = await self.llm_client(prompt)

            # Extract code from response
            code = self._extract_code(llm_code)

            if not code:
                # Fall back to template-based
                return self._generate_from_template(
                    algorithm_type, template, name, objective,
                    constraints, description, pattern,
                )

            return code

        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            # Fall back to template
            return self._generate_from_template(
                algorithm_type, template, name, objective,
                constraints, description, pattern,
            )

    def _build_llm_prompt(
        self,
        algorithm_type: str,
        name: str,
        objective: str,
        constraints: str,
        pattern: str,
        hints: Optional[str] = None,
    ) -> str:
        """Build prompt for LLM code generation."""
        base_class = {
            "dispatch": "DispatchAlgorithm",
            "relocation": "RelocationAlgorithm",
            "multimodal": "MultimodalAlgorithm",
        }.get(algorithm_type, "BaseAlgorithm")

        method_name = {
            "dispatch": "dispatch",
            "relocation": "relocate",
            "multimodal": "route",
        }.get(algorithm_type, "run")

        return f"""You are an expert in transportation optimization algorithms.

Generate a Python algorithm class that:
- Inherits from `{base_class}`
- Implements the `{method_name}` method
- Achieves the objective: {objective}
- Respects these constraints:
{constraints}

Class name: {name}

Here is a reference pattern you can adapt:
```python
{pattern}
```

{f"Additional hints: {hints}" if hints else ""}

Requirements:
1. Use only: numpy, pandas, standard library
2. Do NOT use: os, sys, subprocess, socket, eval, exec, open
3. Keep the code simple and efficient
4. Include proper type hints
5. Handle edge cases (empty inputs, etc.)

Return ONLY the Python code, no explanations.
The code should be complete and runnable.
"""

    def _extract_code(self, llm_response: str) -> Optional[str]:
        """Extract Python code from LLM response."""
        # Try to find code block
        code_block_pattern = r"```(?:python)?\n(.*?)```"
        matches = re.findall(code_block_pattern, llm_response, re.DOTALL)

        if matches:
            return matches[0].strip()

        # Check if entire response is code
        try:
            ast.parse(llm_response)
            return llm_response.strip()
        except SyntaxError:
            pass

        return None
