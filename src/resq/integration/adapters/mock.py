"""Deterministic PX4-compatible mock adapter for ordinary unit tests."""

from __future__ import annotations

from datetime import UTC, datetime

from resq.integration.adapters.base import ExternalAdapterBase
from resq.integration.exceptions import VehicleNotFoundError
from resq.integration.models import (
    ConnectionState,
    NormalizedTelemetry,
    VehicleStatus,
)


class MockPX4Adapter(ExternalAdapterBase):
    def __init__(
        self,
        vehicle_ids: tuple[str, ...] = ("px4-1",),
    ) -> None:
        super().__init__()
        self._vehicle_ids = tuple(sorted(set(vehicle_ids)))
        self._status = {
            vehicle_id: VehicleStatus(
                vehicle_id=vehicle_id,
                namespace=f"/px4_{index}",
                connection=ConnectionState.CONNECTED,
                battery_percent=100.0,
                px4_instance=index,
                last_heartbeat_at=datetime.now(UTC),
            )
            for index, vehicle_id in enumerate(self._vehicle_ids)
        }
        self._telemetry = {
            vehicle_id: NormalizedTelemetry(
                vehicle_id=vehicle_id,
                timestamp=datetime.now(UTC),
                local_ned_m=(0.0, 0.0, 0.0),
                local_enu_m=(0.0, 0.0, 0.0),
                battery_percent=100.0,
                flight_mode="AUTO_LAND",
                armed=False,
            )
            for vehicle_id in self._vehicle_ids
        }

    async def discover_vehicles(self) -> tuple[str, ...]:
        if self.connection != ConnectionState.CONNECTED:
            return ()
        return self._vehicle_ids

    async def get_vehicle_status(self, vehicle_id: str) -> VehicleStatus:
        if vehicle_id not in self._status:
            raise VehicleNotFoundError(f"Vehicle not found: {vehicle_id}")
        return self._status[vehicle_id]

    async def get_telemetry(self, vehicle_id: str) -> NormalizedTelemetry:
        if vehicle_id not in self._telemetry:
            raise VehicleNotFoundError(f"Vehicle not found: {vehicle_id}")
        return self._telemetry[vehicle_id]
