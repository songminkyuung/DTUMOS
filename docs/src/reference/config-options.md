# Configuration Options

Complete reference for all configuration options.

## Simulation Settings

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `target_region` | string | "Seongnam, South Korea" | Target region name |
| `base_date` | string | "2024-04-18" | Simulation base date |
| `time_range` | tuple | (1080, 1440) | Start and end time in minutes |
| `dispatch_mode` | string | "in_order" | Dispatch algorithm |
| `matrix_mode` | string | "street_distance" | Distance calculation mode |
| `fast_routing` | bool | False | Use straight-line routing |

## Fleet Settings

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `num_taxis` | int | 100 | Number of vehicles |
| `use_shift` | bool | True | Enable shift schedules |
| `random_seed` | int | 42 | Random seed for reproducibility |

## Timing Settings

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `add_board_time` | float | 0.2 | Extra time for boarding (minutes) |
| `add_disembark_time` | float | 0.2 | Extra time for alighting (minutes) |

## Visualization Settings

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `auto_launch_viz` | bool | True | Auto-launch visualization |
| `viz_mode` | string | "dev" | Visualization mode |
| `mapbox_token` | string | - | Mapbox access token |
| `mapbox_style` | string | - | Mapbox style URL |
| `map_center_lon` | float | 127.12 | Map center longitude |
| `map_center_lat` | float | 37.42 | Map center latitude |
| `map_zoom` | int | 11 | Initial map zoom level |

## Environment Variables

| Variable | Description |
|----------|-------------|
| `MAPBOX_TOKEN` | Mapbox access token |
| `OSRM_SERVER` | OSRM server URL |
