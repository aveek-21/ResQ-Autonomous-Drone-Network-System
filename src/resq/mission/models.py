"""Mission data models for the ResQ rescue network."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from resq.navigation.models import NavigationPath
from resq.simulation.drones.state import Vector3D


class MissionStatus(StrEnum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class Mission(BaseModel):
    """Represent an individual disaster-response mission."""

    model_config = ConfigDict(validate_assignment=True)

    mission_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    target: Vector3D
    priority: int = Field(default=3, ge=1, le=5)
    status: MissionStatus = MissionStatus.PENDING
    assigned_drone_id: str | None = None
    navigation_path: NavigationPath | None = None
    land_on_completion: bool = False
    landing_altitude_m: float = Field(default=0.0, ge=0, allow_inf_nan=False)
