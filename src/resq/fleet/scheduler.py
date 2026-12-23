"""Priority-aware concurrent mission scheduling."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from resq.fleet.allocator import GreedyTaskAllocator
from resq.fleet.manager import FleetManager
from resq.mission.manager import MissionManager
from resq.mission.models import MissionStatus
from resq.simulation.safety import SafetyManager


class MissionPriority(IntEnum):
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass(frozen=True)
class ScheduledMission:
    mission_id: str
    priority: int
    assigned_drone_id: str | None


class FleetScheduler:
    def __init__(
        self,
        fleet: FleetManager,
        mission_manager: MissionManager,
        safety_manager: SafetyManager,
        allocator: GreedyTaskAllocator | None = None,
    ) -> None:
        self.fleet = fleet
        self.mission_manager = mission_manager
        self.safety_manager = safety_manager
        self.allocator = allocator or GreedyTaskAllocator(mission_manager)
        self.history: list[ScheduledMission] = []

    def schedule(self) -> tuple[ScheduledMission, ...]:
        pending = [
            mission
            for mission in self.mission_manager.missions.values()
            if mission.status == MissionStatus.PENDING
        ]
        result = self.allocator.allocate(self.fleet, pending, self.safety_manager)
        scheduled: list[ScheduledMission] = []
        for allocation in result.assignments:
            mission = self.mission_manager.assign_mission(
                allocation.mission_id,
                allocation.drone_id,
            )
            item = ScheduledMission(
                mission_id=mission.mission_id,
                priority=mission.priority,
                assigned_drone_id=allocation.drone_id,
            )
            scheduled.append(item)
            self.history.append(item)
        return tuple(scheduled)

    def schedule_pending_missions(self) -> tuple[ScheduledMission, ...]:
        return self.schedule()
