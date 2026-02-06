import os
import json
import numpy as np
import pandas as pd
import shutil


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
    target_dir = './frontend/public/data'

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
                          'frontend', 'public')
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
                          'frontend')
    viz_dir = os.path.abspath(viz_dir)

    if mode == 'dev':
        # Find npm executable (npm.cmd on Windows, npm on Unix)
        import shutil
        import socket
        npm_cmd = shutil.which('npm')
        if npm_cmd is None:
            print("[WARN] npm not found, falling back to simple HTTP server")
            return serve_visualization(3000, open_browser)

        # Check if node_modules exists
        node_modules = os.path.join(viz_dir, 'node_modules')
        if not os.path.exists(node_modules):
            print("[INFO] Installing dependencies (npm install)...")
            subprocess.run([npm_cmd, 'install'], cwd=viz_dir, check=True)

        # Find a free port starting from 3000
        port = 3000
        while port < 3010:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(('localhost', port)) != 0:
                    break
            port += 1

        env = os.environ.copy()
        env['PORT'] = str(port)

        # Start dev server
        print(f"[INFO] Starting React dev server on port {port}...")
        if open_browser:
            if os.name == 'nt':
                subprocess.Popen([npm_cmd, 'start'], cwd=viz_dir, env=env,
                               creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                subprocess.Popen([npm_cmd, 'start'], cwd=viz_dir, env=env,
                               stdin=subprocess.DEVNULL)
        else:
            subprocess.Popen([npm_cmd, 'start'], cwd=viz_dir, env=env,
                           stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        print(f"[INFO] React dev server starting at http://localhost:{port}")

    elif mode == 'serve':
        return serve_visualization(3000, open_browser)

    else:
        raise ValueError(f"Unknown mode: {mode}. Use 'dev' or 'serve'")
