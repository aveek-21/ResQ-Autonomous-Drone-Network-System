"""Focused tests for Part 19 rescue and mission intelligence."""

import pytest

from resq.fleet.zones import OperationalZone
from resq.rescue.analytics import RescueAnalyticsService
from resq.rescue.coverage import SearchCoverageService
from resq.rescue.decision_support import DecisionSupportService
from resq.rescue.deduplication import IncidentDeduplicator, TrackingService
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
from resq.rescue.intelligence import SearchIntelligenceEngine
from resq.rescue.models import SearchObservation
from resq.rescue.prioritization import IncidentPrioritizer
from resq.rescue.registry import IncidentRegistry
from resq.rescue.resources import RescueResourceRegistry
from resq.rescue.search import AdaptiveSearchPlanner
from resq.rescue.tasks import RescueTaskManager
from resq.simulation.drones.state import Vector3D


def observation(
    observation_id: str,
    *,
    confidence: float = 0.9,
    x: float = 10.0,
    track_id: str | None = None,
    time: float = 1.0,
) -> SearchObservation:
    return SearchObservation(
        observation_id=observation_id,
        drone_id="DRONE-1",
        observation_type="human_detection",
        confidence=confidence,
        simulation_time=time,
        simulation_position=Vector3D(x=x, y=10, z=20),
        track_id=track_id,
    )


def test_observation_creates_possible_survivor_incident() -> None:
    engine = SearchIntelligenceEngine()
    incident_id, is_new = engine.process_observation(observation("OBS-1"))

    incident = engine.registry.get_incident(incident_id)
    assert is_new
    assert incident.incident_type == IncidentType.POSSIBLE_SURVIVOR
    assert incident.status == IncidentStatus.UNVERIFIED


def test_missing_gps_is_supported_without_fabricated_coordinates() -> None:
    engine = SearchIntelligenceEngine()
    obs = SearchObservation(
        observation_id="OBS-NOGPS",
        drone_id="DRONE-1",
        observation_type="human_detection",
        confidence=0.7,
        simulation_time=2,
    )
    incident_id, _ = engine.process_observation(obs)
    incident = engine.registry.get_incident(incident_id)
    assert incident.latitude is None
    assert incident.longitude is None


def test_invalid_observation_confidence_is_rejected() -> None:
    with pytest.raises(ValueError):
        SearchObservation(
            observation_id="OBS-BAD",
            drone_id="DRONE-1",
            observation_type="human",
            confidence=1.2,
            simulation_time=0,
        )


def test_incident_lifecycle_and_history() -> None:
    registry = IncidentRegistry()
    registry.create_incident(
        IncidentType.POSSIBLE_SURVIVOR,
        incident_id="INC-1",
    )
    registry.verify("INC-1")
    registry.transition("INC-1", IncidentStatus.PRIORITIZED)
    registry.transition("INC-1", IncidentStatus.ASSIGNED)
    registry.transition("INC-1", IncidentStatus.IN_PROGRESS)
    resolved = registry.resolve("INC-1")

    assert resolved.status == IncidentStatus.RESOLVED
    assert len(registry.get_incident("INC-1").history) >= 3
    with pytest.raises(RuntimeError):
        registry.verify("INC-1")


def test_deduplicator_same_track_and_distinct_location() -> None:
    registry = IncidentRegistry()
    dedup = IncidentDeduplicator(registry, spatial_threshold_m=5)
    tracking = TrackingService()
    first = observation("A", x=10, track_id="TRACK-1")
    track = tracking.update(first)

    incident = registry.create_incident(
        IncidentType.POSSIBLE_SURVIVOR,
        incident_id="INC-TRACK",
        simulation_position=Vector3D(x=10, y=10, z=20),
        observation_ids=("A",),
    )
    incident = registry.update_incident("INC-TRACK", track_ids=(track.track_id,))
    assert dedup.associate(observation("B", x=10, track_id="TRACK-1")) is incident
    assert dedup.associate(observation("C", x=100, track_id="TRACK-2")) is None


def test_prioritization_is_explainable_and_finite() -> None:
    incident = IncidentRegistry().create_incident(
        IncidentType.POSSIBLE_SURVIVOR,
        incident_id="INC-P",
        confidence=0.9,
    )
    score = IncidentPrioritizer().calculate(
        incident,
        estimated_people=3,
        environmental_risk=0.8,
        exposure=0.9,
        access_difficulty=0.5,
    )

    assert 0 <= score.score <= 100
    assert score.priority in IncidentPriority
    assert score.explanation


def test_adaptive_search_and_coverage() -> None:
    region = OperationalZone(
        zone_id="REGION",
        min_x=0,
        max_x=100,
        min_y=0,
        max_y=100,
    )
    plan = AdaptiveSearchPlanner().create_grid_plan(
        "ADAPTIVE",
        region,
        2,
        2,
    )
    coverage = SearchCoverageService().analyze(
        [section.zone for section in plan.plan.sections],
        {"ADAPTIVE-zone-0", "ADAPTIVE-zone-1"},
    )

    assert len(plan.plan.sections) == 4
    assert coverage.coverage_percent == pytest.approx(50)
    assert coverage.unsearched_area == pytest.approx(5000)


def test_resource_assignment_and_release() -> None:
    resources = RescueResourceRegistry()
    resources.register_resource(
        "BOAT-1",
        ResourceType.RESCUE_BOAT,
        position=Vector3D(x=0, y=0, z=0),
        capabilities=("water_rescue",),
    )
    assigned = resources.assign("BOAT-1", "INC-1", "TASK-1")
    assert assigned.status == ResourceStatus.ASSIGNED
    released = resources.release("BOAT-1")
    assert released.status == ResourceStatus.AVAILABLE


def test_rescue_task_lifecycle_and_duplicate_prevention() -> None:
    tasks = RescueTaskManager()
    task = tasks.create_task("INC-1", "Verify possible survivor")
    tasks.validate_task(task.task_id)
    tasks.prioritize_task(task.task_id)
    tasks.ready_task(task.task_id)
    tasks.assign_task(task.task_id, "DRONE-1", ("BOAT-1",))
    tasks.start_task(task.task_id)
    with pytest.raises(ValueError, match="duplicate"):
        tasks.create_task("INC-1", "Verify possible survivor")
    completed = tasks.complete_task(task.task_id, "Operator verified.")
    assert completed.status == TaskStatus.COMPLETED


def test_decision_support_deduplicates_alerts_and_records_state() -> None:
    support = DecisionSupportService()
    first = support.create_recommendation(
        RecommendationType.VERIFICATION_REQUIRED,
        incident_ids=("INC-1",),
        confidence=0.8,
        reason="Human detection requires verification.",
    )
    duplicate = support.create_recommendation(
        RecommendationType.VERIFICATION_REQUIRED,
        incident_ids=("INC-1",),
        confidence=0.9,
        reason="Duplicate observation.",
    )
    acknowledged = support.acknowledge(first.recommendation_id)

    assert duplicate.recommendation_id == first.recommendation_id
    assert acknowledged.status == RecommendationStatus.ACKNOWLEDGED


def test_rescue_analytics_are_finite() -> None:
    registry = IncidentRegistry()
    registry.create_incident(
        IncidentType.POSSIBLE_SURVIVOR,
        incident_id="INC-1",
        confidence=0.8,
    )
    tasks = RescueTaskManager()
    resources = RescueResourceRegistry()
    analytics = RescueAnalyticsService(registry, tasks, resources).generate()

    assert analytics.total_incidents == 1
    assert 0 <= analytics.resource_utilization <= 1
