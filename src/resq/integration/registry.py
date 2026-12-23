"""Unique external vehicle discovery and registration."""

from __future__ import annotations

from resq.integration.exceptions import VehicleNotFoundError
from resq.integration.models import NormalizedTelemetry, VehicleStatus


class VehicleRegistry:
    def __init__(self) -> None:
        self._vehicles: dict[str, VehicleStatus] = {}
        self._telemetry: dict[str, NormalizedTelemetry] = {}

    def register(self, status: VehicleStatus) -> None:
        if status.vehicle_id in self._vehicles:
            existing = self._vehicles[status.vehicle_id]
            if existing.namespace != status.namespace:
                raise ValueError(
                    f"Duplicate vehicle ID in a different namespace: {status.vehicle_id}"
                )
        self._vehicles[status.vehicle_id] = status

    def unregister(self, vehicle_id: str) -> VehicleStatus:
        if vehicle_id not in self._vehicles:
            raise VehicleNotFoundError(f"Vehicle not found: {vehicle_id}")
        self._telemetry.pop(vehicle_id, None)
        return self._vehicles.pop(vehicle_id)

    def get(self, vehicle_id: str) -> VehicleStatus:
        if vehicle_id not in self._vehicles:
            raise VehicleNotFoundError(f"Vehicle not found: {vehicle_id}")
        return self._vehicles[vehicle_id]

    def get_all(self) -> dict[str, VehicleStatus]:
        return self._vehicles.copy()

    def update_telemetry(self, telemetry: NormalizedTelemetry) -> None:
        if telemetry.vehicle_id not in self._vehicles:
            raise VehicleNotFoundError(f"Vehicle not found: {telemetry.vehicle_id}")
        self._telemetry[telemetry.vehicle_id] = telemetry

    def get_telemetry(self, vehicle_id: str) -> NormalizedTelemetry:
        if vehicle_id not in self._telemetry:
            raise VehicleNotFoundError(f"No telemetry for vehicle: {vehicle_id}")
        return self._telemetry[vehicle_id]
