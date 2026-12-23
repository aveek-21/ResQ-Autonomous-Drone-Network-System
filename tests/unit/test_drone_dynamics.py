"""Tests for ResQ drone movement and battery dynamics."""

import pytest

from resq.simulation.drones.dynamics import DroneDynamics
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D


@pytest.fixture
def dynamics() -> DroneDynamics:
    return DroneDynamics(
        idle_drain_percent_per_second=0.05,
        movement_drain_percent_per_meter=0.002,
    )


@pytest.fixture
def flying_drone() -> DroneState:
    return DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=0, y=0, z=10),
        velocity=Vector3D(x=5, y=0, z=0),
        altitude_m=10,
        battery_percent=100,
        status=DroneStatus.FLYING,
    )


def test_drone_moves_forward(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    result = dynamics.update(flying_drone, 2.0)

    assert flying_drone.position.x == 10.0
    assert flying_drone.position.y == 0.0
    assert flying_drone.altitude_m == 10.0
    assert result.distance_m == 10.0


def test_vertical_movement(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    flying_drone.velocity = Vector3D(x=0, y=0, z=2)

    dynamics.update(flying_drone, 5.0)

    assert flying_drone.altitude_m == 20.0
    assert flying_drone.position.z == 20.0


def test_three_dimensional_movement(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    flying_drone.velocity = Vector3D(x=3, y=4, z=0)

    result = dynamics.update(flying_drone, 1.0)

    assert flying_drone.position.x == 3.0
    assert flying_drone.position.y == 4.0
    assert result.distance_m == 5.0


def test_wind_changes_ground_track_and_battery_use(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    flying_drone.velocity = Vector3D()

    result = dynamics.update(
        flying_drone,
        2.0,
        wind_velocity=Vector3D(x=3, y=4, z=0),
    )

    assert flying_drone.position.x == 6.0
    assert flying_drone.position.y == 8.0
    assert result.distance_m == 10.0
    assert result.battery_consumed_percent == pytest.approx(0.12)


def test_battery_consumption(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    result = dynamics.update(flying_drone, 2.0)

    expected_drain = (0.05 * 2.0) + (0.002 * 10.0)

    assert result.battery_consumed_percent == pytest.approx(expected_drain)
    assert flying_drone.battery_percent == pytest.approx(99.88)


def test_battery_never_becomes_negative(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    flying_drone.battery_percent = 0.01

    result = dynamics.update(flying_drone, 10.0)

    assert flying_drone.battery_percent == 0.0
    assert result.battery_remaining_percent == 0.0
    assert result.battery_depleted is True
    assert flying_drone.status == DroneStatus.EMERGENCY
    assert flying_drone.velocity == Vector3D()


def test_ground_level_protection(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    flying_drone.velocity = Vector3D(x=0, y=0, z=-5)

    result = dynamics.update(flying_drone, 5.0)

    assert flying_drone.altitude_m == 0.0
    assert flying_drone.position.z == 0.0
    assert result.position.z == 0.0


@pytest.mark.parametrize(
    "status",
    [
        DroneStatus.IDLE,
        DroneStatus.READY,
        DroneStatus.LANDED,
        DroneStatus.OFFLINE,
        DroneStatus.EMERGENCY,
    ],
)
def test_non_flying_drone_does_not_move(
    dynamics: DroneDynamics,
    status: DroneStatus,
) -> None:
    drone = DroneState(
        drone_id="RESQ-002",
        position=Vector3D(x=10, y=20, z=15),
        velocity=Vector3D(x=5, y=5, z=1),
        altitude_m=15,
        status=status,
    )

    result = dynamics.update(drone, 1.0)

    assert drone.position == Vector3D(x=10, y=20, z=15)
    assert result.distance_m == 0.0
    assert result.battery_consumed_percent == 0.0


def test_returning_drone_can_move(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
) -> None:
    flying_drone.status = DroneStatus.RETURNING

    result = dynamics.update(flying_drone, 1.0)

    assert result.distance_m == 5.0


@pytest.mark.parametrize("delta_time", [0.0, -1.0, float("nan"), float("inf")])
def test_invalid_delta_time_rejected(
    dynamics: DroneDynamics,
    flying_drone: DroneState,
    delta_time: float,
) -> None:
    with pytest.raises(ValueError):
        dynamics.update(flying_drone, delta_time)


@pytest.mark.parametrize(
    "idle_rate,movement_rate",
    [
        (-0.1, 0.002),
        (0.05, -0.001),
        (float("nan"), 0.002),
        (0.05, float("inf")),
    ],
)
def test_invalid_battery_rates_rejected(
    idle_rate: float,
    movement_rate: float,
) -> None:
    with pytest.raises(ValueError):
        DroneDynamics(
            idle_drain_percent_per_second=idle_rate,
            movement_drain_percent_per_meter=movement_rate,
        )


def test_zero_drain_rates() -> None:
    dynamics = DroneDynamics(
        idle_drain_percent_per_second=0.0,
        movement_drain_percent_per_meter=0.0,
    )

    drone = DroneState(
        drone_id="RESQ-003",
        velocity=Vector3D(x=2, y=0, z=0),
        status=DroneStatus.FLYING,
    )

    dynamics.update(drone, 5.0)

    assert drone.battery_percent == 100.0


def test_landing_drone_consumes_idle_battery_without_moving(
    dynamics: DroneDynamics,
) -> None:
    drone = DroneState(
        drone_id="RESQ-LANDING-001",
        position=Vector3D(x=10, y=20, z=15),
        velocity=Vector3D(x=5, y=5, z=1),
        altitude_m=15,
        battery_percent=50,
        status=DroneStatus.LANDING,
    )

    result = dynamics.update(drone, 2.0)

    assert drone.position == Vector3D(x=10, y=20, z=15)
    assert drone.altitude_m == 15
    assert result.distance_m == 0.0
    assert result.battery_consumed_percent == pytest.approx(0.1)
    assert drone.battery_percent == pytest.approx(49.9)
    assert drone.status == DroneStatus.LANDING


def test_battery_depletion_during_landing_triggers_emergency(
    dynamics: DroneDynamics,
) -> None:
    drone = DroneState(
        drone_id="RESQ-LANDING-002",
        position=Vector3D(x=10, y=20, z=15),
        velocity=Vector3D(),
        altitude_m=15,
        battery_percent=0.001,
        status=DroneStatus.LANDING,
    )

    result = dynamics.update(drone, 1.0)

    assert result.battery_depleted is True
    assert drone.battery_percent == 0.0
    assert drone.status == DroneStatus.EMERGENCY
    assert drone.velocity == Vector3D()
    assert drone.position == Vector3D(x=10, y=20, z=15)
