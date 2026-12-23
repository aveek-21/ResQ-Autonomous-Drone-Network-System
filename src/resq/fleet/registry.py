"""Drone fleet membership registry."""

from __future__ import annotations

from resq.simulation.drones.state import DroneState


class DroneRegistry:
    def __init__(self) -> None:
        self._drones: dict[str, DroneState] = {}

    def register(self, drone: DroneState) -> None:
        if drone.drone_id in self._drones:
            raise ValueError(f"Drone already registered: {drone.drone_id}")
        self._drones[drone.drone_id] = drone

    def unregister(self, drone_id: str) -> DroneState:
        if drone_id not in self._drones:
            raise KeyError(f"Drone not found: {drone_id}")
        return self._drones.pop(drone_id)

    def get(self, drone_id: str) -> DroneState:
        if drone_id not in self._drones:
            raise KeyError(f"Drone not found: {drone_id}")
        return self._drones[drone_id]

    def get_all(self) -> dict[str, DroneState]:
        return self._drones.copy()

    @property
    def drones(self) -> dict[str, DroneState]:
        return self.get_all()
