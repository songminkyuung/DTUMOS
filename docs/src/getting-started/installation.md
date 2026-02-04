# Installation

## Requirements

- Python 3.10 or higher
- pip package manager
- (Optional) Node.js 18+ for visualization dev mode

## Install from PyPI

```bash
pip install dtumos
```

## Install from Source

```bash
# Clone the repository
git clone https://github.com/DTUMOS/DTUMOS_v2.git
cd DTUMOS_v2

# Install in development mode
pip install -e .

# With MCP support
pip install -e ".[mcp]"

# With all dependencies (dev + mcp)
pip install -e ".[all]"
```

## Verify Installation

```bash
# Check version
dtumos --version

# Show help
dtumos --help

# Show current configuration
dtumos config show
```

## Optional: OSRM Server

For accurate street routing (not straight-line), you need an OSRM server:

```bash
# Using Docker (recommended)
docker-compose -f docker/docker-compose.osrm.yml up -d

# Verify OSRM is running
curl http://localhost:5001/health
```

See [OSRM Setup](../advanced/osrm.md) for detailed instructions.

## Optional: Visualization Setup

For the React-based visualization:

```bash
cd visualization/simulation
npm install
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `MAPBOX_TOKEN` | Mapbox access token for maps | Built-in token |
| `OSRM_SERVER` | OSRM server URL | `http://localhost:5001` |

## Next Steps

- [Quick Start](./quickstart.md) - Run your first simulation
