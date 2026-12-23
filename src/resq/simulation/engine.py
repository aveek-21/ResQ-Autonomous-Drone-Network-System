"""Core simulation engine for the ResQ autonomous drone network."""

from __future__ import annotations

import math
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from resq.mission.manager import MissionManager
from resq.mission.models import MissionStatus
from resq.monitoring.analyzer import RecoveryAnalyzer
from resq.monitoring.recorder import RecoveryEventRecorder
from resq.monitoring.recovery import RecoveryEvent, RecoveryEventType
from resq.navigation.controller import WaypointNavigator
from resq.simulation.clock import SimulationClock
from resq.simulation.drones.dynamics import DroneDynamics
from resq.simulation.drones.home import HomePosition
from resq.simulation.drones.landing import LandingController
from resq.simulation.drones.return_home import ReturnHomeController
from resq.simulation.drones.state import DroneState, DroneStatus, Vector3D
from resq.simulation.environment.models import DisasterEnvironment
from resq.simulation.safety import SafetyManager
from resq.simulation.sensors import SensorSuite, SensorTelemetry


class SimulationStatus(StrEnum):
    INITIALIZED = "initialized"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"


class SimulationSnapshot(BaseModel):
    """Summary of the current simulation state."""

    model_config = ConfigDict(frozen=True)

    tick_count: int
    simulation_time: float
    status: SimulationStatus
    drone_count: int
    active_drone_count: int
    emergency_stopped: bool


class SimulationEngine:
    """Coordinate the ResQ simulation components."""

    def __init__(
        self,
        environment: DisasterEnvironment,
        safety_manager: SafetyManager,
        tick_rate_hz: int = 10,
        max_drones: int = 5,
        dynamics: DroneDynamics | None = None,
        sensor_suite: SensorSuite | None = None,
        mission_manager: MissionManager | None = None,
        navigator: WaypointNavigator | None = None,
        return_home_controller: ReturnHomeController | None = None,
        landing_controller: LandingController | None = None,

        recovery_recorder: RecoveryEventRecorder | None = None,
        rth_battery_threshold_percent: float = 25.0,
        fleet_manager: object | None = None,
        collision_avoidance: object | None = None,
        zone_manager: object | None = None,
    ) -> None:
        if isinstance(max_drones, bool) or not isinstance(max_drones, int):
            raise TypeError("max_drones must be an integer.")

        if max_drones <= 0:
            raise ValueError("max_drones must be greater than zero.")

        if (mission_manager is None) != (navigator is None):
            raise ValueError(
                "Mission manager and waypoint navigator must be configured together."
            )

        self.environment = environment
        self.safety_manager = safety_manager
        self.clock = SimulationClock(tick_rate_hz=tick_rate_hz)
        self.dynamics = dynamics or DroneDynamics()
        self.sensor_suite = sensor_suite or SensorSuite()
        self.max_drones = max_drones
        self.mission_manager = mission_manager
        self.navigator = navigator
        self.return_home_controller = return_home_controller

        self.recovery_recorder = recovery_recorder or RecoveryEventRecorder()
        self.recovery_analyzer = RecoveryAnalyzer(self.recovery_recorder)
        self.landing_controller = landing_controller or LandingController()
        self.fleet_manager = fleet_manager
        self.collision_avoidance = collision_avoidance
        self.zone_manager = zone_manager
        if self.fleet_manager is not None:
            try:
                configured_manager = self.fleet_manager.mission_manager
                if configured_manager is None:
                    self.fleet_manager.mission_manager = self.mission_manager
            except AttributeError:
                pass
        if (
            not math.isfinite(rth_battery_threshold_percent)
            or not 0 <= rth_battery_threshold_percent <= 100
        ):
            raise ValueError(
                'RTH battery threshold must be between 0 and 100.'
            )
        self.rth_battery_threshold_percent = rth_battery_threshold_percent

        if self.mission_manager is not None:
            self.mission_manager.safety_manager = safety_manager

        self._drones: dict[str, DroneState] = {}
        self._home_positions: dict[str, HomePosition] = {}
        self._telemetry: dict[str, SensorTelemetry] = {}
        self._status = SimulationStatus.INITIALIZED

    @property
    def status(self) -> SimulationStatus:
        return self._status

    @property
    def wind_velocity(self) -> Vector3D:
        """Return the wind's horizontal ground-track contribution."""
        direction = math.radians(self.environment.weather.wind_direction_deg)
        speed = self.environment.weather.wind_speed_mps
        return Vector3D(
            x=-math.sin(direction) * speed,
            y=-math.cos(direction) * speed,
        )

    @property
    def drones(self) -> dict[str, DroneState]:
        return self._drones.copy()

    @property
    def telemetry(self) -> dict[str, SensorTelemetry]:
        """Return a copy of the latest fleet telemetry."""
        return self._telemetry.copy()

    def get_recovery_statistics(self):
        """Return aggregate recovery statistics for the simulation."""
        return self.recovery_analyzer.generate_statistics()

    def get_drone_recovery_history(self, drone_id: str):
        """Return chronological recovery history for a drone."""
        return self.recovery_analyzer.get_drone_history(drone_id)

    def get_drone_recovery_diagnostics(self, drone_id: str):
        """Return diagnostic summary for a drone's recovery activity."""
        return self.recovery_analyzer.generate_drone_diagnostics(drone_id)

    @property
    def home_positions(self) -> dict[str, HomePosition]:
        """Return a copy of registered drone home positions."""
        return self._home_positions.copy()

    def _record_recovery_event(
        self,
        drone: DroneState,
        event_type: RecoveryEventType,
        message: str,
        metadata: dict[str, str | int | float | bool | None] | None = None,
    ) -> None:
        """Record a recovery event for monitoring and diagnostics."""

        event = RecoveryEvent(
            event_id=f"REC-{uuid4().hex}",
            drone_id=drone.drone_id,
            event_type=event_type,
            simulation_time=self.clock.simulation_time,
            message=message,
            metadata=metadata or {},
        )

        self.recovery_recorder.record(event)
    def get_home_position(self, drone_id: str) -> HomePosition:
        """Retrieve a drone's registered home position."""
        if drone_id not in self._drones:
            raise KeyError(f"Drone not found: {drone_id}")

        return self._home_positions[drone_id]

    def reset_drone_to_home(self, drone_id: str) -> DroneState:
        """Recover an emergency or landed simulation drone at its home position."""
        drone = self._drones.get(drone_id)
        if drone is None:
            raise KeyError(f"Drone not found: {drone_id}")
        if drone.status not in {DroneStatus.EMERGENCY, DroneStatus.LANDED}:
            raise RuntimeError("Only an emergency or landed drone can be reset.")
        if not drone.is_connected:
            raise RuntimeError("Cannot reset a disconnected drone.")

        home = self.get_home_position(drone_id)
        if not (
            self.safety_manager.geofence.min_x
            <= home.position.x
            <= self.safety_manager.geofence.max_x
            and self.safety_manager.geofence.min_y
            <= home.position.y
            <= self.safety_manager.geofence.max_y
            and self.safety_manager.geofence.min_altitude_m
            <= home.position.z
            <= self.safety_manager.geofence.max_altitude_m
        ):
            raise RuntimeError("Registered home position is outside the flight boundary.")

        if self.mission_manager is not None:
            for mission in self.mission_manager.missions.values():
                if (
                    mission.assigned_drone_id == drone_id
                    and mission.status
                    in {MissionStatus.ASSIGNED, MissionStatus.IN_PROGRESS}
                ):
                    self.mission_manager.fail_mission(mission.mission_id)

        if self.navigator is not None:
            self.navigator.reset(drone_id)
        if self.return_home_controller is not None:
            self.return_home_controller.reset(drone_id)

        drone.position = home.position
        drone.altitude_m = home.position.z
        drone.velocity = Vector3D()
        drone.status = DroneStatus.READY
        return drone

    def register_drone(self, drone: DroneState) -> None:
        if self._status == SimulationStatus.STOPPED:
            raise RuntimeError("Cannot register drones after simulation stops.")
        if drone.drone_id in self._drones:
            raise ValueError(f"Drone already registered: {drone.drone_id}")
        if len(self._drones) >= self.max_drones:
            raise ValueError("Maximum number of drones reached.")

        if self.mission_manager is not None:
            try:
                managed_drone = self.mission_manager.get_drone(drone.drone_id)
            except KeyError:
                self.mission_manager.register_drone(drone)
            else:
                if managed_drone is not drone:
                    raise ValueError(
                        "Mission manager and simulation must share "
                        "the same DroneState object."
                    )

        self._drones[drone.drone_id] = drone
        self._home_positions[drone.drone_id] = HomePosition.capture(drone)
        if self.fleet_manager is not None:
            self.fleet_manager.register_drone(drone)

    def unregister_drone(self, drone_id: str) -> None:
        if self._status == SimulationStatus.RUNNING:
            raise RuntimeError("Cannot unregister drones while simulation is running.")
        if drone_id not in self._drones:
            raise KeyError(f"Drone not found: {drone_id}")

        if self.mission_manager is not None:
            self.mission_manager.unregister_drone(drone_id)

        del self._drones[drone_id]
        self._home_positions.pop(drone_id, None)
        self._telemetry.pop(drone_id, None)
        if self.fleet_manager is not None:
            self.fleet_manager.unregister_drone(drone_id)

        if self.return_home_controller is not None:
            self.return_home_controller.reset(drone_id)

    def start(self) -> None:
        if self._status == SimulationStatus.STOPPED:
            raise RuntimeError("Stopped simulation cannot be restarted.")
        if self.safety_manager.emergency_stopped:
            raise RuntimeError("Cannot start simulation during emergency stop.")

        self.clock.resume()
        self._status = SimulationStatus.RUNNING

    def pause(self) -> None:
        if self._status != SimulationStatus.RUNNING:
            raise RuntimeError("Only a running simulation can be paused.")

        self.clock.pause()
        self._status = SimulationStatus.PAUSED

    def stop(self) -> None:
        self.clock.pause()
        self._status = SimulationStatus.STOPPED

    def _update_autonomous_navigation(self, drone: DroneState) -> None:
        """Generate and apply movement commands for an active mission."""

        if self.mission_manager is None or self.navigator is None:
            return

        if drone.status != DroneStatus.FLYING:
            return

        for mission in self.mission_manager.missions.values():
            if (
                mission.assigned_drone_id != drone.drone_id
                or mission.status != MissionStatus.IN_PROGRESS
            ):
                continue

            if mission.navigation_path is None:
                raise RuntimeError(
                    f"Active mission {mission.mission_id} has no navigation path."
                )

            if mission.land_on_completion:
                altitude_delta = mission.target.z - drone.altitude_m
                if abs(altitude_delta) > 0.05:
                    vertical_speed = math.copysign(
                        min(2.0, abs(altitude_delta) / self.clock.delta_time),
                        altitude_delta,
                    )
                    drone.velocity = Vector3D(z=vertical_speed)
                    return

            command = self.navigator.update(
                drone,
                mission.navigation_path,
            )

            drone.velocity = command.velocity

            if command.path_completed:
                if mission.land_on_completion:
                    if self.landing_controller is None:
                        raise RuntimeError(
                            "Landing controller is required for target operations."
                        )
                    target_delta_x = mission.target.x - drone.position.x
                    target_delta_y = mission.target.y - drone.position.y
                    target_distance = math.hypot(target_delta_x, target_delta_y)
                    touchdown_tolerance = min(
                        self.landing_controller.landing_tolerance_m,
                        0.1,
                    )
                    if target_distance > touchdown_tolerance:
                        correction_speed = min(
                            self.navigator.speed_mps,
                            target_distance / self.clock.delta_time,
                        )
                        ground_velocity_x = (
                            target_delta_x / target_distance * correction_speed
                        )
                        ground_velocity_y = (
                            target_delta_y / target_distance * correction_speed
                        )
                        wind = self.wind_velocity
                        drone.velocity = Vector3D(
                            x=ground_velocity_x - wind.x,
                            y=ground_velocity_y - wind.y,
                        )
                        return

                self.navigator.reset(drone.drone_id)

                if mission.land_on_completion:
                    self.landing_controller.start_landing_at_position(
                        drone,
                        mission.target,
                        horizontal_tolerance_m=self.navigator.waypoint_tolerance_m,
                        landing_altitude_m=mission.landing_altitude_m,
                    )
                    self._record_recovery_event(
                        drone,
                        RecoveryEventType.LANDING_STARTED,
                        "Drone reached its target and started landing.",
                        {"mission_id": mission.mission_id},
                    )
                else:
                    self.mission_manager.complete_mission(mission.mission_id)

                if (
                    not mission.land_on_completion
                    and self.return_home_controller is not None
                ):
                    home = self.get_home_position(drone.drone_id)
                    path = self.return_home_controller.start_return(drone, home)

                    if path.is_success:
                        self._record_recovery_event(
                            drone,
                            RecoveryEventType.RETURN_HOME_STARTED,
                            "Return-to-Home started after mission completion.",
                            {"mission_id": mission.mission_id},
                        )

            return

    def _trigger_low_battery_return(self, drone: DroneState) -> None:
        """Initiate Return-to-Home when a flying drone reaches its battery threshold."""

        if self.return_home_controller is None:
            return

        if drone.status != DroneStatus.FLYING:
            return

        if drone.battery_percent > self.rth_battery_threshold_percent:
            return

        # Start RTH first. A failed route must not interrupt the active mission.
        home = self.get_home_position(drone.drone_id)
        path = self.return_home_controller.start_return(drone, home)

        if not path.is_success:
            # A critically low-battery drone must not continue its mission
            # when no safe return route can be calculated.
            drone.status = DroneStatus.EMERGENCY
            drone.velocity = Vector3D()

            self._record_recovery_event(
                drone,
                RecoveryEventType.RECOVERY_FAILED,
                "Return-to-Home failed because no safe route was available.",
                {
                    "reason": "unreachable_home",
                    "battery_percent": drone.battery_percent,
                },
            )
            return

        self._record_recovery_event(
            drone,
            RecoveryEventType.LOW_BATTERY_RETURN_TRIGGERED,
            "Low battery threshold triggered Return-to-Home.",
            {"battery_percent": drone.battery_percent},
        )

        # Interrupt the active mission without placing the drone in EMERGENCY.
        if self.mission_manager is not None:
            for mission in self.mission_manager.missions.values():
                if (
                    mission.assigned_drone_id == drone.drone_id
                    and mission.status == MissionStatus.IN_PROGRESS
                ):
                    self.mission_manager.interrupt_mission_for_return(
                        mission.mission_id
                    )
                    break

        if self.navigator is not None:
            self.navigator.reset(drone.drone_id)

    
    def _update_return_home_navigation(self, drone: DroneState) -> None:
        """Update autonomous movement while a drone is returning home."""

        if self.return_home_controller is None:
            return

        if drone.status != DroneStatus.RETURNING:
            return

        command = self.return_home_controller.update(drone)
        if command.path_completed and self.landing_controller is not None:
            home = self.get_home_position(drone.drone_id)
            self.landing_controller.start_landing(drone, home)

            self._record_recovery_event(
                drone,
                RecoveryEventType.LANDING_STARTED,
                "Drone reached its home location and started landing.",
            )

    def _update_landing(self, drone: DroneState) -> bool:
        """Advance controlled descent and clean up after landing."""

        if self.landing_controller is None:
            return False

        if drone.status != DroneStatus.LANDING:
            return False

        landed = self.landing_controller.update(
            drone,
            self.clock.delta_time,
        )

        landing_mission = None
        if self.mission_manager is not None:
            landing_mission = next(
                (
                    mission
                    for mission in self.mission_manager.missions.values()
                    if mission.assigned_drone_id == drone.drone_id
                    and mission.status == MissionStatus.IN_PROGRESS
                    and mission.land_on_completion
                ),
                None,
            )
        if landing_mission is not None and not landed:
            wind = self.wind_velocity
            drone.velocity = Vector3D(x=-wind.x, y=-wind.y)

        if landed:
            self._record_recovery_event(
                drone,
                RecoveryEventType.LANDING_COMPLETED,
                "Drone successfully completed its landing sequence.",
            )

            if self.mission_manager is not None:
                for mission in self.mission_manager.missions.values():
                    if (
                        mission.assigned_drone_id == drone.drone_id
                        and mission.status == MissionStatus.IN_PROGRESS
                        and mission.land_on_completion
                    ):
                        self.mission_manager.complete_mission(
                            mission.mission_id,
                            landed=True,
                        )
                        break

            if self.return_home_controller is not None:
                self.return_home_controller.reset(drone.drone_id)

        return landing_mission is not None and not landed


    def _fail_active_mission_on_emergency(self, drone: DroneState) -> None:
        """Clean up navigation and fail any active mission after an emergency."""

        if drone.status != DroneStatus.EMERGENCY:
            return

        # Always clear navigation, even when no mission manager is configured.
        if self.navigator is not None:
            self.navigator.reset(drone.drone_id)

        if self.return_home_controller is not None:
            self.return_home_controller.reset(drone.drone_id)

        if self.mission_manager is None:
            return

        for mission in self.mission_manager.missions.values():
            if (
                mission.assigned_drone_id == drone.drone_id
                and mission.status
                in {
                    MissionStatus.ASSIGNED,
                    MissionStatus.IN_PROGRESS,
                }
            ):
                self.mission_manager.fail_mission(mission.mission_id)
                return

    def _handle_disconnected_recovery_drone(
        self,
        drone: DroneState,
    ) -> None:
        """Stop autonomous flight or recovery when communication is lost."""

        if drone.status not in {
            DroneStatus.FLYING,
            DroneStatus.RETURNING,
            DroneStatus.LANDING,
        }:
            return

        if drone.is_connected:
            return

        previous_status = drone.status

        drone.status = DroneStatus.EMERGENCY
        drone.velocity = Vector3D()

        self._record_recovery_event(
            drone,
            RecoveryEventType.COMMUNICATION_LOST,
            "Drone communication lost during autonomous flight or recovery.",
            {"previous_status": previous_status.value},
        )

        if self.return_home_controller is not None:
            self.return_home_controller.reset(drone.drone_id)

        if self.navigator is not None:
            self.navigator.reset(drone.drone_id)

    def _update_drones(self) -> None:
        for drone in self._drones.values():
            self._handle_disconnected_recovery_drone(drone)
            self._trigger_low_battery_return(drone)
            self._update_autonomous_navigation(drone)
            self._update_return_home_navigation(drone)
            landing_position_hold = self._update_landing(drone)

            self.dynamics.update(
                drone,
                self.clock.delta_time,
                wind_velocity=self.wind_velocity,
                landing_position_hold=landing_position_hold,
            )

            if (
                drone.status in {
                    DroneStatus.FLYING,
                    DroneStatus.RETURNING,
                    DroneStatus.LANDING,
                }
                and not self.safety_manager.geofence.contains(drone)
            ):
                drone.status = DroneStatus.EMERGENCY
                drone.velocity = Vector3D()

                if self.return_home_controller is not None:
                    self.return_home_controller.reset(drone.drone_id)

            self._fail_active_mission_on_emergency(drone)

            self._telemetry[drone.drone_id] = self.sensor_suite.read(
                drone,
                simulation_time=self.clock.simulation_time,
            )

    def advance(self, steps: int = 1) -> SimulationSnapshot:
        if self._status != SimulationStatus.RUNNING:
            raise RuntimeError("Simulation must be running to advance.")
        if isinstance(steps, bool) or not isinstance(steps, int):
            raise TypeError("steps must be an integer.")
        if steps <= 0:
            raise ValueError("steps must be greater than zero.")
        if self.safety_manager.emergency_stopped:
            self.pause()
            raise RuntimeError("Emergency stop halted simulation advancement.")

        for _ in range(steps):
            self.clock.advance()
            self._update_drones()
            if self.collision_avoidance is not None and self.fleet_manager is not None:
                self.collision_avoidance.detect(
                    self.fleet_manager,
                    simulation_time=self.clock.simulation_time,
                )

        return self.snapshot()

    def evaluate_drone(self, drone_id: str, mission_id: str):
        drone = self._drones.get(drone_id)
        if drone is None:
            raise KeyError(f"Drone not found: {drone_id}")

        return self.safety_manager.evaluate(drone, mission_id)

    def get_telemetry(self, drone_id: str) -> SensorTelemetry:
        """Retrieve the latest telemetry for one drone."""
        if drone_id not in self._drones:
            raise KeyError(f"Drone not found: {drone_id}")
        if drone_id not in self._telemetry:
            raise RuntimeError(f"No telemetry available for drone: {drone_id}")

        return self._telemetry[drone_id]

    def get_all_telemetry(self) -> dict[str, SensorTelemetry]:
        """Retrieve the latest telemetry for all drones that have readings."""
        return self._telemetry.copy()

    def snapshot(self) -> SimulationSnapshot:
        active_count = sum(
            1
            for drone in self._drones.values()
            if drone.status
            in {
                DroneStatus.READY,
                DroneStatus.FLYING,
                DroneStatus.RETURNING,
            }
        )

        return SimulationSnapshot(
            tick_count=self.clock.tick_count,
            simulation_time=self.clock.simulation_time,
            status=self._status,
            drone_count=len(self._drones),
            active_drone_count=active_count,
            emergency_stopped=self.safety_manager.emergency_stopped,
        )











