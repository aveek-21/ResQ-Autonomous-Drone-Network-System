"""Recovery event recording and retrieval."""

from __future__ import annotations

from threading import RLock

from resq.monitoring.recovery import RecoveryEvent, RecoveryEventType


class RecoveryEventRecorder:
    """Thread-safe recorder for drone recovery events."""

    def __init__(self) -> None:
        self._events: list[RecoveryEvent] = []
        self._lock = RLock()

    def record(self, event: RecoveryEvent) -> None:
        """Store a recovery event."""
        with self._lock:
            if any(existing.event_id == event.event_id for existing in self._events):
                raise ValueError(f"Duplicate recovery event: {event.event_id}")

            self._events.append(event)

    @property
    def events(self) -> tuple[RecoveryEvent, ...]:
        """Return an immutable snapshot of recorded events."""
        with self._lock:
            return tuple(self._events)

    def get_events(
        self,
        drone_id: str | None = None,
        event_type: RecoveryEventType | None = None,
    ) -> tuple[RecoveryEvent, ...]:
        """Retrieve events with optional drone and event-type filters."""
        with self._lock:
            return tuple(
                event
                for event in self._events
                if (drone_id is None or event.drone_id == drone_id)
                and (event_type is None or event.event_type == event_type)
            )

    def count(self) -> int:
        """Return the total number of recorded events."""
        with self._lock:
            return len(self._events)

    def clear(self) -> None:
        """Remove all recorded events."""
        with self._lock:
            self._events.clear()
