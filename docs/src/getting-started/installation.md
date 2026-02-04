# Installation

This guide covers installing DTUMOS on your system.

## Requirements

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.10+ | 3.11 or 3.12 recommended |
| pip | Latest | Included with Python |
| Git | Any | For source installation |
| Node.js | 18+ | Optional, for visualization dev mode |
| Docker | Any | Optional, for OSRM routing server |

## Install from PyPI

The simplest way to install DTUMOS:

```bash
pip install dtumos
```

### With Optional Dependencies

```bash
# With MCP server support (for Claude integration)
pip install dtumos[mcp]

# With development tools
pip install dtumos[dev]

# Everything
pip install dtumos[all]
```

## Install from Source

For development or to get the latest features:

```bash
# Clone the repository
git clone https://github.com/DTUMOS/DTUMOS.git
cd DTUMOS

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate     # Windows

# Install in development mode
pip install -e .

# With all optional dependencies
pip install -e ".[all]"
```

## Verify Installation

```bash
# Check version
dtumos --version
# Output: dtumos, version 2.0.0

# Show help
dtumos --help

# Show current configuration
dtumos config show
```

Expected output for `dtumos config show`:
```
[DTUMOS Configuration]
----------------------------------------
Region: Seongnam, South Korea
Date: 2024-04-18
Time Range: 18:00 ~ 24:00
Taxis: 100
...
```

## Platform-Specific Notes

### Windows

- Use PowerShell or Command Prompt
- For OSRM, Docker Desktop is required
- asyncio may require `WindowsSelectorEventLoopPolicy` (handled automatically)

### macOS

```bash
# If using Homebrew
brew install python@3.11

# For OSRM
brew install docker docker-compose
```

### Linux (Ubuntu/Debian)

```bash
# Install Python
sudo apt update
sudo apt install python3.11 python3.11-venv python3-pip

# For OSRM
sudo apt install docker.io docker-compose
```

## Optional: OSRM Server

OSRM (Open Source Routing Machine) provides accurate street-level routing. Without it, DTUMOS uses straight-line distances.

### Quick Start with Docker

```bash
# Start OSRM server (uses pre-built South Korea data)
docker-compose -f docker/docker-compose.osrm.yml up -d

# Verify it's running
curl http://localhost:5001/health
# Output: {"status":"running"}
```

### Without OSRM

Use the `--fast-routing` flag for straight-line routing:

```bash
dtumos run --fast-routing
```

See [OSRM Setup](../advanced/osrm.md) for detailed configuration.

## Optional: Visualization Setup

The visualization uses React and requires Node.js for development mode.

```bash
cd visualization/simulation
npm install
```

For production, a simple HTTP server works:
```bash
dtumos viz --mode serve
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `MAPBOX_TOKEN` | Mapbox access token for map tiles | Built-in token |
| `OSRM_SERVER` | OSRM server URL | `http://localhost:5001` |

### Setting Environment Variables

**Linux/macOS:**
```bash
export MAPBOX_TOKEN="pk.your_token_here"
```

**Windows (PowerShell):**
```powershell
$env:MAPBOX_TOKEN="pk.your_token_here"
```

**Windows (Command Prompt):**
```cmd
set MAPBOX_TOKEN=pk.your_token_here
```

## Troubleshooting

### `dtumos: command not found`

Ensure the Python scripts directory is in your PATH:

```bash
# Find where pip installs scripts
python -m site --user-base
# Add the 'bin' (Linux/macOS) or 'Scripts' (Windows) subdirectory to PATH
```

### Import errors

Make sure you're using Python 3.10+:
```bash
python --version
```

### OSRM connection failed

1. Check if Docker is running
2. Verify OSRM container is up: `docker ps`
3. Test the endpoint: `curl http://localhost:5001/health`

### Visualization not loading

1. Check if data files exist in `visualization/simulation/public/data/`
2. Try `dtumos viz --mode serve` instead of dev mode
3. Check browser console for errors

## Next Steps

- [Quick Start](./quickstart.md) - Run your first simulation
- [Configuration](./configuration.md) - Customize settings
