import pytest

from resq.mission import Mission, MissionManager, MissionStatus
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D


@pytest.fixture
def manager():
    return MissionManager()


@pytest.fixture
def drone():
    return DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=50, y=50, z=30),
        altitude_m=30,
        battery_percent=90,
        status=DroneStatus.READY,
    )


@pytest.fixture
def mission():
    return Mission(
        mission_id="MISSION-001",
        description="Locate stranded people in the flooded area.",
        target=Vector3D(x=100, y=150, z=0),
        priority=1,
    )


def test_register_drone(manager, drone):
    manager.register_drone(drone)

    assert "RESQ-001" in manager.drones


def test_duplicate_drone_rejected(manager, drone):
    manager.register_drone(drone)

    with pytest.raises(ValueError, match="already registered"):
        manager.register_drone(drone)


def test_unregister_drone(manager, drone):
    manager.register_drone(drone)
    manager.unregister_drone(drone.drone_id)

    assert drone.drone_id not in manager.drones


def test_unregister_unknown_drone(manager):
    with pytest.raises(KeyError, match="Drone not found"):
        manager.unregister_drone("UNKNOWN")


def test_create_mission(manager, mission):
    manager.create_mission(mission)

    assert manager.get_mission("MISSION-001").status == MissionStatus.PENDING


def test_duplicate_mission_rejected(manager, mission):
    manager.create_mission(mission)

    with pytest.raises(ValueError, match="already exists"):
        manager.create_mission(mission)


def test_assign_mission(manager, drone, mission):
    manager.register_drone(drone)
    manager.create_mission(mission)

    assigned = manager.assign_mission("MISSION-001", "RESQ-001")

    assert assigned.status == MissionStatus.ASSIGNED
    assert assigned.assigned_drone_id == "RESQ-001"


def test_assign_mission_to_unavailable_drone(manager, mission):
    unavailable = DroneState(
        drone_id="RESQ-002",
        status=DroneStatus.FLYING,
    )
    manager.register_drone(unavailable)
    manager.create_mission(mission)

    with pytest.raises(RuntimeError, match="connected and ready"):
        manager.assign_mission("MISSION-001", "RESQ-002")


def test_one_drone_cannot_have_two_active_missions(manager, drone):
    manager.register_drone(drone)

    first = Mission(
        mission_id="MISSION-001",
        description="First rescue mission.",
        target=Vector3D(x=10, y=10, z=0),
    )
    second = Mission(
        mission_id="MISSION-002",
        description="Second rescue mission.",
        target=Vector3D(x=20, y=20, z=0),
    )

    manager.create_mission(first)
    manager.create_mission(second)
    manager.assign_mission("MISSION-001", "RESQ-001")

    with pytest.raises(RuntimeError, match="already has an active mission"):
        manager.assign_mission("MISSION-002", "RESQ-001")


def test_start_mission(manager, drone, mission):
    manager.register_drone(drone)
    manager.create_mission(mission)
    manager.assign_mission("MISSION-001", "RESQ-001")

    started = manager.start_mission("MISSION-001")

    assert started.status == MissionStatus.IN_PROGRESS
    assert drone.status == DroneStatus.FLYING


def test_complete_mission_releases_drone(manager, drone, mission):
    manager.register_drone(drone)
    manager.create_mission(mission)
    manager.assign_mission("MISSION-001", "RESQ-001")
    manager.start_mission("MISSION-001")

    completed = manager.complete_mission("MISSION-001")

    assert completed.status == MissionStatus.COMPLETED
    assert drone.status == DroneStatus.READY


def test_cancel_assigned_mission(manager, drone, mission):
    manager.register_drone(drone)
    manager.create_mission(mission)
    manager.assign_mission("MISSION-001", "RESQ-001")

    cancelled = manager.cancel_mission("MISSION-001")

    assert cancelled.status == MissionStatus.CANCELLED
    assert cancelled.assigned_drone_id is None
    assert drone.status == DroneStatus.READY


def test_fail_mission_marks_drone_emergency(manager, drone, mission):
    manager.register_drone(drone)
    manager.create_mission(mission)
    manager.assign_mission("MISSION-001", "RESQ-001")
    manager.start_mission("MISSION-001")

    failed = manager.fail_mission("MISSION-001")

    assert failed.status == MissionStatus.FAILED
    assert drone.status == DroneStatus.EMERGENCY


def test_cannot_complete_pending_mission(manager, mission):
    manager.create_mission(mission)

    with pytest.raises(RuntimeError, match="in-progress"):
        manager.complete_mission("MISSION-001")


def test_cannot_start_pending_mission(manager, mission):
    manager.create_mission(mission)

    with pytest.raises(RuntimeError, match="assigned"):
        manager.start_mission("MISSION-001")


def test_cannot_unregister_drone_with_active_mission(manager, drone, mission):
    manager.register_drone(drone)
    manager.create_mission(mission)
    manager.assign_mission("MISSION-001", "RESQ-001")

    with pytest.raises(RuntimeError, match="active mission"):
        manager.unregister_drone("RESQ-001")


def test_disconnected_drone_cannot_receive_mission(manager, mission):
    disconnected = DroneState(
        drone_id="RESQ-003",
        is_connected=False,
    )
    manager.register_drone(disconnected)
    manager.create_mission(mission)

    with pytest.raises(RuntimeError, match="connected and ready"):
        manager.assign_mission("MISSION-001", "RESQ-003")


def test_unknown_mission_rejected(manager):
    with pytest.raises(KeyError, match="Mission not found"):
        manager.get_mission("UNKNOWN")


def test_unknown_drone_rejected(manager):
    with pytest.raises(KeyError, match="Drone not found"):
        manager.get_drone("UNKNOWN")


def test_mission_priority_validation():
    with pytest.raises(ValueError):
        Mission(
            mission_id="MISSION-INVALID",
            description="Invalid priority.",
            target=Vector3D(),
            priority=10,
        )
