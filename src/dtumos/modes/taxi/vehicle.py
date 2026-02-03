"""
Taxi vehicle implementation.

Single-passenger vehicle with dynamic routing.
"""

from dataclasses import dataclass, field
from typing import Optional
from dtumos.core.base import VehicleBase, VehicleStatus, PassengerRequest, Location


@dataclass
class TaxiVehicle(VehicleBase):
    """
    Taxi vehicle - single passenger capacity with dynamic routing.

    Attributes:
        vehicle_id: Unique identifier
        location: Current (lat, lon) position
        status: Current vehicle status
        assigned_passenger: Currently assigned passenger ID
        destination: Current destination (pickup or dropoff location)
        work_start: Shift start time (minutes from midnight)
        work_end: Shift end time (minutes from midnight)
    """

    vehicle_id: str
    location: Location
    capacity: int = 1  # Taxi = single passenger
    status: VehicleStatus = VehicleStatus.IDLE
    assigned_passenger: Optional[str] = None
    destination: Optional[Location] = None
    work_start: int = 0
    work_end: int = 1440
    cartype: str = "standard"

    # Route information
    route: list = field(default_factory=list)
    route_timestamps: list = field(default_factory=list)
    pickup_time: Optional[int] = None
    dropoff_time: Optional[int] = None

    def __post_init__(self):
        self.current_passengers = []

    def can_serve(self, request: PassengerRequest) -> bool:
        """Check if taxi can serve the request."""
        return (
            self.status == VehicleStatus.IDLE
            and self.assigned_passenger is None
            and "taxi" in request.allowed_modes
        )

    def current_capacity(self) -> int:
        """Taxi has capacity 1 when empty, 0 when occupied."""
        return 0 if self.assigned_passenger else 1

    def is_on_duty(self, time: int) -> bool:
        """Check if taxi is within working hours."""
        return self.work_start <= time < self.work_end

    def assign_passenger(
        self,
        passenger_id: str,
        pickup_location: Location,
        dropoff_location: Location,
        route: list,
        timestamps: list,
        pickup_time: int,
        dropoff_time: int,
    ) -> None:
        """Assign a passenger to this taxi."""
        self.assigned_passenger = passenger_id
        self.destination = pickup_location
        self.status = VehicleStatus.EN_ROUTE_PICKUP
        self.route = route
        self.route_timestamps = timestamps
        self.pickup_time = pickup_time
        self.dropoff_time = dropoff_time
        self.current_passengers = [passenger_id]

    def pickup_passenger(self) -> None:
        """Mark passenger as picked up."""
        self.status = VehicleStatus.EN_ROUTE_DROPOFF

    def dropoff_passenger(self) -> str:
        """Complete the trip and return to idle."""
        passenger_id = self.assigned_passenger
        self.assigned_passenger = None
        self.destination = None
        self.status = VehicleStatus.IDLE
        self.route = []
        self.route_timestamps = []
        self.pickup_time = None
        self.dropoff_time = None
        self.current_passengers = []
        return passenger_id

    @classmethod
    def from_dataframe_row(cls, row: dict) -> "TaxiVehicle":
        """Create TaxiVehicle from DataFrame row."""
        return cls(
            vehicle_id=str(row.get("vehicle_id", row.get("id", ""))),
            location=Location(row["lat"], row["lon"]),
            work_start=int(row.get("work_start", 0)),
            work_end=int(row.get("work_end", 1440)),
            cartype=row.get("cartype", "standard"),
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for DataFrame."""
        return {
            "vehicle_id": self.vehicle_id,
            "lat": self.location.lat,
            "lon": self.location.lon,
            "status": self.status.value,
            "assigned_passenger": self.assigned_passenger,
            "work_start": self.work_start,
            "work_end": self.work_end,
            "cartype": self.cartype,
        }
