"""PX4 SITL adapter interface.

This module provides the typed adapter boundary. ROS 2/DDS runtime imports are
intentionally isolated and must be supplied by the Ubuntu ROS 2 workspace.
"""

from __future__ import annotations

from resq.integration.adapters.base import ExternalAdapterBase
from resq.integration.exceptions import AdapterUnavailableError


class PX4SITLAdapter(ExternalAdapterBase):
    def __init__(self, namespace: str = "/px4") -> None:
        super().__init__()
        self.namespace = namespace

    async def connect(self):
        raise AdapterUnavailableError(
            "PX4 SITL runtime is unavailable. Run the ROS 2 workspace in Ubuntu."
        )

    async def discover_vehicles(self):
        raise AdapterUnavailableError("PX4 SITL runtime is unavailable.")

    async def get_vehicle_status(self, vehicle_id: str):
        raise AdapterUnavailableError("PX4 SITL runtime is unavailable.")

    async def get_telemetry(self, vehicle_id: str):
        raise AdapterUnavailableError("PX4 SITL runtime is unavailable.")
