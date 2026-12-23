"""Recovery event models for ResQ monitoring."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RecoveryEventType(StrEnum):
    """Types of autonomous recovery events."""

    RETURN_HOME_STARTED = "return_home_started"
    LOW_BATTERY_RETURN_TRIGGERED = "low_battery_return_triggered"
    COMMUNICATION_LOST = "communication_lost"
    LANDING_STARTED = "landing_started"
    LANDING_COMPLETED = "landing_completed"
    RECOVERY_INTERRUPTED = "recovery_interrupted"
    RECOVERY_FAILED = "recovery_failed"


class RecoveryEvent(BaseModel):
    """Immutable record of a drone recovery event."""

    model_config = ConfigDict(frozen=True)

    event_id: str = Field(min_length=1)
    drone_id: str = Field(min_length=1)
    event_type: RecoveryEventType
    simulation_time: float = Field(ge=0)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    message: str = Field(min_length=1)
    metadata: dict[str, str | int | float | bool | None] = Field(
        default_factory=dict
    )

    @field_validator("simulation_time")
    @classmethod
    def validate_simulation_time(cls, value: float) -> float:
        """Reject non-finite simulation timestamps."""
        if not math.isfinite(value):
            raise ValueError("simulation_time must be finite.")
        return value
