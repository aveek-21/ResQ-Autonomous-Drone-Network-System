"""Rescue assignment and decision-support integration."""

from __future__ import annotations

from resq.fleet.manager import FleetManager
from resq.rescue.decision_support import DecisionSupportService
from resq.rescue.models import Incident
from resq.rescue.resources import RescueResourceRegistry
from resq.rescue.tasks import RescueTaskManager


class RescueAssignmentService:
    def __init__(
        self,
        resource_registry: RescueResourceRegistry,
        task_manager: RescueTaskManager,
        fleet: FleetManager | None = None,
        decision_support: DecisionSupportService | None = None,
    ) -> None:
        self.resource_registry = resource_registry
        self.task_manager = task_manager
        self.fleet = fleet
        self.decision_support = decision_support or DecisionSupportService()

    def recommend_resources(
        self,
        incident: Incident,
        required_capabilities: tuple[str, ...] = (),
    ) -> tuple[tuple[float, object], ...]:
        return self.resource_registry.find_suitable(
            incident.simulation_position,
            required_capabilities,
        )

    def get_available_drones(self) -> dict:
        if self.fleet is None:
            return {}
        return self.fleet.get_available_drones()
