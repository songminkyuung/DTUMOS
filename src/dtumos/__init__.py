"""
DTUMOS - Digital Twin for Large-scale Urban Mobility Operating System

A comprehensive, multi-modal urban mobility simulation platform.

Usage:
    from dtumos import Simulator, TaxiMode, BusMode
    from dtumos.config import SimulationConfig

    config = SimulationConfig(time_range=(1080, 1260))
    sim = Simulator(config)
    sim.register_mode(TaxiMode())
    results = await sim.run(passengers, vehicles)
"""

__version__ = "2.0.0"
__author__ = "DTUMOS Team"

# Core imports (lazy loading for performance)
def __getattr__(name):
    if name == "Simulator":
        from dtumos.engine.simulator import Simulator
        return Simulator
    elif name == "SimulationConfig":
        from dtumos.core.config import SimulationConfig
        return SimulationConfig
    elif name == "TaxiMode":
        from dtumos.modes.taxi import TaxiMode
        return TaxiMode
    elif name == "BusMode":
        from dtumos.modes.bus import BusMode
        return BusMode
    elif name == "SubwayMode":
        from dtumos.modes.subway import SubwayMode
        return SubwayMode
    elif name == "RideshareMode":
        from dtumos.modes.rideshare import RideshareMode
        return RideshareMode
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "__version__",
    "Simulator",
    "SimulationConfig",
    "TaxiMode",
    "BusMode",
    "SubwayMode",
    "RideshareMode",
]
