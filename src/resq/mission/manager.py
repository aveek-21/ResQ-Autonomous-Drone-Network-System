"""Fleet and mission coordination for ResQ."""

from resq.mission.models import Mission, MissionStatus
from resq.navigation.models import GridPoint, NavigationPath
from resq.navigation.planner import AStarPlanner
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.safety import SafetyManager


class MissionManager:
    """Manage registered drones and their rescue missions."""

    def __init__(
        self,
        planner: AStarPlanner | None = None,
        safety_manager: SafetyManager | None = None,
    ) -> None:
        self._drones: dict[str, DroneState] = {}
        self._missions: dict[str, Mission] = {}
        self._planner = planner
        self.safety_manager = safety_manager

    @property
    def drones(self) -> dict[str, DroneState]:
        return self._drones.copy()

    @property
    def missions(self) -> dict[str, Mission]:
        return self._missions.copy()

    def register_drone(self, drone: DroneState) -> None:
        if drone.drone_id in self._drones:
            raise ValueError(f"Drone already registered: {drone.drone_id}")

        self._drones[drone.drone_id] = drone

    def unregister_drone(self, drone_id: str) -> None:
        if drone_id not in self._drones:
            raise KeyError(f"Drone not found: {drone_id}")

        active_mission = self._get_active_mission_for_drone(drone_id)
        if active_mission is not None:
            raise RuntimeError("Cannot unregister a drone with an active mission.")

        del self._drones[drone_id]

    def create_mission(self, mission: Mission) -> None:
        if mission.mission_id in self._missions:
            raise ValueError(f"Mission already exists: {mission.mission_id}")

        self._missions[mission.mission_id] = mission

    def assign_mission(self, mission_id: str, drone_id: str) -> Mission:
        mission = self._get_mission(mission_id)
        drone = self._get_drone(drone_id)

        if mission.status != MissionStatus.PENDING:
            raise RuntimeError("Only pending missions can be assigned.")

        permitted_statuses = {DroneStatus.READY}
        if mission.land_on_completion:
            permitted_statuses.add(DroneStatus.LANDED)
        if not drone.is_connected or drone.status not in permitted_statuses:
            raise RuntimeError("Drone must be connected and ready for this mission.")

        if self._get_active_mission_for_drone(drone_id) is not None:
            raise RuntimeError("Drone already has an active mission.")

        if self._planner is not None:
            route = self._calculate_route(drone, mission)

            if not route.is_success:
                raise RuntimeError(
                    f"Mission cannot be assigned: route planning failed "
                    f"({route.status.value}): {route.message}"
                )

            mission.navigation_path = route

        mission.assigned_drone_id = drone_id
        mission.status = MissionStatus.ASSIGNED

        return mission

    def recalculate_route(self, mission_id: str) -> NavigationPath:
        """Recalculate the route for an assigned or active mission."""

        if self._planner is None:
            raise RuntimeError("Navigation planner is not configured.")

        mission = self._get_mission(mission_id)

        if mission.status not in {
            MissionStatus.ASSIGNED,
            MissionStatus.IN_PROGRESS,
        }:
            raise RuntimeError(
                "Routes can only be recalculated for assigned or active missions."
            )

        drone = self._get_drone(mission.assigned_drone_id or "")
        route = self._calculate_route(drone, mission)

        if not route.is_success:
            raise RuntimeError(
                f"Route recalculation failed ({route.status.value}): "
                f"{route.message}"
            )

        mission.navigation_path = route
        return route

    def _calculate_route(
        self,
        drone: DroneState,
        mission: Mission,
    ) -> NavigationPath:
        if self._planner is None:
            raise RuntimeError("Navigation planner is not configured.")

        start = GridPoint(
            x=round(drone.position.x),
            y=round(drone.position.y),
        )
        goal = GridPoint(
            x=round(mission.target.x),
            y=round(mission.target.y),
        )

        return self._planner.find_path(start, goal)

    def start_mission(self, mission_id: str) -> Mission:
        """Start an assigned mission after safety evaluation."""

        mission = self._get_mission(mission_id)

        if mission.status != MissionStatus.ASSIGNED:
            raise RuntimeError("Only assigned missions can be started.")

        drone = self._get_drone(mission.assigned_drone_id or "")

        permitted_statuses = {DroneStatus.READY}
        if mission.land_on_completion:
            permitted_statuses.add(DroneStatus.LANDED)
        if not drone.is_connected or drone.status not in permitted_statuses:
            raise RuntimeError("Assigned drone is not ready for this mission.")

        if self.safety_manager is not None:
            result = self.safety_manager.evaluate(
                drone,
                mission_id,
                allow_landed=mission.land_on_completion,
            )

            if not result.approved:
                reasons = "; ".join(result.reasons)
                raise RuntimeError(f"Mission safety evaluation failed: {reasons}")

        drone.status = DroneStatus.FLYING
        mission.status = MissionStatus.IN_PROGRESS

        return mission

    def complete_mission(self, mission_id: str, *, landed: bool = False) -> Mission:
        mission = self._get_mission(mission_id)

        if mission.status != MissionStatus.IN_PROGRESS:
            raise RuntimeError("Only in-progress missions can be completed.")

        drone = self._get_drone(mission.assigned_drone_id or "")
        drone.status = DroneStatus.LANDED if landed else DroneStatus.READY
        drone.velocity = Vector3D()
        mission.status = MissionStatus.COMPLETED

        return mission

    def interrupt_mission_for_return(self, mission_id: str) -> Mission:
        """Interrupt an active mission to allow controlled Return-to-Home."""

        mission = self._get_mission(mission_id)

        if mission.status != MissionStatus.IN_PROGRESS:
            raise RuntimeError(
                "Only in-progress missions can be interrupted for return."
            )

        mission.status = MissionStatus.CANCELLED
        mission.assigned_drone_id = None
        mission.navigation_path = None

        return mission

    def cancel_mission(self, mission_id: str) -> Mission:
        mission = self._get_mission(mission_id)

        if mission.status not in {
            MissionStatus.PENDING,
            MissionStatus.ASSIGNED,
        }:
            raise RuntimeError("Only pending or assigned missions can be cancelled.")

        mission.status = MissionStatus.CANCELLED
        mission.assigned_drone_id = None
        mission.navigation_path = None

        return mission

    def fail_mission(self, mission_id: str) -> Mission:
        """Fail an assigned or active mission and stop its drone."""

        mission = self._get_mission(mission_id)

        if mission.status not in {
            MissionStatus.ASSIGNED,
            MissionStatus.IN_PROGRESS,
        }:
            raise RuntimeError("Only assigned or active missions can fail.")

        if mission.assigned_drone_id is not None:
            drone = self._get_drone(mission.assigned_drone_id)
            drone.status = DroneStatus.EMERGENCY
            drone.velocity = Vector3D()

        mission.status = MissionStatus.FAILED

        return mission

    def get_mission(self, mission_id: str) -> Mission:
        return self._get_mission(mission_id)

    def get_drone(self, drone_id: str) -> DroneState:
        return self._get_drone(drone_id)

    def _get_mission(self, mission_id: str) -> Mission:
        mission = self._missions.get(mission_id)
        if mission is None:
            raise KeyError(f"Mission not found: {mission_id}")

        return mission

    def _get_drone(self, drone_id: str) -> DroneState:
        drone = self._drones.get(drone_id)
        if drone is None:
            raise KeyError(f"Drone not found: {drone_id}")

        return drone

    def _get_active_mission_for_drone(self, drone_id: str) -> Mission | None:
        for mission in self._missions.values():
            if (
                mission.assigned_drone_id == drone_id
                and mission.status
                in {
                    MissionStatus.ASSIGNED,
                    MissionStatus.IN_PROGRESS,
                }
            ):
                return mission

        return None
