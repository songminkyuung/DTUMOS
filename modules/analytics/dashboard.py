import os 
import json 
import numpy as np
import pandas as pd
import geopandas as gpd
import osmnx as ox
import shutil
from modules.engine.config_manager import base_configs
from .service_charts import figure_1, figure_2, figure_3
from .fleet_charts import figure_4, figure_5
from .spatial_charts import figure_6_7_N_8_9, figure_10, figure_11


# Dashboard configuration settings
dashboard_config = {
    'base_path': './simul_result/scenario_base/',
    'save_figure_path': "./visualization/dashboard/assets/figure/",
    'save_file_path': "./visualization/dashboard/assets/data/",
    'save_html_path': "./visualization/dashboard/assets/html/",
    'region_boundary_file_path': "./data/etc/seongnam_boundary.geojson",
    'time_range': [0, 1440],
    'target_region_name': '성남시',
}


# Main function to generate all dashboard materials
def generate_dashboard_materials(dashboard_config, simulation_name=None, mapbox_token=None):
    simulation_configuration_for_dashboard(dashboard_config['base_path'], dashboard_config['save_file_path'], simulation_name)

    generate_level_of_service_figures(dashboard_config['base_path'], dashboard_config['save_figure_path'],
                                dashboard_config['time_range'], simulation_name)
    generate_vehicle_operation_figures(dashboard_config['base_path'], dashboard_config['save_figure_path'],
                                        dashboard_config['time_range'], simulation_name)
    generate_spatial_distribution_figures(dashboard_config['base_path'], dashboard_config['save_figure_path'], dashboard_config['region_boundary_file_path'],
                                    dashboard_config['time_range'],
                                    dashboard_config['target_region_name'], mapbox_token, simulation_name)


# Generate level of service analysis figures
def generate_level_of_service_figures(base_path, save_path, time_range, simulation_name=None):
    time_bins = [tm for tm in range(time_range[0], time_range[1], 60)]
    time_bins.append(np.inf)
    time_single_labels = [str(int(tm/60)).zfill(2) + ":00" for tm in range(time_range[0], time_range[1], 60)]
    time_double_labels = [str(int(tm/60)).zfill(2) + '-' + str(int(tm/60)+1).zfill(2) for tm in range(time_range[0], time_range[1], 60)]

    figure_1(base_path, time_range=time_range, time_bins=time_bins, time_single_labels=time_single_labels, simulation_name=simulation_name, save_path=save_path)
    figure_2(base_path, time_bins=time_bins, time_single_labels=time_single_labels, time_double_labels=time_double_labels, simulation_name=simulation_name, save_path=save_path)
    figure_3(base_path, time_range=time_range, time_bins=time_bins, time_single_labels=time_single_labels, simulation_name=simulation_name, save_path=save_path)


# Generate vehicle operation status figures
def generate_vehicle_operation_figures(base_path, save_path, time_range, simulation_name=None):
    time_bins = [tm for tm in range(time_range[0], time_range[1], 60)]
    time_bins.append(np.inf)
    time_single_labels = [str(int(tm/60)).zfill(2) + ":00" for tm in range(time_range[0], time_range[1], 60)]

    figure_4(base_path, time_range=time_range, time_single_labels=time_single_labels, simulation_name=simulation_name, save_path=save_path)
    figure_5(base_path, time_bins=time_bins, time_single_labels=time_single_labels, simulation_name=simulation_name, save_path=save_path)


# Generate spatial distribution figures
def generate_spatial_distribution_figures(base_path, save_path, region_boundary_file_path, time_range, target_region_name, mapboxKey=None, simulation_name=None):
    # Mapbox 토큰 (.env 파일 또는 환경변수에서 로드)
    if mapboxKey is None:
        mapboxKey = os.environ.get('MAPBOX_TOKEN', '')
        if not mapboxKey:
            print("[WARN] MAPBOX_TOKEN not set. Spatial figures may not render correctly.")
            print("       Set it in .env file or as environment variable.")
    place_geometry = ox.geocode_to_gdf([target_region_name])
    region_boundary = gpd.read_file(region_boundary_file_path)
    region_boundary = region_boundary.loc[region_boundary['SGG_NM'].str.contains(target_region_name)].reset_index(drop=True)
    
    figure_6_7_N_8_9(base_path, place_geometry, mapboxKey=mapboxKey, time_range=time_range, status='pickup', simulation_name=simulation_name, save_path=save_path)
    figure_6_7_N_8_9(base_path, place_geometry, mapboxKey=mapboxKey, time_range=time_range, status='dropoff', simulation_name=simulation_name, save_path=save_path)
    figure_10(base_path, place_geometry, region_boundary, mapboxKey=mapboxKey, simulation_name=simulation_name, save_path=save_path)
    figure_11(base_path, place_geometry, region_boundary, mapboxKey=mapboxKey, simulation_name=simulation_name, save_path=save_path)


# Generate simulation configuration statistics
def simulation_configuration_for_dashboard(base_path, save_path, simulation_name=None):
    simul_result_inf = {
        'total_calls': [],
        'failed_calls': [],
        'failure_rate': [],
        'vehicles_driven': []
    }
    
    if simulation_name:
        folders_to_process = [simulation_name]
    else:
        folders_to_process = [fd for fd in os.listdir(base_path) 
                            if not fd.startswith('.') and 
                            os.path.isdir(os.path.join(base_path, fd)) and 
                            fd.startswith("simulation_")]
    
    for fd_nm in folders_to_process: 
        passengers = pd.read_json(base_path + fd_nm + '/passenger_marker.json')
        passenger_number = len(set(passengers['passenger_id']))
        simul_result_inf['total_calls'].append(passenger_number)
        
        records = pd.read_csv(base_path + fd_nm + '/record.csv')
        records['operating_vehicle_cnt'] = records['empty_vehicle_cnt'] + records['driving_vehicle_cnt']
        failed_calls_num = records['fail_passenger_cnt'].iloc[-1]
        failure_rate = round((failed_calls_num / passenger_number) * 100, 2)    
        simul_result_inf['failed_calls'].append(failed_calls_num)
        simul_result_inf['failure_rate'].append(failure_rate)
        
        vehicles = pd.read_json(base_path + fd_nm + '/vehicle_marker.json')
        vehicle_id_1 = set(vehicles['vehicle_id'])
        trips = pd.read_json(base_path + fd_nm + '/trip.json')
        vehicle_id_2 = set(trips['vehicle_id'])
        vehicle_driven_num = len(vehicle_id_1 & vehicle_id_2)
        simul_result_inf['vehicles_driven'].append(vehicle_driven_num)

    simul_result_inf = pd.DataFrame(simul_result_inf)
    
    if simulation_name:
        simul_result_inf = simul_result_inf.iloc[0:1]
    else:
        simul_result_inf = pd.DataFrame(simul_result_inf.mean()).T

    simul_result_inf[['total_calls', 'failed_calls', 'vehicles_driven']] = simul_result_inf[['total_calls', 'failed_calls', 'vehicles_driven']].fillna(0).astype(int)
    simul_result_inf['failure_rate'] = round(simul_result_inf['failure_rate'], 2)

    if save_path is not None:
        # NaN을 null로 변환하여 JSON 호환성 보장
        simul_result_inf = simul_result_inf.where(pd.notnull(simul_result_inf), None)
        simul_result_inf.to_json(f'{save_path}stats.json', orient='records', default_handler=str)
    else:
        return simul_result_inf


# Generate detailed simulation result JSON
def generate_simulation_result_json(passengers, trip, records, time_range=[0, 1440]):
    trip['start_time'] = [ts[0] for ts in trip['timestamp']]
    trip['end_time'] = [ts[-1] for ts in trip['timestamp']]
    passengers['start_time'] = [ts[0] for ts in passengers['timestamp']]
    passengers['end_time'] = [ts[-1] for ts in passengers['timestamp']]

    # Initialize result lists
    driving_vehicle_num_lst = []
    dispatched_vehicle_num_lst = []
    occupied_vehicle_num_lst = []
    empty_vehicle_num_lst = []
    fail_passenger_cumNum_lst = []
    waiting_passenger_num_lst = []
    average_waiting_time_lst = []
    current_waiting_time_dict_lst = []

    # Process each time step
    for tm in range(time_range[0], time_range[1]):
        current_record = records.loc[(records['time'] == tm)].reset_index(drop=True)

        if current_record.empty:
            # Set default values for missing records
            driving_vehicle_num = 0
            dispatched_vehicle_num = 0
            occupied_vehicle_num = 0
            empty_vehicle_num = 0
            fail_passenger_cumNum = 0
            waiting_passenger_num = 0
            average_waiting_time = 0
            current_waiting_time_dict = {}
        else:
            # Extract vehicle counts from records
            empty_vehicle_num = current_record['empty_vehicle_cnt'].iloc[0]
            driving_vehicle_num = current_record['driving_vehicle_cnt'].iloc[0]
            fail_passenger_cumNum = current_record['fail_passenger_cnt'].iloc[0]

            # Calculate active vehicle categories
            operating_vehicle = trip.loc[(trip['start_time'] <= tm) & (trip['end_time'] >= tm)].drop_duplicates('vehicle_id')
            dispatched_vehicle = operating_vehicle.loc[operating_vehicle['board'] == 0]
            occupied_vehicle = operating_vehicle.loc[operating_vehicle['board'] == 1]

            dispatched_vehicle_num = len(dispatched_vehicle)
            occupied_vehicle_num = len(occupied_vehicle)

            # Calculate waiting passenger statistics
            waiting_passengers = passengers.loc[(passengers['start_time'] <= tm) & (passengers['end_time'] >= tm)].copy()
            waiting_passenger_num = len(waiting_passengers)

            if not waiting_passengers.empty:
                waiting_passengers['wait_time'] = tm - waiting_passengers['start_time']
                average_waiting_time = np.mean(waiting_passengers['wait_time'])

                waiting_passengers['wait_time_cate'] = pd.cut(
                    waiting_passengers['wait_time'],
                    bins=[0, 10, 20, 30, 40, 50, np.inf],
                    labels=[0, 10, 20, 30, 40, 50],
                    right=False
                )
                waiting_time_dictionary = round(
                    waiting_passengers['wait_time_cate'].value_counts(normalize=True) * 100, 2
                ).to_dict()
                current_waiting_time_dict = {str(k): v for k, v in waiting_time_dictionary.items()}
            else:
                average_waiting_time = 0
                current_waiting_time_dict = {}

        # Append values to lists
        driving_vehicle_num_lst.append(driving_vehicle_num)
        dispatched_vehicle_num_lst.append(dispatched_vehicle_num)
        occupied_vehicle_num_lst.append(occupied_vehicle_num)
        empty_vehicle_num_lst.append(empty_vehicle_num)
        fail_passenger_cumNum_lst.append(fail_passenger_cumNum)
        waiting_passenger_num_lst.append(waiting_passenger_num)
        average_waiting_time_lst.append(round(average_waiting_time, 1))
        current_waiting_time_dict_lst.append(current_waiting_time_dict)

    results = pd.DataFrame({
        'time': range(time_range[0], time_range[1]),
        'driving_vehicle_num': driving_vehicle_num_lst,
        'dispatched_vehicle_num': dispatched_vehicle_num_lst,
        'occupied_vehicle_num': occupied_vehicle_num_lst,
        'empty_vehicle_num': empty_vehicle_num_lst,
        'fail_passenger_cumNum': fail_passenger_cumNum_lst,
        'waiting_passenger_num': waiting_passenger_num_lst,
        'average_waiting_time': average_waiting_time_lst,
        'current_waiting_time_dict': current_waiting_time_dict_lst
    })

    return results

# Sync simulation results to npm visualization
def sync_to_npm(simul_configs):
    source_dir = simul_configs['save_path']
    target_dir = './visualization/simulation/public/data'
    
    files_to_copy = [
        'passenger_marker.json',
        'vehicle_marker.json', 
        'trip.json',
        'record.csv',
        'result.json'
    ]
    
    os.makedirs(target_dir, exist_ok=True)
    
    for file_name in files_to_copy:
        source_file = os.path.join(source_dir, file_name)
        target_file = os.path.join(target_dir, file_name)
        
        if os.path.exists(source_file):
            shutil.copy2(source_file, target_file)
    config_path = os.path.join(target_dir, 'sim_config.json')
    config_data = {
        "TIME_RANGE_START": simul_configs['time_range'][0],
        "TIME_RANGE_END": simul_configs['time_range'][1],
        "NUM_TAXIS": simul_configs.get('num_taxis', None),
        "BASE_DATE": simul_configs.get('base_date', None),
        "MAPBOX_TOKEN": simul_configs.get('mapbox_token', None),
        "MAPBOX_STYLE": simul_configs.get('mapbox_style', None),
        "MAP_CENTER_LON": simul_configs.get('map_center_lon', 127.12),
        "MAP_CENTER_LAT": simul_configs.get('map_center_lat', 37.42),
        "MAP_ZOOM": simul_configs.get('map_zoom', 11),
        "VIZ_LAYER_MODE": simul_configs.get('viz_layer_mode', 'auto')
    }
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config_data, f, ensure_ascii=False, indent=2)

    print(f"- Configuration saved → {config_path}")

# Generate HTML and JS files for specific simulation
def generate_html_js_files(simulation_name):
    stats_json_path = f'./visualization/dashboard/assets/data/{simulation_name}_data/stats.json'
    
    try:
        with open(stats_json_path, 'r') as f:
            stats_data = json.load(f)[0]  
            
        total_calls = stats_data['total_calls']
        failed_calls = stats_data['failed_calls']
        failure_rate = stats_data['failure_rate']
        vehicles_driven = stats_data['vehicles_driven']
                
    except Exception as e:
        print(f"stats.json 읽기 실패, 기본값 사용: {e}")
        total_calls = 0
        failed_calls = 0
        failure_rate = 0.0
        vehicles_driven = 0
    
    # Generate JavaScript template with embedded data
    js_template = f"""// Stats Loader for {simulation_name}
(function() {{
    const statsData = {{
        total_calls: {total_calls},
        failed_calls: {failed_calls},
        failure_rate: {failure_rate},
        vehicles_driven: {vehicles_driven}
    }};
    
    window.addEventListener('DOMContentLoaded', function() {{
        console.log('통계 데이터 적용 중...', statsData);
        
        const totalCallsEl = document.getElementById('total-calls');
        const failedCallsEl = document.getElementById('total-failed-calls');
        const failureRateEl = document.getElementById('failure-rate');
        const vehiclesDrivenEl = document.getElementById('vehicles-driven');
        
        if (totalCallsEl) totalCallsEl.textContent = statsData.total_calls.toLocaleString();
        if (failedCallsEl) failedCallsEl.textContent = statsData.failed_calls.toLocaleString();
        if (failureRateEl) failureRateEl.textContent = statsData.failure_rate.toFixed(2);
        if (vehiclesDrivenEl) vehiclesDrivenEl.textContent = statsData.vehicles_driven.toLocaleString();
        
        console.log('통계 데이터 적용 완료!');
    }});
}})();
"""
    
    # Load and modify HTML template
    template_path = './visualization/dashboard/index_simulation_base.html'
    with open(template_path, 'r', encoding='utf-8') as f:
        html_content = f.read()
    
    html_content = html_content.replace('simulation_base_figures', f'{simulation_name}_figures')
    html_content = html_content.replace(
        '<script src="./assets/js/stats-loader.js"></script>',
        f'<script src="../js/simulation_stats/stats-loader_{simulation_name}.js"></script>'
    )
    html_content = html_content.replace('./assets/css/', '../css/')
    html_content = html_content.replace('./assets/js/', '../js/')
    html_content = html_content.replace('./assets/figure/', '../figure/')

    # Create directories and save files
    os.makedirs('./visualization/dashboard/assets/js/simulation_stats/', exist_ok=True)
    
    js_path = f'./visualization/dashboard/assets/js/simulation_stats/stats-loader_{simulation_name}.js'
    html_path = f'./visualization/dashboard/assets/html/index_{simulation_name}.html'
    
    with open(js_path, 'w', encoding='utf-8') as f:
        f.write(js_template)
    
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    return html_path, js_path


def serve_visualization(port=3000, open_browser=True):
    """
    Start a simple HTTP server to serve the React visualization.

    Args:
        port: Port number for the server (default: 3000)
        open_browser: Whether to automatically open the browser

    Returns:
        Server thread (can be used to stop the server)
    """
    import http.server
    import socketserver
    import threading
    import webbrowser

    # Serve from React public directory
    web_dir = os.path.join(os.path.dirname(__file__), '..', '..',
                          'visualization', 'simulation', 'public')
    web_dir = os.path.abspath(web_dir)

    if not os.path.exists(web_dir):
        print(f"[ERROR] Visualization directory not found: {web_dir}")
        return None

    os.chdir(web_dir)

    handler = http.server.SimpleHTTPRequestHandler

    # Suppress logging
    handler.log_message = lambda *args: None

    try:
        httpd = socketserver.TCPServer(("", port), handler)
    except OSError as e:
        if e.errno == 10048:  # Port already in use (Windows)
            print(f"[INFO] Port {port} already in use, trying {port + 1}")
            return serve_visualization(port + 1, open_browser)
        raise

    def serve_forever():
        print(f"\n[SERVER] Visualization server running at http://localhost:{port}")
        print("[SERVER] Press Ctrl+C to stop")
        httpd.serve_forever()

    server_thread = threading.Thread(target=serve_forever, daemon=True)
    server_thread.start()

    if open_browser:
        url = f"http://localhost:{port}"
        webbrowser.open(url)
        print(f"[BROWSER] Opened {url}")

    return httpd


def launch_visualization(mode='dev', open_browser=True):
    """
    Launch the visualization in the specified mode.

    Args:
        mode: 'dev' for npm run start, 'serve' for simple HTTP server
        open_browser: Whether to automatically open the browser
    """
    import subprocess
    import webbrowser

    viz_dir = os.path.join(os.path.dirname(__file__), '..', '..',
                          'visualization', 'simulation')
    viz_dir = os.path.abspath(viz_dir)

    if mode == 'dev':
        # Find npm executable (npm.cmd on Windows, npm on Unix)
        import shutil
        npm_cmd = shutil.which('npm')
        if npm_cmd is None:
            print("[WARN] npm not found, falling back to simple HTTP server")
            return serve_visualization(3000, open_browser)

        # Check if node_modules exists
        node_modules = os.path.join(viz_dir, 'node_modules')
        if not os.path.exists(node_modules):
            print("[INFO] Installing dependencies (npm install)...")
            subprocess.run([npm_cmd, 'install'], cwd=viz_dir, check=True)

        # Start dev server
        print("[INFO] Starting React dev server...")
        if open_browser:
            if os.name == 'nt':
                subprocess.Popen([npm_cmd, 'start'], cwd=viz_dir,
                               creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                subprocess.Popen([npm_cmd, 'start'], cwd=viz_dir)
        else:
            subprocess.Popen([npm_cmd, 'start'], cwd=viz_dir,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        print("[INFO] React dev server starting at http://localhost:3000")

    elif mode == 'serve':
        return serve_visualization(3000, open_browser)

    else:
        raise ValueError(f"Unknown mode: {mode}. Use 'dev' or 'serve'")

