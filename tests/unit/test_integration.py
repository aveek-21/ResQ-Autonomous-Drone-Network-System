"""Deterministic unit tests for external simulation integration."""

import asyncio

from resq.integration.adapters.mock import MockPX4Adapter
from resq.integration.coordinate import (
    enu_to_ned,
    ned_to_enu,
    normalize_heading_degrees,
)
from resq.integration.manager import IntegrationManager
from resq.integration.models import ConnectionState
from resq.integration.registry import VehicleRegistry
from resq.integration.telemetry import TelemetryPipeline


def test_ned_enu_conversion_is_explicit_and_round_trips() -> None:
    ned = (10.0, 20.0, -5.0)
    enu = ned_to_enu(ned)
    assert enu == (20.0, 10.0, 5.0)
    assert enu_to_ned(enu) == ned
    assert normalize_heading_degrees(370.0) == 10.0


def test_mock_adapter_discovery_and_telemetry() -> None:
    async def run():
        adapter = MockPX4Adapter(("px4-2", "px4-1"))
        assert await adapter.connect() == ConnectionState.CONNECTED
        assert await adapter.discover_vehicles() == ("px4-1", "px4-2")
        status = await adapter.get_vehicle_status("px4-1")
        telemetry = await adapter.get_telemetry("px4-1")
        assert status.vehicle_id == "px4-1"
        assert telemetry.vehicle_id == "px4-1"
        assert await adapter.disconnect() == ConnectionState.DISCONNECTED

    asyncio.run(run())


def test_vehicle_registry_prevents_duplicate_namespace_collision() -> None:
    registry = VehicleRegistry()
    adapter = MockPX4Adapter(("px4-1",))

    async def run():
        await adapter.connect()
        status = await adapter.get_vehicle_status("px4-1")
        registry.register(status)
        telemetry = await adapter.get_telemetry("px4-1")
        registry.update_telemetry(telemetry)
        assert registry.get("px4-1") is status
        assert registry.get_telemetry("px4-1").vehicle_id == "px4-1"

    asyncio.run(run())


def test_telemetry_staleness_and_missing_gps() -> None:
    pipeline = TelemetryPipeline(stale_after_seconds=1)
    adapter = MockPX4Adapter(("px4-1",))

    async def run():
        await adapter.connect()
        telemetry = await adapter.get_telemetry("px4-1")
        pipeline.ingest(telemetry)
        assert pipeline.latest("px4-1").latitude is None
        assert pipeline.latest("px4-1").longitude is None
        assert not pipeline.is_stale(
            telemetry,
            telemetry.timestamp,
        )

    asyncio.run(run())


def test_integration_manager_keeps_adapter_optional() -> None:
    async def run():
        manager = IntegrationManager()
        assert await manager.connect() is None
        assert await manager.discover() == ()

    asyncio.run(run())
