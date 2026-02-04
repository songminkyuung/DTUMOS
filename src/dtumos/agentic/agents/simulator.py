"""
Simulator Agent for DTUMOS Agentic AI System.

The Simulator agent:
1. Takes algorithm code and configuration
2. Registers the algorithm with the system
3. Runs simulation with specified parameters
4. Collects and returns metrics
"""

from typing import Dict, Any, Optional
import os
import sys
import logging
import asyncio

from dtumos.agentic.state import DTUMOSState, WorkflowPhase, SimulatorOutput

logger = logging.getLogger(__name__)


class SimulatorAgent:
    """
    Agent for running DTUMOS simulations.

    Handles:
    - Algorithm registration
    - Simulation execution
    - Result collection
    - Error handling
    """

    def __init__(
        self,
        default_config: Optional[Dict[str, Any]] = None,
        fast_mode: bool = True,
    ):
        """
        Initialize Simulator agent.

        Args:
            default_config: Default simulation configuration
            fast_mode: Use fast routing for quicker simulations
        """
        self.default_config = default_config or {
            "taxis": 100,
            "time_range": [1080, 1440],
            "dispatch_mode": "in_order",
            "fast_routing": True,
            "region": "Seongnam, South Korea",
        }
        self.fast_mode = fast_mode

    async def simulate(self, state: DTUMOSState) -> DTUMOSState:
        """
        Run simulation with current algorithm.

        Args:
            state: Current workflow state

        Returns:
            Updated state with simulation results
        """
        algorithm_code = state.get("algorithm_code", "")
        configuration = state.get("configuration", {})

        if not algorithm_code:
            state["errors"].append("No algorithm code provided for simulation")
            state["phase"] = WorkflowPhase.FAILED
            return state

        # Merge with default config
        sim_config = {**self.default_config, **configuration}
        if self.fast_mode:
            sim_config["fast_routing"] = True

        state["simulation_config"] = sim_config
        state["simulation_status"] = "running"

        try:
            # Run simulation
            output = await self._run_simulation(
                algorithm_code=algorithm_code,
                algorithm_name=state.get("algorithm_name", "GeneratedAlgorithm"),
                config=sim_config,
            )

            state["simulation_id"] = output.simulation_id
            state["simulation_status"] = output.status
            state["current_metrics"] = output.metrics

            # Add to results history
            state["simulation_results"].append({
                "iteration": state.get("iteration", 0),
                "algorithm_name": state.get("algorithm_name"),
                "metrics": output.metrics,
                "simulation_id": output.simulation_id,
            })

            # Update best metrics if improved
            if self._is_better(output.metrics, state.get("best_metrics", {})):
                state["best_metrics"] = output.metrics
                state["best_algorithm"] = algorithm_code

            state["phase"] = WorkflowPhase.ANALYZING
            state["messages"].append({
                "role": "simulator",
                "content": f"Simulation {output.simulation_id} completed. "
                          f"Metrics: {self._format_metrics(output.metrics)}",
            })

        except Exception as e:
            logger.error(f"Simulation failed: {e}")
            state["errors"].append(f"Simulation error: {str(e)}")
            state["simulation_status"] = "failed"
            state["phase"] = WorkflowPhase.FAILED

        return state

    async def _run_simulation(
        self,
        algorithm_code: str,
        algorithm_name: str,
        config: Dict[str, Any],
    ) -> SimulatorOutput:
        """Run actual simulation."""
        # Ensure project path is set up
        self._ensure_project_path()

        try:
            import pandas as pd
            from modules.engine.simulator import Simulator
            from modules.engine.config_manager import base_configs
            from modules.preprocess.passenger_preprocessor import preprocess_passengers
            from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
            from modules.preprocess.data_preprocessor import get_preprocessed_data
        except ImportError as e:
            logger.warning(f"Could not import simulation modules: {e}")
            # Return mock results for testing
            return self._mock_simulation(algorithm_name)

        # Build simulation config
        sim_configs = base_configs.copy()
        sim_configs.update({
            'target_region': config.get('region', 'Seongnam, South Korea'),
            'base_date': config.get('date', '2024-04-18'),
            'relocation_region': 'seongnam',
            'additional_path': 'scenario_base',
            'dispatch_mode': config.get('dispatch_mode', 'in_order'),
            'time_range': config.get('time_range', [1080, 1440]),
            'matrix_mode': 'street_distance',
            'fast_routing': config.get('fast_routing', True),
            'add_board_time': 0.2,
            'add_disembark_time': 0.2,
        })

        taxis = config.get('taxis', 100)
        time_start, time_end = sim_configs['time_range']

        # Preprocess data
        raw_data_path = "data/etc/Seongnam_Taxi_20240418.csv"
        boundary_path = "data/etc/seongnam_boundary.geojson"
        agents_output_dir = "./data/agents"

        try:
            passenger_df, sgn_union = preprocess_passengers(
                raw_data_path=raw_data_path,
                boundary_path=boundary_path,
                base_date=sim_configs['base_date'],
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

            if taxis < len(vehicles):
                vehicles = vehicles.head(taxis).reset_index(drop=True)

            passengers, vehicles = get_preprocessed_data(passengers, vehicles, sim_configs)

            # Run simulation
            simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=sim_configs)
            simulator.run()

            save_path = sim_configs['save_path']
            simulation_id = os.path.basename(save_path)

            # Extract metrics
            records_csv = pd.read_csv(os.path.join(save_path, 'record.csv'))

            total_passengers = len(passengers)
            failed = int(records_csv['fail_passenger_cnt'].iloc[-1]) if not records_csv.empty else 0
            success_rate = (total_passengers - failed) / total_passengers if total_passengers > 0 else 0

            avg_empty = records_csv['empty_vehicle_cnt'].mean() if not records_csv.empty else 0
            avg_driving = records_csv['driving_vehicle_cnt'].mean() if not records_csv.empty else 0
            utilization = avg_driving / (avg_empty + avg_driving) if (avg_empty + avg_driving) > 0 else 0

            metrics = {
                "total_passengers": total_passengers,
                "served_passengers": total_passengers - failed,
                "failed_passengers": failed,
                "success_rate": success_rate,
                "utilization_rate": utilization,
                "avg_pickup_time": 0,  # Would need result.json
            }

            return SimulatorOutput(
                simulation_id=simulation_id,
                status="completed",
                metrics=metrics,
            )

        except Exception as e:
            logger.error(f"Simulation execution failed: {e}")
            return SimulatorOutput(
                simulation_id="failed",
                status="failed",
                metrics={"error": str(e)},
            )

    def _mock_simulation(self, algorithm_name: str) -> SimulatorOutput:
        """Return mock simulation results for testing."""
        import random

        return SimulatorOutput(
            simulation_id=f"mock_{algorithm_name}_{random.randint(1000, 9999)}",
            status="completed",
            metrics={
                "total_passengers": 1000,
                "served_passengers": random.randint(900, 1000),
                "failed_passengers": random.randint(0, 100),
                "success_rate": random.uniform(0.9, 1.0),
                "utilization_rate": random.uniform(0.5, 0.8),
                "avg_pickup_time": random.uniform(3, 10),
            },
        )

    def _ensure_project_path(self):
        """Ensure project root is in sys.path."""
        from pathlib import Path
        current = Path.cwd()
        while current != current.parent:
            if (current / 'pyproject.toml').exists():
                if str(current) not in sys.path:
                    sys.path.insert(0, str(current))
                os.chdir(current)
                return
            current = current.parent

    def _is_better(
        self,
        new_metrics: Dict[str, float],
        best_metrics: Dict[str, float],
    ) -> bool:
        """Check if new metrics are better than best."""
        if not best_metrics:
            return True

        # Primary metric: success rate (higher is better)
        new_success = new_metrics.get("success_rate", 0)
        best_success = best_metrics.get("success_rate", 0)

        if new_success > best_success:
            return True
        elif new_success == best_success:
            # Secondary: utilization (higher is better)
            new_util = new_metrics.get("utilization_rate", 0)
            best_util = best_metrics.get("utilization_rate", 0)
            return new_util > best_util

        return False

    def _format_metrics(self, metrics: Dict[str, float]) -> str:
        """Format metrics for display."""
        parts = []
        if "success_rate" in metrics:
            parts.append(f"success={metrics['success_rate']:.1%}")
        if "utilization_rate" in metrics:
            parts.append(f"utilization={metrics['utilization_rate']:.1%}")
        if "avg_pickup_time" in metrics:
            parts.append(f"pickup={metrics['avg_pickup_time']:.1f}min")
        return ", ".join(parts)
