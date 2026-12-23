"""Unit and integration tests for autonomous drone landing."""

import pytest

from resq.monitoring.recovery import RecoveryEventType
from resq.navigation.planner import AStarPlanner
from resq.simulation.drones.home import HomePosition
from resq.simulation.drones.landing import LandingController
from resq.simulation.drones.return_home import ReturnHomeController
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.engine import SimulationEngine
from resq.simulation.environment.models import DisasterEnvironment
from resq.simulation.safety import GeoFence, SafetyManager


@pytest.fixture
def drone() -> DroneState:
    return DroneState(
        drone_id="RESQ-LAND-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.RETURNING,
    )


@pytest.fixture
def home(drone: DroneState) -> HomePosition:
    return HomePosition.capture(drone)


@pytest.fixture
def landing_controller() -> LandingController:
    return LandingController(
        descent_rate_mps=2.0,
        landing_tolerance_m=0.5,
    )


def test_landing_starts_when_drone_reaches_home(
    drone: DroneState,
    home: HomePosition,
    landing_controller: LandingController,
) -> None:
    landing_controller.start_landing(drone, home)

    assert drone.status == DroneStatus.LANDING
    assert drone.velocity == Vector3D()


def test_landing_rejects_drone_away_from_home(
    drone: DroneState,
    home: HomePosition,
    landing_controller: LandingController,
) -> None:
    drone.position = Vector3D(x=20, y=10, z=20)

    with pytest.raises(RuntimeError, match="has not reached"):
        landing_controller.start_landing(drone, home)

    assert drone.status == DroneStatus.RETURNING


def test_landing_rejects_disconnected_drone(
    drone: DroneState,
    home: HomePosition,
    landing_controller: LandingController,
) -> None:
    drone.is_connected = False

    with pytest.raises(RuntimeError, match="disconnected"):
        landing_controller.start_landing(drone, home)


def test_landing_rejects_wrong_drone_home(
    drone: DroneState,
    landing_controller: LandingController,
) -> None:
    home = HomePosition(
        drone_id="RESQ-OTHER",
        position=Vector3D(x=10, y=10, z=20),
    )

    with pytest.raises(ValueError, match="does not belong"):
        landing_controller.start_landing(drone, home)


def test_landing_descent_is_gradual(
    drone: DroneState,
    home: HomePosition,
    landing_controller: LandingController,
) -> None:
    landing_controller.start_landing(drone, home)

    completed = landing_controller.update(drone, 1.0)

    assert completed is False
    assert drone.status == DroneStatus.LANDING
    assert drone.altitude_m == pytest.approx(18.0)
    assert drone.position.z == pytest.approx(18.0)
    assert drone.velocity == Vector3D()


def test_landing_completes_at_ground_level(
    drone: DroneState,
    home: HomePosition,
    landing_controller: LandingController,
) -> None:
    landing_controller.start_landing(drone, home)

    completed = landing_controller.update(drone, 20.0)

    assert completed is True
    assert drone.status == DroneStatus.LANDED
    assert drone.altitude_m == 0.0
    assert drone.position.z == 0.0
    assert drone.velocity == Vector3D()


def test_target_landing_stops_at_rooftop_height(
    drone: DroneState,
    landing_controller: LandingController,
) -> None:
    drone.status = DroneStatus.FLYING
    target = Vector3D(x=10, y=10, z=30)
    landing_controller.start_landing_at_position(
        drone,
        target,
        landing_altitude_m=12,
    )

    assert landing_controller.update(drone, 3.0) is False
    assert drone.altitude_m == pytest.approx(14.0)

    assert landing_controller.update(drone, 3.0) is True
    assert drone.status == DroneStatus.LANDED
    assert drone.altitude_m == pytest.approx(12.0)
    assert drone.position.z == pytest.approx(12.0)


def test_target_landing_rejects_drone_below_rooftop(
    drone: DroneState,
    landing_controller: LandingController,
) -> None:
    drone.status = DroneStatus.FLYING

    with pytest.raises(RuntimeError, match="below the target landing surface"):
        landing_controller.start_landing_at_position(
            drone,
            Vector3D(x=10, y=10, z=30),
            landing_altitude_m=25,
        )


@pytest.mark.parametrize("delta_time", [0.0, -1.0, float("nan"), float("inf")])
def test_landing_rejects_invalid_delta_time(
    drone: DroneState,
    home: HomePosition,
    landing_controller: LandingController,
    delta_time: float,
) -> None:
    landing_controller.start_landing(drone, home)

    with pytest.raises(ValueError, match="delta_time"):
        landing_controller.update(drone, delta_time)


@pytest.mark.parametrize(
    ("descent_rate", "tolerance"),
    [
        (0.0, 0.5),
        (-1.0, 0.5),
        (float("nan"), 0.5),
        (2.0, -0.1),
        (2.0, float("inf")),
    ],
)
def test_landing_controller_rejects_invalid_configuration(
    descent_rate: float,
    tolerance: float,
) -> None:
    with pytest.raises(ValueError):
        LandingController(
            descent_rate_mps=descent_rate,
            landing_tolerance_m=tolerance,
        )


def test_engine_completes_return_home_and_landing() -> None:
    environment = DisasterEnvironment(width=100, height=100)
    safety_manager = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )

    drone = DroneState(
        drone_id="RESQ-RECOVERY-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.READY,
    )

    return_controller = ReturnHomeController(
        planner=AStarPlanner(environment),
    )

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=return_controller,
        landing_controller=LandingController(descent_rate_mps=2.0),
    )

    engine.register_drone(drone)

    home = engine.get_home_position(drone.drone_id)
    drone.position = Vector3D(x=20, y=10, z=20)

    path = return_controller.start_return(drone, home)
    assert path.is_success
    assert drone.status == DroneStatus.RETURNING

    # Simulate the drone reaching its home waypoint.
    drone.position = Vector3D(x=10, y=10, z=20)

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.LANDING
    assert drone.altitude_m == pytest.approx(19.8)

    landing_started_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.LANDING_STARTED,
    )

    assert len(landing_started_events) == 1

    engine.advance(99)

    assert drone.status == DroneStatus.LANDED
    assert drone.altitude_m == 0.0
    assert drone.velocity == Vector3D()
    assert return_controller.active_returns == {}

    landing_completed_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.LANDING_COMPLETED,
    )

    assert len(landing_completed_events) == 1

    # Additional ticks must not generate duplicate landing events.
    engine.advance(5)

    landing_started_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.LANDING_STARTED,
    )

    landing_completed_events = engine.recovery_recorder.get_events(
        drone_id=drone.drone_id,
        event_type=RecoveryEventType.LANDING_COMPLETED,
    )

    assert len(landing_started_events) == 1
    assert len(landing_completed_events) == 1
    assert drone.status == DroneStatus.LANDED
    
def test_engine_stops_returning_drone_after_communication_loss() -> None:
    environment = DisasterEnvironment(width=100, height=100)
    safety_manager = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )

    drone = DroneState(
        drone_id="RESQ-LOST-RETURN-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.READY,
    )

    return_controller = ReturnHomeController(
        planner=AStarPlanner(environment),
    )

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=return_controller,
    )

    engine.register_drone(drone)
    home = engine.get_home_position(drone.drone_id)

    drone.position = Vector3D(x=20, y=10, z=20)
    path = return_controller.start_return(drone, home)

    assert path.is_success
    assert drone.status == DroneStatus.RETURNING

    drone.is_connected = False

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.velocity == Vector3D()
    assert return_controller.active_returns == {}


def test_engine_stops_landing_drone_after_communication_loss() -> None:
    environment = DisasterEnvironment(width=100, height=100)
    safety_manager = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )

    drone = DroneState(
        drone_id="RESQ-LOST-LANDING-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.READY,
    )

    return_controller = ReturnHomeController(
        planner=AStarPlanner(environment),
    )
    landing_controller = LandingController(descent_rate_mps=2.0)

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=return_controller,
        landing_controller=landing_controller,
    )

    engine.register_drone(drone)
    home = engine.get_home_position(drone.drone_id)

    drone.position = Vector3D(x=20, y=10, z=20)
    path = return_controller.start_return(drone, home)

    assert path.is_success

    # Simulate arrival at home and begin landing.
    drone.position = Vector3D(x=10, y=10, z=20)
    landing_controller.start_landing(drone, home)

    assert drone.status == DroneStatus.LANDING

    drone.is_connected = False

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.altitude_m == pytest.approx(20.0)
    assert drone.velocity == Vector3D()
    assert return_controller.active_returns == {}

def test_engine_clears_return_route_after_battery_depletion() -> None:
    environment = DisasterEnvironment(width=100, height=100)
    safety_manager = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )

    drone = DroneState(
        drone_id="RESQ-LOW-BATTERY-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=0.001,
        status=DroneStatus.READY,
    )

    return_controller = ReturnHomeController(
        planner=AStarPlanner(environment),
    )

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=return_controller,
    )

    engine.register_drone(drone)
    home = engine.get_home_position(drone.drone_id)

    drone.position = Vector3D(x=20, y=10, z=20)
    path = return_controller.start_return(drone, home)

    assert path.is_success
    assert drone.status == DroneStatus.RETURNING

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.battery_percent == 0.0
    assert drone.velocity == Vector3D()
    assert return_controller.active_returns == {}
def test_engine_stops_landing_after_battery_depletion() -> None:
    environment = DisasterEnvironment(width=100, height=100)
    safety_manager = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )

    drone = DroneState(
        drone_id="RESQ-LANDING-BATTERY-001",
        position=Vector3D(x=10, y=10, z=20),
        altitude_m=20,
        battery_percent=0.001,
        status=DroneStatus.READY,
    )

    return_controller = ReturnHomeController(
        planner=AStarPlanner(environment),
    )
    landing_controller = LandingController(
        descent_rate_mps=2.0,
    )

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        return_home_controller=return_controller,
        landing_controller=landing_controller,
    )

    engine.register_drone(drone)
    home = engine.get_home_position(drone.drone_id)

    # Establish an active return route.
    drone.position = Vector3D(x=20, y=10, z=20)
    path = return_controller.start_return(drone, home)

    assert path.is_success
    assert drone.status == DroneStatus.RETURNING

    # Simulate arrival at home and begin landing.
    drone.position = Vector3D(x=10, y=10, z=20)
    landing_controller.start_landing(drone, home)

    assert drone.status == DroneStatus.LANDING
    assert return_controller.active_returns

    engine.start()
    engine.advance()

    # Battery depletion must interrupt the landing operation.
    assert drone.status == DroneStatus.EMERGENCY
    assert drone.battery_percent == 0.0
    assert drone.velocity == Vector3D()

    # The landing controller descends before battery depletion is detected.
    assert drone.altitude_m == pytest.approx(19.8)

    # Emergency handling must clear the active return route.
    assert return_controller.active_returns == {}

    # Further simulation ticks must not continue the descent.
    emergency_position = drone.position

    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.position == emergency_position
    assert drone.altitude_m == pytest.approx(19.8)

def test_engine_enforces_geofence_during_landing() -> None:
    environment = DisasterEnvironment(width=100, height=100)
    safety_manager = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )

    drone = DroneState(
        drone_id="RESQ-LANDING-GEOFENCE-001",
        position=Vector3D(x=101, y=50, z=20),
        altitude_m=20,
        battery_percent=90,
        status=DroneStatus.LANDING,
    )

    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        landing_controller=LandingController(descent_rate_mps=2.0),
    )

    engine.register_drone(drone)

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.position.x == 101
    assert drone.altitude_m == pytest.approx(19.8)
    assert drone.velocity == Vector3D()

    # Emergency state must prevent further descent.
    emergency_position = drone.position

    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.position == emergency_position
