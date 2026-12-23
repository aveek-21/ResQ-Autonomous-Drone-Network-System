"""In-memory deterministic fleet event recording."""

from __future__ import annotations

from uuid import uuid4

from resq.fleet.models import FleetEvent, FleetEventType


class FleetEventRecorder:
    def __init__(self) -> None:
        self._events: list[FleetEvent] = []

    @property
    def events(self) -> tuple[FleetEvent, ...]:
        return tuple(self._events)

    def record(
        self,
        event_type: FleetEventType,
        *,
        simulation_time: float = 0.0,
        drone_id: str | None = None,
        mission_id: str | None = None,
        message: str,
        metadata: dict[str, object] | None = None,
    ) -> FleetEvent:
        event = FleetEvent(
            event_id=f"FLEET-{uuid4().hex}",
            event_type=event_type,
            simulation_time=simulation_time,
            drone_id=drone_id,
            mission_id=mission_id,
            message=message,
            metadata=metadata or {},
        )
        self._events.append(event)
        return event

    def clear(self) -> None:
        self._events.clear()

    def for_drone(self, drone_id: str) -> tuple[FleetEvent, ...]:
        return tuple(event for event in self._events if event.drone_id == drone_id)
