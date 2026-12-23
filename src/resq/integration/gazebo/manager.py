"""Simulation lifecycle boundary for Gazebo Harmonic/PX4 SITL."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GazeboWorldStatus:
    world_name: str
    running: bool
    vehicle_count: int


class GazeboSimulationManager:
    def __init__(self, world_name: str = "resq_flood_world") -> None:
        self.world_name = world_name
        self.running = False

    async def start(self) -> GazeboWorldStatus:
        raise RuntimeError(
            "Gazebo is not executable from ordinary Python tests. "
            "Use the Ubuntu ROS 2 orchestration scripts."
        )

    async def stop(self) -> GazeboWorldStatus:
        self.running = False
        return GazeboWorldStatus(
            world_name=self.world_name,
            running=False,
            vehicle_count=0,
        )

    async def status(self) -> GazeboWorldStatus:
        return GazeboWorldStatus(
            world_name=self.world_name,
            running=self.running,
            vehicle_count=0,
        )
