# DTUMOS

**Digital Twin Urban Mobility Operating System**

DTUMOS is a comprehensive digital twin system for simulating and optimizing large-scale urban mobility operations. Built for researchers, urban planners, and mobility service operators, it provides advanced passenger-vehicle matching optimization based on real operational data, along with powerful visualization and analysis capabilities.

## Why DTUMOS?

- **Research-Ready**: Designed for academic research in transportation and urban mobility
- **Real Data Compatible**: Works with actual taxi operation data (GPS traces, trip records)
- **Scalable**: Handles hundreds of vehicles and thousands of passengers
- **Extensible**: Modular architecture for adding new transport modes (bus, subway, rideshare)
- **LLM-Ready**: Built-in MCP server for integration with Claude and other AI assistants

## Key Features

### Simulation Engine
- **Taxi Fleet Simulation**: Simulate taxi operations with configurable fleet sizes (10-1000+ vehicles)
- **Time-based Simulation**: Minute-by-minute simulation with realistic timing
- **Shift Scheduling**: Support for driver shift patterns

### Dispatch Optimization
- **FIFO Dispatch**: Simple first-come-first-served matching
- **OR-Tools Optimization**: Mixed Integer Programming for optimal passenger-vehicle matching
- **Multiple Distance Metrics**: Haversine, street distance, or ETA-based matching

### Visualization & Analysis
- **Real-time Animation**: Interactive deck.gl based trip visualization on Mapbox
- **Analysis Dashboard**: Service level metrics, fleet utilization charts
- **Spatial Analysis**: Pickup/dropoff heatmaps, zone-based analysis

### Integration
- **CLI Interface**: Full-featured command line interface
- **MCP Server**: Connect with Claude Desktop and other LLM applications
- **Python API**: Use directly in your Python projects

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                       DTUMOS v2.0                           │
├─────────────────────────────────────────────────────────────┤
│   CLI (dtumos)   │   MCP Server   │   Python API            │
├─────────────────────────────────────────────────────────────┤
│                      Core Engine                            │
│   ┌────────────┐   ┌────────────┐   ┌────────────┐         │
│   │ Preprocess │ → │ Simulator  │ → │ Analytics  │         │
│   └────────────┘   └────────────┘   └────────────┘         │
├─────────────────────────────────────────────────────────────┤
│   Routing (OSRM)   │   Dispatch (OR-Tools)   │   Cache     │
├─────────────────────────────────────────────────────────────┤
│                Visualization (React + Deck.gl)              │
└─────────────────────────────────────────────────────────────┘
```

## Use Cases

### Academic Research
- Study dispatch algorithm performance
- Analyze fleet sizing strategies
- Evaluate service level impacts

### Urban Planning
- Assess taxi service coverage
- Identify underserved areas
- Plan for demand fluctuations

### Operations Analysis
- Optimize fleet deployment
- Reduce passenger wait times
- Improve vehicle utilization

## Quick Example

```bash
# Install
pip install dtumos

# Run simulation: 200 taxis, 18:00-20:00, optimized dispatch
dtumos run --taxis 200 --time 1080-1200 --dispatch ortools

# Launch visualization
dtumos viz
```

## Project Status

| Component | Status |
|-----------|--------|
| Taxi Mode | Stable |
| CLI | Stable |
| MCP Server | Stable |
| Bus Mode | In Development |
| Subway Mode | In Development |
| Rideshare Mode | Planned |

## Next Steps

- [Installation](./getting-started/installation.md) - Set up DTUMOS on your system
- [Quick Start](./getting-started/quickstart.md) - Run your first simulation
- [CLI Commands](./guide/cli.md) - Learn the command line interface
- [MCP Integration](./integration/mcp.md) - Connect with Claude
