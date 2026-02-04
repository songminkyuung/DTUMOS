# /simulate

Run a DTUMOS simulation from natural language description.

## Usage
```
/simulate <natural language description>
```

## Examples
```
/simulate 성남시에서 택시 200대로 저녁 6시부터 자정까지
/simulate 100 taxis in Seongnam from 18:00 to 24:00 with ortools dispatch
/simulate quick test with 50 vehicles using fast routing
```

## Parameters Extracted
- **region**: Target area (default: Seongnam, South Korea)
- **taxis**: Number of vehicles
- **time_range**: Start and end time
- **dispatch_mode**: in_order (default) or ortools
- **fast_routing**: Use straight-line routing for speed

## Steps
1. Parse the natural language request to extract parameters
2. Call the MCP `run_simulation` tool or use CLI `dtumos run`
3. Display simulation results summary
4. Optionally show insights and recommendations

## Output
Returns simulation ID, success rate, failed passengers, and key metrics.

## Implementation

When this skill is invoked, parse the user's request and run:

```python
# Parse parameters from request
params = {
    "taxis": 100,  # Extract from "N taxis" or "N vehicles"
    "time_start": 1080,  # Extract from time mention (e.g., "6pm" -> 1080)
    "time_end": 1440,  # Extract from end time
    "dispatch_mode": "in_order",  # "ortools" if mentioned
    "fast_routing": False  # True if "fast" or "quick" mentioned
}

# Run via CLI
dtumos run --taxis {taxis} --time {time_start}-{time_end} --dispatch {dispatch_mode}

# Or via MCP
mcp.call_tool("run_simulation", params)
```
