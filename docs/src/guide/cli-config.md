# dtumos config

Configuration management commands.

## Commands

### show

Display current configuration.

```bash
dtumos config show
```

**Output:**
```
[DTUMOS Configuration]
----------------------------------------
Region: Seongnam, South Korea
Date: 2024-04-18
Time Range: 18:00 ~ 24:00
Taxis: 100
Dispatch: in_order
Matrix: street_distance
Fast Routing: False
Auto Viz: True
----------------------------------------
Data Path: data/etc/Seongnam_Taxi_20240418.csv
Boundary: data/etc/seongnam_boundary.geojson
```

### env

Display environment variables.

```bash
dtumos config env
```

**Output:**
```
[Environment Variables]
----------------------------------------
MAPBOX_TOKEN: pk.eyJ1I... (set)
OSRM_SERVER: (not set) - OSRM server URL
```

## Configuration Priority

1. CLI options (highest priority)
2. Environment variables
3. config.py file
4. Default values

## See Also

- [Configuration Guide](../getting-started/configuration.md)
- [CLI Overview](./cli.md)
