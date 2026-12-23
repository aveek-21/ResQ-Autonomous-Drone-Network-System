"""Drone state models for the ResQ simulation."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DroneStatus(StrEnum):
    """Operational states of a simulated drone."""

    IDLE = "idle"
    READY = "ready"
    FLYING = "flying"
    RETURNING = "returning"
    LANDING = "landing"
    LANDED = "landed"
    EMERGENCY = "emergency"
    OFFLINE = "offline"


class Vector3D(BaseModel):
    """Three-dimensional vector representing position or velocity."""

    model_config = ConfigDict(frozen=True)

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


class DroneState(BaseModel):
    """Current operational and physical state of a simulated drone."""

    model_config = ConfigDict(validate_assignment=True)

    drone_id: str = Field(min_length=1)
    position: Vector3D = Field(default_factory=Vector3D)
    velocity: Vector3D = Field(default_factory=Vector3D)

    altitude_m: float = Field(default=0.0, ge=0.0)
    battery_percent: float = Field(default=100.0, ge=0.0, le=100.0)

    status: DroneStatus = DroneStatus.IDLE
    is_connected: bool = True

    @field_validator("drone_id")
    @classmethod
    def validate_drone_id(cls, value: str) -> str:
        """Reject drone identifiers containing only whitespace."""
        value = value.strip()

        if not value:
            raise ValueError("drone_id cannot be empty.")

        return value
