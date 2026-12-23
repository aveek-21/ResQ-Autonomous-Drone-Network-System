import pytest

from resq.navigation import (
    GridPoint,
    NavigationPath,
    NavigationStatus,
    WaypointNavigator,
)
from resq.simulation.drones.state import (
    DroneState,
    DroneStatus,
    Vector3D,
)


@pytest.fixture
def drone():
    return DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=0, y=0, z=30),
        velocity=Vector3D(x=0, y=0, z=0),
        altitude_m=30,
        battery_percent=90,
        status=DroneStatus.READY,
        is_connected=True,
    )


@pytest.fixture
def path():
    return NavigationPath(
        status=NavigationStatus.SUCCESS,
        points=(
            GridPoint(x=0, y=0),
            GridPoint(x=10, y=0),
            GridPoint(x=10, y=10),
        ),
        total_cost=20.0,
    )


def test_navigator_skips_start_waypoint(drone, path):
    navigator = WaypointNavigator(speed_mps=5.0)

    command = navigator.update(drone, path)

    assert command.waypoint_index == 1
    assert command.target == GridPoint(x=10, y=0)
    assert command.velocity.x == pytest.approx(5.0)
    assert command.velocity.y == pytest.approx(0.0)
    assert not command.path_completed


def test_navigator_calculates_diagonal_velocity(drone):
    path = NavigationPath(
        status=NavigationStatus.SUCCESS,
        points=(GridPoint(x=10, y=10),),
        total_cost=14.14,
    )

    navigator = WaypointNavigator(speed_mps=5.0)
    command = navigator.update(drone, path)

    assert command.velocity.x == pytest.approx(3.5355, abs=0.001)
    assert command.velocity.y == pytest.approx(3.5355, abs=0.001)


def test_navigator_completes_path_when_destination_reached(drone):
    path = NavigationPath(
        status=NavigationStatus.SUCCESS,
        points=(
            GridPoint(x=0, y=0),
            GridPoint(x=10, y=0),
        ),
        total_cost=10.0,
    )

    navigator = WaypointNavigator(waypoint_tolerance_m=1.0)

    command = navigator.update(drone, path)
    assert not command.path_completed

    drone.position = Vector3D(x=10, y=0, z=30)
    command = navigator.update(drone, path)

    assert command.path_completed
    assert command.target is None
    assert command.velocity == Vector3D(x=0, y=0, z=0)


def test_navigator_rejects_unsuccessful_path(drone):
    path = NavigationPath(
        status=NavigationStatus.NO_PATH,
        points=(),
        total_cost=0.0,
        message="No route available.",
    )

    navigator = WaypointNavigator()

    with pytest.raises(ValueError, match="unsuccessful path"):
        navigator.update(drone, path)


def test_navigator_rejects_empty_successful_path(drone):
    path = NavigationPath(
        status=NavigationStatus.SUCCESS,
        points=(),
        total_cost=0.0,
    )

    navigator = WaypointNavigator()

    with pytest.raises(ValueError, match="no waypoints"):
        navigator.update(drone, path)


@pytest.mark.parametrize(
    "speed",
    [0, -1, float("inf"), float("nan")],
)
def test_navigator_rejects_invalid_speed(speed):
    with pytest.raises(ValueError, match="speed_mps"):
        WaypointNavigator(speed_mps=speed)


@pytest.mark.parametrize(
    "tolerance",
    [-1, float("inf"), float("nan")],
)
def test_navigator_rejects_invalid_tolerance(tolerance):
    with pytest.raises(ValueError, match="waypoint_tolerance_m"):
        WaypointNavigator(waypoint_tolerance_m=tolerance)


def test_navigator_keeps_progress_independent_per_drone(drone, path):
    navigator = WaypointNavigator()

    first_command = navigator.update(drone, path)

    second_drone = DroneState(
        drone_id="RESQ-002",
        position=Vector3D(x=10, y=0, z=30),
        velocity=Vector3D(x=0, y=0, z=0),
        altitude_m=30,
        battery_percent=90,
        status=DroneStatus.READY,
        is_connected=True,
    )

    second_command = navigator.update(second_drone, path)

    assert first_command.waypoint_index == 1
    assert second_command.waypoint_index == 0


def test_navigator_resets_progress(drone, path):
    navigator = WaypointNavigator()

    navigator.update(drone, path)

    drone.position = Vector3D(x=10, y=0, z=30)

    navigator.reset(drone.drone_id)

    command = navigator.update(drone, path)

    assert command.waypoint_index == 0


def test_navigator_preserves_altitude(drone, path):
    navigator = WaypointNavigator()

    command = navigator.update(drone, path)

    assert command.velocity.z == 0.0
    assert drone.position.z == 30
