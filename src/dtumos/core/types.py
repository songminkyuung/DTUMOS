"""
Type definitions for DTUMOS.
"""

from typing import Tuple, List, Dict, Any, TypeAlias
import numpy as np
import numpy.typing as npt

# Coordinate types
Coordinate: TypeAlias = Tuple[float, float]  # (lat, lon)
CoordinateList: TypeAlias = List[Coordinate]

# Matrix types
DistanceMatrix: TypeAlias = npt.NDArray[np.float64]
DurationMatrix: TypeAlias = npt.NDArray[np.float64]

# Route types
Route: TypeAlias = List[Coordinate]
Timestamp: TypeAlias = List[float]

RouteResult: TypeAlias = Dict[str, Any]
# Expected keys: 'route', 'timestamp', 'duration', 'distance'

# Assignment types
Assignment: TypeAlias = Tuple[int, int]  # (request_idx, vehicle_idx)
AssignmentList: TypeAlias = List[Assignment]
