"""Focused unit coverage for the Part 17 fleet coordination package."""

from types import SimpleNamespace

import pytest

from resq.fleet import (
    CollisionAvoidance,
    CoordinatedSearchPlanner,
    FleetHealthMonitor,
    FleetManager,
    GreedyTaskAllocator,
    OperationalZone,
    ZoneManager,
)
from resq.mission.models import Mission
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D


def drone(
    drone_id: str, x: float = 0.0, status: DroneStatus = DroneStatus.READY
) -> DroneState:
    return DroneState(
        drone_id=drone_id,
        position=Vector3D(x=x, y=0, z=20),
        altitude_m=20,
        battery_percent=90,
        status=status,
    )


def test_fleet_register_snapshot_and_duplicate() -> None:
    fleet = FleetManager()
    fleet.register_drone(drone("A"))

    assert fleet.get_drone("A").drone_id == "A"
    assert fleet.get_fleet_snapshot().total_drones == 1
    with pytest.raises(ValueError, match="already registered"):
        fleet.register_drone(drone("A"))


def test_fleet_unregister_unknown_and_get_all() -> None:
    fleet = FleetManager()
    fleet.register_drone(drone("A"))
    fleet.register_drone(drone("B"))

    fleet.unregister_drone("A")
    assert set(fleet.get_all_drones()) == {"B"}
    with pytest.raises(KeyError, match="not found"):
        fleet.get_drone("A")


def test_health_assessments() -> None:
    monitor = FleetHealthMonitor()
    healthy = monitor.assess(
        drone("A"),
        SimpleNamespace(simulation_time=0.0),
        current_simulation_time=0.0,
    )
    low = monitor.assess(
        drone("B", status=DroneStatus.READY).model_copy(update={"battery_percent": 10})
    )
    disconnected = monitor.assess(drone("C").model_copy(update={"is_connected": False}))
    emergency = monitor.assess(drone("D", status=DroneStatus.EMERGENCY))

    assert healthy.healthy
    assert low.low_battery
    assert disconnected.disconnected
    assert emergency.emergency


def test_greedy_allocator_prefers_closest_drone() -> None:
    fleet = FleetManager()
    fleet.register_drone(drone("FAR", x=100))
    fleet.register_drone(drone("NEAR", x=5))
    mission = Mission(
        mission_id="M1",
        description="Search",
        target=Vector3D(x=10, y=0, z=20),
    )

    result = GreedyTaskAllocator().allocate(fleet, [mission])

    assert result.assignments[0].drone_id == "NEAR"
    assert result.unassigned_missions == ()


def test_allocator_respects_battery_and_duplicate_assignments() -> None:
    fleet = FleetManager()
    fleet.register_drone(drone("LOW").model_copy(update={"battery_percent": 20}))
    mission = Mission(
        mission_id="M1",
        description="Search",
        target=Vector3D(x=10, y=0, z=20),
    )

    result = GreedyTaskAllocator().allocate(fleet, [mission])
    assert result.unassigned_missions == ("M1",)

    mission.assigned_drone_id = "LOW"
    assert GreedyTaskAllocator().allocate(fleet, [mission]).assignments == ()


@pytest.mark.parametrize(
    ("first_position", "second_position", "expected_conflict"),
    [
        (Vector3D(x=0, y=0, z=20), Vector3D(x=50, y=0, z=20), False),
        (Vector3D(x=0, y=0, z=20), Vector3D(x=5, y=0, z=20), True),
        (Vector3D(x=0, y=0, z=20), Vector3D(x=5, y=0, z=30), False),
        (Vector3D(x=0, y=0, z=20), Vector3D(x=0, y=0, z=20), True),
    ],
)
def test_collision_assessment(
    first_position: Vector3D,
    second_position: Vector3D,
    expected_conflict: bool,
) -> None:
    first = DroneState(drone_id="A", position=first_position, altitude_m=20)
    second = DroneState(drone_id="B", position=second_position, altitude_m=20)
    assessment = CollisionAvoidance().assess_pair(first, second)

    assert (assessment.recommendation.value != "none") is expected_conflict


def test_zone_creation_assignment_and_completion() -> None:
    zones = ZoneManager()
    zone = OperationalZone(
        zone_id="ZONE-A",
        min_x=0,
        max_x=20,
        min_y=0,
        max_y=20,
    )
    zones.create_zone(zone)
    zones.assign_zone("ZONE-A", "A")

    assert zones.get_assignment("ZONE-A") == "A"
    zones.complete_zone("ZONE-A")
    assert zones.get_zone("ZONE-A").status.value == "completed"


def test_zone_rejects_invalid_boundaries() -> None:
    with pytest.raises(ValueError, match="Invalid rectangular"):
        OperationalZone(
            zone_id="BAD",
            min_x=20,
            max_x=10,
            min_y=0,
            max_y=10,
        )


def test_coordinated_search_grid_partition_and_completion() -> None:
    region = OperationalZone(
        zone_id="REGION",
        min_x=0,
        max_x=100,
        min_y=0,
        max_y=100,
    )
    plan = CoordinatedSearchPlanner().create_grid_plan("SEARCH", region, 2, 2)

    assert len(plan.sections) == 4
    for section in plan.sections:
        plan = CoordinatedSearchPlanner().mark_searched(plan, section.section_id)
    assert plan.complete
