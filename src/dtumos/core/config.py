"""
Configuration models using Pydantic.

Provides type-safe configuration with validation, defaults,
and support for YAML/JSON files and environment variables.
"""

from typing import List, Optional, Tuple, Literal
from pathlib import Path
from pydantic import BaseModel, Field, field_validator
import os


class OSRMConfig(BaseModel):
    """OSRM routing server configuration."""

    servers: List[str] = Field(
        default=["http://localhost:5001", "http://localhost:5002"],
        description="List of OSRM server URLs for load balancing",
    )
    fallback_server: str = Field(
        default="http://router.project-osrm.org",
        description="Public OSRM server for fallback",
    )
    use_local: bool = Field(
        default=True,
        description="Prefer local servers over public",
    )
    timeout: float = Field(
        default=10.0,
        description="Request timeout in seconds",
    )
    max_concurrent: int = Field(
        default=16,
        description="Maximum concurrent requests",
    )
    chunk_sources: int = Field(
        default=100,
        description="Number of sources per Table API request",
    )

    @field_validator("max_concurrent")
    @classmethod
    def validate_concurrent(cls, v):
        cpu_count = os.cpu_count() or 4
        if v > cpu_count * 4:
            return cpu_count * 2
        return v


class CacheConfig(BaseModel):
    """Multi-level cache configuration."""

    enabled: bool = Field(default=True)
    l1_max_size: int = Field(
        default=10000,
        description="L1 (memory) cache max entries",
    )
    l2_cache_dir: str = Field(
        default=".osrm_cache",
        description="L2 (disk) cache directory",
    )
    l2_ttl_hours: int = Field(
        default=24,
        description="L2 cache time-to-live in hours",
    )
    coord_precision: int = Field(
        default=3,
        description="Coordinate rounding precision (~100m at 3)",
    )


class DispatchConfig(BaseModel):
    """Dispatch algorithm configuration."""

    mode: Literal["in_order", "optimization"] = Field(
        default="in_order",
        description="Dispatch algorithm: 'in_order' (FIFO) or 'optimization' (MIP)",
    )
    fail_time: int = Field(
        default=10,
        description="Minutes before passenger request fails",
    )
    board_time: float = Field(
        default=0.2,
        description="Boarding time in minutes",
    )
    alight_time: float = Field(
        default=0.2,
        description="Alighting time in minutes",
    )
    matrix_mode: Literal["haversine_distance", "street_distance", "ETA"] = Field(
        default="haversine_distance",
        description="Distance calculation method",
    )


class SimulationConfig(BaseModel):
    """Main simulation configuration."""

    # Basic settings
    target_region: str = Field(
        default="Seoul, South Korea",
        description="Target region name",
    )
    base_date: str = Field(
        default="2024-04-18",
        description="Simulation base date (YYYY-MM-DD)",
    )
    time_range: Tuple[int, int] = Field(
        default=(0, 1440),
        description="Simulation time range in minutes (start, end)",
    )

    # Modes
    modes: List[str] = Field(
        default=["taxi"],
        description="Active transport modes",
    )

    # Output
    output_dir: str = Field(
        default="./simul_result",
        description="Output directory for results",
    )
    scenario_name: str = Field(
        default="default",
        description="Scenario name for output folder",
    )

    # Sub-configs
    osrm: OSRMConfig = Field(default_factory=OSRMConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    dispatch: DispatchConfig = Field(default_factory=DispatchConfig)

    # Visualization
    view_progress: bool = Field(
        default=True,
        description="Show progress bar during simulation",
    )
    generate_dashboard: bool = Field(
        default=True,
        description="Generate dashboard after simulation",
    )

    @field_validator("time_range")
    @classmethod
    def validate_time_range(cls, v):
        start, end = v
        if start < 0 or end > 1440:
            raise ValueError("Time range must be within 0-1440 minutes")
        if start >= end:
            raise ValueError("Start time must be less than end time")
        return v

    @property
    def save_path(self) -> Path:
        """Get full save path for results."""
        return Path(self.output_dir) / self.scenario_name

    def to_legacy_dict(self) -> dict:
        """Convert to legacy config dict format for backward compatibility."""
        return {
            "target_region": self.target_region,
            "base_date": self.base_date,
            "time_range": list(self.time_range),
            "problem": "default",
            "relocation_region": None,
            "path": self.output_dir,
            "additional_path": self.scenario_name,
            "fail_time": self.dispatch.fail_time,
            "add_board_time": self.dispatch.board_time,
            "add_disembark_time": self.dispatch.alight_time,
            "matrix_mode": self.dispatch.matrix_mode,
            "dispatch_mode": self.dispatch.mode,
            "filter_out_of_region": False,
            "view_operation_graph": self.view_progress,
        }

    @classmethod
    def from_yaml(cls, path: str) -> "SimulationConfig":
        """Load configuration from YAML file."""
        import yaml
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return cls(**data)

    @classmethod
    def from_json(cls, path: str) -> "SimulationConfig":
        """Load configuration from JSON file."""
        import json
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(**data)

    def to_yaml(self, path: str) -> None:
        """Save configuration to YAML file."""
        import yaml
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self.model_dump(), f, default_flow_style=False)

    def to_json(self, path: str) -> None:
        """Save configuration to JSON file."""
        import json
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, indent=2)
