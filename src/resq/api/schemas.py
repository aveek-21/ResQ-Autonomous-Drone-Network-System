"""Pydantic API schemas."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PositionSchema(BaseModel):
    x: float
    y: float
    z: float
    gps_available: bool = False


class DroneSchema(BaseModel):
    drone_id: str
    status: str
    availability: str
    battery_percent: float
    altitude_m: float
    speed_mps: float
    position: PositionSchema
    connected: bool
    current_mission_id: str | None = None
    last_telemetry_time: float | None = None


class MissionCreateSchema(BaseModel):
    mission_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    target_x: float
    target_y: float
    target_z: float = 20.0
    priority: int = Field(default=3, ge=1, le=5)
    drone_id: str | None = None
    confirm: bool = False


class DroneTargetOperationSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_x: int = Field(ge=0)
    target_y: int = Field(ge=0)
    target_altitude_m: float = Field(gt=0, allow_inf_nan=False)
    landing_altitude_m: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    confirm: bool = False


class TelemetrySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drone_id: str = Field(min_length=1)
    timestamp: datetime
    latitude: float | None = None
    longitude: float | None = None
    altitude_m: float = Field(ge=0)
    battery_percent: float = Field(ge=0, le=100)
    velocity: dict[str, float]
    heading: float | None = None
    flight_status: str
    connection_status: str
    current_mission_id: str | None = None
    gps_accuracy_m: float | None = Field(default=None, ge=0)
    sensor_status: str = "unknown"


class AlertSchema(BaseModel):
    alert_id: str
    category: str
    severity: str
    source: str
    drone_id: str | None = None
    mission_id: str | None = None
    timestamp: datetime
    description: str
    acknowledged: bool = False


class LoginSchema(BaseModel):
    operator_id: str = Field(min_length=1)
    password: str = Field(min_length=12)


class LoginResponseSchema(BaseModel):
    access_token: str
    token_type: str = "bearer"
    operator_id: str
    role: str


class CameraStreamSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stream_url: str = Field(min_length=1)
    source_type: str = Field(default="mjpeg")

    @field_validator("stream_url")
    @classmethod
    def validate_stream_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Camera stream URL must use HTTP or HTTPS.")
        if parsed.username or parsed.password:
            raise ValueError("Camera stream URLs must not contain credentials.")
        if not parsed.hostname:
            raise ValueError("Camera stream URL must include a host.")
        return value


class DroneRegisterSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drone_id: str = Field(default="RESQ-DEMO-001", min_length=1)
    x: float = 50.0
    y: float = -50.0
    z: float = 20.0
    battery_percent: float = Field(default=100.0, ge=0.0, le=100.0)
