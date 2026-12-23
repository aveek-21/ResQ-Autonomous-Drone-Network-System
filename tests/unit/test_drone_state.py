"""Tests for ResQ drone state models."""

import pytest
from pydantic import ValidationError

from resq.simulation.drones.state import (
    DroneState,
    DroneStatus,
    Vector3D,
)


def test_default_drone_state() -> None:
    drone = DroneState(drone_id="RESQ-001")

    assert drone.drone_id == "RESQ-001"
    assert drone.position == Vector3D()
    assert drone.velocity == Vector3D()
    assert drone.altitude_m == 0.0
    assert drone.battery_percent == 100.0
    assert drone.status == DroneStatus.IDLE
    assert drone.is_connected is True


def test_custom_drone_state() -> None:
    drone = DroneState(
        drone_id="RESQ-002",
        position=Vector3D(x=10.0, y=20.0, z=30.0),
        velocity=Vector3D(x=1.0, y=2.0, z=0.5),
        altitude_m=30.0,
        battery_percent=75.0,
        status=DroneStatus.FLYING,
    )

    assert drone.position.x == 10.0
    assert drone.velocity.y == 2.0
    assert drone.altitude_m == 30.0
    assert drone.battery_percent == 75.0
    assert drone.status == DroneStatus.FLYING


def test_drone_identifier_is_trimmed() -> None:
    drone = DroneState(drone_id="  RESQ-003  ")

    assert drone.drone_id == "RESQ-003"


@pytest.mark.parametrize("drone_id", ["", "   "])
def test_invalid_drone_identifier(drone_id: str) -> None:
    with pytest.raises(ValidationError):
        DroneState(drone_id=drone_id)


@pytest.mark.parametrize("battery", [-1.0, 100.1])
def test_invalid_battery_percentage(battery: float) -> None:
    with pytest.raises(ValidationError):
        DroneState(drone_id="RESQ-004", battery_percent=battery)


def test_battery_can_be_updated() -> None:
    drone = DroneState(drone_id="RESQ-005")

    drone.battery_percent = 80.0

    assert drone.battery_percent == 80.0


def test_invalid_battery_update_is_rejected() -> None:
    drone = DroneState(drone_id="RESQ-006")

    with pytest.raises(ValidationError):
        drone.battery_percent = 120.0


def test_negative_altitude_is_rejected() -> None:
    with pytest.raises(ValidationError):
        DroneState(drone_id="RESQ-007", altitude_m=-5.0)


def test_invalid_position_update_is_rejected() -> None:
    drone = DroneState(drone_id="RESQ-008")

    with pytest.raises(ValidationError):
        drone.position = {"x": 1.0, "y": 2.0, "z": "invalid"}


def test_drone_status_values() -> None:
    assert DroneStatus.IDLE.value == "idle"
    assert DroneStatus.FLYING.value == "flying"
    assert DroneStatus.EMERGENCY.value == "emergency"
    assert DroneStatus.OFFLINE.value == "offline"


def test_position_vector_is_immutable() -> None:
    position = Vector3D(x=1.0, y=2.0, z=3.0)

    with pytest.raises(ValidationError):
        position.x = 10.0
