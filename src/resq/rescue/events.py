"""Rescue operational event recording."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class RescueEventType(StrEnum):
    OBSERVATION_RECEIVED = "observation_received"
    INCIDENT_CREATED = "incident_created"
    INCIDENT_UPDATED = "incident_updated"
    INCIDENT_VERIFIED = "incident_verified"
    INCIDENT_REJECTED = "incident_rejected"
    INCIDENT_MERGED = "incident_merged"
    PRIORITY_CHANGED = "priority_changed"
    SEARCH_PLAN_CREATED = "search_plan_created"
    SEARCH_PLAN_UPDATED = "search_plan_updated"
    SEARCH_ZONE_COMPLETED = "search_zone_completed"
    RESCUE_TASK_CREATED = "rescue_task_created"
    RESCUE_TASK_ASSIGNED = "rescue_task_assigned"
    RESCUE_TASK_STARTED = "rescue_task_started"
    RESCUE_TASK_COMPLETED = "rescue_task_completed"
    RESCUE_TASK_FAILED = "rescue_task_failed"
    RESOURCE_ASSIGNED = "resource_assigned"
    RESOURCE_RELEASED = "resource_released"
    RECOMMENDATION_CREATED = "recommendation_created"
    RECOMMENDATION_ACKNOWLEDGED = "recommendation_acknowledged"
    INCIDENT_RESOLVED = "incident_resolved"


class RescueEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_id: str = Field(min_length=1)
    event_type: RescueEventType
    incident_id: str | None = None
    task_id: str | None = None
    simulation_time: float = Field(default=0.0, ge=0.0)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: str = "system"
    metadata: dict = Field(default_factory=dict)


class RescueEventRecorder:
    def __init__(self) -> None:
        self._events: list[RescueEvent] = []

    @property
    def events(self) -> tuple[RescueEvent, ...]:
        return tuple(self._events)

    def record(
        self,
        event_type: RescueEventType | str,
        *,
        incident_id: str | None = None,
        task_id: str | None = None,
        simulation_time: float = 0.0,
        source: str = "system",
        metadata: dict | None = None,
    ) -> RescueEvent:
        try:
            normalized = (
                event_type
                if isinstance(event_type, RescueEventType)
                else RescueEventType(event_type)
            )
        except ValueError:
            normalized = RescueEventType.INCIDENT_UPDATED
        event = RescueEvent(
            event_id=f"RESCUE-{uuid4().hex}",
            event_type=normalized,
            incident_id=incident_id,
            task_id=task_id,
            simulation_time=simulation_time,
            source=source,
            metadata=metadata or {},
        )
        self._events.append(event)
        return event
