import numpy as np
import pandas as pd
import asyncio
from multiprocess import Pool

from modules.routing.osrm_client import osrm_routing_machine, osrm_routing_batch
from modules.utils.distance_utils import calculate_straight_distance

# Import Table API client (optional - graceful fallback if not available)
try:
    from modules.routing.osrm_table import (
        OSRMTableClient,
        OSRMTableConfig,
        get_travel_times_sync
    )
    TABLE_API_AVAILABLE = True
except ImportError:
    TABLE_API_AVAILABLE = False


# Use Table API for batch distance matrix calculation
def table_api_cost_matrix(sources: list, destinations: list) -> np.ndarray:
    """
    Calculate cost matrix using OSRM Table API.

    Much faster than sequential /route calls.
    Returns distances in km.
    """
    if not TABLE_API_AVAILABLE:
        raise RuntimeError("Table API not available. Install aiohttp: pip install aiohttp")

    async def _fetch():
        # OSRMTableConfig defaults auto-detect server (local → public fallback)
        config = OSRMTableConfig(max_concurrent=16, chunk_sources=100)
        async with OSRMTableClient(config) as client:
            result = await client.get_distance_matrix(sources, destinations)
            return result.distances / 1000.0  # Convert to km

    return asyncio.run(_fetch())


# Prepare passenger and vehicle data for cost matrix calculation
def cost_matrix_data_prepare(passenger, vehicle, simul_configs):
    if simul_configs['matrix_mode'] == 'ETA':
        # ETA mode uses full dataframes
        pass
    else:
        # Extract coordinates for distance calculations
        passenger = passenger[['ride_lat', 'ride_lon']].values.tolist()
        vehicle = vehicle[['lat', 'lon']].values.tolist()
    return passenger, vehicle


# Calculate ETA-based cost matrix
def eta_cost_matrix(active_passenger, empty_vehicle, time, simul_configs):
    YMD = simul_configs['YMD']
    eta_model = simul_configs['eta_model']

    # Extract time features
    target_minute = time % 60
    target_hour = time // 60
    target_weekday = YMD.weekday()
    target_holiday = 1 if target_weekday >= 5 else 0

    n_vehicles = len(empty_vehicle)
    n_passengers = len(active_passenger)

    # Extract coordinates as lists
    vehicle_coords = list(zip(empty_vehicle['lat'].tolist(), empty_vehicle['lon'].tolist()))
    passenger_coords = list(zip(active_passenger['ride_lat'].tolist(), active_passenger['ride_lon'].tolist()))

    # Get OSRM distance matrix using Table API (much faster than individual routes)
    # This returns an M×N matrix where M=vehicles, N=passengers
    if TABLE_API_AVAILABLE:
        try:
            osrm_distance_matrix = table_api_cost_matrix(vehicle_coords, passenger_coords)
            # osrm_distance_matrix is already in km
        except Exception as e:
            print(f"[ETA] Table API failed: {e}, falling back to batch routing")
            osrm_distance_matrix = _eta_fallback_distance_matrix(vehicle_coords, passenger_coords)
    else:
        osrm_distance_matrix = _eta_fallback_distance_matrix(vehicle_coords, passenger_coords)

    # Expand coordinates and distances for ETA model input
    if n_passengers >= n_vehicles:
        # Shape: (n_passengers, n_vehicles) -> flatten in row-major order
        ride_lat = [v[0] for v in vehicle_coords] * n_passengers
        ride_lon = [v[1] for v in vehicle_coords] * n_passengers
        alight_lat = np.repeat([p[0] for p in passenger_coords], n_vehicles).tolist()
        alight_lon = np.repeat([p[1] for p in passenger_coords], n_vehicles).tolist()
        # osrm_distance_matrix is (n_vehicles, n_passengers), need (n_passengers, n_vehicles) flattened
        osrm_distances = osrm_distance_matrix.T.flatten().tolist()
    else:
        # Shape: (n_vehicles, n_passengers) -> flatten in row-major order
        ride_lat = np.repeat([v[0] for v in vehicle_coords], n_passengers).tolist()
        ride_lon = np.repeat([v[1] for v in vehicle_coords], n_passengers).tolist()
        alight_lat = [p[0] for p in passenger_coords] * n_vehicles
        alight_lon = [p[1] for p in passenger_coords] * n_vehicles
        osrm_distances = osrm_distance_matrix.flatten().tolist()

    # Create ETA input dataframe
    eta_inputData_for_cost_matrix = pd.DataFrame({
        "minute": target_minute,
        'hour': target_hour,
        'weekday': target_weekday,
        'holiday': target_holiday,
        "ride_lat": ride_lat,
        "ride_lon": ride_lon,
        'alight_lat': alight_lat,
        'alight_lon': alight_lon
    })

    # Convert to categorical types
    for target_col in ['minute', 'hour', 'weekday', 'holiday']:
        eta_inputData_for_cost_matrix[target_col] = eta_inputData_for_cost_matrix[target_col].astype('category')

    # Calculate straight-line distances
    eta_inputData_for_cost_matrix['straight_distance'] = calculate_straight_distance(
        eta_inputData_for_cost_matrix['ride_lat'].values,
        eta_inputData_for_cost_matrix['ride_lon'].values,
        eta_inputData_for_cost_matrix['alight_lat'].values,
        eta_inputData_for_cost_matrix['alight_lon'].values
    )

    # Use pre-computed OSRM distances
    eta_inputData_for_cost_matrix['osrm_distance'] = osrm_distances

    # Select features for prediction
    eta_inputData_for_cost_matrix = eta_inputData_for_cost_matrix[[
        'weekday', 'holiday', 'hour', 'minute', 'straight_distance', 'osrm_distance'
    ]]

    # Predict and reshape cost matrix
    eta_model_cost_matrix = eta_model.predict(eta_inputData_for_cost_matrix)
    shape_list = [n_vehicles, n_passengers]
    eta_model_cost_matrix = eta_model_cost_matrix.reshape(max(shape_list), min(shape_list))

    return eta_model_cost_matrix


def _eta_fallback_distance_matrix(vehicle_coords, passenger_coords):
    """Fallback using batch routing when Table API is unavailable."""
    n_vehicles = len(vehicle_coords)
    n_passengers = len(passenger_coords)

    # Build all O-D pairs
    coords_list = [
        [v[0], v[1], p[0], p[1]]
        for v in vehicle_coords
        for p in passenger_coords
    ]

    osrm_rs = osrm_routing_batch(coords_list)

    distances = [
        rs['distance'] / 1000 if rs is not None else 0.5
        for rs in osrm_rs
    ]

    return np.array(distances).reshape(n_vehicles, n_passengers)


# Vectorized haversine distance matrix (10-100x faster than loop)
def haversine_distance_cost_matrix_vectorized(A, B):
    """
    Calculate haversine distance matrix using NumPy broadcasting.

    Args:
        A: List of [lat, lon] coordinates (n points)
        B: List of [lat, lon] coordinates (m points)

    Returns:
        np.ndarray: n x m distance matrix in km
    """
    A = np.array(A)  # Shape: (n, 2)
    B = np.array(B)  # Shape: (m, 2)

    # Haversine formula with broadcasting
    km_constant = 3959 * 1.609344

    # Convert to radians
    lat1 = np.deg2rad(A[:, 0])[:, np.newaxis]  # (n, 1)
    lon1 = np.deg2rad(A[:, 1])[:, np.newaxis]  # (n, 1)
    lat2 = np.deg2rad(B[:, 0])[np.newaxis, :]  # (1, m)
    lon2 = np.deg2rad(B[:, 1])[np.newaxis, :]  # (1, m)

    dlat = lat2 - lat1  # (n, m)
    dlon = lon2 - lon1  # (n, m)

    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    c = 2 * np.arcsin(np.sqrt(a))
    km = km_constant * c

    return km


# Calculate dispatch cost matrix based on configuration
def dispatch_cost_matrix(active_passenger, empty_vehicle, time, simul_configs):
        
    matrix_mode = simul_configs['matrix_mode']
    dispatch_mode = simul_configs['dispatch_mode']

    # Prepare data
    active_passenger, empty_vehicle = cost_matrix_data_prepare(
        active_passenger, empty_vehicle, simul_configs
    )

    # Optimization mode - handles multiple passengers and vehicles
    if dispatch_mode == 'optimization':

        if matrix_mode == 'haversine_distance':
            # Larger set goes first for optimization
            # Use vectorized version (10-100x faster)
            if len(active_passenger) >= len(empty_vehicle):
                cost_matrix = haversine_distance_cost_matrix_vectorized(active_passenger, empty_vehicle)
            else:
                cost_matrix = haversine_distance_cost_matrix_vectorized(empty_vehicle, active_passenger)
        
        elif matrix_mode == 'street_distance':
            # Use Table API for batch processing (fast)
            if TABLE_API_AVAILABLE:
                # Convert to (lat, lon) tuples
                sources = [(p[0], p[1]) for p in active_passenger]
                destinations = [(v[0], v[1]) for v in empty_vehicle]

                if len(active_passenger) >= len(empty_vehicle):
                    cost_matrix = table_api_cost_matrix(sources, destinations)
                else:
                    cost_matrix = table_api_cost_matrix(destinations, sources)
            else:
                # Fallback to sequential /route calls (slow)
                if len(active_passenger) >= len(empty_vehicle):
                    costs = np.array([[a + b for b in empty_vehicle] for a in active_passenger])
                else:
                    costs = np.array([[a + b for b in active_passenger] for a in empty_vehicle])

                costs_shape = costs.shape
                costs = costs.reshape(costs_shape[0] * costs_shape[1], costs_shape[2])

                cost_matrix = [osrm_routing_machine(cost)['distance'] for cost in costs]
                cost_matrix = np.array(cost_matrix).reshape(costs_shape[0], costs_shape[1])
                cost_matrix = cost_matrix / 1000  # Convert to km
            
        elif matrix_mode == 'ETA':
            cost_matrix = eta_cost_matrix(active_passenger, empty_vehicle, time, simul_configs)
            
        else:
            raise ValueError('matrix_mode is not defined')
        
    # In-order mode - handles one passenger at a time
    elif dispatch_mode == 'in_order':
        
        if matrix_mode == 'haversine_distance':
            active_passenger = active_passenger[0]
            costs = np.array([active_passenger + vehicle for vehicle in empty_vehicle])
            cost_matrix = calculate_straight_distance(
                costs[:, 0], costs[:, 1], costs[:, 2], costs[:, 3]
            )
            
        elif matrix_mode == 'street_distance':
            active_passenger_coord = active_passenger[0]

            # Use Table API for batch processing
            if TABLE_API_AVAILABLE:
                sources = [(active_passenger_coord[0], active_passenger_coord[1])]
                destinations = [(v[0], v[1]) for v in empty_vehicle]
                cost_matrix = table_api_cost_matrix(sources, destinations).flatten()
            else:
                # Fallback to sequential /route calls
                costs = [active_passenger_coord + vehicle for vehicle in empty_vehicle]
                cost_matrix = [osrm_routing_machine(cost)['distance'] for cost in costs]
                cost_matrix = np.array(cost_matrix) / 1000  # Convert to km
            
        elif matrix_mode == 'ETA':
            cost_matrix = eta_cost_matrix(active_passenger, empty_vehicle, time, simul_configs)
            cost_matrix = cost_matrix.reshape(-1)
            
    return cost_matrix