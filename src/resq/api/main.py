"""FastAPI application entry point for the ResQ Ground Control Station."""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from resq.api.dependencies import GCSState
from resq.api.routes import include_routes
from resq.api.websocket import WebSocketHub
from resq.navigation.planner import AStarPlanner
from resq.simulation.engine import SimulationEngine, SimulationStatus

logger = logging.getLogger(__name__)


async def _run_realtime_simulation(engine: SimulationEngine) -> None:
    """Advance a running simulation at its configured fixed tick rate."""
    loop = asyncio.get_running_loop()
    interval = engine.clock.delta_time
    deadline = loop.time()

    while True:
        deadline += interval
        await asyncio.sleep(max(0.0, deadline - loop.time()))
        if engine.status != SimulationStatus.RUNNING:
            continue

        try:
            engine.advance()
        except RuntimeError as exc:
            if engine.status == SimulationStatus.RUNNING:
                engine.pause()
            logger.warning("Real-time simulation paused: %s", exc)

        if deadline < loop.time() - interval:
            deadline = loop.time()


def create_app(
    engine=None,
    *,
    operating_mode: str = "simulation",
    allowed_origins: tuple[str, ...] = ("http://localhost:5173",),
    database_path: str = ":memory:",
) -> FastAPI:
    if operating_mode not in {"simulation", "hardware"}:
        raise ValueError("operating_mode must be simulation or hardware.")

    if engine is None and operating_mode == "simulation":
        from resq.mission.manager import MissionManager
        from resq.navigation.controller import WaypointNavigator
        from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
        from resq.simulation.engine import SimulationEngine
        from resq.simulation.environment.models import (
            DisasterEnvironment,
            WeatherCondition,
            WeatherState,
        )
        from resq.simulation.safety import GeoFence, SafetyManager

        environment = DisasterEnvironment(width=100, height=100)
        environment.weather = WeatherState(
            condition=WeatherCondition.RAIN,
            wind_speed_mps=4.0,
            wind_direction_deg=270.0,
            visibility_m=5000.0,
            rainfall_mm_per_hour=5.0,
        )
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
        mission_manager = MissionManager(
            planner=AStarPlanner(environment),
            safety_manager=safety,
        )
        engine = SimulationEngine(
            environment=environment,
            safety_manager=safety,
            mission_manager=mission_manager,
            navigator=WaypointNavigator(),
            max_drones=20,
        )
        engine.register_drone(
            DroneState(
                drone_id="RESQ-DEMO-001",
                position=Vector3D(x=50, y=50, z=20),
                altitude_m=20,
                battery_percent=100,
                status=DroneStatus.READY,
            )
        )

    hub = WebSocketHub()
    state = GCSState(
        engine=engine,
        operating_mode=operating_mode,
        websocket_hub=hub,
        database_path=database_path,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.gcs = state
        simulation_task = (
            asyncio.create_task(
                _run_realtime_simulation(engine),
                name="resq-realtime-simulation",
            )
            if engine is not None and operating_mode == "simulation"
            else None
        )
        try:
            yield
        finally:
            if simulation_task is not None:
                simulation_task.cancel()
                try:
                    await simulation_task
                except asyncio.CancelledError:
                    pass
            await hub.disconnect_all()

    app = FastAPI(
        title="ResQ Ground Control Station",
        version="0.1.0",
        description="Real-time simulation ground control and rescue operations API.",
        lifespan=lifespan,
    )
    app.state.gcs = state
    app.state.started_at = datetime.now(UTC)
    app.state.start_monotonic = monotonic()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(KeyError)
    async def key_error_handler(request: Request, exc: KeyError):
        return JSONResponse(status_code=404, content={"detail": str(exc).strip('"')})

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(RuntimeError)
    async def runtime_error_handler(request: Request, exc: RuntimeError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    include_routes(app)
    return app


app = create_app(
    operating_mode=os.getenv("RESQ_OPERATING_MODE", "simulation"),
    database_path=os.getenv("RESQ_DATABASE_PATH", "data/resq.sqlite3"),
)
