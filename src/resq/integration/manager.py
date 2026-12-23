"""Coordinates external adapters while preserving the internal simulator."""

from __future__ import annotations

from datetime import UTC, datetime

from resq.integration.interfaces import DroneAdapter
from resq.integration.models import IntegrationHealth
from resq.integration.registry import VehicleRegistry


class IntegrationManager:
    def __init__(
        self,
        adapter: DroneAdapter | None = None,
    ) -> None:
        self.adapter = adapter
        self.registry = VehicleRegistry()

    async def connect(self):
        if self.adapter is None:
            return None
        state = await self.adapter.connect()
        return state

    async def discover(self) -> tuple[str, ...]:
        if self.adapter is None:
            return ()
        return await self.adapter.discover_vehicles()

    async def refresh_health(self) -> IntegrationHealth:
        if self.adapter is None:
            return IntegrationHealth(last_updated_at=datetime.now(UTC))
        return await self.adapter.health_check()
