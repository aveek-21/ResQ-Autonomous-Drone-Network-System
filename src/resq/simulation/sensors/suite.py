"""Sensor suite for deterministic drone telemetry simulation."""

from math import cos, radians

from resq.simulation.drones.state import DroneState, Vector3D
from resq.simulation.sensors.models import (
    AltitudeReading,
    BatteryReading,
    GPSReading,
    IMUReading,
    SensorTelemetry,
)


class SensorSuite:
    """Generate simulated sensor readings from drone state."""

    def __init__(
        self,
        origin_latitude: float = 22.5726,
        origin_longitude: float = 88.3639,
    ) -> None:
        if not -90 <= origin_latitude <= 90:
            raise ValueError("origin_latitude must be between -90 and 90.")
        if not -180 <= origin_longitude <= 180:
            raise ValueError("origin_longitude must be between -180 and 180.")

        self.origin_latitude = origin_latitude
        self.origin_longitude = origin_longitude
        self._previous_velocity: dict[str, Vector3D] = {}
        self._previous_time: dict[str, float] = {}

    def read(
        self,
        drone: DroneState,
        simulation_time: float,
    ) -> SensorTelemetry:
        if simulation_time < 0:
            raise ValueError("simulation_time cannot be negative.")

        latitude = self.origin_latitude + drone.position.y / 111_320
        longitude_scale = 111_320 * cos(radians(self.origin_latitude))

        if abs(longitude_scale) < 1e-9:
            raise ValueError("GPS longitude conversion is undefined at this latitude.")

        longitude = self.origin_longitude + drone.position.x / longitude_scale

        acceleration = Vector3D()
        previous_velocity = self._previous_velocity.get(drone.drone_id)
        previous_time = self._previous_time.get(drone.drone_id)

        if previous_velocity is not None and previous_time is not None:
            elapsed = simulation_time - previous_time

            if elapsed > 0:
                acceleration = Vector3D(
                    x=(drone.velocity.x - previous_velocity.x) / elapsed,
                    y=(drone.velocity.y - previous_velocity.y) / elapsed,
                    z=(drone.velocity.z - previous_velocity.z) / elapsed,
                )

        self._previous_velocity[drone.drone_id] = drone.velocity
        self._previous_time[drone.drone_id] = simulation_time

        return SensorTelemetry(
            drone_id=drone.drone_id,
            simulation_time=simulation_time,
            gps=GPSReading(
                latitude=latitude,
                longitude=longitude,
                altitude_m=drone.position.z,
            ),
            imu=IMUReading(
                acceleration=acceleration,
                angular_velocity=Vector3D(),
            ),
            altitude=AltitudeReading(altitude_m=drone.altitude_m),
            battery=BatteryReading(battery_percent=drone.battery_percent),
        )
