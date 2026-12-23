"""Explainable rescue decision support with operator controls."""

from __future__ import annotations

from uuid import uuid4

from resq.rescue.enums import (
    RecommendationStatus,
    RecommendationType,
)
from resq.rescue.events import RescueEventRecorder
from resq.rescue.models import RescueRecommendation


class DecisionSupportService:
    def __init__(
        self,
        event_recorder: RescueEventRecorder | None = None,
    ) -> None:
        self.event_recorder = event_recorder or RescueEventRecorder()
        self._recommendations: dict[str, RescueRecommendation] = {}

    def create_recommendation(
        self,
        recommendation_type: RecommendationType,
        *,
        incident_ids: tuple[str, ...] = (),
        task_id: str | None = None,
        confidence: float = 1.0,
        reason: str,
        supporting_references: tuple[str, ...] = (),
        simulation_time: float = 0.0,
    ) -> RescueRecommendation:
        if not 0 <= confidence <= 1:
            raise ValueError("Recommendation confidence must be between 0 and 1.")
        for existing in self._recommendations.values():
            if (
                existing.status == RecommendationStatus.CREATED
                and existing.recommendation_type == recommendation_type
                and existing.incident_ids == incident_ids
                and existing.task_id == task_id
            ):
                return existing
        recommendation = RescueRecommendation(
            recommendation_id=f"REC-{uuid4().hex}",
            recommendation_type=recommendation_type,
            incident_ids=incident_ids,
            task_id=task_id,
            confidence=confidence,
            reason=reason,
            supporting_references=supporting_references,
            simulation_time=simulation_time,
        )
        self._recommendations[recommendation.recommendation_id] = recommendation
        self.event_recorder.record(
            "recommendation_created",
            incident_id=incident_ids[0] if incident_ids else None,
            task_id=task_id,
            simulation_time=simulation_time,
            metadata={"recommendation_id": recommendation.recommendation_id},
        )
        return recommendation

    recommend = create_recommendation

    def get_recommendation(self, recommendation_id: str) -> RescueRecommendation:
        if recommendation_id not in self._recommendations:
            raise KeyError(f"Recommendation not found: {recommendation_id}")
        return self._recommendations[recommendation_id]

    def get_all_recommendations(self) -> tuple[RescueRecommendation, ...]:
        return tuple(
            self._recommendations[key] for key in sorted(self._recommendations)
        )

    def set_status(
        self,
        recommendation_id: str,
        status: RecommendationStatus,
        *,
        simulation_time: float = 0.0,
        reason: str | None = None,
    ) -> RescueRecommendation:
        recommendation = self.get_recommendation(recommendation_id)
        updated = recommendation.model_copy(update={"status": status})
        self._recommendations[recommendation_id] = updated
        event_type = (
            "recommendation_acknowledged"
            if status == RecommendationStatus.ACKNOWLEDGED
            else "incident_updated"
        )
        self.event_recorder.record(
            event_type,
            incident_id=recommendation.incident_ids[0]
            if recommendation.incident_ids
            else None,
            task_id=recommendation.task_id,
            simulation_time=simulation_time,
            metadata={"status": status.value, "reason": reason},
        )
        return updated

    def acknowledge(
        self,
        recommendation_id: str,
        **kwargs,
    ) -> RescueRecommendation:
        return self.set_status(
            recommendation_id,
            RecommendationStatus.ACKNOWLEDGED,
            **kwargs,
        )

    def dismiss(
        self,
        recommendation_id: str,
        **kwargs,
    ) -> RescueRecommendation:
        return self.set_status(
            recommendation_id,
            RecommendationStatus.DISMISSED,
            **kwargs,
        )

    def approve(
        self,
        recommendation_id: str,
        **kwargs,
    ) -> RescueRecommendation:
        return self.set_status(
            recommendation_id,
            RecommendationStatus.APPROVED,
            **kwargs,
        )
