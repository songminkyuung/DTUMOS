# Changelog

## v2.0.0 (2024)

### New Features

- **CLI Interface**: `dtumos run`, `dtumos viz`, `dtumos config`
- **MCP Server**: LLM integration with Claude
- **PyPI Package**: `pip install dtumos`
- **React Visualization**: Deck.gl based trip animation
- **Unified Dashboard**: Service level and fleet operation charts

### Improvements

- **OSRM Optimization**: Table API + aiohttp + load balancing
- **Multi-level Cache**: LRU + Disk cache for routing
- **Package Structure**: src layout with proper imports

### Breaking Changes

- New package structure (`src/dtumos/`)
- Configuration via `config.py` instead of hardcoded values

## v1.0.0

- Initial release
- Basic taxi simulation
- Plotly-based dashboard
