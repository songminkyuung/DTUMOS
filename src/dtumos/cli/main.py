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
@click.option('--taxis', '-n', default=100, type=int, help='Number of taxis')
@click.option('--time', '-t', default='1080-1440', help='Time range (e.g., 1080-1440 for 18:00-24:00)')
@click.option('--dispatch', '-d', default='in_order', type=click.Choice(['in_order', 'ortools']), help='Dispatch algorithm')
@click.option('--matrix', '-m', default='street_distance', type=click.Choice(['haversine_distance', 'street_distance', 'ETA']), help='Distance matrix mode')
@click.option('--date', default='2024-04-18', help='Base date (YYYY-MM-DD)')
@click.option('--scenario', '-s', default='scenario_base', help='Scenario name')
@click.option('--fast-routing', is_flag=True, help='Use straight-line routing (faster)')
@click.option('--no-viz', is_flag=True, help='Skip visualization after simulation')
@click.option('--viz-mode', default='dev', type=click.Choice(['dev', 'serve']), help='Visualization mode')
def run(region, taxis, time, dispatch, matrix, date, scenario, fast_routing, no_viz, viz_mode):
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
    configs['add_board_time'] = 0.2
    configs['add_disembark_time'] = 0.2

    # Mapbox settings (from environment or defaults)
    configs['mapbox_token'] = os.environ.get('MAPBOX_TOKEN', 'pk.eyJ1Ijoic3BlYXI1MzA2IiwiYSI6ImNremN5Z2FrOTI0ZGgycm45Mzh3dDV6OWQifQ.kXGWHPRjnVAEHgVgLzXn2g')
    configs['mapbox_style'] = 'mapbox://styles/spear5306/ckzcz5m8w002814o2coz02sjc'
    configs['map_center_lon'] = 127.12
    configs['map_center_lat'] = 37.42
    configs['map_zoom'] = 11

    # Preprocess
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

    click.echo("\n[CONFIG]")
    click.echo(f"- Vehicles: {len(vehicles)}")
    click.echo(f"- Time Range: {time_start//60:02d}:00 ~ {time_end//60:02d}:00")
    click.echo(f"- Passengers: {len(passengers)}")

    passengers, vehicles = get_preprocessed_data(passengers, vehicles, configs)
    click.echo(f"- Passengers (filtered): {len(passengers)}")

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
