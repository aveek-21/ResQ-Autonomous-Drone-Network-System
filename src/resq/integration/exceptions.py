"""Integration-specific exceptions."""


class IntegrationError(RuntimeError):
    """Base external-simulation integration error."""


class AdapterUnavailableError(IntegrationError):
    """Raised when an adapter is unavailable."""


class VehicleNotFoundError(IntegrationError, KeyError):
    """Raised when a vehicle identifier is unknown."""


class CommandRejectedError(IntegrationError):
    """Raised when PX4 rejects or times out a command."""


class InvalidTelemetryError(IntegrationError, ValueError):
    """Raised for invalid external telemetry."""
