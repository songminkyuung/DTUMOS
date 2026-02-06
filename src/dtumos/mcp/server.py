"""
DTUMOS MCP Server - Model Context Protocol server for LLM integration.

This server provides tools for running and analyzing urban mobility simulations.
Extended with agentic AI capabilities for algorithm generation and optimization.

Usage:
    # As a module
    python -m dtumos.mcp.server

    # Or via the installed command
    dtumos-mcp

Tools:
    - run_simulation: Run simulation with specified parameters
    - run_experiment: Run A/B experiments with multiple algorithms
    - optimize_algorithm: Auto-generate optimized algorithms
    - list_algorithms: List available algorithms
    - create_algorithm: Create and register custom algorithm
    - list_simulations: List simulation results
    - get_simulation_summary: Get summary statistics
    - analyze_simulation: Analyze results with insights
    - compare_simulations: Compare two simulations
    - get_config: Get current configuration
"""

import os
import sys
import json
import asyncio
from pathlib import Path
from typing import Any, List, Dict

# MCP SDK imports
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
    Resource,
    ResourceTemplate,
)

# Ensure project root is in path
def _setup_project_path():
    """Add project root to sys.path for imports."""
    # Try to find project root by looking for pyproject.toml
    current = Path.cwd()
    while current != current.parent:
        if (current / 'pyproject.toml').exists():
            if str(current) not in sys.path:
                sys.path.insert(0, str(current))
            os.chdir(current)
            return current
        current = current.parent
    return None

PROJECT_ROOT = _setup_project_path()

# Create MCP server
server = Server("dtumos")

# ============== Tools ==============

@server.list_tools()
async def list_tools() -> list[Tool]:
    """List available tools."""
    return [
        Tool(
            name="run_simulation",
            description="Run a taxi simulation with specified parameters. Use 'city' for fast cached data, or omit for full preprocessing.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City key for cached data (e.g., 'seongnam'). Skips preprocessing if data exists. Recommended for fast execution."
                    },
                    "region": {
                        "type": "string",
                        "description": "Target region (e.g., 'Gangnam', 'Seongnam'). Used when city is not specified.",
                        "default": "Seongnam, South Korea"
                    },
                    "taxis": {
                        "type": "integer",
                        "description": "Number of taxis (default: 100)",
                        "default": 100
                    },
                    "time_start": {
                        "type": "integer",
                        "description": "Start time in minutes from midnight (e.g., 1080 for 18:00)",
                        "default": 1080
                    },
                    "time_end": {
                        "type": "integer",
                        "description": "End time in minutes from midnight (e.g., 1440 for 24:00)",
                        "default": 1440
                    },
                    "dispatch_mode": {
                        "type": "string",
                        "enum": ["in_order", "ortools", "custom"],
                        "description": "Dispatch algorithm. Use 'custom' with algorithm_name to use a registered algorithm.",
                        "default": "in_order"
                    },
                    "algorithm_name": {
                        "type": "string",
                        "description": "Name of custom algorithm (required when dispatch_mode='custom')"
                    },
                    "fast_routing": {
                        "type": "boolean",
                        "description": "Use straight-line routing (faster but less accurate)",
                        "default": False
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="run_experiment",
            description="Run A/B experiment comparing multiple algorithms or configurations.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Experiment name",
                        "default": "experiment"
                    },
                    "algorithms": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of algorithm names to compare (e.g., ['in_order', 'ortools'])"
                    },
                    "taxis": {
                        "type": "integer",
                        "description": "Number of taxis",
                        "default": 100
                    },
                    "time_start": {
                        "type": "integer",
                        "description": "Start time in minutes",
                        "default": 1080
                    },
                    "time_end": {
                        "type": "integer",
                        "description": "End time in minutes",
                        "default": 1440
                    }
                },
                "required": ["algorithms"]
            }
        ),
        Tool(
            name="optimize_algorithm",
            description="Auto-generate an optimized algorithm based on objectives and constraints.",
            inputSchema={
                "type": "object",
                "properties": {
                    "objective": {
                        "type": "string",
                        "description": "Optimization objective (e.g., 'minimize wait time', 'maximize utilization')"
                    },
                    "constraints": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of constraints (e.g., ['max pickup time 10 min', 'utilization > 60%'])"
                    },
                    "algorithm_type": {
                        "type": "string",
                        "enum": ["dispatch", "relocation", "multimodal"],
                        "description": "Type of algorithm to generate",
                        "default": "dispatch"
                    },
                    "max_iterations": {
                        "type": "integer",
                        "description": "Maximum optimization iterations",
                        "default": 3
                    }
                },
                "required": ["objective"]
            }
        ),
        Tool(
            name="list_algorithms",
            description="List all available algorithms (built-in and custom).",
            inputSchema={
                "type": "object",
                "properties": {
                    "algorithm_type": {
                        "type": "string",
                        "enum": ["dispatch", "relocation", "multimodal", "all"],
                        "description": "Filter by algorithm type",
                        "default": "all"
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="create_algorithm",
            description="Create and register a custom algorithm from code.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Algorithm name"
                    },
                    "algorithm_type": {
                        "type": "string",
                        "enum": ["dispatch", "relocation", "multimodal"],
                        "description": "Type of algorithm"
                    },
                    "code": {
                        "type": "string",
                        "description": "Python code defining the algorithm class"
                    },
                    "description": {
                        "type": "string",
                        "description": "Algorithm description"
                    }
                },
                "required": ["name", "algorithm_type", "code"]
            }
        ),
        Tool(
            name="list_simulations",
            description="List all available simulation results.",
            inputSchema={
                "type": "object",
                "properties": {
                    "scenario": {
                        "type": "string",
                        "description": "Filter by scenario name (default: scenario_base)",
                        "default": "scenario_base"
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="get_simulation_summary",
            description="Get summary statistics for a simulation.",
            inputSchema={
                "type": "object",
                "properties": {
                    "simulation_id": {
                        "type": "string",
                        "description": "Simulation ID (e.g., simulation_1). If not provided, uses the latest."
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="analyze_simulation",
            description="Analyze simulation results and provide insights.",
            inputSchema={
                "type": "object",
                "properties": {
                    "simulation_id": {
                        "type": "string",
                        "description": "Simulation ID to analyze. If not provided, uses the latest."
                    },
                    "focus": {
                        "type": "string",
                        "enum": ["service_level", "fleet_utilization", "wait_time", "all"],
                        "description": "Analysis focus area",
                        "default": "all"
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="get_config",
            description="Get current DTUMOS configuration.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="compare_simulations",
            description="Compare two simulation results.",
            inputSchema={
                "type": "object",
                "properties": {
                    "simulation_a": {
                        "type": "string",
                        "description": "First simulation ID"
                    },
                    "simulation_b": {
                        "type": "string",
                        "description": "Second simulation ID"
                    }
                },
                "required": ["simulation_a", "simulation_b"]
            }
        ),
        # ===== Data Management Tools =====
        Tool(
            name="prepare_city_data",
            description="Download and cache city data (OSM road network + boundary). Run this once per city.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City name for OSM search (e.g., 'Seoul, South Korea', 'Seongnam, South Korea')"
                    },
                    "force": {
                        "type": "boolean",
                        "description": "Force re-download even if cached",
                        "default": False
                    }
                },
                "required": ["city"]
            }
        ),
        Tool(
            name="list_cities",
            description="List all cities with cached data.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="generate_demand",
            description="Generate synthetic demand data for a city.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City key (e.g., 'seongnam', 'seoul')"
                    },
                    "count": {
                        "type": "integer",
                        "description": "Number of demand records to generate",
                        "default": 1000
                    },
                    "time_start": {
                        "type": "integer",
                        "description": "Start time in minutes (default: 1080 = 18:00)",
                        "default": 1080
                    },
                    "time_end": {
                        "type": "integer",
                        "description": "End time in minutes (default: 1200 = 20:00)",
                        "default": 1200
                    },
                    "seed": {
                        "type": "integer",
                        "description": "Random seed for reproducibility",
                        "default": 42
                    }
                },
                "required": ["city"]
            }
        ),
        Tool(
            name="generate_vehicles",
            description="Generate vehicle data with positions on road network.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City key (e.g., 'seongnam', 'seoul')"
                    },
                    "count": {
                        "type": "integer",
                        "description": "Number of vehicles",
                        "default": 100
                    },
                    "time_start": {
                        "type": "integer",
                        "description": "Work start time in minutes",
                        "default": 1080
                    },
                    "time_end": {
                        "type": "integer",
                        "description": "Work end time in minutes",
                        "default": 1440
                    },
                    "seed": {
                        "type": "integer",
                        "description": "Random seed for reproducibility",
                        "default": 42
                    }
                },
                "required": ["city"]
            }
        ),
        Tool(
            name="convert_demand_data",
            description="Convert raw demand data file to standard format.",
            inputSchema={
                "type": "object",
                "properties": {
                    "input_path": {
                        "type": "string",
                        "description": "Path to input file (CSV or Excel)"
                    },
                    "city": {
                        "type": "string",
                        "description": "City key for output"
                    },
                    "format": {
                        "type": "string",
                        "description": "Input format (e.g., 'seongnam-taxi')",
                        "default": "seongnam-taxi"
                    },
                    "time_start": {
                        "type": "integer",
                        "description": "Filter: start time in minutes (optional)"
                    },
                    "time_end": {
                        "type": "integer",
                        "description": "Filter: end time in minutes (optional)"
                    }
                },
                "required": ["input_path", "city"]
            }
        )
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Handle tool calls."""

    if name == "run_simulation":
        return await _run_simulation(arguments)
    elif name == "run_experiment":
        return await _run_experiment(arguments)
    elif name == "optimize_algorithm":
        return await _optimize_algorithm(arguments)
    elif name == "list_algorithms":
        return await _list_algorithms(arguments)
    elif name == "create_algorithm":
        return await _create_algorithm(arguments)
    elif name == "list_simulations":
        return await _list_simulations(arguments)
    elif name == "get_simulation_summary":
        return await _get_simulation_summary(arguments)
    elif name == "analyze_simulation":
        return await _analyze_simulation(arguments)
    elif name == "get_config":
        return await _get_config(arguments)
    elif name == "compare_simulations":
        return await _compare_simulations(arguments)
    # Data management tools
    elif name == "prepare_city_data":
        return await _prepare_city_data(arguments)
    elif name == "list_cities":
        return await _list_cities(arguments)
    elif name == "generate_demand":
        return await _generate_demand(arguments)
    elif name == "generate_vehicles":
        return await _generate_vehicles(arguments)
    elif name == "convert_demand_data":
        return await _convert_demand_data(arguments)
    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def _run_simulation(args: dict) -> list[TextContent]:
    """Run a simulation with given parameters."""
    import warnings
    warnings.filterwarnings('ignore')

    # Windows asyncio fix
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    city = args.get("city")
    region = args.get("region", "Seongnam, South Korea")
    taxis = args.get("taxis", 100)
    time_start = args.get("time_start", 1080)
    time_end = args.get("time_end", 1440)
    dispatch_mode = args.get("dispatch_mode", "in_order")
    algorithm_name = args.get("algorithm_name")
    fast_routing = args.get("fast_routing", False)

    try:
        import pandas as pd
        from modules.engine.simulator import Simulator
        from modules.engine.config_manager import base_configs
        from modules.analytics.dashboard import generate_simulation_result_json, sync_to_npm

        # Build config
        configs = base_configs.copy()
        configs['target_region'] = region
        configs['base_date'] = '2024-04-18'
        configs['relocation_region'] = city or 'seongnam'
        configs['additional_path'] = 'scenario_base'
        configs['dispatch_mode'] = dispatch_mode
        configs['time_range'] = [time_start, time_end]
        configs['matrix_mode'] = 'street_distance'
        configs['fast_routing'] = fast_routing
        configs['add_board_time'] = 0.2
        configs['add_disembark_time'] = 0.2

        # Load data - use cached if city specified
        if city:
            # Use cached data (fast path)
            from dtumos.data import DataManager

            dm = DataManager(city)
            if not dm.demand_path.exists() or not dm.vehicles_path.exists():
                return [TextContent(type="text", text=json.dumps({
                    "error": f"Cached data not found for city '{city}'. Run prepare_city_data first."
                }, indent=2))]

            # Load cached demand
            demand_df = pd.read_csv(dm.demand_path)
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
            if taxis < len(vehicle_df):
                vehicle_df = vehicle_df.head(taxis).reset_index(drop=True)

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
        else:
            # Legacy preprocessing (slow path)
            from modules.preprocess.passenger_preprocessor import preprocess_passengers
            from modules.preprocess.vehicle_preprocessor import preprocess_vehicles
            from modules.preprocess.data_preprocessor import get_preprocessed_data

            raw_data_path = "data/etc/Seongnam_Taxi_20240418.csv"
            boundary_path = "data/etc/seongnam_boundary.geojson"
            agents_output_dir = "./data/agents"

            passenger_df, sgn_union = preprocess_passengers(
                raw_data_path=raw_data_path,
                boundary_path=boundary_path,
                base_date='2024-04-18',
                start_min=time_start,
                end_min=time_end,
                output_dir=agents_output_dir
            )

            vehicle_df = preprocess_vehicles(
                sgn_union=sgn_union,
                n_total=taxis,
                start_min=time_start,
                end_min=time_end,
                fleet_schedule=None,  # Use uniform schedule
                seed=42,
                output_dir=agents_output_dir
            )

            passengers = pd.read_csv(f'{agents_output_dir}/passenger/passenger_data.csv')
            vehicles = pd.read_csv(f'{agents_output_dir}/vehicle/vehicle_data.csv')

            if taxis < len(vehicles):
                vehicles = vehicles.head(taxis).reset_index(drop=True)

            passengers, vehicles = get_preprocessed_data(passengers, vehicles, configs)

        # Run simulation
        simulator = Simulator(passengers=passengers, vehicles=vehicles, configs=configs)
        simulator.run()

        save_path = configs['save_path']
        simulation_id = os.path.basename(save_path)

        # Generate result JSON
        passengers_j = pd.read_json(os.path.join(save_path, 'passenger_marker.json'))
        trip_j = pd.read_json(os.path.join(save_path, 'trip.json'))
        records_csv = pd.read_csv(os.path.join(save_path, 'record.csv'))

        result = generate_simulation_result_json(
            passengers_j, trip_j, records_csv,
            time_range=configs['time_range']
        )
        result = result.fillna(value=pd.NA).replace({pd.NA: None})
        result.to_json(os.path.join(save_path, 'result.json'), orient='records', default_handler=str)

        # Get summary
        total_passengers = len(passengers)
        failed = records_csv['fail_passenger_cnt'].iloc[-1] if not records_csv.empty else 0
        success_rate = ((total_passengers - failed) / total_passengers * 100) if total_passengers > 0 else 0

        summary = {
            "simulation_id": simulation_id,
            "status": "completed",
            "parameters": {
                "taxis": taxis,
                "time_range": f"{time_start//60:02d}:00 - {time_end//60:02d}:00",
                "dispatch_mode": dispatch_mode,
                "fast_routing": fast_routing
            },
            "results": {
                "total_passengers": total_passengers,
                "served_passengers": total_passengers - failed,
                "failed_passengers": int(failed),
                "success_rate": f"{success_rate:.1f}%"
            },
            "output_path": save_path
        }

        return [TextContent(type="text", text=json.dumps(summary, indent=2, ensure_ascii=False))]

    except Exception as e:
        return [TextContent(type="text", text=f"Simulation failed: {str(e)}")]


async def _list_simulations(args: dict) -> list[TextContent]:
    """List available simulations."""
    scenario = args.get("scenario", "scenario_base")
    base_path = f"./simul_result/{scenario}/"

    if not os.path.exists(base_path):
        return [TextContent(type="text", text=f"No simulations found in {base_path}")]

    simulations = []
    for folder in sorted(os.listdir(base_path)):
        folder_path = os.path.join(base_path, folder)
        if os.path.isdir(folder_path) and folder.startswith("simulation_"):
            # Check for result files
            has_result = os.path.exists(os.path.join(folder_path, 'result.json'))
            has_trip = os.path.exists(os.path.join(folder_path, 'trip.json'))

            simulations.append({
                "id": folder,
                "path": folder_path,
                "has_result": has_result,
                "has_trip": has_trip
            })

    result = {
        "scenario": scenario,
        "count": len(simulations),
        "simulations": simulations
    }

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def _get_simulation_summary(args: dict) -> list[TextContent]:
    """Get simulation summary."""
    simulation_id = args.get("simulation_id")
    scenario = "scenario_base"
    base_path = f"./simul_result/{scenario}/"

    # Find simulation
    if simulation_id:
        sim_path = os.path.join(base_path, simulation_id)
    else:
        # Get latest
        if not os.path.exists(base_path):
            return [TextContent(type="text", text="No simulations found")]

        folders = [f for f in os.listdir(base_path) if f.startswith("simulation_")]
        if not folders:
            return [TextContent(type="text", text="No simulations found")]

        simulation_id = sorted(folders)[-1]
        sim_path = os.path.join(base_path, simulation_id)

    if not os.path.exists(sim_path):
        return [TextContent(type="text", text=f"Simulation not found: {simulation_id}")]

    # Load result
    result_path = os.path.join(sim_path, 'result.json')
    record_path = os.path.join(sim_path, 'record.csv')

    summary = {"simulation_id": simulation_id}

    if os.path.exists(record_path):
        import pandas as pd
        records = pd.read_csv(record_path)
        if not records.empty:
            last_record = records.iloc[-1]
            summary["final_stats"] = {
                "empty_vehicles": int(last_record.get('empty_vehicle_cnt', 0)),
                "driving_vehicles": int(last_record.get('driving_vehicle_cnt', 0)),
                "failed_passengers": int(last_record.get('fail_passenger_cnt', 0))
            }

    if os.path.exists(result_path):
        with open(result_path, 'r') as f:
            result_data = json.load(f)

        if result_data:
            # Get time series stats
            avg_wait = sum(r.get('average_waiting_time', 0) for r in result_data) / len(result_data)
            max_waiting = max(r.get('waiting_passenger_num', 0) for r in result_data)

            summary["time_series_stats"] = {
                "data_points": len(result_data),
                "avg_waiting_time": round(avg_wait, 2),
                "max_waiting_passengers": max_waiting
            }

    return [TextContent(type="text", text=json.dumps(summary, indent=2, ensure_ascii=False))]


async def _analyze_simulation(args: dict) -> list[TextContent]:
    """Analyze simulation and provide insights."""
    simulation_id = args.get("simulation_id")
    focus = args.get("focus", "all")
    scenario = "scenario_base"
    base_path = f"./simul_result/{scenario}/"

    # Find simulation
    if not simulation_id:
        if os.path.exists(base_path):
            folders = [f for f in os.listdir(base_path) if f.startswith("simulation_")]
            if folders:
                simulation_id = sorted(folders)[-1]

    if not simulation_id:
        return [TextContent(type="text", text="No simulation found to analyze")]

    sim_path = os.path.join(base_path, simulation_id)
    result_path = os.path.join(sim_path, 'result.json')
    record_path = os.path.join(sim_path, 'record.csv')
    trip_path = os.path.join(sim_path, 'trip.json')

    analysis = {
        "simulation_id": simulation_id,
        "focus": focus,
        "insights": [],
        "recommendations": []
    }

    try:
        import pandas as pd

        # Load data
        if os.path.exists(record_path):
            records = pd.read_csv(record_path)
        else:
            records = pd.DataFrame()

        if os.path.exists(result_path):
            with open(result_path, 'r') as f:
                results = json.load(f)
        else:
            results = []

        if os.path.exists(trip_path):
            trips = pd.read_json(trip_path)
        else:
            trips = pd.DataFrame()

        # Service level analysis
        if focus in ["service_level", "all"] and not records.empty:
            failed = records['fail_passenger_cnt'].iloc[-1]
            if failed > 0:
                analysis["insights"].append(f"Service issue: {int(failed)} passengers failed to get a ride")
                analysis["recommendations"].append("Consider increasing fleet size or optimizing dispatch")
            else:
                analysis["insights"].append("Excellent service: All passengers were served")

        # Fleet utilization analysis
        if focus in ["fleet_utilization", "all"] and not records.empty:
            avg_empty = records['empty_vehicle_cnt'].mean()
            avg_driving = records['driving_vehicle_cnt'].mean()
            total_vehicles = avg_empty + avg_driving

            if total_vehicles > 0:
                utilization = (avg_driving / total_vehicles) * 100
                analysis["metrics"] = analysis.get("metrics", {})
                analysis["metrics"]["fleet_utilization"] = f"{utilization:.1f}%"

                if utilization < 30:
                    analysis["insights"].append(f"Low fleet utilization ({utilization:.1f}%)")
                    analysis["recommendations"].append("Consider reducing fleet size to improve efficiency")
                elif utilization > 80:
                    analysis["insights"].append(f"High fleet utilization ({utilization:.1f}%)")
                    analysis["recommendations"].append("Fleet is near capacity - consider expansion for peak times")

        # Wait time analysis
        if focus in ["wait_time", "all"] and results:
            wait_times = [r.get('average_waiting_time', 0) for r in results if r.get('average_waiting_time')]
            if wait_times:
                avg_wait = sum(wait_times) / len(wait_times)
                max_wait = max(wait_times)

                analysis["metrics"] = analysis.get("metrics", {})
                analysis["metrics"]["avg_wait_time"] = f"{avg_wait:.1f} min"
                analysis["metrics"]["max_wait_time"] = f"{max_wait:.1f} min"

                if avg_wait > 10:
                    analysis["insights"].append(f"High average wait time ({avg_wait:.1f} min)")
                    analysis["recommendations"].append("Consider better dispatch algorithm (ortools) or more vehicles")

        if not analysis["insights"]:
            analysis["insights"].append("Simulation completed successfully with no major issues detected")

    except Exception as e:
        analysis["error"] = str(e)

    return [TextContent(type="text", text=json.dumps(analysis, indent=2, ensure_ascii=False))]


async def _get_config(args: dict) -> list[TextContent]:
    """Get current configuration."""
    config_info = {
        "project_root": str(PROJECT_ROOT) if PROJECT_ROOT else "unknown",
        "default_settings": {
            "region": "Seongnam, South Korea",
            "dispatch_modes": ["in_order", "ortools"],
            "matrix_modes": ["haversine_distance", "street_distance", "ETA"],
            "default_time_range": "18:00 - 24:00 (1080-1440 minutes)"
        }
    }

    # Try to load config.py
    try:
        import config as cfg
        config_info["current_config"] = {
            "region": cfg.TARGET_REGION,
            "base_date": cfg.BASE_DATE,
            "time_range": f"{cfg.TIME_RANGE_START//60:02d}:00 - {cfg.TIME_RANGE_END//60:02d}:00",
            "taxis": cfg.NUM_TAXIS,
            "dispatch_mode": cfg.DISPATCH_MODE,
            "matrix_mode": cfg.MATRIX_MODE
        }
    except ImportError:
        config_info["current_config"] = "config.py not found"

    return [TextContent(type="text", text=json.dumps(config_info, indent=2, ensure_ascii=False))]


async def _compare_simulations(args: dict) -> list[TextContent]:
    """Compare two simulations."""
    sim_a = args.get("simulation_a")
    sim_b = args.get("simulation_b")
    scenario = "scenario_base"
    base_path = f"./simul_result/{scenario}/"

    comparison = {
        "simulation_a": sim_a,
        "simulation_b": sim_b,
        "metrics": {}
    }

    try:
        import pandas as pd

        for sim_id, label in [(sim_a, "a"), (sim_b, "b")]:
            sim_path = os.path.join(base_path, sim_id)
            record_path = os.path.join(sim_path, 'record.csv')
            result_path = os.path.join(sim_path, 'result.json')

            if os.path.exists(record_path):
                records = pd.read_csv(record_path)
                failed = int(records['fail_passenger_cnt'].iloc[-1]) if not records.empty else 0
                comparison["metrics"][f"failed_passengers_{label}"] = failed

            if os.path.exists(result_path):
                with open(result_path, 'r') as f:
                    results = json.load(f)
                if results:
                    wait_times = [r.get('average_waiting_time', 0) for r in results]
                    comparison["metrics"][f"avg_wait_time_{label}"] = round(sum(wait_times) / len(wait_times), 2)

        # Calculate differences
        if "failed_passengers_a" in comparison["metrics"] and "failed_passengers_b" in comparison["metrics"]:
            diff = comparison["metrics"]["failed_passengers_b"] - comparison["metrics"]["failed_passengers_a"]
            comparison["comparison"] = {
                "failed_passengers_diff": diff,
                "better": "a" if diff > 0 else "b" if diff < 0 else "equal"
            }

    except Exception as e:
        comparison["error"] = str(e)

    return [TextContent(type="text", text=json.dumps(comparison, indent=2, ensure_ascii=False))]


async def _run_experiment(args: dict) -> list[TextContent]:
    """Run A/B experiment comparing multiple algorithms."""
    name = args.get("name", "experiment")
    algorithms = args.get("algorithms", ["in_order", "ortools"])
    taxis = args.get("taxis", 100)
    time_start = args.get("time_start", 1080)
    time_end = args.get("time_end", 1440)

    results = {
        "experiment_name": name,
        "algorithms": algorithms,
        "configuration": {
            "taxis": taxis,
            "time_range": f"{time_start//60:02d}:00 - {time_end//60:02d}:00"
        },
        "results": {},
        "comparison": {}
    }

    try:
        for algo in algorithms:
            # Run simulation for each algorithm
            sim_args = {
                "taxis": taxis,
                "time_start": time_start,
                "time_end": time_end,
                "dispatch_mode": algo if algo in ["in_order", "ortools"] else "custom",
                "algorithm_name": algo if algo not in ["in_order", "ortools"] else None,
                "fast_routing": True  # Use fast mode for experiments
            }

            sim_result = await _run_simulation(sim_args)
            sim_data = json.loads(sim_result[0].text)

            results["results"][algo] = {
                "simulation_id": sim_data.get("simulation_id"),
                "success_rate": sim_data.get("results", {}).get("success_rate"),
                "failed_passengers": sim_data.get("results", {}).get("failed_passengers", 0)
            }

        # Compare results
        if len(results["results"]) >= 2:
            algo_names = list(results["results"].keys())
            best_algo = min(algo_names, key=lambda a: results["results"][a].get("failed_passengers", float("inf")))
            results["comparison"] = {
                "winner": best_algo,
                "reason": f"Lowest failed passengers: {results['results'][best_algo].get('failed_passengers')}"
            }

    except Exception as e:
        results["error"] = str(e)

    return [TextContent(type="text", text=json.dumps(results, indent=2, ensure_ascii=False))]


async def _optimize_algorithm(args: dict) -> list[TextContent]:
    """Auto-generate optimized algorithm using agentic workflow."""
    objective = args.get("objective", "minimize wait time")
    constraints = args.get("constraints", [])
    algorithm_type = args.get("algorithm_type", "dispatch")
    max_iterations = args.get("max_iterations", 3)

    try:
        from dtumos.agentic.graph import run_optimization, get_workflow_summary

        # Run optimization workflow
        result = await run_optimization(
            request=f"{objective}. Constraints: {', '.join(constraints) if constraints else 'none'}",
            max_iterations=max_iterations,
            fast_mode=True,
        )

        response = {
            "status": str(result.get("phase", "unknown")),
            "iterations": result.get("iteration", 0) + 1,
            "algorithm_name": result.get("algorithm_name"),
            "objective": objective,
            "constraints": constraints,
            "best_metrics": result.get("best_metrics", {}),
            "insights": result.get("insights", []),
            "recommendations": result.get("recommendations", []),
        }

        # Include algorithm code if generated
        if result.get("best_algorithm"):
            response["algorithm_code_preview"] = result["best_algorithm"][:500] + "..."

        return [TextContent(type="text", text=json.dumps(response, indent=2, ensure_ascii=False))]

    except ImportError:
        return [TextContent(type="text", text=json.dumps({
            "error": "Agentic module not available. Install with: pip install dtumos[agentic]"
        }, indent=2))]
    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "error": str(e)
        }, indent=2))]


async def _list_algorithms(args: dict) -> list[TextContent]:
    """List available algorithms."""
    algorithm_type = args.get("algorithm_type", "all")

    try:
        from dtumos.agentic.registry import AlgorithmRegistry

        if algorithm_type == "all":
            algorithms = AlgorithmRegistry.list_all()
        else:
            algorithms = {algorithm_type: AlgorithmRegistry.list_by_type(algorithm_type)}

        # Add built-in algorithms info
        result = {
            "builtin": {
                "dispatch": ["in_order", "ortools"],
                "relocation": [],
                "multimodal": []
            },
            "registered": algorithms,
            "total": sum(len(v) for v in algorithms.values())
        }

        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    except ImportError:
        # Fallback if agentic module not available
        result = {
            "builtin": {
                "dispatch": ["in_order", "ortools"],
                "relocation": [],
                "multimodal": []
            },
            "registered": {},
            "note": "Install dtumos[agentic] for custom algorithm support"
        }
        return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def _create_algorithm(args: dict) -> list[TextContent]:
    """Create and register a custom algorithm."""
    name = args.get("name")
    algorithm_type = args.get("algorithm_type")
    code = args.get("code")
    description = args.get("description", "")

    if not all([name, algorithm_type, code]):
        return [TextContent(type="text", text=json.dumps({
            "error": "Missing required parameters: name, algorithm_type, code"
        }, indent=2))]

    try:
        from dtumos.agentic.validator import CodeValidator
        from dtumos.agentic.registry import AlgorithmRegistry

        # Validate code
        validator = CodeValidator()
        is_valid, errors = validator.validate(code)

        if not is_valid:
            return [TextContent(type="text", text=json.dumps({
                "status": "validation_failed",
                "errors": errors
            }, indent=2))]

        # Register algorithm
        algo_class = AlgorithmRegistry.register_generated(
            code=code,
            name=name,
            algo_type=algorithm_type,
        )

        return [TextContent(type="text", text=json.dumps({
            "status": "success",
            "name": name,
            "type": algorithm_type,
            "class_name": algo_class.__name__,
            "message": f"Algorithm '{name}' registered successfully"
        }, indent=2))]

    except ImportError:
        return [TextContent(type="text", text=json.dumps({
            "error": "Agentic module not available. Install with: pip install dtumos[agentic]"
        }, indent=2))]
    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "error": str(e)
        }, indent=2))]


# ============== Data Management ==============

async def _prepare_city_data(args: dict) -> list[TextContent]:
    """Download and cache city data (OSM road network + boundary)."""
    city = args.get("city")
    force = args.get("force", False)

    if not city:
        return [TextContent(type="text", text=json.dumps({
            "error": "Missing required parameter: city"
        }, indent=2))]

    try:
        from dtumos.data import DataManager

        # Extract city key from full name
        city_key = city.split(",")[0].strip().lower().replace(" ", "_")

        dm = DataManager(city_key)

        if dm.is_prepared() and not force:
            return [TextContent(type="text", text=json.dumps({
                "status": "already_prepared",
                "city": city_key,
                "path": str(dm.city_dir),
                "message": f"City '{city_key}' data already cached. Use force=true to re-download."
            }, indent=2))]

        success = dm.prepare(place_name=city, force=force)

        if success:
            return [TextContent(type="text", text=json.dumps({
                "status": "success",
                "city": city_key,
                "path": str(dm.city_dir),
                "files": {
                    "network": str(dm.network_path),
                    "boundary": str(dm.boundary_path)
                }
            }, indent=2))]
        else:
            return [TextContent(type="text", text=json.dumps({
                "status": "failed",
                "city": city_key,
                "error": "Failed to download city data"
            }, indent=2))]

    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "error": str(e)
        }, indent=2))]


async def _list_cities(args: dict) -> list[TextContent]:
    """List all cities with cached data."""
    try:
        from pathlib import Path
        from dtumos.data import DataManager

        data_root = Path("data/cities")

        if not data_root.exists():
            return [TextContent(type="text", text=json.dumps({
                "cities": [],
                "message": "No cached cities found"
            }, indent=2))]

        cities = []
        for city_dir in data_root.iterdir():
            if city_dir.is_dir():
                dm = DataManager(city_dir.name)
                status = dm.status()
                cities.append({
                    "name": city_dir.name,
                    "network": status["network"],
                    "boundary": status["boundary"],
                    "demand": status["demand"],
                    "vehicles": status["vehicles"],
                    "ready": status["network"] and status["boundary"]
                })

        return [TextContent(type="text", text=json.dumps({
            "cities": cities,
            "total": len(cities)
        }, indent=2))]

    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "error": str(e)
        }, indent=2))]


async def _generate_demand(args: dict) -> list[TextContent]:
    """Generate synthetic demand data."""
    city = args.get("city")
    count = args.get("count", 1000)
    time_start = args.get("time_start", 1080)
    time_end = args.get("time_end", 1200)
    seed = args.get("seed", 42)

    if not city:
        return [TextContent(type="text", text=json.dumps({
            "error": "Missing required parameter: city"
        }, indent=2))]

    try:
        from dtumos.data import DataManager

        dm = DataManager(city)

        if not dm.is_prepared():
            return [TextContent(type="text", text=json.dumps({
                "error": f"City '{city}' not prepared. Run prepare_city_data first."
            }, indent=2))]

        demand = dm.generate_demand(count, (time_start, time_end), seed)

        return [TextContent(type="text", text=json.dumps({
            "status": "success",
            "city": city,
            "count": len(demand),
            "time_range": f"{time_start//60:02d}:00 - {time_end//60:02d}:00",
            "path": str(dm.demand_path)
        }, indent=2))]

    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "error": str(e)
        }, indent=2))]


async def _generate_vehicles(args: dict) -> list[TextContent]:
    """Generate vehicle data."""
    city = args.get("city")
    count = args.get("count", 100)
    time_start = args.get("time_start", 1080)
    time_end = args.get("time_end", 1440)
    seed = args.get("seed", 42)

    if not city:
        return [TextContent(type="text", text=json.dumps({
            "error": "Missing required parameter: city"
        }, indent=2))]

    try:
        from dtumos.data import DataManager

        dm = DataManager(city)

        if not dm.is_prepared():
            return [TextContent(type="text", text=json.dumps({
                "error": f"City '{city}' not prepared. Run prepare_city_data first."
            }, indent=2))]

        vehicles = dm.generate_vehicles(count, (time_start, time_end), seed)

        return [TextContent(type="text", text=json.dumps({
            "status": "success",
            "city": city,
            "count": len(vehicles),
            "work_time": f"{time_start//60:02d}:00 - {time_end//60:02d}:00",
            "path": str(dm.vehicles_path)
        }, indent=2))]

    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "error": str(e)
        }, indent=2))]


async def _convert_demand_data(args: dict) -> list[TextContent]:
    """Convert raw demand data to standard format."""
    input_path = args.get("input_path")
    city = args.get("city")
    fmt = args.get("format", "seongnam-taxi")
    time_start = args.get("time_start")
    time_end = args.get("time_end")

    if not input_path or not city:
        return [TextContent(type="text", text=json.dumps({
            "error": "Missing required parameters: input_path, city"
        }, indent=2))]

    try:
        from dtumos.data import DataManager
        from dtumos.data.demand import convert_seongnam_taxi

        dm = DataManager(city)

        time_range = None
        if time_start is not None and time_end is not None:
            time_range = (time_start, time_end)

        if fmt == "seongnam-taxi":
            demand = convert_seongnam_taxi(input_path, time_range=time_range)
            demand.to_csv(dm.demand_path, index=False)

            return [TextContent(type="text", text=json.dumps({
                "status": "success",
                "city": city,
                "input": input_path,
                "format": fmt,
                "count": len(demand),
                "output_path": str(dm.demand_path)
            }, indent=2))]
        else:
            return [TextContent(type="text", text=json.dumps({
                "error": f"Unknown format: {fmt}. Supported: seongnam-taxi"
            }, indent=2))]

    except Exception as e:
        return [TextContent(type="text", text=json.dumps({
            "error": str(e)
        }, indent=2))]


# ============== Resources ==============

@server.list_resources()
async def list_resources() -> list[Resource]:
    """List available resources."""
    resources = []

    # List simulation results as resources
    scenario = "scenario_base"
    base_path = f"./simul_result/{scenario}/"

    if os.path.exists(base_path):
        for folder in os.listdir(base_path):
            if folder.startswith("simulation_"):
                resources.append(Resource(
                    uri=f"simulation://{folder}",
                    name=f"Simulation: {folder}",
                    description=f"Results for {folder}",
                    mimeType="application/json"
                ))

    return resources


@server.list_resource_templates()
async def list_resource_templates() -> list[ResourceTemplate]:
    """List resource templates."""
    return [
        ResourceTemplate(
            uriTemplate="simulation://{simulation_id}",
            name="Simulation Result",
            description="Get simulation result by ID"
        )
    ]


@server.read_resource()
async def read_resource(uri: str) -> str:
    """Read a resource."""
    if uri.startswith("simulation://"):
        simulation_id = uri.replace("simulation://", "")
        scenario = "scenario_base"
        result_path = f"./simul_result/{scenario}/{simulation_id}/result.json"

        if os.path.exists(result_path):
            with open(result_path, 'r') as f:
                return f.read()
        else:
            return json.dumps({"error": f"Simulation not found: {simulation_id}"})

    return json.dumps({"error": f"Unknown resource: {uri}"})


# ============== Main ==============

async def main():
    """Run the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


def run():
    """Entry point for the MCP server."""
    asyncio.run(main())


if __name__ == "__main__":
    run()
