"""Optional external drone adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from resq.integration.models import (
    ConnectionState,
    IntegrationHealth,
    NormalizedTelemetry,
    VehicleStatus,
)


class DroneAdapter(ABC):
    @abstractmethod
    async def connect(self) -> ConnectionState:
        """Connect to the external simulation."""

    @abstractmethod
    async def disconnect(self) -> ConnectionState:
        """Disconnect from the external simulation."""

    @abstractmethod
    async def discover_vehicles(self) -> tuple[str, ...]:
        """Discover external vehicles."""

    @abstractmethod
    async def get_vehicle_status(self, vehicle_id: str) -> VehicleStatus:
        """Retrieve the current state of a vehicle."""

    @abstractmethod
    async def get_telemetry(self, vehicle_id: str) -> NormalizedTelemetry:
        """Retrieve normalized vehicle telemetry."""

    @abstractmethod
    async def health_check(self) -> IntegrationHealth:
        """Return external integration health."""
