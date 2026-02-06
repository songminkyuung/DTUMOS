import os
import json
import pandas as pd
from typing import Dict, List, Any


# In-memory buffer for JSON data (avoids repeated file I/O)
_json_buffers: Dict[str, List[Any]] = {}


def init_json_buffers():
    """Initialize/reset JSON buffers at simulation start."""
    global _json_buffers
    _json_buffers = {}


def get_json_buffer(file_name: str) -> List[Any]:
    """Get buffer for a specific file."""
    global _json_buffers
    if file_name not in _json_buffers:
        _json_buffers[file_name] = []
    return _json_buffers[file_name]


def _convert_numpy_types(obj):
    """Convert numpy types to Python native types for JSON serialization."""
    import numpy as np
    if isinstance(obj, dict):
        return {k: _convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_convert_numpy_types(v) for v in obj]
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


def flush_json_buffers(save_path: str):
    """Write all buffered data to files at once (call at simulation end)."""
    global _json_buffers
    for file_name, data in _json_buffers.items():
        if data:
            file_path = os.path.join(save_path, f'{file_name}.json')
            # Convert numpy types to native Python types
            data = _convert_numpy_types(data)
            with open(file_path, 'w') as f:
                json.dump(data, f)
    _json_buffers = {}


# Generate directory path for saving simulation results
def generate_path_to_save(result_folder_name=None, additional_path=None):
    # Create base directory
    base_path = os.path.join(os.getcwd(), "simul_result") 
    if not os.path.isdir(base_path):
        os.mkdir(base_path)
        
    # Add additional path if specified
    if additional_path is not None:
        base_path = os.path.join(base_path, additional_path)
        if not os.path.isdir(base_path):
            os.mkdir(base_path)
    
    # Create result folder with unique name
    if result_folder_name is not None:
        if result_folder_name not in os.listdir(base_path):
            base_path = os.path.join(base_path, result_folder_name)
            os.mkdir(base_path)
        else:
            # Generate unique folder name if exists
            result_folder_name = f"simulation_{len(os.listdir(base_path)) + 1}"
            base_path = os.path.join(base_path, result_folder_name)
            os.mkdir(base_path)
    else:
        # Auto-generate folder name
        result_folder_name = f"simulation_{len(os.listdir(base_path)) + 1}"
        base_path = os.path.join(base_path, result_folder_name)
        os.mkdir(base_path)
        
    return base_path


# Save data to JSON file (buffered - accumulates in memory, writes at end)
def save_json_data(current_data, save_path, file_name):
    """Append data to in-memory buffer (fast). Call flush_json_buffers() to write."""
    buffer = get_json_buffer(file_name)
    buffer.extend(current_data)


# Legacy function for immediate file write (use only when needed)
def save_json_data_immediate(current_data, save_path, file_name):
    """Write data to file immediately (slower, for debugging)."""
    file_path = os.path.join(save_path, f'{file_name}.json')

    if os.path.isfile(file_path):
        with open(file_path, 'r') as f:
            prior_data = json.load(f)
        prior_data.extend(current_data)
        with open(file_path, 'w') as f:
            json.dump(prior_data, f)
    else:
        with open(file_path, 'w') as f:
            json.dump(current_data, f)    


# Track simulation progress (records saved to CSV, visualized in React dashboard)
def checking_progress(simulation_record, current_time, requested_passenger,
                     fail_passenger, empty_vehicle, active_vehicle, inform):

    time_range = inform['time_range']
    save_path = inform['save_path']

    # Record current simulation state
    current_record = pd.DataFrame({
        'time': [current_time],
        'waiting_passenger_cnt': [len(requested_passenger)],
        'fail_passenger_cnt': [len(fail_passenger)],
        'empty_vehicle_cnt': [len(empty_vehicle)],
        'driving_vehicle_cnt': [len(active_vehicle)]
    })

    simulation_record = pd.concat([simulation_record, current_record], ignore_index=True)

    # Save record at final step (visualization handled by React dashboard)
    if current_time == (time_range[-1] - 1):
        simulation_record.to_csv(os.path.join(save_path, 'record.csv'), index=False)

    return simulation_record