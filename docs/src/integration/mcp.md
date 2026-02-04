# MCP Server

DTUMOS provides an MCP (Model Context Protocol) server for integration with LLMs like Claude.

## What is MCP?

MCP is a protocol that allows LLMs to interact with external tools and data sources. The DTUMOS MCP server enables Claude to:

- Run simulations with natural language
- Analyze simulation results
- Compare different scenarios
- Get configuration information

## Starting the Server

```bash
# Run the MCP server
dtumos-mcp
```

The server communicates via stdio (standard input/output).

## Available Tools

### run_simulation

Run a taxi simulation with specified parameters.

**Parameters:**
- `taxis` (int): Number of taxis (default: 100)
- `time_start` (int): Start time in minutes (default: 1080)
- `time_end` (int): End time in minutes (default: 1440)
- `dispatch_mode` (string): "in_order" or "ortools"
- `fast_routing` (bool): Use straight-line routing

**Example prompt:**
> "Run a simulation with 200 taxis from 6pm to 8pm"

### list_simulations

List all available simulation results.

**Parameters:**
- `scenario` (string): Filter by scenario name

**Example prompt:**
> "Show me all simulation results"

### get_simulation_summary

Get summary statistics for a simulation.

**Parameters:**
- `simulation_id` (string): Specific simulation ID (optional)

**Example prompt:**
> "What were the results of the last simulation?"

### analyze_simulation

Analyze simulation results and provide insights.

**Parameters:**
- `simulation_id` (string): Simulation to analyze
- `focus` (string): "service_level", "fleet_utilization", "wait_time", or "all"

**Example prompt:**
> "Analyze the fleet utilization of simulation_1"

### compare_simulations

Compare two simulation results.

**Parameters:**
- `simulation_a` (string): First simulation ID
- `simulation_b` (string): Second simulation ID

**Example prompt:**
> "Compare simulation_1 and simulation_2"

### get_config

Get current DTUMOS configuration.

**Example prompt:**
> "What's the current configuration?"

## Resources

The MCP server also provides resources:

- `simulation://{simulation_id}` - Access simulation result data

## Claude Desktop Integration

See [Claude Desktop](./claude-desktop.md) for setup instructions.
