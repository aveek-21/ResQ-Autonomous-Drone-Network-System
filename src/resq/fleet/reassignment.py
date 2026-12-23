"""Dynamic mission reassignment coordination."""

from __future__ import annotations

from dataclasses import dataclass

from resq.fleet.allocator import GreedyTaskAllocator
from resq.fleet.manager import FleetManager
from resq.mission.manager import MissionManager
from resq.mission.models import MissionStatus
from resq.simulation.safety import SafetyManager


@dataclass(frozen=True)
class ReassignmentRecord:
    mission_id: str
    previous_drone_id: str | None
    replacement_drone_id: str | None
    reason: str


class MissionReassignmentService:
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
        self.history: list[ReassignmentRecord] = []

    def reassign(
        self,
        mission_id: str,
        reason: str,
    ) -> ReassignmentRecord:
        mission = self.mission_manager.get_mission(mission_id)
        previous = mission.assigned_drone_id
        if mission.status not in {MissionStatus.ASSIGNED, MissionStatus.IN_PROGRESS}:
            raise RuntimeError("Only assigned or active missions can be reassigned.")

        if mission.status == MissionStatus.IN_PROGRESS:
            mission = self.mission_manager.interrupt_mission_for_return(mission_id)
        else:
            mission = self.mission_manager.cancel_mission(mission_id)

        mission.status = MissionStatus.PENDING
        mission.assigned_drone_id = None
        mission.navigation_path = None

        result = self.allocator.allocate(
            self.fleet,
            [mission],
            self.safety_manager,
        )
        replacement = result.assignments[0].drone_id if result.assignments else None
        if replacement is not None:
            mission = self.mission_manager.assign_mission(mission_id, replacement)

        record = ReassignmentRecord(
            mission_id=mission_id,
            previous_drone_id=previous,
            replacement_drone_id=replacement,
            reason=reason,
        )
        self.history.append(record)
        return record

    def reassign_mission(
        self,
        mission_id: str,
        reason: str,
    ) -> ReassignmentRecord:
        return self.reassign(mission_id, reason)
