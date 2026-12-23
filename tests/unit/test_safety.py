"""Tests for ResQ simulation safety controls."""

import pytest
from pydantic import ValidationError

from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.safety import (
    GeoFence,
    SafetyDecision,
    SafetyManager,
)


@pytest.fixture
def geofence() -> GeoFence:
    return GeoFence(
        min_x=0,
        max_x=100,
        min_y=0,
        max_y=100,
        min_altitude_m=0,
        max_altitude_m=120,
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


@pytest.fixture
def manager(geofence: GeoFence) -> SafetyManager:
    return SafetyManager(geofence=geofence)


def test_valid_drone_is_approved(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager.authorize_mission("MISSION-001")

    result = manager.evaluate(drone, "MISSION-001")

    assert result.decision == SafetyDecision.APPROVED
    assert result.approved is True
    assert result.reasons == []


def test_unauthorized_mission_is_denied(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    result = manager.evaluate(drone, "MISSION-002")

    assert result.decision == SafetyDecision.DENIED
    assert "Mission is not operator-authorized." in result.reasons


def test_authorization_can_be_revoked(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager.authorize_mission("MISSION-001")
    manager.revoke_mission("MISSION-001")

    result = manager.evaluate(drone, "MISSION-001")

    assert result.approved is False


def test_empty_mission_id_rejected(manager: SafetyManager) -> None:
    with pytest.raises(ValueError):
        manager.authorize_mission("   ")


def test_emergency_stop_denies_operation(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager.authorize_mission("MISSION-001")
    manager.activate_emergency_stop()

    result = manager.evaluate(drone, "MISSION-001")

    assert manager.emergency_stopped is True
    assert result.approved is False
    assert "Emergency stop is active." in result.reasons


def test_emergency_stop_blocks_authorization(
    manager: SafetyManager,
) -> None:
    manager.activate_emergency_stop()

    with pytest.raises(RuntimeError):
        manager.authorize_mission("MISSION-001")


def test_reset_emergency_stop_does_not_authorize_mission(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager.activate_emergency_stop()
    manager.reset_emergency_stop()

    result = manager.evaluate(drone, "MISSION-001")

    assert manager.emergency_stopped is False
    assert result.approved is False
    assert "Mission is not operator-authorized." in result.reasons


def test_geofence_rejects_outside_drone(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager.authorize_mission("MISSION-001")
    drone.position = Vector3D(x=150, y=50, z=30)

    result = manager.evaluate(drone, "MISSION-001")

    assert result.approved is False
    assert "Drone is outside the permitted geofence." in result.reasons


def test_low_battery_denies_operation(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager.authorize_mission("MISSION-001")
    drone.battery_percent = 10

    result = manager.evaluate(drone, "MISSION-001")

    assert result.approved is False
    assert "Battery is below the minimum operating threshold." in result.reasons


def test_disconnected_drone_is_denied(
    manager: SafetyManager,
    drone: DroneState,
) -> None:
    manager.authorize_mission("MISSION-001")
    drone.is_connected = False

    result = manager.evaluate(drone, "MISSION-001")

    assert result.approved is False
    assert "Drone is disconnected." in result.reasons


@pytest.mark.parametrize(
    "status",
    [DroneStatus.EMERGENCY, DroneStatus.OFFLINE, DroneStatus.LANDED],
)
def test_restricted_drone_status_is_denied(
    manager: SafetyManager,
    drone: DroneState,
    status: DroneStatus,
) -> None:
    manager.authorize_mission("MISSION-001")
    drone.status = status

    result = manager.evaluate(drone, "MISSION-001")

    assert result.approved is False


def test_invalid_geofence_dimensions() -> None:
    with pytest.raises(ValueError):
        GeoFence(
            min_x=100,
            max_x=0,
            min_y=0,
            max_y=100,
        )


def test_invalid_minimum_battery(geofence: GeoFence) -> None:
    with pytest.raises(ValueError):
        SafetyManager(
            geofence=geofence,
            minimum_battery_percent=110,
        )


def test_optional_operator_authorization(
    geofence: GeoFence,
    drone: DroneState,
) -> None:
    manager = SafetyManager(
        geofence=geofence,
        require_operator_authorization=False,
    )

    result = manager.evaluate(drone, "MISSION-UNREGISTERED")

    assert result.approved is True


def test_geofence_is_immutable(geofence: GeoFence) -> None:
    with pytest.raises(ValidationError):
        geofence.max_x = 200
