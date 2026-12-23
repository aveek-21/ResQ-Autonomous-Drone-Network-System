"""Adaptive rescue search planning built over the fleet search interface."""

from __future__ import annotations

from dataclasses import dataclass

from resq.fleet.manager import FleetManager
from resq.fleet.search import CoordinatedSearchPlanner, SearchPlan
from resq.fleet.zones import OperationalZone
from resq.rescue.models import Incident


@dataclass(frozen=True)
class AdaptiveSearchResult:
    plan: SearchPlan
    incident_ids: tuple[str, ...]


class AdaptiveSearchPlanner:
    def __init__(self, fleet: FleetManager | None = None) -> None:
        self.fleet = fleet
        self.planner = CoordinatedSearchPlanner()
        self.history: list[SearchPlan] = []

    def create_grid_plan(
        self,
        plan_id: str,
        region: OperationalZone,
        columns: int,
        rows: int,
        incidents: list[Incident] | None = None,
    ) -> AdaptiveSearchResult:
        plan = self.planner.create_grid_plan(
            plan_id,
            region,
            columns,
            rows,
            self.fleet,
        )
        self.history.append(plan)
        return AdaptiveSearchResult(
            plan=plan,
            incident_ids=tuple(
                incident.incident_id
                for incident in sorted(
                    incidents or [],
                    key=lambda item: item.incident_id,
                )
            ),
        )

    def replan(
        self,
        plan_id: str,
        region: OperationalZone,
        columns: int,
        rows: int,
        incidents: list[Incident] | None = None,
    ) -> AdaptiveSearchResult:
        return self.create_grid_plan(plan_id, region, columns, rows, incidents)

    def mark_unavailable(
        self,
        plan: SearchPlan,
        drone_id: str,
    ) -> SearchPlan:
        sections = tuple(
            section.model_copy(update={"drone_id": None})
            if section.drone_id == drone_id
            else section
            for section in plan.sections
        )
        updated = plan.model_copy(update={"sections": sections})
        self.history.append(updated)
        return updated
