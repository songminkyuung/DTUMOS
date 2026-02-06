from typing import NoReturn
import pandas as pd 
from tqdm import tqdm

from .config_manager import extract_selector, dispatch_selector, base_configs
from .state_updater import update_passenger, update_vehicle
from .io_manager import generate_path_to_save, save_json_data, checking_progress, init_json_buffers, flush_json_buffers
from ..preprocess.data_preprocessor import crop_data_by_timerange, get_preprocessed_data


# Initialize simulation base dataframes
def base_data():
    active_vehicle = pd.DataFrame()
    empty_vehicle = pd.DataFrame()
    requested_passenger = pd.DataFrame()
    fail_passenger = pd.DataFrame()
    
    simulation_record = pd.DataFrame(
                                columns=[
                                    'time',
                                    'waiting_passenger_cnt',
                                    'fail_passenger_cnt', 
                                    'empty_vehicle_cnt',
                                    'driving_vehicle_cnt', 
                                    'iter_time(second)'
                                ]
                            )
    
    return active_vehicle, empty_vehicle, requested_passenger, fail_passenger, simulation_record


class Simulator:
    
    def __init__(self, raw_data=None, passengers=None, vehicles=None, configs=None, progress_callback=None):
        # Validate configuration
        self.configs = configs
        if self.configs is None:
            raise ValueError("Please input the configs data")

        self.progress_callback = progress_callback

        # Set problem-specific handlers
        self.extract_main = extract_selector(self.configs["problem"])
        self.dispatch_main = dispatch_selector(self.configs["problem"])

        # Generate save path
        path_to_save_data = generate_path_to_save(
            self.configs['path'], 
            self.configs['additional_path']
        )
        self.configs['save_path'] = path_to_save_data

        # Store input data
        self.raw_data = raw_data
        self.passengers = passengers
        self.vehicles = vehicles

        # Process raw data if provided, otherwise use default timestamp
        if self.raw_data is not None:            
            self.passengers, self.vehicles, YMD = self.extract_main(self.raw_data, self.configs)
            self.configs['YMD'] = YMD
        else:
            self.configs['YMD'] = pd.Timestamp('2019-04-09 00:00:00')
        
        # Crop data to simulation time range
        self.passengers, self.vehicles = crop_data_by_timerange(
            self.passengers, self.vehicles, self.configs
        )
            
        # Initialize simulation state variables
        (self.active_vehicle, self.empty_vehicle, self.requested_passenger, 
         self.fail_passenger, self.simulation_record) = base_data()
    
    # Main simulation execution
    def run(self):
        start_time, end_time = self.configs['time_range'][0], self.configs['time_range'][1]
        print(f"- Passengers: {len(self.passengers)}")
        print("\n[SIMULATION]")
        print("Running simulation...")

        # Initialize JSON buffers for batch writing (performance optimization)
        init_json_buffers()
        
        with tqdm(total=end_time - start_time, desc="simulation", unit="minutes") as pbar:
            for time in range(start_time, end_time):

                # 중간 출력이 필요하면 print() 대신:
                # tqdm.write(f"[DEBUG] {time=}")

                # passenger 업데이트
                self.requested_passenger, self.fail_passenger, self.passengers = update_passenger(
                    self.requested_passenger,
                    self.fail_passenger,
                    self.passengers,
                    self.configs,
                    time
                )

                # vehicle 업데이트
                self.active_vehicle, self.empty_vehicle, self.vehicles = update_vehicle(
                    self.active_vehicle,
                    self.empty_vehicle,
                    self.vehicles,
                    self.configs,
                    time
                )

                # dispatch
                if len(self.requested_passenger) > 0 and len(self.empty_vehicle) > 0:
                    self.requested_passenger, self.active_vehicle, self.empty_vehicle = self.dispatch_main(
                        self.requested_passenger,
                        self.active_vehicle,
                        self.empty_vehicle,
                        self.configs,
                        time
                    )

                # record
                self.simulation_record = checking_progress(
                    self.simulation_record, time,
                    self.requested_passenger,
                    self.fail_passenger,
                    self.empty_vehicle,
                    self.active_vehicle,
                    self.configs
                )

                # Report progress via callback if provided
                if self.progress_callback:
                    self.progress_callback(
                        current=time - start_time + 1,
                        total=end_time - start_time,
                        time=time,
                        waiting=len(self.requested_passenger),
                        failed=len(self.fail_passenger),
                    )

                pbar.update(1)

        # Flush all buffered JSON data to files at once (performance optimization)
        flush_json_buffers(self.configs['save_path'])

        print("Simulation completed.")
        return self.get_results()

    def get_results(self):
        """Return simulation results as a dictionary."""
        return {
            'active_vehicle': self.active_vehicle,
            'empty_vehicle': self.empty_vehicle,
            'requested_passenger': self.requested_passenger,
            'fail_passenger': self.fail_passenger,
            'simulation_record': self.simulation_record,
            'configs': self.configs
        }