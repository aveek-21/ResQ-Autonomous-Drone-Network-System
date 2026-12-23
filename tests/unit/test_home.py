"""Tests for drone home-position tracking."""

import pytest

from resq.simulation.drones.home import HomePosition
from resq.simulation.drones.state import DroneState, Vector3D


def test_home_position_captures_drone_position() -> None:
    drone = DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=10, y=20, z=30),
        altitude_m=30,
    )

    home = HomePosition.capture(drone)

    assert home.drone_id == "RESQ-001"
    assert home.position == Vector3D(x=10, y=20, z=30)


def test_home_position_is_immutable() -> None:
    drone = DroneState(drone_id="RESQ-001")
    home = HomePosition.capture(drone)

    with pytest.raises(ValueError):
        home.drone_id = "RESQ-002"


def test_home_position_is_independent_of_drone_movement() -> None:
    drone = DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=10, y=20, z=30),
    )

    home = HomePosition.capture(drone)

    drone.position = Vector3D(x=50, y=60, z=40)

    assert home.position == Vector3D(x=10, y=20, z=30)


def test_home_position_rejects_empty_drone_id() -> None:
    with pytest.raises(ValueError):
        HomePosition(
            drone_id=" ",
            position=Vector3D(),
        )


def test_home_position_preserves_three_dimensional_coordinates() -> None:
    drone = DroneState(
        drone_id="RESQ-003",
        position=Vector3D(x=12.5, y=34.5, z=45.5),
    )

    home = HomePosition.capture(drone)

    assert home.position.x == 12.5
    assert home.position.y == 34.5
    assert home.position.z == 45.5
