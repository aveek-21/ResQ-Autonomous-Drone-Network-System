"""Fleet health monitoring and telemetry freshness checks."""

from __future__ import annotations

import math
from dataclasses import dataclass

from resq.fleet.manager import FleetManager
from resq.fleet.models import DroneAvailability
from resq.simulation.drones.state import DroneState, DroneStatus


@dataclass(frozen=True)
class DroneHealthAssessment:
    drone_id: str
    healthy: bool
    low_battery: bool
    disconnected: bool
    emergency: bool
    stale_telemetry: bool
    reasons: tuple[str, ...]


class FleetHealthMonitor:
    def __init__(
        self,
        minimum_assignment_battery_percent: float = 30.0,
        critical_battery_percent: float = 15.0,
        telemetry_timeout_seconds: float = 10.0,
    ) -> None:
        if not (
            math.isfinite(minimum_assignment_battery_percent)
            and math.isfinite(critical_battery_percent)
            and 0
            <= critical_battery_percent
            <= minimum_assignment_battery_percent
            <= 100
        ):
            raise ValueError("Invalid battery thresholds.")
        if (
            not math.isfinite(telemetry_timeout_seconds)
            or telemetry_timeout_seconds < 0
        ):
            raise ValueError("Telemetry timeout must be non-negative and finite.")
        self.minimum_assignment_battery_percent = minimum_assignment_battery_percent
        self.critical_battery_percent = critical_battery_percent
        self.telemetry_timeout_seconds = telemetry_timeout_seconds

    def assess(
        self,
        drone: DroneState,
        telemetry: object | None = None,
        *,
        current_simulation_time: float | None = None,
    ) -> DroneHealthAssessment:
        reasons: list[str] = []
        low = drone.battery_percent < self.minimum_assignment_battery_percent
        disconnected = not drone.is_connected
        emergency = drone.status == DroneStatus.EMERGENCY
        stale = False

        if low:
            reasons.append("low battery")
        if disconnected:
            reasons.append("disconnected")
        if emergency:
            reasons.append("emergency")
        if telemetry is None:
            stale = True
            reasons.append("missing telemetry")
        elif current_simulation_time is not None:
            telemetry_time = getattr(telemetry, "simulation_time", None)
            if not isinstance(telemetry_time, (int, float)) or not math.isfinite(
                float(telemetry_time)
            ):
                stale = True
                reasons.append("invalid telemetry")
            elif (
                current_simulation_time - float(telemetry_time)
                > self.telemetry_timeout_seconds
            ):
                stale = True
                reasons.append("stale telemetry")

        return DroneHealthAssessment(
            drone_id=drone.drone_id,
            healthy=not (low or disconnected or emergency or stale),
            low_battery=low,
            disconnected=disconnected,
            emergency=emergency,
            stale_telemetry=stale,
            reasons=tuple(reasons),
        )

    def get_healthy_drones(
        self,
        fleet: FleetManager,
        telemetry: dict[str, object] | None = None,
        *,
        current_simulation_time: float | None = None,
    ) -> dict[str, DroneState]:
        telemetry = telemetry or {}
        return {
            drone_id: drone
            for drone_id, drone in fleet.get_all_drones().items()
            if self.assess(
                drone,
                telemetry.get(drone_id),
                current_simulation_time=current_simulation_time,
            ).healthy
            and fleet.get_drone_availability(drone_id) == DroneAvailability.AVAILABLE
        }

    def get_low_battery_drones(
        self,
        fleet: FleetManager,
    ) -> dict[str, DroneState]:
        return {
            drone_id: drone
            for drone_id, drone in fleet.get_all_drones().items()
            if drone.battery_percent < self.minimum_assignment_battery_percent
        }

    def get_disconnected_drones(
        self,
        fleet: FleetManager,
    ) -> dict[str, DroneState]:
        return {
            drone_id: drone
            for drone_id, drone in fleet.get_all_drones().items()
            if not drone.is_connected
        }

    def get_emergency_drones(
        self,
        fleet: FleetManager,
    ) -> dict[str, DroneState]:
        return {
            drone_id: drone
            for drone_id, drone in fleet.get_all_drones().items()
            if drone.status == DroneStatus.EMERGENCY
        }
