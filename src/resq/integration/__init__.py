"""External drone simulation integration adapters."""

from resq.integration.interfaces import DroneAdapter
from resq.integration.manager import IntegrationManager
from resq.integration.models import (
    CommandLifecycle,
    CommandResult,
    ConnectionState,
    IntegrationHealth,
    NormalizedTelemetry,
    VehicleStatus,
)
from resq.integration.registry import VehicleRegistry

__all__ = [
    "CommandLifecycle",
    "CommandResult",
    "ConnectionState",
    "DroneAdapter",
    "IntegrationHealth",
    "IntegrationManager",
    "NormalizedTelemetry",
    "VehicleRegistry",
    "VehicleStatus",
]
