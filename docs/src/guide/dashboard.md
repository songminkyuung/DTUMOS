# Dashboard

The dashboard provides detailed analytics and charts for simulation results.

## Accessing the Dashboard

### From Visualization

Click the **"Dashboard"** tab in the visualization interface.

### Static HTML Dashboard

Open the generated HTML file directly:

```
visualization/dashboard/assets/html/index_simulation_N.html
```

## Summary Statistics

At the top of the dashboard, four key metrics are displayed:

| Metric | Description | Good Value |
|--------|-------------|------------|
| **Total Calls** | Total passenger requests | - |
| **Failed Calls** | Passengers who couldn't get a ride | Lower is better |
| **Failure Rate** | Percentage of failed requests | < 5% |
| **Vehicles Driven** | Vehicles that served at least one passenger | Higher utilization |

## Service Level Charts

### Figure 1: Passenger Requests Over Time

Shows the distribution of passenger requests throughout the simulation period.

- **X-axis**: Time (hourly bins)
- **Y-axis**: Number of requests
- **Insight**: Identify peak demand periods

### Figure 2: Wait Time Analysis

Two views of passenger wait times:

**Distribution Chart:**
- Shows wait time categories (0-10 min, 10-20 min, etc.)
- Helps identify service quality issues

**Time Series:**
- Average wait time over the simulation period
- Shows how service degrades during peak times

### Figure 3: Service Completion

- **Served passengers**: Successfully matched with vehicles
- **Failed passengers**: Could not be served (cumulative)
- **Service rate**: Percentage served at each time point

## Fleet Operation Charts

### Figure 4: Vehicle Status

Stacked area chart showing vehicle states over time:

| State | Color | Description |
|-------|-------|-------------|
| Occupied | Blue | Passenger onboard |
| Dispatched | Orange | En route to pickup |
| Idle | Gray | Waiting for dispatch |

**Interpretation:**
- Large idle area = Over-provisioned fleet
- No idle vehicles = Under-provisioned, expect failures

### Figure 5: Fleet Utilization

- **Utilization Rate**: (Occupied + Dispatched) / Total vehicles
- Target: 60-80% for good balance
- Below 50%: Consider reducing fleet
- Above 90%: Consider expanding fleet

## Spatial Analysis Charts

### Figure 6-7: Pickup Heatmap

Density map showing where passengers are picked up:
- **Hotspots**: High-demand areas
- **Cold spots**: Potential coverage gaps

### Figure 8-9: Dropoff Heatmap

Where passengers are dropped off:
- Compare with pickup to understand flow patterns
- Identify areas that generate vs. attract trips

### Figure 10: Zone Analysis

Per-zone statistics:
- Requests per zone
- Average wait time per zone
- Service rate per zone

### Figure 11: Vehicle Distribution

Shows where vehicles spend time:
- Helps identify repositioning opportunities
- Reveals supply-demand imbalances

## Interpreting Results

### Good Service Level Indicators

| Metric | Target |
|--------|--------|
| Failure Rate | < 5% |
| Average Wait Time | < 10 minutes |
| Fleet Utilization | 60-80% |
| Peak Wait Time | < 15 minutes |

### Common Issues

#### High Failure Rate

**Symptoms:** > 10% failure rate

**Possible causes:**
1. Insufficient fleet size
2. Poor dispatch algorithm
3. Demand exceeds capacity

**Solutions:**
- Increase `--taxis` count
- Use `--dispatch ortools` for better matching
- Reduce time range to focus on peak periods

#### High Wait Times

**Symptoms:** Average wait > 15 minutes

**Possible causes:**
1. Not enough vehicles
2. Vehicles clustered in wrong areas
3. Long pickup distances

**Solutions:**
- Increase fleet size
- Analyze spatial distribution
- Consider repositioning strategies

#### Low Utilization

**Symptoms:** < 40% utilization

**Possible causes:**
1. Too many vehicles for demand
2. Short time range
3. Low demand period

**Solutions:**
- Reduce fleet size
- Extend time range
- Analyze different time periods

## Exporting Data

### Raw Data

All data is available in the simulation output folder:

```bash
simul_result/scenario_base/simulation_N/
├── record.csv      # Time-series metrics
├── trip.json       # Vehicle movements
└── result.json     # Aggregated stats
```

### Charts as Images

The static dashboard saves charts as PNG files:

```bash
visualization/dashboard/assets/figure/simulation_N_figures/
├── figure_1.png
├── figure_2.png
└── ...
```

## Comparing Simulations

To compare different scenarios:

1. Run simulations with different parameters:
   ```bash
   dtumos run --taxis 100 --scenario scenario_100
   dtumos run --taxis 200 --scenario scenario_200
   ```

2. Open dashboards side by side

3. Or use the MCP server:
   ```
   "Compare simulation_1 and simulation_2"
   ```

## Next Steps

- [Visualization](./visualization.md) - Map animation details
- [CLI Commands](./cli.md) - Run more simulations
- [MCP Integration](../integration/mcp.md) - Analyze with Claude
