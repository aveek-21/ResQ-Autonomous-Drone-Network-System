"""Integration diagnostics and stale-telemetry reporting."""

from __future__ import annotations

from datetime import UTC, datetime

from resq.integration.models import IntegrationHealth
from resq.integration.telemetry import TelemetryPipeline


class IntegrationDiagnostics:
    def __init__(self, telemetry: TelemetryPipeline) -> None:
        self.telemetry = telemetry

    def health(
        self,
        *,
        ros2_connected: bool,
        px4_connected: bool,
        gazebo_connected: bool,
        vehicle_ids: tuple[str, ...],
    ) -> IntegrationHealth:
        stale = sum(
            telemetry is not None and self.telemetry.is_stale(telemetry)
            for vehicle_id in vehicle_ids
            if (telemetry := self.telemetry.latest(vehicle_id)) is not None
        )
        return IntegrationHealth(
            ros2_connected=ros2_connected,
            px4_connected=px4_connected,
            gazebo_connected=gazebo_connected,
            connected_vehicles=len(vehicle_ids),
            stale_telemetry_vehicles=stale,
            last_updated_at=datetime.now(UTC),
        )
