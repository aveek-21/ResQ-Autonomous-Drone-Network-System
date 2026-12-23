"""Fleet coordination exceptions."""


class FleetError(RuntimeError):
    """Base exception for fleet coordination failures."""


class DroneNotFoundError(FleetError, KeyError):
    """Raised when a fleet drone is unknown."""


class DuplicateDroneError(FleetError, ValueError):
    """Raised when a drone identifier is already registered."""


class UnavailableDroneError(FleetError):
    """Raised when no drone is eligible for an operation."""
