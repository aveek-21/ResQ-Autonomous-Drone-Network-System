"""Tests for recovery monitoring event models."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from resq.monitoring.analytics import RecoveryStatistics
from resq.monitoring.analyzer import RecoveryAnalyzer
from resq.monitoring.recorder import RecoveryEventRecorder
from resq.monitoring.recovery import RecoveryEvent, RecoveryEventType


def test_recovery_event_creation() -> None:
    event = RecoveryEvent(
        event_id="REC-001",
        drone_id="RESQ-001",
        event_type=RecoveryEventType.RETURN_HOME_STARTED,
        simulation_time=12.5,
        message="Return-to-Home initiated.",
    )

    assert event.event_id == "REC-001"
    assert event.drone_id == "RESQ-001"
    assert event.event_type == RecoveryEventType.RETURN_HOME_STARTED
    assert event.simulation_time == 12.5
    assert event.timestamp.tzinfo == UTC


def test_recovery_event_supports_metadata() -> None:
    event = RecoveryEvent(
        event_id="REC-002",
        drone_id="RESQ-001",
        event_type=RecoveryEventType.LOW_BATTERY_RETURN_TRIGGERED,
        simulation_time=20.0,
        message="Low battery threshold reached.",
        metadata={"battery_percent": 24.5},
    )

    assert event.metadata["battery_percent"] == 24.5


def test_recovery_event_is_immutable() -> None:
    event = RecoveryEvent(
        event_id="REC-003",
        drone_id="RESQ-001",
        event_type=RecoveryEventType.LANDING_STARTED,
        simulation_time=30.0,
        message="Landing started.",
    )

    with pytest.raises(ValidationError):
        event.drone_id = "RESQ-002"  # type: ignore[misc]


@pytest.mark.parametrize(
    "simulation_time",
    [-1.0, float("nan"), float("inf")],
)
def test_recovery_event_rejects_invalid_simulation_time(
    simulation_time: float,
) -> None:
    with pytest.raises(ValidationError):
        RecoveryEvent(
            event_id="REC-004",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.RECOVERY_FAILED,
            simulation_time=simulation_time,
            message="Recovery failed.",
        )


def test_recovery_event_rejects_empty_identifiers() -> None:
    with pytest.raises(ValidationError):
        RecoveryEvent(
            event_id="",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.RECOVERY_FAILED,
            simulation_time=1.0,
            message="Recovery failed.",
        )


def test_recovery_event_accepts_explicit_timestamp() -> None:
    timestamp = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)

    event = RecoveryEvent(
        event_id="REC-005",
        drone_id="RESQ-001",
        event_type=RecoveryEventType.LANDING_COMPLETED,
        simulation_time=45.0,
        timestamp=timestamp,
        message="Landing completed.",
    )

    assert event.timestamp == timestamp

def create_test_event(
    event_id: str,
    drone_id: str = "RESQ-001",
    event_type: RecoveryEventType = RecoveryEventType.RETURN_HOME_STARTED,
) -> RecoveryEvent:
    return RecoveryEvent(
        event_id=event_id,
        drone_id=drone_id,
        event_type=event_type,
        simulation_time=10.0,
        message="Test recovery event.",
    )


def test_recorder_stores_events() -> None:
    recorder = RecoveryEventRecorder()
    recorder.record(create_test_event("REC-101"))

    assert recorder.count() == 1
    assert recorder.events[0].event_id == "REC-101"


def test_recorder_rejects_duplicate_event_ids() -> None:
    recorder = RecoveryEventRecorder()
    recorder.record(create_test_event("REC-102"))

    with pytest.raises(ValueError, match="Duplicate recovery event"):
        recorder.record(create_test_event("REC-102"))


def test_recorder_filters_events_by_drone() -> None:
    recorder = RecoveryEventRecorder()
    recorder.record(create_test_event("REC-103", "RESQ-001"))
    recorder.record(create_test_event("REC-104", "RESQ-002"))

    events = recorder.get_events(drone_id="RESQ-001")

    assert len(events) == 1
    assert events[0].drone_id == "RESQ-001"


def test_recorder_filters_events_by_type() -> None:
    recorder = RecoveryEventRecorder()
    recorder.record(create_test_event("REC-105"))
    recorder.record(
        create_test_event(
            "REC-106",
            event_type=RecoveryEventType.LANDING_STARTED,
        )
    )

    events = recorder.get_events(
        event_type=RecoveryEventType.LANDING_STARTED,
    )

    assert len(events) == 1
    assert events[0].event_type == RecoveryEventType.LANDING_STARTED


def test_recorder_supports_combined_filters() -> None:
    recorder = RecoveryEventRecorder()
    recorder.record(
        create_test_event(
            "REC-107",
            "RESQ-001",
            RecoveryEventType.LANDING_STARTED,
        )
    )
    recorder.record(
        create_test_event(
            "REC-108",
            "RESQ-002",
            RecoveryEventType.LANDING_STARTED,
        )
    )

    events = recorder.get_events(
        drone_id="RESQ-001",
        event_type=RecoveryEventType.LANDING_STARTED,
    )

    assert len(events) == 1
    assert events[0].event_id == "REC-107"


def test_recorder_returns_immutable_event_snapshot() -> None:
    recorder = RecoveryEventRecorder()
    recorder.record(create_test_event("REC-109"))

    snapshot = recorder.events

    assert isinstance(snapshot, tuple)
    assert len(snapshot) == 1


def test_recorder_clear_removes_all_events() -> None:
    recorder = RecoveryEventRecorder()
    recorder.record(create_test_event("REC-110"))
    recorder.clear()

    assert recorder.count() == 0
    assert recorder.events == ()

def test_recovery_analyzer_handles_empty_recorder() -> None:
    recorder = RecoveryEventRecorder()
    analyzer = RecoveryAnalyzer(recorder)

    statistics = analyzer.generate_statistics()

    assert statistics.total_events == 0
    assert statistics.events_by_type == {}
    assert statistics.events_by_drone == {}
    assert statistics.successful_landings == 0
    assert statistics.failed_recoveries == 0
    assert statistics.interrupted_recoveries == 0


def test_recovery_analyzer_aggregates_events() -> None:
    recorder = RecoveryEventRecorder()

    recorder.record(
        create_test_event(
            "REC-201",
            "RESQ-001",
            RecoveryEventType.RETURN_HOME_STARTED,
        )
    )
    recorder.record(
        create_test_event(
            "REC-202",
            "RESQ-001",
            RecoveryEventType.LANDING_COMPLETED,
        )
    )
    recorder.record(
        create_test_event(
            "REC-203",
            "RESQ-002",
            RecoveryEventType.RECOVERY_FAILED,
        )
    )
    recorder.record(
        create_test_event(
            "REC-204",
            "RESQ-002",
            RecoveryEventType.RECOVERY_INTERRUPTED,
        )
    )

    statistics = RecoveryAnalyzer(recorder).generate_statistics()

    assert statistics.total_events == 4
    assert statistics.events_by_drone == {
        "RESQ-001": 2,
        "RESQ-002": 2,
    }
    assert statistics.events_by_type == {
        RecoveryEventType.RETURN_HOME_STARTED: 1,
        RecoveryEventType.LANDING_COMPLETED: 1,
        RecoveryEventType.RECOVERY_FAILED: 1,
        RecoveryEventType.RECOVERY_INTERRUPTED: 1,
    }
    assert statistics.successful_landings == 1
    assert statistics.failed_recoveries == 1
    assert statistics.interrupted_recoveries == 1


def test_recovery_statistics_are_immutable() -> None:
    statistics = RecoveryStatistics()

    with pytest.raises(ValidationError):
        statistics.total_events = 10  # type: ignore[misc]

def test_analyzer_returns_drone_history_chronologically() -> None:
    recorder = RecoveryEventRecorder()

    base_time = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)

    events = [
        RecoveryEvent(
            event_id="REC-301",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.LANDING_COMPLETED,
            simulation_time=30.0,
            timestamp=base_time + timedelta(minutes=3),
            message="Landing completed.",
        ),
        RecoveryEvent(
            event_id="REC-302",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.RETURN_HOME_STARTED,
            simulation_time=10.0,
            timestamp=base_time,
            message="Return started.",
        ),
        RecoveryEvent(
            event_id="REC-303",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.LANDING_STARTED,
            simulation_time=20.0,
            timestamp=base_time + timedelta(minutes=2),
            message="Landing started.",
        ),
        create_test_event("REC-304", "RESQ-002"),
    ]

    for event in events:
        recorder.record(event)

    history = RecoveryAnalyzer(recorder).get_drone_history("RESQ-001")

    assert [event.event_id for event in history] == [
        "REC-302",
        "REC-303",
        "REC-301",
    ]


def test_analyzer_returns_empty_history_for_unknown_drone() -> None:
    recorder = RecoveryEventRecorder()

    history = RecoveryAnalyzer(recorder).get_drone_history("RESQ-999")

    assert history == ()


@pytest.mark.parametrize("drone_id", ["", " ", "   "])
def test_analyzer_rejects_empty_drone_id(drone_id: str) -> None:
    analyzer = RecoveryAnalyzer(RecoveryEventRecorder())

    with pytest.raises(ValueError, match="drone_id must not be empty"):
        analyzer.get_drone_history(drone_id)

def test_analyzer_generates_successful_recovery_diagnostics() -> None:
    recorder = RecoveryEventRecorder()

    recorder.record(
        create_test_event(
            "REC-401",
            "RESQ-001",
            RecoveryEventType.RETURN_HOME_STARTED,
        )
    )
    recorder.record(
        create_test_event(
            "REC-402",
            "RESQ-001",
            RecoveryEventType.LANDING_COMPLETED,
        )
    )

    diagnostics = RecoveryAnalyzer(recorder).generate_drone_diagnostics(
        "RESQ-001"
    )

    assert diagnostics.drone_id == "RESQ-001"
    assert diagnostics.total_events == 2
    assert diagnostics.successful_landings == 1
    assert diagnostics.failed_recoveries == 0
    assert diagnostics.latest_event_type == RecoveryEventType.LANDING_COMPLETED
    assert diagnostics.has_unresolved_issue is False


def test_analyzer_detects_communication_loss() -> None:
    recorder = RecoveryEventRecorder()

    recorder.record(
        create_test_event(
            "REC-403",
            "RESQ-001",
            RecoveryEventType.COMMUNICATION_LOST,
        )
    )

    diagnostics = RecoveryAnalyzer(recorder).generate_drone_diagnostics(
        "RESQ-001"
    )

    assert diagnostics.communication_losses == 1
    assert diagnostics.has_unresolved_issue is True
    assert diagnostics.latest_event_type == RecoveryEventType.COMMUNICATION_LOST


def test_analyzer_detects_failed_recovery() -> None:
    recorder = RecoveryEventRecorder()

    recorder.record(
        create_test_event(
            "REC-404",
            "RESQ-001",
            RecoveryEventType.RECOVERY_FAILED,
        )
    )

    diagnostics = RecoveryAnalyzer(recorder).generate_drone_diagnostics(
        "RESQ-001"
    )

    assert diagnostics.failed_recoveries == 1
    assert diagnostics.has_unresolved_issue is True


def test_successful_landing_clears_unresolved_diagnostic() -> None:
    recorder = RecoveryEventRecorder()

    recorder.record(
        RecoveryEvent(
            event_id="REC-405",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.RECOVERY_FAILED,
            simulation_time=10.0,
            timestamp=datetime(2026, 12, 19, 10, 0, tzinfo=UTC),
            message="Recovery failed.",
        )
    )
    recorder.record(
        RecoveryEvent(
            event_id="REC-406",
            drone_id="RESQ-001",
            event_type=RecoveryEventType.LANDING_COMPLETED,
            simulation_time=20.0,
            timestamp=datetime(2026, 12, 19, 10, 5, tzinfo=UTC),
            message="Landing completed.",
        )
    )

    diagnostics = RecoveryAnalyzer(recorder).generate_drone_diagnostics(
        "RESQ-001"
    )

    assert diagnostics.failed_recoveries == 1
    assert diagnostics.successful_landings == 1
    assert diagnostics.latest_event_type == RecoveryEventType.LANDING_COMPLETED
    assert diagnostics.has_unresolved_issue is False