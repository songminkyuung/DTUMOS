import sys
import os
import pandas as pd
import numpy as np 
from multiprocess import Pool

from modules.routing.osrm_client import osrm_routing_machine, osrm_routing_batch, osrm_duration_batch, print_routing_mode
from modules.utils.distance_utils import calculate_straight_distance


def _fast_route(coords):
    """
    Fast routing fallback - straight line instead of OSRM.
    coords: [lat1, lon1, lat2, lon2] or numpy array
    """
    try:
        # Handle numpy array or list
        if hasattr(coords, 'tolist'):
            coords = coords.tolist()

        lat1, lon1, lat2, lon2 = coords

        # Check for NaN values
        if any(np.isnan([lat1, lon1, lat2, lon2])):
            # Return minimal valid route
            return {
                'distance': 100,
                'duration': 1,
                'route': [[127.0, 37.0], [127.0, 37.0]],
                'timestamp': [0, 1]
            }

        distance = calculate_straight_distance(lat1, lon1, lat2, lon2) * 1000  # km to m
        duration = distance / 500 * 60  # Assume 30 km/h avg speed -> 500 m/min

        # Ensure minimum duration
        if duration <= 0 or np.isnan(duration):
            duration = 1
            distance = 100

        # Create simple 2-point route
        route = [[lon1, lat1], [lon2, lat2]]
        timestamps = [0, duration]

        return {
            'distance': distance,
            'duration': duration,
            'route': route,
            'timestamp': timestamps
        }
    except Exception as e:
        print(f"[WARN] _fast_route error: {e}, coords: {coords}")
        # Return minimal valid route on error
        return {
            'distance': 100,
            'duration': 1,
            'route': [[127.0, 37.0], [127.0, 37.0]],
            'timestamp': [0, 1]
        }
from modules.engine.io_manager import save_json_data
from modules.dispatch.cost_matrix import dispatch_cost_matrix
from modules.dispatch.dispatch_algorithms import in_order_dispatch, ortools_dispatch


# Convert travel time to ETA result using prediction model
def change_travel_time_to_eta_result(data, time, simul_configs, osrm_distances=None):
    """Predict travel time using ETA model.

    Args:
        data: Nx4 array of [origin_lat, origin_lon, dest_lat, dest_lon]
        time: Current simulation time in minutes
        simul_configs: Simulation configuration
        osrm_distances: Pre-computed OSRM distances in km (avoids redundant OSRM calls)
    """
    YMD = simul_configs['YMD']
    eta_model = simul_configs['eta_model']

    # Extract time features
    target_minute = time % 60
    target_hour = time // 60

    target_weekday = YMD.weekday()
    target_holiday = 1 if target_weekday >= 5 else 0

    # Extract location coordinates
    ride_lat = data[:, 0]
    ride_lon = data[:, 1]

    alight_lat = data[:, 2]
    alight_lon = data[:, 3]

    # Create input dataframe for ETA model
    eta_inputData = pd.DataFrame({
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
    for col in ['minute', 'hour', 'weekday', 'holiday']:
        eta_inputData[col] = eta_inputData[col].astype('category')

    # Add distance features for metro region
    if simul_configs['relocation_region'] == 'metro':
        eta_inputData['straight_distance'] = calculate_straight_distance(
            eta_inputData['ride_lat'].values,
            eta_inputData['ride_lon'].values,
            eta_inputData['alight_lat'].values,
            eta_inputData['alight_lon'].values
        )

        if osrm_distances is not None:
            # Use pre-computed distances (no redundant OSRM calls)
            eta_inputData['osrm_distance'] = osrm_distances
        else:
            # Fallback: compute via OSRM
            coords_list = [
                [row['ride_lat'], row['ride_lon'], row['alight_lat'], row['alight_lon']]
                for _, row in eta_inputData.iterrows()
            ]
            osrm_rs = osrm_routing_batch(coords_list)

            eta_inputData['osrm_distance'] = [
                rs['distance'] / 1000 if rs is not None else 0.5
                for rs in osrm_rs
            ]

        eta_inputData = eta_inputData[['weekday', 'holiday', 'hour',
                                       'minute', 'straight_distance', 'osrm_distance']]

    # Predict travel time
    eta_result = eta_model.predict(eta_inputData)
    return eta_result


# Process active vehicles and save trip/marker information

def address_current_active_vehicle(current_active_vehicle, time, save_path, simul_configs):
    # Extract origin and destination coordinates
    O = current_active_vehicle[['lat', 'lon', 'P_ride_lat', 'P_ride_lon']].values
    D = current_active_vehicle[['P_ride_lat', 'P_ride_lon', 'P_alight_lat', 'P_alight_lon']].values

    n_trips = len(current_active_vehicle)
    viz_ratio = simul_configs.get('viz_ratio', 1.0)
    use_fast_routing = simul_configs.get('fast_routing', False)

    # Initialize results
    routing_result_O = [None] * n_trips
    routing_result_D = [None] * n_trips

    if use_fast_routing:
        # Fast mode: straight lines instead of OSRM
        routing_result_O = [_fast_route(o) for o in O]
        routing_result_D = [_fast_route(d) for d in D]
    elif viz_ratio >= 1.0:
        # Full visualization: all routes get geometry
        routing_result_O = osrm_routing_batch(O.tolist())
        routing_result_D = osrm_routing_batch(D.tolist())

        # Safety check: replace any None with fallback
        for idx in range(n_trips):
            if routing_result_O[idx] is None:
                routing_result_O[idx] = _fast_route(O[idx])
            if routing_result_D[idx] is None:
                routing_result_D[idx] = _fast_route(D[idx])
    else:
        # Partial visualization: sample routes for geometry, rest get duration-only
        if viz_ratio <= 0:
            viz_indices = set()
        else:
            n_viz = max(1, int(n_trips * viz_ratio))
            viz_indices = set(np.random.choice(n_trips, n_viz, replace=False))

        non_viz_indices = set(range(n_trips)) - viz_indices

        # Visualization routes: full geometry via Route API
        viz_O_coords = [(idx, O[idx].tolist()) for idx in sorted(viz_indices)]
        viz_D_coords = [(idx, D[idx].tolist()) for idx in sorted(viz_indices)]

        if viz_O_coords:
            viz_O_results = osrm_routing_batch([c[1] for c in viz_O_coords])
            viz_D_results = osrm_routing_batch([c[1] for c in viz_D_coords])

            for (idx, _), result in zip(viz_O_coords, viz_O_results):
                routing_result_O[idx] = result if result else _fast_route(O[idx])
            for (idx, _), result in zip(viz_D_coords, viz_D_results):
                routing_result_D[idx] = result if result else _fast_route(D[idx])

        # Non-visualization routes: duration-only API (no geometry)
        non_viz_O_coords = [(idx, O[idx].tolist()) for idx in sorted(non_viz_indices)]
        non_viz_D_coords = [(idx, D[idx].tolist()) for idx in sorted(non_viz_indices)]

        if non_viz_O_coords:
            non_viz_O_results = osrm_duration_batch([c[1] for c in non_viz_O_coords])
            non_viz_D_results = osrm_duration_batch([c[1] for c in non_viz_D_coords])

            for (idx, coords), dur_result in zip(non_viz_O_coords, non_viz_O_results):
                if dur_result:
                    routing_result_O[idx] = {
                        'route': [[coords[1], coords[0]], [coords[3], coords[2]]],
                        'timestamp': [0, dur_result['duration']],
                        'duration': dur_result['duration'],
                        'distance': dur_result['distance']
                    }
                else:
                    routing_result_O[idx] = _fast_route(O[idx])

            for (idx, coords), dur_result in zip(non_viz_D_coords, non_viz_D_results):
                if dur_result:
                    routing_result_D[idx] = {
                        'route': [[coords[1], coords[0]], [coords[3], coords[2]]],
                        'timestamp': [0, dur_result['duration']],
                        'duration': dur_result['duration'],
                        'distance': dur_result['distance']
                    }
                else:
                    routing_result_D[idx] = _fast_route(D[idx])

    # Apply ETA model if available (reuse pre-computed distances, no redundant OSRM calls)
    if simul_configs['eta_model'] is not None:
        # Extract distances already computed from routing results (in km)
        distances_O = [r['distance'] / 1000 if r.get('distance') else 0.5 for r in routing_result_O]
        distances_D = [r['distance'] / 1000 if r.get('distance') else 0.5 for r in routing_result_D]

        eta_result_O = change_travel_time_to_eta_result(O, time, simul_configs, osrm_distances=distances_O)
        eta_result_D = change_travel_time_to_eta_result(D, time, simul_configs, osrm_distances=distances_D)

        for idx in range(n_trips):
            # Adjust origin timestamps
            target_timestamp_O = np.array(routing_result_O[idx]['timestamp'])
            max_ts_O = max(target_timestamp_O) if max(target_timestamp_O) > 0 else 1
            revision_timestamp_O = ((target_timestamp_O / max_ts_O) * eta_result_O[idx]).tolist()
            routing_result_O[idx]['timestamp'] = revision_timestamp_O

            # Adjust destination timestamps
            target_timestamp_D = np.array(routing_result_D[idx]['timestamp'])
            max_ts_D = max(target_timestamp_D) if max(target_timestamp_D) > 0 else 1
            revision_timestamp_D = ((target_timestamp_D / max_ts_D) * eta_result_D[idx]).tolist()
            routing_result_D[idx]['timestamp'] = revision_timestamp_D

    # Add boarding time
    for idx in range(len(routing_result_D)):
        routing_result_D[idx]['timestamp'] = (
            np.array(routing_result_D[idx]['timestamp']) + simul_configs['add_board_time']
        ).tolist()

    # Update disembark time (critical for simulation accuracy)
    current_active_vehicle['P_disembark_time'] = [
        time + o['timestamp'][-1] + d['timestamp'][-1]
        for o, d in zip(routing_result_O, routing_result_D)
    ]
    current_active_vehicle['P_disembark_time'] += simul_configs['add_disembark_time']

    # Save vehicle marker data
    vehicle_marker_inf = current_active_vehicle[
        current_active_vehicle['temporary_stopTime'] != time
    ]
    vehicle_marker_inf = vehicle_marker_inf[
        ~vehicle_marker_inf['temporary_stopTime'].isna()
    ].reset_index(drop=True)

    if len(vehicle_marker_inf) >= 1:
        vehicle_marker_inf = [
            {
                'vehicle_id': row['vehicle_id'],
                'cartype': row['cartype'],
                'location': [row['lon'], row['lat']],
                'timestamp': [row['temporary_stopTime'], time]
            }
            for _, row in vehicle_marker_inf.iterrows()
        ]
        save_json_data(vehicle_marker_inf, save_path=save_path, file_name='vehicle_marker')
    del vehicle_marker_inf

    # Save passenger marker data
    passenger_marker_inf = current_active_vehicle[['P_ID', 'P_ride_lat', 'P_ride_lon', 'P_alight_lat', 'P_alight_lon', 'P_request_time']]
    passenger_marker_inf['P_ride_time'] = [o['timestamp'][-1] + time for o in routing_result_O]

    if len(passenger_marker_inf) >= 1:
        passenger_marker_inf = [
            {
                'passenger_id': row['P_ID'],
                'status': 1,
                'location': [row['P_ride_lon'], row['P_ride_lat']],
                'destination': [row['P_alight_lon'], row['P_alight_lat']],
                'timestamp': [row['P_request_time'], row['P_ride_time']]
            }
            for _, row in passenger_marker_inf.iterrows()
        ]
        save_json_data(passenger_marker_inf, save_path=save_path, file_name='passenger_marker')
    del passenger_marker_inf

    # Save trip data - only for visualization routes (routes with > 2 points)
    # Filter trips that have full route geometry (viz_ratio sampling)
    trip_inf = current_active_vehicle[['vehicle_id', 'P_ID', 'cartype']].copy()
    trip_inf['O_route'] = [o['route'] for o in routing_result_O]
    trip_inf['D_route'] = [d['route'] for d in routing_result_D]
    trip_inf['O_timestamp'] = [list(np.array(o['timestamp']) + time) for o in routing_result_O]
    trip_inf['D_timestamp'] = [
        list(np.array(d['timestamp']) + o_timestamp[-1])
        for d, o_timestamp in zip(routing_result_D, trip_inf['O_timestamp'])
    ]

    # Only save trips with actual route geometry (> 2 points means full OSRM route)
    if viz_ratio < 1.0 and not use_fast_routing:
        # Filter to only visualization routes
        trip_inf['has_geometry'] = [len(o['route']) > 2 for o in routing_result_O]
        trip_inf = trip_inf[trip_inf['has_geometry']].drop(columns=['has_geometry'])

    # Create separate trip records for origin and destination
    trip_inf_O = [
        {
            'vehicle_id': row['vehicle_id'],
            'cartype': row['cartype'],
            'passenger_id': row['P_ID'],
            'board': 0,
            'trip': row['O_route'],
            'timestamp': row['O_timestamp']
        }
        for _, row in trip_inf.iterrows()
    ]

    trip_inf_D = [
        {
            'vehicle_id': row['vehicle_id'],
            'cartype': row['cartype'],
            'passenger_id': row['P_ID'],
            'board': 1,
            'trip': row['D_route'],
            'timestamp': row['D_timestamp']
        }
        for _, row in trip_inf.iterrows()
    ]

    trip_inf_final = []
    trip_inf_final.extend(trip_inf_O)
    trip_inf_final.extend(trip_inf_D)

    save_json_data(trip_inf_final, save_path=save_path, file_name='trip')
    del trip_inf, trip_inf_O, trip_inf_D, trip_inf_final

    return current_active_vehicle


# Select dispatch method and match passengers with vehicles
def select_dispatch_method(requested_passenger, empty_vehicle, simul_configs, time):
    # Compute full cost matrix once (always use batch computation via Table API)
    compute_configs = simul_configs.copy()
    compute_configs['dispatch_mode'] = 'optimization'
    cost_matrix = dispatch_cost_matrix(
        requested_passenger,
        empty_vehicle,
        time,
        compute_configs
    )

    if simul_configs['dispatch_mode'] == 'optimization':
        dispatch_result = ortools_dispatch(requested_passenger, empty_vehicle, cost_matrix)
    elif simul_configs['dispatch_mode'] == 'in_order':
        dispatch_result = in_order_dispatch(requested_passenger, empty_vehicle, cost_matrix)

    del cost_matrix

    # Extract matched vehicles and passengers
    dispatch_result_vehicle = empty_vehicle.iloc[dispatch_result['vehicle']][
        ['vehicle_id', 'cartype', 'work_end', 'temporary_stopTime', 'lat', 'lon']
    ].reset_index(drop=True)
    
    dispatch_result_passenger = requested_passenger.iloc[dispatch_result['passenger']][
        ['ID', 'ride_lat', 'ride_lon', 'alight_lat', 'alight_lon', 'ride_time', 'dispatch_time']
    ].reset_index(drop=True)

    # Merge matched data
    current_active_vehicle = pd.concat([dispatch_result_vehicle, dispatch_result_passenger], axis=1)
    current_active_vehicle = current_active_vehicle.rename(columns={
        'ID': 'P_ID', 
        'ride_lat': 'P_ride_lat',
        'ride_lon': 'P_ride_lon',
        'alight_lat': 'P_alight_lat', 
        'alight_lon': 'P_alight_lon', 
        'ride_time': 'P_request_time'
    })
    current_active_vehicle['P_disembark_time'] = 0

    # Update remaining unmatched vehicles and passengers
    empty_vehicle = empty_vehicle.iloc[
        list(set(empty_vehicle.index) - set(dispatch_result['vehicle']))
    ].reset_index(drop=True)
    
    requested_passenger = requested_passenger.iloc[
        list(set(requested_passenger.index) - set(dispatch_result['passenger']))
    ].reset_index(drop=True)

    return requested_passenger, empty_vehicle, current_active_vehicle        


# Main dispatch coordination function
def dispatch_main(requested_passenger, active_vehicle, empty_vehicle, simul_configs, time):
    save_path = simul_configs['save_path']
    
    # Reset indices for clean processing
    requested_passenger = requested_passenger.reset_index(drop=True)
    empty_vehicle = empty_vehicle.reset_index(drop=True)

    # Perform dispatch when both passengers and vehicles are available
    if (len(requested_passenger) > 0) and (len(empty_vehicle) > 0):
        requested_passenger, empty_vehicle, current_active_vehicle = select_dispatch_method(
            requested_passenger, empty_vehicle, simul_configs, time
        )

        # Process matched vehicles and save trip data
        if len(current_active_vehicle) >= 1:
            current_active_vehicle = address_current_active_vehicle(
                current_active_vehicle, time, save_path, simul_configs
            )
            active_vehicle = pd.concat([active_vehicle, current_active_vehicle])
        
    active_vehicle = active_vehicle.reset_index(drop=True)
    return requested_passenger, active_vehicle, empty_vehicle   