import pytest
from pydantic import ValidationError

from resq.simulation.drones.state import DroneState, Vector3D
from resq.simulation.sensors import SensorStatus, SensorSuite


def test_sensor_suite_returns_all_sensor_readings():
    drone = DroneState(drone_id="RESQ-01")
    telemetry = SensorSuite().read(drone, simulation_time=0.0)

    assert telemetry.drone_id == "RESQ-01"
    assert telemetry.gps.status == SensorStatus.OPERATIONAL
    assert telemetry.imu.status == SensorStatus.OPERATIONAL
    assert telemetry.altitude.altitude_m == drone.altitude_m
    assert telemetry.battery.battery_percent == drone.battery_percent


def test_gps_coordinates_change_with_drone_position():
    drone = DroneState(
        drone_id="RESQ-02",
        position=Vector3D(x=100, y=100, z=20),
        altitude_m=20,
    )

    telemetry = SensorSuite().read(drone, simulation_time=1.0)

    assert telemetry.gps.latitude > 22.5726
    assert telemetry.gps.longitude > 88.3639
    assert telemetry.gps.altitude_m == 20


def test_imu_acceleration_is_calculated():
    drone = DroneState(
        drone_id="RESQ-03",
        velocity=Vector3D(x=2, y=0, z=0),
    )
    sensors = SensorSuite()

    first = sensors.read(drone, simulation_time=0.0)
    assert first.imu.acceleration.x == 0

    drone.velocity = Vector3D(x=6, y=2, z=0)
    second = sensors.read(drone, simulation_time=2.0)

    assert second.imu.acceleration.x == pytest.approx(2.0)
    assert second.imu.acceleration.y == pytest.approx(1.0)


def test_imu_first_reading_has_zero_acceleration():
    drone = DroneState(
        drone_id="RESQ-04",
        velocity=Vector3D(x=5, y=2, z=1),
    )

    telemetry = SensorSuite().read(drone, simulation_time=0.0)

    assert telemetry.imu.acceleration == Vector3D()


def test_battery_sensor_tracks_battery_changes():
    drone = DroneState(drone_id="RESQ-05", battery_percent=85)

    telemetry = SensorSuite().read(drone, simulation_time=1.0)

    assert telemetry.battery.battery_percent == 85


def test_sensor_suite_tracks_multiple_drones_independently():
    sensors = SensorSuite()
    drone_a = DroneState(
        drone_id="RESQ-A",
        velocity=Vector3D(x=2, y=0, z=0),
    )
    drone_b = DroneState(
        drone_id="RESQ-B",
        velocity=Vector3D(x=10, y=0, z=0),
    )

    sensors.read(drone_a, simulation_time=0.0)
    sensors.read(drone_b, simulation_time=0.0)

    drone_a.velocity = Vector3D(x=4, y=0, z=0)
    drone_b.velocity = Vector3D(x=14, y=0, z=0)

    result_a = sensors.read(drone_a, simulation_time=1.0)
    result_b = sensors.read(drone_b, simulation_time=1.0)

    assert result_a.imu.acceleration.x == pytest.approx(2.0)
    assert result_b.imu.acceleration.x == pytest.approx(4.0)


def test_sensor_suite_rejects_invalid_gps_origin():
    with pytest.raises(ValueError):
        SensorSuite(origin_latitude=100)


def test_sensor_suite_rejects_negative_simulation_time():
    drone = DroneState(drone_id="RESQ-06")

    with pytest.raises(ValueError):
        SensorSuite().read(drone, simulation_time=-1.0)


def test_sensor_readings_are_immutable():
    drone = DroneState(drone_id="RESQ-07")
    telemetry = SensorSuite().read(drone, simulation_time=0.0)

    with pytest.raises(ValidationError):
        telemetry.battery.battery_percent = 50
