"""Operational zones and zone assignment management."""

from __future__ import annotations

import math
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from resq.simulation.drones.state import Vector3D


class ZoneStatus(StrEnum):
    UNASSIGNED = "unassigned"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class ZoneShape(StrEnum):
    RECTANGLE = "rectangle"
    POLYGON = "polygon"


class OperationalZone(BaseModel):
    model_config = ConfigDict(frozen=True)

    zone_id: str = Field(min_length=1)
    zone_type: ZoneShape = ZoneShape.RECTANGLE
    min_x: float
    max_x: float
    min_y: float
    max_y: float
    min_altitude_m: float = 0.0
    max_altitude_m: float = 120.0
    status: ZoneStatus = ZoneStatus.UNASSIGNED

    @model_validator(mode="after")
    def validate_boundaries(self) -> OperationalZone:
        values = (
            self.min_x,
            self.max_x,
            self.min_y,
            self.max_y,
            self.min_altitude_m,
            self.max_altitude_m,
        )
        if any(not math.isfinite(value) for value in values):
            raise ValueError("Zone boundaries must be finite.")
        if self.min_x >= self.max_x or self.min_y >= self.max_y:
            raise ValueError("Invalid rectangular zone boundaries.")
        if self.min_altitude_m < 0 or self.min_altitude_m >= self.max_altitude_m:
            raise ValueError("Invalid altitude boundaries.")
        return self

    def contains(self, position: Vector3D) -> bool:
        return (
            self.min_x <= position.x <= self.max_x
            and self.min_y <= position.y <= self.max_y
            and self.min_altitude_m <= position.z <= self.max_altitude_m
        )


RectangularZone = OperationalZone


class ZoneAssignment(BaseModel):
    model_config = ConfigDict(frozen=True)

    zone_id: str
    drone_id: str


class ZoneManager:
    def __init__(self) -> None:
        self._zones: dict[str, OperationalZone] = {}
        self._assignments: dict[str, str] = {}

    def create_zone(self, zone: OperationalZone) -> OperationalZone:
        if zone.zone_id in self._zones:
            raise ValueError(f"Zone already exists: {zone.zone_id}")
        self._zones[zone.zone_id] = zone
        return zone

    def add_zone(self, zone: OperationalZone) -> OperationalZone:
        return self.create_zone(zone)

    def get_zone(self, zone_id: str) -> OperationalZone:
        if zone_id not in self._zones:
            raise KeyError(f"Zone not found: {zone_id}")
        return self._zones[zone_id]

    def get_all_zones(self) -> dict[str, OperationalZone]:
        return self._zones.copy()

    def assign_zone(self, zone_id: str, drone_id: str) -> ZoneAssignment:
        zone = self.get_zone(zone_id)
        if zone_id in self._assignments:
            raise ValueError(f"Zone already assigned: {zone_id}")
        if drone_id in self._assignments.values():
            raise ValueError(f"Drone already assigned to a zone: {drone_id}")
        self._assignments[zone_id] = drone_id
        self._zones[zone_id] = zone.model_copy(update={"status": ZoneStatus.ASSIGNED})
        return ZoneAssignment(zone_id=zone_id, drone_id=drone_id)

    def release_zone(self, zone_id: str) -> None:
        if zone_id not in self._assignments:
            raise KeyError(f"Zone is not assigned: {zone_id}")
        zone = self.get_zone(zone_id)
        del self._assignments[zone_id]
        self._zones[zone_id] = zone.model_copy(update={"status": ZoneStatus.UNASSIGNED})

    def complete_zone(self, zone_id: str) -> None:
        zone = self.get_zone(zone_id)
        if zone_id not in self._assignments:
            raise RuntimeError("Only assigned zones can be completed.")
        del self._assignments[zone_id]
        self._zones[zone_id] = zone.model_copy(update={"status": ZoneStatus.COMPLETED})

    def get_assignment(self, zone_id: str) -> str | None:
        return self._assignments.get(zone_id)

    def reassign_zone(self, zone_id: str, drone_id: str) -> ZoneAssignment:
        if zone_id not in self._assignments:
            raise KeyError(f"Zone is not assigned: {zone_id}")
        old_drone = self._assignments[zone_id]
        if drone_id in self._assignments.values():
            raise ValueError(f"Drone already assigned to a zone: {drone_id}")
        del self._assignments[zone_id]
        if old_drone == drone_id:
            raise ValueError("Replacement drone must differ.")
        self._assignments[zone_id] = drone_id
        zone = self.get_zone(zone_id)
        self._zones[zone_id] = zone.model_copy(update={"status": ZoneStatus.ASSIGNED})
        return ZoneAssignment(zone_id=zone_id, drone_id=drone_id)

    def overlapping_zones(self, zone_id: str) -> tuple[str, ...]:
        zone = self.get_zone(zone_id)
        overlaps: list[str] = []
        for candidate_id, candidate in self._zones.items():
            if candidate_id == zone_id:
                continue
            if (
                zone.min_x <= candidate.max_x
                and candidate.min_x <= zone.max_x
                and zone.min_y <= candidate.max_y
                and candidate.min_y <= zone.max_y
            ):
                overlaps.append(candidate_id)
        return tuple(sorted(overlaps))
