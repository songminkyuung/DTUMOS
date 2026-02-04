# Dashboard

The dashboard provides detailed analysis charts for simulation results.

## Service Level Charts

### Wait Time Distribution

Shows the distribution of passenger wait times across the simulation period.

### Service Rate

Shows the percentage of passengers successfully served over time.

### Failed Requests

Cumulative count of passengers who failed to get a ride.

## Fleet Operation Charts

### Vehicle Status

Stacked area chart showing:
- Occupied vehicles
- Dispatched vehicles
- Idle vehicles

### Fleet Utilization

Percentage of fleet actively serving passengers.

## Spatial Analysis

### Pickup Heatmap

Density map of passenger pickup locations.

### Dropoff Heatmap

Density map of passenger dropoff locations.

## Accessing the Dashboard

1. Run a simulation: `dtumos run`
2. Click the "Dashboard" tab in the visualization
3. Or open the static HTML: `visualization/dashboard/assets/html/index_simulation_N.html`
