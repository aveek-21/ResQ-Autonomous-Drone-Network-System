"""Autonomous navigation and path planning."""

from resq.navigation.models import (
    GridPoint,
    NavigationPath,
    NavigationStatus,
)

__all__ = [
    "AStarPlanner",
    "GridPoint",
    "NavigationCommand",
    "NavigationPath",
    "NavigationStatus",
    "WaypointNavigator",
]


def __getattr__(name: str):
    """Load navigation components lazily."""

    if name == "AStarPlanner":
        from resq.navigation.planner import AStarPlanner

        return AStarPlanner

    if name in {"NavigationCommand", "WaypointNavigator"}:
        from resq.navigation.controller import (
            NavigationCommand,
            WaypointNavigator,
        )

        return {
            "NavigationCommand": NavigationCommand,
            "WaypointNavigator": WaypointNavigator,
        }[name]

    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )
