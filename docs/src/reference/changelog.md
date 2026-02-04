# Changelog

All notable changes to DTUMOS are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [2.0.0] - 2024

Major refactoring release with performance optimizations, new package structure, and deployment tools.

### Added

#### CLI Interface
- `dtumos run` - Run simulations with configurable parameters
- `dtumos viz` - Launch visualization dashboard
- `dtumos preprocess` - Data preprocessing commands
- `dtumos config` - Configuration management

#### MCP Server
- Model Context Protocol server for LLM integration
- Tools: `run_simulation`, `list_simulations`, `get_simulation_summary`
- Tools: `analyze_simulation`, `get_config`, `compare_simulations`
- Resources for accessing simulation results

#### React Visualization
- Unified single-page application (replacing separate apps)
- Tab navigation: Simulation / Dashboard views
- Deck.gl trip animation with vehicle movement
- Chart.js dashboards for service and fleet metrics
- Real-time report panel with live statistics

#### Package Structure
- New `src/dtumos/` layout for proper packaging
- `pyproject.toml` for modern Python packaging
- Core abstractions: `VehicleBase`, `BaseDispatcher`, `BaseRouter`
- Pydantic configuration models with validation
- Type hints throughout the codebase

#### Documentation
- mdBook-based User Guide
- GitHub Pages deployment at `DTUMOS.github.io/docs/`
- API reference documentation
- Getting started guides

### Changed

#### OSRM Optimization (10-100x faster)
- **Table API**: Batch distance matrix calculation instead of sequential `/route` calls
- **aiohttp Client**: Async HTTP requests with connection pooling
- **Load Balancing**: Support for multiple OSRM instances (ports 5001-5004)
- **Chunked Processing**: Configurable chunk sizes for large matrices

#### Caching System
- **L1 Cache**: In-memory LRU cache (10,000 entries default)
- **L2 Cache**: Disk-based cache with 24-hour TTL
- **Coordinate Rounding**: 3-decimal precision (~100m) for cache efficiency
- **Cache Decorator**: `@cached_route` for transparent caching

#### Cost Matrix Calculation
- ETA mode now uses Table API for batch OSRM queries
- Fallback mechanism when Table API unavailable
- Improved memory efficiency for large matrices

### Fixed

- React useEffect infinite loop in visualization
- JSON NaN serialization issues in result export
- Missing idle color palette in vehicle visualization
- Duplicate routing loops in simulator

### Breaking Changes

- Package import path changed: `from dtumos import ...` (was `from modules import ...`)
- Configuration now uses Pydantic models instead of plain dictionaries
- Visualization moved from `visualization/trip/` and `visualization/dashboard/` to unified `visualization/simulation/`
- Output directory structure changed for result files

### Migration Guide

**Configuration:**
```python
# Before (v1.x)
configs = base_configs.copy()
configs['time_range'] = [1080, 1440]

# After (v2.0)
from dtumos.core.config import SimulationConfig
config = SimulationConfig(
    time_range=(1080, 1440),
    scenario_name="my_scenario"
)
```

**Imports:**
```python
# Before (v1.x)
from modules.engine.simulator import Simulator

# After (v2.0)
from dtumos import Simulator  # or
from modules.engine.simulator import Simulator  # legacy still works
```

---

## [1.0.0] - 2024

Initial public release.

### Added

- Taxi fleet simulation engine
- Passenger request generation and preprocessing
- Vehicle preprocessing with shift patterns
- Two dispatch algorithms: `in_order` (FIFO), `ortools` (MIP)
- Three cost matrix modes: `haversine_distance`, `street_distance`, `ETA`
- OSRM routing integration
- Plotly-based static dashboard
- Deck.gl trip visualization (separate app)
- Seongnam, South Korea sample data

### Core Features

- Time-stepped simulation (1-minute resolution)
- Configurable time range (minutes from midnight)
- JSON result export for analysis
- CSV time-series records
- GeoJSON boundary support

---

## Roadmap

### v2.1.0 (Planned)

- [ ] Multi-modal support (bus, subway, rideshare)
- [ ] GTFS data loader
- [ ] Transfer optimization
- [ ] Multi-simulation comparison view

### v2.2.0 (Planned)

- [ ] Real-time simulation mode
- [ ] WebSocket dashboard updates
- [ ] Historical replay mode
- [ ] Performance benchmarking tools

---

## Version History

| Version | Date | Highlights |
|---------|------|------------|
| 2.0.0 | 2024 | Major refactor, OSRM optimization, CLI, MCP |
| 1.0.0 | 2024 | Initial release |

---

## Upgrade Notes

### From v1.x to v2.0

1. **Install new package:**
   ```bash
   pip install -e .
   ```

2. **Update imports** (optional - legacy imports still work):
   ```python
   from dtumos.core.config import SimulationConfig
   ```

3. **Update visualization:**
   ```bash
   cd visualization/simulation
   npm install
   npm start
   ```

4. **Check configuration** - Pydantic now validates all config values

5. **Update OSRM setup** (recommended):
   ```bash
   docker-compose -f docker/docker-compose.osrm.yml up -d
   ```
