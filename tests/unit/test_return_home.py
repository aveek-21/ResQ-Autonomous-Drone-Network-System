"""Tests for the autonomous Return-to-Home controller."""

import pytest

from resq.navigation.models import NavigationStatus
from resq.navigation.planner import AStarPlanner
from resq.simulation.drones.home import HomePosition
from resq.simulation.drones.return_home import ReturnHomeController
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.environment.models import DisasterEnvironment


@pytest.fixture
def environment() -> DisasterEnvironment:
    return DisasterEnvironment(width=20, height=20)


@pytest.fixture
def controller(
    environment: DisasterEnvironment,
) -> ReturnHomeController:
    return ReturnHomeController(
        planner=AStarPlanner(environment),
    )


@pytest.fixture
def drone() -> DroneState:
    return DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=1, y=1, z=10),
        altitude_m=10,
        battery_percent=80,
        status=DroneStatus.FLYING,
    )


@pytest.fixture
def home() -> HomePosition:
    return HomePosition(
        drone_id="RESQ-001",
        position=Vector3D(x=5, y=1, z=10),
    )


def test_start_return_calculates_route(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    path = controller.start_return(drone, home)

    assert path.is_success
    assert path.points[0].x == 1
    assert path.points[0].y == 1
    assert path.points[-1].x == 5
    assert path.points[-1].y == 1


def test_start_return_changes_drone_status(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    controller.start_return(drone, home)

    assert drone.status == DroneStatus.RETURNING


def test_start_return_stops_previous_velocity(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    drone.velocity = Vector3D(x=5, y=2, z=0)

    controller.start_return(drone, home)

    assert drone.velocity == Vector3D()


def test_start_return_rejects_wrong_home(
    controller: ReturnHomeController,
    drone: DroneState,
) -> None:
    home = HomePosition(
        drone_id="RESQ-002",
        position=Vector3D(x=5, y=5, z=10),
    )

    with pytest.raises(ValueError):
        controller.start_return(drone, home)


def test_start_return_rejects_disconnected_drone(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    drone.is_connected = False

    with pytest.raises(RuntimeError):
        controller.start_return(drone, home)


def test_start_return_rejects_emergency_drone(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    drone.status = DroneStatus.EMERGENCY

    with pytest.raises(RuntimeError):
        controller.start_return(drone, home)


def test_unreachable_home_does_not_change_drone_status(
    environment: DisasterEnvironment,
    drone: DroneState,
) -> None:
    controller = ReturnHomeController(AStarPlanner(environment))
    home = HomePosition(
        drone_id=drone.drone_id,
        position=Vector3D(x=25, y=25, z=10),
    )

    path = controller.start_return(drone, home)

    assert path.status == NavigationStatus.INVALID_GOAL
    assert drone.status == DroneStatus.FLYING
    assert drone.drone_id not in controller.active_returns


def test_update_generates_movement_command(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    controller.start_return(drone, home)

    command = controller.update(drone)

    assert not command.path_completed
    assert command.velocity.x > 0
    assert drone.velocity == command.velocity


def test_update_rejects_drone_without_return_route(
    controller: ReturnHomeController,
    drone: DroneState,
) -> None:
    drone.status = DroneStatus.RETURNING

    with pytest.raises(RuntimeError):
        controller.update(drone)


def test_return_route_can_be_reset(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    controller.start_return(drone, home)

    controller.reset(drone.drone_id)

    assert drone.drone_id not in controller.active_returns


def test_multiple_drones_have_independent_return_routes(
    controller: ReturnHomeController,
    drone: DroneState,
) -> None:
    second_drone = DroneState(
        drone_id="RESQ-002",
        position=Vector3D(x=2, y=2, z=10),
        altitude_m=10,
        status=DroneStatus.READY,
    )

    first_home = HomePosition(
        drone_id="RESQ-001",
        position=Vector3D(x=5, y=1, z=10),
    )
    second_home = HomePosition(
        drone_id="RESQ-002",
        position=Vector3D(x=8, y=8, z=10),
    )

    controller.start_return(drone, first_home)
    controller.start_return(second_drone, second_home)

    assert len(controller.active_returns) == 2
    assert drone.status == DroneStatus.RETURNING
    assert second_drone.status == DroneStatus.RETURNING


def test_update_completes_horizontal_return_route(
    controller: ReturnHomeController,
    drone: DroneState,
    home: HomePosition,
) -> None:
    controller.start_return(drone, home)

    drone.position = Vector3D(x=5, y=1, z=10)

    command = controller.update(drone)

    assert command.path_completed
    assert command.velocity == Vector3D()
    assert drone.status == DroneStatus.RETURNING
