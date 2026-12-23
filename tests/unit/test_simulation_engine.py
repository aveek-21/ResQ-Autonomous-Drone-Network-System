"""Tests for the ResQ simulation engine."""

import pytest

from resq.monitoring.recovery import RecoveryEvent, RecoveryEventType
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.engine import SimulationEngine, SimulationStatus
from resq.simulation.environment.models import DisasterEnvironment, WeatherState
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
def engine(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
) -> SimulationEngine:
    return SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        tick_rate_hz=10,
        max_drones=5,
    )


@pytest.fixture
def drone() -> DroneState:
    return DroneState(
        drone_id="RESQ-001",
        position=Vector3D(x=50, y=50, z=30),
        altitude_m=30,
        battery_percent=90,
        status=DroneStatus.READY,
    )


def test_initial_engine_state(engine: SimulationEngine) -> None:
    assert engine.status == SimulationStatus.INITIALIZED
    assert engine.clock.tick_count == 0
    assert engine.drones == {}


def test_register_drone(
    engine: SimulationEngine,
    drone: DroneState,
) -> None:
    engine.register_drone(drone)

    assert "RESQ-001" in engine.drones
    assert len(engine.drones) == 1


def test_duplicate_drone_rejected(
    engine: SimulationEngine,
    drone: DroneState,
) -> None:
    engine.register_drone(drone)

    with pytest.raises(ValueError):
        engine.register_drone(drone)


def test_maximum_drone_limit(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
) -> None:
    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety_manager,
        max_drones=1,
    )

    engine.register_drone(DroneState(drone_id="RESQ-001"))

    with pytest.raises(ValueError):
        engine.register_drone(DroneState(drone_id="RESQ-002"))


def test_unregister_drone(
    engine: SimulationEngine,
    drone: DroneState,
) -> None:
    engine.register_drone(drone)
    engine.unregister_drone("RESQ-001")

    assert engine.drones == {}


def test_unregister_unknown_drone(engine: SimulationEngine) -> None:
    with pytest.raises(KeyError):
        engine.unregister_drone("UNKNOWN")


def test_start_simulation(engine: SimulationEngine) -> None:
    engine.start()

    assert engine.status == SimulationStatus.RUNNING
    assert engine.clock.is_paused is False


def test_pause_simulation(engine: SimulationEngine) -> None:
    engine.start()
    engine.pause()

    assert engine.status == SimulationStatus.PAUSED
    assert engine.clock.is_paused is True


def test_pause_non_running_simulation(engine: SimulationEngine) -> None:
    with pytest.raises(RuntimeError):
        engine.pause()


def test_advance_simulation(
    engine: SimulationEngine,
) -> None:
    engine.start()

    snapshot = engine.advance(5)

    assert snapshot.tick_count == 5
    assert snapshot.simulation_time == 0.5
    assert snapshot.status == SimulationStatus.RUNNING


def test_weather_wind_affects_drone_ground_track(
    engine: SimulationEngine,
    environment: DisasterEnvironment,
    drone: DroneState,
) -> None:
    drone.status = DroneStatus.FLYING
    environment.weather = WeatherState(
        wind_speed_mps=4.0,
        wind_direction_deg=270.0,
    )
    engine.register_drone(drone)
    engine.start()

    engine.advance()

    assert drone.position.x == pytest.approx(50.4)
    assert drone.position.y == pytest.approx(50.0)


def test_advance_requires_running_state(
    engine: SimulationEngine,
) -> None:
    with pytest.raises(RuntimeError):
        engine.advance()


def test_stop_simulation(engine: SimulationEngine) -> None:
    engine.start()
    engine.stop()

    assert engine.status == SimulationStatus.STOPPED
    assert engine.clock.is_paused is True


def test_stopped_simulation_cannot_restart(
    engine: SimulationEngine,
) -> None:
    engine.start()
    engine.stop()

    with pytest.raises(RuntimeError):
        engine.start()


def test_stopped_simulation_cannot_register_drone(
    engine: SimulationEngine,
) -> None:
    engine.stop()

    with pytest.raises(RuntimeError):
        engine.register_drone(DroneState(drone_id="RESQ-001"))


def test_cannot_unregister_while_running(
    engine: SimulationEngine,
    drone: DroneState,
) -> None:
    engine.register_drone(drone)
    engine.start()

    with pytest.raises(RuntimeError):
        engine.unregister_drone("RESQ-001")


def test_emergency_stop_prevents_start(
    engine: SimulationEngine,
) -> None:
    engine.safety_manager.activate_emergency_stop()

    with pytest.raises(RuntimeError):
        engine.start()


def test_emergency_stop_halts_advancement(
    engine: SimulationEngine,
) -> None:
    engine.start()
    engine.safety_manager.activate_emergency_stop()

    with pytest.raises(RuntimeError):
        engine.advance()

    assert engine.status == SimulationStatus.PAUSED
    assert engine.clock.is_paused is True


def test_evaluate_registered_drone(
    engine: SimulationEngine,
    drone: DroneState,
) -> None:
    engine.register_drone(drone)
    engine.safety_manager.authorize_mission("MISSION-001")

    result = engine.evaluate_drone("RESQ-001", "MISSION-001")

    assert result.approved is True


def test_evaluate_unknown_drone(
    engine: SimulationEngine,
) -> None:
    with pytest.raises(KeyError):
        engine.evaluate_drone("UNKNOWN", "MISSION-001")


def test_snapshot_counts_active_drones(
    engine: SimulationEngine,
) -> None:
    engine.register_drone(
        DroneState(drone_id="RESQ-001", status=DroneStatus.READY)
    )
    engine.register_drone(
        DroneState(drone_id="RESQ-002", status=DroneStatus.FLYING)
    )
    engine.register_drone(
        DroneState(drone_id="RESQ-003", status=DroneStatus.IDLE)
    )

    snapshot = engine.snapshot()

    assert snapshot.drone_count == 3
    assert snapshot.active_drone_count == 2


def test_invalid_maximum_drones(
    environment: DisasterEnvironment,
    safety_manager: SafetyManager,
) -> None:
    with pytest.raises(ValueError):
        SimulationEngine(
            environment=environment,
            safety_manager=safety_manager,
            max_drones=0,
        )

def test_engine_updates_drone_movement(
    engine: SimulationEngine,
) -> None:
    drone = DroneState(
        drone_id="RESQ-010",
        position=Vector3D(x=10, y=10, z=20),
        velocity=Vector3D(x=5, y=0, z=0),
        altitude_m=20,
        status=DroneStatus.FLYING,
    )

    engine.register_drone(drone)
    engine.start()
    engine.advance(10)

    assert drone.position.x == pytest.approx(15.0)
    assert drone.position.y == pytest.approx(10.0)
    assert engine.clock.tick_count == 10


def test_engine_updates_battery_automatically(
    engine: SimulationEngine,
) -> None:
    drone = DroneState(
        drone_id="RESQ-011",
        position=Vector3D(x=10, y=10, z=20),
        velocity=Vector3D(x=5, y=0, z=0),
        altitude_m=20,
        battery_percent=100,
        status=DroneStatus.FLYING,
    )

    engine.register_drone(drone)
    engine.start()
    engine.advance(10)

    assert drone.battery_percent < 100.0


def test_engine_enforces_geofence_after_movement(
    engine: SimulationEngine,
) -> None:
    drone = DroneState(
        drone_id="RESQ-012",
        position=Vector3D(x=99, y=50, z=20),
        velocity=Vector3D(x=20, y=0, z=0),
        altitude_m=20,
        status=DroneStatus.FLYING,
    )

    engine.register_drone(drone)
    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.velocity == Vector3D()


def test_engine_updates_multiple_drones(
    engine: SimulationEngine,
) -> None:
    drone_one = DroneState(
        drone_id="RESQ-013",
        position=Vector3D(x=10, y=10, z=20),
        velocity=Vector3D(x=5, y=0, z=0),
        altitude_m=20,
        status=DroneStatus.FLYING,
    )

    drone_two = DroneState(
        drone_id="RESQ-014",
        position=Vector3D(x=20, y=20, z=30),
        velocity=Vector3D(x=0, y=5, z=0),
        altitude_m=30,
        status=DroneStatus.FLYING,
    )

    engine.register_drone(drone_one)
    engine.register_drone(drone_two)

    engine.start()
    engine.advance(10)

    assert drone_one.position.x == pytest.approx(15.0)
    assert drone_two.position.y == pytest.approx(25.0)


def test_engine_does_not_move_ready_drone(
    engine: SimulationEngine,
) -> None:
    drone = DroneState(
        drone_id="RESQ-015",
        position=Vector3D(x=10, y=10, z=20),
        velocity=Vector3D(x=5, y=0, z=0),
        altitude_m=20,
        status=DroneStatus.READY,
    )

    engine.register_drone(drone)
    engine.start()
    engine.advance(10)

    assert drone.position.x == 10.0

def test_engine_generates_sensor_telemetry_after_tick(engine, drone):
    engine.register_drone(drone)
    engine.start()

    engine.advance()

    telemetry = engine.get_telemetry(drone.drone_id)

    assert telemetry.drone_id == drone.drone_id
    assert telemetry.simulation_time == pytest.approx(0.1)
    assert telemetry.gps.status.value == "operational"
    assert telemetry.imu.status.value == "operational"
    assert telemetry.battery.battery_percent == pytest.approx(
        drone.battery_percent
    )


def test_engine_updates_telemetry_on_each_tick(engine, drone):
    engine.register_drone(drone)
    engine.start()

    engine.advance()
    first_reading = engine.get_telemetry(drone.drone_id)

    engine.advance()
    second_reading = engine.get_telemetry(drone.drone_id)

    assert second_reading.simulation_time > first_reading.simulation_time
    assert second_reading.battery.battery_percent <= (
        first_reading.battery.battery_percent
    )


def test_engine_returns_fleet_telemetry(engine, drone):
    second_drone = DroneState(drone_id="RESQ-02")

    engine.register_drone(drone)
    engine.register_drone(second_drone)
    engine.start()

    engine.advance()

    telemetry = engine.get_all_telemetry()

    assert set(telemetry) == {"RESQ-001", "RESQ-02"}


def test_engine_telemetry_is_unavailable_before_first_tick(engine, drone):
    engine.register_drone(drone)

    with pytest.raises(RuntimeError, match="No telemetry available"):
        engine.get_telemetry(drone.drone_id)


def test_engine_rejects_telemetry_for_unknown_drone(engine):
    with pytest.raises(KeyError, match="Drone not found"):
        engine.get_telemetry("UNKNOWN-DRONE")


def test_unregister_drone_removes_telemetry(engine, drone):
    engine.register_drone(drone)
    engine.start()
    engine.advance()
    engine.pause()

    engine.unregister_drone(drone.drone_id)

    assert drone.drone_id not in engine.get_all_telemetry()


def test_engine_telemetry_property_returns_copy(engine, drone):
    engine.register_drone(drone)
    engine.start()
    engine.advance()

    telemetry_copy = engine.telemetry
    telemetry_copy.clear()

    assert drone.drone_id in engine.telemetry


def test_engine_stops_flying_drone_after_communication_loss(
    engine: SimulationEngine,
) -> None:
    drone = DroneState(
        drone_id="RESQ-DISCONNECTED-001",
        position=Vector3D(x=20, y=20, z=30),
        velocity=Vector3D(x=5, y=0, z=0),
        altitude_m=30,
        battery_percent=90,
        status=DroneStatus.FLYING,
    )

    engine.register_drone(drone)

    drone.is_connected = False

    engine.start()
    engine.advance()

    assert drone.status == DroneStatus.EMERGENCY
    assert drone.velocity == Vector3D()
    assert drone.position == Vector3D(x=20, y=20, z=30)

    engine.advance()

    assert drone.position == Vector3D(x=20, y=20, z=30)
    assert drone.status == DroneStatus.EMERGENCY

def test_engine_and_analyzer_share_recovery_recorder(
    engine: SimulationEngine,
) -> None:
    assert engine.recovery_analyzer.recorder is engine.recovery_recorder


def test_engine_returns_recovery_statistics(
    engine: SimulationEngine,
) -> None:
    engine.recovery_recorder.record(
        RecoveryEvent(
            event_id="REC-001",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.LANDING_COMPLETED,
            simulation_time=10.0,
            message="Landing completed successfully.",
        )
    )

    statistics = engine.get_recovery_statistics()

    assert statistics.total_events == 1
    assert statistics.successful_landings == 1
    assert statistics.events_by_drone["RESQ-001"] == 1


def test_engine_returns_drone_recovery_history(
    engine: SimulationEngine,
) -> None:
    event = RecoveryEvent(
        event_id="REC-002",
        drone_id="RESQ-001",
        event_type=RecoveryEventType.COMMUNICATION_LOST,
        simulation_time=5.0,
        message="Communication lost.",
    )
    engine.recovery_recorder.record(event)

    history = engine.get_drone_recovery_history("RESQ-001")

    assert len(history) == 1
    assert history[0].event_id == "REC-002"


def test_engine_returns_drone_recovery_diagnostics(
    engine: SimulationEngine,
) -> None:
    engine.recovery_recorder.record(
        RecoveryEvent(
            event_id="REC-003",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.RECOVERY_FAILED,
            simulation_time=8.0,
            message="Recovery failed.",
        )
    )

    diagnostics = engine.get_drone_recovery_diagnostics("RESQ-001")

    assert diagnostics.drone_id == "RESQ-001"
    assert diagnostics.total_events == 1
    assert diagnostics.failed_recoveries == 1
    assert diagnostics.has_unresolved_issue is True


def test_engine_returns_empty_history_for_unknown_drone(
    engine: SimulationEngine,
) -> None:
    assert engine.get_drone_recovery_history("UNKNOWN") == ()


def test_engine_returns_empty_diagnostics_for_unknown_drone(
    engine: SimulationEngine,
) -> None:
    diagnostics = engine.get_drone_recovery_diagnostics("UNKNOWN")

    assert diagnostics.drone_id == "UNKNOWN"
    assert diagnostics.total_events == 0
    assert diagnostics.has_unresolved_issue is False