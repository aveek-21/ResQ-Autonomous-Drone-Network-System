"""Explainable risk-based incident prioritization."""

from __future__ import annotations

import math

from resq.rescue.enums import IncidentPriority
from resq.rescue.models import Incident, IncidentPriorityScore
from resq.rescue.registry import IncidentRegistry


class IncidentPrioritizer:
    def __init__(
        self,
        weights: dict[str, float] | None = None,
    ) -> None:
        self.weights = weights or {
            "population": 20.0,
            "confidence": 15.0,
            "environmental_risk": 25.0,
            "exposure": 15.0,
            "access_difficulty": 15.0,
            "time_sensitivity": 10.0,
        }
        if any(
            not math.isfinite(weight) or weight < 0 for weight in self.weights.values()
        ):
            raise ValueError("Priority weights must be finite and non-negative.")

    def calculate(
        self,
        incident: Incident,
        *,
        estimated_people: int | None = None,
        environmental_risk: float | None = None,
        exposure: float | None = None,
        access_difficulty: float | None = None,
        time_since_observation_seconds: float = 0.0,
    ) -> IncidentPriorityScore:
        if estimated_people is not None and estimated_people < 0:
            raise ValueError("Estimated people cannot be negative.")
        if time_since_observation_seconds < 0:
            raise ValueError("Time since observation cannot be negative.")

        people = min(1.0, (estimated_people or 1) / 5.0)
        confidence = max(0.0, min(1.0, incident.confidence))
        environment = self._normalize(environmental_risk)
        exposure_value = self._normalize(exposure)
        access = self._normalize(access_difficulty)
        time_value = min(1.0, time_since_observation_seconds / 3600.0)

        factors = {
            "population": people * self.weights["population"],
            "confidence": confidence * self.weights["confidence"],
            "environmental_risk": environment * self.weights["environmental_risk"],
            "exposure": exposure_value * self.weights["exposure"],
            "access_difficulty": access * self.weights["access_difficulty"],
            "time_sensitivity": time_value * self.weights["time_sensitivity"],
        }
        score = min(100.0, sum(factors.values()))
        if score >= 75:
            priority = IncidentPriority.CRITICAL
        elif score >= 55:
            priority = IncidentPriority.HIGH
        elif score >= 30:
            priority = IncidentPriority.NORMAL
        else:
            priority = IncidentPriority.LOW

        explanations = tuple(
            f"{name} contributed {value:.2f} points"
            for name, value in factors.items()
            if value > 0
        )
        return IncidentPriorityScore(
            incident_id=incident.incident_id,
            score=score,
            priority=priority,
            factors=factors,
            explanation=explanations,
        )

    def recalculate(
        self,
        registry: IncidentRegistry,
        incident_id: str,
        **context,
    ) -> IncidentPriorityScore:
        incident = registry.get_incident(incident_id)
        score = self.calculate(incident, **context)
        updated = incident.model_copy(update={"priority": score.priority})
        registry._incidents[incident_id] = updated
        return score

    def apply_operator_override(
        self,
        registry: IncidentRegistry,
        incident_id: str,
        priority: IncidentPriority,
        *,
        reason: str,
        source: str = "operator",
        simulation_time: float = 0.0,
    ) -> Incident:
        incident = registry.get_incident(incident_id)
        updated = incident.model_copy(
            update={
                "priority": priority,
                "metadata": {
                    **incident.metadata,
                    "priority_override": {
                        "priority": priority.value,
                        "reason": reason,
                        "source": source,
                        "simulation_time": simulation_time,
                    },
                },
            }
        )
        registry._incidents[incident_id] = updated
        return updated

    calculate_score = calculate

    @staticmethod
    def _normalize(value: float | None) -> float:
        if value is None:
            return 0.0
        if not math.isfinite(value):
            raise ValueError("Priority context values must be finite.")
        return min(1.0, max(0.0, value))
