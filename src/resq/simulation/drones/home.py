"""Immutable home-position model for ResQ drones."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from resq.simulation.drones.state import DroneState, Vector3D


class HomePosition(BaseModel):
    """Store the original launch position of a drone."""

    model_config = ConfigDict(frozen=True)

    drone_id: str = Field(min_length=1)
    position: Vector3D

    @field_validator("drone_id")
    @classmethod
    def validate_drone_id(cls, value: str) -> str:
        """Reject empty or whitespace-only drone identifiers."""

        value = value.strip()

        if not value:
            raise ValueError("drone_id cannot be empty.")

        return value

    @classmethod
    def capture(cls, drone: DroneState) -> "HomePosition":
        """Capture the drone's current position as its home position."""

        return cls(
            drone_id=drone.drone_id,
            position=Vector3D(
                x=drone.position.x,
                y=drone.position.y,
                z=drone.position.z,
            ),
        )
