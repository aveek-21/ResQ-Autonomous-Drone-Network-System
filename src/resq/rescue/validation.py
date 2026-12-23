"""Structured rescue observation validation helpers."""

from resq.rescue.exceptions import InvalidObservationError
from resq.rescue.models import SearchObservation


class ObservationValidator:
    def validate(self, observation: SearchObservation) -> SearchObservation:
        if observation.confidence < 0 or observation.confidence > 1:
            raise InvalidObservationError(
                "Observation confidence must be between 0 and 1."
            )
        if observation.simulation_time < 0:
            raise InvalidObservationError(
                "Observation simulation time cannot be negative."
            )
        if not observation.drone_id.strip():
            raise InvalidObservationError("Observation drone ID cannot be empty.")
        return observation
