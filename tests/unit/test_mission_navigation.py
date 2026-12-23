"""Tests for mission and navigation integration."""

import pytest

from resq.mission import Mission, MissionManager, MissionStatus
from resq.navigation import AStarPlanner, GridPoint
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.environment.models import (
    DisasterEnvironment,
    EnvironmentCell,
    TerrainType,
)


@pytest.fixture
def environment() -> DisasterEnvironment:
    return DisasterEnvironment(width=200, height=200)


@pytest.fixture
def planner(environment: DisasterEnvironment) -> AStarPlanner:
    return AStarPlanner(environment)


@pytest.fixture
def drone() -> DroneState:
    return DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=50, y=50, z=30),
        altitude_m=30,
        battery_percent=90,
        status=DroneStatus.READY,
    )


@pytest.fixture
def mission() -> Mission:
    return Mission(
        mission_id="MISSION-001",
        description="Locate stranded people.",
        target=Vector3D(x=100, y=150, z=0),
        priority=1,
    )


@pytest.fixture
def manager(
    planner: AStarPlanner,
    drone: DroneState,
    mission: Mission,
) -> MissionManager:
    instance = MissionManager(planner=planner)
    instance.register_drone(drone)
    instance.create_mission(mission)
    return instance


def test_assignment_calculates_and_stores_route(
    manager: MissionManager,
) -> None:
    assigned = manager.assign_mission("MISSION-001", "RESQ-001")

    assert assigned.status == MissionStatus.ASSIGNED
    assert assigned.navigation_path is not None
    assert assigned.navigation_path.is_success
    assert assigned.navigation_path.points[0] == GridPoint(x=50, y=50)
    assert assigned.navigation_path.points[-1] == GridPoint(x=100, y=150)


def test_unreachable_mission_is_not_assigned(
    environment: DisasterEnvironment,
    drone: DroneState,
    mission: Mission,
) -> None:
    environment.cells.extend(
        EnvironmentCell(
            x=75,
            y=y,
            terrain=TerrainType.WATER,
        )
        for y in range(environment.height)
    )

    manager = MissionManager(AStarPlanner(environment))
    manager.register_drone(drone)
    manager.create_mission(mission)

    with pytest.raises(RuntimeError, match="route planning failed"):
        manager.assign_mission("MISSION-001", "RESQ-001")

    assert mission.status == MissionStatus.PENDING
    assert mission.assigned_drone_id is None
    assert mission.navigation_path is None
    assert drone.status == DroneStatus.READY


def test_assignment_without_planner_remains_supported(
    drone: DroneState,
    mission: Mission,
) -> None:
    manager = MissionManager()
    manager.register_drone(drone)
    manager.create_mission(mission)

    assigned = manager.assign_mission("MISSION-001", "RESQ-001")

    assert assigned.status == MissionStatus.ASSIGNED
    assert assigned.navigation_path is None


def test_recalculate_route_for_assigned_mission(
    manager: MissionManager,
    drone: DroneState,
) -> None:
    manager.assign_mission("MISSION-001", "RESQ-001")

    drone.position = Vector3D(x=60, y=60, z=30)

    route = manager.recalculate_route("MISSION-001")

    assert route.is_success
    assert route.points[0] == GridPoint(x=60, y=60)
    assert route.points[-1] == GridPoint(x=100, y=150)
    assert manager.get_mission("MISSION-001").navigation_path == route


def test_recalculate_route_rejects_pending_mission(
    manager: MissionManager,
) -> None:
    with pytest.raises(RuntimeError, match="assigned or active"):
        manager.recalculate_route("MISSION-001")


def test_recalculate_route_rejects_when_planner_missing(
    drone: DroneState,
    mission: Mission,
) -> None:
    manager = MissionManager()
    manager.register_drone(drone)
    manager.create_mission(mission)

    manager.assign_mission("MISSION-001", "RESQ-001")

    with pytest.raises(RuntimeError, match="not configured"):
        manager.recalculate_route("MISSION-001")


def test_cancelling_mission_clears_route(
    manager: MissionManager,
) -> None:
    manager.assign_mission("MISSION-001", "RESQ-001")

    cancelled = manager.cancel_mission("MISSION-001")

    assert cancelled.status == MissionStatus.CANCELLED
    assert cancelled.navigation_path is None
    assert cancelled.assigned_drone_id is None


def test_route_is_preserved_when_mission_starts(
    manager: MissionManager,
) -> None:
    manager.assign_mission("MISSION-001", "RESQ-001")
    original_route = manager.get_mission("MISSION-001").navigation_path

    started = manager.start_mission("MISSION-001")

    assert started.status == MissionStatus.IN_PROGRESS
    assert started.navigation_path == original_route
