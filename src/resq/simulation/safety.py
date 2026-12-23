"""Simulation-level safety controls for ResQ."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from resq.simulation.drones.state import DroneState, DroneStatus


class SafetyDecision(StrEnum):
    """Possible safety evaluation outcomes."""

    APPROVED = "approved"
    DENIED = "denied"


class SafetyResult(BaseModel):
    """Result of a safety evaluation."""

    decision: SafetyDecision
    reasons: list[str] = Field(default_factory=list)

    @property
    def approved(self) -> bool:
        """Return whether the operation was approved."""
        return self.decision == SafetyDecision.APPROVED


class GeoFence(BaseModel):
    """Axis-aligned rectangular simulation operating boundary."""

    model_config = ConfigDict(frozen=True)

    min_x: float
    max_x: float
    min_y: float
    max_y: float
    min_altitude_m: float = 0.0
    max_altitude_m: float = 120.0

    def model_post_init(self, __context: object, /) -> None:
        """Validate boundary dimensions."""
        if self.min_x >= self.max_x:
            raise ValueError("min_x must be less than max_x.")

        if self.min_y >= self.max_y:
            raise ValueError("min_y must be less than max_y.")

        if self.min_altitude_m < 0:
            raise ValueError("Minimum altitude cannot be negative.")

        if self.min_altitude_m >= self.max_altitude_m:
            raise ValueError("Invalid altitude boundary.")

    def contains(self, drone: DroneState) -> bool:
        """Check whether a drone is inside the operating boundary."""
        position = drone.position

        return (
            self.min_x <= position.x <= self.max_x
            and self.min_y <= position.y <= self.max_y
            and self.min_altitude_m <= drone.altitude_m <= self.max_altitude_m
        )


class SafetyManager:
    """Evaluate and enforce simulation-level operational safeguards."""

    def __init__(
        self,
        geofence: GeoFence,
        require_operator_authorization: bool = True,
        minimum_battery_percent: float = 20.0,
    ) -> None:
        if not 0.0 <= minimum_battery_percent <= 100.0:
            raise ValueError("Minimum battery must be between 0 and 100.")

        self.geofence = geofence
        self.require_operator_authorization = require_operator_authorization
        self.minimum_battery_percent = minimum_battery_percent
        self._authorized_missions: set[str] = set()
        self._emergency_stopped = False

    @property
    def emergency_stopped(self) -> bool:
        """Return whether the emergency stop is active."""
        return self._emergency_stopped

    def authorize_mission(self, mission_id: str) -> None:
        """Authorize a non-empty mission identifier."""
        mission_id = mission_id.strip()

        if not mission_id:
            raise ValueError("Mission ID cannot be empty.")

        if self._emergency_stopped:
            raise RuntimeError("Cannot authorize a mission during emergency stop.")

        self._authorized_missions.add(mission_id)

    def revoke_mission(self, mission_id: str) -> None:
        """Revoke mission authorization."""
        self._authorized_missions.discard(mission_id)

    def activate_emergency_stop(self) -> None:
        """Activate the simulation emergency stop."""
        self._emergency_stopped = True

    def reset_emergency_stop(self) -> None:
        """Reset the stop state; this does not authorize any mission."""
        self._emergency_stopped = False

    def evaluate(
        self,
        drone: DroneState,
        mission_id: str,
        *,
        allow_landed: bool = False,
    ) -> SafetyResult:
        """Evaluate whether a drone may perform a mission."""
        reasons: list[str] = []

        if self._emergency_stopped:
            reasons.append("Emergency stop is active.")

        if (
            self.require_operator_authorization
            and mission_id not in self._authorized_missions
        ):
            reasons.append("Mission is not operator-authorized.")

        if not drone.is_connected:
            reasons.append("Drone is disconnected.")

        if drone.status in {
            DroneStatus.EMERGENCY,
            DroneStatus.OFFLINE,
        } or (drone.status == DroneStatus.LANDED and not allow_landed):
            reasons.append(f"Drone status does not permit operation: {drone.status.value}.")

        if drone.battery_percent < self.minimum_battery_percent:
            reasons.append("Battery is below the minimum operating threshold.")

        if not self.geofence.contains(drone):
            reasons.append("Drone is outside the permitted geofence.")

        return SafetyResult(
            decision=(
                SafetyDecision.DENIED if reasons else SafetyDecision.APPROVED
            ),
            reasons=reasons,
        )
