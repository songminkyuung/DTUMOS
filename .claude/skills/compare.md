# /compare

Compare simulation results or run A/B experiments.

## Usage
```
/compare <simulation_a> <simulation_b>
/compare algorithms in_order ortools
/compare experiments with 100 vs 200 taxis
```

## Examples
```
/compare simulation_15 simulation_16
/compare in_order vs ortools with 150 taxis
/compare the last two simulations
```

## Modes

### 1. Compare Existing Simulations
Compare two completed simulation results.

```
/compare simulation_15 simulation_16
```

Output:
- Side-by-side metrics comparison
- Percentage differences
- Winner determination
- Insights on what made the difference

### 2. Run A/B Experiment
Run fresh simulations to compare algorithms.

```
/compare algorithms in_order ortools
```

Output:
- Run both algorithms with same parameters
- Compare results
- Statistical analysis

### 3. Parameter Sweep
Compare different configurations.

```
/compare taxis 50 100 200
```

## Implementation

```python
# Compare existing simulations via MCP
mcp.call_tool("compare_simulations", {
    "simulation_a": "simulation_15",
    "simulation_b": "simulation_16"
})

# Run A/B experiment via MCP
mcp.call_tool("run_experiment", {
    "name": "dispatch_comparison",
    "algorithms": ["in_order", "ortools"],
    "taxis": 100,
    "time_start": 1080,
    "time_end": 1440
})

# Via CLI
dtumos run --dispatch in_order --taxis 100
dtumos run --dispatch ortools --taxis 100
# Then compare results
```

## Output Format
```json
{
  "comparison": {
    "winner": "ortools",
    "metrics_diff": {
      "success_rate": {"a": 0.92, "b": 0.98, "diff": "+6.5%"},
      "avg_wait_time": {"a": 8.5, "b": 5.2, "diff": "-39%"},
      "utilization": {"a": 0.65, "b": 0.72, "diff": "+11%"}
    },
    "explanation": "ortools provides optimal matching, reducing failures"
  }
}
```

## Metrics Compared
- **success_rate**: Percentage of passengers served
- **failed_passengers**: Number who couldn't get a ride
- **avg_wait_time**: Average pickup wait time
- **utilization_rate**: Fleet utilization percentage
- **total_distance**: Total distance traveled
