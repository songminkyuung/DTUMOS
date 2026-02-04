# Contributing

Thank you for your interest in contributing to DTUMOS! This guide will help you get started with development.

## Quick Links

- [GitHub Repository](https://github.com/DTUMOS/DTUMOS)
- [Issue Tracker](https://github.com/DTUMOS/DTUMOS/issues)
- [Documentation](https://dtumos.github.io/docs/)

---

## Development Setup

### Prerequisites

- Python 3.9+
- Node.js 18+ (for visualization)
- Docker (optional, for OSRM)
- Git

### Clone and Install

```bash
# Clone the repository
git clone https://github.com/DTUMOS/DTUMOS.git
cd DTUMOS

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install with all dependencies
pip install -e ".[all]"

# Install visualization dependencies
cd visualization/simulation
npm install
cd ../..
```

### Verify Installation

```bash
# Run CLI
dtumos --help

# Run tests
pytest

# Run a quick simulation
dtumos run --taxis 10 --time 1080-1090
```

---

## Project Structure

```
DTUMOS/
├── src/dtumos/          # New package (v2.0+)
│   ├── core/            # Base classes and config
│   ├── modes/           # Transport mode implementations
│   │   └── taxi/        # Taxi mode
│   ├── cli/             # Command-line interface
│   └── mcp/             # MCP server for LLM
│
├── modules/             # Legacy modules (still used by CLI)
│   ├── engine/          # Simulation engine
│   ├── routing/         # OSRM client
│   ├── dispatch/        # Dispatch algorithms
│   ├── preprocess/      # Data preprocessing
│   ├── analytics/       # Dashboard generation
│   └── utils/           # Utilities
│
├── visualization/       # React visualization app
│   └── simulation/      # Unified dashboard
│
├── data/                # Input data
│   ├── agents/          # Passenger/vehicle data
│   └── etc/             # Boundaries, raw data
│
├── docs/                # mdBook documentation
│   └── src/             # Documentation source
│
└── docker/              # Docker configurations
```

---

## Development Workflow

### 1. Create a Feature Branch

```bash
git checkout main
git pull origin main
git checkout -b feature/my-feature
```

### 2. Make Changes

Follow the code style guidelines below. Key files to reference:

| Area | Key Files |
|------|-----------|
| Simulation Engine | `modules/engine/simulator.py` |
| Dispatch Algorithms | `modules/dispatch/dispatch_algorithms.py` |
| Routing | `modules/routing/osrm_client.py` |
| Configuration | `src/dtumos/core/config.py` |
| CLI | `src/dtumos/cli/main.py` |

### 3. Update Documentation

When adding new features, update:

1. **CLAUDE.md** - Progress tracker and file map
2. **docs/** - User guide (run `mdbook serve docs` to preview)
3. **README.md** - If it's a major feature
4. **Docstrings** - For all public functions/classes

### 4. Test Your Changes

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_dispatch.py

# Run with coverage
pytest --cov=src/dtumos
```

### 5. Submit Pull Request

```bash
git add .
git commit -m "feat: add my feature"
git push origin feature/my-feature
```

Then open a Pull Request on GitHub.

---

## Code Style

### Python

We follow PEP 8 with these tools:

```bash
# Format with Black
black src/ modules/

# Lint with Ruff
ruff check src/ modules/

# Type check with MyPy
mypy src/
```

**Key conventions:**
- Use type hints for all function signatures
- Docstrings for public functions (Google style)
- 88 character line limit (Black default)

**Example:**
```python
def dispatch_vehicles(
    requests: pd.DataFrame,
    vehicles: pd.DataFrame,
    cost_matrix: np.ndarray,
) -> List[Tuple[int, int]]:
    """
    Match passenger requests to available vehicles.

    Args:
        requests: DataFrame of pending passenger requests.
        vehicles: DataFrame of available vehicles.
        cost_matrix: Distance/time matrix [requests x vehicles].

    Returns:
        List of (request_index, vehicle_index) assignments.

    Raises:
        ValueError: If cost_matrix dimensions don't match inputs.
    """
    ...
```

### JavaScript/React

For visualization code:

```bash
cd visualization/simulation
npm run lint
npm run format
```

**Conventions:**
- Functional components with hooks
- CSS modules for styling
- PropTypes for component props

---

## Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>: <description>

[optional body]

[optional footer]
```

**Types:**
| Type | Description |
|------|-------------|
| `feat` | New feature |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `style` | Formatting, no code change |
| `refactor` | Code change that neither fixes nor adds |
| `perf` | Performance improvement |
| `test` | Adding tests |
| `chore` | Maintenance tasks |

**Examples:**
```
feat: add priority-based dispatch algorithm
fix: resolve NaN serialization in JSON export
docs: update API reference for TaxiDispatcher
perf: optimize cost matrix calculation with Table API
```

---

## Testing

### Unit Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test
pytest tests/test_dispatch.py::test_ortools_dispatch
```

### Integration Tests

```bash
# Requires OSRM running
docker-compose -f docker/docker-compose.osrm.yml up -d
pytest tests/integration/
```

### Manual Testing

```bash
# Run a simulation
python main.py

# Launch visualization
cd visualization/simulation && npm start
```

---

## Adding New Features

### Adding a New Dispatch Algorithm

1. Create algorithm in `modules/dispatch/dispatch_algorithms.py`:
```python
def my_dispatch(active_passenger, empty_vehicle, cost_matrix):
    # Your logic here
    return {
        'vehicle': vehicle_indices,
        'passenger': passenger_indices,
        'distance': distances
    }
```

2. Register in `modules/dispatch/dispatch_flow.py`:
```python
def select_dispatch_method(...):
    if simul_configs['dispatch_mode'] == 'my_dispatch':
        dispatch_result = my_dispatch(...)
```

3. Add CLI option in `src/dtumos/cli/main.py`

4. Document in `docs/src/advanced/dispatch.md`

### Adding a New Transport Mode

1. Create mode package in `src/dtumos/modes/`:
```
src/dtumos/modes/bus/
├── __init__.py
├── mode.py       # BusMode(BaseTransportMode)
├── vehicle.py    # BusVehicle(VehicleBase)
└── dispatcher.py # BusDispatcher(BaseDispatcher)
```

2. Implement required abstract methods

3. Register in configuration

4. Add documentation

---

## Documentation

### Building Docs Locally

```bash
# Install mdBook
cargo install mdbook

# Serve with hot reload
mdbook serve docs

# Build static site
mdbook build docs
```

### Documentation Structure

```
docs/src/
├── SUMMARY.md           # Table of contents
├── guide/               # User guides
│   ├── getting-started.md
│   ├── configuration.md
│   └── cli.md
├── advanced/            # Advanced topics
│   ├── dispatch.md
│   └── osrm.md
├── integration/         # Integration guides
│   ├── python-api.md
│   └── mcp.md
└── reference/           # Reference docs
    ├── api.md
    └── changelog.md
```

---

## Getting Help

- **Issues**: [GitHub Issues](https://github.com/DTUMOS/DTUMOS/issues)
- **Discussions**: [GitHub Discussions](https://github.com/DTUMOS/DTUMOS/discussions)

### Issue Templates

When reporting bugs, include:
- DTUMOS version (`dtumos --version`)
- Python version
- Operating system
- Steps to reproduce
- Error message/traceback

---

## Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help others learn and grow

Thank you for contributing to DTUMOS!
