"""Search coverage estimates for rectangular simulation zones."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from resq.fleet.zones import OperationalZone


class CoverageReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    total_area: float
    searched_area: float
    unsearched_area: float
    overlap_area: float
    coverage_percent: float
    zone_status: dict[str, str]


class SearchCoverageService:
    def analyze(
        self,
        regions: list[OperationalZone],
        searched_zone_ids: set[str] | None = None,
    ) -> CoverageReport:
        searched_ids = searched_zone_ids or set()
        total = 0.0
        searched = 0.0
        overlap = 0.0
        statuses: dict[str, str] = {}

        for region in regions:
            area = (region.max_x - region.min_x) * (region.max_y - region.min_y)
            total += area
            if region.zone_id in searched_ids:
                searched += area
                statuses[region.zone_id] = "searched"
            else:
                statuses[region.zone_id] = "unsearched"

        for index, first in enumerate(regions):
            for second in regions[index + 1 :]:
                overlap_width = max(
                    0.0,
                    min(first.max_x, second.max_x) - max(first.min_x, second.min_x),
                )
                overlap_height = max(
                    0.0,
                    min(first.max_y, second.max_y) - max(first.min_y, second.min_y),
                )
                overlap += overlap_width * overlap_height

        effective_searched = min(searched, total)
        return CoverageReport(
            total_area=total,
            searched_area=effective_searched,
            unsearched_area=max(0.0, total - effective_searched),
            overlap_area=overlap,
            coverage_percent=(effective_searched / total * 100.0 if total > 0 else 0.0),
            zone_status=statuses,
        )

    calculate = analyze

    def generate_report(
        self,
        regions: list[OperationalZone],
        searched_zone_ids: set[str] | None = None,
    ) -> CoverageReport:
        return self.analyze(regions, searched_zone_ids)
