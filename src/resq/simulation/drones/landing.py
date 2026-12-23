"""Controlled autonomous landing controller for ResQ drones."""

from __future__ import annotations

import math

from resq.simulation.drones.home import HomePosition
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D


class LandingController:
    """Manage safe vertical descent and landing confirmation."""

    def __init__(
        self,
        descent_rate_mps: float = 2.0,
        landing_tolerance_m: float = 0.5,
    ) -> None:
        if (
            not math.isfinite(descent_rate_mps)
            or descent_rate_mps <= 0
        ):
            raise ValueError("Descent rate must be a finite positive value.")

        if (
            not math.isfinite(landing_tolerance_m)
            or landing_tolerance_m < 0
        ):
            raise ValueError("Landing tolerance must be finite and non-negative.")

        self.descent_rate_mps = descent_rate_mps
        self.landing_tolerance_m = landing_tolerance_m
        self._landing_altitudes: dict[str, float] = {}

    def start_landing(
        self,
        drone: DroneState,
        home: HomePosition,
    ) -> None:
        """Begin landing after confirming the drone is at its home location."""
        if drone.drone_id != home.drone_id:
            raise ValueError("Home position does not belong to this drone.")

        self._start_landing(
            drone,
            home.position,
            expected_status=DroneStatus.RETURNING,
            horizontal_tolerance_m=self.landing_tolerance_m,
            landing_altitude_m=0.0,
        )

    def start_landing_at_position(
        self,
        drone: DroneState,
        target: Vector3D,
        *,
        horizontal_tolerance_m: float | None = None,
        landing_altitude_m: float = 0.0,
    ) -> None:
        """Begin descent after confirming the drone is close to its target."""
        tolerance = (
            self.landing_tolerance_m
            if horizontal_tolerance_m is None
            else horizontal_tolerance_m
        )
        self._start_landing(
            drone,
            target,
            expected_status=DroneStatus.FLYING,
            horizontal_tolerance_m=tolerance,
            landing_altitude_m=landing_altitude_m,
        )

    def _start_landing(
        self,
        drone: DroneState,
        target: Vector3D,
        *,
        expected_status: DroneStatus,
        horizontal_tolerance_m: float,
        landing_altitude_m: float,
    ) -> None:
        if not math.isfinite(horizontal_tolerance_m) or horizontal_tolerance_m < 0:
            raise ValueError("Horizontal tolerance must be finite and non-negative.")
        if not math.isfinite(landing_altitude_m) or landing_altitude_m < 0:
            raise ValueError("Landing altitude must be finite and non-negative.")

        if not drone.is_connected:
            raise RuntimeError("Cannot land a disconnected drone.")

        if drone.status != expected_status:
            raise RuntimeError(
                f"Drone must be {expected_status.value} before landing."
            )

        horizontal_distance = math.hypot(
            drone.position.x - target.x,
            drone.position.y - target.y,
        )

        if horizontal_distance > horizontal_tolerance_m:
            raise RuntimeError("Drone has not reached its target landing location.")
        if drone.altitude_m < landing_altitude_m:
            raise RuntimeError("Drone is below the target landing surface.")

        drone.velocity = Vector3D()
        drone.status = DroneStatus.LANDING
        self._landing_altitudes[drone.drone_id] = landing_altitude_m

    def update(self, drone: DroneState, delta_time: float) -> bool:
        """Perform one controlled descent update.

        Returns True when the drone has safely reached the ground.
        """

        if drone.status != DroneStatus.LANDING:
            raise RuntimeError("Drone is not in landing mode.")

        if not math.isfinite(delta_time) or delta_time <= 0:
            raise ValueError("delta_time must be a finite positive value.")

        descent_distance = self.descent_rate_mps * delta_time
        landing_altitude_m = self._landing_altitudes.get(drone.drone_id, 0.0)
        new_altitude = max(
            landing_altitude_m,
            drone.altitude_m - descent_distance,
        )

        # Eliminate tiny floating-point residuals near ground level.
        if new_altitude <= landing_altitude_m + 1e-9:
            new_altitude = landing_altitude_m

        drone.altitude_m = new_altitude
        drone.position = Vector3D(
            x=drone.position.x,
            y=drone.position.y,
            z=new_altitude,
        )
        drone.velocity = Vector3D()

        if new_altitude == landing_altitude_m:
            drone.status = DroneStatus.LANDED
            self._landing_altitudes.pop(drone.drone_id, None)
            return True

        return False
