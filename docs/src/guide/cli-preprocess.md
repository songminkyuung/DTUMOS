# dtumos preprocess

Run data preprocessing only, without simulation.

## Usage

```bash
dtumos preprocess [OPTIONS]
```

## Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--date` | TEXT | 2024-04-18 | Base date (YYYY-MM-DD) |
| `-t, --time` | TEXT | 1080-1440 | Time range (start-end in minutes) |
| `-n, --taxis` | INT | 100 | Number of taxis to generate |

## Examples

### Basic Preprocessing

```bash
dtumos preprocess
```

### Custom Parameters

```bash
dtumos preprocess --taxis 500 --time 360-1440
```

## Output

Preprocessed data is saved to:
```
data/agents/
├── passenger/
│   └── passenger_data.csv
└── vehicle/
    └── vehicle_data.csv
```

## Use Cases

- Prepare data for multiple simulation runs
- Validate input data before simulation
- Generate vehicle fleet for testing

## See Also

- [CLI Overview](./cli.md)
- [Configuration](../getting-started/configuration.md)
