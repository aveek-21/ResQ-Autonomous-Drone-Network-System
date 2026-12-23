"""Deterministic drone movement and battery dynamics."""

from __future__ import annotations

from math import isfinite, sqrt

from pydantic import BaseModel, ConfigDict

from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D


class DynamicsUpdate(BaseModel):
    """Result of one simulated drone dynamics update."""

    model_config = ConfigDict(frozen=True)

    distance_m: float
    battery_consumed_percent: float
    battery_remaining_percent: float
    position: Vector3D
    battery_depleted: bool


class DroneDynamics:
    """Calculate deterministic drone movement and battery consumption."""

    def __init__(
        self,
        idle_drain_percent_per_second: float = 0.05,
        movement_drain_percent_per_meter: float = 0.002,
    ) -> None:
        values = (
            idle_drain_percent_per_second,
            movement_drain_percent_per_meter,
        )

        if not all(isfinite(value) and value >= 0 for value in values):
            raise ValueError("Battery drain rates must be finite and non-negative.")

        self.idle_drain_percent_per_second = idle_drain_percent_per_second
        self.movement_drain_percent_per_meter = movement_drain_percent_per_meter

    def update(
        self,
        drone: DroneState,
        delta_time: float,
        wind_velocity: Vector3D | None = None,
        *,
        landing_position_hold: bool = False,
    ) -> DynamicsUpdate:
        """Advance one drone by a fixed simulation time interval."""
        if not isfinite(delta_time) or delta_time <= 0:
            raise ValueError("delta_time must be finite and greater than zero.")

        if drone.status not in {
            DroneStatus.FLYING,
            DroneStatus.RETURNING,
            DroneStatus.LANDING,
        }:
            return DynamicsUpdate(
                distance_m=0.0,
                battery_consumed_percent=0.0,
                battery_remaining_percent=drone.battery_percent,
                position=drone.position,
                battery_depleted=drone.battery_percent <= 0,
            )

        old_position = drone.position
        wind_x = wind_velocity.x if wind_velocity is not None else 0.0
        wind_y = wind_velocity.y if wind_velocity is not None else 0.0
        wind_z = wind_velocity.z if wind_velocity is not None else 0.0

        if drone.status == DroneStatus.LANDING:
            # LandingController controls descent; target operations may also
            # provide horizontal hold commands to counter wind.
            if landing_position_hold:
                dx = (drone.velocity.x + wind_x) * delta_time
                dy = (drone.velocity.y + wind_y) * delta_time
            else:
                dx = wind_x * delta_time
                dy = wind_y * delta_time
            dz = 0.0
        else:
            dx = (drone.velocity.x + wind_x) * delta_time
            dy = (drone.velocity.y + wind_y) * delta_time
            dz = (drone.velocity.z + wind_z) * delta_time

        new_altitude = max(0.0, drone.altitude_m + dz)

        new_position = Vector3D(
            x=old_position.x + dx,
            y=old_position.y + dy,
            z=new_altitude,
        )

        distance = sqrt(dx**2 + dy**2 + (new_altitude - drone.altitude_m) ** 2)

        battery_drain = (
            self.idle_drain_percent_per_second * delta_time
            + self.movement_drain_percent_per_meter * distance
        )

        battery_consumed = min(drone.battery_percent, battery_drain)
        remaining_battery = max(0.0, drone.battery_percent - battery_drain)

        drone.position = new_position
        drone.altitude_m = new_altitude
        drone.battery_percent = remaining_battery

        depleted = remaining_battery <= 0.0

        if depleted:
            drone.status = DroneStatus.EMERGENCY
            drone.velocity = Vector3D()

        return DynamicsUpdate(
            distance_m=distance,
            battery_consumed_percent=battery_consumed,
            battery_remaining_percent=remaining_battery,
            position=new_position,
            battery_depleted=depleted,
        )
