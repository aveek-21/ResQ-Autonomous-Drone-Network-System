"""Typed models for external drone simulation adapters."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ConnectionState(StrEnum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    STALE = "stale"
    FAILED = "failed"


class CommandLifecycle(StrEnum):
    CREATED = "created"
    SENT = "sent"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


class VehicleStatus(BaseModel):
    model_config = ConfigDict(frozen=True)

    vehicle_id: str
    namespace: str
    connection: ConnectionState
    armed: bool = False
    flight_mode: str | None = None
    battery_percent: float | None = Field(default=None, ge=0, le=100)
    px4_instance: int | None = Field(default=None, ge=0)
    last_heartbeat_at: datetime | None = None


class NormalizedTelemetry(BaseModel):
    model_config = ConfigDict(frozen=True)

    vehicle_id: str = Field(min_length=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    simulation_time: float | None = Field(default=None, ge=0)
    latitude: float | None = None
    longitude: float | None = None
    altitude_m: float | None = Field(default=None, ge=0)
    local_ned_m: tuple[float, float, float] | None = None
    local_enu_m: tuple[float, float, float] | None = None
    velocity_mps: tuple[float, float, float] = (0.0, 0.0, 0.0)
    heading_deg: float | None = Field(default=None, ge=0, le=360)
    battery_percent: float | None = Field(default=None, ge=0, le=100)
    flight_mode: str | None = None
    armed: bool = False
    connection: ConnectionState = ConnectionState.CONNECTED
    gps_accuracy_m: float | None = Field(default=None, ge=0)

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Latitude must be finite.")
        if value is not None and not -90 <= value <= 90:
            raise ValueError("Latitude is outside [-90, 90].")
        return value

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Longitude must be finite.")
        if value is not None and not -180 <= value <= 180:
            raise ValueError("Longitude is outside [-180, 180].")
        return value


class CommandResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    command_id: str
    vehicle_id: str
    lifecycle: CommandLifecycle
    action: str
    accepted: bool = False
    completed: bool = False
    message: str = ""


class IntegrationHealth(BaseModel):
    model_config = ConfigDict(frozen=True)

    ros2_connected: bool = False
    px4_connected: bool = False
    gazebo_connected: bool = False
    connected_vehicles: int = Field(default=0, ge=0)
    stale_telemetry_vehicles: int = Field(default=0, ge=0)
    last_updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
