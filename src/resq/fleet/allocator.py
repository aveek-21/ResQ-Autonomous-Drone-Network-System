"""Deterministic greedy task allocation."""

from __future__ import annotations

import math
from dataclasses import dataclass

from resq.fleet.health import FleetHealthMonitor
from resq.fleet.manager import FleetManager
from resq.fleet.models import DroneAvailability
from resq.mission.manager import MissionManager
from resq.mission.models import Mission
from resq.simulation.drones.state import DroneState


@dataclass(frozen=True)
class TaskAllocation:
    mission_id: str
    drone_id: str
    cost: float


@dataclass(frozen=True)
class TaskAllocationResult:
    assignments: tuple[TaskAllocation, ...]
    unassigned_missions: tuple[str, ...]


class TaskAllocator:
    def allocate(
        self,
        fleet: FleetManager,
        missions: list[Mission],
    ) -> TaskAllocationResult:
        raise NotImplementedError


class GreedyTaskAllocator(TaskAllocator):
    def __init__(
        self,
        mission_manager: MissionManager | None = None,
        health_monitor: FleetHealthMonitor | None = None,
        distance_weight: float = 1.0,
        battery_weight: float = 1.0,
        priority_weight: float = 2.0,
        risk_weight: float = 1.0,
    ) -> None:
        weights = (distance_weight, battery_weight, priority_weight, risk_weight)
        if any(not math.isfinite(weight) or weight < 0 for weight in weights):
            raise ValueError("Allocation weights must be finite and non-negative.")
        self.mission_manager = mission_manager
        self.health_monitor = health_monitor or FleetHealthMonitor()
        self.distance_weight = distance_weight
        self.battery_weight = battery_weight
        self.priority_weight = priority_weight
        self.risk_weight = risk_weight

    def calculate_cost(self, drone: DroneState, mission: Mission) -> float:
        dx = drone.position.x - mission.target.x
        dy = drone.position.y - mission.target.y
        distance = math.hypot(dx, dy)
        battery_risk = max(
            0.0,
            self.health_monitor.minimum_assignment_battery_percent
            - drone.battery_percent,
        )
        mission_priority_penalty = (6 - mission.priority) * 0.25
        operational_risk = 0.0
        if not drone.is_connected:
            operational_risk = 1000.0
        if drone.battery_percent < self.health_monitor.critical_battery_percent:
            operational_risk += 1000.0
        return (
            self.distance_weight * distance
            + self.battery_weight * battery_risk
            + self.priority_weight * mission_priority_penalty
            + self.risk_weight * operational_risk
        )

    def allocate(
        self,
        fleet: FleetManager,
        missions: list[Mission],
        safety_manager: object | None = None,
    ) -> TaskAllocationResult:
        available = {
            drone_id: drone
            for drone_id, drone in fleet.get_all_drones().items()
            if fleet.get_drone_availability(drone_id) == DroneAvailability.AVAILABLE
            and drone.status.value == "ready"
            and drone.is_connected
        }
        assignments: list[TaskAllocation] = []
        unassigned: list[str] = []
        used: set[str] = set()

        for mission in sorted(
            missions,
            key=lambda item: (-item.priority, item.mission_id),
        ):
            if mission.assigned_drone_id is not None:
                continue
            candidates: list[tuple[float, str, DroneState]] = []
            for drone_id, drone in available.items():
                if drone_id in used:
                    continue
                if (
                    drone.battery_percent
                    < self.health_monitor.minimum_assignment_battery_percent
                ):
                    continue
                if safety_manager is not None:
                    result = safety_manager.evaluate(drone, mission.mission_id)
                    if hasattr(result, "approved") and not result.approved:
                        continue
                candidates.append(
                    (self.calculate_cost(drone, mission), drone_id, drone)
                )

            if not candidates:
                unassigned.append(mission.mission_id)
                continue
            cost, drone_id, _ = min(
                candidates, key=lambda item: (round(item[0], 12), item[1])
            )
            used.add(drone_id)
            assignments.append(TaskAllocation(mission.mission_id, drone_id, cost))

        return TaskAllocationResult(tuple(assignments), tuple(unassigned))

    def assign(
        self,
        fleet: FleetManager,
        missions: list[Mission],
        mission_manager: MissionManager | None = None,
        safety_manager: object | None = None,
    ) -> TaskAllocationResult:
        manager = mission_manager or self.mission_manager
        result = self.allocate(fleet, missions, safety_manager)
        if manager is not None:
            for allocation in result.assignments:
                manager.assign_mission(allocation.mission_id, allocation.drone_id)
        return result
