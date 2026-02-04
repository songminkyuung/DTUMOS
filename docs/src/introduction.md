# DTUMOS

**Digital Twin Urban Mobility Operating System**

DTUMOS is a comprehensive digital twin system for simulating and optimizing large-scale urban mobility operations. The system provides advanced passenger-vehicle matching optimization based on real operational data, along with powerful visualization and analysis capabilities.

## Key Features

- **Taxi Fleet Simulation**: Simulate taxi operations with configurable fleet sizes
- **Optimized Dispatch**: OR-Tools based optimal passenger-vehicle matching
- **Real-time Visualization**: Interactive deck.gl based trip animation
- **Analysis Dashboard**: Comprehensive service level and fleet operation charts
- **CLI Interface**: Easy-to-use command line interface
- **MCP Integration**: Connect with Claude and other LLMs

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      DTUMOS v2.0                        │
├─────────────────────────────────────────────────────────┤
│  CLI (dtumos)  │  MCP Server  │  Python API             │
├─────────────────────────────────────────────────────────┤
│                    Core Engine                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │Preprocess│→ │Simulator │→ │Analytics │              │
│  └──────────┘  └──────────┘  └──────────┘              │
├─────────────────────────────────────────────────────────┤
│  Routing (OSRM)  │  Dispatch (OR-Tools)  │  Cache      │
├─────────────────────────────────────────────────────────┤
│               Visualization (React + Deck.gl)           │
└─────────────────────────────────────────────────────────┘
```

## Quick Example

```bash
# Install
pip install dtumos

# Run simulation with 200 taxis, 18:00-20:00
dtumos run --taxis 200 --time 1080-1200

# Launch visualization
dtumos viz
```

## Next Steps

- [Installation](./getting-started/installation.md) - Set up DTUMOS
- [Quick Start](./getting-started/quickstart.md) - Run your first simulation
- [CLI Commands](./guide/cli.md) - Learn the command line interface
