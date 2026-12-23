"""Analytics service for autonomous drone recovery events."""

from __future__ import annotations

from collections import Counter

from resq.monitoring.analytics import (
    RecoveryDiagnosticSummary,
    RecoveryStatistics,
)
from resq.monitoring.recorder import RecoveryEventRecorder
from resq.monitoring.recovery import RecoveryEvent, RecoveryEventType


class RecoveryAnalyzer:
    """Calculate recovery statistics from recorded events."""

    def __init__(self, recorder: RecoveryEventRecorder) -> None:
        self.recorder = recorder

    def generate_statistics(self) -> RecoveryStatistics:
        """Generate aggregate recovery event statistics."""
        events = self.recorder.events

        events_by_type = Counter(event.event_type for event in events)
        events_by_drone = Counter(event.drone_id for event in events)

        return RecoveryStatistics(
            total_events=len(events),
            events_by_type=dict(events_by_type),
            events_by_drone=dict(events_by_drone),
            successful_landings=events_by_type[
                RecoveryEventType.LANDING_COMPLETED
            ],
            failed_recoveries=events_by_type[
                RecoveryEventType.RECOVERY_FAILED
            ],
            interrupted_recoveries=events_by_type[
                RecoveryEventType.RECOVERY_INTERRUPTED
            ],
        )

    def get_drone_history(self, drone_id: str) -> tuple[RecoveryEvent, ...]:
        """Return a drone's recovery events in chronological order."""
        if not drone_id.strip():
            raise ValueError("drone_id must not be empty.")

        events = self.recorder.get_events(drone_id=drone_id)

        return tuple(
            sorted(
                events,
                key=lambda event: (event.timestamp, event.simulation_time),
            )
        )

    def generate_drone_diagnostics(
        self,
        drone_id: str,
    ) -> RecoveryDiagnosticSummary:
        """Generate a diagnostic summary for one drone."""
        history = self.get_drone_history(drone_id)
        events_by_type = Counter(event.event_type for event in history)

        latest_event = history[-1] if history else None

        unresolved_types = {
            RecoveryEventType.COMMUNICATION_LOST,
            RecoveryEventType.RECOVERY_FAILED,
            RecoveryEventType.RECOVERY_INTERRUPTED,
        }

        return RecoveryDiagnosticSummary(
            drone_id=drone_id,
            total_events=len(history),
            communication_losses=events_by_type[
                RecoveryEventType.COMMUNICATION_LOST
            ],
            successful_landings=events_by_type[
                RecoveryEventType.LANDING_COMPLETED
            ],
            failed_recoveries=events_by_type[
                RecoveryEventType.RECOVERY_FAILED
            ],
            interrupted_recoveries=events_by_type[
                RecoveryEventType.RECOVERY_INTERRUPTED
            ],
            latest_event_type=(
                latest_event.event_type if latest_event else None
            ),
            latest_event_timestamp=(
                latest_event.timestamp if latest_event else None
            ),
            has_unresolved_issue=(
                latest_event.event_type in unresolved_types
                if latest_event
                else False
            ),
        )
