"""Fleet-level geometric collision risk detection."""

from __future__ import annotations

import math
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from resq.fleet.events import FleetEventRecorder
from resq.fleet.manager import FleetManager
from resq.fleet.models import FleetEventType
from resq.fleet.separation import SeparationCalculator
from resq.simulation.drones.state import DroneState
from resq.simulation.safety import GeoFence


class AvoidanceAction(StrEnum):
    NONE = "none"
    ASCEND = "ascend"
    DESCEND = "descend"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"
    HOLD = "hold"


class CollisionAssessment(BaseModel):
    model_config = ConfigDict(frozen=True)

    first_drone_id: str
    second_drone_id: str
    horizontal_separation_m: float
    vertical_separation_m: float
    time_to_closest_approach_seconds: float | None
    closest_approach_m: float
    imminent: bool
    recommendation: AvoidanceAction
    safe_recommendation: bool


CollisionRiskEvent = CollisionAssessment


class CollisionAvoidance:
    def __init__(
        self,
        minimum_horizontal_separation_m: float = 10.0,
        minimum_vertical_separation_m: float = 5.0,
        prediction_horizon_seconds: float = 5.0,
        imminent_threshold_seconds: float = 2.0,
        geofence: GeoFence | None = None,
        event_recorder: FleetEventRecorder | None = None,
    ) -> None:
        for name, value in (
            ("minimum_horizontal_separation_m", minimum_horizontal_separation_m),
            ("minimum_vertical_separation_m", minimum_vertical_separation_m),
            ("prediction_horizon_seconds", prediction_horizon_seconds),
            ("imminent_threshold_seconds", imminent_threshold_seconds),
        ):
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative.")
        self.minimum_horizontal_separation_m = minimum_horizontal_separation_m
        self.minimum_vertical_separation_m = minimum_vertical_separation_m
        self.prediction_horizon_seconds = prediction_horizon_seconds
        self.imminent_threshold_seconds = imminent_threshold_seconds
        self.geofence = geofence
        self.event_recorder = event_recorder or FleetEventRecorder()

    def assess_pair(
        self,
        first: DroneState,
        second: DroneState,
    ) -> CollisionAssessment:
        horizontal = SeparationCalculator.horizontal_distance(
            first.position, second.position
        )
        vertical = SeparationCalculator.vertical_distance(
            first.position, second.position
        )
        relative = type(first.velocity)(
            x=second.velocity.x - first.velocity.x,
            y=second.velocity.y - first.velocity.y,
            z=second.velocity.z - first.velocity.z,
        )
        dx = second.position.x - first.position.x
        dy = second.position.y - first.position.y
        dz = second.position.z - first.position.z
        relative_speed_squared = (
            relative.x * relative.x + relative.y * relative.y + relative.z * relative.z
        )
        if relative_speed_squared > 0:
            t = (
                -(dx * relative.x + dy * relative.y + dz * relative.z)
                / relative_speed_squared
            )
            t = max(0.0, t)
            if t <= self.prediction_horizon_seconds:
                predicted_first = SeparationCalculator.predicted_position(
                    first.position, first.velocity, t
                )
                predicted_second = SeparationCalculator.predicted_position(
                    second.position, second.velocity, t
                )
                closest = SeparationCalculator.distance(
                    predicted_first, predicted_second
                )
                time_to_closest = t
            else:
                closest = SeparationCalculator.distance(first.position, second.position)
                time_to_closest = None
        else:
            closest = SeparationCalculator.distance(first.position, second.position)
            time_to_closest = None

        conflict = (
            horizontal <= self.minimum_horizontal_separation_m
            and vertical <= self.minimum_vertical_separation_m
        ) or (
            time_to_closest is not None
            and closest
            <= math.hypot(
                self.minimum_horizontal_separation_m,
                self.minimum_vertical_separation_m,
            )
        )
        imminent = conflict and (
            time_to_closest is not None
            and time_to_closest <= self.imminent_threshold_seconds
        )

        recommendation = AvoidanceAction.NONE
        if conflict:
            recommendation = (
                AvoidanceAction.ASCEND
                if first.altitude_m <= second.altitude_m
                else AvoidanceAction.DESCEND
            )

        safe_recommendation = True
        if recommendation in {AvoidanceAction.ASCEND, AvoidanceAction.DESCEND}:
            proposed = SeparationCalculator.predicted_position(
                first.position,
                type(first.velocity)(
                    x=first.velocity.x,
                    y=first.velocity.y,
                    z=5.0 if recommendation == AvoidanceAction.ASCEND else -5.0,
                ),
                1.0,
            )
            if self.geofence is not None:
                safe_drone = DroneState(
                    drone_id=first.drone_id,
                    position=proposed,
                    altitude_m=max(0.0, proposed.z),
                    battery_percent=first.battery_percent,
                    status=first.status,
                    is_connected=first.is_connected,
                )
                safe_recommendation = self.geofence.contains(safe_drone)

        return CollisionAssessment(
            first_drone_id=first.drone_id,
            second_drone_id=second.drone_id,
            horizontal_separation_m=horizontal,
            vertical_separation_m=vertical,
            time_to_closest_approach_seconds=time_to_closest,
            closest_approach_m=closest,
            imminent=imminent,
            recommendation=recommendation,
            safe_recommendation=safe_recommendation,
        )

    def detect(
        self,
        fleet: FleetManager,
        *,
        simulation_time: float = 0.0,
    ) -> tuple[CollisionAssessment, ...]:
        drones = sorted(fleet.get_all_drones().items())
        assessments: list[CollisionAssessment] = []
        for index, (_, first) in enumerate(drones):
            for _, second in drones[index + 1 :]:
                assessment = self.assess_pair(first, second)
                if (
                    assessment.recommendation != AvoidanceAction.NONE
                    or assessment.closest_approach_m
                    <= math.hypot(
                        self.minimum_horizontal_separation_m,
                        self.minimum_vertical_separation_m,
                    )
                ):
                    assessments.append(assessment)
                    self.event_recorder.record(
                        FleetEventType.COLLISION_RISK,
                        simulation_time=simulation_time,
                        drone_id=first.drone_id,
                        message="Fleet collision-risk threshold detected.",
                        metadata={
                            "second_drone_id": second.drone_id,
                            "imminent": assessment.imminent,
                            "recommendation": assessment.recommendation.value,
                        },
                    )
        return tuple(assessments)

    def detect_conflicts(
        self,
        fleet: FleetManager,
        *,
        simulation_time: float = 0.0,
    ) -> tuple[CollisionAssessment, ...]:
        return self.detect(fleet, simulation_time=simulation_time)

    def evaluate_pair(
        self,
        first: DroneState,
        second: DroneState,
    ) -> CollisionAssessment:
        return self.assess_pair(first, second)
