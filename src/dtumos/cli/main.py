"""
DTUMOS CLI - Command Line Interface

Usage:
    dtumos run [OPTIONS]      # Run simulation
    dtumos viz [OPTIONS]      # Launch visualization
    dtumos preprocess [OPTIONS]  # Preprocess data only
    dtumos config show        # Show current configuration
"""

import os
import sys
import click

# Windows asyncio policy fix
if sys.platform == 'win32':
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@click.group()
@click.version_option(version="2.0.0", prog_name="dtumos")
def main():
    """DTUMOS - Digital Twin Urban Mobility Operating System"""
    pass


@main.command()
@click.option('--region', '-r', default='Seongnam, South Korea', help='Target region name')
@click.option('--city', '-c', default=None, help='City key for cached data (e.g., seongnam). Skips preprocessing if data exists.')
@click.option('--taxis', '-n', default=100, type=int, help='Number of taxis')
@click.option('--time', '-t', default='1080-1440', help='Time range (e.g., 1080-1440 for 18:00-24:00)')
@click.option('--dispatch', '-d', default='in_order', type=click.Choice(['in_order', 'ortools']), help='Dispatch algorithm')
@click.option('--matrix', '-m', default='street_distance', type=click.Choice(['haversine_distance', 'street_distance', 'ETA']), help='Distance matrix mode')
@click.option('--date', default='2024-04-18', help='Base date (YYYY-MM-DD)')
@click.option('--scenario', '-s', default='scenario_base', help='Scenario name')
@click.option('--fast-routing', is_flag=True, help='Use straight-line routing (faster)')
@click.option('--viz-ratio', default=1.0, type=float, help='Visualization ratio (0-1). 0.1 = 10% routes get geometry, 90% OSRM savings')
@click.option('--no-viz', is_flag=True, help='Skip visualization after simulation')
@click.option('--viz-mode', default='dev', type=click.Choice(['dev', 'serve']), help='Visualization mode')
def run(region, city, taxis, time, dispatch, matrix, date, scenario, fast_routing, viz_ratio, no_viz, viz_mode):
    """Run simulation with specified parameters."""
    import warnings
    warnings.filterwarnings('ignore')

    # Parse time range
    try:
        time_start, time_end = map(int, time.split('-'))
    except ValueError:
        click.echo(click.style(f"Error: Invalid time format '{time}'. Use format like '1080-1440'", fg='red'))
        sys.exit(1)

    click.echo()
    click.echo("=" * 50)
    click.echo("  DTUMOS - Digital Twin Urban Mobility OS")
    click.echo("  Version 2.0.0")
    click.echo("=" * 50)
    click.echo(f"  Region: {region}")
    click.echo(f"  Taxis: {taxis}")
    click.echo(f"  Time: {time_start//60:02d}:00 ~ {time_end//60:02d}:00")
    click.echo(f"  Dispatch: {dispatch} / Matrix: {matrix}")
    click.echo("=" * 50)

    # Change to project root directory
    _ensure_project_root()

    # Import modules after changing directory
    import pandas as pd
    from modules.engine.simulator import Simulator
    from modules.engine.config_manager import base_configs
    from modules.preprocess.passenger_preprocessor import preprocess_passengers
    from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
    from modules.preprocess.data_preprocessor import get_preprocessed_data
    from modules.analytics.dashboard import (
        generate_dashboard_materials,
        dashboard_config,
        generate_simulation_result_json,
        generate_html_js_files,
        sync_to_npm,
        launch_visualization,
    )

    # Build configuration
    configs = base_configs.copy()
    configs['target_region'] = region
    configs['base_date'] = date
    configs['relocation_region'] = region.split(',')[0].lower()
    configs['additional_path'] = scenario
    configs['dispatch_mode'] = dispatch
    configs['time_range'] = [time_start, time_end]
    configs['matrix_mode'] = matrix
    configs['fast_routing'] = fast_routing
    configs['viz_ratio'] = viz_ratio
    configs['add_board_time'] = 0.2
    configs['add_disembark_time'] = 0.2

    # Mapbox settings (from environment or defaults)
    configs['mapbox_token'] = os.environ.get('MAPBOX_TOKEN', 'pk.eyJ1Ijoic3BlYXI1MzA2IiwiYSI6ImNremN5Z2FrOTI0ZGgycm45Mzh3dDV6OWQifQ.kXGWHPRjnVAEHgVgLzXn2g')
    configs['mapbox_style'] = 'mapbox://styles/spear5306/ckzcz5m8w002814o2coz02sjc'
    configs['map_center_lon'] = 127.12
    configs['map_center_lat'] = 37.42
    configs['map_zoom'] = 11

    # Load data - use cached data if city specified, otherwise preprocess
    if city:
        # Use cached data from data/cities/{city}/
        click.echo(f"\n[DATA] Using cached data for {city}")
        from dtumos.data import DataManager

        dm = DataManager(city)
        if not dm.demand_path.exists() or not dm.vehicles_path.exists():
            click.echo(click.style(f"Error: Cached data not found for {city}", fg='red'))
            click.echo("Prepare data first:")
            click.echo(f"  dtumos data prepare --city \"{region}\"")
            click.echo(f"  dtumos data convert --input <raw_data.csv> --city {city}")
            click.echo(f"  dtumos data generate-vehicles --city {city} --count {taxis}")
            sys.exit(1)

        # Load cached demand
        demand_df = pd.read_csv(dm.demand_path)
        # Filter by time range
        demand_df = demand_df[
            (demand_df['request_time'] >= time_start) &
            (demand_df['request_time'] < time_end)
        ].reset_index(drop=True)

        # Convert to simulator format
        passengers = pd.DataFrame({
            'ID': demand_df['id'].values,
            'ride_time': demand_df['request_time'].values,
            'dispatch_time': 0,
            'ride_lat': demand_df['origin_lat'].values,
            'ride_lon': demand_df['origin_lon'].values,
            'alight_lat': demand_df['dest_lat'].values,
            'alight_lon': demand_df['dest_lon'].values,
            'taxi_type': 0,
            'type': 0,
        })

        # Load cached vehicles
        vehicle_df = pd.read_csv(dm.vehicles_path)
        if taxis and taxis < len(vehicle_df):
            vehicle_df = vehicle_df.head(taxis).reset_index(drop=True)

        # Convert to simulator format
        vehicles = pd.DataFrame({
            'vehicle_id': vehicle_df['id'].values,
            'work_start': vehicle_df['work_start'].values,
            'work_end': vehicle_df['work_end'].values,
            'temporary_stopTime': 0,
            'taxi_type': 0,
            'lat': vehicle_df['lat'].values,
            'lon': vehicle_df['lon'].values,
            'cartype': 0,
        })

        click.echo(f"- Loaded {len(passengers)} passengers, {len(vehicles)} vehicles (cached)")
    else:
        # Legacy preprocessing
        click.echo("\n[PREPROCESS]")
        raw_data_path = "data/etc/Seongnam_Taxi_20240418.csv"
        boundary_path = "data/etc/seongnam_boundary.geojson"
        agents_output_dir = "./data/agents"

        passenger_df, sgn_union = preprocess_passengers(
            raw_data_path=raw_data_path,
            boundary_path=boundary_path,
            base_date=date,
            start_min=time_start,
            end_min=time_end,
            output_dir=agents_output_dir
        )

        vehicle_df = preprocess_vehicles(
            sgn_union=sgn_union,
            n_total=taxis,
            start_min=time_start,
            end_min=time_end,
            use_shift=True,
            seed=42,
            output_dir=agents_output_dir
        )

        # Load data
        passengers = pd.read_csv(f'{agents_output_dir}/passenger/passenger_data.csv')
        vehicles = pd.read_csv(f'{agents_output_dir}/vehicle/vehicle_data.csv')

        if taxis and taxis < len(vehicles):
            vehicles = vehicles.head(taxis).reset_index(drop=True)

        passengers, vehicles = get_preprocessed_data(passengers, vehicles, configs)

    click.echo("\n[CONFIG]")
    click.echo(f"- Vehicles: {len(vehicles)}")
    click.echo(f"- Time Range: {time_start//60:02d}:00 ~ {time_end//60:02d}:00")
    click.echo(f"- Passengers: {len(passengers)}")

    # Run simulation
    from modules.routing.osrm_client import print_routing_mode
    print_routing_mode(fast_routing=configs.get('fast_routing', False))

    simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=configs)
    simulator.run()

    save_path = configs['save_path']

    # Postprocess
    passengers_j = pd.read_json(os.path.join(save_path, 'passenger_marker.json'))
    trip_j = pd.read_json(os.path.join(save_path, 'trip.json'))
    records_csv = pd.read_csv(os.path.join(save_path, 'record.csv'))

    result = generate_simulation_result_json(
        passengers_j, trip_j, records_csv,
        time_range=configs['time_range']
    )
    result = result.fillna(value=pd.NA).replace({pd.NA: None})
    result.to_json(os.path.join(save_path, 'result.json'), orient='records', default_handler=str)

    simulation_name = os.path.basename(save_path)
    click.echo("\n[POSTPROCESS]")
    click.echo(f"- Simulation name: {simulation_name}")

    # Dashboard
    dash_config = dashboard_config.copy()
    dash_config['time_range'] = configs['time_range']
    dash_config['base_path'] = f"./simul_result/{configs['additional_path']}/"
    dash_config['save_figure_path'] = f"./visualization/dashboard/assets/figure/{simulation_name}_figures/"
    dash_config['save_file_path'] = f"./visualization/dashboard/assets/data/{simulation_name}_data/"
    dash_config['save_html_path'] = f"./visualization/dashboard/assets/html/index_{simulation_name}.html"

    os.makedirs(dash_config['save_figure_path'], exist_ok=True)
    os.makedirs(dash_config['save_file_path'], exist_ok=True)
    os.makedirs(os.path.dirname(dash_config['save_html_path']), exist_ok=True)

    generate_dashboard_materials(dash_config, simulation_name, mapbox_token=configs.get('mapbox_token'))
    generate_html_js_files(simulation_name)
    sync_to_npm(configs)

    click.echo("\n[RESULT]")
    click.echo(f"  Dashboard: {dash_config['save_html_path']}")

    click.echo()
    click.echo("=" * 50)
    click.echo("  Simulation Complete")
    click.echo("=" * 50)

    # Visualization
    if not no_viz:
        click.echo("\n[VISUALIZATION] Launching...")
        try:
            launch_visualization(mode=viz_mode, open_browser=True)
        except Exception as e:
            click.echo(f"[ERROR] Visualization launch failed: {e}")
            click.echo("[TIP] Run manually: cd visualization/simulation && npm start")


@main.command()
@click.option('--mode', '-m', default='dev', type=click.Choice(['dev', 'serve']), help='Visualization mode')
@click.option('--no-browser', is_flag=True, help='Do not open browser automatically')
def viz(mode, no_browser):
    """Launch visualization dashboard."""
    _ensure_project_root()

    from modules.analytics.dashboard import launch_visualization, serve_visualization

    click.echo(f"\n[VISUALIZATION] Mode: {mode}")

    try:
        if mode == 'dev':
            launch_visualization(mode='dev', open_browser=not no_browser)
            click.echo("[INFO] React dev server starting at http://localhost:3000")
        else:
            server = serve_visualization(port=3000, open_browser=not no_browser)
            if server:
                click.echo("\n[TIP] Press Ctrl+C to stop the server...")
                try:
                    import time
                    while True:
                        time.sleep(1)
                except KeyboardInterrupt:
                    server.shutdown()
                    click.echo("\n[SERVER] Stopped")
    except Exception as e:
        click.echo(click.style(f"[ERROR] {e}", fg='red'))
        sys.exit(1)


@main.command()
@click.option('--date', default='2024-04-18', help='Base date (YYYY-MM-DD)')
@click.option('--time', '-t', default='1080-1440', help='Time range (e.g., 1080-1440)')
@click.option('--taxis', '-n', default=100, type=int, help='Number of taxis')
def preprocess(date, time, taxis):
    """Preprocess passenger and vehicle data only."""
    import warnings
    warnings.filterwarnings('ignore')

    _ensure_project_root()

    # Parse time range
    try:
        time_start, time_end = map(int, time.split('-'))
    except ValueError:
        click.echo(click.style(f"Error: Invalid time format '{time}'", fg='red'))
        sys.exit(1)

    click.echo("\n[PREPROCESS]")
    click.echo(f"- Date: {date}")
    click.echo(f"- Time: {time_start//60:02d}:00 ~ {time_end//60:02d}:00")
    click.echo(f"- Taxis: {taxis}")

    from modules.preprocess.passenger_preprocessor import preprocess_passengers
    from modules.preprocess.vehicle_preprocessor import preprocess_vehicles

    raw_data_path = "data/etc/Seongnam_Taxi_20240418.csv"
    boundary_path = "data/etc/seongnam_boundary.geojson"
    agents_output_dir = "./data/agents"

    passenger_df, sgn_union = preprocess_passengers(
        raw_data_path=raw_data_path,
        boundary_path=boundary_path,
        base_date=date,
        start_min=time_start,
        end_min=time_end,
        output_dir=agents_output_dir
    )

    vehicle_df = preprocess_vehicles(
        sgn_union=sgn_union,
        n_total=taxis,
        start_min=time_start,
        end_min=time_end,
        use_shift=True,
        seed=42,
        output_dir=agents_output_dir
    )

    click.echo(f"\n[DONE]")
    click.echo(f"- Passengers: {len(passenger_df)}")
    click.echo(f"- Vehicles: {len(vehicle_df)}")
    click.echo(f"- Output: {agents_output_dir}/")


@main.group()
def config():
    """Configuration management commands."""
    pass


@config.command('show')
def config_show():
    """Show current configuration."""
    click.echo("\n[DTUMOS Configuration]")
    click.echo("-" * 40)

    # Check if config.py exists
    _ensure_project_root()

    try:
        import config as cfg

        click.echo(f"Region: {cfg.TARGET_REGION}")
        click.echo(f"Date: {cfg.BASE_DATE}")
        click.echo(f"Time Range: {cfg.TIME_RANGE_START//60:02d}:00 ~ {cfg.TIME_RANGE_END//60:02d}:00")
        click.echo(f"Taxis: {cfg.NUM_TAXIS}")
        click.echo(f"Dispatch: {cfg.DISPATCH_MODE}")
        click.echo(f"Matrix: {cfg.MATRIX_MODE}")
        click.echo(f"Fast Routing: {cfg.FAST_ROUTING}")
        click.echo(f"Auto Viz: {cfg.AUTO_LAUNCH_VIZ}")
        click.echo("-" * 40)
        click.echo(f"Data Path: {cfg.RAW_DATA_PATH}")
        click.echo(f"Boundary: {cfg.BOUNDARY_PATH}")
    except ImportError:
        click.echo(click.style("config.py not found in current directory", fg='yellow'))
        click.echo("Run this command from the DTUMOS project root.")


@config.command('env')
def config_env():
    """Show environment variables."""
    click.echo("\n[Environment Variables]")
    click.echo("-" * 40)

    env_vars = [
        ('MAPBOX_TOKEN', 'Mapbox access token'),
        ('OSRM_SERVER', 'OSRM server URL'),
        ('ANTHROPIC_API_KEY', 'Anthropic API key for agentic features'),
    ]

    for var, desc in env_vars:
        value = os.environ.get(var, '')
        if value:
            # Mask sensitive values
            if 'TOKEN' in var or 'KEY' in var:
                display = value[:8] + '...' + value[-4:] if len(value) > 12 else '***'
            else:
                display = value
            click.echo(f"{var}: {display}")
        else:
            click.echo(f"{var}: " + click.style("(not set)", fg='yellow') + f" - {desc}")


# ============ Data Commands ============

@main.group()
def data():
    """Data management commands."""
    pass


@data.command('prepare')
@click.option('--city', '-c', required=True, help='City name (e.g., "Seongnam, South Korea")')
@click.option('--force', '-f', is_flag=True, help='Force re-download even if cached')
def data_prepare(city, force):
    """Download and cache city data (OSM road network + boundary)."""
    _ensure_project_root()

    from dtumos.data import DataManager

    # 도시 이름에서 키 추출
    city_key = city.split(",")[0].strip().lower().replace(" ", "_")

    click.echo(f"\n[DATA] Preparing {city}...")

    dm = DataManager(city_key)

    if dm.is_prepared() and not force:
        click.echo(click.style(f"Already prepared at {dm.city_dir}", fg='green'))
        click.echo("Use --force to re-download.")
        return

    success = dm.prepare(place_name=city, force=force)

    if success:
        click.echo(click.style("\n[SUCCESS]", fg='green'))
        click.echo(f"  Network: {dm.network_path}")
        click.echo(f"  Boundary: {dm.boundary_path}")
    else:
        click.echo(click.style("\n[FAILED]", fg='red'))


@data.command('generate-demand')
@click.option('--city', '-c', required=True, help='City key (e.g., seongnam)')
@click.option('--count', '-n', default=1000, type=int, help='Number of demand records')
@click.option('--time', '-t', default='1080-1200', help='Time range (e.g., 1080-1200)')
@click.option('--seed', '-s', default=42, type=int, help='Random seed')
def data_generate_demand(city, count, time, seed):
    """Generate synthetic demand data."""
    _ensure_project_root()

    from dtumos.data import DataManager

    try:
        time_start, time_end = map(int, time.split('-'))
    except ValueError:
        click.echo(click.style(f"Invalid time format: {time}", fg='red'))
        return

    dm = DataManager(city)

    if not dm.is_prepared():
        click.echo(click.style(f"City {city} not prepared. Run: dtumos data prepare --city ...", fg='red'))
        return

    click.echo(f"\n[DATA] Generating {count} demand records for {city}...")

    demand = dm.generate_demand(count, (time_start, time_end), seed)
    click.echo(click.style(f"\n[SUCCESS] Saved to {dm.demand_path}", fg='green'))
    click.echo(f"  Records: {len(demand)}")


@data.command('generate-vehicles')
@click.option('--city', '-c', required=True, help='City key (e.g., seongnam)')
@click.option('--count', '-n', default=100, type=int, help='Number of vehicles')
@click.option('--time', '-t', default='1080-1440', help='Work time range')
@click.option('--seed', '-s', default=42, type=int, help='Random seed')
def data_generate_vehicles(city, count, time, seed):
    """Generate vehicle data with positions on road network."""
    _ensure_project_root()

    from dtumos.data import DataManager

    try:
        time_start, time_end = map(int, time.split('-'))
    except ValueError:
        click.echo(click.style(f"Invalid time format: {time}", fg='red'))
        return

    dm = DataManager(city)

    if not dm.is_prepared():
        click.echo(click.style(f"City {city} not prepared. Run: dtumos data prepare --city ...", fg='red'))
        return

    click.echo(f"\n[DATA] Generating {count} vehicles for {city}...")

    vehicles = dm.generate_vehicles(count, (time_start, time_end), seed)
    click.echo(click.style(f"\n[SUCCESS] Saved to {dm.vehicles_path}", fg='green'))
    click.echo(f"  Vehicles: {len(vehicles)}")


@data.command('convert')
@click.option('--input', '-i', 'input_path', required=True, help='Input file path')
@click.option('--city', '-c', required=True, help='City key for output')
@click.option('--format', '-f', 'fmt', default='seongnam-taxi', help='Input format')
@click.option('--time', '-t', default=None, help='Time range filter (e.g., 1080-1200)')
def data_convert(input_path, city, fmt, time):
    """Convert raw data to standard format."""
    _ensure_project_root()

    from dtumos.data import DataManager

    dm = DataManager(city)

    time_range = None
    if time:
        try:
            time_range = tuple(map(int, time.split('-')))
        except ValueError:
            click.echo(click.style(f"Invalid time format: {time}", fg='red'))
            return

    click.echo(f"\n[DATA] Converting {input_path} ({fmt})...")

    if fmt == 'seongnam-taxi':
        from dtumos.data.demand import convert_seongnam_taxi
        demand = convert_seongnam_taxi(input_path, time_range=time_range)
        demand.to_csv(dm.demand_path, index=False)
        click.echo(click.style(f"\n[SUCCESS] Saved to {dm.demand_path}", fg='green'))
        click.echo(f"  Records: {len(demand)}")
    else:
        click.echo(click.style(f"Unknown format: {fmt}", fg='red'))


@data.command('status')
@click.option('--city', '-c', default=None, help='City key (optional)')
def data_status(city):
    """Show data cache status."""
    _ensure_project_root()

    from pathlib import Path

    data_root = Path("data/cities")

    click.echo("\n[DATA STATUS]")
    click.echo("-" * 40)

    if not data_root.exists():
        click.echo("No cached data found.")
        return

    cities = [city] if city else [d.name for d in data_root.iterdir() if d.is_dir()]

    for c in cities:
        from dtumos.data import DataManager
        dm = DataManager(c)
        status = dm.status()

        icons = {True: click.style("[OK]", fg='green'), False: click.style("[--]", fg='red')}

        click.echo(f"\n{c}:")
        click.echo(f"  {icons[status['network']]} network.pkl")
        click.echo(f"  {icons[status['boundary']]} boundary.geojson")
        click.echo(f"  {icons[status['demand']]} demand.csv")
        click.echo(f"  {icons[status['vehicles']]} vehicles.csv")


# ============ Agent Commands ============

@main.command()
@click.argument('request', nargs=-1)
@click.option('--max-iterations', '-i', default=3, type=int, help='Maximum optimization iterations')
@click.option('--fast', is_flag=True, default=True, help='Use fast routing mode')
@click.option('--verbose', '-v', is_flag=True, help='Show detailed output')
def agent(request, max_iterations, fast, verbose):
    """
    Run agentic optimization from natural language.

    Examples:

        dtumos agent minimize wait time with 200 taxis

        dtumos agent "optimize dispatch for high utilization"

        dtumos agent create dispatch algorithm for zone-based priority
    """
    import asyncio

    _ensure_project_root()

    # Join request parts
    request_text = ' '.join(request)

    if not request_text:
        click.echo(click.style("Error: Please provide a request", fg='red'))
        click.echo("\nExamples:")
        click.echo("  dtumos agent minimize wait time with 200 taxis")
        click.echo("  dtumos agent \"optimize dispatch for high utilization\"")
        return

    click.echo()
    click.echo("=" * 50)
    click.echo("  DTUMOS Agentic AI")
    click.echo("=" * 50)
    click.echo(f"  Request: {request_text}")
    click.echo(f"  Max iterations: {max_iterations}")
    click.echo("=" * 50)

    try:
        from dtumos.agentic.graph import run_optimization_sync, get_workflow_summary

        click.echo("\n[PROCESSING] Running agentic workflow...")

        result = run_optimization_sync(
            request=request_text,
            max_iterations=max_iterations,
            fast_mode=fast,
        )

        # Display results
        click.echo("\n[RESULT]")
        click.echo("-" * 40)

        phase = result.get("phase", "unknown")
        if hasattr(phase, 'value'):
            phase = phase.value

        if phase == "completed":
            click.echo(click.style("Status: Completed", fg='green'))
        elif phase == "failed":
            click.echo(click.style("Status: Failed", fg='red'))
        else:
            click.echo(f"Status: {phase}")

        click.echo(f"Iterations: {result.get('iteration', 0) + 1}")

        if result.get("algorithm_name"):
            click.echo(f"Algorithm: {result.get('algorithm_name')}")

        if result.get("best_metrics"):
            click.echo("\nBest Metrics:")
            for key, value in result["best_metrics"].items():
                if isinstance(value, float):
                    if "rate" in key.lower():
                        click.echo(f"  {key}: {value:.1%}")
                    else:
                        click.echo(f"  {key}: {value:.2f}")
                else:
                    click.echo(f"  {key}: {value}")

        if result.get("insights"):
            click.echo("\nInsights:")
            for insight in result["insights"][:3]:
                click.echo(f"  - {insight}")

        if result.get("recommendations"):
            click.echo("\nRecommendations:")
            for rec in result["recommendations"][:2]:
                click.echo(f"  - {rec}")

        if verbose and result.get("messages"):
            click.echo("\n[MESSAGES]")
            for msg in result["messages"][-5:]:
                role = msg.get("role", "system")
                content = msg.get("content", "")
                click.echo(f"  [{role}] {content[:80]}...")

        click.echo()
        click.echo("=" * 50)

    except ImportError as e:
        click.echo(click.style(f"\n[ERROR] Agentic module not available: {e}", fg='red'))
        click.echo("\nInstall with: pip install dtumos[agentic]")
        click.echo("Required packages: langgraph, langchain-anthropic")

    except Exception as e:
        click.echo(click.style(f"\n[ERROR] {e}", fg='red'))
        if verbose:
            import traceback
            click.echo(traceback.format_exc())


@main.command()
@click.option('--type', '-t', 'algo_type', default='all',
              type=click.Choice(['dispatch', 'relocation', 'multimodal', 'all']),
              help='Algorithm type to list')
def algorithms(algo_type):
    """List available algorithms."""
    _ensure_project_root()

    click.echo("\n[ALGORITHMS]")
    click.echo("-" * 40)

    # Built-in algorithms
    click.echo("\nBuilt-in:")
    click.echo("  dispatch:")
    click.echo("    - in_order (FIFO dispatch)")
    click.echo("    - ortools (Optimal matching)")

    # Try to load registered algorithms
    try:
        from dtumos.agentic.registry import AlgorithmRegistry

        if algo_type == "all":
            registered = AlgorithmRegistry.list_all()
        else:
            registered = {algo_type: AlgorithmRegistry.list_by_type(algo_type)}

        if any(registered.values()):
            click.echo("\nRegistered:")
            for atype, names in registered.items():
                if names:
                    click.echo(f"  {atype}:")
                    for name in names:
                        info = AlgorithmRegistry.get_info(atype, name)
                        source = info.get("source", "user")
                        click.echo(f"    - {name} ({source})")
        else:
            click.echo("\nNo custom algorithms registered.")

    except ImportError:
        click.echo("\n(Install dtumos[agentic] for custom algorithms)")


@main.command()
@click.argument('name')
@click.option('--type', '-t', 'algo_type', required=True,
              type=click.Choice(['dispatch', 'relocation', 'multimodal']),
              help='Algorithm type')
@click.option('--objective', '-o', required=True, help='Optimization objective')
@click.option('--constraint', '-c', multiple=True, help='Constraints (can specify multiple)')
def generate(name, algo_type, objective, constraint):
    """Generate a new algorithm from specifications.

    Example:

        dtumos generate MyDispatcher -t dispatch -o "minimize wait time" -c "max pickup 10 min"
    """
    import asyncio

    _ensure_project_root()

    click.echo(f"\n[GENERATE] Creating {algo_type} algorithm: {name}")
    click.echo(f"  Objective: {objective}")
    if constraint:
        click.echo(f"  Constraints: {', '.join(constraint)}")

    try:
        from dtumos.agentic.generator import AlgorithmGenerator

        generator = AlgorithmGenerator()

        result = generator.generate_sync(
            algorithm_type=algo_type,
            objective=objective,
            constraints=list(constraint),
            name=name,
        )

        if result.success:
            click.echo(click.style("\n[SUCCESS] Algorithm generated!", fg='green'))
            click.echo(f"  Name: {result.algorithm_name}")
            click.echo(f"  Type: {result.algorithm_type}")

            # Show code preview
            click.echo("\nCode preview:")
            click.echo("-" * 40)
            lines = result.code.split('\n')[:20]
            for line in lines:
                click.echo(f"  {line}")
            if len(result.code.split('\n')) > 20:
                click.echo("  ...")

            # Prompt to save
            click.echo("\nTo register this algorithm, use:")
            click.echo(f"  dtumos-mcp create_algorithm --name {name} --type {algo_type}")

        else:
            click.echo(click.style(f"\n[FAILED] {result.error}", fg='red'))

    except ImportError as e:
        click.echo(click.style(f"\n[ERROR] {e}", fg='red'))
        click.echo("Install with: pip install dtumos[agentic]")


def _ensure_project_root():
    """Ensure we're in the project root directory and config is importable."""
    # Look for pyproject.toml or main.py as indicators
    if not os.path.exists('pyproject.toml') and not os.path.exists('main.py'):
        # Try to find project root
        current = os.getcwd()
        while current != os.path.dirname(current):
            if os.path.exists(os.path.join(current, 'pyproject.toml')):
                os.chdir(current)
                break
            current = os.path.dirname(current)
        else:
            click.echo(click.style("Warning: Could not find DTUMOS project root", fg='yellow'))
            return

    # Add current directory to sys.path for config.py import
    cwd = os.getcwd()
    if cwd not in sys.path:
        sys.path.insert(0, cwd)


if __name__ == '__main__':
    main()
