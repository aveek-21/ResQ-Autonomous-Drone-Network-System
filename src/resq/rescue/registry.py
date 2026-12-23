"""In-memory incident registry with lifecycle validation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import ClassVar
from uuid import uuid4

from resq.rescue.enums import IncidentStatus, IncidentType
from resq.rescue.exceptions import IncidentNotFoundError, InvalidIncidentTransitionError
from resq.rescue.models import Incident, IncidentHistoryRecord


class IncidentRegistry:
    _TRANSITIONS: ClassVar[dict[IncidentStatus, frozenset[IncidentStatus]]] = {
        IncidentStatus.DETECTED: frozenset(
            {
                IncidentStatus.UNVERIFIED,
                IncidentStatus.UNDER_REVIEW,
                IncidentStatus.REJECTED,
            }
        ),
        IncidentStatus.UNVERIFIED: frozenset(
            {
                IncidentStatus.UNDER_REVIEW,
                IncidentStatus.CONFIRMED,
                IncidentStatus.REJECTED,
            }
        ),
        IncidentStatus.UNDER_REVIEW: frozenset(
            {
                IncidentStatus.CONFIRMED,
                IncidentStatus.REJECTED,
                IncidentStatus.UNVERIFIED,
            }
        ),
        IncidentStatus.CONFIRMED: frozenset(
            {IncidentStatus.PRIORITIZED, IncidentStatus.REJECTED}
        ),
        IncidentStatus.PRIORITIZED: frozenset(
            {IncidentStatus.ASSIGNED, IncidentStatus.REJECTED}
        ),
        IncidentStatus.ASSIGNED: frozenset(
            {
                IncidentStatus.IN_PROGRESS,
                IncidentStatus.PRIORITIZED,
                IncidentStatus.UNABLE_TO_RESOLVE,
            }
        ),
        IncidentStatus.IN_PROGRESS: frozenset(
            {
                IncidentStatus.RESOLVED,
                IncidentStatus.UNABLE_TO_RESOLVE,
                IncidentStatus.ASSIGNED,
            }
        ),
        IncidentStatus.RESOLVED: frozenset({IncidentStatus.CLOSED}),
        IncidentStatus.UNABLE_TO_RESOLVE: frozenset(
            {IncidentStatus.CLOSED, IncidentStatus.ASSIGNED}
        ),
        IncidentStatus.CLOSED: frozenset(),
        IncidentStatus.REJECTED: frozenset({IncidentStatus.CLOSED}),
    }

    def __init__(self) -> None:
        self._incidents: dict[str, Incident] = {}

    def create_incident(
        self,
        incident_type: IncidentType,
        *,
        incident_id: str | None = None,
        confidence: float = 0.0,
        latitude: float | None = None,
        longitude: float | None = None,
        simulation_position=None,
        simulation_time: float = 0.0,
        source_drone_ids: tuple[str, ...] = (),
        observation_ids: tuple[str, ...] = (),
        metadata: dict | None = None,
    ) -> Incident:
        incident_id = incident_id or f"INC-{uuid4().hex}"
        if incident_id in self._incidents:
            raise ValueError(f"Incident already exists: {incident_id}")
        incident = Incident(
            incident_id=incident_id,
            incident_type=incident_type,
            status=(
                IncidentStatus.UNVERIFIED
                if incident_type == IncidentType.POSSIBLE_SURVIVOR
                else IncidentStatus.DETECTED
            ),
            confidence=confidence,
            latitude=latitude,
            longitude=longitude,
            simulation_position=simulation_position,
            first_detected_at=simulation_time,
            last_observed_at=simulation_time,
            source_drone_ids=source_drone_ids,
            observation_ids=observation_ids,
            metadata=metadata or {},
        )
        self._incidents[incident_id] = incident
        self._append_history(
            incident,
            None,
            incident.status,
            simulation_time,
            "Incident registered.",
        )
        return incident

    register_incident = create_incident

    def get_incident(self, incident_id: str) -> Incident:
        if incident_id not in self._incidents:
            raise IncidentNotFoundError(f"Incident not found: {incident_id}")
        return self._incidents[incident_id]

    get = get_incident

    def list_incidents(self) -> tuple[Incident, ...]:
        return tuple(self._incidents[key] for key in sorted(self._incidents))

    get_all = list_incidents

    def retrieve_incident(self, incident_id: str) -> Incident:
        return self.get_incident(incident_id)

    def list_by_status(self, status: IncidentStatus) -> tuple[Incident, ...]:
        return tuple(
            incident for incident in self.list_incidents() if incident.status == status
        )

    def list_by_type(self, incident_type: IncidentType) -> tuple[Incident, ...]:
        return tuple(
            incident
            for incident in self.list_incidents()
            if incident.incident_type == incident_type
        )

    def list_by_priority(self, priority) -> tuple[Incident, ...]:
        return tuple(
            incident
            for incident in self.list_incidents()
            if incident.priority == priority
        )

    def update_incident(self, incident_id: str, **updates) -> Incident:
        incident = self.get_incident(incident_id)
        allowed = {
            "latitude",
            "longitude",
            "simulation_position",
            "confidence",
            "last_observed_at",
            "source_drone_ids",
            "observation_ids",
            "track_ids",
            "assigned_resource_ids",
            "assigned_task_ids",
            "metadata",
            "priority",
        }
        invalid = set(updates) - allowed
        if invalid:
            raise ValueError(f"Unsupported incident updates: {sorted(invalid)}")
        updated = incident.model_copy(update=updates)
        self._incidents[incident_id] = updated
        return updated

    def transition(
        self,
        incident_id: str,
        new_status: IncidentStatus,
        *,
        simulation_time: float = 0.0,
        source: str = "operator",
        message: str = "",
        metadata: dict | None = None,
    ) -> Incident:
        incident = self.get_incident(incident_id)
        if new_status not in self._TRANSITIONS[incident.status]:
            raise InvalidIncidentTransitionError(
                f"Cannot transition incident {incident_id} "
                f"from {incident.status.value} to {new_status.value}."
            )
        updated = incident.model_copy(update={"status": new_status})
        self._incidents[incident_id] = updated
        self._append_history(
            updated,
            incident.status,
            new_status,
            simulation_time,
            message or f"Status changed to {new_status.value}.",
            source,
            metadata,
        )
        return updated

    def verify(self, incident_id: str, *, simulation_time: float = 0.0) -> Incident:
        incident = self.get_incident(incident_id)
        if incident.status not in {
            IncidentStatus.UNVERIFIED,
            IncidentStatus.UNDER_REVIEW,
        }:
            raise InvalidIncidentTransitionError(
                "Only unverified incidents can be confirmed."
            )
        return self.transition(
            incident_id,
            IncidentStatus.CONFIRMED,
            simulation_time=simulation_time,
            message="Incident explicitly confirmed by authorized verification.",
        )

    confirm = verify

    def reject(self, incident_id: str, *, simulation_time: float = 0.0) -> Incident:
        incident = self.get_incident(incident_id)
        if incident.status not in {
            IncidentStatus.DETECTED,
            IncidentStatus.UNVERIFIED,
            IncidentStatus.UNDER_REVIEW,
            IncidentStatus.CONFIRMED,
        }:
            raise InvalidIncidentTransitionError(
                "Incident cannot be rejected in its current state."
            )
        return self.transition(
            incident_id,
            IncidentStatus.REJECTED,
            simulation_time=simulation_time,
            message="Incident rejected.",
        )

    def resolve(self, incident_id: str, *, simulation_time: float = 0.0) -> Incident:
        return self.transition(
            incident_id,
            IncidentStatus.RESOLVED,
            simulation_time=simulation_time,
            message="Incident resolved.",
        )

    def close(self, incident_id: str, *, simulation_time: float = 0.0) -> Incident:
        return self.transition(
            incident_id,
            IncidentStatus.CLOSED,
            simulation_time=simulation_time,
            message="Incident closed.",
        )

    def _append_history(
        self,
        incident: Incident,
        previous_status: IncidentStatus | None,
        status: IncidentStatus,
        simulation_time: float,
        message: str,
        source: str = "system",
        metadata: dict | None = None,
    ) -> None:
        record = IncidentHistoryRecord(
            incident_id=incident.incident_id,
            previous_status=previous_status,
            status=status,
            simulation_time=simulation_time,
            timestamp=datetime.now(UTC),
            source=source,
            message=message,
            metadata=metadata or {},
        )
        updated = incident.model_copy(update={"history": incident.history + (record,)})
        self._incidents[incident.incident_id] = updated
