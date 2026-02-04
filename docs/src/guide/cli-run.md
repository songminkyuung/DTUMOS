# dtumos run

Run a taxi fleet simulation with specified parameters.

## Usage

```bash
dtumos run [OPTIONS]
```

## Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `-r, --region` | TEXT | Seongnam, South Korea | Target region name |
| `-n, --taxis` | INT | 100 | Number of taxis |
| `-t, --time` | TEXT | 1080-1440 | Time range (start-end in minutes) |
| `-d, --dispatch` | CHOICE | in_order | Dispatch algorithm: `in_order` or `ortools` |
| `-m, --matrix` | CHOICE | street_distance | Distance mode: `haversine_distance`, `street_distance`, `ETA` |
| `--date` | TEXT | 2024-04-18 | Base date (YYYY-MM-DD) |
| `-s, --scenario` | TEXT | scenario_base | Scenario name for output folder |
| `--fast-routing` | FLAG | False | Use straight-line routing (no OSRM) |
| `--no-viz` | FLAG | False | Skip visualization after simulation |
| `--viz-mode` | CHOICE | dev | Visualization mode: `dev` or `serve` |

## Examples

### Basic Run

```bash
dtumos run
```

### Custom Fleet and Time

```bash
dtumos run --taxis 200 --time 1080-1200
```

### With Optimization

```bash
dtumos run --dispatch ortools --matrix ETA
```

### Multiple Scenarios

```bash
dtumos run --taxis 100 --scenario small_fleet
dtumos run --taxis 300 --scenario large_fleet
```

### Fast Mode (No OSRM)

```bash
dtumos run --fast-routing --no-viz
```

## Output

Results are saved to:
```
simul_result/{scenario}/{simulation_N}/
```

## See Also

- [Quick Start](../getting-started/quickstart.md)
- [Configuration](../getting-started/configuration.md)
- [CLI Overview](./cli.md)
