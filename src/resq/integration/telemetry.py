"""Telemetry normalization, freshness, and buffering."""

from __future__ import annotations

import math
from collections import deque
from datetime import UTC, datetime

from resq.integration.models import NormalizedTelemetry


class TelemetryPipeline:
    def __init__(
        self,
        stale_after_seconds: float = 10.0,
        history_limit: int = 1000,
    ) -> None:
        if stale_after_seconds < 0 or history_limit < 1:
            raise ValueError("Invalid telemetry pipeline configuration.")
        self.stale_after_seconds = stale_after_seconds
        self._history: dict[str, deque[NormalizedTelemetry]] = {}

    def ingest(self, telemetry: NormalizedTelemetry) -> NormalizedTelemetry:
        if telemetry.latitude is not None and not math.isfinite(telemetry.latitude):
            raise ValueError("Latitude must be finite.")
        if telemetry.longitude is not None and not math.isfinite(telemetry.longitude):
            raise ValueError("Longitude must be finite.")
        history = self._history.setdefault(
            telemetry.vehicle_id,
            deque(maxlen=1000),
        )
        history.append(telemetry)
        return telemetry

    def latest(self, vehicle_id: str) -> NormalizedTelemetry | None:
        history = self._history.get(vehicle_id)
        return history[-1] if history else None

    def history(
        self, vehicle_id: str, limit: int = 100
    ) -> tuple[NormalizedTelemetry, ...]:
        history = self._history.get(vehicle_id)
        if not history:
            return ()
        return tuple(list(history)[-limit:])

    def is_stale(
        self,
        telemetry: NormalizedTelemetry,
        now: datetime | None = None,
    ) -> bool:
        now = now or datetime.now(UTC)
        return (now - telemetry.timestamp).total_seconds() > self.stale_after_seconds
