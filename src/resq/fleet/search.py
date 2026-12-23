"""Deterministic coordinated search planning."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from resq.fleet.manager import FleetManager
from resq.fleet.zones import OperationalZone


class SearchPattern(StrEnum):
    GRID = "grid"
    PARALLEL_LAWNMOWER = "parallel_lawnmower"
    SECTOR = "sector"
    EXPANDING_SQUARE = "expanding_square"
    ADAPTIVE = "adaptive"


class SearchSection(BaseModel):
    model_config = ConfigDict(frozen=True)

    section_id: str
    zone: OperationalZone
    drone_id: str | None = None
    searched: bool = False


class SearchPlan(BaseModel):
    model_config = ConfigDict(frozen=True)

    plan_id: str
    pattern: SearchPattern
    sections: tuple[SearchSection, ...]

    @property
    def complete(self) -> bool:
        return bool(self.sections) and all(
            section.searched for section in self.sections
        )


class CoordinatedSearchPlanner:
    def create_grid_plan(
        self,
        plan_id: str,
        region: OperationalZone,
        columns: int,
        rows: int,
        fleet: FleetManager | None = None,
    ) -> SearchPlan:
        if columns <= 0 or rows <= 0:
            raise ValueError("Grid columns and rows must be positive.")
        width = (region.max_x - region.min_x) / columns
        height = (region.max_y - region.min_y) / rows
        sections: list[SearchSection] = []
        drone_ids = sorted(fleet.get_available_drones()) if fleet is not None else []
        for row in range(rows):
            for column in range(columns):
                index = row * columns + column
                section = SearchSection(
                    section_id=f"{plan_id}-{index}",
                    zone=OperationalZone(
                        zone_id=f"{plan_id}-zone-{index}",
                        min_x=region.min_x + column * width,
                        max_x=region.min_x + (column + 1) * width,
                        min_y=region.min_y + row * height,
                        max_y=region.min_y + (row + 1) * height,
                        min_altitude_m=region.min_altitude_m,
                        max_altitude_m=region.max_altitude_m,
                    ),
                    drone_id=drone_ids[index % len(drone_ids)] if drone_ids else None,
                )
                sections.append(section)
        return SearchPlan(
            plan_id=plan_id, pattern=SearchPattern.GRID, sections=tuple(sections)
        )

    def generate_grid_partition(
        self,
        region: OperationalZone,
        columns: int,
        rows: int,
    ) -> tuple[OperationalZone, ...]:
        plan = self.create_grid_plan(
            "partition",
            region,
            columns,
            rows,
        )
        return tuple(section.zone for section in plan.sections)

    def mark_searched(
        self,
        plan: SearchPlan,
        section_id: str,
    ) -> SearchPlan:
        sections = [
            section.model_copy(update={"searched": True})
            if section.section_id == section_id
            else section
            for section in plan.sections
        ]
        return plan.model_copy(update={"sections": tuple(sections)})

    def plan_grid_search(
        self,
        plan_id: str,
        region: OperationalZone,
        columns: int,
        rows: int,
        fleet: FleetManager | None = None,
    ) -> SearchPlan:
        return self.create_grid_plan(plan_id, region, columns, rows, fleet)
