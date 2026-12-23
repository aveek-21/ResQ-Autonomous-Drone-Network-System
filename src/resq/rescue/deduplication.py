"""Incident deduplication and survivor track continuity."""

from __future__ import annotations

import math

from resq.rescue.models import SearchObservation, SurvivorTrack
from resq.rescue.registry import IncidentRegistry


class IncidentDeduplicator:
    def __init__(
        self,
        registry: IncidentRegistry,
        spatial_threshold_m: float = 10.0,
        temporal_threshold_seconds: float = 30.0,
        tracking_service=None,
    ) -> None:
        if spatial_threshold_m < 0 or temporal_threshold_seconds < 0:
            raise ValueError("Deduplication thresholds must be non-negative.")
        self.registry = registry
        self.spatial_threshold_m = spatial_threshold_m
        self.temporal_threshold_seconds = temporal_threshold_seconds
        self.tracking = tracking_service or TrackingService()

    def associate(self, observation: SearchObservation):
        self.tracking.update(observation)
        candidates = []
        for incident in self.registry.list_incidents():
            if incident.incident_id not in {*incident.track_ids}:
                pass
            if (
                observation.track_id is not None
                and observation.track_id in incident.track_ids
            ):
                candidates.append((0.0, incident))
                continue
            if (
                observation.simulation_position is not None
                and incident.simulation_position is not None
            ):
                dx = observation.simulation_position.x - incident.simulation_position.x
                dy = observation.simulation_position.y - incident.simulation_position.y
                distance = math.hypot(dx, dy)
                elapsed = abs(observation.simulation_time - incident.last_observed_at)
                if (
                    distance <= self.spatial_threshold_m
                    and elapsed <= self.temporal_threshold_seconds
                ):
                    candidates.append((distance, incident))
        if not candidates:
            return None
        _, incident = min(candidates, key=lambda item: (item[0], item[1].incident_id))
        return incident

    def find_duplicates(self, observation: SearchObservation) -> tuple[str, ...]:
        incident = self.associate(observation)
        return (incident.incident_id,) if incident is not None else ()

    def merge(self, target_incident_id: str, source_incident_id: str) -> object:
        target = self.registry.get_incident(target_incident_id)
        source = self.registry.get_incident(source_incident_id)
        if target.incident_id == source.incident_id:
            raise ValueError("Cannot merge an incident with itself.")
        merged = target.model_copy(
            update={
                "confidence": max(target.confidence, source.confidence),
                "source_drone_ids": tuple(
                    sorted(set(target.source_drone_ids) | set(source.source_drone_ids))
                ),
                "observation_ids": tuple(
                    sorted(set(target.observation_ids) | set(source.observation_ids))
                ),
                "track_ids": tuple(
                    sorted(set(target.track_ids) | set(source.track_ids))
                ),
                "assigned_resource_ids": tuple(
                    sorted(
                        set(target.assigned_resource_ids)
                        | set(source.assigned_resource_ids)
                    )
                ),
                "assigned_task_ids": tuple(
                    sorted(
                        set(target.assigned_task_ids) | set(source.assigned_task_ids)
                    )
                ),
                "metadata": {
                    **target.metadata,
                    "merged_incident_ids": tuple(
                        set(
                            (target.metadata.get("merged_incident_ids") or ())
                            | {source.incident_id}
                        )
                    ),
                },
            }
        )
        self.registry._incidents[target_incident_id] = merged
        return merged

    merge_incidents = merge
    find_duplicates_for_observation = find_duplicates


class TrackingService:
    def __init__(self) -> None:
        self._tracks: dict[str, SurvivorTrack] = {}

    def update(self, observation: SearchObservation) -> SurvivorTrack:
        track_id = observation.track_id or f"OBS-{observation.observation_id}"
        existing = self._tracks.get(track_id)
        position = observation.simulation_position
        if existing is None:
            track = SurvivorTrack(
                track_id=track_id,
                first_observed_at=observation.simulation_time,
                last_observed_at=observation.simulation_time,
                last_position=position,
                observation_count=1,
                reporting_drone_ids=(observation.drone_id,),
                observation_ids=(observation.observation_id,),
            )
        else:
            elapsed = max(0.0, observation.simulation_time - existing.last_observed_at)
            movement = existing.movement_vector
            if (
                position is not None
                and existing.last_position is not None
                and elapsed > 0
            ):
                from resq.simulation.drones.state import Vector3D

                movement = Vector3D(
                    x=(position.x - existing.last_position.x) / elapsed,
                    y=(position.y - existing.last_position.y) / elapsed,
                    z=(position.z - existing.last_position.z) / elapsed,
                )
            track = existing.model_copy(
                update={
                    "last_observed_at": observation.simulation_time,
                    "last_position": position
                    if position is not None
                    else existing.last_position,
                    "movement_vector": movement,
                    "observation_count": existing.observation_count + 1,
                    "reporting_drone_ids": tuple(
                        sorted(
                            set(existing.reporting_drone_ids) | {observation.drone_id}
                        )
                    ),
                    "observation_ids": tuple(
                        sorted(
                            set(existing.observation_ids) | {observation.observation_id}
                        )
                    ),
                }
            )
        self._tracks[track_id] = track
        return track

    def get_track(self, track_id: str) -> SurvivorTrack:
        if track_id not in self._tracks:
            raise KeyError(f"Track not found: {track_id}")
        return self._tracks[track_id]

    get = get_track

    def get_all_tracks(self) -> dict[str, SurvivorTrack]:
        return self._tracks.copy()
