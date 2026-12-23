"""Integration tests for autonomous mission execution and safety."""

import pytest

from resq.mission.manager import MissionManager
from resq.mission.models import Mission, MissionStatus
from resq.monitoring.recovery import RecoveryEventType
from resq.navigation.controller import WaypointNavigator
from resq.navigation.planner import AStarPlanner
from resq.simulation.drones.dynamics import DroneDynamics
from resq.simulation.drones.return_home import ReturnHomeController
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.engine import SimulationEngine
from resq.simulation.environment.models import DisasterEnvironment
from resq.simulation.safety import GeoFence, SafetyManager


@pytest.fixture
def environment() -> DisasterEnvironment:
    return DisasterEnvironment(width=100, height=100)


@pytest.fixture
def safety_manager() -> SafetyManager:
    return SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )


@pytest.fixture
def drone() -> DroneState:
    return DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.READY,
    )


@pytest.fixture
def mission() -> Mission:
    return Mission(
        mission_id="MISSION-001",
        description="Reach the designated rescue location.",
        target=Vector3D(x=20, y=10, z=20),
        priority=1,
    )


@pytest.fixture
def mission_manager(
    environment: DisasterEnvironment,
    mission: Mission,
) -> MissionManager:
    manager = MissionManager(planner=AStarPlanner(environment))
    manager.create_mission(mission)
    return manager


@pytest.fixture
def autonomous_engine(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    mission_manager: MissionManager,
) -> SimulationEngine:
    return SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        tick_rate_hz=10,
        max_drones=5,
        mission_manager=mission_manager,
        navigator=WaypointNavigator(
            speed_mps=5.0,
            waypoint_tolerance_m=0.25,
        ),
    )


def test_autonomous_engine_requires_both_components(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
) -> None:
    with pytest.raises(ValueError, match="configured together"):
        SimulationEngine(
            environment=environment,
            safety_manager=safety_manager,
            mission_manager=MissionManager(),
        )

    with pytest.raises(ValueError, match="configured together"):
        SimulationEngine(
            environment=environment,
            safety_manager=safety_manager,
            navigator=WaypointNavigator(),
        )


def test_engine_registers_same_drone_with_mission_manager(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    drone: DroneState,
) -> None:
    autonomous_engine.register_drone(drone)

    assert autonomous_engine.drones[drone.drone_id] is drone
    assert mission_manager.get_drone(drone.drone_id) is drone


def test_engine_connects_safety_manager_to_mission_manager(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    safety_manager: SafetyManager,
) -> None:
    assert mission_manager.safety_manager is safety_manager


def test_autonomous_mission_moves_drone_and_completes(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    autonomous_engine.register_drone(drone)
    mission_manager.assign_mission("MISSION-001", drone.drone_id)
    safety_manager.authorize_mission("MISSION-001")
    mission_manager.start_mission("MISSION-001")

    autonomous_engine.start()
    autonomous_engine.advance(50)

    completed = mission_manager.get_mission("MISSION-001")

    assert completed.status == MissionStatus.COMPLETED
    assert drone.status == DroneStatus.READY
    assert drone.position.x == pytest.approx(20.0, abs=1.0)
    assert drone.position.y == pytest.approx(10.0, abs=1.0)

def test_mission_completion_records_return_home_event(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager = MissionManager(planner=AStarPlanner(environment))

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        mission_manager=manager,
        navigator=WaypointNavigator(
            speed_mps=5.0,
            waypoint_tolerance_m=0.25,
        ),
        return_home_controller=ReturnHomeController(
            planner=AStarPlanner(environment)
        ),
    )

    mission = Mission(
        mission_id="MISSION-RTH-EVENT",
        description="Test mission-completion return event.",
        target=Vector3D(x=20, y=10, z=20),
        priority=1,
    )

    manager.create_mission(mission)
    engine.register_drone(drone)
    manager.assign_mission(mission.mission_id, drone.drone_id)

    safety_manager.authorize_mission(mission.mission_id)
    manager.start_mission(mission.mission_id)

    engine.start()

    events = ()
    for _ in range(50):
        engine.advance()
        events = engine.recovery_recorder.get_events(
            drone_id=drone.drone_id,
            event_type=RecoveryEventType.RETURN_HOME_STARTED,
        )
        if events:
            break

    assert manager.get_mission(mission.mission_id).status == MissionStatus.COMPLETED
    assert len(events) == 1
    assert events[0].metadata["mission_id"] == mission.mission_id

    assert events[0].simulation_time == engine.clock.simulation_time
    assert events[0].drone_id == drone.drone_id
    assert events[0].event_type == RecoveryEventType.RETURN_HOME_STARTED


def test_autonomous_navigation_updates_drone_position(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    autonomous_engine.register_drone(drone)
    mission_manager.assign_mission("MISSION-001", drone.drone_id)
    safety_manager.authorize_mission("MISSION-001")
    mission_manager.start_mission("MISSION-001")

    initial_position = drone.position

    autonomous_engine.start()
    autonomous_engine.advance(5)

    assert drone.position.x > initial_position.x
    assert drone.position.y == pytest.approx(initial_position.y)
    assert drone.status == DroneStatus.FLYING


def test_multiple_drones_execute_independent_missions(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
) -> None:
    manager = MissionManager(planner=AStarPlanner(environment))

    first_mission = Mission(
        mission_id="MISSION-001",
        description="Reach eastern rescue location.",
        target=Vector3D(x=20, y=10, z=20),
        priority=1,
    )
    second_mission = Mission(
        mission_id="MISSION-002",
        description="Reach northern rescue location.",
        target=Vector3D(x=10, y=20, z=20),
        priority=2,
    )

    manager.create_mission(first_mission)
    manager.create_mission(second_mission)

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        tick_rate_hz=10,
        max_drones=5,
        mission_manager=manager,
        navigator=WaypointNavigator(
            speed_mps=5.0,
            waypoint_tolerance_m=0.25,
        ),
    )

    first_drone = DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.READY,
    )
    second_drone = DroneState(
        drone_id="RESQ-002",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.READY,
    )

    engine.register_drone(first_drone)
    engine.register_drone(second_drone)

    manager.assign_mission("MISSION-001", first_drone.drone_id)
    manager.assign_mission("MISSION-002", second_drone.drone_id)

    safety_manager.authorize_mission("MISSION-001")
    safety_manager.authorize_mission("MISSION-002")

    manager.start_mission("MISSION-001")
    manager.start_mission("MISSION-002")

    engine.start()
    engine.advance(50)

    assert manager.get_mission("MISSION-001").status == MissionStatus.COMPLETED
    assert manager.get_mission("MISSION-002").status == MissionStatus.COMPLETED

    assert first_drone.status == DroneStatus.READY
    assert second_drone.status == DroneStatus.READY

    assert first_drone.position.x == pytest.approx(20.0, abs=1.0)
    assert second_drone.position.y == pytest.approx(20.0, abs=1.0)


def test_unauthorized_mission_cannot_start(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    drone: DroneState,
) -> None:
    autonomous_engine.register_drone(drone)
    mission_manager.assign_mission("MISSION-001", drone.drone_id)

    with pytest.raises(RuntimeError, match="not operator-authorized"):
        mission_manager.start_mission("MISSION-001")

    assert mission_manager.get_mission("MISSION-001").status == MissionStatus.ASSIGNED
    assert drone.status == DroneStatus.READY


def test_authorized_mission_can_start(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    autonomous_engine.register_drone(drone)
    mission_manager.assign_mission("MISSION-001", drone.drone_id)
    safety_manager.authorize_mission("MISSION-001")

    started = mission_manager.start_mission("MISSION-001")

    assert started.status == MissionStatus.IN_PROGRESS
    assert drone.status == DroneStatus.FLYING


def test_low_battery_prevents_mission_start(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    drone.battery_percent = 10

    autonomous_engine.register_drone(drone)
    mission_manager.assign_mission("MISSION-001", drone.drone_id)
    safety_manager.authorize_mission("MISSION-001")

    with pytest.raises(RuntimeError, match="Battery is below"):
        mission_manager.start_mission("MISSION-001")

    assert mission_manager.get_mission("MISSION-001").status == MissionStatus.ASSIGNED
    assert drone.status == DroneStatus.READY



def test_disconnected_drone_cannot_start_mission(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    autonomous_engine.register_drone(drone)
    mission_manager.assign_mission("MISSION-001", drone.drone_id)
    safety_manager.authorize_mission("MISSION-001")

    # Disconnect only after successful mission assignment.
    drone.is_connected = False

    with pytest.raises(RuntimeError, match="not ready"):
        mission_manager.start_mission("MISSION-001")


def test_emergency_stop_prevents_mission_start(
    autonomous_engine: SimulationEngine,
    mission_manager: MissionManager,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    autonomous_engine.register_drone(drone)
    mission_manager.assign_mission("MISSION-001", drone.drone_id)
    safety_manager.authorize_mission("MISSION-001")
    safety_manager.activate_emergency_stop()

    with pytest.raises(RuntimeError, match="Emergency stop is active"):
        mission_manager.start_mission("MISSION-001")

    assert drone.status == DroneStatus.READY
    assert mission_manager.get_mission("MISSION-001").status == MissionStatus.ASSIGNED


def test_geofence_violation_fails_active_mission(
    environment: DisasterEnvironment,
    drone: DroneState,
) -> None:
    safety_manager = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=10,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )

    mission = Mission(
        mission_id="MISSION-BOUNDARY",
        description="Reach outside the operating boundary.",
        target=Vector3D(x=20, y=10, z=20),
        priority=1,
    )

    manager = MissionManager(planner=AStarPlanner(environment))
    manager.create_mission(mission)

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        mission_manager=manager,
        navigator=WaypointNavigator(
            speed_mps=5.0,
            waypoint_tolerance_m=0.25,
        ),
    )

    drone.position = Vector3D(x=9.8, y=10, z=20)
    engine.register_drone(drone)

    manager.assign_mission(mission.mission_id, drone.drone_id)
    safety_manager.authorize_mission(mission.mission_id)
    manager.start_mission(mission.mission_id)

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.velocity == Vector3D()
    assert manager.get_mission(mission.mission_id).status == MissionStatus.FAILED



def test_battery_depletion_fails_active_mission(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
) -> None:
    mission = Mission(
        mission_id="MISSION-BATTERY",
        description="Test battery depletion during flight.",
        target=Vector3D(x=20, y=10, z=20),
        priority=1,
    )

    # Allow the mission to start with a low but valid battery level.
    safety_manager.minimum_battery_percent = 0.0

    manager = MissionManager(planner=AStarPlanner(environment))
    manager.create_mission(mission)

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        mission_manager=manager,
        navigator=WaypointNavigator(
            speed_mps=5.0,
            waypoint_tolerance_m=0.25,
        ),
        dynamics=DroneDynamics(
            idle_drain_percent_per_second=10.0,
            movement_drain_percent_per_meter=0.0,
        ),
    )

    drone = DroneState(
        drone_id="RESQ-BATTERY",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=1.0,
        status=DroneStatus.READY,
    )

    engine.register_drone(drone)
    manager.assign_mission(mission.mission_id, drone.drone_id)
    safety_manager.authorize_mission(mission.mission_id)

    manager.start_mission(mission.mission_id)
    engine.start()
    engine.advance(1)

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.battery_percent == 0.0
    assert manager.get_mission(mission.mission_id).status == MissionStatus.FAILED

def test_low_battery_triggers_return_home(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    drone.battery_percent = 25.0

    manager = MissionManager(planner=AStarPlanner(environment))
    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        mission_manager=manager,
        navigator=WaypointNavigator(speed_mps=5.0),
        return_home_controller=ReturnHomeController(
            planner=AStarPlanner(environment)
        ),
    )

    engine.register_drone(drone)

    mission = Mission(
        mission_id="MISSION-LOW-001",
        description="Low battery return test.",
        target=Vector3D(x=30, y=10, z=20),
        priority=1,
    )
    manager.create_mission(mission)
    manager.assign_mission(mission.mission_id, drone.drone_id)

    safety_manager.authorize_mission(mission.mission_id)
    manager.start_mission(mission.mission_id)

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.LANDING
    assert mission.status == MissionStatus.CANCELLED

    events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.LOW_BATTERY_RETURN_TRIGGERED,
    )

    assert len(events) == 1
    assert events[0].metadata["battery_percent"] == 25.0


def test_battery_above_threshold_does_not_trigger_rth(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    drone.battery_percent = 30.0

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=ReturnHomeController(
            planner=AStarPlanner(environment)
        ),
    )
    engine.register_drone(drone)

    drone.status = DroneStatus.FLYING
    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.FLYING


def test_low_battery_without_rth_controller_does_not_trigger_return(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    drone.battery_percent = 20.0
    drone.status = DroneStatus.FLYING

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
    )
    engine.register_drone(drone)

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.FLYING


@pytest.mark.parametrize("threshold", [-1.0, 101.0, float("nan"), float("inf")])
def test_engine_rejects_invalid_rth_battery_threshold(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    threshold: float,
) -> None:
    with pytest.raises(ValueError, match="RTH battery threshold"):
        SimulationEngine(
            environment=environment,
            safety_manager=safety_manager,
            rth_battery_threshold_percent=threshold,
        )


def test_low_battery_return_preserves_drone_connection(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    drone.battery_percent = 20.0
    drone.status = DroneStatus.FLYING

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=ReturnHomeController(
            planner=AStarPlanner(environment)
        ),
    )
    engine.register_drone(drone)

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.LANDING
    assert drone.is_connected

@pytest.mark.parametrize(
    "previous_status",
    [
        DroneStatus.FLYING,
        DroneStatus.RETURNING,
        DroneStatus.LANDING,
    ],
)
def test_communication_loss_records_recovery_event(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    drone: DroneState,
    previous_status: DroneStatus,
) -> None:
    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=ReturnHomeController(
            planner=AStarPlanner(environment)
        ),
    )

    drone.status = previous_status
    engine.register_drone(drone)
    drone.is_connected = False

    engine.start()
    engine.advance()

    events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.COMMUNICATION_LOST,
    )

    assert drone.status == DroneStatus.EMERGENCY
    assert len(events) == 1
    assert events[0].metadata["previous_status"] == previous_status.value
    assert events[0].simulation_time == engine.clock.simulation_time
    assert events[0].drone_id == drone.drone_id
    assert events[0].event_type == RecoveryEventType.COMMUNICATION_LOST


def test_communication_loss_does_not_record_duplicate_events(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
    drone: DroneState,
) -> None:
    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
    )

    drone.status = DroneStatus.FLYING
    engine.register_drone(drone)
    drone.is_connected = False

    engine.start()
    engine.advance(3)

    events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.COMMUNICATION_LOST,
    )

    assert len(events) == 1

def test_unreachable_home_triggers_emergency_and_fails_active_mission(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
) -> None:
    manager = MissionManager(planner=AStarPlanner(environment))

    drone = DroneState(
        drone_id="RESQ-UNREACHABLE",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=20.0,
        status=DroneStatus.READY,
    )

    mission = Mission(
        mission_id="MISSION-UNREACHABLE",
        description="Test unreachable home recovery.",
        target=Vector3D(x=30, y=10, z=20),
        priority=1,
    )
    manager.create_mission(mission)

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        mission_manager=manager,
        navigator=WaypointNavigator(),
        return_home_controller=ReturnHomeController(
            planner=AStarPlanner(
                DisasterEnvironment(width=5, height=5)
            )
        ),
    )

    engine.register_drone(drone)
    manager.assign_mission(mission.mission_id, drone.drone_id)

    safety_manager.authorize_mission(mission.mission_id)
    manager.start_mission(mission.mission_id)

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.velocity == Vector3D()
    assert mission.status == MissionStatus.FAILED
    landing_started_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.LANDING_STARTED,
    )

    landing_completed_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.LANDING_COMPLETED,
    )

    return_started_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.RETURN_HOME_STARTED,
    )

    assert landing_started_events == ()
    assert landing_completed_events == ()
    assert return_started_events == ()

    failed_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.RECOVERY_FAILED,
    )

    assert len(failed_events) == 1
    assert failed_events[0].metadata["reason"] == "unreachable_home"
    assert failed_events[0].metadata["battery_percent"] == 20.0

    failed_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.RECOVERY_FAILED,
    )

    assert len(failed_events) == 1
    assert failed_events[0].metadata["reason"] == "unreachable_home"
    assert failed_events[0].metadata["battery_percent"] == 20.0
