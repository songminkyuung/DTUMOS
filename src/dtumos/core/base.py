"""
Base abstractions for DTUMOS.

These abstract classes define the interfaces for all transport modes,
dispatchers, and routers in the system.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Tuple, Optional, Any, Dict
import pandas as pd


class VehicleStatus(str, Enum):
    """Vehicle status enumeration."""
    IDLE = "idle"
    EN_ROUTE_PICKUP = "en_route_pickup"
    EN_ROUTE_DROPOFF = "en_route_dropoff"
    BOARDING = "boarding"
    ALIGHTING = "alighting"
    OFF_DUTY = "off_duty"


class PassengerStatus(str, Enum):
    """Passenger request status enumeration."""
    PENDING = "pending"
    ASSIGNED = "assigned"
    PICKED_UP = "picked_up"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Location:
    """Geographic location."""
    lat: float
    lon: float

    def as_tuple(self) -> Tuple[float, float]:
        return (self.lat, self.lon)


@dataclass
class PassengerRequest:
    """
    Passenger trip request.

    Represents a single trip request from origin to destination.
    """
    id: str
    origin: Location
    destination: Location
    request_time: int  # Minutes from midnight
    allowed_modes: List[str] = field(default_factory=lambda: ["taxi"])
    status: PassengerStatus = PassengerStatus.PENDING
    assigned_vehicle_id: Optional[str] = None
    pickup_time: Optional[int] = None
    dropoff_time: Optional[int] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PassengerRequest":
        """Create from dictionary."""
        return cls(
            id=str(data.get("ID", data.get("id"))),
            origin=Location(data["ride_lat"], data["ride_lon"]),
            destination=Location(data["alight_lat"], data["alight_lon"]),
            request_time=int(data.get("ride_time", 0)),
            allowed_modes=data.get("allowed_modes", ["taxi"]),
        )


class VehicleBase(ABC):
    """
    Abstract base class for all vehicle types.

    Subclasses must implement:
    - can_serve(): Check if vehicle can serve a request
    - current_capacity(): Return available capacity
    """

    def __init__(
        self,
        vehicle_id: str,
        capacity: int,
        location: Location,
        status: VehicleStatus = VehicleStatus.IDLE,
    ):
        self.vehicle_id = vehicle_id
        self.capacity = capacity
        self.location = location
        self.status = status
        self.current_passengers: List[str] = []

    @abstractmethod
    def can_serve(self, request: PassengerRequest) -> bool:
        """Check if this vehicle can serve the given request."""
        pass

    @abstractmethod
    def current_capacity(self) -> int:
        """Return the current available capacity."""
        pass

    def is_available(self) -> bool:
        """Check if vehicle is available for new assignments."""
        return self.status == VehicleStatus.IDLE


class BaseTransportMode(ABC):
    """
    Abstract base class for transport modes.

    Each mode (taxi, bus, subway, rideshare) implements this interface.
    """

    mode_name: str
    route_type: str  # "dynamic" or "fixed"

    @abstractmethod
    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        time: int,
        config: Dict[str, Any],
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Dispatch vehicles to serve requests.

        Args:
            requests: Pending passenger requests
            vehicles: Available vehicles
            time: Current simulation time (minutes)
            config: Simulation configuration

        Returns:
            Tuple of (updated_requests, active_vehicles, remaining_empty_vehicles)
        """
        pass

    @abstractmethod
    def update(
        self,
        active_vehicles: pd.DataFrame,
        time: int,
        config: Dict[str, Any],
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Update vehicle states for this mode.

        Args:
            active_vehicles: Currently active vehicles
            time: Current simulation time (minutes)
            config: Simulation configuration

        Returns:
            Tuple of (still_active_vehicles, newly_empty_vehicles)
        """
        pass


class BaseDispatcher(ABC):
    """
    Abstract base class for dispatch algorithms.

    Implements the matching logic between requests and vehicles.
    """

    @abstractmethod
    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: Any,
    ) -> List[Tuple[int, int]]:
        """
        Compute optimal assignment of requests to vehicles.

        Args:
            requests: Passenger requests
            vehicles: Available vehicles
            cost_matrix: Cost/distance matrix

        Returns:
            List of (request_index, vehicle_index) assignments
        """
        pass

    @abstractmethod
    def compute_cost(
        self,
        vehicle_location: Tuple[float, float],
        request_origin: Tuple[float, float],
    ) -> float:
        """Compute cost of assigning vehicle to request."""
        pass


class BaseRouter(ABC):
    """
    Abstract base class for routing services.

    Provides routing and distance matrix calculations.
    """

    @abstractmethod
    def route(
        self,
        origin: Tuple[float, float],
        destination: Tuple[float, float],
    ) -> Optional[Dict[str, Any]]:
        """
        Calculate route between two points.

        Returns:
            Dict with 'distance', 'duration', 'route', 'timestamp'
            or None if routing fails
        """
        pass

    @abstractmethod
    async def route_batch(
        self,
        pairs: List[Tuple[Tuple[float, float], Tuple[float, float]]],
    ) -> List[Optional[Dict[str, Any]]]:
        """
        Calculate routes for multiple OD pairs.

        Async method for batch processing.
        """
        pass

    @abstractmethod
    async def table(
        self,
        origins: List[Tuple[float, float]],
        destinations: List[Tuple[float, float]],
    ) -> Tuple[Any, Any]:
        """
        Calculate distance/duration matrix.

        Returns:
            Tuple of (duration_matrix, distance_matrix) as numpy arrays
        """
        pass
