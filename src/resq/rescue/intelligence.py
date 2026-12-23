"""Central search observation intelligence engine."""

from __future__ import annotations

from resq.rescue.deduplication import IncidentDeduplicator
from resq.rescue.enums import IncidentType
from resq.rescue.events import RescueEventRecorder
from resq.rescue.models import SearchObservation
from resq.rescue.registry import IncidentRegistry


class SearchIntelligenceEngine:
    def __init__(
        self,
        registry: IncidentRegistry | None = None,
        deduplicator: IncidentDeduplicator | None = None,
        event_recorder: RescueEventRecorder | None = None,
    ) -> None:
        self.registry = registry or IncidentRegistry()
        self.deduplicator = deduplicator or IncidentDeduplicator(self.registry)
        self.event_recorder = event_recorder or RescueEventRecorder()
        self.observations: dict[str, SearchObservation] = {}

    def process_observation(
        self,
        observation: SearchObservation,
    ) -> tuple[str, bool]:
        if observation.observation_id in self.observations:
            return self._incident_for_observation(observation.observation_id), False
        self.observations[observation.observation_id] = observation

        incident = self.deduplicator.associate(observation)
        if incident is None:
            incident_type = (
                IncidentType.POSSIBLE_SURVIVOR
                if observation.observation_type.lower()
                in {
                    "human",
                    "person",
                    "survivor",
                    "human_detection",
                }
                else IncidentType.BLOCKED_ROAD
                if "road" in observation.observation_type.lower()
                else IncidentType.DAMAGED_INFRASTRUCTURE
            )
            incident = self.registry.create_incident(
                incident_type,
                confidence=observation.confidence,
                latitude=observation.latitude,
                longitude=observation.longitude,
                simulation_position=observation.simulation_position,
                simulation_time=observation.simulation_time,
                source_drone_ids=(observation.drone_id,),
                observation_ids=(observation.observation_id,),
            )
            if observation.track_id:
                incident = self.registry.update_incident(
                    incident.incident_id,
                    track_ids=(observation.track_id,),
                )
            is_new = True
        else:
            is_new = False
            self.registry.update_incident(
                incident.incident_id,
                confidence=max(incident.confidence, observation.confidence),
                last_observed_at=observation.simulation_time,
                source_drone_ids=tuple(
                    sorted(set(incident.source_drone_ids) | {observation.drone_id})
                ),
                observation_ids=tuple(
                    sorted(set(incident.observation_ids) | {observation.observation_id})
                ),
                track_ids=tuple(
                    sorted(
                        set(incident.track_ids)
                        | ({observation.track_id} if observation.track_id else set())
                    )
                ),
            )
            incident = self.registry.get_incident(incident.incident_id)

        self.event_recorder.record(
            "observation_received",
            incident_id=incident.incident_id,
            simulation_time=observation.simulation_time,
            source=observation.drone_id,
            metadata={
                "observation_id": observation.observation_id,
                "new_incident": is_new,
            },
        )
        return incident.incident_id, is_new

    process = process_observation

    def get_observation(self, observation_id: str) -> SearchObservation:
        if observation_id not in self.observations:
            raise KeyError(f"Observation not found: {observation_id}")
        return self.observations[observation_id]

    def _incident_for_observation(self, observation_id: str) -> str:
        for incident in self.registry.list_incidents():
            if observation_id in incident.observation_ids:
                return incident.incident_id
        raise KeyError(f"No incident found for observation: {observation_id}")
