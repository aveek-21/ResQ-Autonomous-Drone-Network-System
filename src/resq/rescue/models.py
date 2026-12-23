"""Pydantic models for rescue operations."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from resq.rescue.enums import (
    IncidentPriority,
    IncidentStatus,
    IncidentType,
    RecommendationStatus,
    RecommendationType,
    ResourceStatus,
    ResourceType,
    TaskStatus,
)
from resq.simulation.drones.state import Vector3D


def _finite(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("Value must be finite.")
    return value


class SearchObservation(BaseModel):
    model_config = ConfigDict(frozen=True)

    observation_id: str = Field(min_length=1)
    drone_id: str = Field(min_length=1)
    mission_id: str | None = None
    observation_type: str = Field(min_length=1)
    latitude: float | None = None
    longitude: float | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    simulation_time: float = Field(ge=0.0)
    simulation_position: Vector3D | None = None
    track_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("confidence", "simulation_time")
    @classmethod
    def validate_finite(cls, value: float) -> float:
        return _finite(value)

    @model_validator(mode="after")
    def validate_coordinates(self) -> SearchObservation:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be provided together.")
        if self.latitude is not None and not math.isfinite(self.latitude):
            raise ValueError("Latitude must be finite.")
        if self.longitude is not None and not math.isfinite(self.longitude):
            raise ValueError("Longitude must be finite.")
        if self.latitude is not None and not -90 <= self.latitude <= 90:
            raise ValueError("Latitude is outside [-90, 90].")
        if self.longitude is not None and not -180 <= self.longitude <= 180:
            raise ValueError("Longitude is outside [-180, 180].")
        return self


class IncidentHistoryRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    incident_id: str
    previous_status: IncidentStatus | None
    status: IncidentStatus
    simulation_time: float = 0.0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: str = "system"
    message: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class Incident(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    incident_id: str = Field(min_length=1)
    incident_type: IncidentType
    status: IncidentStatus = IncidentStatus.DETECTED
    priority: IncidentPriority = IncidentPriority.NORMAL
    latitude: float | None = None
    longitude: float | None = None
    simulation_position: Vector3D | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    first_detected_at: float = Field(default=0.0, ge=0.0)
    last_observed_at: float = Field(default=0.0, ge=0.0)
    source_drone_ids: tuple[str, ...] = ()
    observation_ids: tuple[str, ...] = ()
    track_ids: tuple[str, ...] = ()
    assigned_resource_ids: tuple[str, ...] = ()
    assigned_task_ids: tuple[str, ...] = ()
    metadata: dict[str, Any] = Field(default_factory=dict)
    history: tuple[IncidentHistoryRecord, ...] = ()


class SurvivorTrack(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    track_id: str = Field(min_length=1)
    incident_id: str | None = None
    first_observed_at: float = Field(ge=0.0)
    last_observed_at: float = Field(ge=0.0)
    last_position: Vector3D | None = None
    movement_vector: Vector3D = Field(default_factory=Vector3D)
    observation_count: int = Field(default=0, ge=0)
    reporting_drone_ids: tuple[str, ...] = ()
    observation_ids: tuple[str, ...] = ()


class IncidentPriorityScore(BaseModel):
    model_config = ConfigDict(frozen=True)

    incident_id: str
    score: float = Field(ge=0.0, le=100.0)
    priority: IncidentPriority
    factors: dict[str, float]
    explanation: tuple[str, ...]


class RescueResource(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    resource_id: str = Field(min_length=1)
    resource_type: ResourceType
    status: ResourceStatus = ResourceStatus.AVAILABLE
    position: Vector3D | None = None
    latitude: float | None = None
    longitude: float | None = None
    capabilities: tuple[str, ...] = ()
    assigned_incident_id: str | None = None
    assigned_task_ids: tuple[str, ...] = ()
    metadata: dict[str, Any] = Field(default_factory=dict)


class RescueTask(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    task_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    status: TaskStatus = TaskStatus.CREATED
    objective: str = Field(min_length=1)
    priority: IncidentPriority = IncidentPriority.NORMAL
    mission_id: str | None = None
    assigned_drone_id: str | None = None
    assigned_resource_ids: tuple[str, ...] = ()
    creation_simulation_time: float = Field(default=0.0, ge=0.0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completion_details: str | None = None
    history: tuple[dict[str, Any], ...] = ()


class RescueRecommendation(BaseModel):
    model_config = ConfigDict(frozen=True)

    recommendation_id: str = Field(min_length=1)
    recommendation_type: RecommendationType
    status: RecommendationStatus = RecommendationStatus.CREATED
    incident_ids: tuple[str, ...] = ()
    task_id: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    reason: str = Field(min_length=1)
    supporting_references: tuple[str, ...] = ()
    simulation_time: float = Field(default=0.0, ge=0.0)
