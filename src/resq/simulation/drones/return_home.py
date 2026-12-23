"""Autonomous Return-to-Home controller for ResQ drones."""

from __future__ import annotations

import math

from resq.navigation.controller import NavigationCommand, WaypointNavigator
from resq.navigation.models import GridPoint, NavigationPath
from resq.navigation.planner import AStarPlanner
from resq.simulation.drones.home import HomePosition
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D


class ReturnHomeController:
    """Plan and control autonomous drone returns to registered home positions."""

    def __init__(
        self,
        planner: AStarPlanner,
        navigator: WaypointNavigator | None = None,
    ) -> None:
        self.planner = planner
        self.navigator = navigator or WaypointNavigator()
        self._paths: dict[str, NavigationPath] = {}

    @property
    def active_returns(self) -> dict[str, NavigationPath]:
        """Return a copy of active return routes."""
        return self._paths.copy()

    def start_return(
        self,
        drone: DroneState,
        home: HomePosition,
    ) -> NavigationPath:
        """Calculate a route home and place the drone in RETURNING state."""

        if drone.drone_id != home.drone_id:
            raise ValueError("Home position does not belong to this drone.")

        if not drone.is_connected:
            raise RuntimeError("Cannot return a disconnected drone.")

        if drone.status not in {
            DroneStatus.READY,
            DroneStatus.FLYING,
        }:
            raise RuntimeError(
                f"Cannot start Return-to-Home from status: {drone.status.value}"
            )

        start = GridPoint(
            x=round(drone.position.x),
            y=round(drone.position.y),
        )
        goal = GridPoint(
            x=round(home.position.x),
            y=round(home.position.y),
        )

        path = self.planner.find_path(start, goal)

        if not path.is_success:
            return path

        self._paths[drone.drone_id] = path
        self.navigator.reset(drone.drone_id)

        # Initialize navigation progress from the drone's current position.
        # This prevents the navigator from trying to revisit the starting waypoint.
        self.navigator.update(drone, path)

        drone.velocity = Vector3D()
        drone.status = DroneStatus.RETURNING

        return path

    def update(self, drone: DroneState) -> NavigationCommand:
            """Generate the next movement command along the return route."""

            if drone.status != DroneStatus.RETURNING:
                raise RuntimeError("Drone is not in Return-to-Home mode.")

            path = self._paths.get(drone.drone_id)

            if path is None:
                raise RuntimeError(
                    f"No active return route for drone: {drone.drone_id}"
                )

            # Check whether the drone has reached its final home waypoint.
            final_waypoint = path.points[-1]
            distance_to_home = math.hypot(
                final_waypoint.x - drone.position.x,
                final_waypoint.y - drone.position.y,
            )

            if distance_to_home <= self.navigator.waypoint_tolerance_m:
                drone.velocity = Vector3D()

                return NavigationCommand(
                    velocity=Vector3D(),
                    waypoint_index=len(path.points),
                    target=None,
                    distance_to_waypoint_m=distance_to_home,
                    path_completed=True,
                )

            command = self.navigator.update(drone, path)
            drone.velocity = command.velocity

            return command

    def reset(self, drone_id: str) -> None:
        """Clear return-route and waypoint progress for a drone."""

        self._paths.pop(drone_id, None)
        self.navigator.reset(drone_id)
