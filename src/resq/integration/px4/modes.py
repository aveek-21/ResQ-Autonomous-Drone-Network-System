"""ResQ-to-PX4 mode mapping for supported SITL operations."""

from enum import StrEnum


class PX4Mode(StrEnum):
    READY = "ready"
    ARMED = "armed"
    TAKEOFF = "takeoff"
    HOLD = "hold"
    OFFBOARD = "offboard"
    RTL = "rtl"
    LAND = "land"
    EMERGENCY = "emergency"
