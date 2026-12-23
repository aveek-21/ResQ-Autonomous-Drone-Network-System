"""Base external adapter behavior."""

from __future__ import annotations

from datetime import UTC, datetime

from resq.integration.interfaces import DroneAdapter
from resq.integration.models import ConnectionState, IntegrationHealth


class ExternalAdapterBase(DroneAdapter):
    def __init__(self) -> None:
        self.connection = ConnectionState.DISCONNECTED

    async def connect(self) -> ConnectionState:
        self.connection = ConnectionState.CONNECTED
        return self.connection

    async def disconnect(self) -> ConnectionState:
        self.connection = ConnectionState.DISCONNECTED
        return self.connection

    async def health_check(self) -> IntegrationHealth:
        return IntegrationHealth(
            ros2_connected=self.connection == ConnectionState.CONNECTED,
            px4_connected=self.connection == ConnectionState.CONNECTED,
            gazebo_connected=self.connection == ConnectionState.CONNECTED,
            last_updated_at=datetime.now(UTC),
        )
