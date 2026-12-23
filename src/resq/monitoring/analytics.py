"""Recovery analytics data models."""

from __future__ import annotations

import math
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from resq.monitoring.recovery import RecoveryEventType


class RecoveryStatistics(BaseModel):
    """Aggregated statistics for autonomous drone recovery."""

    model_config = ConfigDict(frozen=True)

    total_events: int = Field(default=0, ge=0)
    events_by_type: dict[RecoveryEventType, int] = Field(default_factory=dict)
    events_by_drone: dict[str, int] = Field(default_factory=dict)
    successful_landings: int = Field(default=0, ge=0)
    failed_recoveries: int = Field(default=0, ge=0)
    interrupted_recoveries: int = Field(default=0, ge=0)


class RecoveryDiagnosticSummary(BaseModel):
    """Diagnostic summary of recovery activity for one drone."""

    model_config = ConfigDict(frozen=True)

    drone_id: str = Field(min_length=1)
    total_events: int = Field(default=0, ge=0)
    communication_losses: int = Field(default=0, ge=0)
    successful_landings: int = Field(default=0, ge=0)
    failed_recoveries: int = Field(default=0, ge=0)
    interrupted_recoveries: int = Field(default=0, ge=0)
    latest_event_type: RecoveryEventType | None = None
    latest_event_timestamp: datetime | None = None
    has_unresolved_issue: bool = False


class RecoveryPerformanceMetrics(BaseModel):
    """Performance metrics for an individual drone or the entire fleet.

    A missing drone_id represents fleet-level metrics.
    Rates and reliability scores are expressed as percentages.
    """

    model_config = ConfigDict(frozen=True)

    drone_id: str | None = None

    total_recovery_attempts: int = Field(default=0, ge=0)
    successful_recoveries: int = Field(default=0, ge=0)
    failed_recoveries: int = Field(default=0, ge=0)
    interrupted_recoveries: int = Field(default=0, ge=0)
    communication_losses: int = Field(default=0, ge=0)

    recovery_success_rate_percent: float = Field(default=0.0, ge=0, le=100)
    recovery_failure_rate_percent: float = Field(default=0.0, ge=0, le=100)
    communication_loss_rate_percent: float = Field(default=0.0, ge=0, le=100)

    average_recovery_duration_seconds: float | None = Field(
        default=None,
        ge=0,
    )

    reliability_score: float = Field(default=0.0, ge=0, le=100)

    @field_validator(
        "recovery_success_rate_percent",
        "recovery_failure_rate_percent",
        "communication_loss_rate_percent",
        "reliability_score",
    )
    @classmethod
    def validate_finite_percentages(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Percentage metrics must be finite.")
        return value

    @field_validator("average_recovery_duration_seconds")
    @classmethod
    def validate_finite_duration(
        cls,
        value: float | None,
    ) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Recovery duration must be finite.")
        return value
