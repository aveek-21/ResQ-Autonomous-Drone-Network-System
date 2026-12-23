"""Centralized fleet management."""

from __future__ import annotations

from resq.fleet.events import FleetEventRecorder
from resq.fleet.models import (
    DroneAvailability,
    DroneFleetRecord,
    FleetSnapshot,
    FleetStatus,
)
from resq.fleet.registry import DroneRegistry
from resq.mission.manager import MissionManager
from resq.simulation.drones.state import DroneState, DroneStatus


class FleetManager:
    def __init__(
        self,
        mission_manager: MissionManager | None = None,
        event_recorder: FleetEventRecorder | None = None,
    ) -> None:
        self.registry = DroneRegistry()
        self.mission_manager = mission_manager
        self.event_recorder = event_recorder or FleetEventRecorder()

    def register_drone(self, drone: DroneState) -> None:
        self.registry.register(drone)
        if self.mission_manager is not None:
            try:
                existing = self.mission_manager.get_drone(drone.drone_id)
            except KeyError:
                self.mission_manager.register_drone(drone)
            else:
                if existing is not drone:
                    self.registry.unregister(drone.drone_id)
                    raise ValueError(
                        "Mission manager and fleet must share the same DroneState."
                    )

    def add_drone(self, drone: DroneState) -> None:
        self.register_drone(drone)

    def unregister_drone(self, drone_id: str) -> DroneState:
        self.registry.get(drone_id)
        if self.mission_manager is not None:
            self.mission_manager.unregister_drone(drone_id)
        return self.registry.unregister(drone_id)

    def remove_drone(self, drone_id: str) -> DroneState:
        return self.unregister_drone(drone_id)

    def get_drone(self, drone_id: str) -> DroneState:
        return self.registry.get(drone_id)

    def get_all_drones(self) -> dict[str, DroneState]:
        return self.registry.get_all()

    @property
    def drones(self) -> dict[str, DroneState]:
        return self.get_all_drones()

    def get_drone_availability(self, drone_id: str) -> DroneAvailability:
        drone = self.get_drone(drone_id)
        if not drone.is_connected:
            return DroneAvailability.OFFLINE
        if drone.status == DroneStatus.EMERGENCY:
            return DroneAvailability.EMERGENCY
        if drone.status == DroneStatus.RETURNING:
            return DroneAvailability.RETURNING
        if drone.status == DroneStatus.LANDING:
            return DroneAvailability.LANDING
        if drone.status == DroneStatus.OFFLINE:
            return DroneAvailability.OFFLINE

        if self.mission_manager is not None:
            active = self.mission_manager._get_active_mission_for_drone(drone_id)
            if active is not None:
                return DroneAvailability.BUSY

        if drone.status in {DroneStatus.FLYING, DroneStatus.LANDED}:
            return DroneAvailability.BUSY
        return DroneAvailability.AVAILABLE

    def get_available_drones(self) -> dict[str, DroneState]:
        return {
            drone_id: drone
            for drone_id, drone in self.get_all_drones().items()
            if self.get_drone_availability(drone_id) == DroneAvailability.AVAILABLE
            and drone.status == DroneStatus.READY
            and drone.is_connected
        }

    def get_all_registered_drones(self) -> dict[str, DroneState]:
        return self.get_all_drones()

    def get_fleet_snapshot(self, simulation_time: float = 0.0) -> FleetSnapshot:
        records: list[DroneFleetRecord] = []
        status_counts = {status.value: 0 for status in DroneStatus}
        availability_counts = {
            availability.value: 0 for availability in DroneAvailability
        }

        for drone_id, drone in sorted(self.get_all_drones().items()):
            availability = self.get_drone_availability(drone_id)
            active_mission_id = None
            if self.mission_manager is not None:
                active = self.mission_manager._get_active_mission_for_drone(drone_id)
                active_mission_id = active.mission_id if active is not None else None

            records.append(
                DroneFleetRecord(
                    drone_id=drone_id,
                    availability=availability,
                    status=drone.status,
                    battery_percent=drone.battery_percent,
                    is_connected=drone.is_connected,
                    position=drone.position,
                    active_mission_id=active_mission_id,
                )
            )
            status_counts[drone.status.value] += 1
            availability_counts[availability.value] += 1

        total = len(records)
        available = availability_counts[DroneAvailability.AVAILABLE.value]
        busy = availability_counts[DroneAvailability.BUSY.value]
        offline = availability_counts[DroneAvailability.OFFLINE.value]
        emergency = availability_counts[DroneAvailability.EMERGENCY.value]

        if total == 0:
            fleet_status = FleetStatus.EMPTY
        elif emergency:
            fleet_status = FleetStatus.EMERGENCY
        elif offline == total:
            fleet_status = FleetStatus.OFFLINE
        elif offline > 0 or available == 0:
            fleet_status = FleetStatus.DEGRADED
        else:
            fleet_status = FleetStatus.READY

        return FleetSnapshot(
            total_drones=total,
            available_drones=available,
            busy_drones=busy,
            offline_drones=offline,
            emergency_drones=emergency,
            fleet_status=fleet_status,
            records=tuple(records),
            status_counts=status_counts,
            availability_counts=availability_counts,
            simulation_time=simulation_time,
        )
