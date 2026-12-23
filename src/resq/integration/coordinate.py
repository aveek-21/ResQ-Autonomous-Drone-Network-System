"""Explicit coordinate-frame and unit conversions."""

from __future__ import annotations

import math


def ned_to_enu(ned: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert NED (north, east, down) to ENU (east, north, up)."""
    north, east, down = ned
    return east, north, -down


def enu_to_ned(enu: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert ENU (east, north, up) to NED (north, east, down)."""
    east, north, up = enu
    return north, east, -up


def validate_setpoint(
    position_m: tuple[float, float, float],
) -> tuple[float, float, float]:
    if len(position_m) != 3:
        raise ValueError("Setpoint must contain x, y, and z.")
    if any(not math.isfinite(value) for value in position_m):
        raise ValueError("Setpoint values must be finite.")
    return position_m


def normalize_heading_degrees(degrees: float) -> float:
    if not math.isfinite(degrees):
        raise ValueError("Heading must be finite.")
    return degrees % 360.0
