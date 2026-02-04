# CLI Commands

DTUMOS provides a command-line interface for all operations.

## Overview

```bash
dtumos [OPTIONS] COMMAND [ARGS]
```

### Global Options

| Option | Description |
|--------|-------------|
| `--version` | Show version |
| `--help` | Show help |

### Commands

| Command | Description |
|---------|-------------|
| `run` | Run simulation |
| `viz` | Launch visualization |
| `preprocess` | Preprocess data only |
| `config` | Configuration management |

## run

Run a taxi simulation.

```bash
dtumos run [OPTIONS]
```

### Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `-r, --region` | TEXT | Seongnam, South Korea | Target region |
| `-n, --taxis` | INT | 100 | Number of taxis |
| `-t, --time` | TEXT | 1080-1440 | Time range (start-end) |
| `-d, --dispatch` | CHOICE | in_order | Dispatch algorithm |
| `-m, --matrix` | CHOICE | street_distance | Distance matrix mode |
| `--date` | TEXT | 2024-04-18 | Base date |
| `-s, --scenario` | TEXT | scenario_base | Scenario name |
| `--fast-routing` | FLAG | False | Use straight-line routing |
| `--no-viz` | FLAG | False | Skip visualization |
| `--viz-mode` | CHOICE | dev | Visualization mode |

### Examples

```bash
# Basic run
dtumos run

# Custom fleet and time
dtumos run --taxis 200 --time 1080-1200

# With optimization
dtumos run --dispatch ortools --matrix ETA

# Fast mode (no OSRM needed)
dtumos run --fast-routing --no-viz
```

## viz

Launch the visualization dashboard.

```bash
dtumos viz [OPTIONS]
```

### Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `-m, --mode` | CHOICE | dev | Mode: dev or serve |
| `--no-browser` | FLAG | False | Don't open browser |

### Examples

```bash
# Development mode (hot reload)
dtumos viz --mode dev

# Simple HTTP server
dtumos viz --mode serve

# Without auto-opening browser
dtumos viz --no-browser
```

## preprocess

Run data preprocessing only (no simulation).

```bash
dtumos preprocess [OPTIONS]
```

### Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--date` | TEXT | 2024-04-18 | Base date |
| `-t, --time` | TEXT | 1080-1440 | Time range |
| `-n, --taxis` | INT | 100 | Number of taxis |

### Example

```bash
dtumos preprocess --taxis 500 --time 420-1440
```

## config

Configuration management.

### show

Show current configuration.

```bash
dtumos config show
```

### env

Show environment variables.

```bash
dtumos config env
```
