"""Extensible search optimization helpers."""

from resq.fleet.zones import OperationalZone


def minimize_zone_overlap(
    zones: tuple[OperationalZone, ...],
) -> tuple[OperationalZone, ...]:
    """Return zones in deterministic left-to-right, bottom-to-top order."""
    return tuple(
        sorted(
            zones,
            key=lambda zone: (zone.min_y, zone.min_x, zone.zone_id),
        )
    )
