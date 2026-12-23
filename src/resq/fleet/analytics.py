"""Fleet-level operational analytics."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from resq.fleet.collision import CollisionAvoidance
from resq.fleet.manager import FleetManager
from resq.fleet.reassignment import MissionReassignmentService
from resq.fleet.zones import ZoneManager, ZoneStatus
from resq.mission.manager import MissionManager
from resq.mission.models import MissionStatus


class FleetAnalytics(BaseModel):
    model_config = ConfigDict(frozen=True)

    total_drones: int = Field(ge=0)
    available_drones: int = Field(ge=0)
    busy_drones: int = Field(ge=0)
    offline_drones: int = Field(ge=0)
    emergency_drones: int = Field(ge=0)
    active_missions: int = Field(ge=0)
    completed_missions: int = Field(ge=0)
    failed_missions: int = Field(ge=0)
    interrupted_missions: int = Field(ge=0)
    assignment_attempts: int = Field(ge=0)
    successful_assignments: int = Field(ge=0)
    assignment_success_rate: float = Field(ge=0.0, le=1.0)
    drone_utilization: float = Field(ge=0.0, le=1.0)
    fleet_availability: float = Field(ge=0.0, le=1.0)
    completed_search_zones: int = Field(ge=0)
    collision_risk_events: int = Field(ge=0)
    reassignment_events: int = Field(ge=0)


class FleetAnalyticsService:
    def __init__(
        self,
        fleet: FleetManager,
        mission_manager: MissionManager | None = None,
        zone_manager: ZoneManager | None = None,
        reassignment: MissionReassignmentService | None = None,
        collision: CollisionAvoidance | None = None,
    ) -> None:
        self.fleet = fleet
        self.mission_manager = mission_manager
        self.zone_manager = zone_manager
        self.reassignment = reassignment
        self.collision = collision
        self.assignment_attempts = 0
        self.successful_assignments = 0

    def record_assignment_attempt(self, successful: bool) -> None:
        self.assignment_attempts += 1
        if successful:
            self.successful_assignments += 1

    def generate(self) -> FleetAnalytics:
        snapshot = self.fleet.get_fleet_snapshot()
        missions = (
            self.mission_manager.missions if self.mission_manager is not None else {}
        )
        active = sum(
            mission.status in {MissionStatus.ASSIGNED, MissionStatus.IN_PROGRESS}
            for mission in missions.values()
        )
        completed = sum(
            mission.status == MissionStatus.COMPLETED for mission in missions.values()
        )
        failed = sum(
            mission.status == MissionStatus.FAILED for mission in missions.values()
        )
        interrupted = sum(
            mission.status == MissionStatus.CANCELLED for mission in missions.values()
        )
        if self.assignment_attempts:
            assignment_rate = self.successful_assignments / self.assignment_attempts
        else:
            assignment_rate = 1.0 if not missions else 0.0
        total = snapshot.total_drones
        busy = snapshot.busy_drones
        available = snapshot.available_drones
        drone_utilization = busy / total if total else 0.0
        fleet_availability = available / total if total else 0.0

        completed_zones = 0
        if self.zone_manager is not None:
            completed_zones = sum(
                zone.status == ZoneStatus.COMPLETED
                for zone in self.zone_manager.get_all_zones().values()
            )

        collision_events = (
            len(self.collision.event_recorder.events)
            if self.collision is not None
            else 0
        )
        reassignment_events = len(self.reassignment.history) if self.reassignment else 0

        return FleetAnalytics(
            total_drones=total,
            available_drones=available,
            busy_drones=busy,
            offline_drones=snapshot.offline_drones,
            emergency_drones=snapshot.emergency_drones,
            active_missions=active,
            completed_missions=completed,
            failed_missions=failed,
            interrupted_missions=interrupted,
            assignment_attempts=self.assignment_attempts,
            successful_assignments=self.successful_assignments,
            assignment_success_rate=assignment_rate,
            drone_utilization=drone_utilization,
            fleet_availability=fleet_availability,
            completed_search_zones=completed_zones,
            collision_risk_events=collision_events,
            reassignment_events=reassignment_events,
        )

    def generate_analytics(self) -> FleetAnalytics:
        return self.generate()
