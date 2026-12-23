"""Backend GCS foundation and safety-oriented API tests."""

import time

from fastapi.testclient import TestClient

from resq.api.main import create_app
from resq.mission.manager import MissionManager
from resq.navigation.controller import WaypointNavigator
from resq.navigation.planner import AStarPlanner
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.engine import SimulationEngine
from resq.simulation.environment.models import DisasterEnvironment
from resq.simulation.safety import GeoFence, SafetyManager


def build_engine():
    environment = DisasterEnvironment(width=100, height=100)
    safety = SafetyManager(
        geofence=GeoFence(
            min_x=0,
            max_x=100,
            min_y=0,
            max_y=100,
            min_altitude_m=0,
            max_altitude_m=120,
        )
    )
    manager = MissionManager(
        planner=AStarPlanner(environment),
        safety_manager=safety,
    )
    engine = SimulationEngine(
        environment=environment,
        safety_manager=safety,
        mission_manager=manager,
        navigator=WaypointNavigator(),
    )
    engine.register_drone(
        DroneState(
            drone_id="RESQ-001",
            position=Vector3D(x=10, y=10, z=20),
            altitude_m=20,
            battery_percent=90,
            status=DroneStatus.READY,
        )
    )
    return engine


def bootstrap_operator(
    client,
    operator_id="admin",
    password="long-development-password",
):
    client.app.state.gcs.bootstrap_operator(operator_id, password)


def test_health_and_system_endpoints() -> None:
    client = TestClient(create_app(build_engine()))
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/health/ready").status_code == 200
    info = client.get("/api/v1/system/info")
    assert info.status_code == 200
    assert info.json()["registered_drones"] == 1


def test_fleet_and_drone_endpoints() -> None:
    client = TestClient(create_app(build_engine()))
    drones = client.get("/api/v1/drones")
    assert drones.status_code == 200
    assert drones.json()["count"] == 1
    assert client.get("/api/v1/drones/RESQ-001").status_code == 200
    assert client.get("/api/v1/drones/UNKNOWN").status_code == 404
    assert client.get("/api/v1/fleet").json()["total_drones"] == 1


def test_drone_speed_includes_wind_ground_track() -> None:
    engine = build_engine()
    drone = engine.drones["RESQ-001"]
    drone.status = DroneStatus.FLYING
    drone.velocity = Vector3D(x=3, y=0, z=0)
    engine.environment.weather.wind_speed_mps = 4
    engine.environment.weather.wind_direction_deg = 270
    client = TestClient(create_app(engine))

    response = client.get("/api/v1/drones")

    assert response.status_code == 200
    assert response.json()["items"][0]["speed_mps"] == 7


def test_auth_bootstrap_login_logout_and_audit() -> None:
    client = TestClient(create_app(build_engine()))
    bootstrap_operator(client)
    assert client.post("/api/v1/operators/bootstrap").status_code == 404
    login = client.post(
        "/api/v1/operators/login",
        json={"operator_id": "admin", "password": "long-development-password"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    logout = client.post(
        "/api/v1/operators/logout",
        headers={"X-Operator-Token": token},
    )
    assert logout.status_code == 200


def test_operator_accounts_persist_in_sqlite(tmp_path) -> None:
    database_path = tmp_path / "operators.sqlite3"
    password = "secure-development-passphrase"

    first_app = create_app(build_engine(), database_path=database_path)
    first_app.state.gcs.bootstrap_operator("OP001", password)

    second_client = TestClient(create_app(build_engine(), database_path=database_path))
    login = second_client.post(
        "/api/v1/operators/login",
        json={"operator_id": "OP001", "password": password},
    )

    assert login.status_code == 200
    assert first_app.state.gcs.operators["OP001"]["password_hash"] != password


def test_simulation_mission_creation_requires_confirmation_but_not_login() -> None:
    client = TestClient(create_app(build_engine()))
    payload = {
        "mission_id": "MISSION-1",
        "description": "Inspect the designated area",
        "target_x": 20,
        "target_y": 10,
        "target_z": 20,
        "confirm": False,
    }
    response = client.post("/api/v1/missions", json=payload)
    assert response.status_code == 422
    payload["confirm"] = True
    created = client.post("/api/v1/missions", json=payload)
    assert created.status_code == 200
    assert created.json()["mission_id"] == "MISSION-1"
    assert client.app.state.gcs.audit[-1]["operator_id"] == "anonymous"


def test_target_operation_flies_to_target_and_lands() -> None:
    engine = build_engine()
    engine.environment.weather.wind_speed_mps = 4
    engine.environment.weather.wind_direction_deg = 270
    client = TestClient(create_app(engine))
    engine.start()

    response = client.post(
        "/api/v1/drones/RESQ-001/target-operation",
        json={
            "target_x": 12,
            "target_y": 10,
            "target_altitude_m": 20,
            "confirm": True,
        },
    )

    assert response.status_code == 200
    operation = response.json()
    assert operation["status"] == "in_progress"
    assert operation["land_on_completion"] is True
    assert operation["target"] == {"x": 12.0, "y": 10.0, "z": 20.0}

    engine.advance(150)

    drone = engine.drones["RESQ-001"]
    assert drone.status == DroneStatus.LANDED
    assert drone.position.x == 12
    assert drone.position.y == 10
    assert drone.altitude_m == 0
    assert engine.mission_manager.get_mission(operation["mission_id"]).status.value == "completed"


def test_target_operation_lands_at_rooftop_altitude() -> None:
    engine = build_engine()
    client = TestClient(create_app(engine))
    engine.start()

    response = client.post(
        "/api/v1/drones/RESQ-001/target-operation",
        json={
            "target_x": 12,
            "target_y": 10,
            "target_altitude_m": 20,
            "landing_altitude_m": 8,
            "confirm": True,
        },
    )

    assert response.status_code == 200
    operation = response.json()
    assert operation["target"]["z"] == 20
    assert operation["landing_altitude_m"] == 8

    engine.advance(150)

    drone = engine.drones["RESQ-001"]
    assert drone.status == DroneStatus.LANDED
    assert drone.altitude_m == 8
    assert drone.position.z == 8


def test_landed_drone_can_take_off_again() -> None:
    engine = build_engine()
    drone = engine.drones["RESQ-001"]
    drone.status = DroneStatus.LANDED
    drone.altitude_m = 0
    drone.position = Vector3D(x=10, y=10, z=0)
    client = TestClient(create_app(engine))
    engine.start()

    response = client.post(
        "/api/v1/drones/RESQ-001/target-operation",
        json={
            "target_x": 12,
            "target_y": 10,
            "target_altitude_m": 2,
            "confirm": True,
        },
    )

    assert response.status_code == 200
    engine.advance(40)

    assert drone.status == DroneStatus.LANDED
    assert drone.position.x == 12
    assert drone.position.y == 10
    assert drone.altitude_m == 0


def test_confirmed_drone_reset_recovers_emergency_state_at_home_without_recharging() -> None:
    engine = build_engine()
    drone = engine.drones["RESQ-001"]
    drone.status = DroneStatus.EMERGENCY
    drone.position = Vector3D(x=100.2, y=66, z=7.6)
    drone.altitude_m = 7.6
    drone.battery_percent = 80
    client = TestClient(create_app(engine))

    unconfirmed = client.post("/api/v1/drones/RESQ-001/reset")
    assert unconfirmed.status_code == 422

    response = client.post("/api/v1/drones/RESQ-001/reset?confirm=true")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["position"] == {
        "x": 10.0,
        "y": 10.0,
        "z": 20.0,
        "gps_available": False,
    }
    assert drone.battery_percent == 80
    assert client.app.state.gcs.audit[-1]["action"] == "drone.reset"


def test_target_operation_requires_confirmation_and_stays_inside_flight_boundary() -> None:
    engine = build_engine()
    client = TestClient(create_app(engine))
    engine.start()
    path = "/api/v1/drones/RESQ-001/target-operation"
    payload = {
        "target_x": 12,
        "target_y": 10,
        "target_altitude_m": 20,
        "confirm": False,
    }

    unconfirmed = client.post(path, json=payload)
    assert unconfirmed.status_code == 422

    payload["confirm"] = True
    payload["landing_altitude_m"] = 19
    insufficient_clearance = client.post(path, json=payload)
    assert insufficient_clearance.status_code == 422
    assert "at least 2 m above" in insufficient_clearance.json()["detail"]

    payload["target_x"] = 101
    outside_geofence = client.post(path, json=payload)
    assert outside_geofence.status_code == 422
    assert client.get("/api/v1/missions").json()["count"] == 0


def test_target_operation_is_not_available_in_hardware_mode() -> None:
    client = TestClient(create_app(operating_mode="hardware"))

    response = client.post(
        "/api/v1/drones/RESQ-001/target-operation",
        json={
            "target_x": 12,
            "target_y": 10,
            "target_altitude_m": 20,
            "confirm": True,
        },
    )

    assert response.status_code == 409


def test_alert_acknowledgement_is_audited() -> None:
    client = TestClient(create_app(build_engine()))
    bootstrap_operator(client)
    login = client.post(
        "/api/v1/operators/login",
        json={"operator_id": "admin", "password": "long-development-password"},
    )
    token = login.json()["access_token"]
    from datetime import UTC, datetime

    created = client.post(
        "/api/v1/alerts",
        json={
            "alert_id": "ALERT-1",
            "category": "drone_emergency",
            "severity": "critical",
            "source": "simulation",
            "drone_id": "RESQ-001",
            "timestamp": datetime.now(UTC).isoformat(),
            "description": "Drone entered emergency state.",
        },
        headers={"X-Operator-Token": token},
    )
    assert created.status_code == 200
    ack = client.post(
        "/api/v1/alerts/ALERT-1/acknowledge",
        headers={"X-Operator-Token": token},
    )
    assert ack.status_code == 200
    assert ack.json()["acknowledged"] is True


def test_simulation_controls_work_without_operator_authentication() -> None:
    with TestClient(create_app(build_engine())) as client:
        started = client.post("/api/v1/simulation/start?confirm=true")
        assert started.status_code == 200
        paused = client.post("/api/v1/simulation/pause")
        assert paused.status_code == 200
        assert paused.json()["simulation_status"] == "paused"

        resumed = client.post("/api/v1/simulation/start?confirm=true")
        assert resumed.status_code == 200
        advanced = client.post("/api/v1/simulation/advance?steps=2")
        assert advanced.status_code == 200
        assert advanced.json()["tick_count"] >= 2
        assert client.app.state.gcs.audit[-1]["operator_id"] == "anonymous"


def test_running_simulation_advances_without_manual_advance_requests() -> None:
    with TestClient(create_app(build_engine())) as client:
        started = client.post("/api/v1/simulation/start?confirm=true")
        assert started.status_code == 200
        time.sleep(0.35)
        status = client.get("/api/v1/simulation/status")

    assert status.json()["tick_count"] >= 2


def test_operations_websocket_heartbeat() -> None:
    client = TestClient(create_app(build_engine()))
    with client.websocket_connect("/ws/operations") as websocket:
        websocket.send_text("ping")
        response = websocket.receive_json()
        assert response["event_type"] == "pong"


def test_simulation_status_and_explicitly_confirmed_start() -> None:
    client = TestClient(create_app(build_engine()))
    status = client.get("/api/v1/simulation/status")
    assert status.status_code == 200
    assert status.json()["simulation_status"] == "initialized"

    unconfirmed = client.post("/api/v1/simulation/start")
    assert unconfirmed.status_code == 422

    anonymous_start = client.post("/api/v1/simulation/start?confirm=true")
    assert anonymous_start.status_code == 200
    assert anonymous_start.json()["simulation_status"] == "running"
    assert client.app.state.gcs.audit[-1]["operator_id"] == "anonymous"

    bootstrap_operator(client)
    login = client.post(
        "/api/v1/operators/login",
        json={"operator_id": "admin", "password": "long-development-password"},
    )
    token = login.json()["access_token"]

    denied = client.post(
        "/api/v1/simulation/start",
        headers={"X-Operator-Token": token},
    )
    assert denied.status_code == 422

    started = client.post(
        "/api/v1/simulation/start?confirm=true",
        headers={"X-Operator-Token": token},
    )
    assert started.status_code == 200
    assert started.json()["simulation_status"] == "running"


def test_weather_can_be_changed_without_authentication_in_simulation_mode() -> None:
    client = TestClient(create_app())
    weather = {
        "condition": "storm",
        "wind_speed_mps": 12,
        "wind_direction_deg": 270,
        "visibility_m": 1000,
        "rainfall_mm_per_hour": 40,
    }

    updated = client.put("/api/v1/simulation/weather", json=weather)

    assert updated.status_code == 200
    assert updated.json()["condition"] == "storm"
    assert client.app.state.gcs.audit[-1]["operator_id"] == "anonymous"
    assert client.get("/api/v1/simulation/status").json()["weather"]["condition"] == "storm"


def test_hardware_simulation_start_still_requires_authentication() -> None:
    client = TestClient(create_app(operating_mode="hardware"))
    response = client.post("/api/v1/simulation/start?confirm=true")

    assert response.status_code == 401
    assert (
        client.put(
            "/api/v1/simulation/weather",
            json={
                "condition": "clear",
                "wind_speed_mps": 0,
                "wind_direction_deg": 0,
                "visibility_m": 10000,
                "rainfall_mm_per_hour": 0,
            },
        ).status_code
        == 401
    )


def test_hardware_operations_still_require_authentication() -> None:
    client = TestClient(create_app(operating_mode="hardware"))

    assert client.post("/api/v1/simulation/pause").status_code == 401
    assert client.post("/api/v1/simulation/advance").status_code == 401
    assert (
        client.post(
            "/api/v1/drones/register",
            json={"drone_id": "RESQ-001"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/missions",
            json={"mission_id": "MISSION-1", "description": "Test", "target_x": 1, "target_y": 1, "confirm": True},
        ).status_code
        == 401
    )


def test_simulation_incident_actions_do_not_require_authentication() -> None:
    client = TestClient(create_app(build_engine()))

    client.app.state.gcs.incidents.create_incident(
        __import__(
            "resq.rescue.enums",
            fromlist=["IncidentType"],
        ).IncidentType.POSSIBLE_SURVIVOR,
        incident_id="INC-TEST",
        confidence=0.8,
    )

    verified = client.post("/api/v1/incidents/INC-TEST/verify")
    assert verified.status_code == 200
    assert verified.json()["status"] == "confirmed"
    assert client.app.state.gcs.audit[-1]["operator_id"] == "anonymous"


def test_simulation_camera_stream_configuration_does_not_require_authentication() -> None:
    client = TestClient(create_app(build_engine()))

    unavailable = client.get("/api/v1/camera/RESQ-001/status")
    assert unavailable.status_code == 200
    assert unavailable.json()["available"] is False

    configured = client.post(
        "/api/v1/camera/RESQ-001/configure",
        json={
            "stream_url": "https://camera.example.invalid/live",
            "source_type": "mjpeg",
        },
    )
    assert configured.status_code == 200
    assert configured.json()["available"] is True
    assert client.app.state.gcs.audit[-1]["operator_id"] == "anonymous"

    status = client.get("/api/v1/camera/RESQ-001/status")
    assert status.json()["stream_url"] == "https://camera.example.invalid/live"

    rejected = client.post(
        "/api/v1/camera/RESQ-001/configure",
        json={
            "stream_url": "rtsp://camera.example.invalid/live",
            "source_type": "mjpeg",
        },
    )
    assert rejected.status_code == 422


def test_default_demo_drone_registration_does_not_require_authentication() -> None:
    client = TestClient(create_app())

    drones = client.get("/api/v1/drones")
    assert drones.status_code == 200
    assert drones.json()["count"] == 1
    assert drones.json()["items"][0]["drone_id"] == "RESQ-DEMO-001"

    registered = client.post(
        "/api/v1/drones/register",
        json={
            "drone_id": "RESQ-DEMO-002",
            "x": 54,
            "y": -48,
            "z": 20,
            "battery_percent": 95,
        },
    )
    assert registered.status_code == 200
    assert registered.json()["drone_id"] == "RESQ-DEMO-002"
    assert registered.json()["battery_percent"] == 95
