"""Safe PX4 Offboard setpoint validation."""

from __future__ import annotations

from dataclasses import dataclass

from resq.integration.coordinate import validate_setpoint


@dataclass(frozen=True)
class OffboardSetpoint:
    position_enu_m: tuple[float, float, float]
    yaw_rad: float

    def __post_init__(self) -> None:
        position = validate_setpoint(self.position_enu_m)
        object.__setattr__(self, "position_enu_m", position)
