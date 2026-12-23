"""Pydantic and enum models for fleet coordination."""

from __future__ import annotations

import math
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from resq.simulation.drones.state import DroneStatus, Vector3D


class DroneAvailability(StrEnum):
    AVAILABLE = "available"
    BUSY = "busy"
    RETURNING = "returning"
    LANDING = "landing"
    EMERGENCY = "emergency"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class FleetStatus(StrEnum):
    READY = "ready"
    DEGRADED = "degraded"
    EMERGENCY = "emergency"
    OFFLINE = "offline"
    EMPTY = "empty"


class FleetEventType(StrEnum):
    DRONE_REGISTERED = "drone_registered"
    DRONE_UNREGISTERED = "drone_unregistered"
    MISSION_ASSIGNED = "mission_assigned"
    MISSION_REASSIGNED = "mission_reassigned"
    COLLISION_RISK = "collision_risk"
    ZONE_ASSIGNED = "zone_assigned"
    ZONE_COMPLETED = "zone_completed"
    SEARCH_STARTED = "search_started"
    SEARCH_COMPLETED = "search_completed"


class DroneFleetRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    drone_id: str
    availability: DroneAvailability
    status: DroneStatus
    battery_percent: float = Field(ge=0.0, le=100.0)
    is_connected: bool
    position: Vector3D
    active_mission_id: str | None = None


class FleetSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    total_drones: int = Field(ge=0)
    available_drones: int = Field(ge=0)
    busy_drones: int = Field(ge=0)
    offline_drones: int = Field(ge=0)
    emergency_drones: int = Field(ge=0)
    fleet_status: FleetStatus
    records: tuple[DroneFleetRecord, ...] = ()
    status_counts: dict[str, int] = Field(default_factory=dict)
    availability_counts: dict[str, int] = Field(default_factory=dict)
    simulation_time: float = 0.0

    @field_validator("simulation_time")
    @classmethod
    def finite_time(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("simulation_time must be finite.")
        return value


class FleetEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_id: str = Field(min_length=1)
    event_type: FleetEventType
    simulation_time: float = Field(default=0.0, ge=0.0)
    drone_id: str | None = None
    mission_id: str | None = None
    message: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("simulation_time")
    @classmethod
    def finite_time(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("simulation_time must be finite.")
        return value
