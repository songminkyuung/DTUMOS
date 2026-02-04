# /optimize

Automatically design and optimize algorithms using agentic AI.

## Usage
```
/optimize <optimization goal and constraints>
```

## Examples
```
/optimize minimize wait time while keeping utilization above 70%
/optimize create dispatch algorithm that prioritizes nearby vehicles
/optimize 대기시간 5분 이내로 유지하는 배차 알고리즘
/optimize balanced load distribution across fleet with max 10 min pickup
```

## How It Works
1. **Parse**: Extract optimization objective and constraints
2. **Design**: Generate algorithm code using LLM + templates
3. **Validate**: Check code safety with AST analysis
4. **Simulate**: Test algorithm with simulation
5. **Analyze**: Compare results against objectives
6. **Iterate**: Refine if objectives not met (up to N iterations)

## Parameters
- **objective**: What to optimize (wait time, utilization, coverage, etc.)
- **constraints**: Limits and requirements
- **algorithm_type**: dispatch (default), relocation, multimodal
- **max_iterations**: Maximum refinement cycles (default: 3)

## Output
- Generated algorithm name and code preview
- Simulation results and metrics
- Comparison with baseline
- Insights and recommendations

## Implementation

```python
# Via CLI
dtumos agent "minimize wait time with utilization > 70%"

# Via MCP
mcp.call_tool("optimize_algorithm", {
    "objective": "minimize wait time",
    "constraints": ["utilization > 70%"],
    "algorithm_type": "dispatch",
    "max_iterations": 3
})

# Via Python
from dtumos.agentic.graph import run_optimization

result = await run_optimization(
    request="minimize wait time while keeping utilization above 70%",
    max_iterations=3,
    fast_mode=True
)
```

## Workflow Phases
```
PLANNING → DESIGNING → SIMULATING → ANALYZING → (ITERATING or COMPLETED)
     ↑                                    │
     └────────────────────────────────────┘
```

## Safety
- All generated code is validated before execution
- Forbidden: os, sys, subprocess, eval, exec, open
- Allowed: numpy, pandas, ortools, math, typing
