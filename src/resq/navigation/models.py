"""Navigation models for autonomous route planning."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class NavigationStatus(StrEnum):
    """Possible outcomes of a navigation request."""

    SUCCESS = "success"
    INVALID_START = "invalid_start"
    INVALID_GOAL = "invalid_goal"
    START_BLOCKED = "start_blocked"
    GOAL_BLOCKED = "goal_blocked"
    NO_PATH = "no_path"


class GridPoint(BaseModel):
    """A coordinate in the environment grid."""

    model_config = ConfigDict(frozen=True)

    x: int
    y: int


class NavigationPath(BaseModel):
    """Result returned by the path planner."""

    model_config = ConfigDict(frozen=True)

    status: NavigationStatus
    points: tuple[GridPoint, ...] = ()
    total_cost: float = Field(default=0.0, ge=0.0)
    message: str = ""

    @property
    def is_success(self) -> bool:
        """Return whether a valid route was found."""
        return self.status == NavigationStatus.SUCCESS
