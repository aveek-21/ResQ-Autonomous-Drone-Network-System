# ruff: noqa: B008
"""Versioned HTTP route groups for the ResQ GCS."""

from __future__ import annotations

import asyncio
import math
from collections import deque
from datetime import UTC, datetime
from time import monotonic
from typing import Any
from uuid import uuid4

from fastapi import (
    Depends,
    Header,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
)

from resq.api.dependencies import GCSState, get_gcs
from resq.api.schemas import (
    AlertSchema,
    CameraStreamSchema,
    DroneRegisterSchema,
    DroneSchema,
    DroneTargetOperationSchema,
    LoginResponseSchema,
    LoginSchema,
    MissionCreateSchema,
    PositionSchema,
    TelemetrySchema,
)
from resq.mission.models import Mission, MissionStatus, Vector3D
from resq.rescue.enums import IncidentStatus
from resq.simulation.drones.state import DroneState, DroneStatus
from resq.simulation.engine import SimulationStatus
from resq.simulation.environment.models import WeatherState


def _token(x_operator_token: str | None) -> str:
    if not x_operator_token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return x_operator_token


def _operator(
    state: GCSState,
    x_operator_token: str | None,
    permitted: set[str] | None = None,
) -> dict[str, Any]:
    if x_operator_token is None and state.operating_mode == "simulation":
        return {"operator_id": "anonymous", "role": "administrator"}
    token = _token(x_operator_token)
    if permitted is not None:
        return state.require_role(token, permitted)
    return state.get_operator(token)


def include_routes(app) -> None:
    state = app.state.gcs

    @app.get("/api/v1/health")
    def health(state: GCSState = Depends(get_gcs)):
        connected = state.engine is not None
        return {
            "status": "ready"
            if connected or state.operating_mode == "simulation"
            else "degraded",
            "operating_mode": state.operating_mode,
            "engine_connected": connected,
            "timestamp": datetime.now(UTC),
        }

    @app.get("/api/v1/health/ready")
    def ready(state: GCSState = Depends(get_gcs)):
        if state.operating_mode == "hardware":
            return {"ready": False, "reason": "Hardware adapter is not implemented."}
        return {
            "ready": state.engine is not None,
            "reason": None if state.engine else "Simulation engine not attached.",
        }

    @app.get("/api/v1/system/info")
    def system_info(state: GCSState = Depends(get_gcs)):
        uptime = monotonic() - app.state.start_monotonic
        return {
            "application": "ResQ Ground Control Station",
            "version": "0.1.0",
            "operating_mode": state.operating_mode,
            "uptime_seconds": uptime,
            "engine_connected": state.engine is not None,
            "active_websocket_clients": state.websocket_hub.connection_count,
            "registered_drones": len(state.engine.drones) if state.engine else 0,
        }

    @app.post("/api/v1/operators/login", response_model=LoginResponseSchema)
    def login(payload: LoginSchema, state: GCSState = Depends(get_gcs)):
        token = state.authenticate(payload.operator_id, payload.password)
        if token is None:
            raise HTTPException(status_code=401, detail="Invalid operator credentials.")
        operator = state.operators[payload.operator_id]
        state.record_audit(
            payload.operator_id, "operator.login", payload.operator_id, "success"
        )
        return LoginResponseSchema(
            access_token=token,
            operator_id=payload.operator_id,
            role=operator["role"],
        )

    @app.post("/api/v1/operators/logout")
    def logout(
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        token = _token(x_operator_token)
        operator = state.get_operator(token)
        state.sessions.pop(token, None)
        state.record_audit(
            operator["operator_id"],
            "operator.logout",
            operator["operator_id"],
            "success",
        )
        return {"logged_out": True}

    def drone_schema(drone_id: str, drone, state: GCSState):
        mission_id = None
        if state.engine and state.engine.mission_manager:
            for mission in state.engine.mission_manager.missions.values():
                if mission.assigned_drone_id == drone_id and mission.status in {
                    MissionStatus.ASSIGNED,
                    MissionStatus.IN_PROGRESS,
                }:
                    mission_id = mission.mission_id
                    break
        last_time = None
        if state.engine:
            telemetry = state.engine.get_all_telemetry().get(drone_id)
            if telemetry:
                last_time = telemetry.simulation_time
        velocity = drone.velocity
        if state.engine and drone.status in {
            DroneStatus.FLYING,
            DroneStatus.RETURNING,
            DroneStatus.LANDING,
        }:
            wind = state.engine.wind_velocity
            velocity = Vector3D(
                x=velocity.x + wind.x,
                y=velocity.y + wind.y,
                z=velocity.z,
            )
        speed = math.sqrt(velocity.x**2 + velocity.y**2 + velocity.z**2)
        availability = "offline"
        if drone.is_connected:
            availability = drone.status.value
        return DroneSchema(
            drone_id=drone_id,
            status=drone.status.value,
            availability=availability,
            battery_percent=drone.battery_percent,
            altitude_m=drone.altitude_m,
            speed_mps=speed,
            position=PositionSchema(
                x=drone.position.x,
                y=drone.position.y,
                z=drone.position.z,
                gps_available=False,
            ),
            connected=drone.is_connected,
            current_mission_id=mission_id,
            last_telemetry_time=last_time,
        )

    @app.get("/api/v1/drones")
    def list_drones(
        search: str | None = None,
        status: str | None = None,
        sort_by: str = Query(default="drone_id"),
        state: GCSState = Depends(get_gcs),
    ):
        drones = state.engine.drones if state.engine else {}
        items = []
        for drone_id, drone in drones.items():
            if search and search.lower() not in drone_id.lower():
                continue
            if status and drone.status.value != status:
                continue
            items.append(drone_schema(drone_id, drone, state))
        if sort_by == "battery":
            items.sort(key=lambda item: item.battery_percent)
        else:
            items.sort(key=lambda item: item.drone_id)
        return {"items": items, "count": len(items)}

    @app.get("/api/v1/drones/{drone_id}")
    def get_drone(drone_id: str, state: GCSState = Depends(get_gcs)):
        if not state.engine or drone_id not in state.engine.drones:
            raise KeyError(f"Drone not found: {drone_id}")
        return drone_schema(drone_id, state.engine.drones[drone_id], state)

    @app.post("/api/v1/drones/{drone_id}/reset")
    def reset_drone(
        drone_id: str,
        confirm: bool = False,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        if state.operating_mode != "simulation":
            raise HTTPException(
                status_code=409,
                detail="Drone reset is available in simulation mode only.",
            )
        operator = _operator(
            state,
            x_operator_token,
            {"mission_operator", "administrator"},
        )
        if not confirm:
            raise HTTPException(
                status_code=422,
                detail="Explicit confirmation is required to reset a drone to home.",
            )
        if state.engine is None:
            raise RuntimeError("Simulation engine is not attached.")

        drone = state.engine.reset_drone_to_home(drone_id)
        state.record_audit(
            operator["operator_id"],
            "drone.reset",
            drone_id,
            "success",
            {
                "position": drone.position.model_dump(mode="json"),
                "battery_percent": drone.battery_percent,
            },
        )
        return drone_schema(drone_id, drone, state).model_dump(mode="json")

    @app.post("/api/v1/drones/register")
    def register_drone(
        payload: DroneRegisterSchema,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state,
            x_operator_token,
            {"mission_operator", "administrator", "monitoring_operator"},
        )
        if state.engine is None:
            raise RuntimeError("Simulation engine is not attached.")
        drone = DroneState(
            drone_id=payload.drone_id,
            position=Vector3D(x=payload.x, y=payload.y, z=payload.z),
            altitude_m=payload.z,
            battery_percent=payload.battery_percent,
            status=DroneStatus.READY,
        )
        state.engine.register_drone(drone)
        state.record_audit(
            operator["operator_id"],
            "drone.register",
            payload.drone_id,
            "success",
            {
                "simulation": True,
                "battery_percent": payload.battery_percent,
            },
        )
        return drone_schema(payload.drone_id, drone, state).model_dump(mode="json")

    @app.post("/api/v1/drones/{drone_id}/target-operation")
    def start_drone_target_operation(
        drone_id: str,
        payload: DroneTargetOperationSchema,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        if state.operating_mode != "simulation":
            raise HTTPException(
                status_code=409,
                detail="Target operations are simulation-only; hardware control is not available.",
            )
        operator = _operator(
            state,
            x_operator_token,
            {"mission_operator", "administrator"},
        )
        if not payload.confirm:
            raise HTTPException(
                status_code=422,
                detail="Explicit confirmation is required for a takeoff and landing operation.",
            )
        engine = state.engine
        if engine is None or engine.mission_manager is None:
            raise RuntimeError("Mission manager is not attached.")
        if engine.navigator is None:
            raise RuntimeError("Navigation controller is not attached.")
        if engine.status != SimulationStatus.RUNNING:
            raise HTTPException(
                status_code=409,
                detail="Start the simulation before launching a drone operation.",
            )
        drone = engine.drones.get(drone_id)
        if drone is None:
            raise KeyError(f"Drone not found: {drone_id}")

        geofence = engine.safety_manager.geofence
        if not (
            geofence.min_x <= payload.target_x <= geofence.max_x
            and geofence.min_y <= payload.target_y <= geofence.max_y
            and geofence.min_altitude_m
            <= payload.target_altitude_m
            <= geofence.max_altitude_m
        ):
            raise HTTPException(
                status_code=422,
                detail="Target position is outside the permitted flight boundary.",
            )
        landing_altitude_m = payload.landing_altitude_m or 0.0
        if not (
            geofence.min_altitude_m
            <= landing_altitude_m
            <= geofence.max_altitude_m
        ):
            raise HTTPException(
                status_code=422,
                detail="Landing surface is outside the permitted flight boundary.",
            )
        if (
            payload.landing_altitude_m is not None
            and payload.target_altitude_m < landing_altitude_m + 2.0
        ):
            raise HTTPException(
                status_code=422,
                detail="Approach altitude must be at least 2 m above the landing surface.",
            )
        if not (
            payload.target_x < engine.environment.width
            and payload.target_y < engine.environment.height
        ):
            raise HTTPException(
                status_code=422,
                detail="Target position is outside the navigation map.",
            )

        mission_id = f"FLIGHT-{uuid4().hex[:12].upper()}"
        mission = Mission(
            mission_id=mission_id,
            description=f"Fly {drone_id} to target and land",
            target=Vector3D(
                x=payload.target_x,
                y=payload.target_y,
                z=payload.target_altitude_m,
            ),
            land_on_completion=True,
            landing_altitude_m=landing_altitude_m,
        )
        mission_manager = engine.mission_manager
        mission_manager.create_mission(mission)
        try:
            mission_manager.assign_mission(mission_id, drone_id)
            if mission.navigation_path is None:
                raise RuntimeError("Navigation planner is not configured.")
            engine.safety_manager.authorize_mission(mission_id)
            mission_manager.start_mission(mission_id)
        except (KeyError, RuntimeError, ValueError):
            engine.safety_manager.revoke_mission(mission_id)
            created_mission = mission_manager.get_mission(mission_id)
            if created_mission.status in {
                MissionStatus.PENDING,
                MissionStatus.ASSIGNED,
            }:
                mission_manager.cancel_mission(mission_id)
            raise

        state.record_audit(
            operator["operator_id"],
            "drone.target_operation.start",
            drone_id,
            "success",
            {
                "mission_id": mission_id,
                "target_x": payload.target_x,
                "target_y": payload.target_y,
                "target_altitude_m": payload.target_altitude_m,
                "landing_altitude_m": landing_altitude_m,
                "land_on_completion": True,
            },
        )
        return mission.model_dump(mode="json")

    @app.get("/api/v1/fleet")
    def fleet(state: GCSState = Depends(get_gcs)):
        if state.engine and getattr(state.engine, "fleet_manager", None):
            snapshot = state.engine.fleet_manager.get_fleet_snapshot(
                state.engine.clock.simulation_time
                if hasattr(state.engine, "clock")
                else 0.0
            )
            return snapshot.model_dump(mode="json")
        drones = state.engine.drones if state.engine else {}
        return {
            "total_drones": len(drones),
            "available_drones": sum(
                drone.status.value == "ready" for drone in drones.values()
            ),
            "busy_drones": sum(
                drone.status.value == "flying" for drone in drones.values()
            ),
            "offline_drones": sum(not drone.is_connected for drone in drones.values()),
            "emergency_drones": sum(
                drone.status.value == "emergency" for drone in drones.values()
            ),
            "fleet_status": "empty" if not drones else "ready",
        }

    @app.get("/api/v1/telemetry/latest")
    def latest_telemetry(state: GCSState = Depends(get_gcs)):
        if not state.engine:
            return {"items": [], "count": 0}
        items = []
        for drone_id, telemetry in state.engine.get_all_telemetry().items():
            drone = state.engine.drones.get(drone_id)
            items.append(
                {
                    "drone_id": drone_id,
                    "simulation_time": telemetry.simulation_time,
                    "battery_percent": telemetry.battery.battery_percent,
                    "altitude_m": telemetry.altitude.altitude_m,
                    "gps": {
                        "latitude": telemetry.gps.latitude,
                        "longitude": telemetry.gps.longitude,
                    },
                    "status": drone.status.value if drone else "offline",
                }
            )
        return {"items": items, "count": len(items)}

    @app.get("/api/v1/telemetry/fleet")
    def fleet_telemetry(state: GCSState = Depends(get_gcs)):
        return latest_telemetry(state)

    @app.get("/api/v1/drones/{drone_id}/telemetry")
    def drone_telemetry(drone_id: str, state: GCSState = Depends(get_gcs)):
        if not state.engine:
            raise KeyError(f"No telemetry available for drone: {drone_id}")
        try:
            return state.engine.get_telemetry(drone_id).model_dump(mode="json")
        except RuntimeError as exc:
            raise KeyError(str(exc)) from exc

    @app.get("/api/v1/drones/{drone_id}/telemetry/history")
    def telemetry_history(
        drone_id: str,
        limit: int = Query(default=100, ge=1, le=1000),
        state: GCSState = Depends(get_gcs),
    ):
        history = list(state.telemetry_history.get(drone_id, ()))
        return {"items": history[-limit:], "count": len(history[-limit:])}

    @app.post("/api/v1/telemetry")
    def ingest_telemetry(
        payload: TelemetrySchema,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        _operator(
            state,
            x_operator_token,
            {"mission_operator", "administrator", "monitoring_operator"},
        )
        history = state.telemetry_history.setdefault(
            payload.drone_id, deque(maxlen=1000)
        )
        history.append(payload.model_dump(mode="json"))
        asyncio.create_task(
            state.websocket_hub.broadcast(
                "telemetry.updated",
                {
                    "entity_id": payload.drone_id,
                    "telemetry": payload.model_dump(mode="json"),
                },
                source=payload.drone_id,
            )
        )
        return {"accepted": True, "drone_id": payload.drone_id}

    @app.get("/api/v1/camera/status")
    def camera_status(state: GCSState = Depends(get_gcs)):
        return {
            "streams": state.camera_streams,
            "count": len(state.camera_streams),
        }

    @app.get("/api/v1/camera/{drone_id}/status")
    def drone_camera_status(
        drone_id: str,
        state: GCSState = Depends(get_gcs),
    ):
        stream = state.camera_streams.get(drone_id)
        if stream is None:
            return {
                "drone_id": drone_id,
                "available": False,
                "stream_url": None,
                "source_type": None,
                "message": "No camera stream configured.",
            }
        return {
            "drone_id": drone_id,
            "available": True,
            **stream,
        }

    @app.post("/api/v1/camera/{drone_id}/configure")
    def configure_camera_stream(
        drone_id: str,
        payload: CameraStreamSchema,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state,
            x_operator_token,
            {"mission_operator", "administrator", "monitoring_operator"},
        )
        if state.engine is not None and drone_id not in state.engine.drones:
            raise KeyError(f"Drone not found: {drone_id}")
        state.camera_streams[drone_id] = payload.model_dump(mode="json")
        state.record_audit(
            operator["operator_id"],
            "camera.configure",
            drone_id,
            "success",
            {"source_type": payload.source_type},
        )
        return {
            "drone_id": drone_id,
            "available": True,
            **payload.model_dump(mode="json"),
        }

    @app.get("/api/v1/missions")
    def list_missions(state: GCSState = Depends(get_gcs)):
        if not state.engine or not state.engine.mission_manager:
            return {"items": [], "count": 0}
        items = [
            mission.model_dump(mode="json")
            for mission in state.engine.mission_manager.missions.values()
        ]
        return {"items": items, "count": len(items)}

    @app.get("/api/v1/missions/{mission_id}")
    def get_mission(mission_id: str, state: GCSState = Depends(get_gcs)):
        if not state.engine or not state.engine.mission_manager:
            raise KeyError(f"Mission not found: {mission_id}")
        return state.engine.mission_manager.get_mission(mission_id).model_dump(
            mode="json"
        )

    @app.get("/api/v1/missions/{mission_id}/history")
    def mission_history(mission_id: str, state: GCSState = Depends(get_gcs)):
        if not state.engine or not state.engine.mission_manager:
            raise KeyError(f"Mission not found: {mission_id}")
        mission = state.engine.mission_manager.get_mission(mission_id)
        return {
            "mission_id": mission_id,
            "events": [
                {
                    "status": mission.status.value,
                    "assigned_drone_id": mission.assigned_drone_id,
                    "simulation_time": (
                        state.engine.clock.simulation_time
                        if state.engine is not None
                        else 0.0
                    ),
                }
            ],
        }

    @app.post("/api/v1/missions")
    def create_mission(
        payload: MissionCreateSchema,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state, x_operator_token, {"mission_operator", "administrator"}
        )
        if payload.confirm is not True:
            raise HTTPException(
                status_code=422, detail="Explicit confirmation is required."
            )
        if not state.engine or not state.engine.mission_manager:
            raise RuntimeError("Mission manager is not attached.")
        mission = Mission(
            mission_id=payload.mission_id,
            description=payload.description,
            target=Vector3D(x=payload.target_x, y=payload.target_y, z=payload.target_z),
            priority=payload.priority,
        )
        state.engine.mission_manager.create_mission(mission)
        if payload.drone_id:
            state.engine.mission_manager.assign_mission(
                payload.mission_id, payload.drone_id
            )
        state.record_audit(
            operator["operator_id"],
            "mission.create",
            payload.mission_id,
            "success",
            {"drone_id": payload.drone_id},
        )
        return mission.model_dump(mode="json")

    @app.post("/api/v1/missions/{mission_id}/start")
    def start_mission(
        mission_id: str,
        confirm: bool = False,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state, x_operator_token, {"mission_operator", "administrator"}
        )
        if not confirm:
            raise HTTPException(
                status_code=422, detail="Explicit confirmation is required."
            )
        if not state.engine or not state.engine.mission_manager:
            raise RuntimeError("Mission manager is not attached.")
        mission = state.engine.mission_manager.start_mission(mission_id)
        state.record_audit(
            operator["operator_id"], "mission.start", mission_id, "success"
        )
        return mission.model_dump(mode="json")

    @app.post("/api/v1/missions/{mission_id}/cancel")
    def cancel_mission(
        mission_id: str,
        confirm: bool = False,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state, x_operator_token, {"mission_operator", "administrator"}
        )
        if not confirm:
            raise HTTPException(
                status_code=422, detail="Explicit confirmation is required."
            )
        if not state.engine or not state.engine.mission_manager:
            raise RuntimeError("Mission manager is not attached.")
        mission = state.engine.mission_manager.cancel_mission(mission_id)
        state.record_audit(
            operator["operator_id"], "mission.cancel", mission_id, "success"
        )
        return mission.model_dump(mode="json")

    @app.get("/api/v1/incidents")
    def incidents(
        status: IncidentStatus | None = None, state: GCSState = Depends(get_gcs)
    ):
        items = (
            state.incidents.list_by_status(status)
            if status
            else state.incidents.list_incidents()
        )
        return {
            "items": [item.model_dump(mode="json") for item in items],
            "count": len(items),
        }

    @app.get("/api/v1/incidents/{incident_id}")
    def incident_detail(incident_id: str, state: GCSState = Depends(get_gcs)):
        return state.incidents.get_incident(incident_id).model_dump(mode="json")

    @app.post("/api/v1/incidents/{incident_id}/verify")
    def verify_incident(
        incident_id: str,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state,
            x_operator_token,
            {"mission_operator", "monitoring_operator", "administrator"},
        )
        incident = state.incidents.verify(
            incident_id,
            simulation_time=(
                state.engine.clock.simulation_time if state.engine is not None else 0.0
            ),
        )
        state.record_audit(
            operator["operator_id"],
            "incident.verify",
            incident_id,
            "success",
        )
        return incident.model_dump(mode="json")

    @app.post("/api/v1/incidents/{incident_id}/reject")
    def reject_incident(
        incident_id: str,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state,
            x_operator_token,
            {"mission_operator", "monitoring_operator", "administrator"},
        )
        incident = state.incidents.reject(
            incident_id,
            simulation_time=(
                state.engine.clock.simulation_time if state.engine is not None else 0.0
            ),
        )
        state.record_audit(
            operator["operator_id"],
            "incident.reject",
            incident_id,
            "success",
        )
        return incident.model_dump(mode="json")

    @app.get("/api/v1/recovery")
    def recovery(state: GCSState = Depends(get_gcs)):
        if not state.engine:
            return {"events": [], "statistics": {"total_events": 0}}
        return {
            "events": [
                event.model_dump(mode="json")
                for event in state.engine.recovery_recorder.events
            ],
            "statistics": state.engine.get_recovery_statistics().model_dump(
                mode="json"
            ),
        }

    @app.get("/api/v1/recovery/{drone_id}")
    def recovery_drone(drone_id: str, state: GCSState = Depends(get_gcs)):
        if not state.engine:
            return {"history": [], "diagnostics": None}
        return {
            "history": [
                event.model_dump(mode="json")
                for event in state.engine.get_drone_recovery_history(drone_id)
            ],
            "diagnostics": state.engine.get_drone_recovery_diagnostics(
                drone_id
            ).model_dump(mode="json"),
        }

    @app.get("/api/v1/alerts")
    def list_alerts(
        acknowledged: bool | None = None,
        state: GCSState = Depends(get_gcs),
    ):
        items = [
            alert
            for alert in state.alerts.values()
            if acknowledged is None or alert["acknowledged"] == acknowledged
        ]
        return {"items": items, "count": len(items)}

    @app.post("/api/v1/alerts")
    def create_alert(
        alert: AlertSchema,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(state, x_operator_token)
        state.alerts[alert.alert_id] = alert.model_dump(mode="json")
        state.record_audit(
            operator["operator_id"], "alert.create", alert.alert_id, "success"
        )
        return alert.model_dump(mode="json")

    @app.post("/api/v1/alerts/{alert_id}/acknowledge")
    def acknowledge_alert(
        alert_id: str,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state,
            x_operator_token,
            {"mission_operator", "monitoring_operator", "administrator"},
        )
        if alert_id not in state.alerts:
            raise KeyError(f"Alert not found: {alert_id}")
        state.alerts[alert_id]["acknowledged"] = True
        state.record_audit(
            operator["operator_id"], "alert.acknowledge", alert_id, "success"
        )
        return state.alerts[alert_id]

    @app.get("/api/v1/simulation/status")
    def simulation_status(state: GCSState = Depends(get_gcs)):
        engine_connected = state.engine is not None
        simulation_status_value = (
            state.engine.status.value if state.engine is not None else "disconnected"
        )
        return {
            "operating_mode": state.operating_mode,
            "integration_mode": "ROS2/PX4 SITL/Gazebo",
            "engine_connected": engine_connected,
            "simulation_status": simulation_status_value,
            "simulation_time": (
                state.engine.clock.simulation_time if state.engine is not None else 0.0
            ),
            "tick_count": (
                state.engine.clock.tick_count if state.engine is not None else 0
            ),
            "ros2_connected": False,
            "px4_connected": False,
            "gazebo_connected": False,
            "registered_drones": len(state.engine.drones) if state.engine else 0,
            "weather": (
                state.engine.environment.weather.model_dump(mode="json")
                if state.engine
                else None
            ),
            "disclaimer": "No live external robotics runtime is assumed.",
        }

    @app.put("/api/v1/simulation/weather")
    def set_simulation_weather(
        weather: WeatherState,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(state, x_operator_token, {"administrator"})
        if state.engine is None:
            raise RuntimeError("Simulation engine is not attached.")
        state.engine.environment.weather = weather
        state.record_audit(
            operator["operator_id"],
            "simulation.weather",
            "environment",
            "success",
            weather.model_dump(mode="json"),
        )
        return weather.model_dump(mode="json")

    @app.post("/api/v1/simulation/start")
    def start_simulation(
        confirm: bool = False,
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state, x_operator_token, {"mission_operator", "administrator"}
        )
        if not confirm:
            raise HTTPException(
                status_code=422, detail="Explicit confirmation is required."
            )
        if state.engine is None:
            raise RuntimeError("Simulation engine is not attached.")
        state.engine.start()
        state.record_audit(
            operator["operator_id"], "simulation.start", "simulation", "success"
        )
        return simulation_status(state)

    @app.post("/api/v1/simulation/pause")
    def pause_simulation(
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state, x_operator_token, {"mission_operator", "administrator"}
        )
        if state.engine is None:
            raise RuntimeError("Simulation engine is not attached.")
        state.engine.pause()
        state.record_audit(
            operator["operator_id"], "simulation.pause", "simulation", "success"
        )
        return simulation_status(state)

    @app.post("/api/v1/simulation/advance")
    def advance_simulation(
        steps: int = Query(default=1, ge=1, le=100),
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        operator = _operator(
            state, x_operator_token, {"mission_operator", "administrator"}
        )
        if state.engine is None:
            raise RuntimeError("Simulation engine is not attached.")
        snapshot = state.engine.advance(steps)
        state.record_audit(
            operator["operator_id"],
            "simulation.advance",
            "simulation",
            "success",
            {"steps": steps},
        )
        return snapshot.model_dump(mode="json")

    @app.get("/api/v1/analytics")
    def analytics(state: GCSState = Depends(get_gcs)):
        rescue = state.rescue_analytics.generate().model_dump(mode="json")
        missions = (
            state.engine.mission_manager.missions
            if state.engine and state.engine.mission_manager
            else {}
        )
        mission_counts = {
            status.value: sum(mission.status == status for mission in missions.values())
            for status in MissionStatus
        }
        return {
            "missions": mission_counts,
            "fleet": state.engine.fleet_manager.get_fleet_snapshot().model_dump(
                mode="json"
            )
            if state.engine and getattr(state.engine, "fleet_manager", None)
            else {"total_drones": len(state.engine.drones) if state.engine else 0},
            "recovery": state.engine.get_recovery_statistics().model_dump(mode="json")
            if state.engine
            else {"total_events": 0},
            "rescue": rescue,
        }

    @app.get("/api/v1/audit")
    def audit_history(
        limit: int = Query(default=100, ge=1, le=10000),
        x_operator_token: str | None = Header(default=None),
        state: GCSState = Depends(get_gcs),
    ):
        _operator(state, x_operator_token, {"administrator", "monitoring_operator"})
        items = list(state.audit)[-limit:]
        return {"items": items, "count": len(items)}

    @app.websocket("/ws/operations")
    async def operations_websocket(websocket: WebSocket, channels: str = "operations"):
        channel_set = {item.strip() for item in channels.split(",") if item.strip()}
        connection_id = await state.websocket_hub.connect(websocket, channel_set)
        try:
            while True:
                message = await websocket.receive_text()
                if message.strip().lower() in {"ping", "heartbeat"}:
                    await websocket.send_json(
                        {
                            "event_type": "pong",
                            "timestamp": datetime.now(UTC).isoformat(),
                        }
                    )
        except WebSocketDisconnect:
            await state.websocket_hub.disconnect(connection_id)

    for channel in ("fleet", "telemetry", "missions", "alerts"):

        async def channel_websocket(
            websocket: WebSocket,
            channel_name: str = channel,
        ):
            connection_id = await state.websocket_hub.connect(
                websocket,
                {channel_name},
            )
            try:
                while True:
                    message = await websocket.receive_text()
                    if message.strip().lower() in {"ping", "heartbeat"}:
                        await websocket.send_json(
                            {
                                "event_type": "pong",
                                "timestamp": datetime.now(UTC).isoformat(),
                            }
                        )
            except WebSocketDisconnect:
                await state.websocket_hub.disconnect(connection_id)

        app.add_api_websocket_route(
            f"/ws/{channel}",
            channel_websocket,
            name=f"ws_{channel}",
        )
