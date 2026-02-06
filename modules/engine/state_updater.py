import pandas as pd
import numpy as np

from .io_manager import save_json_data


# Update passenger status (new requests, failures)
def update_passenger(requested_passenger, fail_passenger, passenger, simul_configs, time):
    fail_time = simul_configs['fail_time']
    save_path = simul_configs['save_path']

    # Extract passengers requesting at current time (use boolean mask, avoid reset_index)
    time_mask = passenger['ride_time'] == time
    current_requested_passenger = passenger[time_mask]
    passenger = passenger[~time_mask].reset_index(drop=True)

    if len(requested_passenger) > 0:
        # Increment dispatch waiting time (in-place modification)
        requested_passenger['dispatch_time'] += 1

        # Move passengers exceeding fail time to failed status
        fail_mask = requested_passenger['dispatch_time'] >= fail_time
        current_fail_passenger = requested_passenger[fail_mask]

        if len(current_fail_passenger) > 0:
            # Use ignore_index=True to avoid separate reset_index call
            fail_passenger = pd.concat([fail_passenger, current_fail_passenger], ignore_index=True)

            # Keep only passengers under fail time threshold
            requested_passenger = requested_passenger[~fail_mask]

            # Save failed passenger markers (vectorized, no iterrows)
            fail_markers = [
                {
                    'passenger_id': pid,
                    'status': 0,
                    'location': [lon, lat],
                    'destination': [alon, alat],
                    'timestamp': [rt, rt + dt]
                }
                for pid, lon, lat, alon, alat, rt, dt in zip(
                    current_fail_passenger['ID'].values,
                    current_fail_passenger['ride_lon'].values,
                    current_fail_passenger['ride_lat'].values,
                    current_fail_passenger['alight_lon'].values,
                    current_fail_passenger['alight_lat'].values,
                    current_fail_passenger['ride_time'].values,
                    current_fail_passenger['dispatch_time'].values
                )
            ]
            save_json_data(fail_markers, save_path, file_name='passenger_marker')

    # Add new requests to active passenger pool (use ignore_index=True)
    if len(current_requested_passenger) > 0:
        requested_passenger = pd.concat([requested_passenger, current_requested_passenger], ignore_index=True)

    return requested_passenger, fail_passenger, passenger


# Update vehicle status (work start, passenger drop-off, work end)
def update_vehicle(active_vehicle, empty_vehicle, vehicle, simul_configs, time):
    save_path = simul_configs['save_path']
    has_cartype = 'cartype' in vehicle.columns if len(vehicle) > 0 else False

    # Process vehicles starting work
    start_mask = vehicle['work_start'] == time
    current_start_vehicle = vehicle[start_mask]

    if len(current_start_vehicle) > 0:
        # Select columns based on available data
        if has_cartype:
            current_start_vehicle = current_start_vehicle[[
                'vehicle_id', 'cartype', 'work_end', 'temporary_stopTime', 'lat', 'lon'
            ]].copy()
        else:
            current_start_vehicle = current_start_vehicle[[
                'vehicle_id', 'work_end', 'temporary_stopTime', 'lat', 'lon'
            ]].copy()

        # Initialize passenger fields for empty vehicles (use assign for efficiency)
        current_start_vehicle = current_start_vehicle.assign(
            temporary_stopTime=time,
            P_ID=np.nan,
            P_ride_lat=np.nan,
            P_ride_lon=np.nan,
            P_alight_lat=np.nan,
            P_alight_lon=np.nan,
            P_request_time=np.nan,
            P_disembark_time=np.nan
        )

        empty_vehicle = pd.concat([empty_vehicle, current_start_vehicle], ignore_index=True)
        vehicle = vehicle[~start_mask].reset_index(drop=True)

    # Process passenger drop-offs
    if len(active_vehicle) > 0:
        dropoff_mask = active_vehicle['P_disembark_time'] <= time

        if dropoff_mask.any():
            current_empty_vehicle = active_vehicle[dropoff_mask].copy()

            # Update vehicle location to drop-off point (vectorized)
            current_empty_vehicle = current_empty_vehicle.assign(
                lat=current_empty_vehicle['P_alight_lat'],
                lon=current_empty_vehicle['P_alight_lon'],
                temporary_stopTime=current_empty_vehicle['P_disembark_time'],
                P_ID=np.nan,
                P_ride_lat=np.nan,
                P_ride_lon=np.nan,
                P_alight_lat=np.nan,
                P_alight_lon=np.nan,
                P_disembark_time=np.nan
            )

            empty_vehicle = pd.concat([empty_vehicle, current_empty_vehicle], ignore_index=True)
            active_vehicle = active_vehicle[~dropoff_mask].reset_index(drop=True)

    # Process vehicles ending work
    if len(empty_vehicle) > 0:
        # Find vehicles approaching work end (within 5 minutes)
        end_mask = (empty_vehicle['work_end'] < time + 5) & (empty_vehicle['temporary_stopTime'] != time)
        end_vehicle = empty_vehicle[end_mask]

        empty_vehicle = empty_vehicle[~end_mask].reset_index(drop=True)

        if len(end_vehicle) > 0:
            # Filter valid stopTime (vectorized)
            valid_mask = ~end_vehicle['temporary_stopTime'].isna()
            end_vehicle = end_vehicle[valid_mask]

            if len(end_vehicle) > 0:
                # Save vehicle markers (vectorized, no iterrows)
                if has_cartype and 'cartype' in end_vehicle.columns:
                    end_markers = [
                        {
                            'vehicle_id': vid,
                            'cartype': ct,
                            'location': [lon, lat],
                            'timestamp': [ts, time]
                        }
                        for vid, ct, lon, lat, ts in zip(
                            end_vehicle['vehicle_id'].values,
                            end_vehicle['cartype'].values,
                            end_vehicle['lon'].values,
                            end_vehicle['lat'].values,
                            end_vehicle['temporary_stopTime'].values
                        )
                    ]
                else:
                    end_markers = [
                        {
                            'vehicle_id': vid,
                            'location': [lon, lat],
                            'timestamp': [ts, time]
                        }
                        for vid, lon, lat, ts in zip(
                            end_vehicle['vehicle_id'].values,
                            end_vehicle['lon'].values,
                            end_vehicle['lat'].values,
                            end_vehicle['temporary_stopTime'].values
                        )
                    ]
                save_json_data(end_markers, save_path, file_name='vehicle_marker')

    return active_vehicle, empty_vehicle, vehicle